# -*- coding: utf-8 -*-
"""服务：产品与供应商的搜索、筛选、字段映射。业务判断只写在这里。"""
import re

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


def _supplier(s, profile=None):
    p = profile or {}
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
        profile=schemas.SupplierProfile(
            credit_code=p.get('credit_code') or '',
            contact=p.get('contact') or '',
            tel=p.get('tel') or '',
            email=p.get('email') or '',
            addr=p.get('addr') or '',
            wechat=p.get('wechat') or '',
            legal=p.get('legal') or '',
            bank_name=p.get('bank_name') or '',
            bank_account=p.get('bank_account') or '',
            bank_open=p.get('bank_open') or '',
            last_sign=p.get('last_sign') or '',
            has_profile=profile is not None,
        ),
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


def _attach_prices(products, supplier):
    by_key = {(p.name, p.spec): p for p in products}
    for row in repo.price_sources():
        product = by_key.get((row['product_name'], row['spec']))
        if not product or row['supplier_name'] not in product.suppliers:
            continue
        # 只认可原文中的单一金额，不猜测区间价和多种报价。
        match = re.fullmatch(r'[¥￥]?\s*((?:\d{1,3}(?:[,，]\d{3})+|\d+)(?:\.\d{1,2})?)\s*元?',
                             row['unit_price_text'].strip())
        if not match:
            continue
        price = float(re.sub('[,，]', '', match[1]))
        if 0 < price < 10**13:
            product.price_sources.append(schemas.PriceSource(
                supplier=row['supplier_name'], contract=row['contract_no'] or row['filename'],
                signed=row['signed'], price=price))
    for product in products:
        mine = [s for s in product.price_sources if s.supplier == supplier]
        # 价格按该单落款排序，不把框架协议正文日期当成采购日期。
        if mine and mine[0].signed:
            prices = {s.price for s in mine if s.signed == mine[0].signed or not s.signed}
            if len(prices) == 1:
                product.suggested_price = mine[0].price


def search_products(q=None, supplier=None, limit=DEFAULT_LIMIT, offset=0, preferred_supplier=None,
                    category=None):
    limit, offset = _clamp(limit, offset)
    products, _ = repo.products_and_suppliers()
    items = products
    if supplier:
        items = [p for p in items if supplier in (p.get('供应商') or [])]
    if category:
        items = [p for p in items if category in (p.get('分类') or [])]
    if q:
        ql = q.strip().lower()
        items = [p for p in items if ql in (('%s|%s|%s' % (
            p.get('产品名称') or '', p.get('规格') or '', '|'.join(p.get('别名') or []))).lower())]
    preferred = supplier or preferred_supplier
    items = sorted(items, key=lambda p: (
        bool(preferred and preferred not in (p.get('供应商') or [])),
        -int(p.get('下单次数') or 0), p.get('产品名称') or ''))
    page = [_product(p) for p in items[offset:offset + limit]]
    if preferred and page:
        _attach_prices(page, preferred)
    return schemas.ProductList(total=len(items), items=page)


def search_suppliers(q=None, limit=DEFAULT_LIMIT, offset=0):
    limit, offset = _clamp(limit, offset)
    _, suppliers = repo.products_and_suppliers()
    profiles = repo.supplier_profiles_map()
    items = suppliers
    if q:
        ql = q.strip().lower()
        items = [s for s in items if ql in (s.get('供应商名称') or '').lower()]
    items = sorted(items, key=lambda s: (s.get('供应商名称') or ''))
    return schemas.SupplierList(
        total=len(items),
        items=[_supplier(s, profiles.get(s.get('供应商名称') or ''))
               for s in items[offset:offset + limit]])


