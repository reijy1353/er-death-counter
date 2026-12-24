@echo off
cd /d "%~dp0..\.."
chcp 65001 >nul
".venv\Scripts\python.exe" tools\the-all-knowing\record_fight.py
pause
