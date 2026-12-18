# -*- coding: utf-8 -*-
"""系统内「易快报合同下载」：配置读写、后台任务、进度与下载后自动导入。

流程与桌面工具一致：校验链接 → 拉单据列表 → 按模板/日期/单号筛选 →
跳过已完整下过的单据 → 逐张读详情命中附件 → 跳过本地已有文件 →
解析直链并逐个下载（写 下载记录.csv）→ 有新文件则自动触发现有增量导入。
"""
import copy
import json
import os
import threading
import time
import uuid
from datetime import datetime

from backend.core import store
from backend.errors import ApiError
from backend.services import contract_sources as cs
from backend.services import ekb_download as ekb

CONFIG_KEY = 'ekb_download'
VALID_SCOPES = ('all', 'active', 'done', 'paid')
_SCOPE_NAMES = {
    'all': '全部单据（在途 + 已完成 + 已支付）',
    'active': '在途单据',
    'done': '已完成/已归档',
    'paid': '已支付',
}
_LOG_LIMIT = 4000

_CONFIG_LOCK = threading.RLock()
JOB_LOCK = threading.RLock()


class _JobError(Exception):
    def __init__(self, code='download_failed', message='下载失败'):
        super().__init__(message)
        self.code = code
        self.message = message


def _blank_state(out_dir=''):
    return {
        'state': 'idle', 'stage': 'idle', 'stage_label': '', 'percent': 0,
        'indeterminate': False, 'detail_done': 0, 'detail_total': 0,
        'file_done': 0, 'file_total': 0, 'downloaded': 0, 'skipped_existing': 0,
        'failed': 0, 'no_attachment': 0, 'keyword_skipped': 0, 'eta_seconds': None,
        'logs': [], 'result': None, 'import_state': 'idle', 'import_message': '',
        'error': '', 'out_dir': out_dir, 'started_at': '', 'finished_at': '', 'message': '',
    }


_STATE = _blank_state()
_STOP = threading.Event()
_THREAD = None


# ---------------------------------------------------------------- 配置读写
def _read_raw_config(path):
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            raw = json.load(fh)
    except FileNotFoundError:
        return {}
    except Exception:
        raise ApiError('config_invalid', '本机配置文件无法读取或解析，未保存下载设置', status=409)
    if not isinstance(raw, dict):
        raise ApiError('config_invalid', '本机配置文件格式异常，未保存下载设置', status=409)
    return raw


def _write_raw_config(path, data):
    parent = os.path.dirname(str(path)) or '.'
    if not os.path.isdir(parent):
        raise ApiError('config_write_failed', '配置文件所在目录不存在，未保存下载设置', status=500)
    text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    tmp = os.path.join(parent, '%s.%d.%s.tmp' % (os.path.basename(str(path)),
                                                 os.getpid(), uuid.uuid4().hex))
    try:
        with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
        os.replace(tmp, path)
    except OSError:
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except OSError:
            pass
        raise ApiError('config_write_failed', '保存本机配置失败，未修改下载设置', status=500)


def _defaults(config):
    sources = list(getattr(config, 'contract_sources', ()) or ())
    out = next((s for s in sources if '易快报合同下载' in s), None)
    if not out:
        out = next((s for s in sources
                    if os.path.basename(os.path.normpath(str(s))) == '合同下载'), None)
    if not out and sources:
        out = sources[0]
    if not out:
        out = os.path.join(os.path.expanduser('~'), 'Desktop', '合同下载')
    return {
        'out_dir': out,
        'template': '合同审批流程',
        'keyword': '合同',
        'scope': 'all',
        'since': '',
        'delay': ekb.DEFAULT_DELAY,
        'limit': 0,
        'codes': '',
        'refresh': False,
        'dry_run': False,
        'remember_url': False,
        'url': '',
        'applied_keyword': None,
    }


