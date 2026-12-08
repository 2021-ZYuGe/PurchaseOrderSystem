# -*- coding: utf-8 -*-
"""快照测试：10 份典型合同的解析结果必须与基线逐字段一致。

运行（在项目根目录）：
    运行环境\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v

基线：backend/tests/baseline_contracts.json（2026-12-04 由真实管道生成，重建方法见
     backend/tests/fixtures/README.md 的「快照测试」一节）。
样本：backend/tests/fixtures/README.md。

规则：
  - 样本找不到就失败，不允许跳过——悄悄跳过等于没有测试。
  - 只读：批次管道在系统临时目录里跑，不写数据库、不写 web/。
  - 解析器给每家供应商的产品编号列表顺序不稳定（集合遍历），这里按集合比对，不比顺序。
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
TOOLS = PROJ / 'scripts'
BASELINE = HERE / 'baseline_contracts.json'
PARSER = PROJ / 'backend' / 'core' / 'contract_parser.py'
FIXTURE_DIRS = [Path.home() / 'Desktop' / '合同下载',
                Path.home() / 'Desktop' / '易快报合同下载' / '便携版' / '合同下载']

SAMPLE_DOCX = ['S26013593', 'S23003088', 'S26000844', 'S26013967', 'S24014612',
               'S25014363', 'S26007215', 'S25000971', 'S24001758']
SAMPLE_DOC = 'S26009283'


def locate(no, suffix):
    for d in FIXTURE_DIRS:
        if d.is_dir():
            for f in os.listdir(d):
                if f.startswith(no) and f.endswith(suffix):
                    return d / f
    return None


def run_pipeline(files, root):
    """在临时目录里按真实批次模式跑解析器，返回 (逐份结果, 台账记录, 产品, 供应商)。"""
    tmp = Path(tempfile.mkdtemp(prefix='caigou_snapshot_'))
    try:
        (tmp / 'web').mkdir()
        shutil.copy2(PARSER, tmp / '_工具_生成数据库.py')
        (tmp / '_清单.txt').write_text('\n'.join(map(str, files)), encoding='utf-8')
        env = dict(os.environ, CAIGOU_ONLY=str(tmp / '_清单.txt'),
                   PYTHONIOENCODING='utf-8', PYTHONHASHSEED='0')
        r = subprocess.run([sys.executable, '_工具_生成数据库.py', str(root)],
                           cwd=str(tmp), env=env, capture_output=True, timeout=900)
        if r.returncode != 0:
            raise RuntimeError('批次解析失败：%s\n%s' % (r.returncode, r.stdout.decode('gbk', 'replace')[-800:]))
        res = {x['合同号']: x for x in json.loads((tmp / 'web' / '_批次结果.json').read_text(encoding='utf-8'))}
        recs = {x['合同号']: x for x in json.loads((tmp / 'web' / '_批次合同.json').read_text(encoding='utf-8'))}
        js = (tmp / 'web' / 'data.js').read_text(encoding='utf-8')
        prods = json.loads(re.search(r'const PRODUCTS = (\[.*?\]);\n', js, re.S).group(1))
        sups = json.loads(re.search(r'const SUPPLIERS = (\[.*?\]);\n', js, re.S).group(1))
        return res, recs, prods, sups
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def contract_row(res, recs, no):
    r = res[no]
    c = recs.get(no, {})
    return {
        '结果': r['结果'],
        '原因': r.get('原因') or '',
        '供应商': r.get('供应商') or '',
        '甲方': c.get('甲方') or '',
        '正文日期': r.get('正文日期') or '',
        '签署日期': sorted(set(c.get('签署日期') or [])),
        '合同起始': c.get('合同起始') or '',
        '合同截止': c.get('合同截止') or '',
        '产品行数': r.get('产品数') if r['结果'] == '已导入' else None,
    }


def product_rows(prods, sups):
    idx = {p['id']: i for i, p in enumerate(prods)}
    owner = [set() for _ in prods]
    for s in sups:
        for k in (s.get('产品keys') or []):
            if k in idx:
                owner[idx[k]].add(s['供应商名称'])
    rows = [{'名称': p['产品名称'], '规格': p['规格'],
             '历史单价': list(p.get('历史单价') or []),
             '下单次数': p.get('下单次数'), '供应商': sorted(owner[i])}
            for i, p in enumerate(prods)]
    rows.sort(key=lambda x: (x['名称'], x['规格']))
    return rows


def load_doc_channel():
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location('docsync', str(TOOLS / '同步旧版DOC合同.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ContractSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads(BASELINE.read_text(encoding='utf-8'))
        cls.missing = []
        cls.docx = []
        for no in SAMPLE_DOCX:
            p = locate(no, '.docx')
            if p is None:
                cls.missing.append(no + '.docx')
            else:
                cls.docx.append(p)
        cls.doc = locate(SAMPLE_DOC, '.doc')
        if cls.doc is None:
            cls.missing.append(SAMPLE_DOC + '.doc')
        cls.res = cls.recs = cls.products = None
        if not cls.missing:
            cls.res, cls.recs, prods, sups = run_pipeline(cls.docx, cls.docx[0].parent)
            cls.products = product_rows(prods, sups)

    def test_00_fixtures_present(self):
        self.assertFalse(self.missing,
                         '缺样本：%s。按 S 单号去 %s 里找（见 backend/tests/fixtures/README.md）'
                         % (self.missing, [str(d) for d in FIXTURE_DIRS]))

    def test_01_contract_fields(self):
        self.assertFalse(self.missing, '缺样本，先看 test_00')
        for no in SAMPLE_DOCX:
            with self.subTest(contract=no):
                got = contract_row(self.res, self.recs, no)
                want = self.base['合同'][no]
                for k in want:
                    self.assertEqual(got.get(k), want[k], '%s 的「%s」与基线不一致' % (no, k))

    def test_02_products(self):
        self.assertFalse(self.missing, '缺样本，先看 test_00')
        self.assertEqual(len(self.products), len(self.base['产品']), '产品数（去重后）变了')
        for got, want in zip(self.products, self.base['产品']):
            with self.subTest(product=want['名称'][:14]):
                for k in ('名称', '规格', '历史单价', '下单次数', '供应商'):
                    self.assertEqual(got[k], want[k], '产品「%s」的「%s」与基线不一致' % (want['名称'], k))

    def test_03_doc_channel(self):
        self.assertFalse(self.missing, '缺样本，先看 test_00')
        d = load_doc_channel().parse_doc(str(self.doc))
        got = {'供应商': d['供应商'], '甲方': d['甲方'], '正文日期': d['主合同日期'],
               '合同起始': d['合同起始'], '合同截止': d['合同截止']}
        want = {k: self.base['合同'][SAMPLE_DOC][k] for k in got}
        for k in want:
            self.assertEqual(got[k], want[k], '`.doc` 的「%s」与基线不一致' % k)


if __name__ == '__main__':
    unittest.main(verbosity=2)
