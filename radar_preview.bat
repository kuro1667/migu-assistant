@echo off
rem Migu Assistant UI preview (dummy data, game not required)
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
python "%~dp0radar.py" --preview %*
pause
