# -*- coding: utf-8 -*-
"""服务：系统信息与数据新鲜度。"""
import sys

from backend import __version__, schemas
from backend.repositories import catalog as repo
from backend.runtime import BOOT_ID, DATA_DIR, ROOT


def freshness():
    raw = repo.data_freshness()
    return schemas.Freshness(
        data_updated_at=raw.get('数据更新时间') or '',
        last_import=raw.get('最近导入') or '',
        contract_records=int(raw.get('合同记录') or 0),
        imported_files=int(raw.get('已收录文件') or 0),
        last_signed=raw.get('最近落款'),
        last_main_contract=raw.get('最近主合同'),
    )


def info(config):
    return schemas.SystemInfo(
        version=__version__,
        machine=config.machine_name,
        python=sys.version.split()[0],
        contract_sources=len(config.contract_sources),
        data_dir=str(DATA_DIR),
        program_dir=str(ROOT),
        boot_id=BOOT_ID,
    )
