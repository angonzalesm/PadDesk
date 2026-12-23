"""System tray icon (next to the Windows clock)."""
import os
import webbrowser

from . import autostart
from .log import log
from .config import system_language
from .paths import ASSETS_DIR


def run_tray(editor_url, on_quit, updater=None):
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

    def has_update(item=None):
        return bool(updater and updater.available() and updater.can_install())

    def update_text(item):
        v = (updater.latest or {}).get("version", "") if updater else ""
        return T("⬆️ Actualizar a %s", "⬆️ Update to %s") % v

    def do_update(icon, item):
        def go():
            try:
                updater.install()
                if not getattr(__import__("sys"), "frozen", False):
                    from .updates import restart_later
                    restart_later()
            except Exception as e:
                log.warning("[update] %s", e)
                try:
                    icon.notify(str(e), "PadDesk")
                except Exception:
                    pass
        import threading
        threading.Thread(target=go, daemon=True).start()

    def quit_app(icon, item):
        icon.stop()
        on_quit()

    menu = pystray.Menu(
        pystray.MenuItem(update_text, do_update, visible=lambda item: has_update()),
        pystray.MenuItem(T("Abrir editor", "Open editor"), open_editor, default=True),
        pystray.MenuItem(T("Conectar tablet (QR)", "Connect tablet (QR)"), open_qr),
        pystray.MenuItem(T("Iniciar con Windows", "Start with Windows"), toggle_autostart,
                         checked=lambda item: autostart.is_on(), visible=autostart.supported()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(T("Salir", "Quit"), quit_app),
    )
    icon = pystray.Icon("PadDesk", image, "PadDesk", menu)
    if updater:
        told = set()

        def changed():
            icon.update_menu()
            v = (updater.latest or {}).get("version")
            if has_update() and v not in told:          # one balloon per new version
                told.add(v)
                try:
                    icon.notify(T("Hay una versión nueva de PadDesk (%s). Clic derecho en el ícono → Actualizar.",
                                  "A new PadDesk is out (%s). Right-click the icon → Update.") % updater.latest["version"], "PadDesk")
                except Exception:
                    pass
        updater.on_change = changed
    icon.run()
