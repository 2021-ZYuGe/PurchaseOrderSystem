# -*- coding: utf-8 -*-
"""全项目唯一的路径定义（重构阶段 1 · 路径收敛）。

以前 21 个脚本各自用 __file__ 算一遍根目录，搬一次目录要同时改 21 处，
漏一处就是“启动正常、导出时找不到文件”。现在所有脚本只从这里取路径；
将来目录分离时只改这个文件，别处不动。

约定：
  1. 本文件只放路径常量，不放业务逻辑，不读数据库，不创建目录。
  2. 常量都是字符串（os.path 风格），和改造前各脚本自己算出来的一字不差，
     老代码里的 os.path.join、字符串拼接、% 格式化都不用改。
     需要 pathlib 的自己包一层 Path()（目前只有 sqlite_store.py）。
  3. 现阶段指向改造前的老位置，行为与改造前一致。
"""
import os

# 本文件所在的 工具/ 目录（相当于以前各脚本里的 HERE）
TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))

# 项目根目录（工具/ 的上一级；现阶段下面是 工具/ web/ data/ 合同模板/ 运行环境/）
ROOT = os.path.dirname(TOOLS_DIR)

DATA_DIR = os.path.join(ROOT, 'data')             # purchase.db、历史 JSON、备份
WEB_DIR = os.path.join(ROOT, 'web')                # 页面、脚本、data.js 缓存、图片
TEMPLATE_DIR = os.path.join(ROOT, '合同模板')       # 三份主合同 docx 模板
RUNTIME_DIR = os.path.join(ROOT, '运行环境')       # 内置 Python
EXPORT_DIR = os.path.join(WEB_DIR, '_生成合同')     # 合同页生成的主合同落盘处
LOG_DIR = DATA_DIR                                 # 现阶段运行 / 合并 / 更新日志都写在 data/ 下
