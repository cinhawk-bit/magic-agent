@echo off
echo [DEPRECATED] Use scripts\gen_tree.py to generate docs\system-tree.md
python "%~dp0..\scripts\gen_tree.py"
exit /b %ERRORLEVEL%
