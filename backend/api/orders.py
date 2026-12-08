# -*- coding: utf-8 -*-
"""订单资源（占位）。

下单不落库：金额计算、清单导出都在前端完成。本资源要等「订单历史」独立变更
（见 proposal 的 Out of Scope）才会出现端点；现在只保留空的 router，避免以后
加路由时再改 app.py。
"""
from fastapi import APIRouter

router = APIRouter(prefix='/api/orders', tags=['orders'])
