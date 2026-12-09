@echo off
rem Migu Assistant (no elevation, for debugging)
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
python "%~dp0radar.py" --no-elevate %*
pause
