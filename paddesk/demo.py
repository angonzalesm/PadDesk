"""Demo mode (`PadDesk.py --demo`): simulated music, agenda, weather, audio and Power BI.

Runs on any OS, sends no keystrokes. Useful for screenshots, trying PadDesk out
and developing the UI without Windows.
"""
import base64
import io
import threading
import time
from datetime import datetime, timedelta

from .config import system_language
from .log import log

ES = system_language() == "es"
L = (lambda es, en: es if ES else en)


def _art():
    try:
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (300, 300))
        d = ImageDraw.Draw(im)
        for i in range(300):
            d.line([(0, i), (300, i)], fill=(200 - i // 3, 60 + i // 4, 150 + i // 4))
        d.ellipse([90, 90, 210, 210], fill=(250, 200, 90))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=80)
        return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
    except Exception:
        return None


class DemoMedia:
    available, reason = True, ""

    def __init__(self):
        self.art = _art()
        self.artv = "demo1" if self.art else None
        self._t0 = time.time() - 95
        self.playing = True

    @property
    def state(self):
        pos = (time.time() - self._t0) % 353 if self.playing else 95
        return {"title": "Lose Yourself to Dance", "artist": "Daft Punk", "album": "Random Access Memories",
                "app": "Spotify", "playing": self.playing, "paused": not self.playing, "pos": round(pos, 1),
                "dur": 353, "artv": self.artv, "ts": time.time()}


class DemoWeather:
    error = None

    def __init__(self, cfg):
        self.cfg = cfg

    @property
    def data(self):
        today = datetime.now().date()
        days = [("🌦️", 19, 6), ("🌧️", 17, 7), ("⛅", 20, 5), ("☀️", 21, 4)]
        return {"city": self.cfg.widget("weather").get("city", "Huancayo"), "temp": 17, "feels": 16,
                "humidity": 58, "wind": 11, "icon": "⛅", "desc": "Parcialmente nublado", "descEn": "Partly cloudy", "ts": int(time.time()),
                "daily": [{"date": str(today + timedelta(days=i)), "icon": d[0], "max": d[1], "min": d[2], "pop": 40}
                          for i, d in enumerate(days)]}

    def refresh(self, w):
        pass


class DemoCalendar:
    error = None
    rev = 1

    def __init__(self):
        base = datetime.now().replace(minute=0, second=0, microsecond=0)
        ts = lambda h, m=0: int((base + timedelta(hours=h, minutes=m)).timestamp())  # noqa: E731
        self.events = [
            {"id": 0, "title": L("Daily del equipo", "Team stand-up"), "start": ts(0, -10), "end": ts(0, 25), "allDay": False,
             "location": "Microsoft Teams", "join": True},
            {"id": 1, "title": L("Revisión del modelo semántico", "Semantic model review"), "start": ts(1, 30), "end": ts(2, 30), "allDay": False,
             "location": L("Sala virtual", "Virtual room"), "join": True},
            {"id": 2, "title": L("Entrega del dashboard", "Dashboard delivery"), "start": ts(3), "end": ts(4), "allDay": False,
             "location": "", "join": False},
            {"id": 3, "title": L("Status semanal", "Weekly status"), "start": ts(24), "end": ts(25), "allDay": False,
             "location": "Teams", "join": True},
        ]

    def link(self, i):
        return None

    def refresh_now(self, timeout=0):
        pass


class DemoAudio:
    available, reason = True, ""

    def __init__(self):
        self.state = {"master": 0.62, "masterMuted": False, "mic": 0.8, "micMuted": False,
                      "apps": [{"id": "Spotify", "name": "Spotify", "vol": 0.7, "muted": False},
                               {"id": "Teams", "name": "Teams", "vol": 1.0, "muted": False},
                               {"id": "Chrome", "name": "Chrome", "vol": 0.45, "muted": False}],
                      "outputs": [{"id": "spk", "name": L("Parlantes", "Speakers"), "default": True},
                                  {"id": "hp", "name": "AirPods Pro", "default": False},
                                  {"id": "hdmi", "name": "LG HDR 4K (HDMI)", "default": False}]}

    def set_output(self, dev_id):
        for o in self.state["outputs"]:
            o["default"] = o["id"] == dev_id
        return dev_id

    def next_output(self, only=None):
        outs = self.state["outputs"]
        i = next(k for k, o in enumerate(outs) if o["default"])
        self.set_output(outs[(i + 1) % len(outs)]["id"])
        return outs[(i + 1) % len(outs)]["name"]

    def _app(self, t):
        for a in self.state["apps"]:
            if a["id"] == t:
                return a
        raise RuntimeError("app not found")

    def toggle_mic(self):
        self.state["micMuted"] = not self.state["micMuted"]
        return self.state["micMuted"]

    def toggle_output(self):
        self.state["masterMuted"] = not self.state["masterMuted"]
        return self.state["masterMuted"]

    def set_volume(self, target, value):
        value = max(0.0, min(1.0, float(value)))
        if target in ("master", "mic"):
            self.state[target] = value
        else:
            self._app(target)["vol"] = value
        return value

    def set_mute(self, target, muted):
        key = {"master": "masterMuted", "mic": "micMuted"}.get(target)
        if key:
            self.state[key] = (not self.state[key]) if muted is None else bool(muted)
            return self.state[key]
        a = self._app(target)
        a["muted"] = (not a["muted"]) if muted is None else bool(muted)
        return a["muted"]


class DemoPBI:
    error = None
    login = {"status": "ok", "user": "demo@contoso.com"}

    def __init__(self):
        now = time.time()
        self.items = [
            {"name": L("Ventas y Margen", "Sales & Margin"), "workspace": L("Comercial", "Sales"), "status": "Completed", "start": int(now - 7400),
             "end": int(now - 7200), "error": None},
            {"name": L("Operaciones Mina", "Mine Operations"), "workspace": L("Operaciones", "Operations"), "status": "Failed", "start": int(now - 3700),
             "end": int(now - 3600), "error": L("Credenciales de la fuente vencidas", "Data source credentials expired")},
            {"name": L("Finanzas", "Finance"), "workspace": L("Finanzas", "Finance"), "status": "Completed", "start": int(now - 900),
             "end": int(now - 600), "error": None},
        ]

    def trigger_refresh(self, idx):
        it = self.items[idx]
        it.update(status="Unknown", start=int(time.time()), error=None)

        def done():
            it.update(status="Completed", end=int(time.time()))
        threading.Timer(12, done).start()

    def workspaces(self):
        return [{"id": "me", "name": "Mi área de trabajo / My workspace"}, {"id": "w1", "name": "Comercial"}]

    def datasets(self, ws):
        return [{"id": "d1", "name": "Ventas y Margen", "refreshable": True}]

    def start_device_login(self):
        return {"status": "pending", "code": "DEMO-1234", "url": "https://microsoft.com/devicelogin",
                "expires": int(time.time() + 900)}

    def logout(self):
        pass

    def refresh_now(self):
        pass

    def token(self):
        return "demo"


def _fake_screen():
    try:
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (900, 506), (30, 60, 120))
        d = ImageDraw.Draw(im)
        for i in range(506):
            d.line([(0, i), (900, i)], fill=(40 + i // 8, 70 + i // 10, 140 + i // 12))
        d.rectangle([80, 50, 620, 400], fill=(245, 246, 250))
        d.rectangle([80, 50, 620, 80], fill=(91, 95, 199))
        for k, h in enumerate((120, 200, 160, 260, 220)):
            d.rectangle([120 + k * 90, 360 - h, 170 + k * 90, 360], fill=(79, 140, 255))
        d.rectangle([660, 120, 860, 400], fill=(28, 30, 38))
        d.rectangle([0, 476, 900, 506], fill=(20, 22, 30))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=70)
        return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
    except Exception:
        return None


class DemoDesktop:
    def __init__(self):
        self.active_app, self.active_pretty = "ms-teams", "Teams"
        self.recent_apps = ["ms-teams", "excel", "chrome", "spotify", "code"]
        self.windows = [{"id": "1", "app": "Teams", "proc": "ms-teams", "title": L("Daily del equipo", "Team stand-up")},
                        {"id": "2", "app": "Excel", "proc": "excel", "title": L("Presupuesto 2027.xlsx", "Budget 2027.xlsx")},
                        {"id": "3", "app": "Chrome", "proc": "chrome", "title": "GitHub · PadDesk"},
                        {"id": "4", "app": "Spotify", "proc": "spotify", "title": "Daft Punk"},
                        {"id": "5", "app": "VS Code", "proc": "code", "title": "panel.html — PadDesk"}]
        self.clip_history = [L("Reunión movida a las 4 pm", "Meeting moved to 4 pm"), "https://github.com/",
                             L("Gracias por el avance 🙌", "Thanks for the update 🙌")]
        self.clip_text, self.clip_rev = self.clip_history[0], 1
        self.shot, self.shot_rev = _fake_screen(), 1
        self.brightness, self.dnd = 70, False

    def list_windows(self):
        return self.windows

    def focus_window(self, wid):
        w = next(x for x in self.windows if x["id"] == str(wid))
        self.active_app, self.active_pretty = w["proc"], w["app"]
        return True

    def focus_app(self, app):
        return True

    def get_clipboard(self):
        return self.clip_text

    def set_clipboard(self, text):
        self.clip_history = ([text] + [h for h in self.clip_history if h != text])[:8]
        self.clip_text = text
        self.clip_rev += 1
        return True

    def change_brightness(self, value=None, delta=None):
        self.brightness = max(0, min(100, int(value if value is not None else self.brightness + int(delta or 10))))
        return self.brightness

    def toggle_dnd(self):
        self.dnd = not self.dnd
        return self.dnd


class DemoFx:
    error = None
    data = {"items": [{"pair": "USD/PEN", "from": "USD", "to": "PEN", "rate": 3.7412, "updated": int(time.time()) - 5000},
                      {"pair": "EUR/PEN", "from": "EUR", "to": "PEN", "rate": 4.0573, "updated": int(time.time()) - 5000}],
            "ts": int(time.time())}

    def refresh(self, w):
        pass


class DemoReminders:
    error = None

    def __init__(self):
        now = int(time.time())
        self.items = [{"id": "r1", "title": L("Enviar informe semanal", "Send weekly report"), "due": now + 3600, "list": L("Trabajo", "Work")},
                      {"id": "r2", "title": L("Comprar café", "Buy coffee"), "due": None, "list": L("Casa", "Home")},
                      {"id": "r3", "title": L("Llamar al dentista", "Call the dentist"), "due": now + 86400, "list": L("Personal", "Personal")}]

    def complete(self, rid):
        self.items = [r for r in self.items if r["id"] != rid]
        return True


class DemoOnAir:
    def __init__(self):
        self.active, self.since, self.app, self.source, self.manual = False, 0, "", "", None
        self.listeners = []

    def set_manual(self, value):
        self.manual = value
        active = bool(value) if value is not None else False
        if active != self.active:
            self.active, self.since = active, time.time() - 754
            self.app, self.source = ("Teams", "mic") if active else ("", "")
            for cb in self.listeners:
                cb(active)

    def public(self):
        return {"active": self.active, "since": self.since, "app": self.app, "source": self.source,
                "manual": self.manual, "sign": "", "full": True}


class DemoUsage:
    def public(self):
        top = [("excel", "Excel", 8820), ("ms-teams", "Teams", 6240), ("chrome", "Chrome", 4380),
               ("code", "VS Code", 2700), ("pbidesktop", "Power BI", 1980), ("spotify", "Spotify", 600)]
        week = []
        for i, v in enumerate((26100, 28800, 22300, 30600, 25200, 9000, 24720)):
            week.append({"day": time.strftime("%Y-%m-%d", time.localtime(time.time() - (6 - i) * 86400)), "total": v})
        return {"total": sum(t[2] for t in top), "top": [{"key": k, "name": n, "secs": v} for k, n, v in top],
                "week": week, "avg": 23667}

    def reset(self):
        pass


class DemoInput:
    def __getattr__(self, name):
        return lambda *a, **k: log.debug("[demo] input %s %s", name, a)


def _fake_window(target):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1200, 760), (248, 249, 252))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1200, 44], fill=(33, 115, 70))
    d.text((18, 14), "Presupuesto 2027.xlsx - Excel", fill=(255, 255, 255))
    for r in range(1, 18):
        y = 70 + r * 36
        d.line([(0, y), (1200, y)], fill=(225, 228, 234))
    for c in range(0, 1200, 150):
        d.line([(c, 70), (c, 760)], fill=(225, 228, 234))
    t = time.time()
    for k in range(6):
        h = 120 + int(80 * abs(((t / 3 + k) % 2) - 1))
        d.rectangle([760 + k * 70, 600 - h, 800 + k * 70, 600], fill=(79, 140, 255))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=60)
    return b.getvalue()


