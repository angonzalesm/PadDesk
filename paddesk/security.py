"""Protection of the tablet API.

* PIN guard: wrong PINs are counted for the whole agent, not per connection, inside one lock — so firing thousands
  of guesses in parallel doesn't help. 10 wrong PINs in 10 minutes lock the PIN for 15 minutes; every new lock
  doubles (up to 24 h) until the right PIN is used again. While locked nothing gets in, not even the right PIN.
  The editor on this PC can unlock it.
* Origin check: browsers send an Origin header with cross-site requests. Only pages served by a PadDesk on your
  local network (private IPs, .local names, localhost) may talk to the tablet API — a website on the internet can't,
  even if it's open in a browser on your network.
* Weak PINs: new PINs need 6+ digits and can't be an obvious sequence.
"""
import hmac
import ipaddress
import re
import secrets
import threading
import time
from urllib.parse import urlparse

WINDOW = 10 * 60
MAX_FAILS = 10
BASE_LOCK = 15 * 60
MAX_LOCK = 24 * 3600
WEAK = {"1234", "0000", "1111", "123456", "654321", "000000", "111111", "123123", "121212", "112233", "999999", "1234567",
        "12345678", "123456789", "987654", "4321", "2580", "147258", "159753", "666666", "888888", "777777", "222222", "555555"}


def random_pin(n=6):
    while True:
        p = "".join(secrets.choice("0123456789") for _ in range(n))
        if not weak_pin(p):
            return p


def weak_pin(pin):
    pin = str(pin)
    if len(pin) < 6 or pin in WEAK or len(set(pin)) <= 2:
        return True
    steps = {(int(b) - int(a)) % 10 for a, b in zip(pin, pin[1:])}       # 4567890 and 3210987 count as sequences
    return steps in ({1}, {9}, {0})


class PinGuard:
    def __init__(self, clock=time.time, on_lock=None):
        self.clock, self.on_lock = clock, on_lock
        self.lock = threading.Lock()
        self.fails = []                 # timestamps
        self.locked_until = 0.0
        self.strikes = 0                # locks since the last good PIN
        self.last_ips = []

    def check(self, given, pin, ip=""):
        """True/False; 'locked' while locked. Atomic, so parallel guesses can't race past the counter."""
        with self.lock:
            now = self.clock()
            if now < self.locked_until:
                return "locked"
            if not given:
                return False                # no PIN at all isn't a guess (first load, login screen)
            ok = bool(pin) and hmac.compare_digest(str(given or "").encode("utf-8"), str(pin).encode("utf-8"))
            if ok:
                self.strikes = 0
                return True
            self.fails = [t for t in self.fails if now - t < WINDOW] + [now]
            if ip and ip not in self.last_ips:
                self.last_ips = (self.last_ips + [ip])[-5:]
            if len(self.fails) >= MAX_FAILS:
                self.strikes += 1
                self.locked_until = now + min(MAX_LOCK, BASE_LOCK * 2 ** (self.strikes - 1))
                self.fails = []
                cb, until, ips = self.on_lock, self.locked_until, list(self.last_ips)
            else:
                return False
        if cb:
            try:
                cb(until, ips)
            except Exception:
                pass
        return False

    def unlock(self):
        with self.lock:
            self.locked_until, self.fails, self.strikes = 0.0, [], 0

    def status(self):
        now = self.clock()
        return {"locked": now < self.locked_until, "until": self.locked_until if now < self.locked_until else None,
                "recentFails": len([t for t in self.fails if now - t < WINDOW]), "ips": list(self.last_ips)}


def _private_host(host):
    host = (host or "").strip("[]").lower()
    if host in ("localhost",) or host.endswith((".local", ".localhost", ".ts.net", ".lan", ".home.arpa")):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip in CGNAT      # CGNAT: Tailscale / ZeroTier

CGNAT = ipaddress.ip_network("100.64.0.0/10")


def origin_allowed(origin):
    """No Origin (same page, apps, curl) is fine; otherwise it must be a PadDesk page on the local network."""
    if origin is None or origin == "":
        return True
    if origin == "null":
        return False
    u = urlparse(origin)
    return u.scheme in ("http", "https") and _private_host(u.hostname) and not re.search(r"[^\w.\-\[\]:]", u.netloc)
