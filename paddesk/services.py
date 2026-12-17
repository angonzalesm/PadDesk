"""Small background services: exchange rates and Apple Reminders (Mac)."""
import json
import threading
import time
import urllib.request

from .log import log
from .paths import IS_MAC


class FxWatcher:
    """Daily exchange rates from open.er-api.com (free, no key; updated once a day)."""
    EVERY = 3 * 3600

    def __init__(self, cfg):
        self.cfg = cfg
        self.data = None
        self.error = None
        self._sig = None
        self._last = 0
        threading.Thread(target=self._run, daemon=True, name="fx").start()

    def _run(self):
        while True:
            w = self.cfg.widget("fx")
            sig = (w.get("base"), tuple(w.get("pairs") or []))
            if w.get("on") and (sig != self._sig or time.time() - self._last > self.EVERY):
                self._sig, self._last = sig, time.time()
                self.refresh(w)
            time.sleep(10)

    def refresh(self, w):
        try:
            pairs = [p.upper() for p in (w.get("pairs") or ["USD/PEN"]) if "/" in p][:6]
            bases = sorted({p.split("/")[0] for p in pairs})
            rates = {}
            for b in bases:
                req = urllib.request.Request("https://open.er-api.com/v6/latest/" + b, headers={"User-Agent": "PadDesk"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    j = json.loads(r.read().decode("utf-8"))
                if j.get("result") != "success":
                    raise RuntimeError(j.get("error-type", "error"))
                rates[b] = (j["rates"], j.get("time_last_update_unix"))
            items = []
            for p in pairs:
                a, b = p.split("/")
                rt, ts = rates[a]
                if b in rt:
                    items.append({"pair": p, "from": a, "to": b, "rate": rt[b], "updated": ts})
            self.data = {"items": items, "ts": int(time.time())}
            self.error = None
        except Exception as e:
            self.error = "Tipo de cambio / exchange rates: %s" % e
            log.info("[fx] %s", e)
            self._last = time.time() - self.EVERY + 300


class RemindersWatcher:
    """Pending reminders from the Apple Reminders app (Mac only)."""
    EVERY = 90

    def __init__(self, cfg):
        self.cfg = cfg
        self.items = []
        self.error = None if IS_MAC else "Solo en Mac / Mac only"
        self._force = threading.Event()
        if IS_MAC:
            threading.Thread(target=self._run, daemon=True, name="reminders").start()

    def _run(self):
        from . import platform_mac
        while True:
            if self.cfg.widget("reminders").get("on"):
                try:
                    self.items = platform_mac.reminders()
                    self.error = None
                except Exception as e:
                    self.error = str(e)
                    log.info("[reminders] %s", e)
            self._force.wait(self.EVERY)
            self._force.clear()

    def complete(self, rid):
        if not IS_MAC:
            raise RuntimeError(self.error)
        from . import platform_mac
        platform_mac.complete_reminder(rid)
        self.items = [r for r in self.items if r["id"] != rid]
        self._force.set()
        return True
