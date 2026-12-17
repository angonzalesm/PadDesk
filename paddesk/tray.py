"""System tray icon (next to the Windows clock)."""
import os
import webbrowser

from . import autostart
from .log import log
from .config import system_language
from .paths import ASSETS_DIR


def run_tray(editor_url, on_quit):
    import pystray
    from PIL import Image

    image = Image.open(os.path.join(ASSETS_DIR, "tray.png"))
    es = system_language() == "es"
    T = (lambda a, b: a if es else b)

    def open_editor(icon, item):
        webbrowser.open(editor_url)

    def open_qr(icon, item):
        webbrowser.open(editor_url + "#conexion")

    def toggle_autostart(icon, item):
        try:
            autostart.set_on(not autostart.is_on())
        except Exception as e:
            log.warning("[inicio automático] %s", e)

    def quit_app(icon, item):
        icon.stop()
        on_quit()

    menu = pystray.Menu(
        pystray.MenuItem(T("Abrir editor", "Open editor"), open_editor, default=True),
        pystray.MenuItem(T("Conectar tablet (QR)", "Connect tablet (QR)"), open_qr),
        pystray.MenuItem(T("Iniciar con Windows", "Start with Windows"), toggle_autostart,
                         checked=lambda item: autostart.is_on(), visible=autostart.supported()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(T("Salir", "Quit"), quit_app),
    )
    pystray.Icon("PadDesk", image, "PadDesk", menu).run()
