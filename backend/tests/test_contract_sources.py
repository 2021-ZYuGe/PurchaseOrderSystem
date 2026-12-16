# -*- coding: utf-8 -*-
"""合同来源目录：共享读取、规范化/校验、写回、接口与文件夹选择契约。"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
ROOT = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(PROJ / 'scripts'))

from asgi_client import json_call  # noqa: E402
from backend.app import create_app  # noqa: E402
from backend.config import LocalConfig, load_config  # noqa: E402
from backend.core import store  # noqa: E402
from backend.errors import ApiError  # noqa: E402
from backend.services import contract_sources as cs  # noqa: E402
from backend.services import folder_picker  # noqa: E402
from contract_sources import (  # noqa: E402
    ContractSourcesError,
    get_config_path,
    load_contract_sources,
    require_contract_sources,
)


class SharedConfigReader(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_cfgread_')
        self.tmp = Path(self._tmp.name)
        self._old_env = os.environ.get('CAIGOU_CONFIG')

    def tearDown(self):
        if self._old_env is None:
            os.environ.pop('CAIGOU_CONFIG', None)
        else:
            os.environ['CAIGOU_CONFIG'] = self._old_env
        self._tmp.cleanup()

    def _write(self, content):
        p = self.tmp / '本机.json'
        p.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False),
                     encoding='utf-8')
        return p

    def test_path_precedence(self):
        envp = self.tmp / 'env.json'
        os.environ['CAIGOU_CONFIG'] = str(envp)
        self.assertEqual(Path(get_config_path()), envp.resolve() if hasattr(envp, 'resolve') else envp)
        self.assertEqual(Path(get_config_path(self.tmp / 'x.json')), (self.tmp / 'x.json').resolve())
        os.environ.pop('CAIGOU_CONFIG', None)
        self.assertTrue(get_config_path().endswith(os.path.join('config', '本机.json')))

    def test_valid_and_empty(self):
        p = self._write({'contract_sources': ['D:\\合同下载', 'E:\\合同']})
        self.assertEqual(load_contract_sources(p), ['D:\\合同下载', 'E:\\合同'])
        p2 = self._write({'contract_sources': []})
        self.assertEqual(load_contract_sources(p2), [])
        with self.assertRaises(ContractSourcesError):
            require_contract_sources(p2)

    def test_invalid_shapes(self):
        cases = [
            '{',
            '[]',
            {'machine_name': 'x'},
            {'contract_sources': 'C:\\x'},
            {'contract_sources': ['C:\\x', '   ']},
            {'contract_sources': ['C:\\x', 123]},
        ]
        for content in cases:
            with self.subTest(content=content):
                p = self._write(content)
                with self.assertRaises(ContractSourcesError) as cm:
                    load_contract_sources(p)
                self.assertTrue(str(cm.exception))

    def test_missing_file(self):
        with self.assertRaises(ContractSourcesError) as cm:
            load_contract_sources(self.tmp / '不存在.json')
        self.assertIn('不存在', str(cm.exception))


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_valsrc_')
        self.tmp = Path(self._tmp.name)
        self.a = self.tmp / '合同A'
        self.b = self.tmp / '合同B'
        self.a.mkdir()
        self.b.mkdir()
        self.file = self.tmp / '不是目录.txt'
        self.file.write_text('x', encoding='utf-8')

    def tearDown(self):
        self._tmp.cleanup()

    def _errors(self, sources):
        with self.assertRaises(ApiError) as cm:
            cs.validate_contract_sources(sources)
        e = cm.exception
        self.assertEqual(e.status, 400)
        payload = json.dumps(e.detail, ensure_ascii=False) + e.message
        self.assertIn('detail', {'detail': e.detail})
        return e, payload

    def test_normalize_helpers(self):
        self.assertEqual(cs.normalize_source('  "' + str(self.a) + '"  '), str(self.a))
        self.assertEqual(cs.normalize_source(" '" + str(self.b) + "' "), str(self.b))
        with mock.patch.dict(os.environ, {'CAIGOU_TEST_SRC': str(self.a)}):
            self.assertEqual(cs.validate_contract_sources(['%CAIGOU_TEST_SRC%']), [str(self.a)])
        expanded = cs.normalize_source('~/x')
        self.assertTrue(os.path.isabs(expanded))
        self.assertEqual(expanded, os.path.abspath(os.path.join(os.path.expanduser('~'), 'x')))

    def test_valid_normalizes_and_dedupes(self):
        got = cs.validate_contract_sources(['  "' + str(self.a) + '" ', str(self.b) + '\\'])
        self.assertEqual(got, [str(self.a), str(self.b)])

    def test_duplicate_case_insensitive(self):
        e, payload = self._errors([str(self.a), str(self.a).upper()])
        self.assertIn('duplicate_source', payload)
        self.assertEqual(e.detail['errors'][0]['index'], 1)
        self.assertNotIn(str(self.a), payload)

    def test_empty_list_and_items(self):
        e, _ = self._errors([])
        self.assertEqual(e.code, 'empty_contract_sources')
        self.assertEqual(e.detail['errors'][0]['reason'], 'empty_sources')
        e, payload = self._errors(['   '])
        self.assertEqual(e.detail['errors'][0]['reason'], 'empty_path')
        e, payload = self._errors([123])
        self.assertEqual(e.detail['errors'][0]['reason'], 'invalid_type')
        self.assertNotIn(str(self.tmp), payload)

    def test_not_found_and_not_directory(self):
        missing = self.tmp / '不存在目录'
        e, payload = self._errors([str(missing)])
        self.assertEqual(e.detail['errors'][0]['reason'], 'not_found')
        self.assertNotIn(str(missing), payload)
        e, payload = self._errors([str(self.file)])
        self.assertEqual(e.detail['errors'][0]['reason'], 'not_directory')
        self.assertNotIn(str(self.file), payload)

    def test_unreadable(self):
        with mock.patch.object(cs.os, 'scandir', side_effect=PermissionError('denied')):
            e, payload = self._errors([str(self.a)])
        self.assertEqual(e.detail['errors'][0]['reason'], 'unreadable')
        self.assertNotIn(str(self.a), payload)

    def test_forbidden_paths(self):
        prog = cs.PROGRAM_ROOT
        cases = [
            (str(Path(prog.anchor)), 'forbidden_root'),
            (str(prog), 'forbidden_program'),
            (str(prog.parent), 'forbidden_program_parent'),
            (str(prog / 'templates'), 'forbidden_program_inner'),
            (str(prog / 'templates' / '..'), 'forbidden_program'),
        ]
        for raw, want in cases:
            with self.subTest(raw=raw):
                e, payload = self._errors([raw])
                self.assertEqual(e.detail['errors'][0]['reason'], want)
                self.assertNotIn(str(prog), payload)

    def test_unc_share_root_detection(self):
        from pathlib import PureWindowsPath
        for raw in ('\\\\server\\share', '\\\\server\\share\\'):
            p = PureWindowsPath(raw)
            self.assertTrue(cs._is_fs_root(Path(p)), raw)

    def test_forbidden_symlink_or_dotdot(self):
        # 规范化后 abspath 会折叠 ..，仍必须被拦截
        prog = cs.PROGRAM_ROOT
        e, _ = self._errors([str(prog / 'templates' / '..')])
        self.assertEqual(e.detail['errors'][0]['reason'], 'forbidden_program')
        e, _ = self._errors([str(prog.parent / prog.name / 'templates')])
        self.assertEqual(e.detail['errors'][0]['reason'], 'forbidden_program_inner')


class ConfigSaveTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_save_')
        self.tmp = Path(self._tmp.name)
        self.a = self.tmp / '合同A'
        self.b = self.tmp / '合同B'
        self.a.mkdir()
        self.b.mkdir()
        self.cfg_dir = self.tmp / 'config'
        self.cfg_dir.mkdir()
        self.cfg_path = self.cfg_dir / '本机.json'
        self.cfg_path.write_text(json.dumps({
            'contract_sources': [str(self.a)],
            'machine_name': '测试机',
            'port': 8899,
            'channel': 'stable',
            'extra': {'x': 1},
        }, ensure_ascii=False), encoding='utf-8')
        self.cfg = load_config(self.cfg_path)
        self._old_env = os.environ.get('CAIGOU_CONFIG')

    def tearDown(self):
        if self._old_env is None:
            os.environ.pop('CAIGOU_CONFIG', None)
        else:
            os.environ['CAIGOU_CONFIG'] = self._old_env
        self._tmp.cleanup()

    def test_save_preserves_fields_and_format(self):
        new_cfg = cs.save_contract_sources(self.cfg, ['  "' + str(self.a) + '" ', str(self.b)])
        self.assertEqual(new_cfg.contract_sources, (str(self.a), str(self.b)))
        self.assertEqual(self.cfg.contract_sources, (str(self.a),))
        raw = json.loads(self.cfg_path.read_text(encoding='utf-8'))
        self.assertEqual(raw['contract_sources'], [str(self.a), str(self.b)])
        self.assertEqual(raw['machine_name'], '测试机')
        self.assertEqual(raw['port'], 8899)
        self.assertEqual(raw['channel'], 'stable')
        self.assertEqual(raw['extra'], {'x': 1})
        text = self.cfg_path.read_text(encoding='utf-8')
        self.assertIn('测试机', text)
        self.assertIn('\n  "contract_sources"', text)
        self.assertEqual(sorted(p.name for p in self.cfg_dir.iterdir()), ['本机.json'])
        self.assertEqual(list(self.tmp.rglob('*.bak')), [])

    def test_env_config_path_written(self):
        env_cfg = self.tmp / '环境配置.json'
        env_cfg.write_text(json.dumps({'contract_sources': [str(self.a)], 'port': 8899},
                                      ensure_ascii=False), encoding='utf-8')
        os.environ['CAIGOU_CONFIG'] = str(env_cfg)
        cfg = load_config()
        self.assertEqual(cfg.path, env_cfg)
        cs.save_contract_sources(cfg, [str(self.b)])
        self.assertEqual(json.loads(env_cfg.read_text(encoding='utf-8'))['contract_sources'],
                         [str(self.b)])

    def test_invalid_config_files_rejected(self):
        cases = [
            None,                       # 缺失
            '{',                        # JSON 损坏
            '[]',                       # 顶层非对象
            json.dumps({'contract_sources': 'C:\\x'}),
        ]
        for content in cases:
            with self.subTest(content=content):
                p = self.tmp / ('坏配置_%d.json' % abs(hash(str(content))))
                if content is not None:
                    p.write_text(content, encoding='utf-8')
                    before = p.read_text(encoding='utf-8')
                cfg = LocalConfig(contract_sources=(str(self.a),), machine_name='测试机',
                                  port=8899, path=p)
                with self.assertRaises(ApiError) as cm:
                    cs.save_contract_sources(cfg, [str(self.a)])
                e = cm.exception
                self.assertEqual(e.code, 'config_invalid')
                self.assertEqual(e.status, 409)
                self.assertNotIn(str(p), e.message)
                if content is not None:
                    self.assertEqual(p.read_text(encoding='utf-8'), before)
                    self.assertNotIn(str(p), json.dumps(e.detail, ensure_ascii=False))

    def test_write_failure_cleans_temp(self):
        before = self.cfg_path.read_text(encoding='utf-8')
        with mock.patch.object(cs.os, 'replace', side_effect=OSError('disk full')):
            with self.assertRaises(ApiError) as cm:
                cs.save_contract_sources(self.cfg, [str(self.a), str(self.b)])
        self.assertEqual(cm.exception.code, 'config_write_failed')
        self.assertEqual(cm.exception.status, 500)
        self.assertEqual(self.cfg_path.read_text(encoding='utf-8'), before)
        self.assertEqual(sorted(p.name for p in self.cfg_dir.iterdir()), ['本机.json'])
        self.assertEqual(list(self.tmp.rglob('*.bak')), [])

    def test_validation_failure_does_not_touch_file(self):
        before = self.cfg_path.read_text(encoding='utf-8')
        with self.assertRaises(ApiError) as cm:
            cs.save_contract_sources(self.cfg, [str(self.tmp / '不存在')])
        self.assertEqual(cm.exception.code, 'invalid_contract_sources')
        self.assertEqual(self.cfg_path.read_text(encoding='utf-8'), before)

    def test_existing_empty_list_config_can_save(self):
        # 手工把 contract_sources 改为 [] 后，页面上仍可通过保存添加目录
        self.cfg_path.write_text(json.dumps({'contract_sources': [], 'machine_name': '测试机',
                                             'port': 8899}, ensure_ascii=False), encoding='utf-8')
        cfg = load_config(self.cfg_path)
        new_cfg = cs.save_contract_sources(cfg, [str(self.a)])
        self.assertEqual(new_cfg.contract_sources, (str(self.a),))
        self.assertEqual(json.loads(self.cfg_path.read_text(encoding='utf-8'))['contract_sources'],
                         [str(self.a)])

    def test_sync_running_rejects_save(self):
        before = self.cfg_path.read_text(encoding='utf-8')
        with mock.patch('backend.services.legacy.sync_status', return_value={'state': 'running'}):
            with self.assertRaises(ApiError) as cm:
                cs.save_contract_sources(self.cfg, [str(self.a), str(self.b)])
        self.assertEqual(cm.exception.code, 'sync_in_progress')
        self.assertEqual(cm.exception.status, 409)
        self.assertEqual(self.cfg_path.read_text(encoding='utf-8'), before)


class SettingsApiTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_api_src_')
        self.tmp = Path(self._tmp.name)
        self.a = self.tmp / '合同A'
        self.b = self.tmp / '合同B'
        self.a.mkdir()
        self.b.mkdir()
        self._old_db = store.DB_PATH
        store.DB_PATH = self.tmp / 'purchase.db'
        shutil.copy2(ROOT / 'data' / 'purchase.db', store.DB_PATH)
        self.cfg_path = self.tmp / 'config' / '本机.json'
        self.cfg_path.parent.mkdir()
        self.cfg_path.write_text(json.dumps({
            'contract_sources': [str(self.a)],
            'machine_name': '测试机',
            'port': 8899,
        }, ensure_ascii=False), encoding='utf-8')
        self.cfg = load_config(self.cfg_path)
        self.app = create_app(self.cfg, mount_static=False)
        store.clear_pending_cache()

    def tearDown(self):
        store.DB_PATH = self._old_db
        store.set_contract_sources(None)
        store.clear_pending_cache()
        self._tmp.cleanup()

    def test_get_and_openapi(self):
        status, _, data, _ = json_call(self.app, '/api/settings/contract-sources')
        self.assertEqual(status, 200)
        self.assertEqual(data, {'configured': True, 'sources': [str(self.a)]})
        paths = self.app.openapi()['paths']
        self.assertIn('/api/settings/contract-sources', paths)
        self.assertIn('get', paths['/api/settings/contract-sources'])
        self.assertIn('put', paths['/api/settings/contract-sources'])
        self.assertIn('/api/settings/contract-sources/pick-directory', paths)
        self.assertIn('post', paths['/api/settings/contract-sources/pick-directory'])

    def test_put_applies_immediately(self):
        status, _, data, _ = json_call(self.app, '/api/settings/contract-sources', method='PUT',
                                       payload={'sources': [str(self.a), str(self.b)]})
        self.assertEqual(status, 200, data)
        self.assertEqual(data, {'configured': True, 'sources': [str(self.a), str(self.b)]})
        self.assertEqual(json.loads(self.cfg_path.read_text(encoding='utf-8'))['contract_sources'],
                         [str(self.a), str(self.b)])
        _, _, health, _ = json_call(self.app, '/api/health')
        self.assertEqual(health['contract_sources'], 2)
        _, _, info, _ = json_call(self.app, '/api/system/info')
        self.assertEqual(info['contract_sources'], 2)
        status, _, st, _ = json_call(self.app, '/api/contract_status')
        self.assertEqual(status, 200)
        self.assertTrue(st['ok'])
        self.assertEqual(st['data']['pending']['已检查目录'], [str(self.a), str(self.b)])

    def test_put_validation_errors(self):
        cases = [
            ({'sources': []}, 'empty_contract_sources'),
            ({'sources': [str(self.a), str(self.a).upper()]}, 'invalid_contract_sources'),
            ({'sources': [str(self.tmp / '不存在')]}, 'invalid_contract_sources'),
            ({'sources': [str(cs.PROGRAM_ROOT / 'templates')]}, 'invalid_contract_sources'),
            ({'sources': [str(cs.PROGRAM_ROOT.parent)]}, 'invalid_contract_sources'),
        ]
        before = self.cfg_path.read_text(encoding='utf-8')
        for payload, want_code in cases:
            with self.subTest(payload=payload):
                status, _, data, err = json_call(self.app, '/api/settings/contract-sources',
                                                 method='PUT', payload=payload)
                self.assertEqual(status, 400, data)
                self.assertIsNone(err)
                self.assertEqual(data['code'], want_code)
                self.assertIn('message', data)
                self.assertIn('detail', data)
                body = json.dumps(data, ensure_ascii=False)
                self.assertNotIn(str(self.a), body)
                self.assertNotIn(str(cs.PROGRAM_ROOT), body)
                self.assertEqual(self.cfg_path.read_text(encoding='utf-8'), before)
                self.assertEqual(self.app.state.config.contract_sources, (str(self.a),))

    def test_put_schema_errors(self):
        for payload in ({}, {'sources': 'C:\\x'}, {'sources': [123]}):
            with self.subTest(payload=payload):
                status, _, data, _ = json_call(self.app, '/api/settings/contract-sources',
                                               method='PUT', payload=payload)
                self.assertEqual(status, 400)
                self.assertIn(data['code'], ('invalid_request', 'missing_field'))

    def test_put_conflict_and_corrupt_config(self):
        with mock.patch('backend.services.legacy.sync_status', return_value={'state': 'running'}):
            status, _, data, _ = json_call(self.app, '/api/settings/contract-sources',
                                           method='PUT', payload={'sources': [str(self.b)]})
        self.assertEqual(status, 409)
        self.assertEqual(data['code'], 'sync_in_progress')
        self.assertEqual(json.loads(self.cfg_path.read_text(encoding='utf-8'))['contract_sources'],
                         [str(self.a)])
        self.cfg_path.write_text('{', encoding='utf-8')
        status, _, data, _ = json_call(self.app, '/api/settings/contract-sources',
                                       method='PUT', payload={'sources': [str(self.b)]})
        self.assertEqual(status, 409)
        self.assertEqual(data['code'], 'config_invalid')
        self.assertEqual(self.cfg_path.read_text(encoding='utf-8'), '{')
        self.assertEqual(self.app.state.config.contract_sources, (str(self.a),))

    def test_pick_directory_endpoint(self):
        with mock.patch.object(folder_picker, 'browse', return_value=str(self.b)):
            status, _, data, _ = json_call(self.app,
                                           '/api/settings/contract-sources/pick-directory',
                                           method='POST', payload={'initial_path': str(self.a)})
        self.assertEqual(status, 200)
        self.assertEqual(data, {'path': str(self.b)})

        with mock.patch.object(folder_picker, 'browse', return_value=None):
            status, _, data, _ = json_call(self.app,
                                           '/api/settings/contract-sources/pick-directory',
                                           method='POST', payload={})
        self.assertEqual(status, 200)
        self.assertEqual(data, {'path': None})

        with mock.patch.object(folder_picker, 'browse',
                               side_effect=folder_picker.FolderPickerError('无法打开系统文件夹选择框')):
            status, _, data, _ = json_call(self.app,
                                           '/api/settings/contract-sources/pick-directory',
                                           method='POST', payload={})
        self.assertEqual(status, 503)
        self.assertEqual(data['code'], 'folder_picker_unavailable')
        self.assertIn('无法打开', data['message'])

        with mock.patch.object(folder_picker, 'browse', return_value=str(cs.PROGRAM_ROOT)):
            status, _, data, _ = json_call(self.app,
                                           '/api/settings/contract-sources/pick-directory',
                                           method='POST', payload={})
        self.assertEqual(status, 400)
        self.assertEqual(data['code'], 'invalid_contract_sources')
        self.assertNotIn(str(cs.PROGRAM_ROOT), json.dumps(data, ensure_ascii=False))

    def test_pick_initial_fallback_and_busy(self):
        calls = []
        with mock.patch.object(folder_picker, 'browse',
                               side_effect=lambda p: calls.append(p) or None):
            self.assertIsNone(cs.pick_directory(self.cfg, str(self.a)))
            self.assertIsNone(cs.pick_directory(self.cfg, str(self.tmp / '不存在')))
            empty = LocalConfig(contract_sources=(), machine_name='x', port=8899, path=self.cfg_path)
            self.assertIsNone(cs.pick_directory(empty, None))
        self.assertEqual(calls[0], str(self.a))
        self.assertEqual(calls[1], str(self.a))
        desk = os.path.join(os.path.expanduser('~'), 'Desktop')
        self.assertEqual(calls[2], desk if os.path.isdir(desk) else None)

        self.assertTrue(folder_picker._LOCK.acquire(blocking=False))
        try:
            with self.assertRaises(folder_picker.FolderPickerError) as cm:
                folder_picker.browse()
            self.assertEqual(cm.exception.code, 'folder_picker_busy')
            self.assertEqual(cm.exception.status, 409)
        finally:
            folder_picker._LOCK.release()

    def test_unconfigured_get(self):
        cfg2 = LocalConfig(contract_sources=(), machine_name='测试机', port=8899,
                           path=self.cfg_path)
        app2 = create_app(cfg2, mount_static=False)
        status, _, data, _ = json_call(app2, '/api/settings/contract-sources')
        self.assertEqual(status, 200)
        self.assertEqual(data, {'configured': False, 'sources': []})


class FolderPickerCtypesTests(unittest.TestCase):
    def _fake_windll(self):
        fake = mock.MagicMock()
        ole, shell, user = mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
        fake.ole32, fake.shell32, fake.user32 = ole, shell, user
        ole.CoInitializeEx.return_value = 0
        user.GetForegroundWindow.return_value = 777
        return fake, ole, shell, user

    def test_browse_windows_selected(self):
        fake, ole, shell, user = self._fake_windll()
        captured = {}

        def browse(ptr):
            bi = ptr._obj
            captured.update(flags=bi.ulFlags, owner=bi.hwndOwner)
            return 12345

        shell.SHBrowseForFolderW.side_effect = browse

        def get_path(pidl, buf):
            buf.value = r'C:\假路径\合同'
            return 1

        shell.SHGetPathFromIDListW.side_effect = get_path
        with mock.patch.object(folder_picker.ctypes, 'windll', fake):
            got = folder_picker._browse_windows(None)
        self.assertEqual(got, r'C:\假路径\合同')
        self.assertEqual(captured['owner'], 777)
        self.assertEqual(captured['flags'],
                         folder_picker.BIF_RETURNONLYFSDIRS | folder_picker.BIF_NEWDIALOGSTYLE)
        ole.CoInitializeEx.assert_called_once()
        ole.CoUninitialize.assert_called_once()
        ole.CoTaskMemFree.assert_called_once_with(12345)

    def test_browse_with_initial_path_wraps_callback(self):
        fake, ole, shell, user = self._fake_windll()

        def browse(ptr):
            bi = ptr._obj
            self.assertTrue(bool(bi.lpfn), '带初始目录时必须传入可调用的回调指针')
            bi.lpfn(555, folder_picker.BFFM_INITIALIZED, 0, 0)
            return None

        shell.SHBrowseForFolderW.side_effect = browse
        with mock.patch.object(folder_picker.ctypes, 'windll', fake):
            self.assertIsNone(folder_picker._browse_windows(r'C:\初始目录'))
        self.assertTrue(user.SendMessageW.called)
        args = user.SendMessageW.call_args[0]
        self.assertEqual(args[0], 555)
        self.assertEqual(args[1], folder_picker.BFFM_SETSELECTIONW)
        ole.CoUninitialize.assert_called_once()

    def test_browse_windows_cancel_and_error_wrap(self):
        fake, ole, shell, _ = self._fake_windll()
        shell.SHBrowseForFolderW.return_value = None
        with mock.patch.object(folder_picker.ctypes, 'windll', fake):
            self.assertIsNone(folder_picker._browse_windows(None))
        ole.CoUninitialize.assert_called_once()
        ole.CoTaskMemFree.assert_not_called()

        with mock.patch.object(folder_picker, '_browse_windows', side_effect=RuntimeError('boom')):
            with self.assertRaises(folder_picker.FolderPickerError) as cm:
                folder_picker.browse()
        self.assertIn('无法打开系统文件夹选择框', cm.exception.message)


if __name__ == '__main__':
    unittest.main(verbosity=2)
