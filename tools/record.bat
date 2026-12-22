@echo off
cd /d "%~dp0.."
chcp 65001 >nul
".venv\Scripts\python.exe" tools\record_fight.py
pause
