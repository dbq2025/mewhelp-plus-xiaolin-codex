@echo off
chcp 65001 >nul
title mewhelp 启动器
setlocal

rem ============================================================
rem  mewhelp 一键启动（Windows 侧入口，双击运行）
rem
rem  实际运行环境在 WSL 内，项目路径由下面 WSL_PROJECT 决定。
rem  代码与 Git 统一在 /mnt/f/XiaoLinCoding-mewhelp-code。
rem  若以后改用其它副本，只改 WSL_PROJECT 这一行即可。
rem
rem  调试（不启动任何服务，只打印环境自检）：
rem      wsl -d Ubuntu-24.04 -- bash /mnt/f/XiaoLinCoding-mewhelp-code/scripts/win/start.sh --dry
rem ============================================================
set "WSL_DISTRO=Ubuntu-24.04"
set "WSL_PROJECT=/mnt/f/XiaoLinCoding-mewhelp-code"
set "START_SH=%WSL_PROJECT%/scripts/win/start.sh"

echo ==========================================
echo    mewhelp 智能客服 - 一键启动
echo ==========================================
echo.

echo [1/4] 检查 WSL 与启动脚本
wsl.exe -d %WSL_DISTRO% -- test -f "%START_SH%" >nul 2>&1
if errorlevel 1 goto no_script
echo       就绪
echo.

echo [2/4] 检查 Docker
docker info >nul 2>&1
if not errorlevel 1 goto docker_ready

echo       Docker 未运行，正在启动 Docker Desktop ...
start "" "C:\Program Files\Docker\Docker\Docker Desktop.exe"

for /l %%i in (1,1,30) do (
  timeout /t 3 /nobreak >nul 2>&1
  docker info >nul 2>&1
  if not errorlevel 1 goto docker_ready
)

echo       [失败] Docker 90 秒内未就绪。
echo       请手动打开 Docker Desktop，等托盘图标变绿后重试。
echo.
pause
exit /b 1

:docker_ready
echo       就绪
echo.

echo [3/4] 启动服务（容器 + MCP + 应用）
echo       首次约 30-60 秒，就绪后浏览器会自动打开。
echo       请使用停止器完整停止应用、MCP 与容器。
echo.

wsl.exe -d %WSL_DISTRO% -- bash "%START_SH%" %*
if errorlevel 1 goto run_failed

echo.
echo [4/4] 服务已退出。
if not "%~1"=="--dry" pause
exit /b 0

:no_script
echo       [错误] WSL 内找不到启动脚本：
echo         %START_SH%
echo       请确认 WSL_DISTRO 与 WSL_PROJECT 是否与本文件顶部一致。
echo.
pause
exit /b 1

:run_failed
echo.
echo       [错误] 启动失败，请查看上方输出。
echo.
pause
exit /b 1
