@echo off
setlocal
cd /d "%~dp0"
set "venv_python=.venv\Scripts\python.exe"

if not exist "%venv_python%" goto setup
"%venv_python%" -c "import customtkinter, moderngl, numpy, win32cred; from PIL import Image, ImageTk" >nul 2>&1
if not errorlevel 1 goto launch

:setup
echo Menyiapkan dependensi Bengkelin...
call "%~dp0setup.bat" --no-pause
if errorlevel 1 goto failed

:launch
"%venv_python%" main.py %*
if errorlevel 1 goto failed
exit /b 0

:failed
pause
exit /b 1
