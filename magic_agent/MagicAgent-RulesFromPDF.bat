@echo off
echo [DEPRECATED] Use scripts\magic-agent.bat
REM For PDF conversion, run: scripts\magic-agent.bat rules-convert-pdf <pdf_path_or_url> --index-name rules
call "%~dp0..\scripts\magic-agent.bat" rules-convert-pdf %*
exit /b %ERRORLEVEL%
