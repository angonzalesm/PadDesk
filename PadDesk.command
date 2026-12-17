#!/bin/bash
# PadDesk for macOS — double-click to start (first time: right click → Open).
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 not found / No encuentro Python 3."
  echo "Install it from https://www.python.org/downloads/macos/ and run this again."
  read -n 1 -s -r -p "Press any key / Pulsa una tecla"; exit 1
fi
if [ ! -f .deps_v38 ]; then
  echo "Installing components, first run only / Instalando componentes, solo la primera vez..."
  python3 -m pip install --user --upgrade -r requirements.txt || { echo "Install failed / Falló la instalación"; read -n 1 -s -r; exit 1; }
  echo ok > .deps_v38
fi
if ! command -v SwitchAudioSource >/dev/null 2>&1; then
  echo "Tip: 'brew install switchaudio-osx brightness' enables audio output switching and brightness."
fi
echo "PadDesk is starting — look for it in the menu bar. / PadDesk se está abriendo — búscalo en la barra de menús."
nohup python3 PadDesk.py >/dev/null 2>&1 &
sleep 2
