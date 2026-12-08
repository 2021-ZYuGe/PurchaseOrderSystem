# -*- coding: utf-8 -*-
"""合同来源配置：空列表必须明确报告“未配置”，不能伪装成 0 份待导入。

运行：运行环境\\python.exe -m unittest discover -s 程序/backend/tests -p "test_*.py" -v
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
ROOT = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from backend.core import store  # noqa: E402


class PendingSources(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_src_')
        self.tmp = Path(self._tmp.name)
        db = self.tmp / 'purchase.db'
        shutil.copy2(ROOT / 'data' / 'purchase.db', db)
        self._db = store.DB_PATH
        store.DB_PATH = db
        store.set_contract_sources(None)
        store.clear_pending_cache()

    def tearDown(self):
        store.DB_PATH = self._db
        store.set_contract_sources(None)
        store.clear_pending_cache()
        self._tmp.cleanup()

    def test_empty_sources_is_explicitly_unconfigured(self):
        store.set_contract_sources([])
        data = store.scan_pending_contracts()
        self.assertTrue(data['未配置'])
        self.assertFalse(data['已配置'])
        self.assertEqual(data['待导入数量'], 0)
        self.assertIn('未配置合同目录', data['配置说明'])

    def test_configured_empty_directory_is_not_unconfigured(self):
        src = self.tmp / '合同源'
        src.mkdir()
        store.set_contract_sources([str(src)])
        data = store.scan_pending_contracts()
        self.assertFalse(data['未配置'])
        self.assertTrue(data['已配置'])
        self.assertEqual(data['已检查目录'], [str(src)])
        self.assertEqual(data['待导入数量'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
