# -*- coding: utf-8 -*-
"""统一错误结构与请求 ID：响应形状、无堆栈、日志能用请求 ID 串起来。

运行：运行环境\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
"""
import json
import logging
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from asgi_client import call_app, make_config  # noqa: E402
from backend.app import create_app  # noqa: E402


class ErrorHandling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(make_config(), mount_static=False)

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
        app = create_app(make_config(), mount_static=False)

        @app.get('/_need')
        def need(q: str):
            return {'q': q}

        status, hdrs, body, error = call_app(app, '/_need')
        self.assertEqual(status, 400)
        data = self.assert_shape(body)
        self.assertEqual(data['code'], 'missing_field')
        self.assertTrue(data['detail'])

    def test_500_no_stack_and_log_has_request_id(self):
        app = create_app(make_config(), mount_static=False)
        crash_dir = Path(tempfile.mkdtemp(prefix='caigou_crash_'))
        old_crash = os.environ.get('CAIGOU_CRASH_DIR')
        os.environ['CAIGOU_CRASH_DIR'] = str(crash_dir)
        try:
            @app.get('/_boom')
            def boom():
                raise RuntimeError('故意炸一下')

            with self.assertLogs('backend', level='INFO') as logs:
                status, hdrs, body, error = call_app(app, '/_boom')

            self.assertEqual(status, 500)
            data = self.assert_shape(body)
            self.assertEqual(data['code'], 'internal_error')
            self.assertIsNone(error, '异常应被中间件收住、不再抛给服务器——否则正文会丢（uvicorn 0.56 + Starlette 1.10 实测）')
            rid = hdrs.get('x-request-id')
            self.assertTrue(rid and rid != '-')
            lines = [l for l in logs.output if rid in l]
            self.assertGreaterEqual(len(lines), 2, '访问日志和错误日志都要带同一个请求 ID：\n' + '\n'.join(logs.output))
            self.assertTrue(any('未处理异常' in l for l in lines))
            crashes = list(crash_dir.glob('crash_*.txt'))
            self.assertEqual(len(crashes), 1, '未捕获异常应落一份崩溃报告')
            text = crashes[0].read_text(encoding='utf-8')
            self.assertIn('Traceback', text)
            self.assertIn('0.1.0', text)
            self.assertIn('数据目录', text)
            self.assertIn('故意炸一下', text)
        finally:
            if old_crash is None:
                os.environ.pop('CAIGOU_CRASH_DIR', None)
            else:
                os.environ['CAIGOU_CRASH_DIR'] = old_crash
            shutil.rmtree(crash_dir, ignore_errors=True)


    def test_run_log_file_is_written_and_skipped_during_update(self):
        """运行日志落盘：data/日志/运行_YYYYMMDD.txt；更新期间一行不写。"""
        from backend import errors, path_guard

        log_dir = Path(tempfile.mkdtemp(prefix='caigou_log_'))
        old_dir = os.environ.get('CAIGOU_LOG_DIR')
        os.environ['CAIGOU_LOG_DIR'] = str(log_dir)
        root = logging.getLogger()
        saved_handlers = root.handlers[:]
        saved_level = root.level
        try:
            errors.configure_logging()
            logging.getLogger('backend').info('落盘测试 marker-1')
            files = list(log_dir.glob('运行_*.txt'))
            self.assertEqual(len(files), 1, '应按天写一个 运行_YYYYMMDD.txt')
            text = files[0].read_text(encoding='utf-8')
            self.assertIn('落盘测试 marker-1', text)
            self.assertIn('[-]', text, '格式里应带 request_id 位')
            with path_guard.update_session():
                logging.getLogger('backend').info('更新期间 marker-2')
            self.assertNotIn('更新期间 marker-2',
                             files[0].read_text(encoding='utf-8'),
                             '更新期间数据目录只允许 backup / restore，日志不能写')
        finally:
            for handler in root.handlers[:]:
                root.removeHandler(handler)
                handler.close()
            root.handlers[:] = saved_handlers
            root.setLevel(saved_level)
            if old_dir is None:
                os.environ.pop('CAIGOU_LOG_DIR', None)
            else:
                os.environ['CAIGOU_LOG_DIR'] = old_dir
            shutil.rmtree(log_dir, ignore_errors=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
