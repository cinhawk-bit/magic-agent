@echo off
echo [DEPRECATED] Use scripts\magic-agent.bat
call "%~dp0..\scripts\magic-agent.bat" build-deck --commander-name "Ezuri, Claw of Progress" --library-csv ".\magic_agent\archidekt-collection-export-2025-12-22_synergy.csv" --export-archidekt ".\magic_agent\deck_ezuri_archidekt.csv" %*
exit /b %ERRORLEVEL%
