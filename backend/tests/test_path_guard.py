# -*- coding: utf-8 -*-
"""数据目录写白名单：更新期间只允许 backup / restore。

运行：运行环境\\python.exe -m unittest discover -s 程序/backend/tests -p "test_*.py" -v
"""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
ROOT = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from backend import path_guard  # noqa: E402
from backend.backup import backup_database, restore_database  # noqa: E402


class PathGuard(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_guard_')
        self.root = Path(self._tmp.name)
        (self.root / 'backups').mkdir()
        self.db = self.root / 'purchase.db'
        conn = sqlite3.connect(str(self.db))
        conn.execute('CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)')
        conn.execute("INSERT INTO t(name) VALUES ('keep')")
        conn.commit()
        conn.close()
        path_guard.clear_writes()

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, rel, purpose):
        return path_guard.check_data_write(self.root / rel, purpose, data_root=self.root)

    def test_update_allows_only_backup_and_restore(self):
        with path_guard.update_session():
            self.check('backups/x.db.tmp', 'backup')
            self.check('purchase.db', 'restore')
            with self.assertRaises(path_guard.DataWriteError):
                self.check('日志.txt', 'log')
            with self.assertRaises(path_guard.DataWriteError):
                self.check('purchase.db', 'migration')
            with self.assertRaises(path_guard.DataWriteError):
                self.check('backups/x.db', 'restore')
            with self.assertRaises(path_guard.DataWriteError):
                self.check('purchase.db', 'backup')

    def test_outside_update_does_not_block_runtime_writes(self):
        self.check('日志.txt', 'runtime')
        self.assertFalse(path_guard.in_update())

    def test_open_data_write_obeys_policy(self):
        with path_guard.update_session():
            with self.assertRaises(path_guard.DataWriteError):
                path_guard.open_data_write(self.root / '日志.txt', 'w', purpose='log', data_root=self.root)
            with path_guard.open_data_write(self.root / 'backups' / 'note.txt', 'w',
                                            purpose='backup', data_root=self.root) as f:
                f.write('ok')
        self.assertTrue((self.root / 'backups' / 'note.txt').exists())

    def test_update_backup_and_restore_only_touch_allowed_paths(self):
        path_guard.clear_writes()
        with path_guard.update_session():
            b = backup_database(self.db, reason='update')
            self.assertIsNotNone(b)
            with self.assertRaises(path_guard.DataWriteError):
                path_guard.open_data_write(self.root / '未授权.txt', 'w', purpose='log', data_root=self.root)
            restore_database(b, self.db)
        purposes = {p for p, _ in path_guard.writes()}
        self.assertLessEqual(purposes, {'backup', 'restore'})
        allowed = {str((self.root / 'backups').resolve()), str(self.db.resolve())}
        for _, path in path_guard.writes():
            p = Path(path).resolve()
            under_backups = (self.root / 'backups').resolve() in p.parents
            self.assertTrue(under_backups or p == self.db.resolve(), path)
        self.assertFalse((self.root / '未授权.txt').exists())
        conn = sqlite3.connect(str(self.db))
        try:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM t').fetchone()[0], 1)
        finally:
            conn.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
