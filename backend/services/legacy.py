# -*- coding: utf-8 -*-
"""旧接口的业务实现（阶段 2 · 3.5）。

旧页面要能在新服务端上原样工作，所以这里保留旧语义：
  - 档案接口返回的字段名、最近订单金额的匹配规则，都照搬旧服务；
  - 一键更新的状态机也照搬：开子进程跑 合并新合同.py，逐目录，汇总成一句 message。
唯一的差别：子进程解释器用 sys.executable（就是运行环境里的 python），并通过
CAIGOU_PYTHON 显式传给合并脚本，避免依赖 运行环境/ 的固定位置。
"""
import importlib.util
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from backend.core import store

# 旧服务的同步脚本在 scripts/ 下；这里显式把它加进 sys.path 再取 TOOLS_DIR（与 core 副本同一做法）
_TOOLS = Path(__file__).resolve().parents[2] / 'scripts'
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from paths import TOOLS_DIR  # noqa: E402

_PROJECT_ROOT = Path(TOOLS_DIR).parent


def _norm_name(s):
    """供应商名归一化：括号全半角、空格、书名号都去掉（照搬旧服务）"""
    s = str(s or '').strip()
    s = s.replace('（', '(').replace('）', ')')
    s = s.replace('　', '').replace(' ', '')
    s = s.replace('【', '').replace('】', '')
    return s


def _parse_money(s):
    m = re.search(r'([\d,]+(?:\.\d+)?)', str(s or ''))
    if not m:
        return None
    try:
        return float(m.group(1).replace(',', ''))
    except Exception:
        return None


def _contract_dates():
    dates = {}
    try:
        records = store.get_contract_records()
    except Exception:
        return dates
    for r in records:
        ds = []
        if r.get('主合同日期'):
            ds.append(str(r['主合同日期']))
        ds += [str(x) for x in (r.get('签署日期') or []) if x]
        dt = max(ds) if ds else ''
        if not dt:
            continue
        for key in (r.get('合同号'), r.get('文件名')):
            if key:
                k = str(key)
                if dt > dates.get(k, ''):
                    dates[k] = dt
    return dates


def _last_order_amounts():
    dates = _contract_dates()
    groups = {}
    try:
        recs = store.get_historical_order_items()
    except Exception:
        return {}
    for r in recs:
        supplier = str(r.get('供应商') or '').strip()
        if not supplier:
            continue
        contract = str(r.get('合同号') or r.get('文件名') or '').strip()
        g = groups.setdefault((supplier, contract), {'amount': None, 'sum': 0.0, 'date': ''})
        pay = str(r.get('付款方式') or '')
        m = re.search(r'本产品订单总金额为\s*([\d,]+(?:\.\d+)?)\s*元', pay)
        if m and g['amount'] is None:
            try:
                g['amount'] = float(m.group(1).replace(',', ''))
            except Exception:
                pass
        amt = _parse_money(r.get('总金额'))
        if amt is not None:
            g['sum'] += amt
        dt = dates.get(contract) or dates.get(str(r.get('文件名') or '')) or ''
        if dt > g['date']:
            g['date'] = dt
    best = {}
    for (supplier, contract), g in groups.items():
        amount = g['amount'] if g['amount'] is not None else (g['sum'] or None)
        if amount is None:
            continue
        nk = _norm_name(supplier)
        rank = (g['date'] or '', contract)
        cur = best.get(nk)
        if cur is None or rank > cur[0]:
            best[nk] = (rank, amount, g['date'])
    return {k: {'amount': v[1], 'date': v[2]} for k, v in best.items()}


def load_archive():
    """旧接口 /api/archive 的 data：供应商轻量档案 + 甲方默认（照搬旧服务）"""
    try:
        d = store.get_supplier_archive()
    except Exception:
        return {'suppliers': [], 'party_a': {}}
    sup = d.get('供应商') or []
    sup.sort(key=lambda x: x.get('最近签署日期') or '', reverse=True)
    ja = d.get('甲方备选') or {}
    party_a = {}
    for n, v in ja.items():
        if '兴趣岛' in n:
            if (v.get('最近签署日期') or '') > (party_a.get('最近签署日期') or ''):
                party_a = v
    last_amounts = _last_order_amounts()
    last_keys = list(last_amounts.keys())
    light = []
    for s in sup:
        name = s.get('名称', '')
        item = {
            'name': name,
            'credit_code': s.get('统一社会信用代码', ''),
            'contact': s.get('联系人', ''),
            'tel': s.get('电话', ''),
            'email': s.get('邮箱', ''),
            'addr': s.get('地址', ''),
            'wechat': s.get('微信号', ''),
            'legal': s.get('法定代表人', ''),
            'bank_name': s.get('对公账户名') or name,
            'bank_account': s.get('对公账号', ''),
            'bank_open': s.get('开户行', ''),
            'last_sign': s.get('最近签署日期', ''),
        }
        nk = _norm_name(name)
        match = nk if nk and nk in last_amounts else None
        if not match and nk and '兴趣岛' not in nk:
            cands = [k for k in last_keys if nk.startswith(k) or k.startswith(nk)]
            if cands:
                match = max(cands, key=lambda k: (len(os.path.commonprefix([nk, k])),
                                                  -abs(len(nk) - len(k))))
        if match:
            item['last_order_amount'] = last_amounts[match]['amount']
            item['last_order_date'] = last_amounts[match]['date']
        light.append(item)
    return {'suppliers': light, 'party_a': party_a}