class DemoNotifications:
    error, count = None, 0

    def __init__(self, app):
        self.app = app

        def loop():
            msgs = [("Teams", "💬", L("María López", "Maria Lopez"), L("¿Revisamos el dashboard a las 4?", "Can we review the dashboard at 4?")),
                    ("Outlook", "✉️", L("Gerencia", "Management"), L("Aprobado el presupuesto 2027", "2027 budget approved"))]
            i = 0
            while True:
                time.sleep(45)
                if app.cfg.get().get("notifications", {}).get("on"):
                    a, ic, t, b = msgs[i % 2]
                    app.live.add("notif", a + " · " + t, b, icon=ic, ttl=12, text=b, app=a)
                    self.count += 1
                    i += 1
        threading.Thread(target=loop, daemon=True).start()


def _fake_desktop(mid, max_w=1280, quality=55):
    """A believable second desktop for the demo: a document with a chart; the clock changes each minute."""
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1280, 960
    im = Image.new("RGB", (W, H), (30, 58, 95))
    d = ImageDraw.Draw(im)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=(25 + y // 40, 50 + y // 30, 90 + y // 20))
    try:
        f = ImageFont.truetype("DejaVuSans.ttf", 22)
        fb = ImageFont.truetype("DejaVuSans-Bold.ttf", 30)
    except Exception:
        f = fb = ImageFont.load_default()
    d.rectangle([90, 80, 1190, 860], fill=(250, 251, 253), outline=(200, 205, 215))
    d.rectangle([90, 80, 1190, 124], fill=(33, 115, 70))
    d.text((110, 90), L("Informe de ventas Q4 - Excel", "Q4 sales report - Excel"), font=f, fill=(255, 255, 255))
    d.text((130, 160), L("Ventas por mes (miles USD)", "Sales by month (thousand USD)"), font=fb, fill=(20, 25, 35))
    vals = [42, 55, 48, 63, 71, 66, 80, 77, 92]
    for i, v in enumerate(vals):
        x = 150 + i * 110
        d.rectangle([x, 760 - v * 6, x + 70, 760], fill=(79, 140, 255) if i < len(vals) - 1 else (48, 209, 88))
        d.text((x + 10, 770), L("EFMAMJJAS", "JFMAMJJAS")[i], font=f, fill=(90, 98, 115))
    d.rectangle([0, H - 48, W, H], fill=(20, 22, 30))
    d.text((W - 110, H - 36), time.strftime("%H:%M"), font=f, fill=(230, 233, 240))
    scale = min(1.0, float(max_w) / W)
    if scale < 1:
        im = im.resize((int(W * scale), int(H * scale)))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=int(quality))
    return b.getvalue()


