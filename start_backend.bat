@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=运行环境\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m backend.serve
if errorlevel 1 pause
