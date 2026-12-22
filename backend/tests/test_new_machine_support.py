# -*- coding: utf-8 -*-
"""新电脑首次启动与 Mac 兼容：缺配置/缺库自动准备、目录选择器与浏览器路径。

运行：runtime\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
"""
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))

from backend import serve  # noqa: E402
from backend.core import store  # noqa: E402
from backend.services import folder_picker  # noqa: E402


class MacFolderPickerTests(unittest.TestCase):
    def _proc(self, stdout='', returncode=0):
        p = mock.Mock()
        p.returncode = returncode
        p.stdout = stdout
        p.stderr = ''
        return p

    def test_browse_macos_selected(self):
        with mock.patch.object(folder_picker.subprocess, 'run',
                               return_value=self._proc('/Users/me/合同下载/\n')) as run:
            got = folder_picker._browse_macos('/Users/me')
        self.assertEqual(got, '/Users/me/合同下载')
        args, kwargs = run.call_args
        self.assertEqual(args[0][0], 'osascript')
        self.assertEqual(args[0][1], '-e')
        self.assertEqual(kwargs['env']['CAIGOU_PICK_START'], '/Users/me')
        self.assertTrue(kwargs['text'])

    def test_browse_macos_cancel_returns_none(self):
        with mock.patch.object(folder_picker.subprocess, 'run', return_value=self._proc('\n')):
            self.assertIsNone(folder_picker._browse_macos(None))

    def test_browse_macos_error(self):
        with mock.patch.object(folder_picker.subprocess, 'run', return_value=self._proc(returncode=1)):
            with self.assertRaises(folder_picker.FolderPickerError) as cm:
                folder_picker._browse_macos(None)
        self.assertIn('无法打开系统文件夹选择框', cm.exception.message)
        with mock.patch.object(folder_picker.subprocess, 'run', side_effect=FileNotFoundError()):
            with self.assertRaises(folder_picker.FolderPickerError) as cm:
                folder_picker._browse_macos(None)
        self.assertIn('osascript', cm.exception.message)

    def test_browse_dispatches_by_platform(self):
        with mock.patch.object(folder_picker.sys, 'platform', 'darwin'), \
                mock.patch.object(folder_picker, '_browse_macos', return_value='/Users/x') as mac:
            self.assertEqual(folder_picker.browse('/Users/x'), '/Users/x')
        mac.assert_called_once_with('/Users/x')
        with mock.patch.object(folder_picker.sys, 'platform', 'linux'):
            with self.assertRaises(folder_picker.FolderPickerError) as cm:
                folder_picker.browse()
        self.assertIn('仅支持 Windows 和 macOS', cm.exception.message)


class MacBrowserTests(unittest.TestCase):
    def _app_browser_with(self, matches):
        def fake_is_file(self):
            return any(str(self).replace('\\', '/').endswith(m) for m in matches)

        with mock.patch.object(serve.sys, 'platform', 'darwin'), \
                mock.patch.object(serve.Path, 'is_file', autospec=True, side_effect=fake_is_file):
            return serve._app_browser()

    def test_mac_chrome_path(self):
        got = self._app_browser_with(('Google Chrome.app/Contents/MacOS/Google Chrome',))
        self.assertIn('Google Chrome.app', str(got).replace('\\', '/'))

    def test_mac_edge_fallback(self):
        got = self._app_browser_with(('Microsoft Edge.app/Contents/MacOS/Microsoft Edge',))
        self.assertIn('Microsoft Edge.app', str(got).replace('\\', '/'))

    def test_mac_no_browser_falls_back_to_default(self):
        self.assertIsNone(self._app_browser_with(()))


class EmptyDatabaseTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_emptydb_')
        self.tmp = Path(self._tmp.name)
        self.db = self.tmp / 'purchase.db'
        self._patches = [
            mock.patch.object(store, 'DB_PATH', self.db),
            mock.patch.object(store, 'DATA_DIR', self.tmp),
            mock.patch.object(store, 'DATA_JS', self.tmp / 'data.js'),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def _table_count(self, table):
        with closing(sqlite3.connect(str(self.db))) as conn:
            return conn.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0]

    def test_ensure_empty_database_creates_tables_without_legacy_migration(self):
        # 即使目录里残留旧 JSON，新建空库也不应把别人机器的数据迁进来
        (self.tmp / '供应商档案.json').write_text(
            json.dumps({'供应商': [{'名称': '旧机器供应商'}]}, ensure_ascii=False), encoding='utf-8')
        (self.tmp / '产品主库.json').write_text(
            json.dumps([{'id': 'p1', '产品名称': '旧产品'}], ensure_ascii=False), encoding='utf-8')
        out = store.ensure_empty_database()
        self.assertEqual(out, str(self.db))
        self.assertTrue(self.db.is_file())
        self.assertTrue((self.tmp / 'data.js').is_file(), '空库也要重建空的 data.js 缓存')
        with closing(sqlite3.connect(str(self.db))) as conn:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            meta = dict(conn.execute('SELECT key, value FROM schema_meta'))
        for name in ('contracts', 'products', 'suppliers', 'imported_contract_files'):
            self.assertIn(name, tables)
        self.assertTrue(meta.get('legacy_import_completed'), '新电脑从头重建，不走旧 JSON 迁移')
        self.assertEqual(meta.get('schema_version'), store.SCHEMA_VERSION)
        for table in ('products', 'suppliers', 'contracts', 'supplier_profiles', 'legacy_products'):
            self.assertEqual(self._table_count(table), 0, table)
        # 后续导入脚本调用 ensure_database 时也不得再迁旧 JSON
        store.ensure_database()
        self.assertEqual(self._table_count('supplier_profiles'), 0)
        self.assertEqual(self._table_count('legacy_products'), 0)

    def test_ensure_empty_database_is_noop_when_db_exists(self):
        store.ensure_empty_database()
        with closing(sqlite3.connect(str(self.db))) as conn:
            conn.execute("INSERT INTO schema_meta(key, value) VALUES('keep', '1')")
            conn.commit()
        store.ensure_empty_database()
        with closing(sqlite3.connect(str(self.db))) as conn:
            self.assertEqual(conn.execute("SELECT value FROM schema_meta WHERE key='keep'").fetchone()[0], '1')


class OnboardingStateTests(unittest.TestCase):
    """页面触发首次配置向导依赖的扫描状态：未配置 或 全部目录不可用。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_onboard_')
        self.tmp = Path(self._tmp.name)
        self.db = self.tmp / 'purchase.db'
        self._patches = [
            mock.patch.object(store, 'DB_PATH', self.db),
            mock.patch.object(store, 'DATA_DIR', self.tmp),
            mock.patch.object(store, 'DATA_JS', self.tmp / 'data.js'),
        ]
        for p in self._patches:
            p.start()
        store.ensure_empty_database()

    def tearDown(self):
        store.set_contract_sources(None)
        store.clear_pending_cache()
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def test_unconfigured_state(self):
        store.set_contract_sources([])
        scan = store.scan_pending_contracts()
        self.assertTrue(scan['未配置'])
        self.assertFalse(scan['已配置'])
        self.assertEqual(scan['不可用目录'], [])

    def test_all_sources_unavailable_state(self):
        store.set_contract_sources([str(self.tmp / '旧电脑路径A'), str(self.tmp / '旧电脑路径B')])
        scan = store.scan_pending_contracts()
        self.assertFalse(scan['未配置'])
        self.assertTrue(scan['已配置'])
        self.assertEqual(scan['已检查目录'], [])
        self.assertEqual(len(scan['不可用目录']), 2)

    def test_partial_unavailable_state(self):
        good = self.tmp / '合同'
        good.mkdir()
        store.set_contract_sources([str(good), str(self.tmp / '旧电脑路径')])
        scan = store.scan_pending_contracts()
        self.assertFalse(scan['未配置'])
        self.assertEqual(scan['已检查目录'], [str(good)])
        self.assertEqual(len(scan['不可用目录']), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
