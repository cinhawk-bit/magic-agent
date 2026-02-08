@echo off
echo [DEPRECATED] Use scripts\magic-agent.bat
call "%~dp0..\scripts\magic-agent.bat" rules-ingest --path ".\magic_agent\data\comprehensive_rules.txt" --index-name rules %*
exit /b %ERRORLEVEL%
