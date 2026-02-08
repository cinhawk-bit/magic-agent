@echo off
echo [DEPRECATED] Use scripts\magic-agent.bat
call "%~dp0..\scripts\magic-agent.bat" ask --index-name deck_ezuri %*
exit /b %ERRORLEVEL%
