# -*- coding: utf-8 -*-
"""全项目唯一的路径定义（目录重排后）。

目录形态（前后端分离）：
  backend/    FastAPI 服务端（只返回 JSON）
  frontend/   Vue 3 + Vite + TS 前端源码；dist/ 是构建产物
  scripts/    运维脚本与一次性工具（本文件在这里）
  runtime/    内置 Python 运行环境
  templates/  三份主合同 docx 模板
  static/     运行时静态资源：产品图片、导出的合同、data.js 缓存、favicon
  archive/    已归档的旧服务 / 旧页面 / 旧启动器（不参与运行）
  data/       purchase.db + backups + 导出文件 + 日志（更新不覆盖）
  config/     本机.json（跟随机器，不随程序包分发）

本文件在 scripts/。为兼容大量旧代码里 `ROOT/xxx` 的写法：
  - ROOT 现在就是项目根（旧的「程序根」已经不存在了）；
  - 子目录名换成新的英文名，见下面各常量。
新代码一律用下面的常量，不要自己拼 ROOT/'xxx'。
"""
import os

# 本文件所在的 scripts/ 目录
TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))

# 项目根：scripts/ 的上一级
PROJECT_ROOT = os.path.dirname(TOOLS_DIR)

# 兼容旧代码的命名：ROOT 过去指「程序根」，目录重排后程序根与项目根合并
ROOT = PROJECT_ROOT

# 旧代码里的 PROGRAM_DIR（更新器用）现在等于项目根
PROGRAM_DIR = PROJECT_ROOT

BACKEND_DIR = os.path.join(PROJECT_ROOT, 'backend')      # FastAPI 服务端
FRONTEND_DIR = os.path.join(PROJECT_ROOT, 'frontend')    # 前端源码
FRONTEND_DIST = os.path.join(FRONTEND_DIR, 'dist')       # 前端构建产物
DATA_DIR = os.path.join(PROJECT_ROOT, 'data')             # purchase.db、历史 JSON、备份、日志
WEB_DIR = os.path.join(PROJECT_ROOT, 'static')           # 图片、导出合同、data.js 缓存、favicon
TEMPLATE_DIR = os.path.join(PROJECT_ROOT, 'templates')   # 三份主合同 docx 模板
RUNTIME_DIR = os.path.join(PROJECT_ROOT, 'runtime')      # 内置 Python
ARCHIVE_DIR = os.path.join(PROJECT_ROOT, 'archive')      # 归档的旧代码
EXPORT_DIR = os.path.join(WEB_DIR, '_生成合同')            # 合同页生成的主合同落盘处
LOG_DIR = DATA_DIR                                       # 运行 / 合并 / 更新日志
CONFIG_DIR = os.path.join(PROJECT_ROOT, 'config')         # 本机.json
