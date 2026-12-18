# -*- coding: utf-8 -*-
"""易快报合同下载：移植口径（纯函数）、urllib 客户端与系统内任务/接口。"""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from asgi_client import json_call  # noqa: E402
from backend.app import create_app  # noqa: E402
from backend.config import LocalConfig  # noqa: E402
from backend.services import download  # noqa: E402
from backend.services import ekb_download as ekb  # noqa: E402
from backend.services import legacy  # noqa: E402


class HelperTests(unittest.TestCase):
    def test_parse_link_and_mask(self):
        url = ('https://wx2.ekuaibao.com/xxx?accessToken=abcdef1234567890'
               '&ekbCorpId=corp123&foo=1')
        base, corp, token = ekb.parse_link(url)
        self.assertEqual(base, 'https://wx2.ekuaibao.com')
        self.assertEqual(corp, 'corp123')
        self.assertEqual(token, 'abcdef1234567890')
        masked = ekb.mask_token(url)
        self.assertIn('abcd••••7890', masked)
        self.assertNotIn('abcdef1234567890', masked)
        self.assertIn('••••', ekb.mask_token('https://x?accessToken=short'))
        self.assertEqual(ekb.parse_link(''), ('https://wx2.ekuaibao.com', '', ''))

    def test_names_and_state_filter(self):
        self.assertEqual(ekb.safe_name('a/b:c*"d?<>|e'), 'a_b_c__d____e')
        self.assertEqual(ekb.strip_suffix('合同-1793862012472-723.docx'), '合同.docx')
        self.assertEqual(ekb.strip_suffix('合同.docx'), '合同.docx')
        f = ekb.state_filter(['approving', 'paid'])
        self.assertEqual(f, '(state.in("approving","paid"))')
        self.assertEqual(len(ekb.ALL_STATES), 11)

    def test_collect_file_fields(self):
        node = {'form': {'attachments': [
            {'fileId': 'f1', 'fileName': 'a.docx', 'extra': 1},
            {'fileId': 'f2', 'name': 'b.pdf'},
            {'fileId': '', 'fileName': 'skip.docx'},
        ]}}
        acc = []
        ekb.collect_file_fields(node, acc)
        self.assertEqual(acc, [{'fileId': 'f1', 'fileName': 'a.docx'},
                               {'fileId': 'f2', 'fileName': 'b.pdf'}])

    def test_done_codes_and_record(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / 'S1_a.docx').write_bytes(b'xx')
            (p / 'S2_b.docx').write_bytes(b'')  # 0 字节不算下好
            ekb.append_record(str(p / '下载记录.csv'),
                              ['S1', 't', 'a', 'S1_a.docx', '成功', '2KB'])
            ekb.append_record(str(p / '下载记录.csv'),
                              ['S2', 't', 'b', 'S2_b.docx', '成功', '0KB'])
            ekb.append_record(str(p / '下载记录.csv'),
                              ['S3', 't', 'c', '', '失败：x', ''])
            done = ekb.load_done_codes(str(p))
            self.assertEqual(done, {'S1'})
            lines = (p / '下载记录.csv').read_text(encoding='utf-8-sig').splitlines()
            self.assertEqual(lines[0], '单号,单据标题,附件名,文件名,结果,大小')
            self.assertEqual(len(lines), 4)


