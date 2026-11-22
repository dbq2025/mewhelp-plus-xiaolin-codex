@echo off
chcp 65001 >nul
title mewhelp 停止器
setlocal

rem ============================================================
rem  mewhelp 一键停止（Windows 侧入口，双击运行）
rem
rem  停止顺序：应用(uvicorn) → MCP 服务 → 容器
rem  只停进程与容器，不删容器、不删数据卷、不动知识库。
rem
rem  路径规则与启动器一致，只改 WSL_PROJECT 一行。
rem ============================================================
set "WSL_DISTRO=Ubuntu-24.04"
set "WSL_PROJECT=/mnt/f/XiaoLinCoding-mewhelp-code"
set "STOP_SH=%WSL_PROJECT%/scripts/win/stop.sh"

echo ==========================================
echo    mewhelp 智能客服 - 停止服务
echo ==========================================
echo.

echo [1/3] 检查 WSL 与停止脚本
wsl.exe -d %WSL_DISTRO% -- test -f "%STOP_SH%" >nul 2>&1
if errorlevel 1 goto no_script
echo       就绪
echo.

echo [2/3] 检查 Docker
docker info >nul 2>&1
if errorlevel 1 goto no_docker
echo       就绪
goto docker_done

:no_docker
echo       Docker 未运行，仅清理应用进程

:docker_done
echo.

echo [3/3] 执行停止（容器与数据卷保留）
echo.

wsl.exe -d %WSL_DISTRO% -- bash "%STOP_SH%" %*
set "STOP_EXIT=%ERRORLEVEL%"

echo.
if not "%~1"=="--dry" pause
exit /b %STOP_EXIT%

:no_script
echo       [错误] WSL 内找不到停止脚本：
echo         %STOP_SH%
echo       请确认 WSL_DISTRO 与 WSL_PROJECT 是否与本文件顶部一致。
echo.
pause
exit /b 1
