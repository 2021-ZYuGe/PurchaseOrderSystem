# -*- coding: utf-8 -*-
"""按资源拆分的接口：全部端点可执行、契约有 Pydantic 模型、读写隔离在数据库副本上。

运行：运行环境\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
"""
import asyncio
import inspect
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
ROOT = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from asgi_client import call_app, call_app_async, json_call, make_config, sample_payload  # noqa: E402
from backend.app import create_app  # noqa: E402
from backend.core import docgen, store  # noqa: E402


class ApiResources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix='caigou_api_')
        cls.tmp = Path(cls._tmp.name)
        cls.db = cls.tmp / 'purchase.db'
        shutil.copy2(ROOT / 'data' / 'purchase.db', cls.db)
        cls._db_path = store.DB_PATH
        cls._out_dir = docgen.OUT_DIR
        store.DB_PATH = cls.db
        docgen.OUT_DIR = str(cls.tmp / 'out')
        cls.app = create_app(make_config(), mount_static=False)

    @classmethod
    def tearDownClass(cls):
        store.DB_PATH = cls._db_path
        docgen.OUT_DIR = cls._out_dir
        cls._tmp.cleanup()

    def test_openapi_has_all_resources(self):
        status, hdrs, body, error = call_app(self.app, '/openapi.json')
        self.assertEqual(status, 200)
        spec = body.decode('utf-8')
        import json
        paths = set(json.loads(spec)['paths'])
        expected = {
            '/api/health', '/api/system/freshness', '/api/system/info',
            '/api/products', '/api/suppliers', '/api/suppliers/{name}/status',
            '/api/contracts', '/api/contracts/expiry', '/api/contracts/terms',
            '/api/documents/contract', '/api/documents/info-sheet', '/api/sync/pending',
        }
        self.assertEqual(expected - paths, set(), '缺少端点：%s' % (expected - paths))
        status2, _, body2, _ = call_app(self.app, '/docs')
        self.assertEqual(status2, 200)
        self.assertIn('swagger', body2.decode('utf-8', 'replace').lower())

    def test_products_search(self):
        status, hdrs, data, error = json_call(self.app, '/api/products', query={'q': '麦克风', 'limit': 5})
        self.assertEqual(status, 200)
        self.assertGreaterEqual(data['total'], 1)
        self.assertLessEqual(len(data['items']), 5)
        for p in data['items']:
            text = '%s|%s|%s' % (p['name'], p['spec'], '|'.join(p['aliases']))
            self.assertIn('麦克风', text)
            self.assertIn('price_history', p)

    def test_suppliers_list_and_status(self):
        status, hdrs, data, error = json_call(self.app, '/api/suppliers', query={'limit': 3})
        self.assertEqual(status, 200)
        self.assertEqual(len(data['items']), 3)
        name = data['items'][0]['name']
        status2, _, st, _ = json_call(self.app, '/api/suppliers/%s/status' % name,
                                      query={'today': '2026-12-04'})
        self.assertEqual(status2, 200)
        self.assertEqual(st['supplier']['name'], name)
        self.assertIn('expiry', st)

    def test_contracts_expiry_and_list(self):
        status, hdrs, data, error = json_call(self.app, '/api/contracts/expiry',
                                             query={'today': '2026-12-04'})
        self.assertEqual(status, 200)
        self.assertEqual(data['today'], '2026-12-04')
        self.assertEqual(sum(data['counts'].values()), data['total'])
        self.assertEqual(data['total'], len(data['items']))
        status2, _, lst, _ = json_call(self.app, '/api/contracts',
                                      query={'supplier': '优尚', 'limit': 5})
        self.assertEqual(status2, 200)
        self.assertGreater(lst['total'], 0)
        self.assertTrue(all('优尚' in c['supplier'] for c in lst['items']))
        # 回归：库里「订购清单起始段」是整数（核对于 2026-12-08：709 行里 578 行非空，含 0），
        # 契约与前端类型都是 string|null —— 映射层必须转类型，否则整条接口 500。
        status3, _, full, _ = json_call(self.app, '/api/contracts', query={'limit': 200})
        self.assertEqual(status3, 200, '合同列表不能因类型不匹配返回 500')
        starts = [c['order_sheet_start'] for c in full['items']]
        self.assertTrue(all(s is None or isinstance(s, str) for s in starts),
                        'order_sheet_start 必须是 string|null：%r' % (starts[:5],))
        self.assertTrue(any(isinstance(s, str) for s in starts),
                        '前 200 行里应至少有一行是整数转换来的字符串')

    def test_terms_save_and_delete(self):
        name = '接口测试供应商-TERM'
        status, hdrs, saved, error = json_call(self.app, '/api/contracts/terms', method='POST',
                                              payload={'supplier': name, 'start_date': '2099-01-01',
                                                       'end_date': '2099-12-31', 'note': 'api 测试'})
        self.assertEqual(status, 200)
        self.assertTrue(saved['ok'])
        self.assertEqual(saved['end_date'], '2099-12-31')
        _, _, ov, _ = json_call(self.app, '/api/contracts/expiry', query={'today': '2026-12-04'})
        row = next((x for x in ov['items'] if x['supplier'] == name), None)
        self.assertIsNotNone(row, '登记后到期面板里应该有这家')
        self.assertEqual(row['source'], 'manual')
        status2, _, deleted, _ = json_call(self.app, '/api/contracts/terms', method='DELETE',
                                          query={'supplier': name})
        self.assertEqual(status2, 200)
        self.assertTrue(deleted['ok'])
        _, _, ov2, _ = json_call(self.app, '/api/contracts/expiry', query={'today': '2026-12-04'})
        self.assertIsNone(next((x for x in ov2['items'] if x['supplier'] == name), None))

    def test_documents_generate(self):
        status, hdrs, doc, error = json_call(self.app, '/api/documents/contract', method='POST',
                                            payload=sample_payload())
        self.assertEqual(status, 200)
        self.assertTrue(doc['ok'])
        self.assertTrue(Path(doc['path']).exists(), '生成的 docx 应落在重定向后的目录里')
        self.assertTrue(str(Path(doc['path'])).startswith(str(self.tmp / 'out')))
        self.assertIsInstance(doc['todo'], list)
        status2, _, sheet, _ = json_call(self.app, '/api/documents/info-sheet', method='POST',
                                        payload=sample_payload())
        self.assertEqual(status2, 200)
        self.assertTrue(sheet['ok'])

    def test_sync_pending_and_system(self):
        status, hdrs, data, error = json_call(self.app, '/api/sync/pending')
        self.assertEqual(status, 200)
        self.assertIn('pending_count', data)
        self.assertIn('unusable_dirs', data)
        status2, _, fresh, _ = json_call(self.app, '/api/system/freshness')
        self.assertEqual(status2, 200)
        self.assertGreater(fresh['contract_records'], 0)
        status3, _, info, _ = json_call(self.app, '/api/system/info')
        self.assertEqual(status3, 200)
        self.assertEqual(info['machine'], '测试机')
        self.assertTrue(info['boot_id'], 'boot_id 用于前端识别系统重新启动，不能为空')
        _, _, info2, _ = json_call(self.app, '/api/system/info')
        self.assertEqual(info2['boot_id'], info['boot_id'], '同一进程内 boot_id 必须稳定')

    def test_invalid_limit_is_400(self):
        status, hdrs, data, error = json_call(self.app, '/api/products', query={'limit': 0})
        self.assertEqual(status, 400)
        self.assertEqual(data['code'], 'invalid_request')
        self.assertTrue(data['detail'])

    def test_all_api_routes_are_sync(self):
        """涉及文件与数据库的路由一律同步 def——写成 async def 会占住事件循环。"""
        for route in self.app.routes:
            path = getattr(route, 'path', '')
            endpoint = getattr(route, 'endpoint', None)
            if not path.startswith('/api/') or endpoint is None:
                continue
            self.assertFalse(inspect.iscoroutinefunction(endpoint),
                             '%s 必须用同步 def' % path)

    def test_concurrent_sync_endpoints_are_not_serialized(self):
        app = create_app(make_config(), mount_static=False)

        @app.get('/_slow')
        def slow():
            time.sleep(0.3)
            return {'ok': True}

        async def hit5():
            return await asyncio.gather(*[call_app_async(app, '/_slow') for _ in range(5)])

        t0 = time.perf_counter()
        results = asyncio.run(hit5())
        elapsed = time.perf_counter() - t0
        self.assertEqual([r[0] for r in results], [200] * 5)
        self.assertLess(elapsed, 1.2,
                        '5 个 0.3 秒的同步端点疑似被串行化：耗时 %.2fs' % elapsed)


if __name__ == '__main__':
    unittest.main(verbosity=2)
