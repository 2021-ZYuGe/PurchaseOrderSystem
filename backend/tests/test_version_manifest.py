# -*- coding: utf-8 -*-
"""版本清单与灰度：paused / channel / min_version 的安装决策。

运行：运行环境\\python.exe -m unittest discover -s 程序/backend/tests -p "test_*.py" -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(HERE))

from backend.updater import UpdateResult, update_from_manifest  # noqa: E402
from backend.version_manifest import Manifest, decide, load_manifest  # noqa: E402


def manifest(**kw):
    data = {'version': '2026.12.08', 'channel': 'beta', 'paused': False,
            'min_version': '0.1.0', 'package': 'x.zip', 'sha256': 'abc'}
    data.update(kw)
    return Manifest(**data)


class VersionManifest(unittest.TestCase):
    def test_paused_blocks_beta(self):
        d = decide(manifest(paused=True), '0.1.0', 'beta')
        self.assertFalse(d.install)
        self.assertIn('暂停', d.reason)

    def test_channel_must_match(self):
        self.assertFalse(decide(manifest(channel='beta'), '0.1.0', 'stable').install)
        self.assertTrue(decide(manifest(channel='beta'), '0.1.0', 'beta').install)

    def test_version_and_min_version(self):
        self.assertFalse(decide(manifest(version='0.1.0'), '0.1.0', 'beta').install)
        self.assertFalse(decide(manifest(min_version='0.2.0'), '0.1.0', 'beta').install)
        self.assertTrue(decide(manifest(min_version='0.1.0'), '0.1.0', 'beta').install)

    def test_load_manifest_and_validation(self):
        tmp = Path(tempfile.mkdtemp())
        p = tmp / 'latest.json'
        p.write_text(json.dumps({'version': '2026.12.08', 'channel': 'beta', 'paused': True,
                                 'min_version': '0.1.0', 'package': 'x.zip'}), encoding='utf-8')
        m = load_manifest(p)
        self.assertTrue(m.paused)
        self.assertEqual(m.channel, 'beta')
        p.write_text(json.dumps({'channel': 'beta', 'package': 'x.zip'}), encoding='utf-8')
        with self.assertRaises(ValueError):
            load_manifest(p)

    def test_paused_manifest_skips_install(self):
        tmp = Path(tempfile.mkdtemp())
        program = tmp / '程序'; program.mkdir()
        (program / 'version.txt').write_text('old', encoding='utf-8')
        data = tmp / 'data'; data.mkdir()
        p = tmp / 'latest.json'
        p.write_text(json.dumps({'version': '2026.12.08', 'channel': 'beta', 'paused': True,
                                 'min_version': '0.1.0', 'package': 'x.zip'}), encoding='utf-8')
        r = update_from_manifest(program, data, p, '0.1.0', 'beta')
        self.assertIsInstance(r, UpdateResult)
        self.assertTrue(r.ok)
        self.assertEqual(r.step, 'skip')
        self.assertEqual((program / 'version.txt').read_text(encoding='utf-8'), 'old')


if __name__ == '__main__':
    unittest.main(verbosity=2)
