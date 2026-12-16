# -*- coding: utf-8 -*-
"""易快报（合思）合同附件下载客户端。

从桌面工具 `易快报合同下载/ekb_download.py` 移植，业务口径不变：
  - 链接参数 corpId / accessToken 解析、状态过滤、附件字段提取、关键字过滤、
    文件命名（单号_原文件名）、下载记录.csv 格式、断点跳过、节流与限流退避。
  - 网络层由 requests 改为标准库 urllib：内置 runtime 没有 requests，
    且更新器不替换 runtime/，不能让同事机器缺依赖。
"""
import csv
import http.cookiejar
import json
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request

# 状态分组：active 在途 / done 已完成 / paid 已支付
STATE_GROUPS = {
    'active': ['rejected', 'draft', 'sending', 'receiving', 'receivingExcep',
               'approving', 'pending', 'paying'],
    'done': ['completed', 'archived'],
    'paid': ['paid'],
}
DEFAULT_DELAY = 1.0
ALL_STATES = [s for g in ('active', 'done', 'paid') for s in STATE_GROUPS[g]]
LEGACY_ALL_FILTER = '1==1'
BAD_CHARS = re.compile(r'[\\/:*?"<>|\r\n\t]')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
TOKEN_RE = re.compile(r'(accessToken=)([^&#]+)', re.IGNORECASE)


class AuthError(Exception):
    """token 已失效 / 没有权限。"""


class Stopped(Exception):
    """用户请求停止下载。"""


def state_filter(states):
    """拼成易快报单据列表用的过滤 DSL：(state.in("approving","paid"))"""
    return '(state.in(%s))' % ','.join(f'"{s}"' for s in states)


def safe_name(name, maxlen=120):
    name = BAD_CHARS.sub('_', name or '未命名').strip().strip('.')
    if len(name) > maxlen:
        stem, dot, ext = name.rpartition('.')
        if dot and len(ext) <= 6:
            name = stem[: maxlen - len(ext) - 1] + '.' + ext
        else:
            name = name[:maxlen]
    return name


def strip_suffix(name):
    """内部 key 形如 xxx-1793862012472-723.docx，展示名才是真名"""
    return re.sub(r'-\d{13}-\d+(\.[A-Za-z0-9]{1,6})$', r'\1', name)


def parse_link(url):
    """从粘贴的地址里取出 corpId / accessToken / 站点域名"""
    url = (url or '').strip().strip('"').strip("'").strip()
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    corp = (qs.get('ekbCorpId') or qs.get('corpId') or [''])[0]
    token = (qs.get('accessToken') or qs.get('accesstoken') or [''])[0]
    p = urllib.parse.urlparse(url)
    base = f'{p.scheme}://{p.netloc}' if p.scheme and p.netloc else 'https://wx2.ekuaibao.com'
    return base, corp, token


def mask_token(text):
    """把链接中的 accessToken 打码，供日志/页面展示用。"""
    def _repl(m):
        val = m.group(2)
        if len(val) <= 8:
            return m.group(1) + '••••'
        return m.group(1) + val[:4] + '••••' + val[-4:]
    return TOKEN_RE.sub(_repl, text or '')


def collect_file_fields(node, acc):
    """递归找出详情里所有 {fileId, fileName} 结构的附件"""
    if isinstance(node, dict):
        fid = node.get('fileId')
        fname = node.get('fileName') or node.get('name') or node.get('key')
        if isinstance(fid, str) and fid and fname:
            acc.append({'fileId': fid, 'fileName': str(fname)})
            return
        for v in node.values():
            collect_file_fields(v, acc)
    elif isinstance(node, list):
        for v in node:
            collect_file_fields(v, acc)


def load_done_codes(dir_path):
    """从下载记录里读出「已经完整下好」的单号。

    判定标准：该单号的所有记录都是成功，且对应文件仍在磁盘上、非 0 字节。
    任何一条失败/文件丢失，这张单据下次仍会重查，不会被误判为已完成。
    """
    p = os.path.join(dir_path, '下载记录.csv')
    if not os.path.exists(p):
        return set()
    done, bad = set(), set()
    try:
        with open(p, newline='', encoding='utf-8-sig') as fh:
            for r in csv.DictReader(fh):
                code = (r.get('单号') or '').strip()
                if not code:
                    continue
                fn = (r.get('文件名') or '').strip()
                fp = os.path.join(dir_path, fn) if fn else ''
                if ((r.get('结果') or '').strip() == '成功' and fn
                        and os.path.exists(fp) and os.path.getsize(fp) > 0):
                    done.add(code)
                else:
                    bad.add(code)
    except (OSError, csv.Error):
        return set()
    return done - bad


