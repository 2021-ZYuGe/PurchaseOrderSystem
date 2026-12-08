# -*- coding: utf-8 -*-
"""旧页面需要的运行时接口：实例徽标、页面长连接、告别、退出。

这些不是业务接口，所以不进 /docs；格式与旧服务一致（页面认这些字段）。
"""
import asyncio
import uuid

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse, Response, StreamingResponse

from backend import __version__, runtime

router = APIRouter(include_in_schema=False)


@router.get('/__ping')
def ping() -> PlainTextResponse:
    # 旧页面徽标解析 pong|目录|版本|其它；目录用项目根，版本用后端版本
    return PlainTextResponse('pong|%s|%s|backend' % (runtime.ROOT, __version__))


@router.get('/__alive')
async def alive(request: Request, id: str = '') -> StreamingResponse:
    cid = (id or uuid.uuid4().hex)[:64]
    runtime.mark_alive(cid)

    async def gen():
        try:
            yield 'retry: 1500\n\n'
            while not runtime.STOP.is_set():
                await asyncio.sleep(2.5)
                yield ': on\n\n'
                runtime.mark_alive(cid)
        finally:
            runtime.mark_bye(cid)

    return StreamingResponse(gen(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-cache'})


@router.post('/__bye')
def bye(id: str = '') -> Response:
    runtime.mark_bye((id or '')[:64])
    return Response(status_code=204)


@router.api_route('/__stop', methods=['GET', 'POST'])
def stop() -> dict:
    runtime.request_stop()
    return {'ok': True}
