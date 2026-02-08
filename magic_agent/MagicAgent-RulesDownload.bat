@echo off
echo [DEPRECATED] Use scripts\magic-agent.bat
REM For rules download+ingest, run: scripts\magic-agent.bat rules-ingest --url <direct_txt_url>
call "%~dp0..\scripts\magic-agent.bat" rules-ingest %*
exit /b %ERRORLEVEL%
