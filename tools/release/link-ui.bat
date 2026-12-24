@echo off
chcp 936 >nul
setlocal
cd /d "%~dp0..\.."
set "ROOT=%CD%"
set "UI=%ROOT%\.local\MFAAvalonia-v2.17.0-beta.1-win-x64"

if not exist "%UI%\MFAAvalonia.exe" (
    echo [ERROR] UI not found: %UI%
    exit /b 1
)
tasklist /fi "imagename eq MFAAvalonia.exe" | find /i "MFAAvalonia.exe" >nul
if not errorlevel 1 (
    echo [ERROR] Close MFAAvalonia before linking resources.
    exit /b 1
)

if exist "%UI%\resource" (
    if not exist "%UI%\resource.mfaa-default" move "%UI%\resource" "%UI%\resource.mfaa-default" >nul
)
if exist "%UI%\interface.json" (
    if not exist "%UI%\interface.json.mfaa-default" move "%UI%\interface.json" "%UI%\interface.json.mfaa-default" >nul
)
if exist "%UI%\resource" rmdir "%UI%\resource"
if exist "%UI%\interface.json" del /q "%UI%\interface.json"

mklink /J "%UI%\resource" "%ROOT%\resource"
mklink /H "%UI%\interface.json" "%ROOT%\interface.json"
if errorlevel 1 (
    echo [ERROR] Failed to link project into UI. Run this script as Administrator.
    exit /b 1
)
if exist "%UI%\config\instances" del /q "%UI%\config\instances\*.json" 2>nul
echo [OK] Project linked into %UI%
endlocal
