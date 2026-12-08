@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PY=%~dp0运行环境\python.exe"
if not exist "%PY%" (
  echo [错误] 找不到内置运行环境：%PY%
  echo 请确认「运行环境」文件夹与 start_backend.bat 在同一目录。
  pause
  exit /b 2
)

"%PY%" -m backend.serve
if errorlevel 1 pause
endlocal
