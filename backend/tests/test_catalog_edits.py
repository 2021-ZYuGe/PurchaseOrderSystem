# -*- coding: utf-8 -*-
"""数据总览的编辑能力：供应商改名/合并/档案、产品编辑/合并/图片、合同台账字段。

运行：runtime\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
"""
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from asgi_client import json_call, make_config  # noqa: E402
from backend.app import create_app  # noqa: E402
from backend.core import store  # noqa: E402


class CatalogEditTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='caigou_catalog_edit_')
        self.tmp = Path(self._tmp.name)
        self.db = self.tmp / 'purchase.db'
        shutil.copy2(ROOT / 'data' / 'purchase.db', self.db)
        self._patches = [
            mock.patch.object(store, 'DB_PATH', self.db),
            mock.patch.object(store, 'DATA_DIR', self.tmp),
            mock.patch.object(store, 'DATA_JS', self.tmp / 'data.js'),
            mock.patch.object(store, 'BACKUP_DIR', self.tmp / 'backups'),
        ]
        for patch in self._patches:
            patch.start()

    def tearDown(self):
        for patch in reversed(self._patches):
            patch.stop()
        self._tmp.cleanup()

    def q(self, sql, params=()):
        with store.session() as conn:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]

    def q1(self, sql, params=()):
        rows = self.q(sql, params)
        return rows[0] if rows else None

    def write_history_json(self, supplier_name):
        (self.tmp / '合同提取记录.json').write_text(json.dumps([
            {'合同号': 'T0001', '文件夹': 'T', '文件名': 'T0001.docx', '供应商': supplier_name,
             '产品名称': '测试产品', '规格': '规格A', '数量': '1', '单价': '10', '总金额': '10',
             '备注': '', '付款方式': '', '图片': ''},
        ], ensure_ascii=False, indent=1), encoding='utf-8')
        (self.tmp / '供应商主合同信息.json').write_text(json.dumps({
            '合同记录': [{'合同号': 'T0001', '文件名': 'T0001.docx', '供应商': supplier_name,
                        '主合同日期': '2025-01-01', '签署日期': ['2025-01-02'],
                        '有订购清单页': False, '订购清单起始段': None}],
            '供应商主合同': [{'供应商': supplier_name, '最新主合同日期': '2025-01-01',
                           '合同号': 'T0001', '文件名': 'T0001.docx', '合同份数': 1}],
        }, ensure_ascii=False, indent=1), encoding='utf-8')
        (self.tmp / '供应商档案.json').write_text(json.dumps({
            '供应商': [{'名称': supplier_name, '联系人': '测试', '电话': '', '对公账号': ''}],
        }, ensure_ascii=False, indent=1), encoding='utf-8')
        with store.session(write=True) as conn:
            store._set_meta(conn, 'history_source_signature', store._history_source_signature())

    def test_supplier_rename_full_chain_and_history_json(self):
        old = self.q1(
            'SELECT s.name FROM suppliers s '
            'WHERE EXISTS (SELECT 1 FROM contracts c WHERE c.supplier_name=s.name) '
            'AND EXISTS (SELECT 1 FROM product_supplier_names n WHERE n.supplier_name=s.name) '
            'AND EXISTS (SELECT 1 FROM supplier_profiles p WHERE p.name=s.name) '
            'AND EXISTS (SELECT 1 FROM historical_order_items h WHERE h.supplier_name=s.name) '
            'LIMIT 1')['name']
        new = '改名测试专用供应商名称'
        while self.q1('SELECT 1 x FROM suppliers WHERE name=?', (new,)):
            new += '甲'
        self.assertNotIn(old, new)
        self.write_history_json(old)
        with store.session(write=True) as conn:
            store._set_meta(conn, 'history_source_signature', store._history_source_signature())
        store.save_contract_term(old, '2025-01-01', '2025-12-31', '测试期限')
        before = {
            'contracts': self.q1('SELECT COUNT(*) n FROM contracts WHERE supplier_name=?', (old,))['n'],
            'history': self.q1('SELECT COUNT(*) n FROM historical_order_items WHERE supplier_name=?', (old,))['n'],
            'products': self.q1('SELECT COUNT(*) n FROM product_supplier_names WHERE supplier_name=?', (old,))['n'],
        }
        res = store.save_supplier_edit(old, new)
        self.assertEqual(res, {'name': new, 'merged': False, 'changed': True})

        self.assertIsNone(self.q1('SELECT 1 x FROM suppliers WHERE name=?', (old,)))
        self.assertIsNotNone(self.q1('SELECT 1 x FROM suppliers WHERE name=?', (new,)))
        for table, key in (('contracts', 'supplier_name'),
                           ('historical_order_items', 'supplier_name'),
                           ('supplier_main_contracts', 'supplier_name'),
                           ('product_supplier_names', 'supplier_name'),
                           ('supplier_profiles', 'name'),
                           ('supplier_contract_terms', 'supplier_name')):
            self.assertEqual(self.q1('SELECT COUNT(*) n FROM %s WHERE %s=?' % (table, key), (old,))['n'], 0,
                             '%s 里还有旧名' % table)
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM contracts WHERE supplier_name=?', (new,))['n'],
                         before['contracts'])
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM historical_order_items WHERE supplier_name=?', (new,))['n'],
                         before['history'])
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM product_supplier_names WHERE supplier_name=?', (new,))['n'],
                         before['products'])
        term = self.q1('SELECT * FROM supplier_contract_terms WHERE supplier_name=?', (new,))
        self.assertEqual(term['end_date'], '2025-12-31')
        self.assertEqual(self.q1('SELECT COUNT(DISTINCT product_id) n FROM product_supplier_names '
                                 'WHERE supplier_name=?', (new,))['n'], before['products'])

        hist = json.loads((self.tmp / '合同提取记录.json').read_text(encoding='utf-8'))
        self.assertTrue(all(item.get('供应商') == new for item in hist))
        main = json.loads((self.tmp / '供应商主合同信息.json').read_text(encoding='utf-8'))
        self.assertTrue(all(item.get('供应商') == new
                            for item in main['合同记录'] + main['供应商主合同']))
        archive = json.loads((self.tmp / '供应商档案.json').read_text(encoding='utf-8'))
        self.assertTrue(all(item.get('名称') == new for item in archive['供应商']))
        data_js = (self.tmp / 'data.js').read_text(encoding='utf-8')
        self.assertIn(new, data_js)
        self.assertNotIn(old, data_js)
        backups = list((self.tmp / 'backups').glob('purchase_*_edit_supplier.db'))
        self.assertEqual(len(backups), 1)

        # 模拟下次启动：签名变化会从 JSON 回导，改名不应被旧名写回
        store.ensure_database()
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM contracts WHERE supplier_name=?', (old,))['n'], 0)
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM historical_order_items WHERE supplier_name=?', (old,))['n'], 0)
        self.assertGreaterEqual(self.q1('SELECT COUNT(*) n FROM contracts WHERE supplier_name=?', (new,))['n'], 1)

    def test_supplier_merge_into_existing(self):
        rows = self.q(
            "SELECT s.name, (SELECT COUNT(*) FROM contracts c WHERE c.supplier_name=s.name) nc, "
            "(SELECT COUNT(*) FROM product_supplier_names n WHERE n.supplier_name=s.name) np "
            "FROM suppliers s WHERE nc>0 AND np>0 AND EXISTS "
            "(SELECT 1 FROM supplier_profiles p WHERE p.name=s.name) ORDER BY nc DESC LIMIT 2")
        self.assertEqual(len(rows), 2)
        target, source = rows[0]['name'], rows[1]['name']
        self.write_history_json(source)
        with store.session(write=True) as conn:
            store._set_meta(conn, 'history_source_signature', store._history_source_signature())
        target_contracts = self.q1('SELECT COUNT(*) n FROM contracts WHERE supplier_name=?', (target,))['n']
        source_contracts = self.q1('SELECT COUNT(*) n FROM contracts WHERE supplier_name=?', (source,))['n']
        target_products = self.q1("SELECT COUNT(*) n FROM supplier_products sp JOIN suppliers s ON s.id=sp.supplier_id "
                                  "WHERE s.name=?", (target,))['n']
        source_products = self.q1("SELECT COUNT(*) n FROM supplier_products sp JOIN suppliers s ON s.id=sp.supplier_id "
                                  "WHERE s.name=?", (source,))['n']
        source_profile = self.q1('SELECT * FROM supplier_profiles WHERE name=? ORDER BY id LIMIT 1', (source,))
        target_profile = self.q1('SELECT * FROM supplier_profiles WHERE name=? ORDER BY id LIMIT 1', (target,))
        store.save_contract_term(source, '2025-01-01', '2099-12-31', '源期限')
        store.save_contract_term(target, '2024-01-01', '2025-06-30', '目标期限')

        res = store.save_supplier_edit(source, target, {'contact': '合并联系人'})
        self.assertTrue(res['merged'])
        self.assertEqual(res['name'], target)
        self.assertIsNone(self.q1('SELECT 1 x FROM suppliers WHERE name=?', (source,)))
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM contracts WHERE supplier_name=?', (source,))['n'], 0)
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM contracts WHERE supplier_name=?', (target,))['n'],
                         target_contracts + source_contracts)
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM product_supplier_names WHERE supplier_name=?', (source,))['n'], 0)
        # 原来的 product_supplier_names 条目全部转到目标名下，且同一产品不重复
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM product_supplier_names WHERE supplier_name=?', (target,))['n'],
                         len(self.q('SELECT DISTINCT product_id FROM product_supplier_names '
                                    'WHERE supplier_name=?', (target,))))
        merged_products = self.q1("SELECT COUNT(DISTINCT product_id) n FROM supplier_products sp "
                                  "JOIN suppliers s ON s.id=sp.supplier_id WHERE s.name=?", (target,))['n']
        # 目标产品关系至少包含目标原来的全部；源有新产品关系时应并过来
        self.assertGreaterEqual(merged_products, max(target_products, source_products))
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM supplier_products sp JOIN suppliers s ON s.id=sp.supplier_id '
                                 'WHERE s.name=?', (source,))['n'], 0)
        profile = self.q1('SELECT * FROM supplier_profiles WHERE name=? ORDER BY id LIMIT 1', (target,))
        self.assertEqual(profile['contact'], '合并联系人')
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM supplier_profiles WHERE name=?', (source,))['n'], 0)
        if not (target_profile or {}).get('credit_code') and source_profile.get('credit_code'):
            self.assertEqual(profile['credit_code'], source_profile['credit_code'])
        self.assertEqual(self.q1('SELECT end_date FROM supplier_contract_terms WHERE supplier_name=?', (target,))
                         ['end_date'], '2099-12-31')
        self.assertIsNone(self.q1('SELECT 1 x FROM supplier_contract_terms WHERE supplier_name=?', (source,)))
        hist = json.loads((self.tmp / '合同提取记录.json').read_text(encoding='utf-8'))
        self.assertTrue(all(item.get('供应商') == target for item in hist))
        self.assertGreaterEqual(len(list((self.tmp / 'backups').glob('purchase_*_edit_supplier.db'))), 1)

    def test_supplier_profile_update_without_touching_last_sign(self):
        name = self.q1('SELECT s.name FROM suppliers s WHERE NOT EXISTS '
                       '(SELECT 1 FROM supplier_profiles p WHERE p.name=s.name) LIMIT 1')['name']
        store.save_supplier_edit(name, name, {'contact': '新联系人', 'tel': '13800000000'})
        profile = self.q1('SELECT * FROM supplier_profiles WHERE name=?', (name,))
        self.assertEqual(profile['contact'], '新联系人')
        self.assertEqual(profile['tel'], '13800000000')
        self.assertEqual(profile['last_sign'], '')
        self.assertEqual(self.q1('SELECT phone FROM suppliers WHERE name=?', (name,))['phone'], '13800000000')

        with_profile = self.q1('SELECT p.name, p.last_sign FROM supplier_profiles p '
                               'JOIN suppliers s ON s.name=p.name ORDER BY p.id LIMIT 1')
        before_sign = with_profile['last_sign']
        store.save_supplier_edit(with_profile['name'], with_profile['name'], {'wechat': 'wx_test'})
        after = self.q1('SELECT last_sign, wechat FROM supplier_profiles WHERE name=? ORDER BY id LIMIT 1',
                        (with_profile['name'],))
        self.assertEqual(after['last_sign'], before_sign)
        self.assertEqual(after['wechat'], 'wx_test')

    def test_product_edit_rename_links_prices_aliases_and_json(self):
        row = self.q1(
            "SELECT p.code, p.name, p.spec, p.order_count, p.image FROM products p "
            "WHERE EXISTS (SELECT 1 FROM contract_item_prices ci WHERE ci.product_name=p.name AND ci.spec=p.spec) "
            "LIMIT 1")
        code, old_name, old_spec = row['code'], row['name'], row['spec']
        suppliers = [r['supplier_name'] for r in self.q(
            'SELECT psn.supplier_name FROM product_supplier_names psn JOIN products p ON p.id=psn.product_id '
            'WHERE p.code=? ORDER BY psn.position', (code,))]
        aliases = [r['alias'] for r in self.q(
            'SELECT a.alias FROM product_aliases a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (code,))]
        images = [row['image']] + [r['filename'] for r in self.q(
            'SELECT a.filename FROM product_alternative_images a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (code,))]
        self.write_history_json('供应商X')
        (self.tmp / '合同提取记录.json').write_text(json.dumps([
            {'合同号': 'T0001', '文件夹': 'T', '文件名': 'T0001.docx', '供应商': '供应商X',
             '产品名称': old_name, '规格': old_spec, '数量': '1', '单价': '10', '总金额': '10',
             '备注': '', '付款方式': '', '图片': ''},
        ], ensure_ascii=False, indent=1), encoding='utf-8')
        with store.session(write=True) as conn:
            store._set_meta(conn, 'history_source_signature', store._history_source_signature())
        item_before = self.q1('SELECT COUNT(*) n FROM contract_item_prices WHERE product_name=? AND spec=?',
                              (old_name, old_spec))['n']
        self.assertGreaterEqual(item_before, 1)
        prices_before = [r['price'] for r in self.q(
            'SELECT price FROM product_prices pp JOIN products p ON p.id=pp.product_id '
            'WHERE p.code=? ORDER BY pp.position', (code,))]

        new_name, new_spec = old_name + '-改名测试', old_spec + '-新规格'
        res = store.save_product_edit(code, new_name, new_spec, aliases + ['新别名'], ['新分类'],
                                      suppliers, row['image'], images[1:])
        self.assertEqual(res, {'code': code, 'merged': False, 'merged_from': None})

        product = self.q1('SELECT * FROM products WHERE code=?', (code,))
        self.assertEqual((product['name'], product['spec']), (new_name, new_spec))
        self.assertEqual(product['order_count'], row['order_count'])
        new_aliases = [r['alias'] for r in self.q(
            'SELECT a.alias FROM product_aliases a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (code,))]
        self.assertIn('新别名', new_aliases)
        self.assertIn(old_name, new_aliases)
        self.assertEqual([r['category'] for r in self.q(
            'SELECT c.category FROM product_categories c JOIN products p ON p.id=c.product_id '
            'WHERE p.code=?', (code,))], ['新分类'])
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM contract_item_prices WHERE product_name=? AND spec=?',
                                 (old_name, old_spec))['n'], 0)
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM contract_item_prices WHERE product_name=? AND spec=?',
                                 (new_name, new_spec))['n'], item_before)
        self.assertEqual([float(r['price']) for r in self.q(
            'SELECT price FROM product_prices pp JOIN products p ON p.id=pp.product_id '
            'WHERE p.code=? ORDER BY pp.position', (code,))], prices_before)
        hist = json.loads((self.tmp / '合同提取记录.json').read_text(encoding='utf-8'))
        self.assertEqual([item['产品名称'] for item in hist], [new_name])
        self.assertEqual([item['规格'] for item in hist], [new_spec])
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM historical_order_items WHERE product_name=?',
                                 (old_name,))['n'], 0)

        # 图片只能是该产品已有图片，且主图不能清空
        with self.assertRaises(ValueError):
            store.save_product_edit(code, new_name, new_spec, [], [], suppliers, '不存在.png', [])
        with self.assertRaises(ValueError):
            store.save_product_edit(code, new_name, new_spec, [], [], suppliers, '', [])
        self.assertEqual(self.q1('SELECT name FROM products WHERE code=?', (code,))['name'], new_name)
        self.assertTrue(list((self.tmp / 'backups').glob('purchase_*_edit_product.db')))

    def test_product_image_switch_and_api_fields(self):
        row = self.q1(
            "SELECT p.code, p.name, p.spec, p.image FROM products p "
            "WHERE p.image<>'' AND (SELECT COUNT(*) FROM product_alternative_images a "
            "WHERE a.product_id=p.id)>=2 LIMIT 1")
        code = row['code']
        alts = [r['filename'] for r in self.q(
            'SELECT a.filename FROM product_alternative_images a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (code,))]
        suppliers = [r['supplier_name'] for r in self.q(
            'SELECT psn.supplier_name FROM product_supplier_names psn JOIN products p ON p.id=psn.product_id '
            'WHERE p.code=? ORDER BY psn.position', (code,))]
        new_primary = alts[0]
        rest = alts[1:] + [row['image']]
        store.save_product_edit(code, row['name'], row['spec'], [], [], suppliers, new_primary, rest,
                                backup=False)
        after = self.q1('SELECT image FROM products WHERE code=?', (code,))
        self.assertEqual(after['image'], new_primary)
        saved_alts = [r['filename'] for r in self.q(
            'SELECT a.filename FROM product_alternative_images a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (code,))]
        self.assertEqual(saved_alts, rest)

    def test_product_merge_into_existing(self):
        a = self.q1(
            "SELECT p.code, p.name, p.spec, p.order_count, p.image FROM products p "
            "WHERE EXISTS (SELECT 1 FROM product_prices pp WHERE pp.product_id=p.id) "
            "ORDER BY p.order_count DESC LIMIT 1")
        b = self.q1(
            "SELECT p.code, p.name, p.spec, p.order_count, p.image FROM products p "
            "WHERE p.code<>? AND p.name<>? LIMIT 1", (a['code'], a['name']))
        a_suppliers = [r['supplier_name'] for r in self.q(
            'SELECT psn.supplier_name FROM product_supplier_names psn JOIN products p ON p.id=psn.product_id '
            'WHERE p.code=? ORDER BY psn.position', (a['code'],))]
        a_alts = [r['filename'] for r in self.q(
            'SELECT a.filename FROM product_alternative_images a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (a['code'],))]
        a_prices = [r['price'] for r in self.q(
            'SELECT price FROM product_prices pp JOIN products p ON p.id=pp.product_id '
            'WHERE p.code=? ORDER BY pp.position', (a['code'],))]
        b_aliases = [r['alias'] for r in self.q(
            'SELECT a.alias FROM product_aliases a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (b['code'],))]
        b_categories = [r['category'] for r in self.q(
            'SELECT c.category FROM product_categories c JOIN products p ON p.id=c.product_id '
            'WHERE p.code=? ORDER BY c.position', (b['code'],))]
        b_suppliers = [r['supplier_name'] for r in self.q(
            'SELECT psn.supplier_name FROM product_supplier_names psn JOIN products p ON p.id=psn.product_id '
            'WHERE p.code=? ORDER BY psn.position', (b['code'],))]
        b_prices = [r['price'] for r in self.q(
            'SELECT price FROM product_prices pp JOIN products p ON p.id=pp.product_id '
            'WHERE p.code=? ORDER BY pp.position', (b['code'],))]
        a_item_rows = self.q1('SELECT COUNT(*) n FROM contract_item_prices '
                              'WHERE product_name=? AND spec=?', (a['name'], a['spec']))['n']
        b_item_rows = self.q1('SELECT COUNT(*) n FROM contract_item_prices '
                              'WHERE product_name=? AND spec=?', (b['name'], b['spec']))['n']
        b_images = ([b['image']] if b['image'] else []) + [r['filename'] for r in self.q(
            'SELECT a.filename FROM product_alternative_images a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (b['code'],))]
        self.write_history_json('供应商X')
        (self.tmp / '合同提取记录.json').write_text(json.dumps([
            {'合同号': 'T0001', '文件夹': 'T', '文件名': 'T0001.docx', '供应商': '供应商X',
             '产品名称': a['name'], '规格': a['spec'], '数量': '1', '单价': '10', '总金额': '10',
             '备注': '', '付款方式': '', '图片': ''},
        ], ensure_ascii=False, indent=1), encoding='utf-8')
        with store.session(write=True) as conn:
            store._set_meta(conn, 'history_source_signature', store._history_source_signature())

        res = store.save_product_edit(a['code'], b['name'], b['spec'], b_aliases + ['合并别名'],
                                      b_categories + ['合并分类'], a_suppliers,
                                      a['image'], a_alts)
        self.assertEqual(res, {'code': b['code'], 'merged': True, 'merged_from': a['code']})

        self.assertIsNone(self.q1('SELECT 1 x FROM products WHERE code=?', (a['code'],)))
        merged = self.q1('SELECT * FROM products WHERE code=?', (b['code'],))
        self.assertEqual(merged['order_count'], a['order_count'] + b['order_count'])
        merged_suppliers = [r['supplier_name'] for r in self.q(
            'SELECT psn.supplier_name FROM product_supplier_names psn JOIN products p ON p.id=psn.product_id '
            'WHERE p.code=? ORDER BY psn.position', (b['code'],))]
        for name in a_suppliers + b_suppliers:
            self.assertIn(name, merged_suppliers)
        merged_aliases = [r['alias'] for r in self.q(
            'SELECT a.alias FROM product_aliases a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (b['code'],))]
        self.assertIn('合并别名', merged_aliases)
        self.assertIn(a['name'], merged_aliases)
        for alias in b_aliases:
            self.assertIn(alias, merged_aliases)
        merged_categories = [r['category'] for r in self.q(
            'SELECT c.category FROM product_categories c JOIN products p ON p.id=c.product_id '
            'WHERE p.code=? ORDER BY c.position', (b['code'],))]
        for category in b_categories + ['合并分类']:
            self.assertIn(category, merged_categories)
        merged_prices = [float(r['price']) for r in self.q(
            'SELECT price FROM product_prices pp JOIN products p ON p.id=pp.product_id '
            'WHERE p.code=? ORDER BY pp.position', (b['code'],))]
        for price in (b_prices + a_prices)[:5]:
            self.assertIn(float(price), merged_prices)
        merged_images = [merged['image']] + [r['filename'] for r in self.q(
            'SELECT a.filename FROM product_alternative_images a JOIN products p ON p.id=a.product_id '
            'WHERE p.code=? ORDER BY a.position', (b['code'],))]
        expected_primary = b['image'] or a['image'] or (b_images + [a['image']] + a_alts)[0]
        self.assertEqual(merged['image'], expected_primary)
        for item in [a['image']] + a_alts + b_images:
            if item and item != expected_primary:
                self.assertIn(item, merged_images)
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM contract_item_prices WHERE product_name=? AND spec=?',
                                 (a['name'], a['spec']))['n'], 0)
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM contract_item_prices WHERE product_name=? AND spec=?',
                                 (b['name'], b['spec']))['n'], a_item_rows + b_item_rows)
        hist = json.loads((self.tmp / '合同提取记录.json').read_text(encoding='utf-8'))
        self.assertEqual([item['产品名称'] for item in hist], [b['name']])
        self.assertEqual([item['规格'] for item in hist], [b['spec']])
        # 源产品在 supplier_products 里的关系都转到目标产品，不残留孤儿关系
        self.assertEqual(self.q1('SELECT COUNT(*) n FROM supplier_products sp '
                                 'WHERE NOT EXISTS (SELECT 1 FROM products p WHERE p.id=sp.product_id)')['n'], 0)

    def test_contract_list_fields_and_filters(self):
        app = create_app(make_config(), mount_static=False)
        status, _, data, _ = json_call(app, '/api/contracts', query={'limit': 5})
        self.assertEqual(status, 200)
        item = data['items'][0]
        for key in ('party_a', 'start_date', 'end_date'):
            self.assertIn(key, item)

        sup = self.q1("SELECT supplier_name, COUNT(*) n FROM contracts "
                      "WHERE supplier_name<>'' GROUP BY supplier_name ORDER BY n DESC LIMIT 1")
        status, _, exact, _ = json_call(app, '/api/contracts',
                                        query={'supplier': sup['supplier_name'],
                                               'supplier_exact': 'true', 'limit': 500})
        self.assertEqual(status, 200)
        self.assertEqual(exact['total'], sup['n'])
        self.assertTrue(all(c['supplier'] == sup['supplier_name'] for c in exact['items']))

    def test_api_supplier_and_product_edits(self):
        app = create_app(make_config(), mount_static=False)
        status, _, suppliers, _ = json_call(app, '/api/suppliers', query={'limit': 3})
        self.assertEqual(status, 200)
        self.assertIn('profile', suppliers['items'][0])
        self.assertIn('has_profile', suppliers['items'][0]['profile'])

        name = self.q1('SELECT s.name FROM suppliers s WHERE NOT EXISTS '
                       '(SELECT 1 FROM supplier_profiles p WHERE p.name=s.name) LIMIT 1')['name']
        status, _, res, _ = json_call(app, '/api/suppliers', method='PUT', payload={
            'name': name, 'profile': {'contact': '接口联系人', 'tel': '13900000001'}})
        self.assertEqual(status, 200, res)
        self.assertTrue(res['ok'])
        self.assertEqual(res['supplier']['profile']['contact'], '接口联系人')
        self.assertTrue(res['supplier']['profile']['has_profile'])

        status, _, facets, _ = json_call(app, '/api/products/facets')
        self.assertEqual(status, 200)
        self.assertTrue(facets['categories'])
        category = facets['categories'][0]
        status, _, plist, _ = json_call(app, '/api/products',
                                        query={'category': category, 'limit': 200})
        self.assertEqual(status, 200)
        self.assertTrue(all(category in p['categories'] for p in plist['items']))

        prod = self.q1("SELECT code, name, spec FROM products WHERE name<>'' AND image='' ORDER BY id LIMIT 1")
        status, _, matched, _ = json_call(app, '/api/products/match',
                                          query={'name': prod['name'], 'spec': prod['spec']})
        self.assertEqual(status, 200)
        self.assertEqual(matched['id'], prod['code'])

        status, _, mismatch, _ = json_call(app, '/api/products/match',
                                           query={'name': prod['name'], 'spec': prod['spec'] + '-无'})
        self.assertEqual(status, 200)
        self.assertIsNone(mismatch)

        status, _, updated, _ = json_call(
            app, '/api/products/' + prod['code'], method='PUT',
            payload={'name': prod['name'], 'spec': prod['spec'], 'aliases': ['接口别名'],
                     'categories': [], 'suppliers': [], 'image': '', 'alt_images': []})
        self.assertEqual(status, 200, updated)
        self.assertIn('接口别名', updated['product']['aliases'])

        status, _, err, _ = json_call(
            app, '/api/products/P999999', method='PUT',
            payload={'name': 'x', 'spec': '', 'aliases': [], 'categories': [],
                     'suppliers': [], 'image': '', 'alt_images': []})
        self.assertEqual(status, 404)
        self.assertEqual(err['code'], 'not_found')

        status, _, err2, _ = json_call(app, '/api/suppliers', method='PUT',
                                       payload={'name': '完全不存在的供应商', 'new_name': '新名'})
        self.assertEqual(status, 404)
        self.assertEqual(err2['code'], 'not_found')


if __name__ == '__main__':
    unittest.main()
