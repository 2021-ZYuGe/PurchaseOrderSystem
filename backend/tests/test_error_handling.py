# -*- coding: utf-8 -*-
"""统一错误结构与请求 ID：响应形状、无堆栈、日志能用请求 ID 串起来。

不引入 httpx / TestClient：用标准库直接把 ASGI 应用跑一遍（见 call_app）。
运行：运行环境\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
"""
import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))

from backend.app import create_app  # noqa: E402
from backend.config import LocalConfig  # noqa: E402


def make_config():
    return LocalConfig(contract_sources=(str(Path(tempfile.gettempdir())),),
                       machine_name='测试机', port=8899, path=Path('测试-配置.json'))


def call_app(app, path, method='GET', query=b'', headers=None, body=b''):
    """执行一次 ASGI 请求，返回 (status, headers, body, 未捕获异常)。"""
    scope = {
        'type': 'http', 'asgi': {'version': '3.0', 'spec_version': '2.3'},
        'http_version': '1.1', 'method': method, 'scheme': 'http', 'root_path': '',
        'path': path, 'raw_path': path.encode('utf-8'), 'query_string': query,
        'headers': [(k.lower().encode('latin-1'), v.encode('latin-1')) for k, v in (headers or [])],
        'client': ('127.0.0.1', 45678), 'server': ('127.0.0.1', 8899),
    }
    messages = []
    state = {'sent_request': False}

    async def receive():
        if not state['sent_request']:
            state['sent_request'] = True
            return {'type': 'http.request', 'body': body, 'more_body': False}
        return {'type': 'http.disconnect'}

    async def send(message):
        messages.append(message)

    error = None
    try:
        asyncio.run(app(scope, receive, send))
    except BaseException as e:      # 正常情况下 500 已被中间件收住，这里应为 None
        error = e
    status = next((m['status'] for m in messages if m['type'] == 'http.response.start'), None)
    hdrs = {}
    for m in messages:
        if m['type'] == 'http.response.start':
            hdrs = {k.decode('latin-1').lower(): v.decode('latin-1') for k, v in m['headers']}
    raw = b''.join(m.get('body', b'') for m in messages if m['type'] == 'http.response.body')
    return status, hdrs, raw, error


class ErrorHandling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(make_config())

    def assert_shape(self, body):
        data = json.loads(body)
        self.assertEqual(set(data), {'code', 'message', 'detail'}, '错误响应必须正好是 code/message/detail')
        self.assertIsInstance(data['code'], str)
        self.assertIsInstance(data['message'], str)
        self.assertNotIn('Traceback', body.decode('utf-8', 'replace'))
        return data

    def test_health_ok_has_request_id(self):
        status, hdrs, body, error = call_app(self.app, '/api/health')
        self.assertIsNone(error)
        self.assertEqual(status, 200)
        self.assertTrue(hdrs.get('x-request-id'))
        self.assertTrue(json.loads(body)['ok'])

    def test_404_shape(self):
        status, hdrs, body, error = call_app(self.app, '/api/没有这个接口')
        self.assertEqual(status, 404)
        data = self.assert_shape(body)
        self.assertEqual(data['code'], 'not_found')
        self.assertEqual(data['detail'], None)
        self.assertTrue(hdrs.get('x-request-id'))

    def test_client_request_id_is_kept(self):
        status, hdrs, body, _ = call_app(self.app, '/api/没有这个接口',
                                         headers=[('X-Request-ID', 'trace-abc-123')])
        self.assertEqual(hdrs.get('x-request-id'), 'trace-abc-123')

    def test_validation_is_400_missing_field(self):
        app = create_app(make_config())

        @app.get('/api/_need')
        def need(q: str):
            return {'q': q}

        status, hdrs, body, error = call_app(app, '/api/_need')
        self.assertEqual(status, 400)
        data = self.assert_shape(body)
        self.assertEqual(data['code'], 'missing_field')
        self.assertTrue(data['detail'])

    def test_500_no_stack_and_log_has_request_id(self):
        app = create_app(make_config())

        @app.get('/api/_boom')
        def boom():
            raise RuntimeError('故意炸一下')

        with self.assertLogs('backend', level='INFO') as logs:
            status, hdrs, body, error = call_app(app, '/api/_boom')

        self.assertEqual(status, 500)
        data = self.assert_shape(body)
        self.assertEqual(data['code'], 'internal_error')
        self.assertIsNone(error, '异常应被中间件收住、不再抛给服务器——否则正文会丢（uvicorn 0.56 + Starlette 1.10 实测）')
        rid = hdrs.get('x-request-id')
        self.assertTrue(rid and rid != '-')
        lines = [l for l in logs.output if rid in l]
        self.assertGreaterEqual(len(lines), 2, '访问日志和错误日志都要带同一个请求 ID：\n' + '\n'.join(logs.output))
        self.assertTrue(any('未处理异常' in l for l in lines))


if __name__ == '__main__':
    unittest.main(verbosity=2)
