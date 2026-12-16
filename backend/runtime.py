# -*- coding: utf-8 -*-
"""运行时：页面在线信号、自动退出、单实例用的端口占用检查。

旧页面的 _alive.js 靠 /__alive 长连接判断“还有没有页面开着”；
所有页面关掉约 6 秒后服务自动退出（一键更新进行中不退出）——这是旧系统的使用习惯，保留。
"""
import os
import sys
import threading
import time
import uuid
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[1] / 'scripts'
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from paths import ROOT, WEB_DIR as _WEB_DIR, DATA_DIR, FRONTEND_DIST  # noqa: E402  唯一路径定义见 scripts/paths.py

# 运行时静态资源（产品图片、导出的合同、data.js 缓存、favicon）始终来自 static/
STATIC_DIR = Path(_WEB_DIR)
# 前端页面默认托管 frontend/dist（构建产物）；CAIGOU_STATIC_DIR 可覆盖
WEB_DIR = Path(os.environ.get('CAIGOU_STATIC_DIR') or FRONTEND_DIST)
# 兼容旧名字：图片与导出目录仍从 static/ 取
LEGACY_WEB_DIR = STATIC_DIR

# 每个服务进程一个随机 id：页面据此判断“系统是否重新启动”，用于启动时清空下单草稿
BOOT_ID = uuid.uuid4().hex

_LOCK = threading.Lock()
_ALIVE = {}            # 页面连接 id -> 最后活动时间
_SEEN = False          # 是否出现过页面（没页面时不要自动退出）
SERVER = None          # uvicorn.Server（serve.py 里赋值）
STOP = threading.Event()


def mark_alive(cid):
    global _SEEN
    with _LOCK:
        _ALIVE[cid] = time.time()
        _SEEN = True


def mark_bye(cid):
    with _LOCK:
        _ALIVE.pop(cid, None)


def alive_count():
    with _LOCK:
        return len(_ALIVE)


def seen_pages():
    return _SEEN


def request_stop():
    STOP.set()
    if SERVER is not None:
        SERVER.should_exit = True


def watch_pages(grace=6.0):
    """页面全关 grace 秒后自动退出；一键更新进行中不退出（与旧服务一致）。"""
    empty_since = None
    while not STOP.is_set():
        time.sleep(0.5)
        if not _SEEN:
            empty_since = None
            continue
        sync_running = False
        try:
            from backend.services.legacy import sync_status
            sync_running = sync_status().get('state') == 'running'
        except Exception:
            pass
        download_running = False
        try:
            from backend.services.download import is_running as download_running_check
            download_running = download_running_check()
        except Exception:
            pass
        if alive_count() == 0 and not sync_running and not download_running:
            if empty_since is None:
                empty_since = time.time()
            elif time.time() - empty_since >= grace:
                request_stop()
                return
        else:
            empty_since = None


def port_in_use(port, host='127.0.0.1', timeout=0.3):
    import socket
    with socket.socket() as s:
        s.settimeout(timeout)
        return s.connect_ex((host, int(port))) == 0