def _load_section(config):
    base = _defaults(config)
    path = getattr(config, 'path', None)
    if not path or not os.path.isfile(str(path)):
        return base
    try:
        raw = _read_raw_config(path)
    except ApiError:
        return base
    sec = raw.get(CONFIG_KEY)
    if not isinstance(sec, dict):
        return base
    for key in base:
        if key in sec and sec[key] is not None:
            base[key] = sec[key]
    if not isinstance(base['out_dir'], str) or not base['out_dir'].strip():
        base['out_dir'] = _defaults(config)['out_dir']
    if not isinstance(base['keyword'], str):
        base['keyword'] = '合同'
    if not isinstance(base['template'], str) or not base['template'].strip():
        base['template'] = '合同审批流程'
    if base['scope'] not in VALID_SCOPES:
        base['scope'] = 'all'
    if not isinstance(base['codes'], str):
        base['codes'] = ''
    if not isinstance(base['since'], str):
        base['since'] = ''
    try:
        base['delay'] = max(0.2, float(base['delay']))
    except (TypeError, ValueError):
        base['delay'] = ekb.DEFAULT_DELAY
    try:
        base['limit'] = max(0, int(base['limit']))
    except (TypeError, ValueError):
        base['limit'] = 0
    base['refresh'] = bool(base['refresh'])
    base['dry_run'] = bool(base['dry_run'])
    base['remember_url'] = bool(base['remember_url'])
    if not isinstance(base['url'], str):
        base['url'] = ''
    return base


def get_settings(config):
    sec = _load_section(config)
    url = sec.get('url') or ''
    return {
        'out_dir': sec['out_dir'],
        'template': sec['template'],
        'keyword': sec['keyword'],
        'scope': sec['scope'],
        'since': sec['since'],
        'delay': round(float(sec['delay']), 2),
        'limit': int(sec['limit']),
        'codes': sec['codes'],
        'refresh': bool(sec['refresh']),
        'dry_run': bool(sec['dry_run']),
        'remember_url': bool(sec['remember_url']),
        'has_saved_url': bool(url),
        'saved_url_masked': ekb.mask_token(url) if url else '',
    }


def _save_section(config, section):
    path = getattr(config, 'path', None)
    if not path or not os.path.isfile(str(path)):
        raise ApiError('config_invalid', '本机配置文件不存在，无法保存下载设置', status=409)
    with _CONFIG_LOCK:
        raw = _read_raw_config(path)
        raw[CONFIG_KEY] = section
        _write_raw_config(path, raw)


def _set_applied_keyword(config_path, keyword):
    if not config_path or not os.path.isfile(str(config_path)):
        return
    with _CONFIG_LOCK:
        try:
            raw = _read_raw_config(config_path)
        except ApiError:
            return
        sec = raw.get(CONFIG_KEY)
        if not isinstance(sec, dict):
            return
        sec = dict(sec)
        sec['applied_keyword'] = keyword or ''
        raw[CONFIG_KEY] = sec
        try:
            _write_raw_config(config_path, raw)
        except ApiError:
            pass


# ---------------------------------------------------------------- 参数合并与校验
def _clean_url(raw):
    s = (raw or '').strip()
    while len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        s = s[1:-1].strip()
    return s


