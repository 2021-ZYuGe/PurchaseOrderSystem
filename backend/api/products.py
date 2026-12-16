# -*- coding: utf-8 -*-
"""产品资源。"""
from typing import Optional

from fastapi import APIRouter, Query

from backend import schemas
from backend.services import catalog as service

router = APIRouter(prefix='/api/products', tags=['products'])


@router.get('', response_model=schemas.ProductList)
def list_products(q: Optional[str] = Query(None, max_length=50),
                  supplier: Optional[str] = Query(None, max_length=100),
                  preferred_supplier: Optional[str] = Query(None, max_length=200),
                  limit: int = Query(50, ge=1, le=200),
                  offset: int = Query(0, ge=0)) -> schemas.ProductList:
    return service.search_products(q=q, supplier=supplier, preferred_supplier=preferred_supplier,
                                   limit=limit, offset=offset)
