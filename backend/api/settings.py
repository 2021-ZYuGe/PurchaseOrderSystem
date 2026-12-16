# -*- coding: utf-8 -*-
"""设置资源：合同来源目录的读取、保存与系统文件夹选择。"""
from fastapi import APIRouter, Request

from backend import schemas
from backend.core import store
from backend.services import contract_sources as service

router = APIRouter(prefix='/api/settings', tags=['settings'])


@router.get('/contract-sources', response_model=schemas.ContractSourcesState)
def get_contract_sources(request: Request) -> schemas.ContractSourcesState:
    return service.get_state(request.app.state.config)


@router.put('/contract-sources', response_model=schemas.ContractSourcesState)
def update_contract_sources(req: schemas.ContractSourcesUpdate,
                            request: Request) -> schemas.ContractSourcesState:
    new_config = service.save_contract_sources(request.app.state.config, req.sources)
    request.app.state.config = new_config
    store.set_contract_sources(new_config.contract_sources)
    return service.get_state(new_config)


@router.post('/contract-sources/pick-directory', response_model=schemas.PickedDirectory)
def pick_contract_directory(req: schemas.PickDirectoryRequest,
                            request: Request) -> schemas.PickedDirectory:
    path = service.pick_directory(request.app.state.config, req.initial_path)
    return schemas.PickedDirectory(path=path)
