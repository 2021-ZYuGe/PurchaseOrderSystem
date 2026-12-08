# -*- coding: utf-8 -*-
"""崩溃落盘：未捕获异常写到 data/日志/crash_*.txt（含堆栈、版本、程序/数据目录）。

测试或特殊部署可用环境变量 CAIGOU_CRASH_DIR 指定目录。
写崩溃报告本身绝不能再抛异常，否则会把原始故障掩盖掉。
"""
import os
import sys
import threading
import time
import traceback
from pathlib import Path

from backend import __version__
from backend.runtime import DATA_DIR, ROOT


def crash_dir() -> Path:
    override = os.environ.get('CAIGOU_CRASH_DIR')
    return Path(override) if override else Path(DATA_DIR) / '日志'


def write_crash(exc: BaseException, context: str = '') -> Path:
    path = None
    try:
        d = crash_dir()
        d.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime('%Y%m%d_%H%M%S') + ('_%06d' % (time.time_ns() % 1000000))
        path = d / ('crash_%s.txt' % stamp)
        lines = [
            '采购下单系统 · 崩溃报告',
            '时间：%s' % time.strftime('%Y-%m-%d %H:%M:%S'),
            '版本：%s' % __version__,
            '程序目录：%s' % ROOT,
            '数据目录：%s' % DATA_DIR,
            '线程：%s' % threading.current_thread().name,
            '上下文：%s' % (context or '—'),
            '',
            ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
        ]
        path.write_text('\n'.join(lines), encoding='utf-8')
    except Exception:
        try:
            print('[崩溃报告写入失败]', file=sys.stderr)
            traceback.print_exception(type(exc), exc, exc.__traceback__)
        except Exception:
            pass
    return path


def install_process_hooks() -> None:
    def _hook(exc_type, exc, tb):
        try:
            write_crash(exc, context='进程未捕获异常')
        finally:
            sys.__excepthook__(exc_type, exc, tb)

    def _thread_hook(args):
        write_crash(args.exc_value or RuntimeError('线程异常'),
                    context='线程未捕获异常：%s' % getattr(args.thread, 'name', '?'))

    sys.excepthook = _hook
    threading.excepthook = _thread_hook
