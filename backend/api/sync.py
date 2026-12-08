# -*- coding: utf-8 -*-
"""同步资源：待导入扫描（只读）。

真正的导入（开子进程跑解析器）还在旧服务里；阶段 3 迁过来之前这里不提供写入入口。
"""
from fastapi import APIRouter

from backend import schemas
from backend.services import sync as service

router = APIRouter(prefix='/api/sync', tags=['sync'])


@router.get('/pending', response_model=schemas.SyncPending)
def pending() -> schemas.SyncPending:
    return service.pending()