def supplier_status(name, today=None):
    _, suppliers = repo.products_and_suppliers()
    match = next((s for s in suppliers if s.get('供应商名称') == name), None)
    if match is None:
        raise ApiError('not_found', '供应商不存在：%s' % name, status=404)
    overview = repo.expiry_overview(today)
    exp = next((it for it in overview['items'] if it.get('供应商') == name), None)
    profile = repo.supplier_profiles_map().get(name)
    return schemas.SupplierStatus(supplier=_supplier(match, profile),
                                  expiry=_expiry_item(exp) if exp else None)


def product_facets():
    products, _ = repo.products_and_suppliers()
    categories = sorted({
        category
        for product in products
        for category in (product.get('分类') or [])
        if str(category or '').strip()
    })
    return schemas.ProductFacets(categories=categories)


def match_product(name, spec=''):
    name = str(name or '').strip()
    spec = str(spec or '').strip()
    if not name:
        return None
    products, _ = repo.products_and_suppliers()
    for product in products:
        if (product.get('产品名称') or '') == name and (product.get('规格') or '') == spec:
            return _product(product)
    return None


def _clean_text_list(values, label, max_items=100, max_len=300):
    result = []
    for value in values or []:
        text = str(value or '').strip()
        if not text:
            continue
        if len(text) > max_len:
            raise ApiError('invalid_request', '%s 过长：%s' % (label, text[:20]), status=400)
        if text not in result:
            result.append(text)
    if len(result) > max_items:
        raise ApiError('invalid_request', '%s 数量过多' % label, status=400)
    return result


def _find_supplier(name):
    _, suppliers = repo.products_and_suppliers()
    profiles = repo.supplier_profiles_map()
    match = next((s for s in suppliers if (s.get('供应商名称') or '') == name), None)
    if match is None:
        return None
    return _supplier(match, profiles.get(name))


def update_supplier(req):
    old_name = (req.name or '').strip()
    new_name = old_name if req.new_name is None else (req.new_name or '').strip()
    if not old_name or not new_name:
        raise ApiError('invalid_request', '供应商名称不能为空', status=400)
    profile = {}
    if req.profile is not None:
        for key, value in req.profile.model_dump(exclude_unset=True).items():
            if value is None:
                continue
            text = str(value).strip()
            if len(text) > 500:
                raise ApiError('invalid_request', '档案字段过长：%s' % key, status=400)
            profile[key] = text
    try:
        result = repo.save_supplier_edit(old_name, new_name, profile)
    except LookupError as exc:
        raise ApiError('not_found', str(exc), status=404)
    except ValueError as exc:
        raise ApiError('invalid_request', str(exc), status=400)
    supplier = _find_supplier(result['name'])
    if supplier is None:
        raise ApiError('not_found', '供应商不存在：%s' % result['name'], status=404)
    message = '已合并到「%s」' % result['name'] if result['merged'] else '已保存'
    return schemas.SupplierUpdateResult(ok=True, supplier=supplier,
                                        merged=bool(result['merged']), message=message)


def update_product(code, req):
    name = (req.name or '').strip()
    spec = (req.spec or '').strip()
    if not name:
        raise ApiError('invalid_request', '产品名称不能为空', status=400)
    aliases = _clean_text_list(req.aliases, '别名')
    categories = _clean_text_list(req.categories, '分类')
    suppliers = _clean_text_list(req.suppliers, '供应商', max_len=300)
    try:
        result = repo.save_product_edit(code, name, spec, aliases, categories, suppliers,
                                        req.image, req.alt_images)
    except LookupError as exc:
        raise ApiError('not_found', str(exc), status=404)
    except ValueError as exc:
        raise ApiError('invalid_request', str(exc), status=400)
    products, _ = repo.products_and_suppliers()
    product = next((p for p in products if (p.get('id') or '') == result['code']), None)
    if product is None:
        raise ApiError('not_found', '产品不存在：%s' % result['code'], status=404)
    message = '已合并到「%s」' % (product.get('产品名称') or '') if result['merged'] else '已保存'
    return schemas.ProductUpdateResult(
        ok=True, code=result['code'], product=_product(product),
        merged=bool(result['merged']), merged_from=result.get('merged_from'), message=message)
