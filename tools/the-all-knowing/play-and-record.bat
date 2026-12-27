@echo off
cd /d "%~dp0..\.."
start "" ".venv\Scripts\pythonw.exe" -m er_counter.play
call "%~dp0record.bat"
