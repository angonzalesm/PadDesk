"""Live features shown in the panel's Dynamic Island: activities, "On Air" meeting detection,
Screen Time (per-app usage) and commands pushed to the panel (go to page)."""
import json
import os
import subprocess
import threading
import time

from .log import log
from .paths import DATA_DIR, IS_MAC, IS_WIN

USAGE_PATH = os.path.join(DATA_DIR, "usage.json")


# ------------------------------------------------------------------ activities
class Activities:
    """Short-lived items for the island: an AI request running, a routine that ran, an update available…
    Each one: {id, kind, icon, title, sub, busy, text, ts, until}."""

    def __init__(self):
        self.lock = threading.Lock()
        self.items = {}
        self.seq = 0
        self.cmd = {"seq": 0}            # commands for the panel (e.g. {"seq": 3, "page": 1})

    def add(self, kind, title, sub="", icon="", busy=False, ttl=8, text=None, aid=None, **extra):
        with self.lock:
            self.seq += 1
            aid = aid or "%s%d" % (kind, self.seq)
            self.items[aid] = {"id": aid, "kind": kind, "icon": icon, "title": title, "sub": sub, "busy": busy,
                               "text": text, "ts": time.time(), "until": time.time() + ttl if ttl else 0,
                               "n": self.seq}
            self.items[aid].update(extra)
            return aid

    def get(self, aid):
        with self.lock:
            return dict(self.items[aid]) if aid in self.items else None

    def update(self, aid, ttl=None, **kw):
        with self.lock:
            it = self.items.get(aid)
            if not it:
                return
            it.update(kw)
            self.seq += 1
            it["n"] = self.seq
            if ttl is not None:
                it["until"] = time.time() + ttl if ttl else 0

    def remove(self, aid):
        with self.lock:
            self.items.pop(aid, None)

    def goto_page(self, page):
        with self.lock:
            self.cmd = {"seq": self.cmd["seq"] + 1, "page": int(page)}

    def public(self):
        now = time.time()
        with self.lock:
            for k in [k for k, v in self.items.items() if v["until"] and v["until"] < now]:
                del self.items[k]
            return sorted(self.items.values(), key=lambda x: x["ts"])[-6:]


# ------------------------------------------------------------------ On Air
class OnAir:
    """The tablet's "On Air" sign. Free: turned on and off by hand (island, button, routine).
    PadDesk Pro adds automatic detection of calls (paddesk_pro.onair). A manual toggle always wins."""

    def __init__(self, cfg, calendar=None, detector=None):
        self.cfg = cfg
        self.detector = detector          # PadDesk Pro: paddesk_pro.onair.detect (automatic call detection)
        self.calendar = calendar
        self.active = False
        self.since = 0
        self.app = ""
        self.source = ""
        self.manual = None                # None = automatic, True/False = forced
        self.listeners = []               # callbacks(active) — used by routines
        threading.Thread(target=self._run, daemon=True, name="onair").start()

    def settings(self):
        return self.cfg.get().get("onAir") or {}

    def set_manual(self, value):
        self.manual = None if value is None else bool(value)
        self._apply(*self._detect())

    def _detect(self):
        if self.manual is not None:
            return self.manual, "manual", self.app if self.manual else ""
        if self.detector is None or not self.settings().get("auto", True):
            return False, "", ""
        return self.detector(self)

    def _apply(self, active, source, app):
        changed = active != self.active
        self.active, self.source = active, source
        if active:
            self.app = app or self.app
            if changed:
                self.since = time.time()
        else:
            self.app = ""
        if changed:
            log.info("[onair] %s (%s %s)", "ON" if active else "off", source, app)
            for cb in list(self.listeners):
                try:
                    cb(active)
                except Exception as e:
                    log.warning("[onair] listener: %s", e)

    def _run(self):
        while True:
            try:
                self._apply(*self._detect())
            except Exception as e:
                log.debug("[onair] %s", e)
            time.sleep(2)

    def public(self):
        s = self.settings()
        return {"active": self.active, "since": self.since, "app": self.app, "source": self.source,
                "manual": self.manual, "sign": s.get("sign") or "", "full": s.get("fullscreen", True)}


# ------------------------------------------------------------------ Screen Time
def _idle_seconds():
    if IS_WIN:
        import ctypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        li = LASTINPUTINFO()
        li.cbSize = ctypes.sizeof(li)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li))
        return (ctypes.windll.kernel32.GetTickCount() - li.dwTime) / 1000.0
    if IS_MAC:
        out = subprocess.run(["ioreg", "-c", "IOHIDSystem"], capture_output=True, text=True, timeout=5).stdout
        for line in out.splitlines():
            if "HIDIdleTime" in line:
                return int(line.split("=")[-1].strip()) / 1e9
    return 0.0


class Usage:
    """Seconds per app per day ("Screen Time" for your PC). Only counts while the Screen Time widget
    is on, skips idle time (no keyboard/mouse for 2+ minutes), keeps 30 days in usage.json."""

    IDLE = 120

    def __init__(self, cfg, desktop, path=USAGE_PATH):
        self.cfg, self.desktop, self.path = cfg, desktop, path
        self.lock = threading.Lock()
        self.days = {}
        self.names = {}
        self.idle = 0.0
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            self.days, self.names = d.get("days", {}), d.get("names", {})
        except Exception:
            pass
        threading.Thread(target=self._run, daemon=True, name="usage").start()

    def tick(self, key, name, seconds=1, day=None):
        if not key:
            return
        day = day or time.strftime("%Y-%m-%d")
        with self.lock:
            d = self.days.setdefault(day, {})
            d[key] = d.get(key, 0) + seconds
            self.names[key] = name

    def _run(self):
        n = 0
        while True:
            time.sleep(1)
            n += 1
            try:
                if not self.cfg.widget("usage").get("on"):
                    continue
                if n % 10 == 0:
                    self.idle = _idle_seconds()
                if self.idle >= self.IDLE:
                    continue
                key = (self.desktop.active_app or "").lower().replace(".exe", "")
                from .desktop import SKIP_PROCS
                if key and key not in SKIP_PROCS:
                    self.tick(key, self.desktop.active_pretty or key)
                if n % 60 == 0:
                    self.save()
            except Exception as e:
                log.debug("[usage] %s", e)

    def save(self):
        with self.lock:
            keep = sorted(self.days)[-30:]
            self.days = {k: self.days[k] for k in keep}
            data = {"days": self.days, "names": self.names}
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, self.path)

    def reset(self):
        with self.lock:
            self.days = {}
        self.save()

    def public(self):
        today = time.strftime("%Y-%m-%d")
        with self.lock:
            d = dict(self.days.get(today, {}))
            week = []
            for i in range(6, -1, -1):
                day = time.strftime("%Y-%m-%d", time.localtime(time.time() - i * 86400))
                week.append({"day": day, "total": int(sum(self.days.get(day, {}).values()))})
            names = dict(self.names)
        top = sorted(d.items(), key=lambda kv: -kv[1])[:6]
        avg = [w["total"] for w in week[:-1] if w["total"]]
        return {"total": int(sum(d.values())), "top": [{"key": k, "name": names.get(k, k), "secs": int(v)} for k, v in top],
                "week": week, "avg": int(sum(avg) / len(avg)) if avg else 0}
