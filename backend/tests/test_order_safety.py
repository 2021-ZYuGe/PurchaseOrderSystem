import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.core import docgen, store
from backend.services.catalog import search_products


class OrderSafety(unittest.TestCase):
    def test_price_sources(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(store, 'DB_PATH', Path(tmp) / 'test.db'):
            with store.session() as conn:
                store.init_schema(conn)
                products = [{'id': 'a', '产品名称': '杯', '规格': '大', '供应商': ['甲', '乙'],
                             '历史单价': [99, 12, 15]}]
                products += [{'id': str(i), '产品名称': '杯' + str(i), '下单次数': 50,
                              '供应商': ['乙']} for i in range(22)]
                store._insert_catalog(conn, products, [])
                first = {'合同号': 'S1', '文件名': '1.docx', '供应商': '甲', '签署日期': ['2026-01-01']}
                second = {'合同号': 'S2', '文件名': '2.docx', '供应商': '乙', '签署日期': ['2026-02-01'],
                          '产品单价': [['杯', '大', '￥15元'], ['杯', '小', '3']]}
                store._upsert_contract_records(conn, [first, second])
                conn.execute("""INSERT INTO historical_order_items
                    (source_order,contract_no,filename,supplier_name,product_name,spec,unit_price_text)
                    VALUES(1,'S1','1.docx','甲','杯','大','12元')""")

            def price(name):
                return next(p for p in search_products('杯', preferred_supplier=name).items if p.id == 'a')

            self.assertEqual(price('甲').suggested_price, 12)
            self.assertEqual([s.price for s in price('甲').price_sources], [15, 12])
            matches = search_products('杯', supplier='乙', limit=50).items
            self.assertEqual(next(p for p in matches if p.id == 'a').suggested_price, 15)
            foreign = search_products('杯', preferred_supplier='丙', limit=50).items
            self.assertIsNone(next(p for p in foreign if p.id == 'a').suggested_price)
            for lines, expected in [(['13'], 13), (['12', '13'], None), (['12-15'], None), (['-1'], None)]:
                with store.session(write=True) as conn:
                    store._upsert_contract_records(conn, [dict(first, 产品单价=[['杯', '大', x] for x in lines])])
                self.assertEqual(price('甲').suggested_price, expected)
            with self.assertRaises(ValueError), store.session(write=True) as conn:
                store._upsert_contract_records(conn, [dict(first, 产品单价=[['杯', '大', '17']]),
                                                      dict(second, 产品单价=[['缺字段']])])
            self.assertIsNone(price('甲').suggested_price)

    def test_payment_clause(self):
        for mode, amount, pre, balance in [('p30', '70000.05', '21,000.02', '49,000.03'),
                                          ('p50', '70000.01', '35,000.01', '35,000.00')]:
            clause = docgen._pay_clause({'pay_mode': mode}, amount)
            self.assertIn('即' + pre + '元', clause)
            self.assertIn('尾款' + balance + '元', clause)
        self.assertNotIn('尾款', docgen._pay_clause({'pay_mode': 'full'}, '70000.01'))
