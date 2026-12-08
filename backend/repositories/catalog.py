# -*- coding: utf-8 -*-
"""仓储：只调数据层的读写函数，不写业务判断。"""
from backend.core import store


def products_and_suppliers():
    return store.get_catalog()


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
