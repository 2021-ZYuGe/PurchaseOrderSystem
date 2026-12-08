# -*- coding: utf-8 -*-
"""单进程启动入口（给 bat 用）。

与 `python -m uvicorn backend.main:app` 的区别：
  - 端口从 配置/本机.json 读，先检查占用（单实例检测，不抢旧系统）；
  - 自动打开浏览器（CAIGOU_NO_BROWSER=1 时不打开）；
  - 启动页面在线监控：所有页面关掉约 6 秒后自动退出（与旧服务一致）。
"""
import os
import sys
import threading
import time
import webbrowser

import uvicorn

from backend import runtime
from backend.app import create_app
from backend.config import ConfigError, load_config
from backend.crash import install_process_hooks
from backend.errors import configure_logging

install_process_hooks()


def _open_when_ready(port):
    for _ in range(120):
        time.sleep(0.5)
        if runtime.port_in_use(port):
            try:
                webbrowser.open('http://127.0.0.1:%d/index.html' % port)
            except Exception:
                pass
            return


def main() -> int:
    try:
        config = load_config()
    except ConfigError as e:
        print('[配置错误] %s' % e, file=sys.stderr)
        return 2
    if runtime.port_in_use(config.port):
        print('[启动失败] 端口 %d 已被占用：可能是旧系统或另一份新版正在运行。\n'
              '先关掉它再启动；旧系统和新版不要同时开。' % config.port, file=sys.stderr)
        return 3

    configure_logging()
    app = create_app(config)
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=config.port,
                                           log_level='warning'))
    runtime.SERVER = server
    threading.Thread(target=runtime.watch_pages, daemon=True).start()
    if os.environ.get('CAIGOU_NO_BROWSER') != '1':
        threading.Thread(target=_open_when_ready, args=(config.port,), daemon=True).start()
    server.run()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
