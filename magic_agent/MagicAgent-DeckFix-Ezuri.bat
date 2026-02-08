@echo off
echo [DEPRECATED] Use scripts\magic-agent.bat
call "%~dp0..\scripts\magic-agent.bat" deck-fix --commander-name "Ezuri, Claw of Progress" --deck-csv ".\magic_agent\deck_ezuri_archidekt.csv" --export-moxfield ".\magic_agent\deck_ezuri_fixed_mox.txt" --export-archidekt ".\magic_agent\deck_ezuri_fixed_arch.csv" %*
exit /b %ERRORLEVEL%
