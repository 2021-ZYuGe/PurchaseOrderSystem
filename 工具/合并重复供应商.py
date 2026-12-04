# -*- coding: utf-8 -*-
"""合并被“写法差异”拆开的供应商（一次性工具，可重复执行）

同一家公司在合同里可能写成：
  萌创优品（广东）玩具制品有限公司 / 萌创优品(广东)玩具制品有限公司 / 玩县（错别字）
早期版本还会把名字截断成「萌创优品」。它们各自成了独立供应商，产品和合同被摊开。

判定（三类，取并集）：
  1. 归一化后同名：全角/半角括号、空格、书名号
  2. 高度相似：同前缀且字面差异很小（错别字）
  3. 0 合同的短名，是唯一长名的前缀，且产品有重叠

用法：
  python 合并重复供应商.py            # 只打印方案，不写库
  python 合并重复供应商.py --apply    # 执行
  python 合并重复供应商.py --apply --map "旧名=新名"
"""
import difflib
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
_HERE = str(Path(__file__).resolve().parent)     # 定位自身目录，只为能 import 同目录的模块
if _HERE not in sys.path:                       # 被别的进程用 importlib 加载时用得上
    sys.path.insert(0, _HERE)
from paths import TOOLS_DIR as HERE, ROOT       # 唯一路径定义见 工具/paths.py

import sqlite_store

PROFILE_COLS = ("credit_code", "contact", "tel", "email", "addr", "wechat",
                "legal", "bank_name", "bank_account", "bank_open", "last_sign", "source")


def norm(name):
    s = unicodedata.normalize("NFKC", name or "")
    s = re.sub(r"[\s　]", "", s)
    s = s.replace("《", "").replace("》", "")
    return s.strip("：:，,。")


def load(conn):
    rows = conn.execute("select id, name from suppliers").fetchall()
    info = {}
    for r in rows:
        products = {x[0] for x in conn.execute(
            "select product_id from supplier_products where supplier_id=?", (r["id"],))}
        contracts = conn.execute(
            "select count(*) from contracts where supplier_name=?", (r["name"],)).fetchone()[0]
        info[r["name"]] = {"id": r["id"], "contracts": contracts, "products": products}
    return info


def build_plan(info, alias):
    live = [n for n in info if n not in alias]

    def agg(name):
        contracts, products = info[name]["contracts"], set(info[name]["products"])
        for k, v in alias.items():
            if v == name:
                contracts += info[k]["contracts"]
                products |= info[k]["products"]
        return contracts, products

    groups = []

    # 1) 归一化同名（全角/半角括号、空格）
    buckets = {}
    for n in live:
        buckets.setdefault(norm(n), []).append(n)
    for members in buckets.values():
        if len(members) > 1:
            groups.append(members)

    # 2) 高度相似（错别字）：同前缀、差异很小
    used = {n for g in groups for n in g}
    for i, a in enumerate(live):
        if a in used or len(norm(a)) < 8:
            continue
        for b in live[i + 1:]:
            if b in used or len(norm(b)) < 8 or norm(a)[:6] != norm(b)[:6]:
                continue
            if difflib.SequenceMatcher(None, norm(a), norm(b)).ratio() >= 0.95:
                groups.append([a, b])
                used.update((a, b))

    # 3) 同长度只差一个字，且产品有交集（"玩具"→"玩县"这类笔误）
    used = {n for g in groups for n in g}
    for i, a in enumerate(live):
        if a in used:
            continue
        na = norm(a)
        for b in live[i + 1:]:
            if b in used:
                continue
            nb = norm(b)
            if len(na) != len(nb) or len(na) < 8:
                continue
            diff = [k for k in range(len(na)) if na[k] != nb[k]]
            if len(diff) != 1 or diff[0] < 6:
                continue
            if info[a]["products"] & info[b]["products"]:
                groups.append([a, b])
                used.update((a, b))

    # 4) 0 合同的短名是唯一长名的前缀，且产品有重叠
    for short in live:
        if agg(short)[0] or len(norm(short)) < 3:
            continue
        cands = [n for n in live
                 if n != short and norm(n).startswith(norm(short)) and agg(n)[0] > 0]
        if len(cands) == 1 and info[short]["products"] & info[cands[0]]["products"]:
            groups.append([short, cands[0]])

    # 合并重叠组
    merged = []
    for g in groups:
        for m in merged:
            if set(g) & set(m):
                m.extend(n for n in g if n not in m)
                break
        else:
            merged.append(list(g))

    plan = {}
    for g in merged:
        best = max(g, key=lambda n: (agg(n)[0], len(agg(n)[1]), len(n)))
        for n in g:
            if n != best:
                plan[n] = best
    return plan