def _merge_params(config, req):
    sec = _load_section(config)

    def pick(name, default=None):
        val = getattr(req, name, None)
        return sec.get(name, default) if val is None else val

    url_input = _clean_url(getattr(req, 'url', None))
    saved_url = _clean_url(sec.get('url') or '')
    url = url_input or saved_url
    if not url:
        raise ApiError('empty_link', '请先粘贴易快报链接（企业微信 → 易快报 → 我的单据 → 右上角 ... → 复制链接）',
                       status=400)
    if 'accessToken' not in url:
        raise ApiError('invalid_link', '这个链接里没有 accessToken，可能没复制全，请重新复制一次', status=400)
    base, corp, token = ekb.parse_link(url)
    if not token or not corp:
        raise ApiError('invalid_link', '链接解析失败：缺少 accessToken 或 ekbCorpId，请重新复制链接',
                       status=400)

    remember_raw = getattr(req, 'remember_url', None)
    remember = bool(sec.get('remember_url', False)) if remember_raw is None else bool(remember_raw)

    template = str(pick('template', '合同审批流程') or '').strip() or '合同审批流程'
    keyword = pick('keyword', '合同')
    keyword = '' if keyword is None else str(keyword)
    scope = str(pick('scope', 'all') or 'all').strip()
    if scope not in VALID_SCOPES:
        raise ApiError('invalid_scope', '范围只能是 all / active / done / paid', status=400)
    since = str(pick('since', '') or '').strip()
    if since:
        try:
            datetime.strptime(since, '%Y-%m-%d')
        except ValueError:
            raise ApiError('invalid_since', '起始日期格式应为 YYYY-MM-DD', status=400)
    try:
        delay = float(pick('delay', ekb.DEFAULT_DELAY))
    except (TypeError, ValueError):
        raise ApiError('invalid_delay', '请求间隔应为数字（秒）', status=400)
    delay = max(0.2, min(60.0, delay))
    try:
        limit = int(pick('limit', 0))
    except (TypeError, ValueError):
        raise ApiError('invalid_limit', '最多处理张数应为非负整数', status=400)
    if limit < 0:
        raise ApiError('invalid_limit', '最多处理张数应为非负整数', status=400)
    codes = str(pick('codes', '') or '').replace('，', ',').strip()
    refresh = bool(pick('refresh', False))
    dry_run = bool(pick('dry_run', False))

    out_raw = str(pick('out_dir', '') or '').strip()
    if not out_raw:
        out_raw = _defaults(config)['out_dir']
    out_dir = cs.normalize_source(out_raw)
    if not out_dir:
        raise ApiError('invalid_out_dir', '下载保存目录不能为空', status=400)
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as e:
        raise ApiError('out_dir_unwritable', '无法创建或访问下载保存目录：%s' % e, status=400)
    if not os.path.isdir(out_dir):
        raise ApiError('invalid_out_dir', '下载保存路径不是文件夹', status=400)
    # 复用合同来源目录的校验：不允许磁盘根、程序目录及其上下级目录
    cs.validate_contract_sources([out_dir])

    return {
        'url': url,
        'remember_url': remember,
        'out_dir': out_dir,
        'template': template,
        'keyword': keyword,
        'scope': scope,
        'since': since,
        'delay': delay,
        'limit': limit,
        'codes': codes,
        'refresh': refresh,
        'dry_run': dry_run,
        'applied_keyword': sec.get('applied_keyword'),
        'config_path': str(getattr(config, 'path', '') or ''),
    }


def _ensure_source_dir(config, out_dir):
    """下载目录若不在合同来源目录里，自动追加并写回配置（返回新的 LocalConfig）。"""
    sources = list(getattr(config, 'contract_sources', ()) or ())

    def key(p):
        return os.path.normcase(os.path.normpath(os.path.abspath(str(p))))

    if any(key(s) == key(out_dir) for s in sources):
        return config
    new_sources = sources + [out_dir]
    return cs.save_contract_sources(config, new_sources)


# ---------------------------------------------------------------- 任务状态
class _Reporter:
    def __init__(self, stop_event, params):
        self.stop_event = stop_event
        self.params = params
        self.counts = {
            'downloaded': 0, 'skipped_existing': 0, 'failed': 0,
            'no_attachment': 0, 'keyword_skipped': 0,
        }
        self.failed_items = []
        self.targets = 0
        self._details_started = 0.0
        self._files_started = 0.0

    def log(self, msg=''):
        line = str(msg)
        with JOB_LOCK:
            logs = _STATE['logs']
            logs.append(line)
            if len(logs) > _LOG_LIMIT:
                del logs[: len(logs) - _LOG_LIMIT]

    def update(self, **kw):
        with JOB_LOCK:
            _STATE.update(kw)

    def push_counts(self, **extra):
        with JOB_LOCK:
            _STATE.update(copy.deepcopy(self.counts))
            if extra:
                _STATE.update(extra)

    def add_failed(self, code, file_name, error):
        self.counts['failed'] += 1
        self.failed_items.append({'code': code or '', 'file_name': file_name or '',
                                  'error': str(error or '')})

    def build_result(self, *, dry_run=False, stopped=False):
        failed_codes = []
        for it in self.failed_items:
            c = (it.get('code') or '').strip()
            if c and c not in failed_codes:
                failed_codes.append(c)
        return {
            'dry_run': bool(dry_run),
            'downloaded': self.counts['downloaded'],
            'skipped_existing': self.counts['skipped_existing'],
            'failed': self.counts['failed'],
            'failed_items': copy.deepcopy(self.failed_items),
            'failed_codes': failed_codes,
            'no_attachment': self.counts['no_attachment'],
            'keyword_skipped': self.counts['keyword_skipped'],
            'targets': self.targets,
            'stopped': bool(stopped),
        }


