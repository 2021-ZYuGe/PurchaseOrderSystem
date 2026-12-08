# -*- coding: utf-8 -*-
"""备份：SQLite backup API、完整性校验、WAL 未合并时也能备份、迁移前自动备份。

运行：运行环境\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
"""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))

from backend.backup import backup_database  # noqa: E402
from backend.migrations import Migration, applied_versions, migrate  # noqa: E402


class Backup(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_bak_')
        self.tmp = Path(self._tmp.name)
        self.db = self.tmp / 'db.sqlite'

    def tearDown(self):
        self._tmp.cleanup()

    def make_db(self):
        conn = sqlite3.connect(str(self.db))
        conn.execute('CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)')
        conn.execute("INSERT INTO t(name) VALUES ('a'), ('b')")
        conn.commit()
        conn.close()

    def integrity(self, path):
        conn = sqlite3.connect(str(path))
        try:
            return conn.execute('PRAGMA integrity_check').fetchone()[0]
        finally:
            conn.close()

    def test_backup_is_independent_and_intact(self):
        self.make_db()
        target = backup_database(self.db, reason='verify')
        self.assertIsNotNone(target)
        self.assertTrue(target.exists())
        self.assertIn('_verify', target.name)
        conn = sqlite3.connect(str(target))
        try:
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM t').fetchone()[0], 2)
        finally:
            conn.close()

    def test_backup_with_uncheckpointed_wal(self):
        conn = sqlite3.connect(str(self.db))
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('PRAGMA wal_autocheckpoint=0')
        conn.execute('CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)')
        conn.execute("INSERT INTO t(name) VALUES ('wal-row')")
        conn.commit()
        try:
            target = backup_database(self.db, reason='wal')
            check = sqlite3.connect(str(target))
            try:
                self.assertEqual(check.execute('SELECT COUNT(*) FROM t').fetchone()[0], 1)
            finally:
                check.close()
        finally:
            conn.close()

    def test_migrate_backs_up_before_pending(self):
        self.make_db()
        def add_table(conn):
            conn.execute('CREATE TABLE added (id INTEGER)')
        applied = migrate(self.db, [Migration(1, 'add', add_table)], backup=True)
        self.assertEqual(applied, [1])
        backups = list((self.tmp / 'backups').glob('purchase_*_before_migration.db'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(self.integrity(backups[0]), 'ok')
        self.assertEqual(applied_versions(self.db), [1])

    def test_migrate_fresh_file_has_no_backup(self):
        def add_table(conn):
            conn.execute('CREATE TABLE added (id INTEGER)')
        migrate(self.db, [Migration(1, 'add', add_table)])
        self.assertFalse((self.tmp / 'backups').exists())

    def test_no_backup_when_nothing_pending(self):
        self.make_db()
        def noop(conn):
            return None
        migrate(self.db, [Migration(1, 'noop', noop)])
        backups = list((self.tmp / 'backups').glob('*.db'))
        self.assertEqual(len(backups), 1)
        migrate(self.db, [Migration(1, 'noop', noop)])
        self.assertEqual(len(list((self.tmp / 'backups').glob('*.db'))), 1, '没有 pending 不应再备份')


if __name__ == '__main__':
    unittest.main(verbosity=2)
