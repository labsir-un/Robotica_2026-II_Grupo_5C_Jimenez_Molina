@echo off
setlocal
cd /d "%~dp0"
python hmi_qt.py %*
if errorlevel 1 pause
