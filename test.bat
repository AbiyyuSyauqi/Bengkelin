@echo off
cd /d "%~dp0"
set BENGKELIN_GUI_TEST=1
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m unittest discover -v
) else (
    python -m unittest discover -v
)
pause
