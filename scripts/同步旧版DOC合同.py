# -*- coding: utf-8 -*-
"""同步旧版 .doc 合同的台账信息（签约日期 + 合同期限）

系统主流程只认 .docx（产品明细要靠 python-docx 读表格）。但易快报里有一批
合同是另存出来的 .doc 旧格式，正文里的「本合同期限为…」照样是有效信息。
这份工具只做一件事：把这些 .doc 的供应商、签约日期、期限补进合同台账，
让首页到期倒计时不再停在旧合同上；不解析产品，不影响产品库。

- 可重复运行：已存在的合同只补空字段，不会清掉已有的期限。
- --dry-run 只看结果，不写数据库。
"""
import os
import re
import sys
from pathlib import Path
_HERE = str(Path(__file__).resolve().parent)     # 定位自身目录，只为能 import 同目录的模块
if _HERE not in sys.path:                       # 被别的进程用 importlib 加载时用得上
    sys.path.insert(0, _HERE)
from paths import TOOLS_DIR as HERE, ROOT, DATA_DIR  # 唯一路径定义见 paths.py
from contract_sources import ContractSourcesError, require_contract_sources  # noqa: E402
import sqlite_store  # noqa: E402

SEG = re.compile(r"[\u4e00-\u9fa5A-Za-z0-9（）()，。、：；【】\[\]\-—~％%\.]{4,}")
D = (r"[【\[]?\s*(\d{4})\s*[】\]]?\s*年\s*[【\[]?\s*(\d{1,2})\s*[】\]]?\s*月\s*"
     r"[【\[]?\s*(\d{1,2})\s*[】\]]?\s*日")
D_OPT = D + "?"
MAIN_RE = re.compile(r"于" + D + r"[^\n]{0,10}?签订")
TERM_RE = re.compile(r"期限[^。；\n]{0,30}?" + D_OPT + r"\s*起?\s*至\s*" + D_OPT + r"\s*止?")
SIGN_RE = re.compile(r"签署日期[：:]\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日")
NAME_RE = re.compile(r"供货单位[（(]?乙方[）)]?[：:]\s*([^\n]{2,40})")
NAME_RE2 = re.compile(r"乙方[：:]([^\n]{2,40})")
CUT_RE = re.compile(
    r"(?:统一社会信用代码|纳税人识别号|联系人|交货地址|收货地址|送货地址|地址|电话|"
    r"开户行|开户银行|账号|税号)")
MARKERS = ("甲方", "乙方", "合同", "供货单位", "签订")

# 签约甲方：正文「购货单位（甲方）」优先，文件名「普惠x / 兴趣岛x」兜底
PARTY_A_KNOWN = (
    ("普惠", "广州普惠优品电子商贸有限公司"),
    ("兴趣岛", "广州兴趣岛信息科技有限公司"),
)
PARTY_A_RE = re.compile(r"(?:购货单位[（(]?甲方[）)]?|甲方[（(]?购货单位[）)]?|甲方)[：:]([^\n]{2,60})")
PARTY_A_CUT_RE = re.compile(
    r"乙方|供货单位|以下简称|统一社会信用代码|纳税人识别号|法定代表人|联系人|"
    r"电话|地址|开户|账号|税号")


def _text_of(path):
    """旧 .doc 是二进制，正文字符串按 UTF-16LE 或 GBK 存；两种都试，取命中关键词多的。"""
    try:
        data = open(path, "rb").read()
    except OSError:
        return ""
    best, best_score = "", -1
    for enc in ("utf-16-le", "gbk"):
        joined = "".join(SEG.findall(data.decode(enc, "ignore")))
        score = sum(joined.count(k) for k in MARKERS)
        if score > best_score:
            best, best_score = joined, score
    return best


def _iso(y, mo, d):
    return "%04d-%02d-%02d" % (int(y), int(mo), int(d))


def _supplier_of(text):
    m = NAME_RE.search(text) or NAME_RE2.search(text)
    if not m:
        return ""
    name = CUT_RE.split(m.group(1))[0].strip(" ：:，,。")
    return name[:40]


def _party_a_of(text, path):
    m = PARTY_A_RE.search(text)
    name = PARTY_A_CUT_RE.split(m.group(1))[0] if m else ""
    name = re.sub(r"[\s　（）()]", "", name).strip("：:，,。")
    for key, full in PARTY_A_KNOWN:
        if key in name:
            return full
    if name:
        return name[:40]
    base = os.path.basename(path)
    for key, full in PARTY_A_KNOWN:
        if key in base:
            return full
    return ""


