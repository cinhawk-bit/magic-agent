@echo off
setlocal ENABLEDELAYEDEXPANSION
REM Central wrapper to run unified CLI via python -m magic_agent

set REPO=%~dp0..
set PY="%REPO%\.venv\Scripts\python.exe"
if exist %PY% (
  set RUNPY=%PY%
) else (
  set RUNPY=python
)

pushd "%REPO%" >nul 2>&1
%RUNPY% -m magic_agent %*
set EXITCODE=%ERRORLEVEL%
popd >nul 2>&1
exit /b %EXITCODE%
