# -*- coding: utf-8 -*-
"""文档资源：生成合同、生成信息收集表。"""
from fastapi import APIRouter

from backend import schemas
from backend.services import documents as service

router = APIRouter(prefix='/api/documents', tags=['documents'])


@router.post('/contract', response_model=schemas.GeneratedDocument)
def make_contract(req: schemas.ContractRequest) -> schemas.GeneratedDocument:
    return service.generate_contract(req)


@router.post('/info-sheet', response_model=schemas.GeneratedDocument)
def make_info_sheet(req: schemas.ContractRequest) -> schemas.GeneratedDocument:
    return service.generate_info_sheet(req)
