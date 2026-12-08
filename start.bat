@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PY=%~dp0runtime\python.exe"
if not exist "%PY%" (
  echo [错误] 找不到内置运行环境：%PY%
  echo 请确认「runtime」文件夹与 start.bat 在同一目录。
  pause
  exit /b 2
)

"%PY%" -m backend.serve
if errorlevel 1 pause
endlocal
