@echo off
echo [DEPRECATED] Use scripts\magic-agent.bat
call "%~dp0..\scripts\magic-agent.bat" ask --colors GU %*
exit /b %ERRORLEVEL%
