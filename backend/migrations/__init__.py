# -*- coding: utf-8 -*-
"""数据库版本迁移框架（阶段 4 · 5.1）。

规则：
  - `schema_version` 记录已应用的版本，每个版本只应用一次；
  - 整批未应用的迁移放在**一个事务**里执行，每条迁移再用 SAVEPOINT 包住；
    任意一条失败，整批回滚——不会留下“前几条成功、后几条失败”的半截库。
  - 迁移函数只接收 sqlite3 连接，自己不要 commit / rollback。
"""
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from backend.backup import backup_database


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    up: Callable[[sqlite3.Connection], None]


def _baseline(conn):  # noqa: ARG001  baseline 不建表：现有库的表由 store.init_schema 建
    return None


def _index_by_contract_no(conn):
    from backend.core.store import rebuild_imported_index
    rebuild_imported_index(conn)


def _contract_prices(conn):
    from backend.core.store import ensure_contract_prices
    ensure_contract_prices(conn)


# 现有库的基线：只记录版本，不改变结构。以后的结构变更按版本号往后追加。
MIGRATIONS: List[Migration] = [
    Migration(1, 'baseline', _baseline),
    Migration(2, 'imported_index_by_contract_no', _index_by_contract_no),
    Migration(3, 'contract_item_prices', _contract_prices),
]


def applied_versions(db_path) -> List[int]:
    conn = sqlite3.connect(str(db_path), timeout=30)
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
        ).fetchall()
        if not rows:
            return []
        return sorted(int(r[0]) for r in conn.execute("SELECT version FROM schema_version"))
    finally:
        conn.close()


def migrate(db_path, migrations: Optional[Sequence[Migration]] = None,
            backup: bool = True) -> List[int]:
    """应用所有未执行的迁移，返回本次应用的版本号。

    有 pending 迁移且库文件已存在时，先做一次 `.backup`（升级前备份）。
    整批迁移一个事务：第二条失败时，第一条的建表 / 改数据也会一起回滚。
    """
    path = Path(db_path)
    existed = path.exists()
    items = sorted(list(migrations if migrations is not None else MIGRATIONS), key=lambda m: m.version)
    versions = [m.version for m in items]
    if len(set(versions)) != len(versions):
        raise ValueError('迁移版本号重复：%s' % versions)

    conn = sqlite3.connect(str(path), timeout=30)
    conn.isolation_level = None  # 手动控制事务
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_version ("
            " version INTEGER PRIMARY KEY,"
            " name TEXT NOT NULL,"
            " applied_at TEXT NOT NULL)"
        )
        applied = {int(r[0]) for r in conn.execute("SELECT version FROM schema_version")}
        pending = [m for m in items if m.version not in applied]
        if not pending:
            return []

        if backup and existed:
            conn.close()
            backup_database(path, reason='before_migration')
            conn = sqlite3.connect(str(path), timeout=30)
            conn.isolation_level = None

        conn.execute('BEGIN IMMEDIATE')
        try:
            for m in pending:
                conn.execute('SAVEPOINT mig_%d' % m.version)
                try:
                    m.up(conn)
                    conn.execute(
                        'INSERT INTO schema_version(version, name, applied_at) VALUES(?,?,?)',
                        (m.version, m.name, time.strftime('%Y-%m-%d %H:%M:%S')),
                    )
                    conn.execute('RELEASE SAVEPOINT mig_%d' % m.version)
                except Exception:
                    conn.execute('ROLLBACK TO SAVEPOINT mig_%d' % m.version)
                    conn.execute('RELEASE SAVEPOINT mig_%d' % m.version)
                    raise
            conn.execute('COMMIT')
        except Exception:
            conn.execute('ROLLBACK')
            raise
        return [m.version for m in pending]
    finally:
        conn.close()
