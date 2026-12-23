"""Load, normalize, validate and save config.json (auto-reloads when edited)."""
import copy
import json
import os
import re
import shutil
import threading

from .log import log
from .paths import PLATFORM, CONFIG_PATH, DEFAULT_CONFIG_PATH

DEFAULT_THEME = {
    "mode": "dark", "accent": "#4f8cff", "ambientMinutes": 10, "keySize": "auto", "dock": 2, "keepAwake": True,
    "language": "auto", "keyStyle": "ios", "wallpaper": "aurora", "glass": True, "autoFullscreen": False, "perf": "auto", "island": True,
    "night": {"on": False, "from": "22:00", "to": "06:30", "dim": 0.55},
}
WALLPAPERS = ("none", "aurora", "dusk", "ocean", "meadow", "graphite", "sunrise", "custom")
DEFAULT_WIDGETS = [
    {"type": "clock", "on": True},
    {"type": "media", "on": True},
    {"type": "calendar", "on": True, "source": "outlook", "icsUrl": "", "days": 2},
    {"type": "weather", "on": True, "city": "Huancayo", "lat": -12.0651, "lon": -75.2049},
    {"type": "control", "on": True, "dndShortcut": "PadDesk No molestar"},
    {"type": "system", "on": True},
    {"type": "mixer", "on": False, "apps": True},
    {"type": "powerbi", "on": False, "auth": "azcli", "clientId": "", "tenant": "organizations", "datasets": []},
    {"type": "pomodoro", "on": True, "work": 25, "break": 5},
    {"type": "timer", "on": False, "presets": [1, 5, 10, 15, 30]},
    {"type": "windows", "on": False},
    {"type": "clipboard", "on": False},
    {"type": "fx", "on": False, "pairs": ["USD/PEN", "EUR/PEN"]},
    {"type": "screen", "on": False, "every": 5, "allScreens": False},
    {"type": "reminders", "on": False},
    {"type": "usage", "on": False},
    {"type": "disks", "on": False},
    {"type": "procs", "on": False},
    {"type": "home", "on": False},
]
WIDGET_DEFAULTS = {w["type"]: w for w in DEFAULT_WIDGETS}
STEP_TYPES = ("keys", "media", "open", "text", "cmd", "lock", "wait", "mic_toggle", "mute_toggle",
              "http", "focus", "output_next", "dnd_toggle", "brightness", "shortcut", "plugin", "ai", "routine",
              "page", "onair_toggle", "macro", "home", "sendwin")
ACTION_TYPES = STEP_TYPES + ("sequence", "folder")
MEDIA_KEYS = ("play_pause", "next", "prev", "stop", "vol_up", "vol_down", "mute")
STATES = ("", "mic", "output", "dnd", "onair")
ROUTINE_TRIGGERS = ("time", "app", "onair", "startup", "manual")
DEFAULT_ONAIR = {"auto": True, "calendar": True, "fullscreen": True, "sign": "", "ignore": []}
DEFAULT_REMOTE = {"trackpad": False, "mirror": False, "speed": 1.6, "fps": 3, "extend": False, "monitor": 1, "xfps": 8, "xquality": 55, "xmode": "fluid"}
DEFAULT_MDNS = {"on": True, "name": "paddesk"}
DEFAULT_NOTIF = {"on": False, "private": False, "seconds": 12, "apps": [], "ignore": []}
DEFAULT_VOICE = {"on": True, "ai": True}
# 3.8
DEFAULT_SMART = {"on": True}
DEFAULT_APPPACKS = {"on": True}
DEFAULT_TRANSFER = {"on": False, "folder": "", "maxMB": 500}
DEFAULT_HA = {"url": "", "token": "", "entities": []}
DEFAULT_GESTURES = {"on": True, "map": {}}
GESTURES = ("circle", "check", "caret", "v", "z", "triangle", "square", "right", "left", "up", "down", "m", "s", "l")
DEFAULT_PRESENCE = {"on": False, "awayMin": 5, "sensitivity": 2, "lock": False, "pause": True, "arrive": "", "leave": ""}
DEFAULT_SECURE = {"on": False, "port": 8788}
DEFAULT_MEETING = {"on": True, "summary": True, "folder": ""}
# 3.9
DEFAULT_BATTERY = {"on": False, "plug": "", "source": "tablet", "sensor": "", "low": 40, "high": 80, "onMin": 90, "offMin": 240}
PROFILE_MODES = ("full", "buttons", "widgets", "sign", "clock", "extend")
WIDGET_SIZES = ("s", "w", "t", "l")          # small 1×1, wide 2×1, tall 1×2, large 2×2
DEFAULT_SIZES = {"calendar": "t"}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _merge(base, extra):
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def _pro_active():
    from . import pro
    return pro.active()


