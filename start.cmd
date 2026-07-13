@echo off
setlocal
PowerShell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\bootstrap-windows.ps1"
if errorlevel 1 (
    echo.
    echo Startup failed. Please send .runtime\logs\startup.log to the developer.
    pause
)
endlocal
