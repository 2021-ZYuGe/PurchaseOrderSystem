# -*- coding: utf-8 -*-
"""合同资源：到期面板、台账记录、手工期限登记。"""
from typing import Optional

from fastapi import APIRouter, Query

from backend import schemas
from backend.services import contracts as service

router = APIRouter(prefix='/api/contracts', tags=['contracts'])


@router.get('/expiry', response_model=schemas.ExpiryOverview)
def expiry(today: Optional[str] = Query(None, pattern=r'^\d{4}-\d{2}-\d{2}$')
           ) -> schemas.ExpiryOverview:
    return service.expiry_overview(today=today)


@router.get('', response_model=schemas.ContractList)
def list_contracts(q: Optional[str] = Query(None, max_length=50),
                   supplier: Optional[str] = Query(None, max_length=100),
                   supplier_exact: bool = Query(False),
                   limit: int = Query(100, ge=1, le=500),
                   offset: int = Query(0, ge=0)) -> schemas.ContractList:
    return service.list_contracts(q=q, supplier=supplier, limit=limit, offset=offset,
                                  supplier_exact=supplier_exact)


@router.post('/terms', response_model=schemas.TermSaved)
def save_term(req: schemas.TermRequest) -> schemas.TermSaved:
    return service.save_term(req)


@router.delete('/terms', response_model=schemas.TermDeleted)
def delete_term(supplier: str = Query(..., min_length=1)) -> schemas.TermDeleted:
    return service.delete_term(supplier)