def normalize(raw):
    d = copy.deepcopy(raw if isinstance(raw, dict) else {})
    d["version"] = 3
    d.setdefault("title", "PadDesk")
    d["pin"] = str(d.get("pin", "1234"))
    try:
        d["port"] = int(d.get("port", 8787))
    except (TypeError, ValueError):
        d["port"] = 8787
    old_dock = (d.get("theme") or {}).get("dock") if isinstance(d.get("theme"), dict) else None
    d["theme"] = _merge(DEFAULT_THEME, d.get("theme"))
    if old_dock != 2:                              # 3.6: floating dock, buttons sized to the space (once)
        d["theme"]["keySize"], d["theme"]["dock"] = "auto", 2

    d.setdefault("autoPages", True)
    d.setdefault("communityUrl", "")
    d.setdefault("updateRepo", "")
    if d.get("updates") not in ("ask", "auto", "off"):
        d["updates"] = "ask"
    from .ai import DEFAULT_AI
    d["ai"] = _merge(DEFAULT_AI, d.get("ai") if isinstance(d.get("ai"), dict) else {})
    if not isinstance(d["ai"].get("prompts"), list) or not d["ai"]["prompts"]:
        d["ai"]["prompts"] = copy.deepcopy(DEFAULT_AI["prompts"])
    d["onAir"] = _merge(DEFAULT_ONAIR, d.get("onAir") if isinstance(d.get("onAir"), dict) else {})
    d["remote"] = _merge(DEFAULT_REMOTE, d.get("remote") if isinstance(d.get("remote"), dict) else {})
    if d["remote"].get("xmode") not in ("fluid", "balanced", "sharp"):
        d["remote"]["xmode"] = "fluid"
    d["mdns"] = _merge(DEFAULT_MDNS, d.get("mdns") if isinstance(d.get("mdns"), dict) else {})
    d["notifications"] = _merge(DEFAULT_NOTIF, d.get("notifications") if isinstance(d.get("notifications"), dict) else {})
    d["voice"] = _merge(DEFAULT_VOICE, d.get("voice") if isinstance(d.get("voice"), dict) else {})
    for key, base in (("smart", DEFAULT_SMART), ("appPacks", DEFAULT_APPPACKS), ("transfer", DEFAULT_TRANSFER),
                      ("homeassistant", DEFAULT_HA), ("gestures", DEFAULT_GESTURES), ("presence", DEFAULT_PRESENCE),
                      ("secure", DEFAULT_SECURE), ("meeting", DEFAULT_MEETING), ("battery", DEFAULT_BATTERY)):
        d[key] = _merge(base, d.get(key) if isinstance(d.get(key), dict) else {})
    from .away import normalize as _away
    d["away"] = _away(d.get("away"))
    if d["away"]["port"] in (d["port"], d["secure"]["port"]):
        d["away"]["port"] = 8790 if 8790 not in (d["port"], d["secure"]["port"]) else 8791
    gm = {}
    for g, ref in (d["gestures"].get("map") or {}).items():
        if g in GESTURES and isinstance(ref, dict) and isinstance(ref.get("page"), int) and isinstance(ref.get("button"), int):
            gm[g] = {"page": ref["page"], "button": ref["button"]}
    d["gestures"]["map"] = gm
    from .modes import normalize as _modes
    d["modes"] = _modes(d.get("modes"))
    b = d["battery"]
    b["low"], b["high"] = max(5, min(90, int(b.get("low") or 40))), max(20, min(100, int(b.get("high") or 80)))
    if b["high"] - b["low"] < 10:
        b["high"] = min(100, b["low"] + 10)
    if b.get("source") not in ("tablet", "sensor", "schedule"):
        b["source"] = "tablet"
    d["homeassistant"]["entities"] = [str(e) for e in d["homeassistant"].get("entities") or [] if isinstance(e, str)][:40]
    d["pluginSettings"] = d.get("pluginSettings") if isinstance(d.get("pluginSettings"), dict) else {}
    d.setdefault("setupDone", False)
    profs = []
    for pr in d.get("profiles") or []:
        if isinstance(pr, dict) and pr.get("id"):
            profs.append({"id": str(pr["id"])[:40], "name": str(pr.get("name") or pr["id"])[:40],
                          "mode": pr.get("mode") if pr.get("mode") in PROFILE_MODES else "full",
                          "widgets": [str(w) for w in pr["widgets"]] if isinstance(pr.get("widgets"), list) else None,
                          "pages": [int(x) for x in pr["pages"] if isinstance(x, int)] if isinstance(pr.get("pages"), list) else None})
    d["profiles"] = profs
    d["routines"] = [r for r in (d.get("routines") or []) if isinstance(r, dict) and r.get("id")]
    d["plugins"] = d.get("plugins") if isinstance(d.get("plugins"), dict) else {}
    widgets, seen = [], set()
    for w in d.get("widgets") or []:
        t = isinstance(w, dict) and w.get("type")
        if isinstance(t, str) and t.startswith("plugin:") and t not in seen:
            widgets.append(dict({"on": False}, **w))
            seen.add(t)
            continue
        if t in WIDGET_DEFAULTS and t not in seen:
            merged = dict(WIDGET_DEFAULTS[t])
            merged.update(w)
            widgets.append(merged)
            seen.add(t)
    for w in DEFAULT_WIDGETS:                      # widgets added in newer versions
        if w["type"] not in seen:
            widgets.append(copy.deepcopy(w))
    for w in widgets:                              # 3.5: size on the panel grid
        if w.get("size") not in WIDGET_SIZES:
            w["size"] = DEFAULT_SIZES.get(w["type"], "s")
    d["widgets"] = widgets

    pages = []
    for p in d.get("pages") or []:
        if isinstance(p, dict):
            apps = [str(a).strip().lower() for a in (p.get("apps") or []) if str(a).strip()]
            pages.append({"name": str(p.get("name") or "Page"), "apps": apps,
                          "buttons": [b for b in (p.get("buttons") or []) if isinstance(b, dict)]})
    d["pages"] = pages or [{"name": "Home", "buttons": []}]
    return d


