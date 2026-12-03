@echo off
cd /d "%~dp0"

if not exist logs mkdir logs

.venv\Scripts\python.exe main.py %* >> logs\daily.log 2>&1
