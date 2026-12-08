# -*- coding: utf-8 -*-
"""服务：产品与供应商的搜索、筛选、字段映射。业务判断只写在这里。"""
from backend import schemas
from backend.errors import ApiError
from backend.repositories import catalog as repo

MAX_LIMIT = 200
DEFAULT_LIMIT = 50


def _clamp(limit, offset):
    limit = max(1, min(int(limit or DEFAULT_LIMIT), MAX_LIMIT))
    offset = max(0, int(offset or 0))
    return limit, offset


def _product(p):
    return schemas.Product(
        id=p.get('id') or '',
        name=p.get('产品名称') or '',
        spec=p.get('规格') or '',
        price_history=[float(x) for x in (p.get('历史单价') or [])],
        order_count=int(p.get('下单次数') or 0),
        image=p.get('图片') or '',
        alt_images=list(p.get('备选图片') or []),
        aliases=list(p.get('别名') or []),
        categories=list(p.get('分类') or []),
        suppliers=list(p.get('供应商') or []),
    )


def _party(g):
    return schemas.PartyGroup(
        name=g.get('甲方') or '',
        contracts=int(g.get('份数') or 0),
        main_date=g.get('主合同日期'),
        latest_sign=g.get('最近签约'),
        latest_contract=g.get('最近合同号'),
        latest_signed=g.get('最近落款'),
        start=g.get('合同起始'),
        end=g.get('合同截止'),
        pending=bool(g.get('待确认')),
    )


def _supplier(s):
    return schemas.Supplier(
        id=s.get('id') or '',
        name=s.get('供应商名称') or '',
        phone=s.get('电话') or '',
        product_count=len(s.get('产品keys') or []),
        contract_count=int(s.get('合同记录数') or 0),
        history_count=int(s.get('历史合同份数') or 0),
        main_contract_date=s.get('主合同日期'),
        latest_sign_date=s.get('最近签约日期'),
        latest_sign_contract=s.get('最近合同号'),
        latest_signed_date=s.get('最近落款日期'),
        start_date=s.get('合同起始日期'),
        expiry_date=s.get('合同截止日期'),
        term_source=s.get('期限来源') or '',
        term_note=s.get('期限备注') or '',
        pending=bool(s.get('期限待确认')),
        parties=[_party(g) for g in (s.get('甲方分组') or [])],
    )


def _expiry_item(it):
    return schemas.ExpiryItem(
        supplier=it.get('供应商') or '',
        start=it.get('起始日'),
        end=it.get('到期日'),
        days_left=it.get('剩余天数'),
        bucket=it.get('档位') or 'unknown',
        bucket_label=it.get('档位名') or '',
        contract_no=it.get('合同号'),
        file=it.get('合同文件'),
        source=it.get('来源') or '',
        note=it.get('备注') or '',
        pending=bool(it.get('待确认')),
        latest_sign=it.get('最近签约'),
        contract_count=int(it.get('合同份数') or 0),
    )


def search_products(q=None, supplier=None, limit=DEFAULT_LIMIT, offset=0):
    limit, offset = _clamp(limit, offset)
    products, _ = repo.products_and_suppliers()
    items = products
    if supplier:
        items = [p for p in items if supplier in (p.get('供应商') or [])]
    if q:
        ql = q.strip().lower()
        items = [p for p in items if ql in (('%s|%s|%s' % (
            p.get('产品名称') or '', p.get('规格') or '', '|'.join(p.get('别名') or []))).lower())]
    items = sorted(items, key=lambda p: (-int(p.get('下单次数') or 0), p.get('产品名称') or ''))
    return schemas.ProductList(total=len(items),
                               items=[_product(p) for p in items[offset:offset + limit]])


def search_suppliers(q=None, limit=DEFAULT_LIMIT, offset=0):
    limit, offset = _clamp(limit, offset)
    _, suppliers = repo.products_and_suppliers()
    items = suppliers
    if q:
        ql = q.strip().lower()
        items = [s for s in items if ql in (s.get('供应商名称') or '').lower()]
    items = sorted(items, key=lambda s: (s.get('供应商名称') or ''))
    return schemas.SupplierList(total=len(items),
                                items=[_supplier(s) for s in items[offset:offset + limit]])


def supplier_status(name, today=None):
    _, suppliers = repo.products_and_suppliers()
    match = next((s for s in suppliers if s.get('供应商名称') == name), None)
    if match is None:
        raise ApiError('not_found', '供应商不存在：%s' % name, status=404)
    overview = repo.expiry_overview(today)
    exp = next((it for it in overview['items'] if it.get('供应商') == name), None)
    return schemas.SupplierStatus(supplier=_supplier(match),
                                  expiry=_expiry_item(exp) if exp else None)
