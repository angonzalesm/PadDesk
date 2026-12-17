"""Remote access without third parties ("Acceso remoto" / "Away from home").

Your phone or tablet connects straight to your PC over the internet: no account, no relay server, no company in
between. What keeps it safe:

* Off by default. Its own port, HTTPS only, with PadDesk's own certificate authority (the one the camera feature
  already uses), so nobody on the way can read or change anything.
* Pairing first. Until a device is paired it only gets a pairing screen. The editor (this PC only) shows a one-time
  code: 8 characters, valid 10 minutes, gone after 5 wrong tries. The device trades it for a 256-bit key that lives
  in a cookie the page's own scripts can't read (HttpOnly, Secure, SameSite=Strict). The PC only keeps a hash of
  each key, and you can remove any device from the editor at any time.
* Then the PIN, as always: two locks, something you have and something you know.
* The editor and its API never answer on this port.
* Permissions per feature: buttons on; trackpad, screen and files off until you turn them on.
* Addresses that keep knocking with bad keys or codes are blocked for an hour. Every new connection shows in the
  island and in the log.
* Optional time limit ("on for 8 hours").

To be reachable from outside, the PC needs a public address (not behind CGNAT) and the port forwarded in the
router. The editor can ask the router to forward it with UPnP, which talks only to your router, and it tells you
when your connection is behind CGNAT (then direct access can't work and the guide explains the options).
"""
import copy
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookies import SimpleCookie
from xml.etree import ElementTree as ET

from .log import log
from .paths import DATA_DIR

STORE = os.path.join(DATA_DIR, "away.json")
COOKIE = "pd_dev"
COOKIE_AGE = 365 * 86400
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"      # no 0/O, 1/I/L: easy to type from a screen
CODE_LEN = 8
CODE_TTL = 600
CODE_TRIES = 5
IP_WINDOW, IP_FAILS, IP_BAN = 600, 20, 3600
MAX_DEVICES = 10
HOURS = (0, 1, 2, 4, 8, 12, 24, 72)
DEFAULT_AWAY = {"on": False, "port": 8790, "host": "", "hours": 0, "upnp": False,
                "allow": {"buttons": True, "trackpad": False, "screen": False, "files": False, "shortcuts": False}}

FEATURES = {
    "screen": ("/api/xstream", "/api/xframe", "/api/frame", "/api/mirror-targets", "/api/screen", "/api/sendwin"),
    "trackpad": ("/api/xinput", "/api/pointer", "/api/key"),
    "files": ("/api/upload", "/api/outbox", "/api/outbox/file", "/api/clipboard"),
}
NEVER = ("/api/presence", "/api/battery")      # only make sense for a tablet sitting next to the PC
READ = ("/", "/index.html", "/api/state", "/api/events", "/api/art", "/wallpaper.jpg", "/nosleep.mp4", "/api/activity")
PUBLIC = ("/icon.png", "/apple-touch-icon.png", "/apple-touch-icon-precomposed.png", "/manifest.json", "/paddesk-ca.crt")
HOST_RE = re.compile(r"^[A-Za-z0-9.\-]{1,253}$|^[0-9A-Fa-f:]{2,45}$")


def public_path(path):
    return path in PUBLIC or bool(re.match(r"^/i18n/[a-z]{2}\.json$", path))


def feature(path):
    """What a path needs on the remote port: None = never, 'read' = always (after pairing + PIN)."""
    if path in NEVER:
        return None
    for f, paths in FEATURES.items():
        if path in paths:
            return f
    if path in READ:
        return "read"
    return "buttons"


def normalize(raw):
    a = copy.deepcopy(DEFAULT_AWAY)
    raw = raw if isinstance(raw, dict) else {}
    a["on"] = bool(raw.get("on", False))
    a["upnp"] = bool(raw.get("upnp", False))
    try:
        a["port"] = max(1024, min(65535, int(raw.get("port", 8790))))
    except (TypeError, ValueError):
        a["port"] = 8790
    host = str(raw.get("host") or "").strip().strip("[]").lower()
    host = re.sub(r"^https?://", "", host).split("/")[0]
    if host and ":" in host and host.count(":") == 1:           # "name:port" pasted by mistake
        host = host.split(":")[0]
    a["host"] = host if host and HOST_RE.match(host) else ""
    try:
        a["hours"] = int(raw.get("hours", 0))
    except (TypeError, ValueError):
        a["hours"] = 0
    if a["hours"] not in HOURS:
        a["hours"] = 0
    allow = raw.get("allow") if isinstance(raw.get("allow"), dict) else {}
    for k in a["allow"]:
        if k in allow:
            a["allow"][k] = bool(allow[k])
    return a