def append_record(csv_path, row):
    """逐行落盘：中途停止也不会丢掉已下完的记录（下次靠它跳过）"""
    new_file = not os.path.exists(csv_path)
    with open(csv_path, 'a', newline='', encoding='utf-8-sig') as fh:
        w = csv.writer(fh)
        if new_file:
            w.writerow(['单号', '单据标题', '附件名', '文件名', '结果', '大小'])
        w.writerow(row)


class Throttle:
    """给请求加"人类节奏"：固定间隔 + 抖动，遇到限流自动降速。"""

    def __init__(self, base=DEFAULT_DELAY, cap=6.0, stop_event=None):
        self.base = max(0.0, base)
        self.cur = self.base
        self.cap = cap
        self.last = 0.0
        self.slowed = 0
        self.stop_event = stop_event

    def sleep(self, seconds):
        """可被停止信号打断的等待。"""
        end = time.time() + max(0.0, seconds)
        while True:
            if self.stop_event is not None and self.stop_event.is_set():
                raise Stopped()
            left = end - time.time()
            if left <= 0:
                break
            time.sleep(min(0.2, left))

    def wait(self):
        if self.stop_event is not None and self.stop_event.is_set():
            raise Stopped()
        if self.cur > 0:
            gap = self.cur * random.uniform(0.8, 1.4)
            delta = time.time() - self.last
            if delta < gap:
                self.sleep(gap - delta)
        self.last = time.time()

    def slow_down(self, factor=1.8):
        self.cur = min(self.cap, max(self.base, self.cur) * factor)
        self.slowed += 1


