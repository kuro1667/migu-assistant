@echo off
rem Migu Assistant (normal use, auto-elevates to administrator)
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
python "%~dp0radar.py" %*
if errorlevel 1 pause
