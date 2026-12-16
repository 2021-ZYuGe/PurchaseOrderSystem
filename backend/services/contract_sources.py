# -*- coding: utf-8 -*-
"""合同来源目录服务：规范化、校验、写回配置文件与目录选择协调。"""
import dataclasses
import json
import os
import threading
import uuid
from pathlib import Path

from backend import schemas
from backend.errors import ApiError
from backend.runtime import ROOT
from backend.services import folder_picker

# 测试可替换：程序根目录（解析后比较）
PROGRAM_ROOT = Path(ROOT).resolve()

_SAVE_LOCK = threading.Lock()

_MESSAGES = {
    'empty_sources': '至少保留一个合同目录',
    'empty_path': '目录路径不能为空',
    'invalid_type': '目录路径必须是字符串',
    'duplicate_source': '该目录已在列表中',
    'not_found': '目录不存在或无法访问',
    'not_directory': '该路径不是文件夹',
    'unreadable': '文件夹无法读取（没有访问权限）',
    'forbidden_root': '不能选择磁盘根目录或共享根目录',
    'forbidden_program': '不能选择程序所在目录',
    'forbidden_program_parent': '不能选择程序目录的上级目录',
    'forbidden_program_inner': '不能选择程序目录内部文件夹，请选择专用的合同文件夹',
}


def _err(index, reason):
    return {'index': index, 'reason': reason, 'message': _MESSAGES.get(reason, reason)}


def normalize_source(raw):
    """去首尾空格/成对引号、展开 ~ 与 %VAR%、转成绝对路径；空返回 ''。"""
    if not isinstance(raw, str):
        return ''
    s = raw.strip()
    while len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        s = s[1:-1].strip()
    if not s:
        return ''
    s = os.path.expandvars(os.path.expanduser(s))
    if not s.strip():
        return ''
    return os.path.abspath(s)


def _is_fs_root(p: Path) -> bool:
    return p.parent == p or len(p.parts) <= 1


def _dangerous_reason(resolved: Path, program_root: Path):
    if _is_fs_root(resolved):
        return 'forbidden_root'
    if resolved == program_root:
        return 'forbidden_program'
    if program_root.is_relative_to(resolved):
        return 'forbidden_program_parent'
    if resolved.is_relative_to(program_root):
        return 'forbidden_program_inner'
    return None


def validate_contract_sources(sources, program_root=None):
    """规范化并逐项校验；成功返回规范化后的列表，失败抛 ApiError(400)。

    错误 detail.errors 逐项给出索引、原因码与中文原因，不含目录绝对路径。
    """
    if not isinstance(sources, (list, tuple)):
        raise ApiError('invalid_request', 'contract_sources 必须是数组', status=400)
    if len(sources) == 0:
        raise ApiError('empty_contract_sources', _MESSAGES['empty_sources'], status=400,
                       detail={'errors': [_err(None, 'empty_sources')]})

    prog = Path(program_root).resolve() if program_root is not None else PROGRAM_ROOT
    errors, normalized, seen = [], [], {}
    for i, raw in enumerate(sources):
        if not isinstance(raw, str):
            errors.append(_err(i, 'invalid_type'))
            continue
        s = normalize_source(raw)
        if not s:
            errors.append(_err(i, 'empty_path'))
            continue
        key = os.path.normcase(os.path.normpath(s))
        if key in seen:
            errors.append(_err(i, 'duplicate_source'))
            continue
        seen[key] = i
        try:
            resolved = Path(os.path.realpath(s))
        except OSError:
            errors.append(_err(i, 'not_found'))
            continue
        reason = _dangerous_reason(resolved, prog)
        if reason:
            errors.append(_err(i, reason))
            continue
        if not os.path.exists(s):
            errors.append(_err(i, 'not_found'))
            continue
        if not os.path.isdir(s):
            errors.append(_err(i, 'not_directory'))
            continue
        try:
            with os.scandir(s) as it:
                next(it, None)
        except OSError:
            errors.append(_err(i, 'unreadable'))
            continue
        normalized.append(s)
    if errors:
        raise ApiError('invalid_contract_sources', '合同来源目录校验未通过，请检查标出的目录',
                       status=400, detail={'errors': errors})
    return normalized


def get_state(config):
    srcs = list(getattr(config, 'contract_sources', ()) or ())
    return schemas.ContractSourcesState(configured=bool(srcs), sources=srcs)


def save_contract_sources(current_config, sources):
    """校验并写回配置文件，返回更新后的 LocalConfig；不修改传入对象。"""
    from backend.services import legacy
    with _SAVE_LOCK:
        if legacy.sync_status().get('state') == 'running':
            raise ApiError('sync_in_progress', '正在更新合同，请稍后再修改合同目录', status=409)
        normalized = validate_contract_sources(sources)

        path = Path(current_config.path)
        if not path.is_file():
            raise ApiError('config_invalid', '配置文件不存在，无法保存合同目录', status=409)
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            raise ApiError('config_invalid', '配置文件无法解析，未保存合同目录', status=409)
        if not isinstance(raw, dict) or not isinstance(raw.get('contract_sources'), list):
            raise ApiError('config_invalid', '配置文件格式异常（contract_sources 不是列表），未保存合同目录',
                           status=409)

        data = dict(raw)
        data['contract_sources'] = list(normalized)
        text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        tmp = path.with_name('%s.%d.%s.tmp' % (path.name, os.getpid(), uuid.uuid4().hex))
        try:
            with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
            os.replace(tmp, path)
        except OSError:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
            raise ApiError('config_write_failed', '保存配置文件失败，未修改合同目录', status=500)
        return dataclasses.replace(current_config, contract_sources=tuple(normalized))


def pick_directory(config, initial_path=None):
    """打开系统文件夹选择框；返回规范化后的绝对路径或 None（取消）。"""
    start = None
    if isinstance(initial_path, str) and initial_path.strip():
        cand = normalize_source(initial_path)
        if cand and os.path.isdir(cand):
            start = cand
    if start is None:
        for d in reversed(list(getattr(config, 'contract_sources', ()) or ())):
            if isinstance(d, str) and os.path.isdir(d):
                start = d
                break
    if start is None:
        desk = os.path.join(os.path.expanduser('~'), 'Desktop')
        start = desk if os.path.isdir(desk) else None
    try:
        picked = folder_picker.browse(start)
    except folder_picker.FolderPickerError as exc:
        raise ApiError(exc.code, exc.message, status=exc.status)
    if picked is None:
        return None
    return validate_contract_sources([picked])[0]