def check_action(a, where, depth=0):
    """Raise ValueError (Spanish/English message) if the action is invalid."""
    if not isinstance(a, dict):
        raise ValueError("%s: acción no válida / invalid action" % where)
    t = a.get("type")
    allowed = ACTION_TYPES if depth == 0 else STEP_TYPES
    if t not in allowed:
        raise ValueError("%s: tipo de acción no permitido aquí / action type not allowed here (%s)" % (where, t))
    need = {"keys": "keys", "media": "key", "open": "target", "text": "text", "cmd": "command", "http": "url",
            "focus": "app", "shortcut": "name", "plugin": "action", "ai": "prompt", "routine": "routine"}
    if t in need and not str(a.get(need[t], "")).strip():
        raise ValueError("%s: falta completar / missing '%s'" % (where, need[t]))
    if t == "media" and a["key"] not in MEDIA_KEYS:
        raise ValueError("%s: tecla multimedia desconocida / unknown media key" % where)
    if t == "keys":
        from .keys import parse
        parse(a["keys"])
    if t == "http":
        if not re.match(r"^https?://", str(a["url"]).strip(), re.I):
            raise ValueError("%s: la URL debe empezar con http:// o https:// / URL must start with http(s)://" % where)
        if str(a.get("method", "POST")).upper() not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            raise ValueError("%s: método HTTP no válido / invalid HTTP method" % where)
    if t == "brightness" and a.get("value") is None and a.get("delta") is None:
        raise ValueError("%s: indica un valor o un cambio de brillo / set a value or a delta" % where)
    if t == "brightness":
        v, dl = a.get("value"), a.get("delta")
        if (v is not None and not (isinstance(v, (int, float)) and 0 <= v <= 100)) or \
           (dl is not None and not (isinstance(dl, (int, float)) and -100 <= dl <= 100)):
            raise ValueError("%s: brillo entre 0 y 100 / brightness must be 0-100" % where)
    if t == "ai" and a.get("output", "paste") not in ("paste", "clipboard", "show"):
        raise ValueError("%s: salida de IA no válida / invalid AI output" % where)
    if t == "ai" and a.get("source", "clipboard") not in ("clipboard", "selection"):
        raise ValueError("%s: entrada de IA no válida / invalid AI input" % where)
    if t == "macro":
        from .macros import check
        check(a)
    if t == "home" and not re.match(r"^[a-z_]+\.[\w-]+$", str(a.get("entity", ""))):
        raise ValueError("%s: elige un dispositivo de Home Assistant / pick a Home Assistant device" % where)
    if t == "page" and not (isinstance(a.get("page"), int) and a["page"] >= 0):
        raise ValueError("%s: página no válida / invalid page" % where)
    if t == "sequence":
        steps = a.get("steps") or []
        if not steps:
            raise ValueError("%s: la macro no tiene pasos / macro has no steps" % where)
        for i, s in enumerate(steps):
            check_action(s, "%s, paso/step %d" % (where, i + 1), depth + 1)


