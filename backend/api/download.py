# -*- coding: utf-8 -*-
"""合同下载资源：易快报链接下载、后台任务状态、停止。"""
from fastapi import APIRouter, Request

from backend import schemas
from backend.core import store
from backend.services import download as service

router = APIRouter(prefix='/api/download', tags=['download'])


@router.get('/settings', response_model=schemas.DownloadSettings)
def get_settings(request: Request) -> schemas.DownloadSettings:
    return schemas.DownloadSettings(**service.get_settings(request.app.state.config))


@router.get('/status', response_model=schemas.DownloadStatus)
def get_status() -> schemas.DownloadStatus:
    return schemas.DownloadStatus(**service.get_status())


@router.post('/start', response_model=schemas.DownloadStatus)
def start(req: schemas.DownloadStartRequest,
          request: Request) -> schemas.DownloadStatus:
    new_config, status = service.start_job(request.app.state.config, req)
    if new_config is not request.app.state.config:
        request.app.state.config = new_config
        store.set_contract_sources(new_config.contract_sources)
    return schemas.DownloadStatus(**status)


@router.post('/stop', response_model=schemas.DownloadStatus)
def stop() -> schemas.DownloadStatus:
    return schemas.DownloadStatus(**service.stop_job())