class _MockEkbServer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _record(self):
        length = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(length) if length else b''
        hdrs = {k.lower(): v for k, v in self.headers.items()}
        self.server.requests.append({
            'method': self.command,
            'path': self.path,
            'headers': hdrs,
            'body': body,
        })
        return body

    def _send_json(self, obj, code=200, headers=None):
        raw = json.dumps(obj).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._record()
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path == '/api/account/v2/session':
            if qs.get('accessToken') != ['tok123'] or qs.get('corpId') != ['corp1']:
                self._send_json({'error': 'bad'}, code=401)
                return
            self._send_json({'value': {'userId': 'u1'}},
                            headers={'Set-Cookie': 'ekb-access-token=abc; Path=/'})
        elif u.path == '/api/v1/organization/staffs/me':
            self._send_json({'value': {'staff': {'name': '测试员'}}})
        elif u.path.startswith('/oss/'):
            self.send_response(200)
            self.send_header('Content-Length', '21')
            self.end_headers()
            self.wfile.write(b'PK\x03\x04 fake docx bytes!')
        else:
            self._send_json({'error': 'not found'}, code=404)

    def do_POST(self):
        body = self._record()
        u = urlparse(self.path)
        if u.path == '/api/flow/v1/flows/my':
            self._send_json({
                'count': 2,
                'items': [
                    {'flow': {'id': 'S1', 'state': 'paid'},
                     'form': {'code': 'S1', 'title': '测试合同',
                              'submitDate': int(datetime(2026, 11, 20).timestamp() * 1000),
                              'specification': {'name': '合同审批流程'}}},
                    {'flow': {'id': 'S9', 'state': 'paid'},
                     'form': {'code': 'S9', 'title': '别的模板',
                              'submitDate': int(datetime(2026, 11, 20).timestamp() * 1000),
                              'specification': {'name': '付款申请单'}}},
                ],
            })
        elif u.path == '/api/flow/v1/flows/flowId/$S1':
            self._send_json({'value': {'form': {'attachments': [
                {'fileId': 'f1', 'fileName': '测试合同-1793862012472-723.docx'},
                {'fileId': 'f2', 'fileName': '立项截图.pdf'},
            ]}}})
        elif u.path == '/api/v1/attachment/attachments/ids':
            data = json.loads(body.decode('utf-8'))
            port = self.server.server_address[1]
            items = [{'id': i, 'url': f'http://127.0.0.1:{port}/oss/{i}'}
                     for i in data.get('ids', [])]
            self._send_json({'items': items})
        else:
            self._send_json({'error': 'not found'}, code=404)


def _make_config_file(tmp: Path, sources=None):
    cfg = tmp / '本机.json'
    raw = {
        'contract_sources': sources if sources is not None else [],
        'machine_name': '测试机',
        'port': 8899,
        'channel': 'stable',
        'keep_me': 1,
    }
    cfg.write_text(json.dumps(raw, ensure_ascii=False), encoding='utf-8')
    return cfg


class _ServerTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_ekb_')
        self.tmp = Path(self._tmp.name)
        self.src = self.tmp / '旧合同'
        self.src.mkdir()
        self.dl = self.tmp / '合同下载'
        self.dl.mkdir()
        self.cfg_file = _make_config_file(self.tmp, [str(self.src)])
        self.config = LocalConfig(contract_sources=(str(self.src),), machine_name='测试机',
                                  port=8899, path=self.cfg_file, channel='stable')
        download._STATE = download._blank_state()
        download._STOP = threading.Event()
        download._THREAD = None
        legacy._set_sync(state='idle', total=0, started='', finished='', message='')

    def tearDown(self):
        deadline = time.time() + 5
        while download.is_running() and time.time() < deadline:
            time.sleep(0.05)
        download._STOP.set()
        download._STATE = download._blank_state()
        self._tmp.cleanup()

    def wait_terminal(self, timeout=15):
        deadline = time.time() + timeout
        while time.time() < deadline:
            st = download.get_status()
            if st['state'] != 'running':
                return st
            time.sleep(0.05)
        self.fail('下载任务超时未结束：%s' % json.dumps(download.get_status(), ensure_ascii=False)[:500])

    @staticmethod
    def fake_result(**kw):
        res = {
            'dry_run': False, 'downloaded': 0, 'skipped_existing': 0, 'failed': 0,
            'failed_items': [], 'failed_codes': [], 'no_attachment': 0,
            'keyword_skipped': 0, 'targets': 0, 'stopped': False,
        }
        res.update(kw)
        return res


