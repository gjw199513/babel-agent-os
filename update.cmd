@echo off
setlocal
PowerShell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\update.ps1" -Apply %*
if errorlevel 1 (
    echo.
    echo Update stopped. Read the message above; no files were overwritten.
    pause
)
endlocal
