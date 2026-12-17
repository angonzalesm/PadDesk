"""Battery care for a tablet that lives plugged in.

An old iPad charging 24/7 sits at 100% all the time, which wears the battery and can make it swell. PadDesk can
switch the charger's smart plug (through Home Assistant) to keep the battery between two levels, 40–80% by default.

Where the battery level comes from:
  * "tablet": the panel reports it (Android tablets and browsers with the Battery API — Safari on iPad has none).
  * "sensor": any Home Assistant sensor with the tablet's level (e.g. from an app on the tablet).
  * "schedule": no level available — the plug follows a cycle (charge N minutes, rest M minutes).
Safety first: if the level stops arriving for 30 minutes, the plug is turned ON so the tablet never dies.
"""
import threading
import time

from .log import log

STALE = 30 * 60


class BatteryCare:
    def __init__(self, cfg, home, live=None, clock=time.time):
        self.cfg, self.home, self.live, self.clock = cfg, home, live, clock
        self.level, self.charging, self.reported = None, None, 0.0
        self.plug_on, self.reason, self.error = None, "", None
        self.cycle_start = clock()
        self.lock = threading.Lock()

    def conf(self):
        return self.cfg.get().get("battery") or {}

    # ---------------------------------------------------------- inputs
    def report(self, level, charging=None):
        """From the panel: level 0-100 (or 0-1)."""
        lv = float(level)
        if lv <= 1.0:
            lv *= 100
        with self.lock:
            self.level, self.charging, self.reported = max(0.0, min(100.0, lv)), charging, self.clock()

    def _sensor_level(self, entity):
        for s in self.home.client().states():
            if s.get("entity_id") == entity:
                return float(s.get("state"))
        raise RuntimeError("Sensor no encontrado / sensor not found: %s" % entity)

    # ---------------------------------------------------------- decision
    def decide(self):
        """True = plug on (charge), False = plug off, None = leave as is. Also sets self.reason."""
        c = self.conf()
        src = c.get("source", "tablet")
        now = self.clock()
        if src == "schedule":
            on_s, off_s = max(10, int(c.get("onMin", 90))) * 60, max(10, int(c.get("offMin", 240))) * 60
            pos = (now - self.cycle_start) % (on_s + off_s)
            self.reason = "schedule"
            return pos < on_s
        if src == "sensor" and c.get("sensor"):
            try:
                self.level, self.reported = self._sensor_level(c["sensor"]), now
            except Exception as e:
                self.error = str(e)
        if self.level is None or now - self.reported > STALE:
            self.reason = "no-data"
            return True                                    # never let the tablet run flat
        low, high = int(c.get("low", 40)), int(c.get("high", 80))
        if self.level <= low:
            self.reason = "low"
            return True
        if self.level >= high:
            self.reason = "high"
            return False
        self.reason = "between"
        return None

    def tick(self):
        c = self.conf()
        if not c.get("on") or not c.get("plug"):
            return
        want = self.decide()
        if want is None or want == self.plug_on:
            return
        try:
            self.home.toggle(c["plug"], "turn_on" if want else "turn_off", trusted=True)
            self.plug_on, self.error = want, None
            log.info("[battery] plug %s (%s, level %s)", "on" if want else "off", self.reason, self.level)
        except Exception as e:
            self.error = str(e)

    def run(self):
        while True:
            try:
                self.tick()
            except Exception as e:
                log.debug("[battery] %s", e)
            time.sleep(60)

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="battery").start()
        return self

    def public(self):
        c = self.conf()
        return {"on": bool(c.get("on")), "level": None if self.level is None else round(self.level), "charging": self.charging,
                "plug": self.plug_on, "reason": self.reason, "error": self.error, "low": c.get("low", 40), "high": c.get("high", 80),
                "source": c.get("source", "tablet")}
