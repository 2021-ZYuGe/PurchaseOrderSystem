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
                  category: Optional[str] = Query(None, max_length=50),
                  limit: int = Query(50, ge=1, le=200),
                  offset: int = Query(0, ge=0)) -> schemas.ProductList:
    return service.search_products(q=q, supplier=supplier, preferred_supplier=preferred_supplier,
                                   category=category, limit=limit, offset=offset)


@router.get('/facets', response_model=schemas.ProductFacets)
def product_facets() -> schemas.ProductFacets:
    return service.product_facets()


@router.get('/match', response_model=Optional[schemas.Product])
def match_product(name: str = Query(..., min_length=1, max_length=300),
                  spec: str = Query('', max_length=500)) -> Optional[schemas.Product]:
    return service.match_product(name=name, spec=spec)


@router.put('/{code}', response_model=schemas.ProductUpdateResult)
def update_product(code: str, req: schemas.ProductUpdateRequest) -> schemas.ProductUpdateResult:
    return service.update_product(code, req)