def _group_of(state):
    for k, v in ekb.STATE_GROUPS.items():
        if state in v:
            return {'active': '在途', 'done': '已完成', 'paid': '已支付'}[k]
    return state or '其他'


def _detail_progress(reporter, done, total):
    started = reporter._details_started or time.time()
    eta = None
    if total and done < total and done > 0:
        eta = int(round((time.time() - started) / done * (total - done)))
    elif total and done >= total:
        eta = 0
    pct = int(30 * done / total) if total else 30
    reporter.update(stage='details', stage_label=f'正在检查单据详情 {done}/{total}',
                    indeterminate=False, detail_done=done, detail_total=total,
                    percent=max(0, min(30, pct)), eta_seconds=eta)


def _file_progress(reporter, done, total):
    started = reporter._files_started or time.time()
    eta = None
    if total and done > 0:
        eta = max(0, int(round((time.time() - started) / done * (total - done))))
    pct = 30 + int(70 * done / total) if total else 100
    reporter.update(stage='downloading', stage_label=f'正在下载文件 {done}/{total}',
                    indeterminate=False, file_done=done, file_total=total,
                    percent=max(30, min(100, pct)), eta_seconds=eta)


def _execute_download(params, reporter):
    log = reporter.log
    stop = reporter.stop_event
    out_dir = params['out_dir']
    template = params['template']
    keyword = params['keyword']
    scope = params['scope']
    since = params['since']
    delay = params['delay']
    limit = params['limit']
    codes = params['codes']
    refresh = params['refresh']
    dry_run = params['dry_run']

    base, corp, token = ekb.parse_link(params['url'])
    throttle = ekb.Throttle(base=delay, stop_event=stop)
    api = ekb.Ekb(base, corp, token, referer=params['url'], throttle=throttle, log=log)

    reporter.update(stage='listing', stage_label='正在验证链接并读取单据列表…',
                    indeterminate=True, percent=0)
    try:
        api.open_session()
    except ekb.AuthError:
        raise _JobError('auth_expired', '链接已过期（accessToken 失效），请重新复制链接后重试')
    who = api.who_am_i()
    log(f'链接有效，已连接{("：" + who) if who else "易快报"}')
    _set_applied_keyword(params.get('config_path'), keyword)
    log(f'模板：{template}    附件关键字：{keyword or "(全部)"}')
    log(f'保存到：{out_dir}')
    log(f'请求节奏：约 {delay:.2f} 秒/次（--delay 可调；调小更容易被网关当成高频访问）')

    if scope == 'all':
        filter_by, scope_name = ekb.state_filter(ekb.ALL_STATES), _SCOPE_NAMES['all']
    else:
        filter_by, scope_name = ekb.state_filter(ekb.STATE_GROUPS[scope]), _SCOPE_NAMES[scope]
    log(f'范围：{scope_name}')

    try:
        items = api.list_bills(filter_by)
    except ekb.AuthError:
        raise _JobError('auth_expired', '登录态失效，请重新复制链接后重试')
    except Exception as e:
        if scope != 'all':
            raise
        log(f'! 按状态查询没成功（{e}），退回兼容过滤方式重试一次…')
        try:
            items = api.list_bills(ekb.LEGACY_ALL_FILTER)
        except ekb.AuthError:
            raise _JobError('auth_expired', '登录态失效，请重新复制链接后重试')
    total = getattr(api, 'last_total', 0) or 0
    if total:
        ok_txt = '已取全 ✓' if len(items) >= total else f'少 {total - len(items)} 张，再跑一次补上'
        log(f'共取到 {len(items)} 张单据（服务端总数 {total}，{ok_txt}），其中模板为「{template}」的：')
    else:
        log(f'共取到 {len(items)} 张单据，其中模板为「{template}」的：')

    since_ts = None
    if since:
        since_ts = datetime.strptime(since, '%Y-%m-%d').timestamp() * 1000

    targets = []
    for it in items:
        form = it.get('form') or {}
        if ((form.get('specification') or {}).get('name') or '') != template:
            continue
        sub = form.get('submitDate') or 0
        if since_ts and sub < since_ts:
            continue
        targets.append({
            'flow_id': (it.get('flow') or {}).get('id'),
            'code': form.get('code') or '',
            'title': form.get('title') or '',
            'state': (it.get('flow') or {}).get('state') or '',
            'submit': datetime.fromtimestamp(sub / 1000).strftime('%Y-%m-%d') if sub else '',
        })
    if limit:
        targets = targets[:limit]
    if codes:
        want = {c.strip().upper() for c in codes.replace('，', ',').split(',') if c.strip()}
        targets = [t for t in targets if (t['code'] or '').upper() in want]
        if not targets:
            log('!--codes 指定的单号在这些单据里一个都没匹配上，检查一下单号是否写对。')

    already = 0
    if not (refresh or codes):
        applied_kw = params.get('applied_keyword')
        if applied_kw is not None and applied_kw != keyword:
            log(f'  上次是按关键字「{applied_kw}」下载的，本次不同，重新检查全部单据')
        else:
            done = ekb.load_done_codes(out_dir)
            kept = [t for t in targets if not (t['code'] and t['code'] in done)]
            already = len(targets) - len(kept)
            targets = kept
    if already:
        log(f'  {already} 张已在本地下好，本次跳过（不发请求；要重新检查加 --refresh）')

    dist = {}
    for t in targets:
        g = _group_of(t['state'])
        dist[g] = dist.get(g, 0) + 1
    log(f'  {len(targets)} 张' + ('（' + '、'.join(f'{k} {v}' for k, v in dist.items()) + '）' if dist else ''))
    if len(targets) > 5:
        est = len(targets) * (delay + 0.6) * 2 / 60
        log(f'  预计耗时约 {est:.0f} 分钟（含下载），可随时停止，已下的不会重复下')
    reporter.targets = len(targets)

    if not targets:
        log('没有需要下载的单据。')
        return reporter.build_result(dry_run=dry_run)

    # 单据很多时，dry-run 只列单据，不逐个读附件（否则要等十几分钟）
    if dry_run and len(targets) > 30:
        log('只列清单：单据较多，只列单据、不逐个读附件')
        for t in targets[:200]:
            log(f"  · {t['code']}  {t['submit']}  {_group_of(t['state'])}  {t['title'][:40]}")
        if len(targets) > 200:
            log(f'  … 其余 {len(targets) - 200} 张略')
        log(f'只列清单：共 {len(targets)} 张单据待处理（未读取附件）。')
        return reporter.build_result(dry_run=True)

    # ---------- 逐张取附件 ----------
    plan = []
    t0 = time.time()
    reporter._details_started = t0
    reporter.update(detail_total=len(targets), detail_done=0)
    _detail_progress(reporter, 0, len(targets))
    fails_in_row = 0
    kw = (keyword or '').strip().lower()
    for idx, t in enumerate(targets, 1):
        if stop.is_set():
            raise ekb.Stopped()
        try:
            detail = api.bill_detail(t['flow_id'])
            fails_in_row = 0
            files, seen, uniq = [], set(), []
            ekb.collect_file_fields(detail.get('form') or {}, files)
            for f in files:
                if f['fileId'] in seen:
                    continue
                seen.add(f['fileId'])
                f['fileName'] = ekb.strip_suffix(f['fileName'])
                uniq.append(f)
            picked = [f for f in uniq if kw in f['fileName'].lower()] if kw else uniq
            eta = ''
            if idx >= 5:
                per = (time.time() - t0) / idx
                left = per * (len(targets) - idx)
                if left > 30:
                    eta = f'  预计还需 {int(left // 60)} 分 {int(left % 60)} 秒'
            if not uniq:
                reporter.counts['no_attachment'] += 1
                log(f"[{idx}/{len(targets)}] {t['code']} {t['title'][:34]} → 没有附件{eta}")
            elif not picked:
                reporter.counts['keyword_skipped'] += 1
                log(f"[{idx}/{len(targets)}] {t['code']} {t['title'][:34]} → "
                    f"附件 {len(uniq)} 个，附件名里没有「{keyword}」两个字，不下载{eta}")
            else:
                log(f"[{idx}/{len(targets)}] {t['code']} {t['title'][:34]} → "
                    f'附件 {len(uniq)} 个，命中 {len(picked)} 个{eta}')
            for f in picked:
                log(f"        · {f['fileName']}")
                plan.append((t, f))
            reporter.push_counts()
            _detail_progress(reporter, idx, len(targets))
        except ekb.Stopped:
            raise
        except ekb.AuthError:
            log(f"[{idx}/{len(targets)}] {t['code']} 登录态失效，停止。")
            raise _JobError('auth_expired', '登录态失效，请重新复制链接后重试')
        except Exception as e:
            fails_in_row += 1
            log(f"[{idx}/{len(targets)}] {t['code']} 处理失败：{e}")
            reporter.push_counts()
            _detail_progress(reporter, idx, len(targets))
            if fails_in_row >= 5:
                log('连续 5 张失败，先停下来，避免把接口压坏。')
                raise _JobError('server_busy', '连续 5 张单据处理失败，已停止，避免把接口压坏。'
                                '可能是网络/服务端临时问题，稍等几分钟重试即可（已下的会自动跳过）。')

    if not plan:
        log('')
        if reporter.counts['keyword_skipped']:
            extra = (f"，另有 {reporter.counts['no_attachment']} 张单据本身没有附件"
                     if reporter.counts['no_attachment'] else '')
            log(f"没有可下载的附件：{reporter.counts['keyword_skipped']} 张单据的附件名里都没有"
                f"「{keyword}」两个字，所以一张都没下{extra}。")
            log('  想把这些附件也下下来，把附件关键字留空重跑（会下载该模板下的全部附件）。')
        elif reporter.counts['no_attachment']:
            log(f"这 {reporter.counts['no_attachment']} 张单据本身没有附件，没有可下的文件。")
        return reporter.build_result(dry_run=dry_run)

    # ---------- 本地已有这些文件：连下载地址都不用解析 ----------
    todo, skip = [], 0
    for t, f in plan:
        name = ekb.safe_name(f"{t['code']}_{f['fileName']}" if t['code'] else f['fileName'])
        path = os.path.join(out_dir, name)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            skip += 1
            continue
        todo.append((t, f, name, path))
    reporter.counts['skipped_existing'] = skip
    reporter.push_counts()
    if skip:
        log(f'\n本地已有 {skip} 个文件，直接跳过（不重复下载）')
    if not todo:
        log('没有新文件要下，本次结束。')
        reporter.update(percent=100, stage='finished', stage_label='没有新文件需要下载',
                        detail_done=len(targets), file_done=0, file_total=0, eta_seconds=0)
        return reporter.build_result(dry_run=dry_run)

    if dry_run:
        log(f'\n只列清单：待下载 {len(todo)} 个文件（本地已有 {skip} 个），未实际下载。')
        reporter.update(percent=100, stage='finished', stage_label='只列清单完成（未下载）',
                        file_done=0, file_total=len(todo), eta_seconds=0)
        return reporter.build_result(dry_run=True)

    # ---------- 解析直链（只解析真正要下的）----------
    reporter.update(stage='downloading', stage_label='正在解析下载地址…',
                    indeterminate=False, percent=30, file_done=0, file_total=len(todo),
                    eta_seconds=None)
    log('\n正在解析下载地址…')
    meta = api.resolve_files([f['fileId'] for _, f, _, _ in todo])

    # ---------- 下载 ----------
    csv_path = os.path.join(out_dir, '下载记录.csv')
    log(f'\n开始下载 {len(todo)} 个文件\n')
    reporter._files_started = time.time()
    for i, (t, f, name, path) in enumerate(todo, 1):
        if stop.is_set():
            raise ekb.Stopped()
        link = (meta.get(f['fileId']) or {}).get('url')
        if not link:
            log(f"[{i}/{len(todo)}] × 拿不到下载地址：{f['fileName']}")
            reporter.add_failed(t['code'], f['fileName'], '无下载地址')
            ekb.append_record(csv_path, [t['code'], t['title'], f['fileName'], '', '无下载地址', ''])
            reporter.push_counts()
            _file_progress(reporter, i, len(todo))
            continue
        try:
            size = api.download(link, path)
        except ekb.Stopped:
            raise
        except ekb.AuthError:
            raise _JobError('auth_expired', '登录态失效，请重新复制链接后重试')
        except Exception:
            # 签名直链有时效，失败就现场重新解析一次
            try:
                fresh = (api.resolve_files([f['fileId']]).get(f['fileId']) or {}).get('url')
                if not fresh:
                    raise RuntimeError('重新解析地址失败')
                size = api.download(fresh, path)
            except ekb.Stopped:
                raise
            except ekb.AuthError:
                raise _JobError('auth_expired', '登录态失效，请重新复制链接后重试')
            except Exception as e:
                log(f"[{i}/{len(todo)}] × 下载失败 {f['fileName']}：{e}")
                reporter.add_failed(t['code'], f['fileName'], str(e))
                ekb.append_record(csv_path, [t['code'], t['title'], f['fileName'], '',
                                             f'失败：{e}', ''])
                reporter.push_counts()
                _file_progress(reporter, i, len(todo))
                continue
        log(f"[{i}/{len(todo)}] ✓ {name}  ({size / 1024:.0f} KB)")
        reporter.counts['downloaded'] += 1
        # 记录里只写文件名（相对本 CSV 所在目录），换电脑/挪目录后仍然有效
        ekb.append_record(csv_path, [t['code'], t['title'], f['fileName'], name, '成功',
                                     f'{size / 1024:.0f}KB'])
        reporter.push_counts()
        _file_progress(reporter, i, len(todo))

    log('')
    log(f"完成：新下载 {reporter.counts['downloaded']} 个，"
        f"本地已有跳过 {reporter.counts['skipped_existing']} 个，"
        f"失败 {reporter.counts['failed']} 个")
    if throttle.slowed:
        log(f'（本次被服务端限流 {throttle.slowed} 次，已自动放慢到 {throttle.cur:.2f}s/次）')
    log(f'文件目录：{out_dir}')
    reporter.update(percent=100, stage_label='下载完成', eta_seconds=0)
    return reporter.build_result(dry_run=False)


