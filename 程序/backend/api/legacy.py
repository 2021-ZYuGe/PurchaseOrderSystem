# -*- coding: utf-8 -*-
"""旧接口兼容层（阶段 2 · 3.5）。

路径、响应信封（{ok, data} 或扁平 {ok, ...}）、HTTP 200 的失败返回都照旧页面今天的用法。
旧页面在 3.6 静态托管后应该不需要改一行就能跑在新服务端上。
"""
import logging
from typing import Optional

from fastapi import APIRouter, Body
from fastapi.responses import JSONResponse

from backend.core import store
from backend.repositories import documents as doc_repo
from backend.services import legacy as service

router = APIRouter(tags=['legacy'])
_log = logging.getLogger('backend.legacy')


def _json(payload) -> JSONResponse:
    return JSONResponse(status_code=200, content=payload)


def _guard(name, fn):
    try:
        return _json(fn())
    except Exception as e:
        _log.error('旧接口异常 %s: %r', name, e, exc_info=e)
        return _json({'ok': False, 'error': str(e)})


@router.post('/api/archive')
def archive() -> JSONResponse:
    return _guard('/api/archive', lambda: {'ok': True, 'data': service.load_archive()})


@router.post('/api/make_contract')
def make_contract(payload: Optional[dict] = Body(None)) -> JSONResponse:
    def run():
        p = payload or {}
        res = doc_repo.generate_contract(p)
        if p.get('remember'):
            service.save_supplier(p.get('party_b') or {})
        return res
    return _guard('/api/make_contract', run)


@router.post('/api/make_info_sheet')
def make_info_sheet(payload: Optional[dict] = Body(None)) -> JSONResponse:
    return _guard('/api/make_info_sheet', lambda: doc_repo.generate_info_sheet(payload or {}))


def _contract_status():
    return _guard('/api/contract_status', lambda: {'ok': True, 'data': service.contract_status()})


@router.get('/api/contract_status')
def contract_status_get() -> JSONResponse:
    return _contract_status()


@router.post('/api/contract_status')
def contract_status_post() -> JSONResponse:
    return _contract_status()


def _contract_expiry():
    return _guard('/api/contract_expiry', lambda: {'ok': True, 'data': service.expiry_overview()})


@router.get('/api/contract_expiry')
def contract_expiry_get() -> JSONResponse:
    return _contract_expiry()


@router.post('/api/contract_expiry')
def contract_expiry_post() -> JSONResponse:
    return _contract_expiry()


@router.post('/api/save_contract_term')
def save_contract_term(payload: Optional[dict] = Body(None)) -> JSONResponse:
    return _guard('/api/save_contract_term', lambda: service.save_term(payload or {}))


@router.post('/api/delete_contract_term')
def delete_contract_term(payload: Optional[dict] = Body(None)) -> JSONResponse:
    return _guard('/api/delete_contract_term', lambda: service.delete_term(payload or {}))


@router.post('/api/sync_contracts')
def sync_contracts() -> JSONResponse:
    return _guard('/api/sync_contracts', service.start_sync)


def _sync_status():
    return _guard('/api/sync_status', lambda: {'ok': True, 'data': service.sync_status()})


@router.get('/api/sync_status')
def sync_status_get() -> JSONResponse:
    return _sync_status()


@router.post('/api/sync_status')
def sync_status_post() -> JSONResponse:
    return _sync_status()


@router.post('/api/save_supplier')
def save_supplier(payload: Optional[dict] = Body(None)) -> JSONResponse:
    return _guard('/api/save_supplier',
                  lambda: {'ok': bool(service.save_supplier(payload or {}))})


@router.api_route('/__rebuild', methods=['GET', 'POST'])
def rebuild_cache() -> JSONResponse:
    """旧页面的缓存重建入口；新架构下保留同一语义，供排障脚本调用。"""
    try:
        store.export_data_js()
        return _json({'ok': True})
    except Exception as e:
        return _json({'ok': False, 'error': str(e)})
