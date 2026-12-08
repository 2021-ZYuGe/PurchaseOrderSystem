# -*- coding: utf-8 -*-
"""测试用 ASGI 客户端（纯标准库，不装 httpx）。

用法：
    status, headers, body, error = call_app(app, '/api/health')
    status, headers, data, error = json_call(app, '/api/products', query={'q': '麦克风'})
"""
import asyncio
import json
import tempfile
import urllib.parse
from pathlib import Path

from backend.config import LocalConfig


def make_config(machine='测试机', port=8899):
    return LocalConfig(contract_sources=(str(Path(tempfile.gettempdir())),),
                       machine_name=machine, port=port, path=Path('测试-配置.json'))


async def call_app_async(app, path, method='GET', query=b'', headers=None, body=b''):
    """在已经运行的事件循环里执行一次 ASGI 请求（并发测试用）。"""
    if isinstance(query, dict):
        query = urllib.parse.urlencode(query).encode('utf-8')
    elif isinstance(query, str):
        query = query.encode('utf-8')
    scope = {
        'type': 'http', 'asgi': {'version': '3.0', 'spec_version': '2.3'},
        'http_version': '1.1', 'method': method, 'scheme': 'http', 'root_path': '',
        'path': path, 'raw_path': path.encode('utf-8'), 'query_string': query,
        'headers': [(k.lower().encode('latin-1'), v.encode('latin-1')) for k, v in (headers or [])],
        'client': ('127.0.0.1', 45678), 'server': ('127.0.0.1', 8899),
    }
    messages = []
    state = {'sent_request': False}
    idle = asyncio.Event()

    async def receive():
        if not state['sent_request']:
            state['sent_request'] = True
            return {'type': 'http.request', 'body': body, 'more_body': False}
        # 请求体发完后连接保持打开（真实浏览器就是这样）。
        # 若立刻回 http.disconnect，Starlette 的文件响应会以为客户端走了、中止发正文。
        await idle.wait()
        return {'type': 'http.disconnect'}

    async def send(message):
        messages.append(message)

    error = None
    try:
        await app(scope, receive, send)
    except BaseException as e:      # 正常情况下 500 已被中间件收住，这里应为 None
        error = e
    status = next((m['status'] for m in messages if m['type'] == 'http.response.start'), None)
    hdrs = {}
    for m in messages:
        if m['type'] == 'http.response.start':
            hdrs = {k.decode('latin-1').lower(): v.decode('latin-1') for k, v in m['headers']}
    raw = b''.join(m.get('body', b'') for m in messages if m['type'] == 'http.response.body')
    return status, hdrs, raw, error


def call_app(app, path, method='GET', query=b'', headers=None, body=b''):
    """执行一次 ASGI 请求，返回 (status, headers, body, 未捕获异常)。"""
    return asyncio.run(call_app_async(app, path, method=method, query=query,
                                      headers=headers, body=body))


def json_call(app, path, method='GET', payload=None, query=None, headers=None):
    body = b''
    hs = list(headers or [])
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        hs.append(('Content-Type', 'application/json'))
    status, hdrs, raw, error = call_app(app, path, method=method, query=query or b'',
                                        headers=hs, body=body)
    data = json.loads(raw) if raw else None
    return status, hdrs, data, error


def sample_payload(kind='batch'):
    return {
        'contract_type': kind, 'remember': False,
        'party_a': {'name': '接口测试甲方有限公司', 'credit_code': '91440100MA000000X0',
                    'contact': '甲', 'tel': '13800000000', 'email': 'a@example.com', 'addr': '地址甲'},
        'party_b': {'name': '接口测试供应商', 'credit_code': '91440100MA000000Y1',
                    'contact': '乙', 'tel': '13900000000', 'email': 'b@example.com', 'wechat': '',
                    'addr': '地址乙', 'bank_name': '接口测试供应商',
                    'bank_account': '6222000000000000', 'bank_open': '测试银行'},
        'sign': {'date': '2026-12-04', 'years': '1', 'place': '广州市'},
        'terms': {'tax_rate': '13%', 'invoice_type': '专票', 'invoice_days': '15',
                  'pay_days': '15', 'delivery_days': '10', 'reconcile_days': '2',
                  'invalid_order_pct': '10', 'delivery_addr': '地址乙',
                  'order_amount': '12500', 'pay_mode': 'p30'},
    }
