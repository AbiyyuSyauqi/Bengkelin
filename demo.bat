@echo off
setlocal
cd /d "%~dp0"
title Bengkelin - Mode Demo
echo.
echo  BENGKELIN - MODE DEMO
echo  Mode demo menggunakan data contoh pada database terpisah.
echo  Database utama Bengkelin tidak digunakan.
echo.
call "%~dp0run.bat" --sample --demo-clock
set "demo_exit_code=%errorlevel%"
endlocal & exit /b %demo_exit_code%
