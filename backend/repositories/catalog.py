# -*- coding: utf-8 -*-
"""仓储：只调数据层的读写函数，不写业务判断。"""
from backend.core import store


def products_and_suppliers():
    return store.get_catalog()


def supplier_profiles_map():
    return store.get_supplier_profile_map()


def save_supplier_edit(old_name, new_name, profile):
    return store.save_supplier_edit(old_name, new_name, profile)


def save_product_edit(code, name, spec, aliases, categories, suppliers, image, alt_images):
    return store.save_product_edit(code, name, spec, aliases, categories, suppliers,
                                   image, alt_images)


def price_sources():
    """旧库只读历史明细，同一单号重新导入后以新批次为准。"""
    with store.session() as conn:
        lines = """
            SELECT c.id, h.product_name, h.spec, h.unit_price_text
            FROM historical_order_items h JOIN contracts c
              ON h.contract_no=c.contract_no AND h.filename=c.filename
             AND h.supplier_name=c.supplier_name
        """
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='contract_item_prices'").fetchone():
            lines += """
            WHERE c.id NOT IN (SELECT contract_id FROM contract_item_prices)
              AND c.contract_no NOT IN (SELECT n.contract_no FROM contract_item_prices i
                                         JOIN contracts n ON n.id=i.contract_id WHERE n.contract_no<>'')
            UNION ALL
            SELECT contract_id, product_name, spec, unit_price_text FROM contract_item_prices
            """
        return conn.execute(f"""
            WITH lines AS ({lines})
            SELECT DISTINCT l.product_name, l.spec, l.unit_price_text, c.supplier_name,
                   c.contract_no, c.filename, COALESCE(s.signed, '') AS signed
            FROM lines l JOIN contracts c ON c.id=l.id
            LEFT JOIN (SELECT contract_id, MAX(sign_date) AS signed FROM contract_sign_dates
                       GROUP BY contract_id) s ON s.contract_id=c.id
            WHERE c.supplier_name<>'' AND l.unit_price_text<>''
            ORDER BY signed DESC, c.contract_no DESC
        """).fetchall()


def expiry_overview(today=None):
    return store.contract_expiry_overview(today=today) if today else store.contract_expiry_overview()


def contract_records():
    return store.get_contract_records()


def data_freshness():
    return store.data_freshness()


def pending_scan():
    return store.scan_pending_contracts()


def save_term(supplier, start_date, end_date, note):
    return store.save_contract_term(supplier, start_date, end_date, note)


def delete_term(supplier):
    return store.delete_contract_term(supplier)
