@echo off
setlocal
title MewHelp launcher
rem ASCII-only batch text avoids cmd.exe UTF-8 parsing issues.
set "WSL_DISTRO=Ubuntu-24.04"
set "WSL_PROJECT=/mnt/f/XiaoLinCoding-mewhelp-code"
set "START_SH=%WSL_PROJECT%/scripts/win/start.sh"
echo ==========================================
echo MewHelp - start services
echo ==========================================
echo [1/3] Checking WSL launcher...
wsl.exe -d %WSL_DISTRO% -- test -f "%START_SH%" >nul 2>&1
if errorlevel 1 goto no_script
echo [2/3] Checking Docker...
docker info >nul 2>&1
if not errorlevel 1 goto docker_ready
start "" "C:\Program Files\Docker\Docker\Docker Desktop.exe"
for /l %%i in (1,1,30) do (
  timeout /t 3 /nobreak >nul 2>&1
  docker info >nul 2>&1
  if not errorlevel 1 goto docker_ready
)
echo ERROR: Docker was not ready within 90 seconds.
if not "%~1"=="--dry" pause
exit /b 1
:docker_ready
echo [3/3] Starting containers, MCP, app and exported classifier...
echo Use the stop launcher to stop all project services.
wsl.exe -d %WSL_DISTRO% -- bash "%START_SH%" %*
set "RUN_EXIT=%ERRORLEVEL%"
if "%RUN_EXIT%"=="0" goto done
if "%RUN_EXIT%"=="130" goto done
if "%RUN_EXIT%"=="143" goto done
echo ERROR: Launcher exited with code %RUN_EXIT%. Check output above.
if not "%~1"=="--dry" pause
exit /b %RUN_EXIT%
:done
echo Project launcher finished.
if not "%~1"=="--dry" pause
exit /b 0
:no_script
echo ERROR: Missing %START_SH% in %WSL_DISTRO%.
if not "%~1"=="--dry" pause
exit /b 1
