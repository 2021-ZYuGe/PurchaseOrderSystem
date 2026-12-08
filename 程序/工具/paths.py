# -*- coding: utf-8 -*-
"""全项目唯一的路径定义（重构 5.3 · 目录分离后）。

目录形态：
  程序/   代码 + 前端产物 + 合同模板 + 运行环境 + 启动 bat（可整体覆盖）
  数据/   purchase.db + backups + 导出文件 + 日志（更新不覆盖）
  配置/   本机.json（跟随机器）

本文件在 程序/工具/。为兼容大量旧代码里 `ROOT/web`、`ROOT/工具` 的写法：
  - ROOT 仍表示“程序根”（程序/），不是项目根；
  - 数据与配置在项目根，用 DATA_DIR / CONFIG_DIR 取。
新代码不要再拼 ROOT/data，用 DATA_DIR。
"""
import os

# 本文件所在的 程序/工具/ 目录
TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))

# 程序根（程序/）：web、合同模板、运行环境、工具、backend 都在它下面
PROGRAM_DIR = os.path.dirname(TOOLS_DIR)
ROOT = PROGRAM_DIR  # 兼容旧代码的命名

# 项目根：程序/ 的上一级，数据/ 与 配置/ 在这里
PROJECT_ROOT = os.path.dirname(PROGRAM_DIR)

DATA_DIR = os.path.join(PROJECT_ROOT, '数据')          # purchase.db、历史 JSON、备份、日志
WEB_DIR = os.path.join(PROGRAM_DIR, 'web')             # 页面、脚本、data.js 缓存、图片
TEMPLATE_DIR = os.path.join(PROGRAM_DIR, '合同模板')    # 三份主合同 docx 模板
RUNTIME_DIR = os.path.join(PROGRAM_DIR, '运行环境')     # 内置 Python
EXPORT_DIR = os.path.join(WEB_DIR, '_生成合同')         # 合同页生成的主合同落盘处
LOG_DIR = DATA_DIR                                     # 运行 / 合并 / 更新日志
CONFIG_DIR = os.path.join(PROJECT_ROOT, '配置')         # 本机.json
