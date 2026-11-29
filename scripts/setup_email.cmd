@echo off
cd /d "%~dp0.."
".venv\Scripts\python.exe" scripts\setup_email.py
pause
