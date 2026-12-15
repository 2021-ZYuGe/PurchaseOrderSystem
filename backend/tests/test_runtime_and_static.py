# -*- coding: utf-8 -*-
"""运行时接口与静态托管：徽标格式、单实例检查、旧页面原样可访问。

运行：运行环境\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
"""
import json
import socket
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from asgi_client import call_app, json_call, make_config  # noqa: E402
from backend import runtime  # noqa: E402
from backend.app import create_app  # noqa: E402


class RuntimeAndStatic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(make_config())

    def test_ping_format(self):
        status, hdrs, body, error = call_app(self.app, '/__ping')
        self.assertEqual(status, 200)
        parts = body.decode('utf-8').strip().split('|')
        self.assertEqual(parts[0], 'pong')
        self.assertEqual(len(parts), 4)
        self.assertTrue(parts[1], '第二个字段是项目目录，徽标要用')

    def test_index_is_served(self):
        status, hdrs, body, error = call_app(self.app, '/index.html')
        self.assertEqual(status, 200)
        self.assertIn('text/html', hdrs.get('content-type', ''))
        self.assertIn('采购下单系统', body.decode('utf-8', 'replace'))
        self.assertIn('no-store', hdrs.get('cache-control', ''), '入口页不得被浏览器缓存')

    def test_root_serves_index_without_cache(self):
        status, hdrs, body, error = call_app(self.app, '/')
        self.assertEqual(status, 200)
        self.assertIn('no-store', hdrs.get('cache-control', ''))
        self.assertIn('采购下单系统', body.decode('utf-8', 'replace'))

    def test_data_js_is_served(self):
        status, hdrs, body, error = call_app(self.app, '/data.js')
        self.assertEqual(status, 200)
        self.assertIn('PRODUCTS', body.decode('utf-8', 'replace')[:200])

    def test_unknown_api_is_json_404(self):
        status, hdrs, data, error = json_call(self.app, '/api/不存在的接口')
        self.assertEqual(status, 404)
        self.assertEqual(data['code'], 'not_found')

    def test_unknown_static_is_unified_404(self):
        status, hdrs, body, error = call_app(self.app, '/没有这个文件.txt')
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(body)['code'], 'not_found',
                         '未知静态路径也交给统一错误处理器，形状保持一致')

    def test_bye_and_stop_mark_state(self):
        status, hdrs, body, error = call_app(self.app, '/__bye', method='POST', query={'id': 'x'})
        self.assertEqual(status, 204)
        self.assertEqual(runtime.alive_count(), 0)

    def test_port_in_use(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            s.listen(1)
            port = s.getsockname()[1]
            self.assertTrue(runtime.port_in_use(port))
        self.assertFalse(runtime.port_in_use(port), '关掉监听后应判定为空闲')


if __name__ == '__main__':
    unittest.main(verbosity=2)
