# -*- coding: utf-8 -*-
"""五步更新与回滚（阶段 4 · 5.8，目录重排后改为多目录白名单替换）。

步骤：
  1. 下载到临时目录并校验（SHA256 + zip 完整性）
  2. 备份数据库、停服务
  3. 按白名单逐项替换：旧项改名为 <项>_prev，新项换入
  4. 用新程序跑数据库迁移
  5. 成功落定（删旧版或保留）；任一步失败 → 回滚所有已换入项与数据库

白名单（REPLACEABLE）之外的目录永不触碰：
  static/   产品图片、导出的合同、data.js 缓存（运行时产物）
  runtime/  内置 Python（体积大，坏了重装即可）
  data/     数据库与备份（只允许 backup / restore）
  config/   本机.json（跟随机器）
  archive/  归档的旧代码

更新器必须从项目根之外运行（Windows 不能重命名进程当前目录）。
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from backend.backup import backup_database, restore_database
from backend.path_guard import update_session
from backend.version_manifest import decide, load_manifest

# 更新包允许替换的顶层项（相对项目根）。不在这里的一律不动。
REPLACEABLE = ('backend', 'frontend', 'scripts', 'templates', 'start.bat')

# 绝不允许出现在更新包里的顶层项：替换它们会毁掉数据或本机配置
FORBIDDEN = ('data', 'config', 'static', 'runtime', 'archive')


@dataclass
class UpdateResult:
    ok: bool
    step: str = ""
    error: str = ""
    rolled_back: bool = False
    backup: Optional[str] = None
    version: str = ""
    logs: List[str] = field(default_factory=list)


def _log(result, msg):
    result.logs.append(msg)


def _download(source: str, target: Path, timeout=30) -> None:
    parsed = urllib.parse.urlparse(source)
    if parsed.scheme in ('http', 'https'):
        with urllib.request.urlopen(source, timeout=timeout) as resp, open(target, 'wb') as f:
            shutil.copyfileobj(resp, f)
    elif parsed.scheme == 'file':
        path = urllib.request.url2pathname(parsed.path)
        if parsed.netloc:
            path = '//' + parsed.netloc + path
        shutil.copyfile(path, target)
    else:
        shutil.copyfile(source, target)


def _verify(target: Path, expected_sha: Optional[str]) -> str:
    if expected_sha:
        h = hashlib.sha256(target.read_bytes()).hexdigest()
        if h.lower() != expected_sha.lower():
            raise ValueError('包校验失败：SHA256 不匹配（期望 %s，实际 %s）' % (expected_sha, h))
    try:
        with zipfile.ZipFile(target) as zf:
            bad = zf.testzip()
            if bad:
                raise ValueError('压缩包损坏：%s' % bad)
            names = zf.namelist()
            if not names:
                raise ValueError('压缩包是空的')
            for n in names:
                p = Path(n)
                if p.is_absolute() or '..' in p.parts:
                    raise ValueError('压缩包包含非法路径：%s' % n)
    except zipfile.BadZipFile as e:
        raise ValueError('压缩包不是有效的 zip：%s' % e)
    return hashlib.sha256(target.read_bytes()).hexdigest()


def _extract(target: Path, dest: Path) -> Path:
    """解压并返回「包内根目录」。

    包可以是扁平的（顶层直接是 backend/、scripts/…），也可以整体裹一层目录。
    裹一层时取那一层；扁平时取 dest 本身。
    """
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target) as zf:
        zf.extractall(dest)
    entries = [p for p in dest.iterdir() if p.name not in ('__MACOSX',)]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return dest


def _check_package(root: Path) -> List[str]:
    """校验包内容：必须含白名单项，且不得含禁区项。返回包内实际要替换的项。"""
    names = {p.name for p in root.iterdir() if p.name not in ('__MACOSX',)}
    bad = sorted(names & set(FORBIDDEN))
    if bad:
        raise ValueError('更新包包含不允许替换的目录：%s（会毁掉数据或本机配置）' % '、'.join(bad))
    present = [n for n in REPLACEABLE if n in names]
    if not present:
        raise ValueError('更新包里没有可替换的内容（期望包含：%s）' % '、'.join(REPLACEABLE))
    return present


def _default_migrate(program_dir: Path, db_path: Path) -> None:
    if not db_path.exists():
        return
    py = program_dir / 'runtime' / 'python.exe'
    exe = str(py) if py.exists() else sys.executable
    code = "from backend.migrations import migrate; migrate(r'%s')" % str(db_path)
    proc = subprocess.run([exe, '-c', code], cwd=str(program_dir),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=600, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    if proc.returncode != 0:
        tail = proc.stdout.decode('utf-8', errors='replace').strip().splitlines()[-3:]
        raise RuntimeError('迁移失败：' + ' / '.join(tail))


def update(program_dir, data_dir, source: str, expected_sha256: Optional[str] = None,
           migrate: Optional[Callable[[Path, Path], None]] = None,
           stop_service: Optional[Callable[[], None]] = None,
           keep_prev: bool = False, timeout: int = 30) -> UpdateResult:
    result = UpdateResult(ok=False)
    program = Path(program_dir).resolve()
    data = Path(data_dir).resolve()
    db = data / 'purchase.db'
    staging = Path(tempfile.mkdtemp(prefix='_update_', dir=str(program.parent)))
    backup = None
    swapped: List[str] = []      # 已完成「旧项改名 + 新项换入」的项，回滚时逐项还原
    try:
        if not program.is_dir():
            raise FileNotFoundError('项目目录不存在：%s' % program)
        for name in REPLACEABLE:
            stale = program / (name + '_prev')
            if stale.exists():
                raise FileExistsError('上一版残留未清理，请先人工处理：%s' % stale)

        # 1) 下载 + 校验
        result.step = 'download'
        pkg = staging / 'update.zip'
        _log(result, '下载：%s' % source)
        _download(source, pkg, timeout=timeout)
        result.step = 'verify'
        sha = _verify(pkg, expected_sha256)
        _log(result, '校验通过：sha256=%s' % sha[:16])

        # 2) 备份数据库
        result.step = 'backup'
        with update_session():
            backup = str(backup_database(db, reason='before_update')) if db.exists() else None
        result.backup = backup
        if backup:
            _log(result, '数据库已备份：%s' % backup)

        # 3) 解压 → 校验包内容 → 停服务 → 逐项改名换入
        result.step = 'extract'
        extracted = _extract(pkg, staging / '新程序')
        if not any(extracted.iterdir()):
            raise RuntimeError('解压后没有文件')
        present = _check_package(extracted)
        _log(result, '包内可替换项：%s' % '、'.join(present))
        if stop_service:
            result.step = 'stop'
            stop_service()
        result.step = 'swap'
        for name in present:
            target = program / name
            prev = program / (name + '_prev')
            if target.exists():
                os.replace(str(target), str(prev))
            os.replace(str(extracted / name), str(target))
            swapped.append(name)
        _log(result, '已换入 %d 项：%s' % (len(swapped), '、'.join(swapped)))

        # 4) 迁移（在新程序上执行）
        result.step = 'migrate'
        (migrate or _default_migrate)(program, db)
        _log(result, '迁移完成')

        # 5) 落定
        result.step = 'finalize'
        if not keep_prev:
            for name in swapped:
                shutil.rmtree(program / (name + '_prev'), ignore_errors=True)
                prev_file = program / (name + '_prev')
                if prev_file.is_file():
                    prev_file.unlink()
        result.ok = True
        result.version = 'updated'
        return result
    except Exception as e:
        result.error = '%s: %s' % (type(e).__name__, e)
        # 回滚：新项删掉 → 旧项改回 → 数据库恢复
        try:
            for name in reversed(swapped):
                target = program / name
                prev = program / (name + '_prev')
                if target.is_dir():
                    shutil.rmtree(target, ignore_errors=True)
                elif target.exists():
                    target.unlink()
                if prev.exists():
                    os.replace(str(prev), str(target))
            if backup and Path(backup).exists() and db.exists():
                with update_session():
                    restore_database(backup, db)
            result.rolled_back = True
            _log(result, '已回滚到旧版')
        except Exception as rollback_error:
            result.error += '；回滚失败：%s: %s' % (type(rollback_error).__name__, rollback_error)
        return result
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def update_from_manifest(program_dir, data_dir, manifest_source, current_version: str,
                         machine_channel: str, **kwargs) -> UpdateResult:
    """先按 latest.json 判断是否安装；paused / 渠道 / 版本不满足时直接跳过。"""
    manifest = load_manifest(manifest_source)
    decision = decide(manifest, current_version, machine_channel)
    if not decision.install:
        return UpdateResult(ok=True, step='skip', error=decision.reason,
                            version=current_version, logs=[decision.reason])
    result = update(program_dir, data_dir, decision.package,
                    expected_sha256=decision.sha256, **kwargs)
    result.version = manifest.version
    return result


def main():
    ap = argparse.ArgumentParser(description='五步更新并回滚')
    ap.add_argument('--source', default=None, help='更新包路径 / file:// / http(s)://')
    ap.add_argument('--manifest', default=None, help='latest.json（含 paused/channel/min_version）')
    ap.add_argument('--current', default=None, help='本机当前版本（配合 --manifest）')
    ap.add_argument('--channel', default='stable', help='本机渠道 stable/beta')
    ap.add_argument('--sha256', default=None)
    ap.add_argument('--program', default=None)
    ap.add_argument('--data', default=None)
    ap.add_argument('--keep-prev', action='store_true')
    args = ap.parse_args()
    if not args.source and not args.manifest:
        ap.error('需要 --source 或 --manifest')

    from paths import PROJECT_ROOT, DATA_DIR
    program = Path(args.program or PROJECT_ROOT).resolve()
    data = Path(args.data or DATA_DIR).resolve()
    old_cwd = Path.cwd()
    if old_cwd == program or program in old_cwd.parents:
        os.chdir(program.parent)  # Windows 不能重命名当前目录
    if args.manifest:
        if not args.current:
            ap.error('--manifest 需要同时给 --current')
        result = update_from_manifest(program, data, args.manifest, args.current, args.channel,
                                      keep_prev=args.keep_prev)
    else:
        result = update(program, data, args.source, args.sha256, keep_prev=args.keep_prev)
    print(json.dumps(result.__dict__, ensure_ascii=False, indent=2))
    return 0 if result.ok else 2


if __name__ == '__main__':
    raise SystemExit(main())