def _check_button(b, where, in_folder=False):
    if b.get("color") and not HEX.match(str(b["color"])):
        raise ValueError("%s: color no válido / invalid color" % where)
    if str(b.get("state", "")) not in STATES:
        raise ValueError("%s: estado no válido / invalid state" % where)
    act = b.get("action")
    if isinstance(act, dict) and act.get("type") == "folder":
        if in_folder:
            raise ValueError("%s: no se permiten carpetas dentro de carpetas / no nested folders" % where)
        for i, sb in enumerate(b.get("folder") or []):
            _check_button(sb, "%s › %d (%s)" % (where, i + 1, sb.get("label") or "?"), in_folder=True)
    else:
        check_action(act, where)
    if b.get("hold"):
        if b["hold"].get("type") == "folder":
            raise ValueError("%s: la acción al mantener no puede ser carpeta / hold can't be a folder" % where)
        check_action(b["hold"], where + " (mantener/hold)")


def validate(d):
    if not re.match(r"^\d{4,12}$", d["pin"]):
        raise ValueError("El PIN debe tener entre 4 y 12 números / PIN must be 4-12 digits")
    if not 1024 <= d["port"] <= 65535:
        raise ValueError("Puerto entre 1024 y 65535 / port must be 1024-65535")
    th = d["theme"]
    if th.get("wallpaper") not in WALLPAPERS:
        raise ValueError("Fondo no válido / invalid wallpaper")
    if th.get("keyStyle") not in ("ios", "tile"):
        raise ValueError("Estilo de botones no válido / invalid button style")
    if not HEX.match(str(th.get("accent", ""))):
        raise ValueError("Color de acento no válido / invalid accent color")
    n = th.get("night") or {}
    if not (HHMM.match(str(n.get("from", ""))) and HHMM.match(str(n.get("to", "")))):
        raise ValueError("Horario de noche no válido (HH:MM) / invalid night hours")
    ids = set()
    for r in d["routines"]:
        where = "Rutina/Routine '%s'" % (r.get("name") or r.get("id"))
        if not re.match(r"^[a-z0-9_-]{1,40}$", str(r["id"])) or r["id"] in ids:
            raise ValueError("%s: id no válido / invalid id" % where)
        ids.add(r["id"])
        tr = r.get("trigger") or {}
        if tr.get("type") not in ROUTINE_TRIGGERS:
            raise ValueError("%s: disparador no válido / invalid trigger" % where)
        if tr["type"] == "time" and not HHMM.match(str(tr.get("at", ""))):
            raise ValueError("%s: hora no válida (HH:MM) / invalid time" % where)
        if tr["type"] == "app" and not str(tr.get("app", "")).strip():
            raise ValueError("%s: indica la app / set the app" % where)
        if not r.get("steps") and not isinstance(r.get("page"), int):
            raise ValueError("%s: agrega al menos un paso / add at least one step" % where)
        for i, s in enumerate(r.get("steps") or []):
            if s.get("type") == "routine":
                raise ValueError("%s: una rutina no puede llamar a otra / routines can't call routines" % where)
            check_action(s, "%s, paso/step %d" % (where, i + 1), 1)
    if th.get("perf") not in ("auto", "lite", "full"):
        raise ValueError("Modo de rendimiento no válido / invalid performance mode")
    for p in d["pages"]:
        for bi, b in enumerate(p["buttons"]):
            _check_button(b, "'%s' #%d (%s)" % (p["name"], bi + 1, b.get("label") or "?"))


