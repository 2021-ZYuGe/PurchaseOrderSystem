# -*- coding: utf-8 -*-
"""服务：待导入扫描（只读）。真正的导入动作在旧服务里，阶段 3 再迁。"""
from backend import schemas
from backend.repositories import catalog as repo


def pending():
    raw = repo.pending_scan()
    return schemas.SyncPending(
        dirs=list(raw.get('已检查目录') or []),
        unusable_dirs=list(raw.get('不可用目录') or []),
        pending_count=int(raw.get('待导入数量') or 0),
        latest_file=raw.get('最新文件'),
        latest_date=raw.get('最新日期'),
        sample=list(raw.get('待导入样例') or []),
        checked_at=raw.get('检查时间') or '',
        paths=[schemas.PendingContract(path=x.get('路径') or '', root=x.get('根') or '')
               for x in (raw.get('路径清单') or [])],
        configured=bool(raw.get('已配置', True)),
        not_configured=bool(raw.get('未配置', False)),
        message=raw.get('配置说明') or '',
    )
