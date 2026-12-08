# -*- coding: utf-8 -*-
"""迁移框架：版本记录、幂等、整批事务回滚。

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

from backend.migrations import Migration, applied_versions, migrate  # noqa: E402


def make_migrations(fail_second=False):
    def m1(conn):
        conn.execute('CREATE TABLE first_table (id INTEGER)')

    def m2(conn):
        conn.execute('CREATE TABLE second_table (id INTEGER)')
        if fail_second:
            raise RuntimeError('第二条迁移故意失败')

    return [Migration(1, 'first', m1), Migration(2, 'second', m2)]


class Migrations(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_mig_')
        self.db = Path(self._tmp.name) / 'db.sqlite'

    def tearDown(self):
        self._tmp.cleanup()

    def tables(self):
        conn = sqlite3.connect(str(self.db))
        try:
            return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()

    def test_apply_and_record(self):
        applied = migrate(self.db, make_migrations())
        self.assertEqual(applied, [1, 2])
        self.assertEqual(applied_versions(self.db), [1, 2])
        self.assertIn('first_table', self.tables())
        self.assertIn('second_table', self.tables())

    def test_idempotent(self):
        migrate(self.db, make_migrations())
        self.assertEqual(migrate(self.db, make_migrations()), [])
        self.assertEqual(applied_versions(self.db), [1, 2])

    def test_failure_rolls_back_whole_batch(self):
        with self.assertRaises(RuntimeError):
            migrate(self.db, make_migrations(fail_second=True))
        self.assertEqual(applied_versions(self.db), [], '版本记录不应留下半截')
        tables = self.tables()
        self.assertNotIn('first_table', tables, '第一条迁移也必须回滚')
        self.assertNotIn('second_table', tables)

    def test_duplicate_versions_rejected(self):
        with self.assertRaises(ValueError):
            migrate(self.db, [Migration(1, 'a', lambda c: None), Migration(1, 'b', lambda c: None)])


if __name__ == '__main__':
    unittest.main(verbosity=2)
