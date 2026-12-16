# -*- coding: utf-8 -*-
"""应用工厂：把中间件、错误处理器、路由、旧前端静态目录装到一个 FastAPI 实例上。

不在这里读配置、不动日志——测试可以拿一份假配置直接建应用。
"""
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api import contracts, documents, download, legacy, orders, products, settings, suppliers, sync, system
from backend.api.runtime import router as runtime_router
from backend.core import store
from backend.errors import RequestIDMiddleware, install_error_handlers
from backend.runtime import LEGACY_WEB_DIR, STATIC_DIR, WEB_DIR

_log = logging.getLogger('backend')


def create_app(config, mount_static=True) -> FastAPI:
    app = FastAPI(
        title='采购下单系统 · 后端',
        description='只返回 JSON。旧页面在切换完成前继续由 工具/打开系统_静默.py 提供。',
        version='0.1.0',
    )
    app.state.config = config
    app.add_middleware(RequestIDMiddleware)
    install_error_handlers(app)

    # 合同来源由本机配置决定；空列表表示“未配置”，扫描器会给出明确状态
    store.set_contract_sources(config.contract_sources)
    if not config.contract_sources:
        _log.warning('未配置合同来源目录（config/本机.json 的 contract_sources 为空）')

    for src in config.contract_sources:
        if not Path(src).is_dir():
            _log.warning('合同来源目录不可访问（仍可启动，页面上会提示）: %s', src)

    for router in (system.router, settings.router, products.router, suppliers.router,
                   contracts.router, documents.router, sync.router, orders.router,
                   download.router, legacy.router, runtime_router):
        app.include_router(router)

    # 未知的 /api/* 仍走统一 JSON 404，而不是落到静态目录的纯文本 404
    @app.api_route('/api/{rest:path}', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH'],
                   include_in_schema=False)
    def _api_not_found(rest: str):
        raise HTTPException(status_code=404, detail='接口不存在')

    # 运行时静态资源始终来自 static/：产品图片、生成的合同、data.js 缓存、favicon
    _images = LEGACY_WEB_DIR / '图片'
    if _images.is_dir():
        app.mount('/图片', StaticFiles(directory=_images), name='images')
    _exports = LEGACY_WEB_DIR / '_生成合同'
    if _exports.is_dir():
        app.mount('/_生成合同', StaticFiles(directory=_exports), name='exports')

    # data.js 与 favicon 也在 static/ 里，但页面入口在 frontend/dist，两者要同时可达
    for _name in ('data.js', 'favicon.ico'):
        _file = STATIC_DIR / _name
        if _file.is_file():
            def _serve(_f=_file):
                return FileResponse(_f)
            app.add_api_route('/' + _name, _serve, methods=['GET'], include_in_schema=False)

    if mount_static and Path(WEB_DIR).is_dir():
        _index = Path(WEB_DIR) / 'index.html'
        if _index.is_file():
            def _serve_index():
                # 入口页绝不能被浏览器缓存：否则重新构建 dist 后仍会命中旧 index.html 与旧资源哈希
                return FileResponse(_index, headers={'Cache-Control': 'no-cache, no-store, must-revalidate'})

            app.add_api_route('/', _serve_index, methods=['GET', 'HEAD'], include_in_schema=False)
            app.add_api_route('/index.html', _serve_index, methods=['GET', 'HEAD'], include_in_schema=False)
        app.mount('/', StaticFiles(directory=WEB_DIR, html=True), name='web')
    return app

