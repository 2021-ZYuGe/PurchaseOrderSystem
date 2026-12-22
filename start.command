#!/bin/bash
# macOS 启动入口（与 start.bat 对应）。首次使用若提示权限不足，可在终端执行：
#   chmod +x start.command
cd "$(dirname "$0")" || exit 1

PY=""
for cand in "runtime/bin/python3" "runtime/bin/python3.13" ".venv/bin/python3"; do
  if [ -x "$cand" ]; then
    PY="$cand"
    break
  fi
done
if [ -z "$PY" ]; then
  if command -v python3 >/dev/null 2>&1; then
    PY="python3"
  else
    echo "找不到 Python 3。请先安装 Python 3.13：https://www.python.org/downloads/"
    echo "按回车关闭…"
    read -r _
    exit 2
  fi
fi

"$PY" -m backend.serve
status=$?
if [ "$status" -ne 0 ]; then
  echo "启动失败（退出码 $status），按回车关闭…"
  read -r _
fi
exit "$status"