def _hash(token):
    return hashlib.sha256(("paddesk-away:" + str(token)).encode("utf-8")).hexdigest()


def _clean_name(name):
    name = re.sub(r"[\x00-\x1f<>\"'&]", "", str(name or "")).strip()
    return name[:40]


def cookie_header(token):
    return "%s=%s; Max-Age=%d; Path=/; Secure; HttpOnly; SameSite=Strict" % (COOKIE, token, COOKIE_AGE)


def cookie_token(header):
    try:
        c = SimpleCookie()
        c.load(header or "")
        return c[COOKIE].value if COOKIE in c else ""
    except Exception:
        return ""


def classify(ip):
    """'public', 'cgnat' (100.64/10: the ISP shares one address between many homes), 'private' (another router in
    front of yours) or 'none'."""
    try:
        a = ipaddress.ip_address(str(ip).strip())
    except ValueError:
        return "none"
    if a.version == 4 and a in ipaddress.ip_network("100.64.0.0/10"):
        return "cgnat"
    if a.is_private or a.is_loopback or a.is_link_local or a.is_unspecified:
        return "private"
    return "public"


class Away:
    def __init__(self, cfg=None, live=None, store=STORE, clock=time.time, factory=None, ips=None):
        self.cfg, self.live, self.path, self.clock = cfg, live, store, clock
        self.factory, self.ips = factory, ips or (lambda: [])
        self.lock = threading.RLock()
        self.devices, self.until, self.mapped = [], 0.0, 0
        self.code = None
        self.fails, self.bans, self.noted = {}, {}, {}
        self.server, self.server_key, self.was_on = None, None, False
        self.router = {}
        self._dirty_at = 0.0
        self._load()
        self._watch = None

    # ------------------------------------------------------------ storage (hashes only, never the keys)
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.devices = [x for x in d.get("devices", []) if isinstance(x, dict) and x.get("hash")][:MAX_DEVICES]
            self.until = float(d.get("until") or 0)
            self.mapped = int(d.get("mapped") or 0)
        except (OSError, ValueError, TypeError):
            pass

    def _save(self):
        tmp = self.path + ".tmp"
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"devices": self.devices, "until": self.until, "mapped": self.mapped}, f, indent=1)
            os.replace(tmp, self.path)
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass
        except OSError as e:
            log.warning("[remote] could not save devices: %s", e)

    # ------------------------------------------------------------ settings
    def settings(self):
        return normalize(self.cfg.get().get("away") if self.cfg else {})

    def active(self):
        s = self.settings()
        return bool(s["on"]) and (not self.until or self.clock() < self.until)

    def allowed(self, feat):
        return feat == "read" or bool(self.settings()["allow"].get(feat))

    # ------------------------------------------------------------ pairing
    def new_code(self):
        with self.lock:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN))
            self.code = {"code": code, "exp": self.clock() + CODE_TTL, "tries": 0}
            return code, self.code["exp"]

    def cancel_code(self):
        with self.lock:
            self.code = None

    def pair(self, given, name="", ip=""):
        """Trade the one-time code for a device key. Returns the key, None (wrong/expired) or raises ValueError (full)."""
        given = re.sub(r"[^A-Z0-9]", "", str(given or "").upper())[:32]
        with self.lock:
            c = self.code
            if not c or self.clock() > c["exp"]:
                self.code = None
                return None
            c["tries"] += 1
            if not hmac.compare_digest(given.encode(), c["code"].encode()):
                if c["tries"] >= CODE_TRIES:
                    self.code = None
                    log.warning("[remote] pairing code cancelled after %d wrong tries (last from %s)", CODE_TRIES, ip)
                return None
            self.code = None
            if len(self.devices) >= MAX_DEVICES:
                raise ValueError("full")
            token = secrets.token_urlsafe(32)
            now = self.clock()
            dev = {"id": secrets.token_hex(4), "name": _clean_name(name) or "Dispositivo", "hash": _hash(token),
                   "created": now, "seen": now, "ip": ip}
            self.devices.append(dev)
            self.noted[dev["id"]] = now
            self._save()
        self._note(dev, ip, paired=True)
        return token

    def check(self, token, ip=""):
        """The paired device for a key, or None."""
        if not token or len(token) > 200:
            return None
        h = _hash(token)
        with self.lock:
            for d in self.devices:
                if hmac.compare_digest(d["hash"], h):
                    now = self.clock()
                    if d.get("ip") != ip or now - d.get("seen", 0) > 60:
                        moved = d.get("ip") != ip
                        d["seen"], d["ip"] = now, ip
                        if moved or now - self._dirty_at > 300:
                            self._dirty_at = now
                            self._save()
                    if now - self.noted.get(d["id"], 0) > 1800:
                        self._note(d, ip)
                    self.noted[d["id"]] = now
                    return d
        return None

    def rename(self, did, name):
        with self.lock:
            for d in self.devices:
                if d["id"] == did:
                    d["name"] = _clean_name(name) or d["name"]
                    self._save()
                    return True
        return False

    def revoke(self, did):
        with self.lock:
            n = len(self.devices)
            self.devices = [] if did == "*" else [d for d in self.devices if d["id"] != did]
            if len(self.devices) != n:
                self._save()
                log.info("[remote] device access removed (%s)", did)
                return True
        return False

    def _note(self, dev, ip, paired=False):
        title = "Dispositivo emparejado / Device paired" if paired else "Conexión remota / Remote access"
        log.warning("[remote] %s: %s from %s", "paired" if paired else "connected", dev["name"], ip)
        if self.live:
            try:
                self.live.add("away", title, "%s · %s" % (dev["name"], ip), icon="🌐", ttl=20)
            except Exception:
                pass

    # ------------------------------------------------------------ knocking
    def banned(self, ip):
        with self.lock:
            t = self.bans.get(ip)
            if t and self.clock() < t:
                return True
            if t:
                self.bans.pop(ip, None)
            return False

    def fail(self, ip):
        with self.lock:
            now = self.clock()
            if len(self.fails) > 5000:
                self.fails = {k: v for k, v in self.fails.items() if v and now - v[-1] < IP_WINDOW}
            lst = [t for t in self.fails.get(ip, []) if now - t < IP_WINDOW] + [now]
            self.fails[ip] = lst
            if len(lst) >= IP_FAILS:
                self.bans[ip] = now + IP_BAN
                self.fails.pop(ip, None)
                log.warning("[remote] %s blocked for 1 h: too many bad keys or codes", ip)

    # ------------------------------------------------------------ editor view
    def public(self):
        s = self.settings()
        now = self.clock()
        with self.lock:
            code = None
            if self.code and now < self.code["exp"]:
                code = {"exp": self.code["exp"], "tries": self.code["tries"]}
            return {
                "settings": s, "active": self.active(), "running": self.server is not None,
                "until": self.until if s["on"] and self.until else 0, "now": now,
                "devices": [{k: d.get(k) for k in ("id", "name", "created", "seen", "ip")} for d in self.devices],
                "code": code, "url": self.url(), "router": self.router, "mapped": self.mapped,
                "blocked": sorted(ip for ip, t in self.bans.items() if t > now),
            }

    def url(self):
        s = self.settings()
        host = s["host"]
        if not host:
            return ""
        if ":" in host:
            host = "[%s]" % host
        return "https://%s%s" % (host, "" if s["port"] == 443 else ":%d" % s["port"])

    # ------------------------------------------------------------ server lifecycle
    def apply(self):
        """Start, restart or stop the remote server to match the settings. Called at start-up and after each save."""
        s = self.settings()
        with self.lock:
            if s["on"] and not self.was_on:
                self.until = self.clock() + s["hours"] * 3600 if s["hours"] else 0.0
                self._save()
            elif not s["on"] and self.until:
                self.until = 0.0
                self._save()
            self.was_on = s["on"]
        key = (s["port"], s["host"])
        want = self.active() and self.factory is not None
        if self.server and (not want or self.server_key != key):
            self._stop()
        if want and not self.server:
            self._start(s)
        if s["upnp"] and want and self.mapped != s["port"]:
            threading.Thread(target=self.router_open, daemon=True, name="upnp").start()
        elif self.mapped and (not want or not s["upnp"] or self.mapped != s["port"]):
            threading.Thread(target=self.router_close, daemon=True, name="upnp").start()
        if want and self._watch is None:
            self._watch = threading.Thread(target=self._watcher, daemon=True, name="away")
            self._watch.start()

    def _start(self, s):
        from . import secure
        try:
            crt, key, _ = secure.ensure(self.ips(), names=[s["host"]] if s["host"] else [], leaf="away")
            srv = self.factory(s["port"])
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(crt, key)
            srv.socket = ctx.wrap_socket(srv.socket, server_side=True, do_handshake_on_connect=False)
            threading.Thread(target=srv.serve_forever, daemon=True, name="away-https").start()
            self.server, self.server_key = srv, (s["port"], s["host"])
            log.info("  Remote access:     %s (paired devices + PIN)", self.url() or "https://<public address>:%d" % s["port"])
        except Exception as e:
            self.server = None
            log.warning("[remote] could not start on port %s: %s", s["port"], e)

    def _stop(self):
        srv, self.server = self.server, None
        if srv:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
            log.info("[remote] remote access stopped")

    def _watcher(self):
        last_renew = self.clock()
        while True:
            time.sleep(20)
            try:
                s = self.settings()
                if s["on"] and self.until and self.clock() >= self.until:
                    log.info("[remote] time limit reached: remote access turned off")
                    d = copy.deepcopy(self.cfg.get())
                    d.setdefault("away", {})["on"] = False
                    self.cfg.save(d)
                    self.apply()
                    if self.live:
                        self.live.add("away", "Acceso remoto apagado / Remote access off", "⏱", icon="🌐", ttl=15)
                elif self.server and s["upnp"] and self.clock() - last_renew > 1800:
                    last_renew = self.clock()
                    self.router_open()
            except Exception as e:
                log.info("[remote] watcher: %s", e)

    def shutdown(self):
        self._stop()
        if self.mapped:
            self.router_close()

    # ------------------------------------------------------------ router (UPnP, talks only to your router)
    def router_check(self):
        try:
            gw = upnp_gateway()
            ext = upnp_call(gw, "GetExternalIPAddress").get("NewExternalIPAddress", "")
            self.router = {"ok": True, "externalIp": ext, "kind": classify(ext), "router": gw["name"], "at": self.clock()}
        except Exception as e:
            self.router = {"ok": False, "error": str(e), "at": self.clock()}
        return self.router

    def router_open(self):
        s = self.settings()
        res = self.router_check()
        if not res.get("ok"):
            return res
        try:
            gw = upnp_gateway()
            upnp_call(gw, "AddPortMapping", [
                ("NewRemoteHost", ""), ("NewExternalPort", s["port"]), ("NewProtocol", "TCP"),
                ("NewInternalPort", s["port"]), ("NewInternalClient", local_ip_towards(gw["host"])),
                ("NewEnabled", 1), ("NewPortMappingDescription", "PadDesk remote access"), ("NewLeaseDuration", 0)])
            with self.lock:
                self.mapped = s["port"]
                self._save()
            self.router.update({"mapped": s["port"]})
            log.info("[remote] router forwards TCP %d to this PC (UPnP)", s["port"])
        except Exception as e:
            self.router.update({"mapError": str(e)})
        return self.router

    def router_close(self):
        port = self.mapped
        if not port:
            return {"ok": True}
        try:
            gw = upnp_gateway()
            upnp_call(gw, "DeletePortMapping", [("NewRemoteHost", ""), ("NewExternalPort", port), ("NewProtocol", "TCP")])
            log.info("[remote] router no longer forwards TCP %d", port)
        except Exception as e:
            log.info("[remote] could not remove the router rule: %s", e)
        with self.lock:
            self.mapped = 0
            self._save()
        self.router.pop("mapped", None)
        return {"ok": True}


