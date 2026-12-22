# -*- coding: utf-8 -*-
"""后端入口（阶段 2）。

启动（在项目根目录）：
    运行环境\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8899

配置：环境变量 CAIGOU_CONFIG（配置文件路径）、CAIGOU_PORT、CAIGOU_MACHINE_NAME，
      以及 config/本机.json。配置有问题时直接退出（exit 2）并列出问题。
"""
import sys

from backend.app import create_app
from backend.config import ConfigError, load_config
from backend.crash import install_process_hooks
from backend.errors import configure_logging

install_process_hooks()

try:
    _config = load_config()
except ConfigError as e:
    print('[配置错误] %s' % e, file=sys.stderr)
    raise SystemExit(2)

configure_logging()
try:
    from backend.core import store
    if not store.DB_PATH.exists():
        store.ensure_empty_database()  # 新电脑缺库：建空库，由首次配置向导导入合同重建
except Exception as e:
    print('[启动失败] 无法创建空数据库：%s' % e, file=sys.stderr)
    raise SystemExit(2)
app = create_app(_config)
