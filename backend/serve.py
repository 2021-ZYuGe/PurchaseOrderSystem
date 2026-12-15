# -*- coding: utf-8 -*-
"""单进程启动入口（给 bat 用）。

与 `python -m uvicorn backend.main:app` 的区别：
  - 端口从 config/本机.json 读，先检查占用（单实例检测，不抢旧系统）；
  - 自动打开浏览器（CAIGOU_NO_BROWSER=1 时不打开）；
  - 启动页面在线监控：所有页面关掉约 6 秒后自动退出（与旧服务一致）。
"""
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from backend import runtime
from backend.app import create_app
from backend.config import ConfigError, load_config
from backend.crash import install_process_hooks
from backend.errors import configure_logging

install_process_hooks()


def app_window_command(exe, url):
    """Chrome/Edge 的 --app 模式：独立窗口、无地址栏；任务栏用页面 favicon。"""
    return [str(exe), '--app=' + url, '--new-window']


def _app_browser():
    local = os.environ.get('LOCALAPPDATA', '')
    candidates = [
        Path(local) / 'Google/Chrome/Application/chrome.exe',
        Path('C:/Program Files/Google/Chrome/Application/chrome.exe'),
        Path('C:/Program Files (x86)/Google/Chrome/Application/chrome.exe'),
        Path(local) / 'Microsoft/Edge/Application/msedge.exe',
        Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'),
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


def _open_app_window(url):
    exe = _app_browser()
    if exe:
        try:
            subprocess.Popen(app_window_command(exe, url), close_fds=True)
            return True
        except Exception:
            pass
    try:
        webbrowser.open(url)  # 没有 Chrome/Edge 时退回默认浏览器（有地址栏）
    except Exception:
        pass
    return False


def _open_when_ready(port):
    for _ in range(120):
        time.sleep(0.5)
        if runtime.port_in_use(port):
            # 带时间戳参数：绕开 Chrome 里上次缓存的旧 index.html（即使旧响应没有 Cache-Control）
            _open_app_window('http://127.0.0.1:%d/index.html?v=%d' % (port, int(time.time() * 1000)))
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
