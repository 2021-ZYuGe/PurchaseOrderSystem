# -*- coding: utf-8 -*-
"""旧接口兼容层：路径、响应信封、失败返回都要和旧页面今天的用法一致。

运行：运行环境\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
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

from asgi_client import call_app, json_call, make_config, sample_payload  # noqa: E402
from backend.app import create_app  # noqa: E402
from backend.core import docgen, store  # noqa: E402


class LegacyApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix='caigou_legacy_')
        cls.tmp = Path(cls._tmp.name)
        shutil.copy2(ROOT / 'data' / 'purchase.db', cls.tmp / 'purchase.db')
        cls._db_path = store.DB_PATH
        cls._out_dir = docgen.OUT_DIR
        store.DB_PATH = cls.tmp / 'purchase.db'
        docgen.OUT_DIR = str(cls.tmp / 'out')
        cls.app = create_app(make_config())

    @classmethod
    def tearDownClass(cls):
        store.DB_PATH = cls._db_path
        docgen.OUT_DIR = cls._out_dir
        cls._tmp.cleanup()

    def test_archive(self):
        status, hdrs, data, error = json_call(self.app, '/api/archive', method='POST', payload={})
        self.assertEqual(status, 200)
        self.assertTrue(data['ok'])
        suppliers = data['data']['suppliers']
        self.assertGreater(len(suppliers), 0, '档案是供应商档案（有档案的才有），不是全部供应商')
        self.assertIn('name', suppliers[0])
        self.assertIn('last_sign', suppliers[0])
        self.assertIsInstance(data['data']['party_a'], dict)

    def test_contract_status_and_expiry(self):
        status, _, data, _ = json_call(self.app, '/api/contract_status')
        self.assertEqual(status, 200)
        self.assertTrue(data['ok'])
        self.assertIn('freshness', data['data'])
        self.assertIn('待导入数量', data['data']['pending'])
        status2, _, data2, _ = json_call(self.app, '/api/contract_expiry')
        self.assertEqual(status2, 200)
        self.assertTrue(data2['ok'])
        self.assertEqual(sum(data2['data']['counts'].values()), data2['data']['total'])

    def test_terms_legacy_envelope(self):
        name = '旧接口测试供应商-TERM'
        status, _, data, _ = json_call(self.app, '/api/save_contract_term', method='POST',
                                      payload={'供应商': name, '到期日': '2099-12-31', '备注': '旧接口'})
        self.assertEqual(status, 200)
        self.assertTrue(data['ok'])
        self.assertEqual(data['data']['供应商'], name)
        self.assertIn('overview', data)
        row = next((x for x in data['overview']['items'] if x['供应商'] == name), None)
        self.assertIsNotNone(row)
        self.assertEqual(row['来源'], 'manual')
        status2, _, data2, _ = json_call(self.app, '/api/delete_contract_term', method='POST',
                                        payload={'供应商': name})
        self.assertEqual(status2, 200)
        self.assertTrue(data2['ok'])
        self.assertIsNone(next((x for x in data2['overview']['items'] if x['供应商'] == name), None))

    def test_make_contract_flat_envelope(self):
        status, _, data, _ = json_call(self.app, '/api/make_contract', method='POST',
                                      payload=sample_payload())
        self.assertEqual(status, 200)
        self.assertTrue(data['ok'])
        self.assertNotIn('data', data, '旧接口 /api/make_contract 是扁平结构')
        self.assertTrue(Path(data['path']).exists())
        self.assertTrue(Path(data['path']).is_relative_to(self.tmp))

    def test_legacy_error_stays_200(self):
        status, _, data, _ = json_call(self.app, '/api/save_contract_term', method='POST', payload={})
        self.assertEqual(status, 200, '旧接口失败也是 HTTP 200，靠 ok=false 表达')
        self.assertFalse(data['ok'])
        self.assertIn('缺少供应商名称', data['error'])

    def test_save_supplier(self):
        status, _, data, _ = json_call(self.app, '/api/save_supplier', method='POST',
                                      payload={'name': '旧接口测试供应商', 'contact': '联系人'})
        self.assertEqual(status, 200)
        self.assertTrue(data['ok'])

    def test_sync_status_shape(self):
        status, _, data, _ = json_call(self.app, '/api/sync_status')
        self.assertEqual(status, 200)
        self.assertTrue(data['ok'])
        for k in ('state', 'total', 'started', 'finished', 'message'):
            self.assertIn(k, data['data'])
        self.assertIn(data['data']['state'], ('idle', 'running', 'done', 'error'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
