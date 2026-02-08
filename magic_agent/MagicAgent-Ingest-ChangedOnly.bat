@echo off
setlocal
pushd "%~dp0.."
	echo [DEPRECATED] This launcher moved to scripts/magic-agent.bat
	call "%~dp0..\scripts\magic-agent.bat" do-ingest --changed-only %*
	exit /b %ERRORLEVEL%
popd
endlocal
