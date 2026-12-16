@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================
echo   清理浏览器缓存（采购下单系统）
echo ============================================
echo.

rem 浏览器必须全部关闭，否则缓存文件被占用清不干净
set "BLOCKER="
tasklist /fi "imagename eq chrome.exe" 2>nul | find /i "chrome.exe" >nul && set "BLOCKER=1"
tasklist /fi "imagename eq msedge.exe" 2>nul | find /i "msedge.exe" >nul && set "BLOCKER=1"
if defined BLOCKER (
  echo [请先关闭浏览器]
  echo 检测到 Chrome 或 Edge 还在运行。请关掉所有浏览器窗口
  echo （包括“采购下单系统”窗口），再重新双击本文件。
  echo.
  pause
  exit /b 1
)

rem 只清理 HTTP 缓存目录，不动书签、密码、Cookie、localStorage
set "COUNT=0"
call :clear_user_data "%LOCALAPPDATA%\Google\Chrome\User Data"
call :clear_user_data "%LOCALAPPDATA%\Microsoft\Edge\User Data"

echo.
if "%COUNT%"=="0" (
  echo 没有找到可清理的缓存目录（或目录为空），无需清理。
) else (
  echo 已清理缓存目录 %COUNT% 处。
)
echo.
echo 清理完成。要使用系统请双击 start.bat。
echo.
pause
exit /b 0

:clear_user_data
if not exist "%~1" exit /b 0
for /d %%P in ("%~1\*") do (
  for %%C in ("Cache" "Code Cache" "GPUCache") do (
    if exist "%%~P\%%~C" (
      rd /s /q "%%~P\%%~C" >nul 2>nul
      if not exist "%%~P\%%~C" (
        set /a COUNT+=1
        echo   已清理 %%~P\%%~C
      ) else (
        echo   [被占用，未能清理] %%~P\%%~C
      )
    )
  )
)
exit /b 0