def _finish(**kw):
    kw.setdefault('finished_at', time.strftime('%Y-%m-%d %H:%M:%S'))
    with JOB_LOCK:
        _STATE.update(kw)


def _run_job(params, reporter):
    try:
        result = _execute_download(params, reporter)
    except ekb.Stopped:
        result = reporter.build_result(stopped=True)
        msg = (f"已停止，本次已下 {reporter.counts['downloaded']} 个文件，"
               f"已下文件会保留；可前往数据更新页手动导入")
        reporter.log(msg)
        _finish(state='stopped', stage='finished', stage_label='已停止', result=result,
                indeterminate=False, eta_seconds=None,
                message=msg, import_state='skipped', import_message='手动停止，不自动导入')
        return
    except _JobError as e:
        result = reporter.build_result()
        reporter.log(e.message)
        _finish(state='error', stage='finished', stage_label='下载失败', result=result,
                indeterminate=False, eta_seconds=None, error=e.message, message=e.message,
                import_state='skipped', import_message='')
        return
    except ekb.AuthError:
        result = reporter.build_result()
        msg = '链接已过期（accessToken 失效），请重新复制链接后重试'
        reporter.log(msg)
        _finish(state='error', stage='finished', stage_label='链接已过期', result=result,
                indeterminate=False, eta_seconds=None, error=msg, message=msg,
                import_state='skipped', import_message='')
        return
    except Exception as e:
        result = reporter.build_result()
        msg = str(e) or type(e).__name__
        reporter.log(f'出错了：{msg}')
        _finish(state='error', stage='finished', stage_label='下载失败', result=result,
                indeterminate=False, eta_seconds=None, error=msg, message=msg,
                import_state='skipped', import_message='')
        return

    reporter.update(result=result)

    if result.get('dry_run'):
        msg = ('只列清单完成，未下载文件' if result['skipped_existing'] or result['targets']
               else '没有需要下载的单据')
        _finish(state='done', stage='finished', stage_label='只列清单完成',
                indeterminate=False, percent=_STATE.get('percent', 100), eta_seconds=0,
                message=msg, import_state='skipped', import_message='只列清单，不导入')
        return

    if result.get('downloaded', 0) <= 0:
        msg = '下载完成，没有新文件需要导入'
        _finish(state='done', stage='finished', stage_label='下载完成',
                indeterminate=False, percent=100, eta_seconds=0,
                message=msg, import_state='skipped', import_message='没有新文件，无需导入')
        return

    # ---------- 自动触发现有增量导入 ----------
    # 必须先把 stage 置为 importing：legacy.start_sync() 用 is_downloading() 判断是否还在下载，
    # 否则本任务 state 仍是 running，会把自己拦在「正在下载合同」上
    reporter.update(stage='importing',
                    stage_label=f"下载完成，正在导入 {result['downloaded']} 个新文件…",
                    indeterminate=False, percent=100, eta_seconds=0)
    reporter.log('下载完成，开始自动导入新合同…')
    from backend.services import legacy
    try:
        started = legacy.start_sync()
    except Exception as e:
        started = {'ok': False, 'error': str(e)}
    if not started.get('ok'):
        msg = started.get('error') or '启动导入失败'
        reporter.log(f'自动导入未启动：{msg}')
        _finish(state='done', stage='finished', stage_label='下载完成（导入未启动）',
                indeterminate=False, percent=100, eta_seconds=0,
                import_state='error', import_message=msg,
                message=f'下载完成，但自动导入未启动：{msg}')
        return

    while True:
        st = legacy.sync_status()
        sync_state = st.get('state')
        if sync_state == 'done':
            msg = st.get('message') or '导入完成'
            reporter.log(f'导入完成：{msg}')
            _finish(state='done', stage='finished', stage_label='全部完成',
                    indeterminate=False, percent=100, eta_seconds=0,
                    import_state='done', import_message=msg,
                    message=f'下载完成并已导入：{msg}')
            return
        if sync_state == 'error':
            msg = st.get('message') or '导入失败'
            reporter.log(f'导入失败：{msg}')
            _finish(state='done', stage='finished', stage_label='下载完成（导入失败）',
                    indeterminate=False, percent=100, eta_seconds=0,
                    import_state='error', import_message=msg,
                    message=f'下载完成，但导入失败：{msg}')
            return
        time.sleep(0.5)


