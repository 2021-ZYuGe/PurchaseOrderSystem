# -*- coding: utf-8 -*-
"""收录索引主键改 S 单号：旧表重建、同单号多副本取最新。

运行：运行环境\\python.exe -m unittest discover -s 程序/backend/tests -p "test_*.py" -v
"""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from backend.core import store  # noqa: E402
from backend.migrations import MIGRATIONS, applied_versions, migrate  # noqa: E402


class IndexRebuild(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_index_')
        self.db = Path(self._tmp.name) / 'db.sqlite'
        conn = sqlite3.connect(str(self.db))
        conn.executescript(
            """
            CREATE TABLE contracts (id INTEGER PRIMARY KEY, contract_no TEXT, filename TEXT);
            INSERT INTO contracts(contract_no, filename) VALUES ('S26000001', 'a.docx'), ('S26000002', 'c.docx'), ('S26000003', 'd.docx');
            CREATE TABLE imported_contract_files (
                path TEXT PRIMARY KEY, file_size INTEGER NOT NULL,
                mtime INTEGER NOT NULL, updated_at TEXT NOT NULL);
            """
        )
        rows = [
            (r'C:\old\S26000001\a.docx', 10, 100, '2026-01-01 00:00:00'),
            (r'C:\new\S26000001\b.docx', 20, 200, '2026-12-01 00:00:00'),
            (r'C:\old\S26000002\c.docx', 30, 300, '2026-02-01 00:00:00'),
            (r'C:\old\无单号.docx', 40, 400, '2026-03-01 00:00:00'),
        ]
        conn.executemany(
            "INSERT INTO imported_contract_files(path, file_size, mtime, updated_at) VALUES(?,?,?,?)", rows)
        conn.commit()
        conn.close()

    def tearDown(self):
        self._tmp.cleanup()

    def test_migrate_rebuilds_index_and_keeps_contracts(self):
        applied = migrate(self.db, MIGRATIONS, backup=True)
        self.assertEqual(applied, [1, 2, 3])
        self.assertTrue(list((Path(self._tmp.name) / 'backups').glob('*_before_migration.db')))
        conn = sqlite3.connect(str(self.db))
        try:
            cols = [r[1] for r in conn.execute('PRAGMA table_info(imported_contract_files)')]
            self.assertIn('contract_no', cols)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM contracts').fetchone()[0], 3)
            rows = conn.execute(
                'SELECT contract_no, path FROM imported_contract_files ORDER BY contract_no').fetchall()
            self.assertEqual([r[0] for r in rows], ['S26000001', 'S26000002'])
            self.assertIn('b.docx', rows[0][1], '同单号取 updated_at 更新的一份')
            unique = conn.execute(
                'SELECT COUNT(DISTINCT contract_no) FROM imported_contract_files').fetchone()[0]
            self.assertEqual(len(rows), unique)
        finally:
            conn.close()
        self.assertEqual(applied_versions(self.db), [1, 2, 3])

    def test_save_index_dedupes_by_contract_no(self):
        old = store.DB_PATH
        store.DB_PATH = self.db
        try:
            conn = sqlite3.connect(str(self.db))
            conn.executescript(
                'DROP TABLE imported_contract_files;'
                'CREATE TABLE imported_contract_files (contract_no TEXT PRIMARY KEY, path TEXT NOT NULL,'
                ' file_size INTEGER NOT NULL, mtime INTEGER NOT NULL, updated_at TEXT NOT NULL);'
            )
            conn.close()
            store.save_imported_index({
                r'C:\a\S26000009\x.docx': '10|100',
                r'C:\b\S26000009\y.docx': '20|200',
                r'C:\c\no-number.docx': '30|300',
            })
            conn = sqlite3.connect(str(self.db))
            try:
                rows = conn.execute('SELECT contract_no FROM imported_contract_files').fetchall()
                self.assertEqual(rows, [('S26000009',)])
            finally:
                conn.close()
        finally:
            store.DB_PATH = old


if __name__ == '__main__':
    unittest.main(verbosity=2)
