# -*- coding: utf-8 -*-
"""服务：生成合同 / 信息收集表。"""
from backend import schemas
from backend.repositories import documents as repo


def _map(raw):
    return schemas.GeneratedDocument(
        ok=bool(raw.get('ok')),
        name=raw.get('name'),
        path=raw.get('path'),
        url=raw.get('url'),
        todo=list(raw.get('todo') or []),
    )


def generate_contract(req: schemas.ContractRequest):
    return _map(repo.generate_contract(req.model_dump()))


def generate_info_sheet(req: schemas.ContractRequest):
    return _map(repo.generate_info_sheet(req.model_dump()))
