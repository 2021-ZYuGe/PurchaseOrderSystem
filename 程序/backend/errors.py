# -*- coding: utf-8 -*-
"""统一错误结构、请求 ID 与全局异常处理。

约定：
  - 错误响应固定为 {"code", "message", "detail"}，detail 可以为 null；**响应体里永远不带堆栈**。
  - 请求 ID：优先用客户端传来的 X-Request-ID，否则生成 12 位；写进 scope 的 state 和响应头，
    日志用同一个 ID 串起来（格式里带 [request_id]）。
"""
import contextvars
import logging
import time
import uuid

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException

REQUEST_ID = contextvars.ContextVar('request_id', default='-')
_log = logging.getLogger('backend')
_access = logging.getLogger('backend.access')

_HTTP_CODES = {
    400: 'bad_request', 401: 'unauthorized', 403: 'forbidden', 404: 'not_found',
    405: 'method_not_allowed', 409: 'conflict', 413: 'payload_too_large',
    422: 'invalid_request',
}
_HTTP_MESSAGES = {
    400: '请求无法完成', 401: '未授权', 403: '没有权限', 404: '接口不存在',
    405: '请求方法不允许', 409: '资源冲突', 413: '请求体太大', 422: '请求参数不合法',
}


class ApiError(Exception):
    """可预期错误：路由或服务层抛出，统一处理器会把它变成 {code, message, detail}。"""

    def __init__(self, code, message, status=400, detail=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.detail = detail


class RequestIDMiddleware:
    """每个请求一个 ID：进日志、进响应头，出错时也一样。"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        rid = _client_id(scope) or uuid.uuid4().hex[:12]
        scope.setdefault('state', {})['request_id'] = rid
        REQUEST_ID.set(rid)
        started = time.perf_counter()
        status = 500          # 没走到响应就被打断时，按 500 记
        response_started = False

        async def _send(message):
            nonlocal status, response_started
            if message['type'] == 'http.response.start':
                response_started = True
                status = message['status']
                MutableHeaders(scope=message)['X-Request-ID'] = rid
            await send(message)

        try:
            await self.app(scope, receive, _send)
        except Exception as exc:
            # 未捕获异常：在这里结束响应，不抛给 Starlette 的 ServerErrorMiddleware。
            # 原因（2026-12-04 实测）：uvicorn 0.56 + Starlette 1.10 在“响应发完又抛异常”
            # 的路径上只发出了响应头、正文丢掉，客户端会一直等。堆栈只进日志，响应体不带。
            _log.error('未处理异常 %s %s request_id=%s', scope.get('method'), scope.get('path'),
                       rid, exc_info=exc)
            try:
                from backend.crash import write_crash
                write_crash(exc, context='请求 %s %s request_id=%s'
                            % (scope.get('method'), scope.get('path'), rid))
            except Exception:
                pass
            if not response_started:
                resp = JSONResponse(status_code=500,
                                    content={'code': 'internal_error',
                                             'message': '服务内部错误，请重试',
                                             'detail': None},
                                    headers={'X-Request-ID': rid})
                await resp(scope, receive, send)
                status = 500
            else:
                raise
        finally:
            ms = (time.perf_counter() - started) * 1000
            _access.info('%s %s -> %s %.0fms request_id=%s',
                         scope.get('method'), scope.get('path'), status, ms, rid)


class _RequestIDFilter(logging.Filter):
    def filter(self, record):
        if not hasattr(record, 'request_id'):
            record.request_id = REQUEST_ID.get()
        return True


def configure_logging(level=logging.INFO):
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s'))
    handler.addFilter(_RequestIDFilter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)


def _client_id(scope):
    for k, v in scope.get('headers') or []:
        if k == b'x-request-id':
            val = v.decode('latin-1').strip()
            return val or None
    return None


def _rid(request):
    rid = (request.scope.get('state') or {}).get('request_id') or REQUEST_ID.get()
    return rid


def _json(status, code, message, detail, rid):
    headers = {'X-Request-ID': rid} if rid and rid != '-' else None
    return JSONResponse(status_code=status,
                        content={'code': code, 'message': message, 'detail': detail},
                        headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request, exc: ApiError):
        return _json(exc.status, exc.code, exc.message, exc.detail, _rid(request))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request, exc: StarletteHTTPException):
        status = exc.status_code
        detail = exc.detail
        if isinstance(detail, str) and detail not in ('Not Found', 'Method Not Allowed'):
            message = detail
            detail = None
        else:
            message = _HTTP_MESSAGES.get(status, '请求无法完成')
            detail = None if isinstance(detail, str) else detail
        return _json(status, _HTTP_CODES.get(status, 'http_error'), message, detail, _rid(request))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request, exc: RequestValidationError):
        errors = exc.errors()
        missing = bool(errors) and all(e.get('type') == 'missing' for e in errors)
        detail = [{'loc': list(e.get('loc') or []), 'msg': e.get('msg'), 'type': e.get('type')}
                  for e in errors]
        return _json(400,
                     'missing_field' if missing else 'invalid_request',
                     '缺少必填参数' if missing else '请求参数不合法',
                     detail, _rid(request))

    # 兜底：正常路径上未捕获异常已被 RequestIDMiddleware 收住；这里防其它中间件抛错。
    @app.exception_handler(Exception)
    async def _internal_error(request, exc: Exception):
        rid = _rid(request)
        _log.error('未处理异常 %s %s request_id=%s', request.method, request.url.path, rid,
                   exc_info=exc)
        try:
            from backend.crash import write_crash
            write_crash(exc, context='请求 %s %s request_id=%s'
                        % (request.method, request.url.path, rid))
        except Exception:
            pass
        return _json(500, 'internal_error', '服务内部错误，请重试', None, rid)
