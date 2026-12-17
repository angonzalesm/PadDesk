@echo off
chcp 65001 >nul
title PadDesk
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Python not found / No encuentro Python.
  echo  Install Python 3.10+ from https://www.python.org/downloads/
  echo  and tick "Add python.exe to PATH" / y marca "Add python.exe to PATH".
  echo.
  pause
  exit /b 1
)

if not exist ".deps_v38" (
  echo.
  echo  Installing components, first run only / Instalando componentes, solo la primera vez...
  echo.
  python -m pip install --user --upgrade -r requirements.txt
  if errorlevel 1 (
    echo.
    echo  Install failed. Check your internet connection / Fallo la instalacion. Revisa tu internet.
    pause
    exit /b 1
  )
  echo ok> ".deps_v38"
)

rem No console window: PadDesk lives in the tray, next to the clock
start "" pythonw "%~dp0PadDesk.py"
echo.
echo  PadDesk is starting. Look for it next to the Windows clock.
echo  PadDesk se esta abriendo. Buscalo junto al reloj de Windows.
timeout /t 3 >nul
