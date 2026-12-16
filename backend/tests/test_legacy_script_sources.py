# -*- coding: utf-8 -*-
"""旧版脚本统一读取合同来源配置：无默认桌面回退、显式参数优先、空/坏配置报错。"""
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
ROOT = HERE.parents[1]
TOOLS = PROJ / 'scripts'
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(TOOLS))

from contract_sources import ContractSourcesError  # noqa: E402


def load_script(filename):
    spec = importlib.util.spec_from_file_location('legacy_script_' + filename, str(TOOLS / filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class LegacyScriptSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc_sync = load_script('同步旧版DOC合同.py')
        cls.backfill = load_script('回填合同期限.py')
        cls.profile = load_script('建立供应商档案.py')
        cls.rename = load_script('按合同正文校正供应商名.py')

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_scripts_')
        self.tmp = Path(self._tmp.name)
        self.cfg = self.tmp / '本机.json'
        self.new_dir = self.tmp / '新合同目录'
        self.old_dir = self.tmp / '旧桌面目录'
        self.explicit_dir = self.tmp / '显式目录'
        for d in (self.new_dir, self.old_dir, self.explicit_dir):
            d.mkdir()
        self.new_doc = self.new_dir / 'S26000001_新合同.doc'
        self.new_docx = self.new_dir / 'S26000002_新合同.docx'
        self.old_doc = self.old_dir / 'S26000003_旧合同.doc'
        self.explicit_doc = self.explicit_dir / 'S26000004_显式合同.doc'
        for p in (self.new_doc, self.new_docx, self.old_doc, self.explicit_doc):
            p.write_bytes(b'fake')
        self._old_env = os.environ.get('CAIGOU_CONFIG')
        os.environ['CAIGOU_CONFIG'] = str(self.cfg)

    def tearDown(self):
        if self._old_env is None:
            os.environ.pop('CAIGOU_CONFIG', None)
        else:
            os.environ['CAIGOU_CONFIG'] = self._old_env
        self._tmp.cleanup()

    def write_cfg(self, content):
        if isinstance(content, str):
            self.cfg.write_text(content, encoding='utf-8')
        elif content is None:
            if self.cfg.exists():
                self.cfg.unlink()
        else:
            self.cfg.write_text(json.dumps(content, ensure_ascii=False), encoding='utf-8')

    def test_doc_sync_reads_config_and_explicit_wins(self):
        self.write_cfg({'contract_sources': [str(self.new_dir)]})
        with mock.patch.object(self.doc_sync.sqlite_store, '_candidate_contract_dirs',
                               side_effect=AssertionError('不得回退旧默认目录')):
            got = self.doc_sync._doc_files()
        self.assertEqual(got, [str(self.new_doc)])
        got2 = self.doc_sync._doc_files([str(self.explicit_dir)])
        self.assertEqual(got2, [str(self.explicit_doc)])

    def test_doc_sync_config_errors_and_no_db_write(self):
        self.write_cfg({'contract_sources': []})
        with mock.patch.object(self.doc_sync.sqlite_store, 'ensure_database') as ensure:
            with self.assertRaises(ContractSourcesError) as cm:
                self.doc_sync.sync(quiet=True)
            ensure.assert_not_called()
        self.assertIn('未配置合同目录', str(cm.exception))
        self.write_cfg('{')
        with self.assertRaises(ContractSourcesError):
            self.doc_sync._doc_files()

    def test_doc_sync_scans_new_configured_dir_dry_run(self):
        self.write_cfg({'contract_sources': [str(self.new_dir)]})
        orig_db = self.doc_sync.sqlite_store.DB_PATH
        try:
            self.doc_sync.sqlite_store.DB_PATH = self.tmp / 'purchase.db'
            shutil.copy2(ROOT / 'data' / 'purchase.db', self.doc_sync.sqlite_store.DB_PATH)
            with mock.patch.object(self.doc_sync.sqlite_store, 'ensure_database'):
                res = self.doc_sync.sync(dry_run=True, quiet=True)
        finally:
            self.doc_sync.sqlite_store.DB_PATH = orig_db
        self.assertEqual(res['scanned'], 1, res)
        self.assertTrue(res.get('dry_run'))

    def test_backfill_resolve_dirs(self):
        self.write_cfg({'contract_sources': [str(self.new_dir)]})
        self.assertEqual(self.backfill.resolve_dirs([]), [str(self.new_dir)])
        self.assertEqual(self.backfill.resolve_dirs(['--dir=' + str(self.explicit_dir)]),
                         [str(self.explicit_dir)])
        self.assertEqual(self.backfill.resolve_dirs([str(self.explicit_dir)]),
                         [str(self.explicit_dir)])

    def test_profile_and_rename_resolve_dirs(self):
        self.write_cfg({'contract_sources': [str(self.new_dir)]})
        self.assertEqual(self.profile.resolve_dirs([]), [str(self.new_dir)])
        self.assertEqual(self.profile.resolve_dirs([str(self.explicit_dir)]), [str(self.explicit_dir)])
        self.assertEqual(self.rename.resolve_dirs(['--apply']), [str(self.new_dir)])
        self.assertEqual(self.rename.resolve_dirs([str(self.explicit_dir)]), [str(self.explicit_dir)])
        self.assertEqual(self.rename.doc_index(), {'S26000002': str(self.new_docx)})

    def test_empty_and_missing_config_explicit_errors(self):
        for writer in (
            lambda: self.write_cfg({'contract_sources': []}),
            lambda: self.write_cfg(None),
            lambda: self.write_cfg('{'),
        ):
            writer()
            for fn in (
                lambda: self.backfill.resolve_dirs([]),
                lambda: self.profile.resolve_dirs([]),
                lambda: self.rename.resolve_dirs([]),
            ):
                with self.assertRaises(ContractSourcesError) as cm:
                    fn()
                self.assertTrue(str(cm.exception))
            with self.assertRaises(ContractSourcesError):
                self.doc_sync._doc_files()

    def test_main_error_paths_do_not_touch_db(self):
        self.write_cfg({'contract_sources': []})
        for mod, argv in (
            (self.profile, ['建立供应商档案.py']),
            (self.rename, ['按合同正文校正供应商名.py']),
            (self.backfill, ['回填合同期限.py']),
        ):
            with self.subTest(script=mod.__name__):
                out = io.StringIO()
                with mock.patch.object(sys, 'argv', argv), \
                     mock.patch.object(mod.sqlite_store, 'ensure_database') as ensure, \
                     mock.patch('builtins.input', side_effect=EOFError()), \
                     redirect_stdout(out):
                    mod.main()
                ensure.assert_not_called()
                self.assertIn('未配置合同目录', out.getvalue())


if __name__ == '__main__':
    unittest.main(verbosity=2)
