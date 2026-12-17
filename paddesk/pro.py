"""PadDesk Pro: optional, paid features that live in the separate `paddesk_pro` package.

The free core (this repository, MIT) works on its own. When the `paddesk_pro` folder is next to
PadDesk (or in the data folder, under pro/) AND a valid license is activated, these turn on:
AI actions, AI voice requests, computer notifications, automatic call detection, unlimited
routines, tablet profiles and the work plugins. Demo mode shows everything.
"""
import importlib
import os
import sys

from . import license as lic
from .log import log
from .paths import DATA_DIR

BUY_URL = "https://TU-TIENDA/paddesk-pro"          # your Paddle or Gumroad link (PadDesk-Pro/docs/TIENDA.md)
FREE_ROUTINES = 2
LICENSE_PATH = os.path.join(DATA_DIR, "license.key")
FEATURES = ("ai", "voice_ai", "notifications", "onair_auto", "routines", "profiles", "work_plugins",
            "extend", "apppacks", "sendwin", "meeting")

_state = {"mod": None, "lic": None, "error": None, "demo": False, "installed": False}


class ProRequired(RuntimeError):
    def __init__(self, feature):
        super().__init__("Función de PadDesk Pro (%s). Actívala en el editor → Conexión → PadDesk Pro. "
                         "/ PadDesk Pro feature." % feature)
        self.feature = feature


def init(demo=False):
    _state.update(demo=bool(demo), mod=None, lic=None, error=None)
    for folder in (os.path.join(DATA_DIR, "pro"), DATA_DIR):
        if os.path.isdir(os.path.join(folder, "paddesk_pro")) and folder not in sys.path:
            sys.path.insert(0, folder)
    found = any(os.path.isdir(os.path.join(f, "paddesk_pro")) for f in (os.path.join(DATA_DIR, "pro"), DATA_DIR))
    try:
        _state["mod"] = importlib.import_module("paddesk_pro")
        _state["installed"] = True
    except ImportError as e:
        _state["installed"] = False
        if found:                                # the folder is there but something it needs is missing
            _state["error"] = "paddesk_pro no se pudo cargar / could not load: %s" % e
            log.warning("[pro] %s", _state["error"])
    except Exception as e:                       # a broken Pro package must not stop PadDesk
        _state["error"] = "paddesk_pro: %s" % e
        log.warning("[pro] %s", e)
    if os.path.exists(LICENSE_PATH):
        try:
            with open(LICENSE_PATH, encoding="utf-8") as f:
                _state["lic"] = lic.verify(f.read())
        except lic.LicenseError as e:
            _state["error"] = str(e)
    if active() and not demo:
        log.info("[pro] PadDesk Pro activo · %s", (_state["lic"] or {}).get("email", ""))


def active():
    return _state["demo"] or (_state["mod"] is not None and _state["lic"] is not None)


def feature_module():
    """The Pro package for features that are safe to show in demo mode too (if it is installed)."""
    return _state["mod"] if active() else None


def module():
    """The paddesk_pro package when Pro is active (never in demo mode, which fakes Pro features)."""
    return _state["mod"] if (_state["mod"] is not None and _state["lic"] is not None) else None


def require(feature):
    if not active():
        raise ProRequired(feature)


def activate(key):
    payload = lic.verify(key)                     # raises LicenseError
    with open(LICENSE_PATH, "w", encoding="utf-8") as f:
        f.write("".join(str(key).split()))
    _state["lic"], _state["error"] = payload, None
    return status()


def deactivate():
    if os.path.exists(LICENSE_PATH):
        os.remove(LICENSE_PATH)
    _state["lic"] = None
    return status()


def status():
    l = _state["lic"] or {}
    return {"active": active(), "demo": _state["demo"], "installed": _state["installed"], "licensed": bool(_state["lic"]),
            "plan": l.get("plan"), "email": l.get("email"), "name": l.get("name"), "error": _state["error"],
            "buyUrl": BUY_URL, "freeRoutines": FREE_ROUTINES, "features": list(FEATURES),
            "proVersion": getattr(_state["mod"], "VERSION", None)}
