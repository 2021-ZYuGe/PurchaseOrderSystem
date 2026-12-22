# -*- coding: utf-8 -*-
"""供应商资源。"""
from typing import Optional

from fastapi import APIRouter, Query

from backend import schemas
from backend.services import catalog as service

router = APIRouter(prefix='/api/suppliers', tags=['suppliers'])


@router.get('', response_model=schemas.SupplierList)
def list_suppliers(q: Optional[str] = Query(None, max_length=50),
                   limit: int = Query(50, ge=1, le=200),
                   offset: int = Query(0, ge=0)) -> schemas.SupplierList:
    return service.search_suppliers(q=q, limit=limit, offset=offset)


@router.get('/{name}/status', response_model=schemas.SupplierStatus)
def supplier_status(name: str,
                    today: Optional[str] = Query(None, pattern=r'^\d{4}-\d{2}-\d{2}$')
                    ) -> schemas.SupplierStatus:
    return service.supplier_status(name, today=today)


@router.put('', response_model=schemas.SupplierUpdateResult)
def update_supplier(req: schemas.SupplierUpdateRequest) -> schemas.SupplierUpdateResult:
    return service.update_supplier(req)
