@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m glide
if errorlevel 1 pause
