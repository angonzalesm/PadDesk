import os
import sys

FROZEN = getattr(sys, "frozen", False)
IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
PLATFORM = "windows" if IS_WIN else "mac" if IS_MAC else "linux"
# Recursos de solo lectura (web, assets). En el .exe viven dentro del paquete.
RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Datos del usuario (config, log). En el .exe, junto al ejecutable.
DATA_DIR = os.path.dirname(os.path.abspath(sys.executable)) if FROZEN else RES_DIR
if FROZEN and IS_MAC:          # an .app bundle is read-only and replaced on update
    DATA_DIR = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "PadDesk")
    os.makedirs(DATA_DIR, exist_ok=True)

WEB_DIR = os.path.join(RES_DIR, "web")
ASSETS_DIR = os.path.join(RES_DIR, "assets")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
BACKUP_PATH = os.path.join(DATA_DIR, "config.backup.json")
DEFAULT_CONFIG_PATH = os.path.join(RES_DIR, "config.default.json")
LOG_PATH = os.path.join(DATA_DIR, "PadDesk.log")
PACKS_DIR = os.path.join(RES_DIR, "packs")
PLUGINS_DIR = os.path.join(DATA_DIR, "plugins")
WALLPAPER_PATH = os.path.join(DATA_DIR, "wallpaper.jpg")

THEMES_DIR = os.path.join(RES_DIR, "themes")
I18N_DIR = os.path.join(WEB_DIR, "i18n")
