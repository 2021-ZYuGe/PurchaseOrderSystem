# -*- coding: utf-8 -*-
"""回填合同期限 · 启动器

文件名故意用英文：批处理在任意系统代码页（936 / 65001）下都能可靠调用，
不会因为中文路径被按错误编码解析而报“不是内部或外部命令”。

真正的逻辑在 工具\\回填合同期限.py，这里只负责转交。
"""
import os
import runpy
import sys
from pathlib import Path
TOOL = str(Path(__file__).resolve().parent / "工具")   # 本文件在项目根目录：先定位 工具/ 才能转交
SCRIPT = os.path.join(TOOL, "回填合同期限.py")
# paths.py 在 工具/ 里，此刻还 import 不到——这个根目录启动器必须自己定位一次，是全项目唯一的例外

if not os.path.exists(SCRIPT):
    print("找不到 工具\\回填合同期限.py")
    print("请确认增量包已完整解压到系统目录（工具、web 两个文件夹）。")
    try:
        input("按回车关闭…")
    except EOFError:
        pass
    raise SystemExit(1)

sys.path.insert(0, TOOL)
runpy.run_path(SCRIPT, run_name="__main__")
