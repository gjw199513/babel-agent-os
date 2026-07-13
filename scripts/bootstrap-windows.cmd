@echo off
setlocal
PowerShell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap-windows.ps1"
if errorlevel 1 pause
endlocal
