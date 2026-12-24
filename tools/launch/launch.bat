@echo off
chcp 936 >nul
cd /d "%~dp0..\.."
set "UI=%CD%\.local\MFAAvalonia-v2.17.0-beta.1-win-x64\MFAAvalonia.exe"
if not exist "%UI%" (
    echo [ERROR] UI not found: %UI%
    exit /b 1
)
powershell -NoProfile -Command "Start-Process -FilePath '%UI%' -Verb RunAs"
