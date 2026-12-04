# -*- coding: utf-8 -*-
"""回填合同期限 · 启动器

文件名故意用英文：批处理在任意系统代码页（936 / 65001）下都能可靠调用，
不会因为中文路径被按错误编码解析而报“不是内部或外部命令”。

真正的逻辑在 工具\\回填合同期限.py，这里只负责转交。
"""
import os
import runpy
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(ROOT, "工具")
SCRIPT = os.path.join(TOOL, "回填合同期限.py")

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
