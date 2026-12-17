"""Routines: run several steps automatically at a time of day, when an app comes to the front,
when a meeting starts/ends ("On Air"), when PadDesk starts, or by hand from the panel.

config.json → "routines": [{
    "id": "start-day", "name": "Inicio de jornada", "icon": "☀️", "on": true,
    "trigger": {"type": "time", "at": "08:30", "days": [1,2,3,4,5]}   # 1 = Monday … 7 = Sunday
             | {"type": "app", "app": "obs64"}
             | {"type": "onair", "value": true}                       # true = meeting starts, false = ends
             | {"type": "startup"} | {"type": "manual"},
    "page": 0,                                                        # optional: panel jumps to this page
    "steps": [ ...same steps as a macro... ]
}]
"""
import threading
import time

from .log import log

TRIGGERS = ("time", "app", "onair", "startup", "manual")


class Routines:
    def __init__(self, cfg, live, desktop=None, onair=None, start=True):
        self.cfg, self.live, self.desktop = cfg, live, desktop
        self.last_app = None
        self.fired = {}                 # id -> "YYYY-MM-DD HH:MM" for time triggers
        self.running = set()
        if onair is not None:
            onair.listeners.append(self._on_air)
        if start:
            threading.Thread(target=self._run, daemon=True, name="routines").start()

    def items(self):
        from . import pro
        on = [r for r in self.cfg.get().get("routines") or [] if r.get("on", True)]
        return on if pro.active() else on[:pro.FREE_ROUTINES]

    def find(self, rid):
        for r in self.cfg.get().get("routines") or []:
            if r.get("id") == rid:
                return r
        raise RuntimeError("Rutina no encontrada / routine not found: %s" % rid)

    # ---------------------------------------------------------- running
    def run(self, rid, why="manual", wait=False):
        r = self.find(rid)
        if rid in self.running:
            return {"ok": False, "error": "ya está corriendo / already running"}
        t = threading.Thread(target=self._exec, args=(r, why), daemon=True, name="routine")
        t.start()
        if wait:
            t.join(60)
        return {"async": True}

    def _exec(self, r, why):
        from .actions import run_action
        rid = r.get("id")
        self.running.add(rid)
        aid = self.live.add("routine", r.get("name", "Rutina"), "…", icon=r.get("icon") or "⚡", busy=True, ttl=60)
        try:
            if isinstance(r.get("page"), int) and r["page"] >= 0:
                self.live.goto_page(r["page"])
            steps = r.get("steps") or []
            for i, s in enumerate(steps):
                self.live.update(aid, sub="%d/%d" % (i + 1, len(steps)))
                run_action(s)
            self.live.update(aid, busy=False, sub="✓", ttl=5)
            log.info("[routine] %s (%s)", r.get("name"), why)
        except Exception as e:
            log.warning("[routine] %s: %s", r.get("name"), e)
            self.live.update(aid, busy=False, kind="error", sub="⚠️ " + str(e)[:120], ttl=15)
        finally:
            self.running.discard(rid)

    # ---------------------------------------------------------- triggers
    def check_time(self, now=None):
        now = now or time.localtime()
        hm = time.strftime("%H:%M", now)
        stamp = time.strftime("%Y-%m-%d ", now) + hm
        for r in self.items():
            tr = r.get("trigger") or {}
            if tr.get("type") != "time" or tr.get("at") != hm:
                continue
            days = tr.get("days") or [1, 2, 3, 4, 5, 6, 7]
            if now.tm_wday + 1 not in days or self.fired.get(r["id"]) == stamp:
                continue
            self.fired[r["id"]] = stamp
            self.run(r["id"], "time")

    def check_app(self, key):
        if key == self.last_app:
            return
        self.last_app = key
        for r in self.items():
            tr = r.get("trigger") or {}
            app = str(tr.get("app", "")).lower()
            if tr.get("type") == "app" and app and key and (app == key or app in key):
                self.run(r["id"], "app")

    def _on_air(self, active):
        for r in self.items():
            tr = r.get("trigger") or {}
            if tr.get("type") == "onair" and bool(tr.get("value", True)) == bool(active):
                self.run(r["id"], "onair")

    def _run(self):
        time.sleep(5)
        for r in self.items():
            if (r.get("trigger") or {}).get("type") == "startup":
                self.run(r["id"], "startup")
        while True:
            try:
                self.check_time()
                if self.desktop is not None:
                    self.check_app((self.desktop.active_app or "").lower().replace(".exe", ""))
            except Exception as e:
                log.debug("[routines] %s", e)
            time.sleep(2)

    def public(self):
        return [{"id": r["id"], "name": r.get("name", ""), "icon": r.get("icon", "⚡")}
                for r in self.items() if (r.get("trigger") or {}).get("type") == "manual"]
