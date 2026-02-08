@echo off
echo [DEPRECATED] Use scripts\run.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\scripts\run.ps1"
exit /b %ERRORLEVEL%