def install(app):
    """Replace the real watchers with simulated ones."""
    from . import actions
    app.media = DemoMedia()
    app.weather = DemoWeather(app.cfg)
    app.calendar = DemoCalendar()
    app.audio = DemoAudio()
    app.pbi = DemoPBI()
    app.desktop = DemoDesktop()
    app.fx = DemoFx()
    app.reminders = DemoReminders()
    app.onair = DemoOnAir()
    app.usage = DemoUsage()
    app.input = DemoInput()
    app.capture = _fake_window
    app.mirror_targets = lambda: [dict(w) for w in app.desktop.windows[:4]]
    app.monitors = lambda: [{"id": 0, "name": "DISPLAY1", "x": 0, "y": 0, "w": 2560, "h": 1440, "primary": True},
                            {"id": 1, "name": "PadDesk (virtual)", "x": 2560, "y": 0, "w": 2048, "h": 1536, "primary": False}]
    app.capture_monitor = _fake_desktop
    app.notifications = DemoNotifications(app)
    app.stats.gpu_data = {"name": "RTX 3060", "pct": 34, "memUsedGb": 3.1, "memTotalGb": 12, "temp": 58}
    orig = app.stats.sample

    def sample():
        orig()
        app.stats.state["gpu"] = app.stats.gpu_data
    app.stats.sample = sample
    app.stats.sample()

    real = actions.run_action

    def fake_run(a):
        t = (a or {}).get("type")
        if t == "mic_toggle":
            return app.audio.toggle_mic()
        if t == "mute_toggle":
            return app.audio.toggle_output()
        if t == "dnd_toggle":
            return app.desktop.toggle_dnd()
        if t == "output_next":
            return app.audio.next_output()
        if t == "brightness":
            return app.desktop.change_brightness(a.get("value"), a.get("delta"))
        if t == "plugin" and app.plugins:
            return app.plugins.run(a.get("plugin"), a.get("action"), a.get("params") or {})
        if t == "media" and a.get("key") == "play_pause":
            app.media.playing = not app.media.playing
        if t == "onair_toggle":
            app.onair.set_manual(None if app.onair.manual is not None else not app.onair.active)
            return app.onair.active
        if t == "page":
            app.live.goto_page(a["page"])
            return None
        if t == "routine":
            return app.routines.run(a["routine"], "button")
        if t == "ai":
            from .ai import find_prompt, label
            p = find_prompt(app.cfg.get()["ai"], a.get("prompt"))
            aid = app.live.add("ai", label(p, "es" if ES else "en"), L("Pensando…", "Thinking…"), icon=p.get("icon") or "✨", busy=True, ttl=60)

            def done():
                time.sleep(2.2)
                txt = L("• El equipo cerró el presupuesto 2027 con 4% de ahorro.\n• Falta validar los gastos de viaje.\n"
                        "• Próxima revisión: viernes 10:00.",
                        "• The team closed the 2027 budget with 4% savings.\n• Travel expenses still need sign-off.\n"
                        "• Next review: Friday 10:00.")
                app.live.update(aid, busy=False, sub=L("Listo · 2 s", "Done · 2 s"), text=txt, ttl=60)
            threading.Thread(target=done, daemon=True).start()
            return {"async": True, "activity": aid}
        if t == "sequence":
            for s in a.get("steps", []):
                fake_run(s)
            return None
        log.info("[demo] %s (no se ejecuta en modo demo / not executed in demo mode)", t)
        return None
    actions.run_action = fake_run
    from . import server
    server.run_action = fake_run
    app.demo = True
    import os
    import tempfile
    from . import homeassistant, macros
    from .smart import Smart
    app.smart = Smart(app.cfg, path=os.path.join(tempfile.gettempdir(), "paddesk-demo-smart.json"))
    app.home = homeassistant.Home(app.cfg, client_factory=homeassistant.FakeClient)
    app.recorder = macros.FakeRecorder()
    from .battery import BatteryCare
    from .modes import Modes
    app.modes = Modes(app.cfg, app.onair, app.desktop, presence=lambda: getattr(app, "presence_state", None))
    app.battery = BatteryCare(app.cfg, app.home, app.live)
    return real
