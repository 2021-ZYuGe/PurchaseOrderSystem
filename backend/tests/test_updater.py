# -*- coding: utf-8 -*-
"""五步更新与回滚：断网、共享盘不可达、包损坏、迁移异常都要退回旧版。

运行：runtime\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v

新结构下更新包按白名单逐项替换（backend / frontend / scripts / templates / start.bat），
static / runtime / 数据 / 配置 / archive 永不被替换。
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
        self.program = self.root / '项目'
        self.program.mkdir()
        (self.program / 'version.txt').write_text('old', encoding='utf-8')
        (self.program / 'backend').mkdir()
        (self.program / 'backend' / 'marker.txt').write_text('old', encoding='utf-8')
        (self.program / 'scripts').mkdir()
        (self.program / 'scripts' / 'marker.txt').write_text('old', encoding='utf-8')
        # 不该被替换的内容
        (self.program / 'static').mkdir()
        (self.program / 'static' / 'keep.txt').write_text('keep', encoding='utf-8')
        self.data = self.root / 'data'
        self.data.mkdir()
        self.db = self.data / 'purchase.db'
        conn = sqlite3.connect(str(self.db))
        conn.execute('CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)')
        conn.execute("INSERT INTO t(name) VALUES ('keep')")
        conn.commit()
        conn.close()
        self.pkg = self.root / 'update.zip'
        with zipfile.ZipFile(self.pkg, 'w') as z:
            z.writestr('backend/marker.txt', 'new')
            z.writestr('scripts/marker.txt', 'new')

    def tearDown(self):
        self._tmp.cleanup()

    def version(self):
        return (self.program / 'backend' / 'marker.txt').read_text(encoding='utf-8')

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
        self.assertEqual((self.program / 'scripts' / 'marker.txt').read_text(encoding='utf-8'), 'old')
        self.assertEqual(self.db_rows(), 1)
        self.assertFalse((self.program / 'backend_prev').exists())
        self.assertFalse((self.program / 'scripts_prev').exists())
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

    def test_sha_mismatch(self):
        result = update(self.program, self.data, str(self.pkg), expected_sha256='0' * 64)
        self.assert_old_intact(result)
        self.assertIn('SHA256', result.error)

    def test_success_replaces_whitelisted_items_only(self):
        result = update(self.program, self.data, str(self.pkg), migrate=lambda p, db: None)
        self.assertTrue(result.ok)
        self.assertEqual(self.version(), 'new')
        self.assertEqual((self.program / 'scripts' / 'marker.txt').read_text(encoding='utf-8'), 'new')
        self.assertFalse((self.program / 'backend_prev').exists())
        self.assertFalse((self.program / 'scripts_prev').exists())
        self.assertEqual(self.db_rows(), 1)
        # 白名单之外的内容必须原样保留
        self.assertEqual((self.program / 'static' / 'keep.txt').read_text(encoding='utf-8'), 'keep')

    def test_package_with_forbidden_dir_is_rejected(self):
        """包里带 data/ 或 config/ 必须直接拒绝——替换它们会毁掉数据与本机配置。"""
        evil = self.root / 'evil.zip'
        with zipfile.ZipFile(evil, 'w') as z:
            z.writestr('backend/marker.txt', 'new')
            z.writestr('data/purchase.db', 'destroyed')
        result = update(self.program, self.data, str(evil), migrate=lambda p, db: None)
        self.assert_old_intact(result)
        self.assertIn('不允许替换', result.error)
        self.assertEqual(self.db_rows(), 1)

    def test_package_without_replaceable_content_is_rejected(self):
        empty = self.root / 'empty.zip'
        with zipfile.ZipFile(empty, 'w') as z:
            z.writestr('README.txt', 'nothing useful')
        result = update(self.program, self.data, str(empty), migrate=lambda p, db: None)
        self.assert_old_intact(result)
        self.assertIn('没有可替换的内容', result.error)


if __name__ == '__main__':
    unittest.main(verbosity=2)
