# -*- coding: utf-8 -*-
"""合同来源目录配置（共享读取）。

唯一配置入口：环境变量 CAIGOU_CONFIG 指定的文件，否则 config/本机.json。
- 合法空列表（contract_sources: []）返回 []，由调用方明确提示"未配置"；
- 文件缺失、JSON 损坏、顶层不是对象、contract_sources 不是列表或含空项/非字符串时，
  抛 ContractSourcesError（中文说明），调用方必须报错并停止扫描，不得回退默认目录。
"""
import json
import os
import sys

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)
from paths import CONFIG_DIR  # noqa: E402


class ContractSourcesError(Exception):
    """配置文件缺失/损坏/结构非法，不能读取合同来源目录。"""


def get_config_path(config_path=None) -> str:
    """配置文件的绝对路径：显式参数 → CAIGOU_CONFIG → config/本机.json。"""
    if config_path is not None and str(config_path).strip():
        return os.path.abspath(os.path.expanduser(str(config_path)))
    env = os.environ.get('CAIGOU_CONFIG')
    if env and env.strip():
        return os.path.abspath(os.path.expanduser(env.strip()))
    return os.path.join(CONFIG_DIR, '本机.json')


def load_contract_sources(config_path=None):
    """读取并校验 contract_sources，返回 list[str]；空列表原样返回。"""
    p = get_config_path(config_path)
    if not os.path.isfile(p):
        raise ContractSourcesError(
            '配置缺失：%s 不存在。请照 config/本机.example.json 建一份；'
            '也可以用环境变量 CAIGOU_CONFIG 指定路径。' % p)
    try:
        with open(p, 'r', encoding='utf-8') as f:
            raw = json.load(f)
    except Exception as e:
        raise ContractSourcesError('配置无法解析：%s\n%s: %s' % (p, type(e).__name__, e))
    if not isinstance(raw, dict):
        raise ContractSourcesError('配置格式不对：%s 顶层应是 JSON 对象。' % p)
    if 'contract_sources' not in raw:
        raise ContractSourcesError('配置缺少 contract_sources（合同来源目录列表，至少一项）')
    srcs = raw.get('contract_sources')
    if not isinstance(srcs, list):
        raise ContractSourcesError('contract_sources 应是列表')
    if any(not isinstance(x, str) or not x.strip() for x in srcs):
        raise ContractSourcesError('contract_sources 里有空项或非字符串')
    return [str(x) for x in srcs]


def require_contract_sources(config_path=None):
    """读取配置并确认至少有一个目录；空列表抛 ContractSourcesError。"""
    srcs = load_contract_sources(config_path)
    if not srcs:
        raise ContractSourcesError(
            '未配置合同目录，请在 config/本机.json 的 contract_sources 中填写至少一个合同目录。')
    return srcs
