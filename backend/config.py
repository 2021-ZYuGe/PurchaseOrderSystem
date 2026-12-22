# -*- coding: utf-8 -*-
"""本机配置：从环境变量与 config/本机.json 读取，启动时校验。

配置跟随机器、不随程序走（阶段 5 会放进 config/ 目录）。
配置文件不存在时（新电脑首次启动）自动生成一份默认骨架（空 contract_sources），
由页面上的首次配置向导引导用户选择本机合同目录；
JSON 坏了、必填项缺失或为空、端口非法 —— 仍直接拒绝启动，并逐条列出问题。
不允许带着半份配置跑起来：那种故障会静默算错，比启动失败难查得多。
"""
import json
import os
import socket
import sys
from dataclasses import dataclass
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[1] / 'scripts'
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from paths import CONFIG_DIR as _CONFIG_DIR  # noqa: E402  唯一路径定义见 scripts/paths.py
from contract_sources import get_config_path  # noqa: E402

DEFAULT_PORT = 8899


class ConfigError(Exception):
    """配置有问题、不能启动。消息里已经逐条列出缺什么。"""


def default_config_path() -> Path:
    return Path(_CONFIG_DIR) / '本机.json'


@dataclass(frozen=True)
class LocalConfig:
    contract_sources: tuple
    machine_name: str
    port: int
    path: Path
    channel: str = 'stable'


def _write_default_config(path: Path) -> None:
    """新电脑首次启动：在配置路径写一份默认骨架；后续由页面向导填写 contract_sources。"""
    skeleton = {
        'contract_sources': [],
        'machine_name': socket.gethostname() or '本机',
        'port': DEFAULT_PORT,
        'channel': 'stable',
    }
    text = json.dumps(skeleton, ensure_ascii=False, indent=2) + '\n'
    tmp = path.with_name('%s.%d.tmp' % (path.name, os.getpid()))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        os.replace(str(tmp), str(path))
    except OSError as e:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise ConfigError('无法创建默认配置：%s\n%s: %s' % (path, type(e).__name__, e))


def load_config(path=None) -> LocalConfig:
    p = Path(get_config_path(path))
    if not p.exists():
        _write_default_config(p)
    elif not p.is_file():
        raise ConfigError('配置路径不是文件：%s' % p)
    try:
        raw = json.loads(p.read_text(encoding='utf-8'))
    except Exception as e:
        raise ConfigError('配置无法解析：%s\n%s: %s' % (p, type(e).__name__, e))
    if not isinstance(raw, dict):
        raise ConfigError('配置格式不对：%s 顶层应是 JSON 对象。' % p)

    problems = []
    srcs = raw.get('contract_sources')
    if 'contract_sources' not in raw:
        problems.append('缺 contract_sources（合同来源目录列表，至少一项）')
    elif not isinstance(srcs, list):
        problems.append('contract_sources 应是列表')
    elif any(not isinstance(x, str) or not x.strip() for x in srcs):
        problems.append('contract_sources 里有空项或非字符串')

    port = raw.get('port', DEFAULT_PORT)
    env_port = os.environ.get('CAIGOU_PORT')
    if env_port:
        try:
            port = int(env_port)
        except ValueError:
            problems.append('环境变量 CAIGOU_PORT 不是整数：%r' % env_port)
    if not isinstance(port, int) or isinstance(port, bool) or not (1 <= port <= 65535):
        problems.append('port 应是 1–65535 的整数')

    machine = os.environ.get('CAIGOU_MACHINE_NAME') or raw.get('machine_name') or socket.gethostname()
    if not isinstance(machine, str) or not machine.strip():
        problems.append('machine_name 应是非空字符串')

    channel = str(raw.get('channel') or 'stable').strip().lower()
    if channel not in ('stable', 'beta'):
        problems.append('channel 只能是 stable 或 beta（当前 %r）' % channel)

    if problems:
        raise ConfigError('后端配置有 %d 个问题，启动中止（%s）：\n- %s'
                          % (len(problems), p, '\n- '.join(problems)))
    return LocalConfig(contract_sources=tuple(srcs), machine_name=machine.strip(),
                       port=port, path=p, channel=channel)
