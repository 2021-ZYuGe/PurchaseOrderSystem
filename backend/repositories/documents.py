# -*- coding: utf-8 -*-
"""仓储：文档生成（写文件，不读库）。"""
from backend.core import docgen


def generate_contract(payload):
    return docgen.make_contract(payload)


def generate_info_sheet(payload):
    return docgen.make_info_sheet(payload)
