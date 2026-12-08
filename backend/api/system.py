# -*- coding: utf-8 -*-
"""系统资源：健康检查、数据新鲜度、运行信息。"""
from fastapi import APIRouter, Request
from pydantic import BaseModel

from backend import schemas
from backend.services import system as service

router = APIRouter(tags=['system'])


class HealthResponse(BaseModel):
    ok: bool
    service: str = 'backend'
    machine: str
    contract_sources: int


@router.get('/api/health', response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    cfg = request.app.state.config
    return HealthResponse(ok=True, machine=cfg.machine_name,
                          contract_sources=len(cfg.contract_sources))


@router.get('/api/system/freshness', response_model=schemas.Freshness)
def freshness() -> schemas.Freshness:
    return service.freshness()


@router.get('/api/system/info', response_model=schemas.SystemInfo)
def info(request: Request) -> schemas.SystemInfo:
    return service.info(request.app.state.config)
