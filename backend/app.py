# -*- coding: utf-8 -*-
"""应用工厂：把中间件、错误处理器、路由装到一个 FastAPI 实例上。

不在这里读配置、不动日志——测试可以拿一份假配置直接建应用。
"""
import logging
from pathlib import Path

from fastapi import FastAPI

from backend.api import contracts, documents, legacy, orders, products, suppliers, sync, system
from backend.errors import RequestIDMiddleware, install_error_handlers

_log = logging.getLogger('backend')


def create_app(config) -> FastAPI:
    app = FastAPI(
        title='采购下单系统 · 后端',
        description='只返回 JSON。旧页面在切换完成前继续由 工具/打开系统_静默.py 提供。',
        version='0.1.0',
    )
    app.state.config = config
    app.add_middleware(RequestIDMiddleware)
    install_error_handlers(app)

    for src in config.contract_sources:
        if not Path(src).is_dir():
            _log.warning('合同来源目录不可访问（仍可启动，页面上会提示）: %s', src)

    for router in (system.router, products.router, suppliers.router, contracts.router,
                   documents.router, sync.router, orders.router, legacy.router):
        app.include_router(router)
    return app
