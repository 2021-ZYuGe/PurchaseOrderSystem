# -*- coding: utf-8 -*-
"""回填合同台账的甲方主体（一次性工具，可重复执行）

识别顺序：合同正文「购货单位（甲方）」→ 文件名里的「普惠 / 兴趣岛」→ 留空（未识别）。
正文优先但只在源文件还在本机时可用；读不到就按文件名判，仍判不出就留空，不猜。

用法：
  双击本文件 = 正式回填
  python 回填合同甲方.py --dry-run  = 只看统计，不写库
"""
import importlib.util
import os
import sys
from pathlib import Path
_HERE = str(Path(__file__).resolve().parent)     # 定位自身目录，只为能 import 同目录的模块
if _HERE not in sys.path:                       # 被别的进程用 importlib 加载时用得上
    sys.path.insert(0, _HERE)
from paths import TOOLS_DIR as HERE, ROOT       # 唯一路径定义见 工具/paths.py

import sqlite_store


def _load_gen():
    spec = importlib.util.spec_from_file_location(
        "gen_db_party_a", os.path.join(HERE, "_工具_生成数据库.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _paths_by_no():
    """单号 -> 仍在磁盘上的 .docx 路径（同一单号多个副本只取一份）"""
    out = {}
    for path in sqlite_store.get_imported_index():
        if not path.lower().endswith(".docx") or not os.path.exists(path):
            continue
        no = sqlite_store.contract_no_of(path)
        if no:
            out.setdefault(no.upper(), path)
    return out


def main():
    dry = "--dry-run" in sys.argv
    gen = _load_gen()
    from docx import Document

    sqlite_store.ensure_database()
    by_no = _paths_by_no()
    with sqlite_store.session() as conn:
        rows = conn.execute(
            "SELECT id, filename, contract_no, party_a_name FROM contracts").fetchall()

    changes, stats = [], {}
    for row in rows:
        name = ""
        path = by_no.get((row["contract_no"] or "").strip().upper())
        if path:
            try:
                name = gen.parse_party_a(Document(path))
            except Exception:
                name = ""
        if not name:
            name = gen.party_a_from_filename(row["filename"])
        key = name or "未识别"
        stats[key] = stats.get(key, 0) + 1
        if name and name != (row["party_a_name"] or ""):
            changes.append((name, row["id"]))

    print("合同台账 %d 条，甲方分布：" % len(rows))
    for k in sorted(stats, key=lambda x: -stats[x]):
        print("  %s：%d 份" % (k, stats[k]))
    print("可写入/更新 %d 条" % len(changes))
    if dry:
        print("（--dry-run 只预览，数据库未改动）")
        return
    if changes:
        with sqlite_store.session(write=True) as conn:
            conn.executemany("UPDATE contracts SET party_a_name=? WHERE id=?", changes)
        print("已写入 %d 条" % len(changes))
    else:
        print("无需更新")
    try:
        sqlite_store.export_data_js()
    except Exception as e:
        print("网页缓存重建失败（不影响数据库）：%s" % e)


if __name__ == "__main__":
    main()
    try:
        input("\n按回车关闭…")
    except EOFError:
        pass
