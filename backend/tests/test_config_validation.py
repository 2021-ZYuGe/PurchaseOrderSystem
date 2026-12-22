# -*- coding: utf-8 -*-
"""配置校验：缺文件、坏 JSON、缺 contract_sources、空项、端口非法都要报错；空列表=未配置；合法配置能读出来。

运行：运行环境\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))

from backend.config import ConfigError, load_config  # noqa: E402


class ConfigValidation(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_cfg_')
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, content):
        p = self.tmp / '本机.json'
        p.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False),
                     encoding='utf-8')
        return p

    def test_missing_file_creates_default_skeleton(self):
        p = self.tmp / '不存在.json'
        cfg = load_config(p)
        self.assertTrue(p.is_file(), '新电脑缺配置时应自动生成默认骨架，而不是拒绝启动')
        raw = json.loads(p.read_text(encoding='utf-8'))
        self.assertEqual(raw['contract_sources'], [])
        self.assertEqual(raw['port'], 8899)
        self.assertEqual(raw['channel'], 'stable')
        self.assertTrue(raw['machine_name'])
        self.assertEqual(cfg.contract_sources, ())
        self.assertEqual(cfg.port, 8899)
        self.assertEqual(cfg.channel, 'stable')
        self.assertEqual(cfg.path, p)
        self.assertEqual(list(self.tmp.glob('*.tmp')), [], '写默认配置不得留下临时文件')

    def test_existing_file_not_overwritten_by_load(self):
        p = self.write({'contract_sources': ['D:\\合同'], 'machine_name': '旧机', 'port': 8899})
        before = p.read_text(encoding='utf-8')
        load_config(p)
        self.assertEqual(p.read_text(encoding='utf-8'), before)

    def test_config_path_is_directory(self):
        d = self.tmp / '目录.json'
        d.mkdir()
        with self.assertRaises(ConfigError) as cm:
            load_config(d)
        self.assertIn('不是文件', str(cm.exception))

    def test_bad_json(self):
        with self.assertRaises(ConfigError) as cm:
            load_config(self.write('{'))
        self.assertIn('无法解析', str(cm.exception))

    def test_missing_contract_sources(self):
        with self.assertRaises(ConfigError) as cm:
            load_config(self.write({'machine_name': '测试机'}))
        self.assertIn('contract_sources', str(cm.exception))

    def test_empty_contract_sources(self):
        cfg = load_config(self.write({'contract_sources': []}))
        self.assertEqual(cfg.contract_sources, (), '空列表是合法的“未配置”，由页面给出引导')

    def test_non_list_sources(self):
        with self.assertRaises(ConfigError) as cm:
            load_config(self.write({'contract_sources': 'C:\\x'}))
        self.assertIn('contract_sources', str(cm.exception))

    def test_bad_port(self):
        with self.assertRaises(ConfigError) as cm:
            load_config(self.write({'contract_sources': [str(self.tmp)], 'port': 'x'}))
        self.assertIn('port', str(cm.exception))

    def test_valid(self):
        p = self.write({'contract_sources': [str(self.tmp)], 'machine_name': '测试机', 'port': 8931})
        cfg = load_config(p)
        self.assertEqual(cfg.contract_sources, (str(self.tmp),))
        self.assertEqual(cfg.machine_name, '测试机')
        self.assertEqual(cfg.port, 8931)
        self.assertEqual(cfg.path, p)
        self.assertEqual(cfg.channel, 'stable')

    def test_channel_beta_and_bad_channel(self):
        cfg = load_config(self.write({'contract_sources': [str(self.tmp)], 'channel': 'beta'}))
        self.assertEqual(cfg.channel, 'beta')
        with self.assertRaises(ConfigError) as cm:
            load_config(self.write({'contract_sources': [str(self.tmp)], 'channel': 'canary'}))
        self.assertIn('channel', str(cm.exception))

    def test_env_port_override(self):
        p = self.write({'contract_sources': [str(self.tmp)], 'port': 8899})
        old = os.environ.get('CAIGOU_PORT')
        os.environ['CAIGOU_PORT'] = '8932'
        try:
            self.assertEqual(load_config(p).port, 8932)
        finally:
            if old is None:
                os.environ.pop('CAIGOU_PORT', None)
            else:
                os.environ['CAIGOU_PORT'] = old


if __name__ == '__main__':
    unittest.main(verbosity=2)
