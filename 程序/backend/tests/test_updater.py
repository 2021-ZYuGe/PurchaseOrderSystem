# -*- coding: utf-8 -*-
"""五步更新与回滚：断网、共享盘不可达、包损坏、迁移异常都要退回旧版。

运行：运行环境\\python.exe -m unittest discover -s 程序/backend/tests -p "test_*.py" -v
"""
import hashlib
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from backend.updater import update  # noqa: E402


class Updater(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_upd_')
        self.root = Path(self._tmp.name)
        self.program = self.root / '程序'
        self.program.mkdir()
        (self.program / 'version.txt').write_text('old', encoding='utf-8')
        (self.program / 'backend').mkdir()
        (self.program / 'backend' / 'marker.txt').write_text('old', encoding='utf-8')
        self.data = self.root / '数据'
        self.data.mkdir()
        self.db = self.data / 'purchase.db'
        conn = sqlite3.connect(str(self.db))
        conn.execute('CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)')
        conn.execute("INSERT INTO t(name) VALUES ('keep')")
        conn.commit()
        conn.close()
        self.pkg = self.root / 'update.zip'
        with zipfile.ZipFile(self.pkg, 'w') as z:
            z.writestr('version.txt', 'new')
            z.writestr('backend/marker.txt', 'new')

    def tearDown(self):
        self._tmp.cleanup()

    def version(self):
        return (self.program / 'version.txt').read_text(encoding='utf-8')

    def db_rows(self):
        conn = sqlite3.connect(str(self.db))
        try:
            return conn.execute('SELECT COUNT(*) FROM t').fetchone()[0]
        finally:
            conn.close()

    def assert_old_intact(self, result):
        self.assertFalse(result.ok)
        self.assertTrue(result.rolled_back)
        self.assertEqual(self.version(), 'old')
        self.assertEqual(self.db_rows(), 1)
        self.assertFalse((self.root / '程序_prev').exists())
        self.assertFalse((self.root / 'version.txt').exists())

    def test_network_down(self):
        result = update(self.program, self.data, 'http://127.0.0.1:9/update.zip', timeout=1)
        self.assert_old_intact(result)
        self.assertEqual(result.step, 'download')

    def test_shared_drive_unreachable(self):
        result = update(self.program, self.data, str(self.root / 'Z盘不存在' / 'update.zip'))
        self.assert_old_intact(result)
        self.assertIn('FileNotFoundError', result.error)

    def test_corrupt_package(self):
        bad = self.root / 'bad.zip'
        bad.write_bytes(b'this is not a zip')
        result = update(self.program, self.data, str(bad))
        self.assert_old_intact(result)
        self.assertIn('zip', result.error.lower())

    def test_migration_exception_rolls_back_program_and_db(self):
        def bad_migrate(program, db):
            conn = sqlite3.connect(str(db))
            conn.execute("INSERT INTO t(name) VALUES ('migration-side-effect')")
            conn.commit()
            conn.close()
            raise RuntimeError('迁移故意失败')

        result = update(self.program, self.data, str(self.pkg), migrate=bad_migrate)
        self.assert_old_intact(result)
        self.assertEqual(self.db_rows(), 1, '迁移写入必须被回滚')
        self.assertIn('迁移故意失败', result.error)
        self.assertEqual((self.program / 'backend' / 'marker.txt').read_text(encoding='utf-8'), 'old')

    def test_sha_mismatch(self):
        result = update(self.program, self.data, str(self.pkg), expected_sha256='0' * 64)
        self.assert_old_intact(result)
        self.assertIn('SHA256', result.error)

    def test_success_replaces_program(self):
        result = update(self.program, self.data, str(self.pkg), migrate=lambda p, db: None)
        self.assertTrue(result.ok)
        self.assertEqual(self.version(), 'new')
        self.assertEqual((self.program / 'backend' / 'marker.txt').read_text(encoding='utf-8'), 'new')
        self.assertFalse((self.root / '程序_prev').exists())
        self.assertEqual(self.db_rows(), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