# ---------------------------------------------------------------- minimal UPnP IGD client (stdlib)
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_SERVICES = ("urn:schemas-upnp-org:service:WANIPConnection:2", "urn:schemas-upnp-org:service:WANIPConnection:1",
             "urn:schemas-upnp-org:service:WANPPPConnection:1")


def _private_host(host):
    try:
        a = ipaddress.ip_address(host)
        return a.is_private or a.is_link_local
    except ValueError:
        return False


def upnp_discover(timeout=2.5):
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\n"
           "ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n\r\n").encode()
    found = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        s.settimeout(timeout)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.sendto(msg, ("239.255.255.250", 1900))
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, _ = s.recvfrom(4096)
            except socket.timeout:
                break
            m = re.search(rb"(?im)^location:\s*(\S+)", data)
            if m:
                loc = m.group(1).decode("latin-1")
                if loc not in found:
                    found.append(loc)
    finally:
        s.close()
    return found


def parse_description(xml_bytes, location):
    """(control URL, service type, router name) from the router's device description."""
    root = ET.fromstring(xml_bytes)
    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}")[0] + "}"
    base = (root.findtext(ns + "URLBase") or location).strip()
    name = root.findtext(".//%sfriendlyName" % ns) or "router"
    services = {sv.findtext(ns + "serviceType"): sv.findtext(ns + "controlURL") for sv in root.iter(ns + "service")}
    for st in _SERVICES:
        if services.get(st):
            return urllib.parse.urljoin(base, services[st].strip()), st, name.strip()[:60]
    raise RuntimeError("router without WAN connection service")


