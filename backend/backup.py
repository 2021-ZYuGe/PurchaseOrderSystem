# -*- coding: utf-8 -*-
"""数据库备份：用 SQLite 的 backup API（不是直接复制文件），升级前调用。

为什么不用 shutil.copy2：库开着 WAL 时，直接复制可能拿到“主文件已更新、WAL 还没合并”的
半截状态；backup API 会按一致性快照生成可独立打开的库。

文件落在库同级的 `backups/`，命名与旧系统一致：`purchase_<时间戳>_<原因>.db`。
写临时文件、校验 `PRAGMA integrity_check` 通过后再原子改名，避免留下半个备份。
"""
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Optional


def backup_database(db_path, reason: str = 'manual',
                    backup_dir: Optional[Path] = None) -> Optional[Path]:
    db = Path(db_path)
    if not db.exists():
        return None
    target_dir = Path(backup_dir) if backup_dir else db.parent / 'backups'
    target_dir.mkdir(parents=True, exist_ok=True)

    stamp = time.strftime('%Y%m%d_%H%M%S') + ('_%06d' % (time.time_ns() % 1000000))
    target = target_dir / ('purchase_%s_%s.db' % (stamp, reason))
    tmp = target.with_name(target.name + '.tmp')

    try:
        with closing(sqlite3.connect(str(db))) as source, \
                closing(sqlite3.connect(str(tmp))) as dest:
            source.backup(dest)
        with closing(sqlite3.connect(str(tmp))) as check:
            result = check.execute('PRAGMA integrity_check').fetchone()
            if not result or str(result[0]).lower() != 'ok':
                raise RuntimeError('备份完整性校验失败：%r' % (result,))
        os.replace(str(tmp), str(target))
        return target
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise
