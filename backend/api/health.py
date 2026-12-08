# -*- coding: utf-8 -*-
"""健康检查：证明服务和配置都活着。"""
from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    ok: bool
    service: str = 'backend'
    machine: str
    contract_sources: int


@router.get('/api/health', response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    cfg = request.app.state.config
    return HealthResponse(ok=True, machine=cfg.machine_name, contract_sources=len(cfg.contract_sources))
