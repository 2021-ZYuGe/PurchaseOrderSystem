# -*- coding: utf-8 -*-
"""按合同正文首部的「供货单位（乙方）」校正台账里的供应商名

历史台账里有一部分合同挂错了供应商：早期解析先扫段落再扫表格，
而首部抬头在表格里、附件/开户名里可能抄错（S24014612 把“玩具”写成“玩县”），
于是空名字、条款文字、错别字都进了台账。

用法：
  python 按合同正文校正供应商名.py            # 只打印差异，不写库
  python 按合同正文校正供应商名.py --apply    # 执行
"""
import importlib.util
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
_HERE = str(Path(__file__).resolve().parent)     # 定位自身目录，只为能 import 同目录的模块
if _HERE not in sys.path:                       # 被别的进程用 importlib 加载时用得上
    sys.path.insert(0, _HERE)
from paths import TOOLS_DIR as HERE, ROOT, DATA_DIR  # 唯一路径定义见 paths.py

import sqlite_store
from contract_sources import ContractSourcesError, require_contract_sources


def load_gen():
    spec = importlib.util.spec_from_file_location("gen_db_fix", os.path.join(HERE, "_工具_生成数据库.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def norm(name):
    s = unicodedata.normalize("NFKC", name or "")
    return re.sub(r"[\s　《》]", "", s)


def doc_index(dirs=None):
    if dirs is None:
        dirs = require_contract_sources()
    idx = {}
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for dp, dn, fn in os.walk(d):
            for n in fn:
                if n.lower().endswith(".docx") and not n.startswith("~$"):
                    m = re.match(r"(S\d{8})", n, re.I)
                    if m:
                        idx.setdefault(m.group(1).upper(), os.path.join(dp, n))
    return idx


def rename_supplier(conn, old, new):
    conn.execute("UPDATE suppliers SET name=? WHERE name=?", (new, old))
    conn.execute("UPDATE contracts SET supplier_name=? WHERE supplier_name=?", (new, old))
    conn.execute("UPDATE historical_order_items SET supplier_name=? WHERE supplier_name=?", (new, old))
    conn.execute("UPDATE supplier_main_contracts SET supplier_name=? WHERE supplier_name=?", (new, old))
    conn.execute("UPDATE product_supplier_names SET supplier_name=? WHERE supplier_name=?", (new, old))
    conn.execute("UPDATE supplier_profiles SET name=? WHERE name=?", (new, old))
    src = conn.execute("SELECT * FROM supplier_contract_terms WHERE supplier_name=?", (old,)).fetchone()
    if src is not None:
        dst = conn.execute("SELECT * FROM supplier_contract_terms WHERE supplier_name=?", (new,)).fetchone()
        if dst is None:
            conn.execute("UPDATE supplier_contract_terms SET supplier_name=? WHERE supplier_name=?", (new, old))
        else:
            if (src["end_date"] or "") > (dst["end_date"] or ""):
                conn.execute(
                    "UPDATE supplier_contract_terms SET start_date=?, end_date=?, note=?, updated_at=? "
                    "WHERE supplier_name=?",
                    (src["start_date"], src["end_date"], src["note"], src["updated_at"], new))
            conn.execute("DELETE FROM supplier_contract_terms WHERE supplier_name=?", (old,))


def rewrite_contract_json(fixes):
    """把按合同校正后的供应商写回两个会自动回导的 JSON，否则下次签名变化又被旧值覆盖。"""
    targets = [
        (os.path.join(DATA_DIR, "供应商主合同信息.json"), lambda d: d.get("合同记录", [])),
        (os.path.join(DATA_DIR, "合同提取记录.json"), lambda d: d),
    ]
    for path, pick in targets:
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        changed = 0
        for item in pick(data) or []:
            if not isinstance(item, dict):
                continue
            key = (str(item.get("合同号") or ""), str(item.get("文件名") or ""))
            if key in fixes and item.get("供应商") != fixes[key]:
                item["供应商"] = fixes[key]
                changed += 1
        if changed:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            print("  JSON 校正 %d 处：%s" % (changed, os.path.basename(path)))


def resolve_dirs(argv=None):
    """显式目录参数优先（忽略 --apply 等开关）；否则读取合同来源目录配置。"""
    args = sys.argv[1:] if argv is None else argv
    explicit = [a for a in args if not a.startswith("--")]
    if explicit:
        return explicit
    return require_contract_sources()


def main():
    apply = "--apply" in sys.argv
    try:
        dirs = resolve_dirs()
    except ContractSourcesError as exc:
        print(exc)
        return
    gen = load_gen()
    from docx import Document

    sqlite_store.ensure_database()
    idx = doc_index(dirs)
    with sqlite_store.session() as conn:
        rows = conn.execute("SELECT id, contract_no, filename, supplier_name FROM contracts").fetchall()
        supplier_names = [r[0] for r in conn.execute("SELECT name FROM suppliers")]

    def resolve(real):
        if real in supplier_names:
            return real, None
        cands = [n for n in supplier_names if norm(n) == norm(real)]
        if len(cands) == 1:
            return real, cands[0]          # 需要把旧名改成正文里的写法
        return None, None

    plan, renames, skipped = [], {}, []
    for row in rows:
        path = idx.get((row["contract_no"] or "").upper())
        if not path:
            continue
        try:
            doc = Document(path)
            gen.accept_revisions(doc)
        except Exception:
            continue
        real = ""
        for cand in gen.supplier_candidates(doc):
            if not gen.is_dirty_name(cand):
                real = cand
                break
        if not real:
            for cand in gen.supplier_fallbacks(doc):
                real = cand
                break
        if not real or real == (row["supplier_name"] or ""):
            continue
        target, rename_from = resolve(real)
        if not target:
            skipped.append((row["contract_no"], row["supplier_name"], real))
            continue
        if rename_from:
            renames[rename_from] = target
            supplier_names = [target if n == rename_from else n for n in supplier_names]
            supplier_names.append(target)
        plan.append((row["id"], row["contract_no"], row["filename"], row["supplier_name"], target))

    print("可校正 %d 条，跳过 %d 条（目标供应商不存在）" % (len(plan), len(skipped)))
    for _cid, no, _fn, old, new in plan:
        print("  %s | %s -> %s" % (no, old or "(空)", new))
    for no, old, real in skipped:
        print("  [跳过] %s | %s -> %s" % (no, old, real))
    if not apply:
        print("\n（未写库；确认后加 --apply 执行）")
        return

    sqlite_store.backup_database(reason="fix_supplier_names")
    with sqlite_store.session(write=True) as conn:
        for old, new in renames.items():
            rename_supplier(conn, old, new)
        for cid, _no, _fn, _old, new in plan:
            conn.execute("UPDATE contracts SET supplier_name=? WHERE id=?", (new, cid))
    fixes = {(no or "", fn or ""): new for _cid, no, fn, _old, new in plan}
    rewrite_contract_json(fixes)
    if renames:
        try:
            import 合并重复供应商 as merge_mod
            merge_mod.rewrite_json(renames)
        except Exception as e:
            print("历史 JSON 改名失败（不影响数据库）：%s" % e)
    sqlite_store.export_data_js()
    print("\n已校正 %d 条合同，改名供应商 %d 家。" % (len(plan), len(renames)))


if __name__ == "__main__":
    main()
