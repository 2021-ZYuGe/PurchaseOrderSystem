# -*- coding: utf-8 -*-
"""后端入口（阶段 2）。

启动（在项目根目录）：
    运行环境\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8899

配置：环境变量 CAIGOU_CONFIG（配置文件路径）、CAIGOU_PORT、CAIGOU_MACHINE_NAME，
      以及 配置/本机.json。配置有问题时直接退出（exit 2）并列出问题。
"""
import logging
import sys
from pathlib import Path

from fastapi import FastAPI

from backend.api.health import router as health_router
from backend.config import ConfigError, load_config

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
_log = logging.getLogger('backend')

try:
    _config = load_config()
except ConfigError as e:
    print('[配置错误] %s' % e, file=sys.stderr)
    raise SystemExit(2)

for _src in _config.contract_sources:
    if not Path(_src).is_dir():
        _log.warning('合同来源目录不可访问（仍可启动，页面上会提示）: %s', _src)

app = FastAPI(
    title='采购下单系统 · 后端',
    description='只返回 JSON。旧页面在切换完成前继续由 工具/打开系统_静默.py 提供。',
    version='0.1.0',
)
app.state.config = _config
app.include_router(health_router)
