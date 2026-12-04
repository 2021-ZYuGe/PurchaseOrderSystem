@echo off
cd /d "%~dp0"
set "PY="
for /d %%D in (*) do (
  if not defined PY if exist "%%~fD\python.exe" set "PY=%%~fD\python.exe"
)
if not defined PY (
  where python >nul 2>&1
  if errorlevel 1 (
    echo [ERROR] python.exe not found. Please run this inside the system folder.
    echo.
    pause
    exit /b 1
  )
  set "PY=python"
)
"%PY%" "fill_contract_terms.py"
echo.
pause
