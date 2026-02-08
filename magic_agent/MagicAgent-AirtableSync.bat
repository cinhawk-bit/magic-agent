@echo off
echo [DEPRECATED] Use scripts\magic-agent.bat
REM Example:
REM   scripts\magic-agent.bat airtable-download-by-name "Magic Agent" "Library"
REM   scripts\magic-agent.bat do-ingest --source .\magic_agent\Library.csv --index-name collection --use-scryfall --changed-only
call "%~dp0..\scripts\magic-agent.bat" %*
exit /b %ERRORLEVEL%
