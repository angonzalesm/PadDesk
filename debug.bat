@echo off
chcp 65001 >nul
title PadDesk (debug)
cd /d "%~dp0"
echo  Debug mode: messages and errors show here. Ctrl+C to quit.
echo  Modo diagnostico: aqui ves los mensajes y errores. Ctrl+C para cerrar.
echo.
python "%~dp0PadDesk.py" --no-tray
pause