def save_supplier(info):
    try:
        return store.save_supplier_profile(info or {})
    except Exception:
        return False


def contract_status():
    return {'freshness': store.data_freshness(), 'pending': store.scan_pending_contracts()}


def expiry_overview():
    return store.contract_expiry_overview()


def save_term(payload):
    p = payload or {}
    res = store.save_contract_term(
        p.get('供应商') or p.get('supplier') or '',
        p.get('起始日') or p.get('start') or '',
        p.get('到期日') or p.get('end') or '',
        p.get('备注') or p.get('note') or '',
    )
    store.export_data_js()
    return {'ok': True, 'data': res, 'overview': store.contract_expiry_overview()}


def delete_term(payload):
    p = payload or {}
    res = store.delete_contract_term(p.get('供应商') or p.get('supplier') or '')
    store.export_data_js()
    return {'ok': True, 'data': res, 'overview': store.contract_expiry_overview()}


# ---------------- 一键更新：状态机照搬旧服务 ----------------
SYNC_LOCK = threading.Lock()
SYNC_STATE = {"state": "idle", "total": 0, "started": "", "finished": "", "message": ""}


def sync_status():
    with SYNC_LOCK:
        return dict(SYNC_STATE)


def _set_sync(**kw):
    with SYNC_LOCK:
        SYNC_STATE.update(kw)


def start_sync():
    from backend.services import download as download_service
    if download_service.is_downloading():
        return {'ok': False, 'error': '正在下载合同，请稍后再更新'}
    with SYNC_LOCK:
        if SYNC_STATE.get('state') == 'running':
            return {'ok': False, 'error': '正在更新中，请稍候'}
    store.clear_pending_cache()
    scan = store.scan_pending_contracts()
    if scan.get('未配置'):
        return {'ok': False, 'error': scan.get('配置说明') or '未配置合同目录，请先在数据更新页添加合同目录'}
    items = scan.get('路径清单') or []
    with SYNC_LOCK:
        if SYNC_STATE.get('state') == 'running':
            return {'ok': False, 'error': '正在更新中，请稍候'}
        SYNC_STATE.update({
            'state': 'running', 'total': len(items), 'started': time.strftime('%H:%M:%S'),
            'finished': '',
            'message': ('正在解析 %d 份合同…' % len(items)) if items
                       else '没有待导入的 .docx 合同，正在核对旧版 .doc…',
        })
    threading.Thread(target=_sync_worker, args=(items,), daemon=True).start()
    return {'ok': True, 'total': len(items)}


def _sync_worker(items):
    groups = {}
    for item in items:
        path = item.get('路径') or ''
        if not path:
            continue
        root = item.get('根') or os.path.dirname(path)
        groups.setdefault(root, []).append(path)

    messages, ok_all = [], True
    if not groups:
        messages.append('没有需要导入的新合同')
    for root, paths in groups.items():
        listfile = os.path.join(str(store.DATA_DIR), '_待导入清单_%d.txt' % int(time.time() * 1000))
        try:
            with open(listfile, 'w', encoding='utf-8') as f:
                f.write('\n'.join(paths))
            cmd = [sys.executable, os.path.join(str(TOOLS_DIR), '合并新合同.py'),
                   '--files', listfile, '--yes', root]
            env = dict(os.environ, CAIGOU_PYTHON=sys.executable, PYTHONIOENCODING='utf-8')
            result = subprocess.run(cmd, cwd=str(_PROJECT_ROOT), stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=1800, env=env)
            text = result.stdout.decode('gbk', errors='replace')
            if '合并完成' in text:
                messages.append('导入 %d 份成功' % len(paths))
            else:
                ok_all = False
                tail = ' / '.join([ln.strip() for ln in text.strip().splitlines() if ln.strip()][-2:])
                messages.append('导入失败：%s' % (tail or '未知错误'))
        except Exception as e:
            ok_all = False
            messages.append('导入异常：%s' % e)
        finally:
            try:
                if os.path.exists(listfile):
                    os.remove(listfile)
            except OSError:
                pass

    store.clear_pending_cache()
    try:
        stat = _doc_sync()
        if stat and stat.get('added'):
            messages.append('旧版 .doc 台账 +%d 份' % stat['added'])
    except Exception:
        pass
    try:
        store.export_data_js()
    except Exception:
        pass
    if not messages:
        messages.append('更新完成')
    _set_sync(state='done' if ok_all else 'error',
              finished=time.strftime('%H:%M:%S'), message='；'.join(messages)[:300])


def _doc_sync():
    path = os.path.join(str(TOOLS_DIR), '同步旧版DOC合同.py')
    if not os.path.exists(path):
        return None
    try:
        spec = importlib.util.spec_from_file_location('caigou_doc_sync', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.sync(quiet=True)
    except Exception:
        return None