def parse_doc(path):
    """返回 {合同号, 文件名, 供应商, 甲方, 主合同日期, 合同起始, 合同截止}"""
    text = _text_of(path)
    if not text:
        return None
    m = MAIN_RE.search(text)
    main = _iso(*m.groups()) if m else ""
    if not main:
        m = SIGN_RE.search(text)
        main = _iso(*m.groups()) if m else ""
    start = end = ""
    m = TERM_RE.search(text)
    if m:
        g = m.groups()
        start, end = _iso(*g[:3]), _iso(*g[3:])
        if end < start:
            start = end = ""
    return {
        "合同号": sqlite_store.contract_no_of(path),
        "文件名": os.path.basename(path),
        "供应商": _supplier_of(text),
        "甲方": _party_a_of(text, path),
        "主合同日期": main,
        "合同起始": start,
        "合同截止": end,
    }


def _walk_docs(roots):
    out, seen = [], set()
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if not d.startswith("_")]
            for n in fn:
                if not n.lower().endswith(".doc") or n.startswith("~$"):
                    continue
                p = os.path.join(dp, n)
                key = os.path.normcase(os.path.abspath(p))
                if key in seen:
                    continue
                seen.add(key)
                out.append(p)
    return out


def _doc_files(paths=None):
    if paths:
        files, roots = [], []
        for p in paths:
            if os.path.isdir(p):
                roots.append(p)
            elif os.path.isfile(p) and str(p).lower().endswith(".doc"):
                files.append(p)
        files.extend(_walk_docs(roots))
        return files
    roots = require_contract_sources()
    return _walk_docs(roots)


def sync(dry_run=False, paths=None, quiet=False):
    """把 .doc 合同的日期/期限补进台账，返回统计字典。"""
    files = _doc_files(paths)
    sqlite_store.ensure_database()
    rows = [dict(r) for r in _query("SELECT contract_no, supplier_name FROM contracts")]
    by_no = {(r["contract_no"] or "").strip().upper() for r in rows}
    names = [r["name"] for r in _query("SELECT name FROM suppliers")]

    def resolve(name):
        if name in names:
            return name
        # 合同正文里的书名号、括号、空格写法常和供应商档案不完全一致
        norm = lambda x: re.sub(r"[\s（）()《》〈〉【】\[\]·・\"'“”‘’]", "", x or "")
        for n in names:
            if norm(n) == norm(name):
                return n
        return ""

    records, skipped, unknown = [], [], []
    seen_no = set()
    for p in files:
        info = parse_doc(p)
        if not info:
            skipped.append((os.path.basename(p), "读不出正文"))
            continue
        if not info["合同号"]:
            skipped.append((info["文件名"], "文件名没有单号"))
            continue
        if not info["供应商"]:
            skipped.append((info["文件名"], "没读到乙方名称"))
            continue
        real = resolve(info["供应商"])
        if not real:
            # 供应商档案里没有（从没进过 .docx 合同）：按正文名称记账，
            # 台账先正确，等以后有产品合同再自动并档
            real = info["供应商"]
            unknown.append((info["文件名"], real))
        info["供应商"] = real
        if not info["主合同日期"] and not info["合同截止"]:
            skipped.append((info["文件名"], "没读到日期"))
            continue
        key = info["合同号"].upper() or info["文件名"]
        if key in seen_no:          # 同一份合同在多个下载目录各有一份副本
            continue
        seen_no.add(key)
        records.append(info)

    if not quiet:
        uniq_files = len({os.path.basename(p) for p in files})
        print("扫描 .doc 合同 %d 份（去重 %d 份），可用于补台账 %d 份"
              % (len(files), uniq_files, len(records)))
        for r in records:
            flag = "已存在" if r["合同号"].upper() in by_no else "新增"
            print("  [%s] %s | %s | 甲方 %s | 签约 %s | 期限 %s→%s" % (
                flag, r["合同号"], r["供应商"][:22], r["甲方"] or "-", r["主合同日期"] or "-",
                r["合同起始"] or "-", r["合同截止"] or "-"))
        if skipped:
            uniq = list(dict.fromkeys(skipped))
            print("跳过 %d 份：" % len(uniq))
            for n, why in uniq:
                print("  - %s（%s）" % (n[:56], why))
        if unknown:
            uniq = list(dict.fromkeys(unknown))
            print("供应商档案里还没有的 %d 家（先按正文名称记账）：" % len(uniq))
            for n, name in uniq:
                print("  - %s → %s" % (name, n[:44]))
    if dry_run:
        return {"scanned": len(files), "records": len(records),
                "skipped": len(skipped), "dry_run": True}

    added = 0
    if records:
        added = _write_records(records)
        if hasattr(sqlite_store, "export_data_js"):
            try:
                sqlite_store.export_data_js()
            except Exception as e:
                print("网页缓存重建失败（不影响数据库）：%s" % e)
    if not quiet:
        print("\n已写入台账 %d 条（新增 %d 条）。" % (len(records), added))
    return {"scanned": len(files), "records": len(records),
            "added": added, "skipped": len(skipped)}