def merge_one(conn, old, new):
    src = conn.execute("select * from suppliers where name=?", (old,)).fetchone()
    dst = conn.execute("select * from suppliers where name=?", (new,)).fetchone()
    if dst is None:
        raise RuntimeError("目标供应商不存在: %s" % new)
    if src is not None:
        conn.execute(
            "INSERT OR IGNORE INTO supplier_products(supplier_id, product_id) "
            "SELECT ?, product_id FROM supplier_products WHERE supplier_id=?",
            (dst["id"], src["id"]))
        conn.execute("DELETE FROM supplier_products WHERE supplier_id=?", (src["id"],))
        conn.execute(
            "UPDATE suppliers SET contract_count=contract_count+?, "
            "main_contract_date=CASE WHEN ? > main_contract_date THEN ? ELSE main_contract_date END "
            "WHERE id=?",
            (src["contract_count"], src["main_contract_date"], src["main_contract_date"], dst["id"]))
        conn.execute("DELETE FROM suppliers WHERE id=?", (src["id"],))

    conn.execute("UPDATE contracts SET supplier_name=? WHERE supplier_name=?", (new, old))
    conn.execute("UPDATE historical_order_items SET supplier_name=? WHERE supplier_name=?", (new, old))
    conn.execute("UPDATE supplier_main_contracts SET supplier_name=? WHERE supplier_name=?", (new, old))
    conn.execute("UPDATE product_supplier_names SET supplier_name=? WHERE supplier_name=?", (new, old))

    # 供应商档案：目标不存在就改名，存在就把空字段补过去
    srcs = conn.execute("select * from supplier_profiles where name=?", (old,)).fetchall()
    dsts = conn.execute("select * from supplier_profiles where name=?", (new,)).fetchall()
    for s in srcs:
        if not dsts:
            conn.execute("update supplier_profiles set name=? where id=?", (new, s["id"]))
            continue
        d = dsts[0]
        for col in PROFILE_COLS:
            if not d[col] and s[col]:
                conn.execute("update supplier_profiles set %s=? where id=?" % col, (s[col], d["id"]))
        conn.execute("delete from supplier_profiles where id=?", (s["id"],))

    # 合同期限手工登记：保留更晚的
    s_term = conn.execute("select * from supplier_contract_terms where supplier_name=?", (old,)).fetchone()
    if s_term is not None:
        d_term = conn.execute("select * from supplier_contract_terms where supplier_name=?", (new,)).fetchone()
        if d_term is None:
            conn.execute("update supplier_contract_terms set supplier_name=? where supplier_name=?", (new, old))
        else:
            if (s_term["end_date"] or "") > (d_term["end_date"] or ""):
                conn.execute(
                    "update supplier_contract_terms set start_date=?, end_date=?, note=?, updated_at=? "
                    "where supplier_name=?",
                    (s_term["start_date"], s_term["end_date"], s_term["note"],
                     s_term["updated_at"], new))
            conn.execute("delete from supplier_contract_terms where supplier_name=?", (old,))


def dedupe_product_names(conn):
    """合并后同一产品可能出现两个一样的供应商名，按原顺序去重重排。"""
    rows = conn.execute(
        "select product_id, supplier_name from product_supplier_names order by product_id, position").fetchall()
    seen = {}
    for r in rows:
        seen.setdefault(r["product_id"], [])
        if r["supplier_name"] not in seen[r["product_id"]]:
            seen[r["product_id"]].append(r["supplier_name"])
    conn.execute("delete from product_supplier_names")
    for pid, names in seen.items():
        for pos, name in enumerate(names):
            conn.execute(
                "insert into product_supplier_names(product_id, position, supplier_name) values(?,?,?)",
                (pid, pos, name))


def rewrite_json(mapping):
    """两个会被自动回导的历史 JSON，名字一起改；否则下次签名变化又长回来。"""
    targets = [
        (os.path.join(ROOT, "data", "合同提取记录.json"), lambda d: d),
        (os.path.join(ROOT, "data", "供应商主合同信息.json"), lambda d: d.get("合同记录", [])),
        (os.path.join(ROOT, "data", "供应商档案.json"), lambda d: d.get("供应商", [])),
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
            if isinstance(item, dict) and item.get("供应商") in mapping:
                item["供应商"] = mapping[item["供应商"]]
                changed += 1
            elif isinstance(item, dict) and item.get("名称") in mapping:
                item["名称"] = mapping[item["名称"]]
                changed += 1
        if changed:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            print("  历史 JSON 改名 %d 处：%s" % (changed, os.path.basename(path)))


def main():
    apply = "--apply" in sys.argv
    manual = {}
    for i, a in enumerate(sys.argv):
        if a == "--map" and i + 1 < len(sys.argv):
            for pair in sys.argv[i + 1].split(","):
                if "=" in pair:
                    old, new = pair.split("=", 1)
                    manual[old.strip()] = new.strip()

    sqlite_store.ensure_database()
    with sqlite_store.session() as conn:
        info = load(conn)

    # 一轮合并后短名才唯一（比如先并掉两个长名变体），所以要迭代到不再变化
    plan = {}
    for _ in range(5):
        step = build_plan(info, plan)
        if not step:
            break
        plan.update(step)

    def resolve(name):
        seen = set()
        while name in plan and name not in seen:
            seen.add(name)
            name = plan[name]
        return name

    plan = {k: resolve(v) for k, v in plan.items()}
    plan = {k: v for k, v in plan.items() if k != v}
    plan.update(manual)

    if not plan:
        print("没有需要合并的供应商。")
        return
    print("建议合并 %d 条：" % len(plan))
    for old, new in plan.items():
        a, b = info.get(old, {}), info.get(new, {})
        print("  %s（合同%d/产品%d） -> %s（合同%d/产品%d）" % (
            old, a.get("contracts", 0), len(a.get("products", [])),
            new, b.get("contracts", 0), len(b.get("products", []))))
    if not apply:
        print("\n（未写库；确认后加 --apply 执行）")
        return

    sqlite_store.backup_database(reason="merge_duplicate_suppliers")
    with sqlite_store.session(write=True) as conn:
        for old, new in plan.items():
            merge_one(conn, old, new)
        dedupe_product_names(conn)
    rewrite_json(plan)
    sqlite_store.export_data_js()
    print("\n已合并 %d 条，data.js 已重建。" % len(plan))


if __name__ == "__main__":
    main()
