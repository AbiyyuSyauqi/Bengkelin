@echo off
setlocal
cd /d "%~dp0"
set "venv_python=.venv\Scripts\python.exe"

if not exist "%venv_python%" goto create_venv
"%venv_python%" -c "import sys; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 goto install

:create_venv
python -c "import sys; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 (
    python -m venv .venv
    if errorlevel 1 goto failed
    goto install
)

py -3 -c "import sys; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 (
    echo Python 3.10 atau lebih baru belum ditemukan.
    goto failed
)
py -3 -m venv .venv
if errorlevel 1 goto failed

:install
"%venv_python%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
"%venv_python%" -c "import customtkinter, moderngl, numpy, win32cred; from PIL import Image, ImageTk"
if errorlevel 1 goto failed
echo Instalasi selesai.
if /i not "%~1"=="--no-pause" pause
exit /b 0

:failed
echo Instalasi gagal. Periksa pesan di atas dan jalankan setup.bat lagi.
if /i not "%~1"=="--no-pause" pause
exit /b 1