class Ekb:
    def __init__(self, base, corp, token, referer='', throttle=None, log=None):
        self.base = base.rstrip('/')
        self.corp = corp
        self.token = token
        self.t = throttle or Throttle()
        self._log = log or (lambda msg='': None)
        self.cookiejar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookiejar))
        self.headers = {
            'accept': 'application/json',
            'content-type': 'application/json',
            'accesstoken': token,
            'corpid': corp,
            'user-agent': UA,
            'origin': self.base,
            'referer': referer or self.base,
        }
        self.last_total = 0

    def _url(self, path, params=None):
        url = f'{self.base}{path}'
        if params:
            url += '?' + urllib.parse.urlencode(params)
        return url

    @staticmethod
    def _status_of(resp):
        return getattr(resp, 'code', None) or getattr(resp, 'status', None) or 200

    def _get_json(self, path, params, timeout, what):
        url = self._url(path, params)
        req = urllib.request.Request(url, headers=self.headers, method='GET')
        try:
            resp = self.opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise AuthError('token 已失效')
            raise RuntimeError(f'{what}失败：HTTP {e.code}')
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise RuntimeError(f'连不上易快报服务器：{getattr(e, "reason", e)}')
        with resp:
            raw = resp.read()
        try:
            return json.loads(raw.decode('utf-8'))
        except ValueError:
            raise RuntimeError(f'{what}返回异常，可能链接不完整')

    def open_session(self):
        data = self._get_json('/api/account/v2/session',
                              {'accessToken': self.token, 'corpId': self.corp},
                              30, '会话建立')
        v = (data or {}).get('value') or {}
        if not v.get('userId'):
            raise AuthError('token 已失效')
        return True

    def who_am_i(self):
        """当前登录人姓名，取不到不影响下载"""
        try:
            data = self._get_json('/api/v1/organization/staffs/me',
                                  {'corpId': self.corp, 'type': 'check'}, 20, '读取登录人')
            v = (data or {}).get('value') or {}
            return ((v.get('staff') or {}).get('name') or '').strip()
        except Stopped:
            raise
        except Exception:
            return ''

    @staticmethod
    def _retry_after(headers, attempt):
        ra = headers.get('Retry-After') if headers is not None else None
        if ra:
            try:
                return min(60.0, float(ra))
            except ValueError:
                pass
        return min(30.0, 2.0 ** (attempt + 1) + random.random())

    def _post(self, path, body, what, params=None, retry=3):
        url = self._url(path, params)
        data = json.dumps(body).encode('utf-8')
        last = None
        for attempt in range(retry + 1):
            try:
                self.t.wait()
                req = urllib.request.Request(url, data=data, headers=dict(self.headers),
                                             method='POST')
                try:
                    resp = self.opener.open(req, timeout=60)
                except urllib.error.HTTPError as e:
                    resp = e
                with resp:
                    status = self._status_of(resp)
                    raw = resp.read()
                    resp_headers = resp.headers
                if status in (401, 403):
                    raise AuthError('token 已失效')
                if status == 429 or status >= 500:
                    if attempt < retry:
                        wait = self._retry_after(resp_headers, attempt)
                        self.t.slow_down()
                        self._log(f'  · 服务端限流/繁忙（HTTP {status}），'
                                  f'等 {wait:.0f} 秒后重试 {attempt + 1}/{retry}…')
                        self.t.sleep(wait)
                        continue
                    raise RuntimeError(f'{what}失败：HTTP {status}'
                                       f'（重试 {retry} 次仍失败，稍后再跑）')
                if status != 200:
                    tail = raw[:150].decode('utf-8', 'replace')
                    raise RuntimeError(f'{what}失败：HTTP {status} {tail}')
                try:
                    obj = json.loads(raw.decode('utf-8'))
                except ValueError:
                    raise RuntimeError(f'{what}失败：返回内容不是 JSON')
                if isinstance(obj, dict) and obj.get('errorCode') in (401, 403):
                    raise AuthError(str(obj.get('errorMessage') or 'token 已失效'))
                return obj
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = e
                if attempt < retry:
                    self.t.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(f'{what}网络错误：{e}')
        raise RuntimeError(str(last))

    def list_bills(self, filter_by=None, page_size=200, max_pages=60):
        """分页取全量单据（start/count 偏移），按 flow id 去重"""
        filter_by = filter_by or state_filter(ALL_STATES)
        out, seen, start = [], set(), 0
        total = None
        for _ in range(max_pages):
            body = {'filterBy': filter_by, 'limit': {'start': start, 'count': page_size}}
            data = self._post('/api/flow/v1/flows/my', body, '查询单据列表',
                              params={'type': 'home5', 'delegatedFilter': 'DELEGATE_TO_ME',
                                      'corpId': self.corp})
            items = data.get('items') or []
            if total is None:
                total = data.get('count')
            new = 0
            for it in items:
                fid = (it.get('flow') or {}).get('id')
                if fid and fid not in seen:
                    seen.add(fid)
                    out.append(it)
                    new += 1
            if total and total > page_size and (start == 0 or len(out) < total):
                self._log(f'  · 已获取 {len(out)}/{total} 张…')
            if len(items) < page_size or new == 0:
                break
            start += len(items)
        if total and len(out) < total:
            self._log(f'  ! 本次取到 {len(out)}/{total} 张：翻页期间列表有变动（有人新提交单据），'
                      f'漏掉的再跑一次就能补上。')
        self.last_total = total or len(out)
        return out

    def bill_detail(self, flow_id):
        data = self._post(f'/api/flow/v1/flows/flowId/${flow_id}',
                          {'filterBy': f'(id=="{flow_id}")'}, '查询单据详情',
                          params={'id': flow_id, 'corpId': self.corp})
        return data.get('value') or {}

    def resolve_files(self, ids):
        out = {}
        for i in range(0, len(ids), 50):
            data = self._post('/api/v1/attachment/attachments/ids', {'ids': ids[i:i + 50]},
                              '解析附件地址', params={'corpId': self.corp})
            for it in data.get('items') or []:
                out[it.get('id')] = it
        return out

    def download(self, url, path, timeout=120):
        # 注意：签名直链不能带会话头（尤其 content-type），否则 OSS 校验签名会 403
        self.t.wait()
        req = urllib.request.Request(url, method='GET')
        try:
            resp = urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f'HTTP {e.code}')
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise RuntimeError(f'网络错误：{getattr(e, "reason", e)}')
        total = 0
        tmp = path + '.part'
        try:
            with resp, open(tmp, 'wb') as fh:
                while True:
                    if self.t.stop_event is not None and self.t.stop_event.is_set():
                        raise Stopped()
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    total += len(chunk)
        except Stopped:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        if total == 0:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise RuntimeError('下载内容为空')
        os.replace(tmp, path)
        return total