def get_status():
    with JOB_LOCK:
        snap = copy.deepcopy(_STATE)
    return snap


def is_running():
    with JOB_LOCK:
        return _STATE.get('state') == 'running'


def is_downloading():
    """是否仍在下载阶段。下载任务完成文件下载后会把 stage 置为 importing 再自动导入，
    导入阶段不算下载中，否则自动导入会被自己的下载任务拦住。"""
    with JOB_LOCK:
        return _STATE.get('state') == 'running' and _STATE.get('stage') != 'importing'


def start_job(config, req):
    """校验参数、保存设置与来源目录、启动后台任务。返回 (new_config, status)。"""
    global _STOP, _THREAD, _STATE
    with JOB_LOCK:
        if _STATE.get('state') == 'running':
            raise ApiError('download_running', '已有下载任务在运行，请等待完成或先停止', status=409)
    from backend.services import legacy
    if legacy.sync_status().get('state') == 'running':
        raise ApiError('sync_running', '正在更新合同，请稍后再开始下载', status=409)

    params = _merge_params(config, req)
    new_config = _ensure_source_dir(config, params['out_dir'])

    sec = {
        'out_dir': params['out_dir'],
        'template': params['template'],
        'keyword': params['keyword'],
        'scope': params['scope'],
        'since': params['since'],
        'delay': params['delay'],
        'limit': params['limit'],
        'codes': params['codes'],
        'refresh': params['refresh'],
        'dry_run': params['dry_run'],
        'remember_url': params['remember_url'],
        'applied_keyword': params.get('applied_keyword'),
    }
    if params['remember_url']:
        sec['url'] = params['url']
    _save_section(new_config, sec)
    if new_config is not config:
        # 先更新内存里的来源目录，后台线程稍后自动导入时才能扫描到新下载目录
        store.set_contract_sources(new_config.contract_sources)

    stop_event = threading.Event()
    reporter = _Reporter(stop_event, params)
    with JOB_LOCK:
        _STOP = stop_event
        fresh = _blank_state(params['out_dir'])
        fresh.update(state='running', stage='listing',
                     stage_label='正在验证链接并读取单据列表…', indeterminate=True,
                     started_at=time.strftime('%Y-%m-%d %H:%M:%S'))
        _STATE = fresh
        thread = threading.Thread(target=_run_job, args=(params, reporter),
                                  daemon=True, name='ekb-download')
        _THREAD = thread
        thread.start()
    return new_config, get_status()


def stop_job():
    with JOB_LOCK:
        if _STATE.get('state') != 'running':
            return copy.deepcopy(_STATE)
        if _STATE.get('stage') == 'importing':
            # 导入已经开始，属于现有同步流程，不在此处强行中断
            return copy.deepcopy(_STATE)
        _STOP.set()
        _STATE['stage_label'] = '正在停止…'
    return get_status()