def _pub_button(b):
    act = b.get("action") or {}
    state = b.get("state") or ("mic" if act.get("type") == "mic_toggle" else
                               "output" if act.get("type") == "mute_toggle" else "")
    if act.get("type") == "dnd_toggle" and not state:
        state = "dnd"
    if act.get("type") == "onair_toggle" and not state:
        state = "onair"
    out = {"label": b.get("label", ""), "icon": b.get("icon", ""), "color": b.get("color", ""),
           "state": state, "hold": bool(b.get("hold"))}
    if act.get("type") == "folder":
        out["folder"] = [_pub_button(sb) for sb in (b.get("folder") or [])]
    return out


class Config:
    def __init__(self, path=CONFIG_PATH):
        self.path = path
        self.lock = threading.RLock()
        self.mtime = None
        self.rev = 0
        self.data = {}
        self.created = False
        if not os.path.exists(self.path):
            self._first_run()
            self.created = True
        self._load(force=True)

    def _first_run(self):
        """Create config.json from the defaults, building the starter pages from packs
        in the system language."""
        with open(DEFAULT_CONFIG_PATH, encoding="utf-8") as f:
            d = json.load(f)
        from .security import random_pin
        d["pin"] = random_pin()                       # 3.9.1: never ship a guessable PIN
        lang = system_language()
        pages = list(d.get("pages") or [])
        for pid in d.pop("starterPacks", []):
            pack = load_pack(pid)
            if pack and (not pack.get("platforms") or PLATFORM in pack["platforms"]):
                pages.append(pack_to_page(pack, lang))
        d["pages"] = pages
        if lang != "es":
            d["title"] = "PadDesk"
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)

    def _load(self, force=False):
        m = os.path.getmtime(self.path)
        if force or m != self.mtime:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
            self.data = normalize(raw)
            if self.mtime is not None:
                log.info("[config] reloaded")
            self.mtime = m
            self.rev += 1

    def get(self):
        with self.lock:
            try:
                self._load()
            except Exception as e:
                log.warning("[config] config.json has an error, keeping previous version: %s", e)
            return self.data

    def widget(self, wtype):
        for w in self.get()["widgets"]:
            if w["type"] == wtype:
                return w
        return {}

    def save(self, new):
        d = normalize(new)
        validate(d)
        with self.lock:
            if os.path.exists(self.path):
                shutil.copyfile(self.path, os.path.join(os.path.dirname(os.path.abspath(self.path)), "config.backup.json"))
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
            self._load(force=True)
            log.info("[config] saved from editor")
            return self.data

    def public(self):
        """What the tablet needs: no actions, no PIN, no private URLs or credentials."""
        d = self.get()
        hidden = ("icsUrl", "lat", "lon", "source", "clientId", "tenant", "auth", "datasets", "dndShortcut")
        return {
            "title": d["title"],
            "theme": d["theme"],
            "autoPages": d["autoPages"],
            "ai": [{"id": p.get("id"), "icon": p.get("icon", "✨"), "label": p.get("label", "")} for p in d["ai"]["prompts"]]
                  if _pro_active() else [],
            "remote": {"trackpad": bool(d["remote"]["trackpad"]), "mirror": bool(d["remote"]["mirror"]),
                       "extend": bool(d["remote"]["extend"]) and _pro_active(), "monitor": d["remote"]["monitor"],
                       "xmode": d["remote"]["xmode"],
                       "speed": d["remote"]["speed"], "fps": d["remote"]["fps"]},
            "onAir": {"fullscreen": d["onAir"]["fullscreen"], "sign": d["onAir"]["sign"]},
            "profiles": d["profiles"] if _pro_active() else [],
            "voice": {"on": d["voice"]["on"]},
            "smart": {"on": d["smart"]["on"]},
            "transfer": {"on": d["transfer"]["on"]},
            "gestures": d["gestures"],
            "presence": {k: d["presence"][k] for k in ("on", "awayMin", "sensitivity")},
            "secure": {"on": d["secure"]["on"], "port": d["secure"]["port"]},
            "meeting": {"on": d["meeting"]["on"] and _pro_active()},
            "pro": _pro_active(),
            "battery": {"on": d["battery"]["on"] and d["battery"]["source"] == "tablet"},
            "widgets": [{k: v for k, v in w.items() if k not in hidden} for w in d["widgets"]],
            "pages": [{"name": p["name"], "apps": p.get("apps", []), "buttons": [_pub_button(b) for b in p["buttons"]]}
                      for p in d["pages"]],
        }


