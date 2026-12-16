# -*- coding: utf-8 -*-
"""完整更新状态机：0 份待导入仍执行完整更新（含旧版 .doc 补录），失败不回退配置。"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))

from backend.services import legacy  # noqa: E402


class SyncFullUpdate(unittest.TestCase):
    def setUp(self):
        self._old_state = dict(legacy.SYNC_STATE)
        legacy._set_sync(state='idle', total=0, started='', finished='', message='')
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_sync_')
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        with legacy.SYNC_LOCK:
            legacy.SYNC_STATE.clear()
            legacy.SYNC_STATE.update(self._old_state)
        self._tmp.cleanup()

    def test_zero_pending_starts_and_completes_full_update(self):
        started = []

        class FakeThread:
            def __init__(self, target=None, args=(), kwargs=None, daemon=None, **kw):
                started.append((target, args))
            def start(self):
                pass

        with mock.patch.object(legacy.store, 'clear_pending_cache') as clear, \
             mock.patch.object(legacy.store, 'scan_pending_contracts',
                               return_value={'未配置': False, '已配置': True,
                                             '路径清单': [], '已检查目录': []}) as scan, \
             mock.patch.object(legacy.threading, 'Thread', FakeThread):
            res = legacy.start_sync()
        self.assertEqual(res, {'ok': True, 'total': 0})
        clear.assert_called_once()
        scan.assert_called_once()
        self.assertEqual(legacy.sync_status()['state'], 'running')
        self.assertEqual(len(started), 1)
        self.assertEqual(started[0][0], legacy._sync_worker)
        self.assertEqual(started[0][1], ([],))

        with mock.patch.object(legacy.store, 'clear_pending_cache'), \
             mock.patch.object(legacy.store, 'DATA_DIR', self.tmp), \
             mock.patch.object(legacy.store, 'export_data_js') as exported, \
             mock.patch.object(legacy, '_doc_sync', return_value={'added': 2}):
            legacy._sync_worker([])
        st = legacy.sync_status()
        self.assertEqual(st['state'], 'done')
        self.assertIn('没有需要导入的新合同', st['message'])
        self.assertIn('旧版 .doc 台账 +2 份', st['message'])
        exported.assert_called_once()

    def test_unconfigured_and_duplicate_start_rejected(self):
        with mock.patch.object(legacy.store, 'clear_pending_cache'), \
             mock.patch.object(legacy.store, 'scan_pending_contracts',
                               return_value={'未配置': True, '配置说明': '未配置合同目录'}):
            res = legacy.start_sync()
        self.assertFalse(res['ok'])
        self.assertIn('未配置', res['error'])
        self.assertNotEqual(legacy.sync_status()['state'], 'running')

        legacy._set_sync(state='running', total=1)
        with mock.patch.object(legacy.store, 'scan_pending_contracts') as scan:
            res2 = legacy.start_sync()
        self.assertFalse(res2['ok'])
        self.assertIn('正在更新中', res2['error'])
        scan.assert_not_called()

    def test_worker_import_success(self):
        fake = mock.Mock(stdout='合并完成'.encode('gbk'))
        with mock.patch.object(legacy.store, 'clear_pending_cache'), \
             mock.patch.object(legacy.store, 'DATA_DIR', self.tmp), \
             mock.patch.object(legacy.store, 'export_data_js'), \
             mock.patch.object(legacy.subprocess, 'run', return_value=fake) as run, \
             mock.patch.object(legacy, '_doc_sync', return_value={'added': 1}):
            legacy._sync_worker([{'路径': str(self.tmp / 'S1.docx'), '根': str(self.tmp)}])
        st = legacy.sync_status()
        self.assertEqual(st['state'], 'done')
        self.assertIn('导入 1 份成功', st['message'])
        self.assertIn('旧版 .doc 台账 +1 份', st['message'])
        self.assertEqual(run.call_count, 1)
        self.assertEqual(list(self.tmp.glob('_待导入清单_*.txt')), [])

    def test_worker_import_failure(self):
        fake = mock.Mock(stdout=b'parse failed\nboom\n')
        with mock.patch.object(legacy.store, 'clear_pending_cache'), \
             mock.patch.object(legacy.store, 'DATA_DIR', self.tmp), \
             mock.patch.object(legacy.store, 'export_data_js'), \
             mock.patch.object(legacy.subprocess, 'run', return_value=fake), \
             mock.patch.object(legacy, '_doc_sync', return_value={'added': 0}):
            legacy._sync_worker([{'路径': str(self.tmp / 'S1.docx'), '根': str(self.tmp)}])
        st = legacy.sync_status()
        self.assertEqual(st['state'], 'error')
        self.assertIn('导入失败', st['message'])
        self.assertNotIn('没有需要导入的新合同', st['message'])
        self.assertEqual(list(self.tmp.glob('_待导入清单_*.txt')), [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