_GW = {}


def upnp_gateway(fresh=False):
    if _GW.get("url") and not fresh and time.time() - _GW.get("at", 0) < 600:
        return _GW
    locs = upnp_discover()
    if not locs:
        raise RuntimeError("no UPnP router found (UPnP may be off in the router)")
    last = None
    for loc in locs:
        host = urllib.parse.urlparse(loc).hostname or ""
        if not _private_host(host):             # only ever talk to a router on this network
            continue
        try:
            with _NO_PROXY.open(loc, timeout=4) as r:
                url, st, name = parse_description(r.read(200_000), loc)
            if not _private_host(urllib.parse.urlparse(url).hostname or ""):
                continue
            _GW.clear()
            _GW.update({"url": url, "type": st, "name": name, "host": host, "at": time.time()})
            return _GW
        except Exception as e:
            last = e
    raise RuntimeError("router answered but can't forward ports (%s)" % (last or "no usable service"))


def soap_envelope(stype, action, args=()):
    from xml.sax.saxutils import escape
    body = "".join("<%s>%s</%s>" % (k, escape(str(v)), k) for k, v in args)
    return ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:%s xmlns:u="%s">%s</u:%s>'
            '</s:Body></s:Envelope>' % (action, stype, body, action)).encode("utf-8")


def parse_soap(xml_bytes):
    out = {}
    for el in ET.fromstring(xml_bytes).iter():
        tag = el.tag.split("}")[-1]
        if tag.startswith("New") or tag in ("errorCode", "errorDescription"):
            out[tag] = (el.text or "").strip()
    return out


def upnp_call(gw, action, args=()):
    req = urllib.request.Request(gw["url"], data=soap_envelope(gw["type"], action, args), method="POST", headers={
        "Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": '"%s#%s"' % (gw["type"], action)})
    try:
        with _NO_PROXY.open(req, timeout=5) as r:
            return parse_soap(r.read(100_000))
    except urllib.error.HTTPError as e:
        try:
            d = parse_soap(e.read(100_000))
        except Exception:
            d = {}
        raise RuntimeError("router refused %s: %s %s" % (action, d.get("errorCode", e.code), d.get("errorDescription", "")))


def local_ip_towards(host):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((host, 1900))
        return s.getsockname()[0]
    finally:
        s.close()
