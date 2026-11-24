@echo off
setlocal
title MewHelp stop launcher
rem Stop only this project; preserve containers, volumes and data.
set "WSL_DISTRO=Ubuntu-24.04"
set "WSL_PROJECT=/mnt/f/XiaoLinCoding-mewhelp-code"
set "STOP_SH=%WSL_PROJECT%/scripts/win/stop.sh"
echo ==========================================
echo MewHelp - stop services
echo ==========================================
wsl.exe -d %WSL_DISTRO% -- test -f "%STOP_SH%" >nul 2>&1
if errorlevel 1 goto no_script
wsl.exe -d %WSL_DISTRO% -- bash "%STOP_SH%" %*
set "STOP_EXIT=%ERRORLEVEL%"
if not "%STOP_EXIT%"=="0" echo ERROR: Stop failed with code %STOP_EXIT%.
if not "%~1"=="--dry" pause
exit /b %STOP_EXIT%
:no_script
echo ERROR: Missing %STOP_SH% in %WSL_DISTRO%.
if not "%~1"=="--dry" pause
exit /b 1
