"""Automatic modes: the whole panel changes with what you're doing.

A mode decides which widgets show, which page of buttons opens, light/dark look and dimming. Each has triggers;
the first that matches wins, in this order: On Air → app in front → away (presence) → time of day → default.
You can also pick a mode by hand on the tablet; that choice lasts until the next automatic change or 2 hours.
"""
import copy
import time

PRESETS = [
    {"id": "work", "name": {"es": "Trabajo", "en": "Work"}, "icon": "💼", "on": True,
     "widgets": ["clock", "calendar", "media", "system", "control", "pomodoro"], "page": None, "look": "", "dim": 0,
     "when": {"days": [0, 1, 2, 3, 4], "from": "08:00", "to": "18:00", "apps": [], "onair": False, "away": False}},
    {"id": "meeting", "name": {"es": "Reunión", "en": "Meeting"}, "icon": "🎙️", "on": True,
     "widgets": ["calendar", "control", "media", "clock"], "page": None, "look": "", "dim": 0,
     "when": {"days": [], "from": "", "to": "", "apps": [], "onair": True, "away": False}},
    {"id": "home", "name": {"es": "Casa", "en": "Home"}, "icon": "🏠", "on": True,
     "widgets": ["clock", "weather", "media", "home", "calendar"], "page": None, "look": "", "dim": 0,
     "when": {"days": [5, 6], "from": "08:00", "to": "22:00", "apps": [], "onair": False, "away": False}},
    {"id": "night", "name": {"es": "Noche", "en": "Night"}, "icon": "🌙", "on": True,
     "widgets": ["clock", "weather"], "page": None, "look": "dark", "dim": 0.55,
     "when": {"days": [], "from": "22:00", "to": "06:30", "apps": [], "onair": False, "away": False}},
]
DEFAULT_MODES = {"on": False, "items": PRESETS}
MANUAL_TTL = 2 * 3600


def _min(hhmm):
    try:
        h, m = str(hhmm).split(":")
        return int(h) * 60 + int(m)
    except ValueError:
        return None


def in_time(when, lt):
    days = when.get("days") or []
    a, b = _min(when.get("from")), _min(when.get("to"))
    if a is None or b is None:
        return False
    now = lt.tm_hour * 60 + lt.tm_min
    wd = lt.tm_wday
    if a <= b:
        return (not days or wd in days) and a <= now < b
    # crosses midnight: the part after midnight belongs to the day it started
    if now >= a:
        return not days or wd in days
    if now < b:
        return not days or (wd - 1) % 7 in days
    return False


def normalize(raw):
    d = copy.deepcopy(DEFAULT_MODES)
    if isinstance(raw, dict):
        d["on"] = bool(raw.get("on", False))
        if isinstance(raw.get("items"), list) and raw["items"]:
            items = []
            for m in raw["items"][:12]:
                if not isinstance(m, dict) or not m.get("id"):
                    continue
                w = dict(PRESETS[0]["when"], **(m.get("when") or {}))
                items.append({"id": str(m["id"])[:30], "name": m.get("name") or m["id"], "icon": str(m.get("icon") or "✨")[:8],
                              "on": bool(m.get("on", True)),
                              "widgets": [str(x) for x in m["widgets"]] if isinstance(m.get("widgets"), list) else None,
                              "page": m["page"] if isinstance(m.get("page"), int) else None,
                              "look": m.get("look") if m.get("look") in ("", "dark", "light") else "",
                              "dim": max(0.0, min(0.85, float(m.get("dim") or 0))),
                              "when": {"days": [int(x) for x in w.get("days") or [] if str(x).isdigit() and 0 <= int(x) <= 6],
                                       "from": str(w.get("from") or ""), "to": str(w.get("to") or ""),
                                       "apps": [str(a).lower()[:40] for a in w.get("apps") or []][:20],
                                       "onair": bool(w.get("onair")), "away": bool(w.get("away"))}})
            d["items"] = items
    return d


class Modes:
    def __init__(self, cfg, onair=None, desktop=None, presence=lambda: None, clock=time.time):
        self.cfg, self.onair, self.desktop, self.presence, self.clock = cfg, onair, desktop, presence, clock
        self.manual, self.manual_at, self.last_auto = None, 0.0, None

    def _items(self):
        return [m for m in self.cfg.get()["modes"]["items"] if m.get("on")]

    def auto(self):
        """The mode the triggers pick right now (or None)."""
        items = self._items()
        onair = bool(self.onair and self.onair.public().get("active"))
        app = ((self.desktop.active_app if self.desktop else "") or "").lower().replace(".exe", "")
        pres = self.presence() or {}
        away = pres.get("present") is False
        for m in items:
            if m["when"].get("onair") and onair:
                return m
        for m in items:
            apps = m["when"].get("apps") or []
            if app and any(a == app or (len(a) > 3 and a in app) for a in apps):
                return m
        for m in items:
            if m["when"].get("away") and away:
                return m
        lt = time.localtime(self.clock())
        for m in items:
            if in_time(m["when"], lt):
                return m
        return None

    def set_manual(self, mid):
        if mid in (None, "", "auto"):
            self.manual = None
            return None
        if not any(m["id"] == mid for m in self._items()):
            raise ValueError("Modo desconocido / unknown mode")
        self.manual, self.manual_at = mid, self.clock()
        return mid

    def current(self):
        if not self.cfg.get()["modes"]["on"]:
            return None
        a = self.auto()
        aid = a["id"] if a else None
        if aid != self.last_auto:                       # an automatic change ends a manual choice
            self.last_auto = aid
            self.manual = None
        if self.manual and self.clock() - self.manual_at < MANUAL_TTL:
            m = next((x for x in self._items() if x["id"] == self.manual), None)
            if m:
                return dict(m, manual=True)
        return dict(a, manual=False) if a else None

    def public(self, lang="es"):
        cur = self.current()
        if not self.cfg.get()["modes"]["on"]:
            return None

        def name(m):
            n = m.get("name")
            return n.get(lang) or n.get("en") or m["id"] if isinstance(n, dict) else str(n)
        return {"current": None if not cur else {"id": cur["id"], "name": name(cur), "icon": cur["icon"], "widgets": cur["widgets"],
                                                 "page": cur["page"], "look": cur["look"], "dim": cur["dim"], "manual": cur["manual"]},
                "list": [{"id": m["id"], "name": name(m), "icon": m["icon"]} for m in self._items()]}
