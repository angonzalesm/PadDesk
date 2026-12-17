"""Plugin system: drop a .py file in the `plugins/` folder to add actions and widgets.

A plugin is a Python file with a ``register(api)`` function::

    def register(api):
        api.info(name="Quote of the day", description="...", author="you")

        @api.action("say", label={"es": "Decir", "en": "Say"},
                    fields=[{"key": "text", "label": {"es": "Texto", "en": "Text"}}])
        def say(params):
            ...                      # runs on the PC when the button is pressed

        @api.widget("quote", title={"es": "Frase", "en": "Quote"}, every=3600)
        def quote():
            return {"big": "Stay hungry", "sub": "Steve Jobs"}
            # or {"items": [{"icon": "✅", "label": "Build", "value": "OK", "color": "#2f9e6e"}]}

Plugins run with the same permissions as PadDesk. Only install plugins you trust.
"""
import glob
import importlib.util
import os
import threading
import time
import traceback

from .log import log
from .paths import PLUGINS_DIR


class _Api:
    def __init__(self, pid, registry):
        self.pid = pid
        self.reg = registry
        self.meta = {"id": pid, "name": pid, "description": "", "author": "", "version": ""}
        self.reg.meta[pid] = self.meta

    def info(self, **kw):
        self.meta.update(kw)

    def action(self, name, label=None, fields=None):
        def deco(fn):
            self.reg.actions[(self.pid, name)] = {"fn": fn, "label": label or name, "fields": fields or []}
            return fn
        return deco

    def widget(self, name, title=None, every=60):
        def deco(fn):
            self.reg.widgets["plugin:%s:%s" % (self.pid, name)] = {"fn": fn, "title": title or name,
                                                                   "every": max(2, int(every)), "plugin": self.pid}
            return fn
        return deco

    def setting(self, key, label=None, default="", secret=False, hint=None, kind="text"):
        """Declares a setting shown in Editor → Extensions. Read it with api.get(key)."""
        self.reg.settings.setdefault(self.pid, []).append({"key": key, "label": label or key, "default": default,
                                                           "secret": bool(secret), "hint": hint, "kind": kind})

    def get(self, key, default=None):
        vals = ((self.reg.cfg.get().get("pluginSettings") or {}).get(self.pid) or {})
        if key in vals and vals[key] not in (None, ""):
            return vals[key]
        for s in self.reg.settings.get(self.pid, []):
            if s["key"] == key:
                return s["default"] if default is None else default
        return default

    def lang(self):
        """'es' or 'en' (the editor/panel language)."""
        pref = ((self.reg.cfg.get().get("theme") or {}).get("language")) or "auto"
        if pref in ("es", "en"):
            return pref
        from .config import system_language
        return system_language()

    def notify(self, title, sub="", icon="🧩", ttl=10, text=None):
        """Shows something in the tablet's live island."""
        if self.reg.live is not None:
            self.reg.live.add("plugin", title, sub, icon=icon, ttl=ttl, text=text)

    def log(self, msg, *args):
        log.info("[plugin %s] " + msg, self.pid, *args)


class Plugins:
    def __init__(self, cfg, folder=PLUGINS_DIR, extra=None):
        self.cfg = cfg
        self.folder = folder
        self.meta, self.actions, self.widgets, self.errors = {}, {}, {}, {}
        self.extra = extra                            # PadDesk Pro's plugins folder (work plugins), if active
        self.pro_ids = set()
        self.settings = {}                            # pid -> [setting specs]
        self.live = None                              # set by app.py (Activities)
        self.data = {}                                # widget id -> last result
        self.load()
        threading.Thread(target=self._run, daemon=True, name="plugins").start()

    def load(self):
        os.makedirs(self.folder, exist_ok=True)
        self._seed_examples()
        paths = sorted(glob.glob(os.path.join(self.folder, "*.py")))
        if self.extra and os.path.isdir(self.extra):
            pro_paths = sorted(glob.glob(os.path.join(self.extra, "*.py")))
            self.pro_ids = {os.path.splitext(os.path.basename(p))[0] for p in pro_paths}
            paths = [p for p in paths if os.path.splitext(os.path.basename(p))[0] not in self.pro_ids] + pro_paths
        for path in paths:
            pid = os.path.splitext(os.path.basename(path))[0]
            if pid.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location("paddesk_plugin_" + pid, path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if not hasattr(mod, "register"):
                    raise RuntimeError("falta register(api) / missing register(api)")
                mod.register(_Api(pid, self))
                log.info("[plugins] loaded %s", pid)
            except Exception as e:
                self.errors[pid] = "%s: %s" % (type(e).__name__, e)
                log.warning("[plugins] %s failed: %s\n%s", pid, e, traceback.format_exc(limit=2))

    def _seed_examples(self):
        """Packaged apps (PadDesk.exe / PadDesk.app) ship the official plugins inside; copy the ones the
        user doesn't have yet into their plugins folder (never overwrite)."""
        from .paths import RES_DIR
        src = os.path.join(RES_DIR, "plugins")
        if os.path.abspath(src) == os.path.abspath(self.folder) or not os.path.isdir(src):
            return
        import shutil
        for f in os.listdir(src):
            if f.endswith((".py", ".md")) and not os.path.exists(os.path.join(self.folder, f)):
                try:
                    shutil.copy2(os.path.join(src, f), os.path.join(self.folder, f))
                except OSError:
                    pass

    def enabled(self, pid):
        return bool((self.cfg.get().get("plugins") or {}).get(pid, False))

    def run(self, pid, name, params):
        if not self.enabled(pid):
            raise RuntimeError("Plugin '%s' desactivado / disabled" % pid)
        a = self.actions.get((pid, name))
        if not a:
            raise RuntimeError("Acción de plugin no encontrada / plugin action not found: %s.%s" % (pid, name))
        return a["fn"](params or {})

    def describe(self):
        """For the editor."""
        out = []
        for pid, m in self.meta.items():
            out.append(dict(m, enabled=self.enabled(pid), error=self.errors.get(pid), pro=pid in self.pro_ids,
                            settings=self.settings.get(pid, []),
                            actions=[{"name": n, "label": a["label"], "fields": a["fields"]}
                                     for (p, n), a in self.actions.items() if p == pid],
                            widgets=[{"type": wid, "title": w["title"]} for wid, w in self.widgets.items()
                                     if w["plugin"] == pid]))
        for pid, err in self.errors.items():
            if pid not in self.meta:
                out.append({"id": pid, "name": pid, "enabled": False, "error": err, "actions": [], "widgets": [], "settings": []})
        return out

    def widget_types(self):
        return {wid: w for wid, w in self.widgets.items() if self.enabled(w["plugin"])}

    def _run(self):
        last = {}
        while True:
            on = {w["type"] for w in self.cfg.get()["widgets"] if w.get("on")}
            for wid, w in self.widget_types().items():
                if wid in on and time.time() - last.get(wid, 0) >= w["every"]:
                    last[wid] = time.time()
                    try:
                        self.data[wid] = {"ok": True, "data": w["fn"]()}
                    except Exception as e:
                        self.data[wid] = {"ok": False, "error": str(e)}
            time.sleep(1)
