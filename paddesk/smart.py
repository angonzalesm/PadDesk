"""Smart dock: learns which buttons you press at each time of day and suggests them first ("For you").

Everything stays on this PC (smart.json). Scores decay a little every day, so new habits take over old ones.
Buckets: weekday / weekend × 3-hour slot of the day.
"""
import json
import os
import threading
import time

from .paths import DATA_DIR

SMART_PATH = os.path.join(DATA_DIR, "smart.json")
DECAY = 0.93            # per day
MIN_SCORE = 1.5         # a button must have been used a few times before it's suggested
MAX = 8


def _bucket(ts=None):
    lt = time.localtime(ts or time.time())
    return "%s%d" % ("e" if lt.tm_wday >= 5 else "d", lt.tm_hour // 3)


class Smart:
    def __init__(self, cfg, path=SMART_PATH):
        self.cfg, self.path = cfg, path
        self.lock = threading.Lock()
        self.scores = {}            # bucket -> {"page|button": score}
        self.day = time.strftime("%Y-%m-%d")
        self.rev = 0
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            self.scores, self.day = d.get("scores", {}), d.get("day", self.day)
        except Exception:
            pass

    def _decay(self):
        today = time.strftime("%Y-%m-%d")
        if today == self.day:
            return
        try:
            days = max(1, (time.mktime(time.strptime(today, "%Y-%m-%d")) - time.mktime(time.strptime(self.day, "%Y-%m-%d"))) // 86400)
        except ValueError:
            days = 1
        f = DECAY ** days
        for b in self.scores.values():
            for k in list(b):
                b[k] *= f
                if b[k] < 0.2:
                    del b[k]
        self.day = today

    def record(self, page, button, ts=None):
        if not self.cfg.get().get("smart", {}).get("on", True):
            return
        with self.lock:
            self._decay()
            b = self.scores.setdefault(_bucket(ts), {})
            k = "%d|%d" % (int(page), int(button))
            b[k] = b.get(k, 0.0) + 1.0
            self.rev += 1
            self._save()

    def _save(self):
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"day": self.day, "scores": self.scores}, f)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def suggest(self, ts=None):
        """[[page, button], …] for now, best first; only buttons that still exist and aren't folders."""
        cfg = self.cfg.get()
        if not cfg.get("smart", {}).get("on", True):
            return []
        cur = _bucket(ts)
        kind, slot = cur[0], int(cur[1:])
        total = {}
        with self.lock:
            for bk, w in ((cur, 1.0), ("%s%d" % (kind, (slot - 1) % 8), 0.5), ("%s%d" % (kind, (slot + 1) % 8), 0.5),
                          ("%s%d" % ("d" if kind == "e" else "e", slot), 0.3)):
                for k, v in self.scores.get(bk, {}).items():
                    total[k] = total.get(k, 0.0) + v * w
        out = []
        for k, v in sorted(total.items(), key=lambda kv: -kv[1]):
            if v < MIN_SCORE:
                break
            p, b = (int(x) for x in k.split("|"))
            try:
                btn = cfg["pages"][p]["buttons"][b]
            except (IndexError, KeyError):
                continue
            if (btn.get("action") or {}).get("type") == "folder":
                continue
            out.append([p, b])
            if len(out) >= MAX:
                break
        return out

    def reset(self):
        with self.lock:
            self.scores = {}
            self.rev += 1
            self._save()
