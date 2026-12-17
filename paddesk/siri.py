"""Siri and Shortcuts links ("Atajos"): one secret web address per button.

The iPhone's Shortcuts app ("Get Contents of URL", method POST) can press a PadDesk button, so it works with
"Hey Siri…", the Action button, Back Tap, Control Center, automations, and also with Android apps like HTTP Shortcuts
or a Stream Deck. Each link:

* presses only the button it was made for (it can't run anything else, read the screen or change settings);
* is a random 192-bit secret; the PC keeps only its hash and the link is shown once;
* only acts on POST (opening it in a browser just shows how to set it up);
* is refused from web pages on other sites (Origin check), and addresses that try wrong links get blocked;
* can be removed from the editor at any time; from outside home it only works if remote access allows it.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time

from .log import log
from .paths import DATA_DIR

STORE = os.path.join(DATA_DIR, "shortcuts.json")
MAX = 60
PREFIX = "/api/sc/"
FAILS, WINDOW, BAN = 15, 600, 3600


def _hash(token):
    return hashlib.sha256(("paddesk-sc:" + str(token)).encode("utf-8")).hexdigest()


class Shortcuts:
    def __init__(self, cfg=None, store=STORE, clock=time.time):
        self.cfg, self.path, self.clock = cfg, store, clock
        self.lock = threading.Lock()
        self.items, self.fails, self.bans = [], {}, {}
        try:
            with open(self.path, encoding="utf-8") as f:
                self.items = [x for x in json.load(f).get("items", []) if isinstance(x, dict) and x.get("hash")][:MAX]
        except (OSError, ValueError, AttributeError):
            pass

    def _save(self):
        tmp = self.path + ".tmp"
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"items": self.items}, f, indent=1, ensure_ascii=False)
            os.replace(tmp, self.path)
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass
        except OSError as e:
            log.warning("[shortcuts] could not save: %s", e)

    def create(self, page, button):
        """New link for a button. Returns (public item, secret token). The token is never stored."""
        cfg = self.cfg.get()
        page, button = int(page), int(button)
        b = cfg["pages"][page]["buttons"][button]          # IndexError if it doesn't exist
        if (b.get("action") or {}).get("type") == "folder":
            raise ValueError("folder")
        with self.lock:
            if len(self.items) >= MAX:
                raise ValueError("full")
            token = "pd_" + secrets.token_urlsafe(24)
            it = {"id": secrets.token_hex(4), "hash": _hash(token), "page": page, "button": button,
                  "label": str(b.get("label") or "?")[:60], "icon": str(b.get("icon") or "")[:8],
                  "pageName": str(cfg["pages"][page].get("name") or "")[:60], "created": self.clock(), "used": 0, "uses": 0}
            self.items.append(it)
            self._save()
        return self._pub(it), token

    def find(self, token):
        if not token or len(token) > 100 or not re.match(r"^pd_[A-Za-z0-9_\-]+$", token):
            return None
        h = _hash(token)
        with self.lock:
            for it in self.items:
                if hmac.compare_digest(it["hash"], h):
                    return it
        return None

    def resolve(self, it):
        """(page, button) for a link, following the button if pages were reordered. None if it's gone."""
        pages = self.cfg.get()["pages"]

        def ok(p, b):
            try:
                x = pages[p]["buttons"][b]
            except (IndexError, KeyError, TypeError):
                return False
            return str(x.get("label") or "?")[:60] == it["label"] and (x.get("action") or {}).get("type") != "folder"

        if ok(it["page"], it["button"]):
            return it["page"], it["button"]
        for p, pg in enumerate(pages):                     # same page first, then anywhere
            if pg.get("name") == it.get("pageName"):
                for b in range(len(pg.get("buttons") or [])):
                    if ok(p, b):
                        return p, b
        for p, pg in enumerate(pages):
            for b in range(len(pg.get("buttons") or [])):
                if ok(p, b):
                    return p, b
        return None

    def used(self, it):
        with self.lock:
            it["used"], it["uses"] = self.clock(), int(it.get("uses", 0)) + 1
            self._save()

    def revoke(self, sid):
        with self.lock:
            n = len(self.items)
            self.items = [x for x in self.items if x["id"] != sid]
            if len(self.items) != n:
                self._save()
                return True
        return False

    def _pub(self, it):
        return {k: it.get(k) for k in ("id", "page", "button", "label", "icon", "pageName", "created", "used", "uses")}

    def public(self):
        with self.lock:
            items = [self._pub(x) for x in self.items]
        for x, it in zip(items, list(self.items)):
            x["missing"] = self.resolve(it) is None
        return items

    # wrong links from one address
    def banned(self, ip):
        with self.lock:
            t = self.bans.get(ip)
            return bool(t and self.clock() < t)

    def fail(self, ip):
        with self.lock:
            now = self.clock()
            if len(self.fails) > 5000:
                self.fails = {}
            lst = [t for t in self.fails.get(ip, []) if now - t < WINDOW] + [now]
            self.fails[ip] = lst
            if len(lst) >= FAILS:
                self.bans[ip] = now + BAN
                self.fails.pop(ip, None)
                log.warning("[shortcuts] %s blocked for 1 h: too many wrong links", ip)
