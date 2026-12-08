# -*- coding: utf-8 -*-
"""数据目录写白名单（阶段 4 · 5.4）。

约定：**更新期间**，对 `data/` 的写入只允许两类：
  - backup：写 `data/backups/` 下的备份文件；
  - restore：写 `data/purchase.db`（恢复）。
其他任何写入（日志、JSON、导出、临时文件）在更新上下文中一律拒绝。

平时（不在更新上下文）不拦截应用自身的正常写入，只提供同一套校验函数给更新流程用。
这是策略层：调用方在写数据目录前调 `check_data_write` / 用 `open_data_write`，
测试与更新流程用 `writes()` 审计实际发生过的写入。
"""
import sys
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import List, Optional, Tuple

_TOOLS = Path(__file__).resolve().parents[1] / 'scripts'
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from paths import DATA_DIR as _DATA_DIR  # noqa: E402

DEFAULT_DATA_DIR = Path(_DATA_DIR)
ALLOWED_UPDATE_PURPOSES = ('backup', 'restore')

_lock = threading.Lock()
_state = threading.local()
_writes: List[Tuple[str, str]] = []


class DataWriteError(PermissionError):
    """更新期间试图向 data/ 写白名单以外的内容。"""


def _in_update() -> bool:
    return bool(getattr(_state, 'update', False))


@contextmanager
def update_session():
    """进入“更新过程”：期间数据目录只允许 backup / restore。"""
    previous = getattr(_state, 'update', False)
    _state.update = True
    try:
        yield
    finally:
        _state.update = previous


def in_update() -> bool:
    return _in_update()


def check_data_write(path, purpose: str, data_root: Optional[Path] = None) -> None:
    root = Path(data_root or DEFAULT_DATA_DIR).resolve()
    p = Path(path).resolve()
    try:
        p.relative_to(root)
    except ValueError:
        return  # 不在数据目录内，不归这个策略管

    if _in_update() and purpose not in ALLOWED_UPDATE_PURPOSES:
        raise DataWriteError(
            '更新期间不允许写 data/（用途=%r，路径=%s）；只允许 backup / restore' % (purpose, p)
        )
    if purpose == 'backup':
        backups = (root / 'backups').resolve()
        if p != backups and backups not in p.parents:
            raise DataWriteError('备份只能写 data/backups/：%s' % p)
    elif purpose == 'restore':
        expected = (root / 'purchase.db').resolve()
        if p != expected:
            raise DataWriteError('恢复只能写 %s：%s' % (expected, p))
    with _lock:
        _writes.append((purpose, str(p)))


def open_data_write(path, mode: str = 'w', *, encoding: str = 'utf-8',
                    purpose: str = 'runtime', data_root: Optional[Path] = None):
    """给需要写数据目录的代码用的受控 open；更新期间白名单以外会抛错。"""
    check_data_write(path, purpose, data_root)
    return open(path, mode, encoding=encoding)


def writes() -> List[Tuple[str, str]]:
    with _lock:
        return list(_writes)


def clear_writes() -> None:
    with _lock:
        _writes.clear()