def _query(sql, args=()):
    with sqlite_store.session() as conn:
        return conn.execute(sql, args).fetchall()


def _write_records(records):
    """写合同台账。

    新版数据层有 add_contract_records() 就直接用；老版本没有这个函数时
    退回到自己写 SQLite —— 这样在只拷贝了本文件的老电脑上也能跑。
    """
    fn = getattr(sqlite_store, "add_contract_records", None)
    if fn is not None:
        return fn(records)
    return _write_records_raw(records)


def _write_records_raw(records):
    # shortcut: 老版本兜底直写不写甲方，等该机升级后用回填脚本补
    import sqlite3

    db = str(getattr(sqlite_store, "DB_PATH", "") or os.path.join(DATA_DIR, "purchase.db"))
    conn = sqlite3.connect(db, timeout=30)
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(contracts)")}
        if "contract_end_date" not in cols:
            raise RuntimeError("这台电脑的数据表还没有期限字段，请先用完整更新包升级")
        added = 0
        for r in records:
            filename = str(r.get("文件名") or "").strip()
            if not filename:
                continue
            supplier = str(r.get("供应商") or "").strip()
            no = str(r.get("合同号") or "").strip()
            main = str(r.get("主合同日期") or "").strip()
            start = str(r.get("合同起始") or "").strip()
            end = str(r.get("合同截止") or "").strip()
            row = conn.execute(
                "SELECT id FROM contracts WHERE filename=? AND supplier_name=? ORDER BY id LIMIT 1",
                (filename, supplier),
            ).fetchone()
            if row is None and no:
                same = conn.execute(
                    "SELECT id FROM contracts WHERE contract_no=? LIMIT 2", (no,)
                ).fetchall()
                if len(same) == 1:
                    row = same[0]
            if row is None:
                conn.execute(
                    "INSERT INTO contracts(source_order, contract_no, filename, supplier_name, "
                    "main_contract_date, has_order_sheet, order_sheet_start_paragraph, "
                    "contract_start_date, contract_end_date) VALUES(0,?,?,?,?,0,NULL,?,?)",
                    (no, filename, supplier, main or None, start, end),
                )
                added += 1
            else:
                conn.execute(
                    "UPDATE contracts SET contract_no=?, main_contract_date=?, "
                    "contract_start_date=CASE WHEN ?<>'' THEN ? ELSE contract_start_date END, "
                    "contract_end_date=CASE WHEN ?<>'' THEN ? ELSE contract_end_date END "
                    "WHERE id=?",
                    (no or None, main or None, start, start, end, end, row[0]),
                )
        conn.commit()
        return added
    finally:
        conn.close()


def main():
    dry = "--dry-run" in sys.argv
    quiet = "--quiet" in sys.argv      # 被启动器调用时用：不打印、不等待
    summary = "--summary" in sys.argv  # 被更新包调用时用：只打印一行结果
    paths = [a for a in sys.argv[1:] if os.path.isfile(a) or os.path.isdir(a)]
    if summary:
        r = sync(dry_run=dry, paths=paths, quiet=True)
        print("扫描 .doc %d 份，可补台账 %d 条，其中本次新增 %d 条"
              % (r.get("scanned", 0), r.get("records", 0), r.get("added", 0)))
        return r
    if not quiet:
        print("=" * 58)
        print("        采购下单系统 · 同步旧版 .doc 合同台账")
        print("=" * 58)
    result = sync(dry_run=dry, paths=paths, quiet=quiet)
    if quiet:
        return result
    if dry:
        print("\n（--dry-run 只预览，数据库未改动）")
    else:
        print("打开首页 →「合同到期」即可看到更新后的日期。")
    try:
        input("\n按回车关闭…")
    except EOFError:
        pass
    return result


if __name__ == "__main__":
    try:
        # 双击运行时控制台是 GBK 代码页，直接输出中文才不会乱码；
        # 被程序调用（管道）时保持 UTF-8，交给调用方按 UTF-8 解码。
        if sys.stdout.isatty():
            sys.stdout.reconfigure(encoding="gbk", errors="replace")
            sys.stderr.reconfigure(encoding="gbk", errors="replace")
    except Exception:
        pass
    try:
        main()
    except ContractSourcesError as exc:
        print("配置错误：%s" % exc)
        sys.exit(1)
