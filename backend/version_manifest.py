# -*- coding: utf-8 -*-
"""版本清单与灰度（阶段 4 · 5.9）。

`latest.json` 字段：
  version      版本号（如 2026.12.08）
  channel      stable | beta
  paused       暂停发布（true 时任何机器都不安装）
  min_version  允许自动更新的最低当前版本（低于它需人工升级）
  package      更新包地址（路径 / file:// / http(s)://）
  sha256       更新包 SHA256（可选）

规则：paused 优先；机器渠道必须与清单一致；版本必须更新；当前版本不得低于 min_version。
"""
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union

CHANNELS = ('stable', 'beta')


@dataclass(frozen=True)
class Manifest:
    version: str
    channel: str
    paused: bool
    min_version: str
    package: str
    sha256: Optional[str] = None


@dataclass(frozen=True)
class Decision:
    install: bool
    reason: str
    version: str = ''
    package: str = ''
    sha256: Optional[str] = None


def load_manifest(source: Union[str, Path]) -> Manifest:
    text = None
    s = str(source)
    parsed = urllib.parse.urlparse(s)
    if parsed.scheme in ('http', 'https'):
        with urllib.request.urlopen(s, timeout=30) as resp:
            text = resp.read().decode('utf-8')
    elif parsed.scheme == 'file':
        text = Path(urllib.request.url2pathname(parsed.path)).read_text(encoding='utf-8')
    else:
        text = Path(s).read_text(encoding='utf-8')
    raw = json.loads(text)
    if not isinstance(raw, dict):
        raise ValueError('latest.json 顶层应是对象')
    version = str(raw.get('version') or '').strip()
    channel = str(raw.get('channel') or 'stable').strip().lower()
    package = str(raw.get('package') or '').strip()
    if not version:
        raise ValueError('latest.json 缺 version')
    if not package:
        raise ValueError('latest.json 缺 package')
    if channel not in CHANNELS:
        raise ValueError('latest.json 的 channel 不是 stable/beta：%r' % channel)
    return Manifest(
        version=version,
        channel=channel,
        paused=bool(raw.get('paused', False)),
        min_version=str(raw.get('min_version') or '').strip(),
        package=package,
        sha256=(str(raw.get('sha256')).strip() or None) if raw.get('sha256') else None,
    )


def _version_key(v: str):
    parts = []
    for piece in str(v or '').replace('-', '.').split('.'):
        digits = ''.join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def decide(manifest: Manifest, current_version: str, machine_channel: str) -> Decision:
    channel = (machine_channel or 'stable').lower()
    if manifest.paused:
        return Decision(False, '清单已暂停发布（paused=true）')
    if manifest.channel != channel:
        return Decision(False, '渠道不匹配：清单 %s，本机 %s' % (manifest.channel, channel))
    if _version_key(manifest.version) <= _version_key(current_version):
        return Decision(False, '已是最新版本（%s）' % current_version)
    if manifest.min_version and _version_key(current_version) < _version_key(manifest.min_version):
        return Decision(False, '当前版本 %s 低于可自动更新的最低版本 %s，请人工升级'
                        % (current_version, manifest.min_version))
    return Decision(True, '可更新到 %s' % manifest.version,
                    version=manifest.version, package=manifest.package, sha256=manifest.sha256)


def main():
    import argparse
    ap = argparse.ArgumentParser(description='读取 latest.json 并判断本机是否安装')
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--current', required=True)
    ap.add_argument('--channel', default='stable')
    args = ap.parse_args()
    m = load_manifest(args.manifest)
    d = decide(m, args.current, args.channel)
    print(json.dumps({
        'install': d.install, 'reason': d.reason, 'version': d.version,
        'package': d.package, 'sha256': d.sha256,
    }, ensure_ascii=False, indent=2))
    return 0 if d.install else 1


if __name__ == '__main__':
    raise SystemExit(main())
