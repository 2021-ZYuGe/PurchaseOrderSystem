# -*- coding: utf-8 -*-
"""数据体检：合并重名供应商 → 按正文校正名称 → 回填期限 → 回填甲方。

- 全部复用现有工具，不重写解析 / 合并逻辑；
- 默认写入数据库（先做一致性备份），`--dry-run` 只预览；
- 输出前后对比与每张表的变更；同一库连续跑第二次，变更应为 0。
"""
import hashlib
import json
import os
import subprocess
import sys
import time

import sqlite_store
from paths import TOOLS_DIR

STEPS = [
    ("合并重名供应商", "合并重复供应商.py", ["--apply"], []),
    ("按正文校正名称", "按合同正文校正供应商名.py", ["--apply"], []),
    ("回填合同期限", "回填合同期限.py", [], ["--dry-run"]),
    ("回填合同甲方", "回填合同甲方.py", [], ["--dry-run"]),
]

SNAPSHOT_TABLES = [
    "contracts", "suppliers", "products", "product_aliases",
    "product_categories", "supplier_contract_terms",
]


def _table_digest(conn, table):
    try:
        rows = [tuple(r) for r in conn.execute('SELECT * FROM "%s" ORDER BY rowid' % table).fetchall()]
    except Exception:
        return {"count": 0, "hash": ""}
    blob = repr(rows).encode("utf-8", "replace")
    return {"count": len(rows), "hash": hashlib.sha256(blob).hexdigest()[:16]}


def snapshot():
    sqlite_store.ensure_database()
    with sqlite_store.session() as conn:
        return {t: _table_digest(conn, t) for t in SNAPSHOT_TABLES}


def _diff(before, after):
    out = {}
    for table in SNAPSHOT_TABLES:
        b, a = before.get(table, {}), after.get(table, {})
        out[table] = {
            "before": b.get("count", 0),
            "after": a.get("count", 0),
            "delta": a.get("count", 0) - b.get("count", 0),
            "changed": b.get("hash") != a.get("hash"),
        }
    return out


def _run_step(script, args, timeout=1800):
    cmd = [sys.executable, os.path.join(TOOLS_DIR, script)] + list(args)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run(
        cmd, cwd=TOOLS_DIR, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        input=b"\n" * 8, timeout=timeout,
    )
    # 旧工具在 Windows 控制台可能按 GBK 输出，UTF-8 失败时回退
    try:
        text = proc.stdout.decode("utf-8")
    except UnicodeDecodeError:
        text = proc.stdout.decode("gbk", errors="replace")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return proc.returncode, lines


def main():
    dry = "--dry-run" in sys.argv
    before = snapshot()
    backup = None
    if not dry:
        backup = sqlite_store.backup_database(reason="health_check")
        if backup is None:
            print("数据库不存在，无法体检。")
            return 2

    print("数据体检（%s）" % ("预览，不写库" if dry else "写入，已先备份"))
    if backup:
        print("备份：%s" % backup)
    tools = []
    for idx, (label, script, apply_args, dry_args) in enumerate(STEPS, 1):
        args = dry_args if dry else apply_args
        print("\n[%d/%d] %s …" % (idx, len(STEPS), label))
        code, lines = _run_step(script, args)
        tools.append({"name": label, "exit": code, "summary": lines[-4:]})
        for ln in lines[-4:]:
            print("    " + ln[:160])
        if code != 0:
            print("    该步失败（exit %d），体检中止。" % code)
            report = {"mode": "dry" if dry else "apply", "ok": False,
                      "failed": label, "tools": tools}
            print("REPORT " + json.dumps(report, ensure_ascii=False))
            return 2

    after = snapshot()
    changes = _diff(before, after)
    changed = [t for t, v in changes.items() if v["changed"] or v["delta"]]
    print("\n前后对比：")
    print("  %-24s %8s %8s %6s" % ("表", "前", "后", "变化"))
    for table in SNAPSHOT_TABLES:
        v = changes[table]
        print("  %-24s %8d %8d %6d%s" % (
            table, v["before"], v["after"], v["delta"],
            "  *" if v["changed"] else ""))
    if changed:
        print("\n本次有变化的表：%s" % "、".join(changed))
    else:
        print("\n本次没有任何变化（幂等）。")

    report = {
        "mode": "dry" if dry else "apply",
        "ok": True,
        "backup": backup,
        "changed_tables": changed,
        "changes": changes,
        "tools": tools,
    }
    print("REPORT " + json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