class FullDownloadFlowTests(_ServerTestBase):
    def test_full_flow_with_fake_server_and_auto_import(self):
        from backend.services.download import get_settings, start_job, get_status
        from backend import schemas

        server = HTTPServer(('127.0.0.1', 0), _MockEkbServer)
        server.requests = []
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            url = f'http://127.0.0.1:{port}/page?accessToken=tok123&ekbCorpId=corp1'
            req = schemas.DownloadStartRequest(
                url=url, remember_url=True, out_dir=str(self.dl),
                template='合同审批流程', keyword='合同', scope='all',
                since='', delay=0.2, limit=0, codes='', refresh=False,
                dry_run=False)
            with mock.patch.object(legacy, 'start_sync',
                                   return_value={'ok': True, 'total': 1}) as start_sync, \
                 mock.patch.object(legacy, 'sync_status',
                                   return_value={'state': 'done', 'message': '导入 1 份成功'}):
                new_cfg, status = start_job(self.config, req)
                self.assertIsNot(new_cfg, self.config)
                st = self.wait_terminal()
            start_sync.assert_called_once()
            self.assertEqual(st['state'], 'done', st)
            self.assertEqual(st['error'], '')
            self.assertEqual(st['downloaded'], 1)
            self.assertEqual(st['failed'], 0)
            self.assertEqual(st['keyword_skipped'], 0)
            self.assertEqual(st['no_attachment'], 0)
            self.assertEqual(st['detail_total'], 1)
            self.assertEqual(st['file_total'], 1)
            self.assertEqual(st['percent'], 100)
            self.assertEqual(st['import_state'], 'done')
            self.assertEqual(st['import_message'], '导入 1 份成功')
            self.assertIn('导入 1 份成功', st['message'])

            out_file = self.dl / 'S1_测试合同.docx'
            self.assertTrue(out_file.is_file())
            self.assertEqual(out_file.read_bytes(), b'PK\x03\x04 fake docx bytes!')
            csv_lines = (self.dl / '下载记录.csv').read_text(encoding='utf-8-sig').splitlines()
            self.assertEqual(csv_lines[0], '单号,单据标题,附件名,文件名,结果,大小')
            self.assertIn('S1', csv_lines[1])
            self.assertIn('S1_测试合同.docx', csv_lines[1])
            self.assertIn('成功', csv_lines[1])

            # 保存配置：保留原字段、自动追加下载目录、记住链接
            raw = json.loads(self.cfg_file.read_text(encoding='utf-8'))
            self.assertEqual(raw['keep_me'], 1)
            self.assertIn(str(self.dl), raw['contract_sources'])
            self.assertIn(str(self.src), raw['contract_sources'])
            self.assertEqual(raw['ekb_download']['url'], url)
            self.assertEqual(raw['ekb_download']['applied_keyword'], '合同')

            # 页面设置里链接打码
            pub = get_settings(new_cfg)
            self.assertTrue(pub['has_saved_url'])
            self.assertNotIn('tok123', pub['saved_url_masked'])
            self.assertIn('••••', pub['saved_url_masked'])

            # 记录请求头：带 accesstoken；OSS 下载不带 content-type
            flow_reqs = [r for r in server.requests if r['path'].startswith('/api/flow/v1/flows/my')]
            self.assertTrue(flow_reqs)
            self.assertEqual(flow_reqs[0]['headers'].get('accesstoken'), 'tok123')
            self.assertEqual(flow_reqs[0]['headers'].get('corpid'), 'corp1')
            oss_reqs = [r for r in server.requests if r['path'].startswith('/oss/')]
            self.assertTrue(oss_reqs)
            self.assertNotIn('content-type', oss_reqs[0]['headers'])
        finally:
            server.shutdown()
            server.server_close()

    def test_auto_import_real_start_sync_not_blocked_by_download_job(self):
        """自动导入要走真实 legacy.start_sync：下载任务自身 state=running 时不能被它自己拦住。"""
        from backend import schemas
        from backend.services.download import start_job

        def fake_exec(params, reporter):
            reporter.counts['downloaded'] = 1
            reporter.push_counts()
            return self.fake_result(downloaded=1)

        fake_proc = mock.Mock(stdout='合并完成'.encode('gbk'))
        with mock.patch.object(download, '_execute_download', side_effect=fake_exec), \
             mock.patch.object(legacy.store, 'clear_pending_cache'), \
             mock.patch.object(legacy.store, 'scan_pending_contracts',
                               return_value={'未配置': False, '已配置': True,
                                             '路径清单': [{'路径': str(self.dl / 'S1_测试合同.docx'),
                                                         '根': str(self.dl)}],
                                             '已检查目录': []}) as scan, \
             mock.patch.object(legacy.store, 'DATA_DIR', self.tmp), \
             mock.patch.object(legacy.store, 'export_data_js'), \
             mock.patch.object(legacy, '_doc_sync', return_value={'added': 0}), \
             mock.patch.object(legacy.subprocess, 'run', return_value=fake_proc):
            start_job(self.config, schemas.DownloadStartRequest(
                url='https://x/page?accessToken=t&ekbCorpId=c', out_dir=str(self.dl)))
            st = self.wait_terminal()
        scan.assert_called_once()
        self.assertEqual(st['state'], 'done', st)
        self.assertEqual(st['downloaded'], 1)
        self.assertEqual(st['import_state'], 'done', st)
        self.assertEqual(st['import_message'], '导入 1 份成功')
        self.assertIn('下载完成并已导入', st['message'])

    def test_start_validation_and_mutual_exclusion(self):
        from backend import schemas
        from backend.services.download import start_job, stop_job, is_running
        from backend.errors import ApiError

        with self.assertRaises(ApiError) as cm:
            start_job(self.config, schemas.DownloadStartRequest(url='', out_dir=str(self.dl)))
        self.assertEqual(cm.exception.status, 400)
        self.assertEqual(cm.exception.code, 'empty_link')

        with self.assertRaises(ApiError) as cm:
            start_job(self.config, schemas.DownloadStartRequest(
                url='https://x/page?foo=1', out_dir=str(self.dl)))
        self.assertEqual(cm.exception.code, 'invalid_link')

        with self.assertRaises(ApiError) as cm:
            start_job(self.config, schemas.DownloadStartRequest(
                url='https://x/page?accessToken=t&ekbCorpId=c', out_dir=str(self.dl),
                since='2026/01/01'))
        self.assertEqual(cm.exception.code, 'invalid_since')

        # 同步运行中禁止开始下载
        with mock.patch.object(legacy, 'sync_status', return_value={'state': 'running'}):
            with self.assertRaises(ApiError) as cm:
                start_job(self.config, schemas.DownloadStartRequest(
                    url='https://x/page?accessToken=t&ekbCorpId=c', out_dir=str(self.dl)))
            self.assertEqual(cm.exception.code, 'sync_running')

        # 下载运行中：重复开始被拒、同步被拒、stop 后进入 stopped
        gate = threading.Event()

        def blocking_exec(params, reporter):
            reporter.update(stage='details', percent=10, stage_label='正在检查单据详情 0/1')
            reporter.log('测试阻塞中')
            reporter.counts['downloaded'] = 2
            reporter.counts['skipped_existing'] = 1
            reporter.push_counts()
            while not gate.is_set():
                if reporter.stop_event.wait(0.05):
                    raise ekb.Stopped()
            return self.fake_result(downloaded=2, skipped_existing=1, stopped=True)

        with mock.patch.object(download, '_execute_download', side_effect=blocking_exec):
            start_job(self.config, schemas.DownloadStartRequest(
                url='https://x/page?accessToken=t&ekbCorpId=c', out_dir=str(self.dl),
                remember_url=False, delay=0.2))
            deadline = time.time() + 5
            while time.time() < deadline and not download.get_status()['logs']:
                time.sleep(0.02)
            self.assertTrue(is_running())
            with self.assertRaises(ApiError) as cm:
                start_job(self.config, schemas.DownloadStartRequest(
                    url='https://x/page?accessToken=t&ekbCorpId=c', out_dir=str(self.dl)))
            self.assertEqual(cm.exception.status, 409)
            self.assertEqual(cm.exception.code, 'download_running')

            res = legacy.start_sync()
            self.assertFalse(res['ok'])
            self.assertIn('正在下载', res['error'])

            st = stop_job()
            self.assertTrue(st['state'] == 'running')
            st = self.wait_terminal()
            self.assertEqual(st['state'], 'stopped')
            self.assertIn('已停止', st['message'])
            self.assertIn('数据更新页', st['message'])
            self.assertEqual(st['result']['downloaded'], 2)
            self.assertEqual(st['import_state'], 'skipped')
            gate.set()

        # 未勾选记住：运行后清除已保存链接
        raw_before = json.loads(self.cfg_file.read_text(encoding='utf-8'))
        raw_before['ekb_download']['url'] = 'https://x/page?accessToken=old&ekbCorpId=c'
        self.cfg_file.write_text(json.dumps(raw_before, ensure_ascii=False), encoding='utf-8')
        with mock.patch.object(download, '_execute_download',
                               side_effect=lambda params, reporter: self.fake_result()):
            start_job(self.config, schemas.DownloadStartRequest(
                url=None, remember_url=False, out_dir=str(self.dl)))
            st = self.wait_terminal()
        self.assertEqual(st['state'], 'done')
        raw_after = json.loads(self.cfg_file.read_text(encoding='utf-8'))
        self.assertNotIn('url', raw_after['ekb_download'])
        self.assertFalse(raw_after['ekb_download']['remember_url'])


class ApiTests(_ServerTestBase):
    def setUp(self):
        super().setUp()
        self.app = create_app(self.config, mount_static=False)

    def test_settings_status_and_start_api(self):
        status, _, data, err = json_call(self.app, '/api/download/settings')
        self.assertIsNone(err)
        self.assertEqual(status, 200)
        self.assertFalse(data['has_saved_url'])
        self.assertEqual(data['out_dir'], str(self.src))
        self.assertEqual(data['scope'], 'all')
        self.assertEqual(data['delay'], 1.0)

        # 缺少链接
        status, _, data, err = json_call(self.app, '/api/download/start',
                                        method='POST', payload={'out_dir': str(self.dl)})
        self.assertEqual(status, 400)
        self.assertEqual(data['code'], 'empty_link')

        # 正常开始（执行体打桩，不联网、不导入）
        with mock.patch.object(download, '_execute_download',
                               side_effect=lambda params, reporter: self.fake_result(dry_run=True, targets=1)):
            status, _, data, err = json_call(
                self.app, '/api/download/start', method='POST',
                payload={'url': 'https://x/page?accessToken=secret9999&ekbCorpId=corp1',
                         'remember_url': True, 'out_dir': str(self.dl),
                         'keyword': '', 'scope': 'paid', 'since': '2026-10-01',
                         'delay': 0.5, 'limit': 5, 'codes': 'S1,S2',
                         'refresh': True, 'dry_run': True})
            self.assertEqual(status, 200, data)
            self.assertEqual(data['state'], 'running')
        st = self.wait_terminal()
        self.assertEqual(st['state'], 'done')
        self.assertIn('只列清单', st['message'])

        status, _, data, err = json_call(self.app, '/api/download/settings')
        self.assertTrue(data['has_saved_url'])
        self.assertNotIn('secret9999', data['saved_url_masked'])
        self.assertEqual(data['scope'], 'paid')
        self.assertEqual(data['keyword'], '')
        self.assertEqual(data['since'], '2026-10-01')
        self.assertTrue(data['refresh'])
        self.assertTrue(data['dry_run'])
        self.assertEqual(data['limit'], 5)
        self.assertEqual(data['delay'], 0.5)
        self.assertEqual(data['codes'], 'S1,S2')
        self.assertEqual(data['out_dir'], str(self.dl))

        # 来源目录已自动追加
        status, _, srcs, err = json_call(self.app, '/api/settings/contract-sources')
        self.assertEqual(status, 200)
        self.assertIn(str(self.dl), srcs['sources'])
        self.assertIn(str(self.src), srcs['sources'])

        status, _, stdata, err = json_call(self.app, '/api/download/status')
        self.assertEqual(status, 200)
        self.assertEqual(stdata['state'], 'done')
        self.assertIsNotNone(stdata['result'])
        self.assertTrue(stdata['result']['dry_run'])

        # 停止空闲任务：原样返回
        status, _, data, err = json_call(self.app, '/api/download/stop', method='POST',
                                        payload={})
        self.assertEqual(status, 200)
        self.assertEqual(data['state'], 'done')


if __name__ == '__main__':
    unittest.main()
