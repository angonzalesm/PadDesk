@echo off
chcp 65001 >nul
title PadDesk (demo)
cd /d "%~dp0"
echo  Demo mode: simulated data, no keystrokes are sent.
echo  Modo demo: datos simulados, no se envian teclas.
python "%~dp0PadDesk.py" --demo --no-tray
pause
