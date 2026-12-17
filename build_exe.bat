@echo off
chcp 65001 >nul
title Build PadDesk.exe
cd /d "%~dp0"
echo  Building PadDesk.exe (1-3 minutes) / Creando PadDesk.exe (1-3 minutos)...
python -m pip install --user --upgrade pyinstaller -r requirements.txt || goto :err
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PadDesk ^
  --icon assets\icon.ico ^
  --add-data "web;web" --add-data "assets;assets" --add-data "packs;packs" --add-data "themes;themes" --add-data "community;community" --add-data "plugins;plugins" --add-data "config.default.json;." ^
  --collect-all winrt --collect-all pycaw --collect-all zeroconf --hidden-import win32timezone --hidden-import pystray._win32 --hidden-import sqlite3 --collect-all mss ^
  PadDesk.py || goto :err
copy /y dist\PadDesk.exe . >nul
echo.
echo  Done / Listo: PadDesk.exe
pause
exit /b 0
:err
echo.
echo  Build failed / Algo fallo. Copy the message above / Copia el mensaje de arriba.
pause
exit /b 1
