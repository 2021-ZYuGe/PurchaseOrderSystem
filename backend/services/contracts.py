# -*- coding: utf-8 -*-
"""服务：合同到期、台账记录、手工期限登记。"""
from backend import schemas
from backend.errors import ApiError
from backend.repositories import catalog as repo
from backend.services.catalog import _expiry_item, _clamp


def expiry_overview(today=None):
    raw = repo.expiry_overview(today)
    return schemas.ExpiryOverview(
        today=raw.get('today') or '',
        total=int(raw.get('total') or 0),
        counts=schemas.ExpiryCounts(**{k: int(v or 0) for k, v in (raw.get('counts') or {}).items()
                                       if k in schemas.ExpiryCounts.model_fields}),
        items=[_expiry_item(it) for it in (raw.get('items') or [])],
    )


def list_contracts(q=None, supplier=None, limit=100, offset=0, supplier_exact=False):
    limit, offset = _clamp(limit, offset)
    rows = repo.contract_records()
    items = rows
    if supplier:
        if supplier_exact:
            items = [r for r in items if (r.get('供应商') or '') == supplier]
        else:
            items = [r for r in items if supplier in (r.get('供应商') or '')]
    if q:
        ql = q.strip().lower()
        items = [r for r in items if ql in (('%s|%s|%s' % (
            r.get('合同号') or '', r.get('文件名') or '', r.get('供应商') or '')).lower())]
    items = sorted(items, key=lambda r: (r.get('合同号') or ''), reverse=True)
    mapped = [schemas.ContractRecord(
        contract_no=r.get('合同号') or '',
        file=r.get('文件名') or '',
        supplier=r.get('供应商') or '',
        main_date=r.get('主合同日期'),
        sign_dates=list(r.get('签署日期') or []),
        has_order_sheet=bool(r.get('有订购清单页')),
        # 库里存的是整数段落号，契约与前端类型都是 string|null；只转类型，不改台账原始值。
        # 必须用 is None 判断：0 是有效段落号，不能被 falsy 吃掉。
        order_sheet_start=(None if r.get('订购清单起始段') is None
                           else str(r.get('订购清单起始段'))),
        party_a=r.get('甲方') or '',
        start_date=r.get('合同起始') or None,
        end_date=r.get('合同截止') or None,
    ) for r in items[offset:offset + limit]]
    return schemas.ContractList(total=len(items), items=mapped)


def save_term(req):
    if not req.end_date:
        raise ApiError('missing_field', '缺少必填参数：end_date', status=400)
    saved = repo.save_term(req.supplier, req.start_date, req.end_date, req.note)
    return schemas.TermSaved(ok=True,
                             supplier=saved.get('供应商') or req.supplier,
                             start_date=saved.get('起始日') or req.start_date,
                             end_date=saved.get('到期日') or req.end_date,
                             note=req.note)


def delete_term(supplier):
    deleted = repo.delete_term(supplier)
    return schemas.TermDeleted(ok=True, supplier=deleted.get('供应商') or supplier)
