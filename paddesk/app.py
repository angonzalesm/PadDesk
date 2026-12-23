"""Entry point: starts metrics, widgets, HTTP server and the tray icon."""
import argparse
import os
import sys
import threading
import time
import urllib.request
import webbrowser

from . import APP_NAME, VERSION, actions, server
from .audio import Audio
from .calendar_src import CalendarWatcher
from .config import Config
from .desktop import Desktop
from .paths import IS_MAC
from .plugins import Plugins
from .services import FxWatcher, RemindersWatcher
from .log import log, setup
from .media import MediaWatcher
from .powerbi import PowerBI
from .stats import Stats
from .weather import WeatherWatcher
from .live import Activities, OnAir, Usage
from .routines import Routines
from .updates import Updater
from .discovery import Discovery
from . import remote
from .voice import Voice


class App:
    demo = False


def _already_running(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/icon.png" % port, timeout=1.5) as r:
            return r.headers.get("Server", "").startswith(APP_NAME)
    except Exception:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser(description="PadDesk - turn an old tablet into a touch panel for your PC")
    ap.add_argument("--no-tray", action="store_true", help="no tray icon (console mode)")
    ap.add_argument("--no-browser", action="store_true", help="don't open the editor on first run")
    ap.add_argument("--demo", action="store_true", help="simulated data, sends no keystrokes (any OS)")
    ap.add_argument("--config", help="path to an alternative config.json")
    args = ap.parse_args(argv)

    setup(console=True)
    app = App()
    app.cfg = Config(args.config) if args.config else Config()
    cfg = app.cfg.get()
    port = cfg["port"]
    editor_url = "http://127.0.0.1:%d/editor" % port

    if _already_running(port):
        log.info("%s is already running; opening the editor.", APP_NAME)
        webbrowser.open(editor_url)
        return

    try:
        srv = server.make_server(port)
    except OSError as e:
        log.error("Could not open port %d: %s", port, e)
        sys.exit(1)
    app.port = port
    app.stats = Stats()
    from . import pro
    pro.init(demo=args.demo)
    app.plugins = Plugins(app.cfg, extra=getattr(pro.module(), "PLUGINS_DIR", None))
    app.live = Activities()
    if args.demo:
        from . import demo
        demo.install(app)
        log.info("DEMO MODE: simulated data, no keystrokes are sent.")
    else:
        app.media = MediaWatcher(app.cfg)
        app.weather = WeatherWatcher(app.cfg)
        app.calendar = CalendarWatcher(app.cfg)
        if IS_MAC:
            from .platform_mac import MacAudio
            app.audio = MacAudio()
        else:
            app.audio = Audio()
        app.pbi = PowerBI(app.cfg)
        app.desktop = Desktop(app.cfg)
        app.fx = FxWatcher(app.cfg)
        app.reminders = RemindersWatcher(app.cfg)
        app.onair = OnAir(app.cfg, app.calendar, detector=pro.module().onair.detect if pro.module() else None)
        app.usage = Usage(app.cfg, app.desktop)
        app.input = remote
        app.capture = remote.capture
        app.mirror_targets = lambda: remote.mirror_targets(app.desktop)
        app.monitors = remote.monitors
        app.capture_monitor = remote.capture_monitor
    app.routines = Routines(app.cfg, app.live, app.desktop, app.onair)
    from .modes import Modes
    if getattr(app, "modes", None) is None:
        app.modes = Modes(app.cfg, app.onair, app.desktop, presence=lambda: getattr(app, "presence_state", None))
    from .smart import Smart
    from . import homeassistant, macros
    if not args.demo:
        app.smart = Smart(app.cfg)
        app.home = homeassistant.Home(app.cfg)
        app.recorder = macros.Recorder()
    app.updater = Updater(app.cfg, app.live, start=False)
    app.plugins.live = app.live
    app.voice = Voice(app)
    if not args.demo:
        app.notifications = (pro.module().notifications.Notifications(app.cfg, app.live) if pro.module()
                             else type("NoNotifications", (), {"error": "PadDesk Pro", "count": 0})())
    actions.APP = app
    actions.AUDIO = app.audio
    actions.DESKTOP = app.desktop
    actions.PLUGINS = app.plugins
    server.APP = app
    threading.Thread(target=srv.serve_forever, daemon=True, name="http").start()
    app.discovery = Discovery(app.cfg, port, server.lan_ips())
    from .battery import BatteryCare
    if getattr(app, "battery", None) is None:
        app.battery = BatteryCare(app.cfg, app.home, app.live).start()
    if cfg["secure"]["on"]:
        from . import secure
        app.https = secure.start(server.make_server, cfg["secure"]["port"], server.lan_ips())
    from .siri import Shortcuts
    app.shortcuts = Shortcuts(app.cfg)
    from .away import Away
    app.away = Away(app.cfg, app.live, factory=server.make_remote_server, ips=server.lan_ips)
    app.away.apply()

    log.info("")
    log.info("  %s %s", APP_NAME, VERSION)
    log.info("  Editor (this PC):  %s", editor_url)
    for ip in server.lan_ips():
        log.info("  Tablet (browser): http://%s:%d", ip, port)
    log.info("  PIN: %s", cfg["pin"])
    log.info("")

    if app.cfg.created and not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(editor_url + "#conexion")).start()

    def quit_all():
        log.info("Closing %s", APP_NAME)
        try:
            app.discovery.close()
            app.away.shutdown()
            if hasattr(app.usage, "save"):
                app.usage.save()
            srv.shutdown()
        finally:
            os._exit(0)

    app.updater.quit = quit_all
    if not args.demo:                       # look for a new version right after start-up, then every 6 h
        threading.Thread(target=app.updater._run, daemon=True, name="updates").start()

    if not args.no_tray:
        try:
            from .tray import run_tray
            run_tray(editor_url, quit_all, updater=app.updater)
            return
        except Exception as e:
            log.info("No tray icon (%s). Console mode; Ctrl+C to quit.", e)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        quit_all()