def system_language():
    """'es' if the OS user interface is Spanish, otherwise 'en'."""
    if os.name == "nt":
        try:
            import ctypes
            langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "es" if (langid & 0x3FF) == 0x0A else "en"      # 0x0A = LANG_SPANISH
        except Exception:
            pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        v = os.environ.get(var, "")
        if v and v not in ("C", "C.UTF-8", "POSIX"):
            return "es" if v.lower().startswith("es") else "en"
    import locale
    try:
        name = (locale.getlocale()[0] or "").lower()
    except Exception:
        name = ""
    return "es" if name.startswith("es") or "spanish" in name else "en"


def load_pack(pid):
    from .paths import PACKS_DIR
    p = os.path.join(PACKS_DIR, os.path.basename(pid) + ".json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _tr(v, lang):
    return v.get(lang) or v.get("en") or next(iter(v.values()), "") if isinstance(v, dict) else v


def pack_to_page(pack, lang):
    page = pack["page"]
    btns = []
    for b in page["buttons"]:
        nb = copy.deepcopy(b)
        nb["label"] = _tr(b.get("label", ""), lang)
        btns.append(nb)
    out = {"name": _tr(page.get("name", pack.get("id", "Pack")), lang), "buttons": btns}
    if page.get("apps"):
        out["apps"] = [str(a).lower() for a in page["apps"]][:20]
    return out


def resolve_button(cfg, page, button, sub=None):
    """Return the configured button for a press coming from the tablet."""
    b = cfg["pages"][int(page)]["buttons"][int(button)]
    if sub is not None and sub != "":
        b = (b.get("folder") or [])[int(sub)]
    return b
