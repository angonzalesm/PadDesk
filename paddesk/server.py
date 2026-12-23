"""HTTP server: tablet panel (PIN-protected, CORS-enabled for multi-PC) and editor (this PC only)."""
import copy
import glob
import hmac
import io
import json
import os
import platform
import re
import socket
import time
import urllib.parse
import urllib.request
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psutil

from . import VERSION, actions, api38, autostart, pro, security
from .actions import run_action
from .config import MEDIA_KEYS, check_action, resolve_button
from .log import log
from .paths import ASSETS_DIR, CONFIG_PATH, I18N_DIR, PACKS_DIR, PLATFORM, THEMES_DIR, WALLPAPER_PATH, WEB_DIR
from .weather import geocode

APP = None          # set by app.py


def _on_lock(until, ips):
    mins = int(round((until - time.time()) / 60))
    log.warning("[security] %d wrong PINs: tablet access locked for %d min (from %s)", security.MAX_FAILS, mins, ", ".join(ips) or "?")
    try:
        APP.live.add("security", "PIN bloqueado / PIN locked", "%d min · %s" % (mins, ", ".join(ips)), icon="🛡️", ttl=60)
    except Exception:
        pass


GUARD = security.PinGuard(on_lock=_on_lock)
PANEL_API = ("/api/state", "/api/art", "/api/press", "/api/media", "/api/join", "/api/volume", "/api/pbi/refresh",
             "/api/window", "/api/clipboard", "/api/output", "/api/brightness", "/api/dnd", "/api/reminder", "/api/screen",
             "/api/events", "/api/routine", "/api/onair", "/api/pointer", "/api/key", "/api/frame", "/api/mirror-targets",
             "/api/activity", "/api/ai", "/api/voice", "/api/notif-open", "/api/widget-size",
             "/api/xframe", "/api/xstream", "/api/xinput") + api38.PANEL_ROUTES


def lan_ips():
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for name, addrs in psutil.net_if_addrs().items():
            low = name.lower()
            if any(x in low for x in ("vethernet", "virtualbox", "vmware", "docker", "wsl", "loopback")):
                continue
            for a in addrs:
                if a.family == socket.AF_INET and not a.address.startswith(("127.", "169.254.")) \
                        and a.address not in ips:
                    ips.append(a.address)
    except Exception:
        pass
    return ips or ["127.0.0.1"]


def load_packs():
    packs = []
    for p in sorted(glob.glob(os.path.join(PACKS_DIR, "*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                packs.append(json.load(f))
        except Exception as e:
            log.warning("[packs] %s: %s", os.path.basename(p), e)
    return packs


class Handler(BaseHTTPRequestHandler):
    server_version = "PadDesk/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    # ---------------------------------------------------------- responses
    def _cors(self):
        origin = self.headers.get("Origin")
        if self.path.split("?")[0] in PANEL_API and origin and security.origin_allowed(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Expose-Headers", "X-Hash")

    def _send(self, code, body, ctype, cache=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self._cors()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code, obj):
        if code == 401 and getattr(self, "_locked", False):
            st = GUARD.status()
            code, obj = 429, {"error": "locked", "until": st["until"]}
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _file(self, path, ctype, cache=False):
        try:
            with open(path, "rb") as f:
                self._send(200, f.read(), ctype, cache)
        except OSError:
            self._json(404, {"error": "not found"})

    def _ranged(self, path, ctype):
        """File with Range support: Safari on iOS won't play video without it."""
        with open(path, "rb") as f:
            data = f.read()
        size = len(data)
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if not m:
            self.send_response(200)
            start, end = 0, size - 1
        else:
            a, b = m.group(1), m.group(2)
            if a == "":
                start, end = max(0, size - int(b or 0)), size - 1
            else:
                start, end = int(a), min(int(b) if b else size - 1, size - 1)
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        chunk = data[start:end + 1]
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(chunk)))
        self.send_header("Cache-Control", "max-age=86400")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(chunk)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 2_000_000:
            raise ValueError("too large")
        return json.loads(self.rfile.read(n) or b"{}")

    # ---------------------------------------------------------- security
    def _authed(self):
        return self._pin_ok(self.headers.get("X-PIN", ""))

    def _pin_ok(self, given):
        """PIN check shared by every tablet route: origin first, then the global guard (see security.py)."""
        self._locked = False
        if not self._origin_ok():
            return False
        res = GUARD.check(given, str(APP.cfg.get().get("pin", "")), self.client_address[0])
        if res == "locked":
            self._locked = True
            return False
        if not res:
            time.sleep(0.8)
        return bool(res)

    def _origin_ok(self):
        return security.origin_allowed(self.headers.get("Origin"))

    def _still_ok(self):
        """Long streams (events, extended screen) ask this on the way: the remote port stops them when a device is
        removed or remote access is turned off."""
        return True

    def _ip(self):
        ip = self.client_address[0]
        return ip[7:] if ip.startswith("::ffff:") else ip

    def _bad_link(self, ip):
        pass

    def _shortcut(self, token, run=True):
        """Siri / Shortcuts link (siri.py): POST presses its one button; GET shows how to set it up."""
        import html
        sc, ip = getattr(APP, "shortcuts", None), self._ip()
        if sc is None:
            return self._json(404, {"error": "not found"})
        if sc.banned(ip):
            self._bad_link(ip)
            return self._json(429, {"error": "blocked"})
        if not self._origin_ok():
            return self._json(403, {"error": "origin"})
        it = sc.find(token)
        if not it:
            sc.fail(ip)
            self._bad_link(ip)
            time.sleep(0.5)
            return self._json(404, {"error": "not found"})
        if not run:
            with open(os.path.join(WEB_DIR, "shortcut.html"), encoding="utf-8") as f:
                page = f.read()
            for k, v in (("{{LABEL}}", it["label"]), ("{{ICON}}", it.get("icon") or "⚡"), ("{{PAGE}}", it.get("pageName") or "")):
                page = page.replace(k, html.escape(v, quote=True))
            return self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
        pos = sc.resolve(it)
        if not pos:
            return self._json(410, {"ok": False, "error": "Ese botón ya no existe / button no longer exists"})
        sc.used(it)
        log.info("[shortcuts] %s (from %s)", it["label"], ip)
        return self._press({"page": pos[0], "button": pos[1]})

    def _authed_q(self, q):
        """For URLs the browser loads by itself (EventSource, <img>): PIN in ?k=."""
        if self.headers.get("X-PIN"):
            return self._authed()
        return self._pin_ok(q.get("k", [""])[0])

    def _events(self, q):
        """Server-Sent Events: the panel gets every change as it happens instead of asking every second.
        Uses less battery and CPU on old iPads. Each stream lasts 10 min; EventSource reconnects by itself."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        self._cors()
        self.end_headers()
        self.close_connection = True
        w = self.wfile
        w.write(b": " + b" " * 2048 + b"\nretry: 2000\n\n")
        w.flush()
        v = q.get("v", [""])[0]
        last, beat, end = None, time.time(), time.time() + 600
        while time.time() < end and self._still_ok():
            st = self._state({"v": [v]})
            if "cfg" in st:
                v = str(st["rev"])
            cmp = json.dumps({k: x for k, x in st.items() if k != "now"}, sort_keys=True, ensure_ascii=False)
            now = time.time()
            if cmp != last:
                w.write(b"data: " + json.dumps(st, ensure_ascii=False).encode("utf-8") + b"\n\n")
                w.flush()
                last, beat = cmp, now
            elif now - beat > 15:
                w.write(b": hb\n\n")
                w.flush()
                beat = now
            time.sleep(0.5)

    def _xsource(self):
        """Frame source for the extended screen (PadDesk Pro), or None."""
        mod = pro.module()
        if mod is not None and hasattr(mod, "xscreen"):
            return mod.xscreen.engine(APP)
        if pro.status().get("demo"):
            return _demo_xsource()
        return None

    def _xcheck(self, q, query_pin=False):
        if not (self._authed_q(q) if query_pin else self._authed()):
            return self._json(401, {"error": "pin"})
        if not pro.active():
            return self._json(403, {"error": "pro"})
        if not APP.cfg.get()["remote"].get("extend"):
            return self._json(403, {"error": "extend off"})
        src = self._xsource()
        if src is None:
            return self._json(403, {"error": "pro"})
        return src

    def _xstream(self, src, q):
        """MJPEG: the <img> on the tablet shows each JPEG as it arrives (no request per frame)."""
        rc = APP.cfg.get()["remote"]
        mid = int(q.get("m", [rc.get("monitor", 1)])[0])
        xmode = rc.get("xmode", "fluid")
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=pdframe")
        self.send_header("Cache-Control", "no-store, no-cache")
        self.send_header("Pragma", "no-cache")
        self.send_header("Connection", "close")
        self._cors()
        self.end_headers()
        self.close_connection = True
        self.wfile.write(b"--pdframe\r\n")

        def keep_going():
            c = APP.cfg.get()["remote"]
            return (c.get("extend") and pro.active() and c.get("xmode", "fluid") == xmode and c.get("monitor") == mid
                    and self._still_ok())

        try:
            first = True
            for jpg in src.stream(mid, xmode, keep_going):
                part = b"Content-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpg) + jpg + b"\r\n--pdframe\r\n"
                # Browsers paint an MJPEG part only once the next one starts: send the first picture twice so a
                # still desktop shows at once instead of after the 2-second keep-alive.
                self.wfile.write(part + part if first else part)
                self.wfile.flush()
                first = False
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        except Exception as e:
            log.info("[xscreen] %s" % e)

    def _xframe(self, src, q):
        """Fallback for browsers that can't show MJPEG: one JPEG; 204 if it's the one the tablet already has."""
        rc = APP.cfg.get()["remote"]
        mid = int(q.get("m", [rc.get("monitor", 1)])[0])
        jpg = src.snapshot(mid, rc.get("xmode", "fluid"))
        h = "%08x" % (zlib.crc32(jpg) if jpg else 0)
        if not jpg or h == q.get("h", [""])[0]:
            if jpg:
                time.sleep(0.15)
            self.send_response(204)
            self._cors()
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(jpg)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Hash", h)
        self._cors()
        self.end_headers()
        self.wfile.write(jpg)

    def _is_admin(self):
        """The editor only opens from this same PC (never from the tablet or the network)."""
        if self.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
            return False
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        if host not in ("127.0.0.1", "localhost", "::1"):
            return False
        if self.command != "GET" and self.headers.get("X-PadDesk-Admin") != "1":
            return False
        return True

    # ---------------------------------------------------------- routing
    def do_OPTIONS(self):
        """CORS preflight so a panel served by one PC can control another PC."""
        origin = self.headers.get("Origin")
        if self.path.split("?")[0] in PANEL_API and origin and security.origin_allowed(origin):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "X-PIN, Content-Type")
            self.send_header("Access-Control-Max-Age", "86400")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        path, q = u.path, urllib.parse.parse_qs(u.query)
        try:
            if path in ("/", "/index.html"):
                return self._file(os.path.join(WEB_DIR, "panel.html"), "text/html; charset=utf-8")
            if path.startswith("/api/sc/"):
                return self._shortcut(path[len("/api/sc/"):], run=False)
            if path in ("/icon.png", "/apple-touch-icon.png", "/apple-touch-icon-precomposed.png"):
                return self._file(os.path.join(ASSETS_DIR, "icon.png"), "image/png", cache=True)
            m = re.match(r"^/i18n/([a-z]{2})\.json$", path)
            if m:
                return self._file(os.path.join(I18N_DIR, m.group(1) + ".json"), "application/json; charset=utf-8", cache=False)
            if path == "/manifest.json":
                return self._file(os.path.join(WEB_DIR, "manifest.json"), "application/manifest+json", cache=True)
            if path == "/wallpaper.jpg":
                k = q.get("k", [""])[0]
                if not hmac.compare_digest(k.encode(), str(APP.cfg.get()["pin"]).encode()):
                    return self._json(401, {"error": "pin"})
                return self._file(WALLPAPER_PATH, "image/jpeg")
            if path == "/paddesk-ca.crt":
                return api38.ca_public(self)
            if path in api38.PANEL_ROUTES and api38.panel_get(self, path, q):
                return
            if path == "/api/screen":
                if not self._authed():
                    return self._json(401, {"error": "pin"})
                return self._json(200, {"rev": APP.desktop.shot_rev, "data": APP.desktop.shot})
            if path == "/nosleep.mp4":
                return self._ranged(os.path.join(ASSETS_DIR, "nosleep.mp4"), "video/mp4")
            if path == "/api/events":
                if not self._authed_q(q):
                    return self._json(401, {"error": "pin"})
                return self._events(q)
            if path in ("/api/xstream", "/api/xframe"):
                src = self._xcheck(q, query_pin=path == "/api/xstream")
                if src is None:
                    return
                try:
                    return self._xstream(src, q) if path == "/api/xstream" else self._xframe(src, q)
                except Exception as e:
                    return self._json(500, {"error": str(e)})
            if path == "/api/frame":
                if not self._authed_q(q):
                    return self._json(401, {"error": "pin"})
                if not APP.cfg.get()["remote"]["mirror"]:
                    return self._json(403, {"error": "mirror off"})
                return self._send(200, APP.capture(q.get("w", ["screen"])[0]), "image/jpeg")
            if path == "/api/mirror-targets":
                if not self._authed():
                    return self._json(401, {"error": "pin"})
                if not APP.cfg.get()["remote"]["mirror"]:
                    return self._json(403, {"error": "mirror off"})
                return self._json(200, {"items": APP.mirror_targets()})
            if path == "/api/state":
                if not self._authed():
                    return self._json(401, {"error": "pin"})
                return self._json(200, self._state(q))
            if path == "/api/art":
                if not self._authed():
                    return self._json(401, {"error": "pin"})
                return self._json(200, {"artv": APP.media.artv, "data": APP.media.art})
            if path.startswith("/editor") or path.startswith("/api/admin/"):
                if not self._is_admin():
                    return self._json(403, {"error": "Editor: http://127.0.0.1:%d/editor (solo esta PC / this PC only)"
                                                      % APP.port})
                return self._admin_get(path, q)
        except Exception as e:
            log.warning("[http] GET %s: %s", path, e)
            return self._json(500, {"error": str(e)})
        self._json(404, {"error": "not found"})

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            if path.startswith("/api/admin/"):
                if not self._is_admin():
                    return self._json(403, {"error": "this PC only"})
                return self._admin_post(path)
            if path.startswith("/api/sc/"):
                return self._shortcut(path[len("/api/sc/"):])
            if path == "/api/upload":
                return api38.upload(self, urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
            if not self._authed():
                return self._json(401, {"error": "pin"})
            body = self._body()
            if path in api38.PANEL_ROUTES and api38.panel_post(self, path, body):
                return
            if path == "/api/press":
                return self._press(body)
            if path == "/api/media":
                if body.get("cmd") not in MEDIA_KEYS:
                    return self._json(400, {"ok": False, "error": "bad command"})
                run_action({"type": "media", "key": body["cmd"]})
                return self._json(200, {"ok": True})
            if path == "/api/volume":
                target = str(body.get("target", ""))
                if "mute" in body:
                    res = APP.audio.set_mute(target, body["mute"])
                else:
                    res = APP.audio.set_volume(target, body.get("value", 0))
                return self._json(200, {"ok": True, "value": res})
            if path == "/api/join":
                link = APP.calendar.link(body.get("id"))
                if not link:
                    return self._json(404, {"ok": False, "error": "Sin enlace / no link"})
                run_action({"type": "open", "target": link})
                return self._json(200, {"ok": True})
            if path == "/api/pbi/refresh":
                APP.pbi.trigger_refresh(int(body.get("idx", -1)))
                return self._json(200, {"ok": True})
            if path == "/api/window":
                return self._json(200, {"ok": APP.desktop.focus_window(body.get("id"))})
            if path == "/api/clipboard":
                if "pick" in body:
                    text = APP.desktop.clip_history[int(body["pick"])]
                else:
                    text = str(body.get("text", ""))[:20000]
                APP.desktop.set_clipboard(text)
                if body.get("paste"):
                    time.sleep(0.08)
                    actions.send_keys("mod+v")
                return self._json(200, {"ok": True})
            if path == "/api/output":
                return self._json(200, {"ok": True, "value": APP.audio.set_output(str(body.get("id")))})
            if path == "/api/brightness":
                return self._json(200, {"ok": True, "value": APP.desktop.change_brightness(body.get("value"), body.get("delta"))})
            if path == "/api/dnd":
                return self._json(200, {"ok": True, "value": APP.desktop.toggle_dnd()})
            if path == "/api/reminder":
                return self._json(200, {"ok": APP.reminders.complete(str(body.get("id")))})
            if path == "/api/routine":
                if str(body.get("id")) not in [r["id"] for r in APP.routines.public()]:
                    return self._json(404, {"ok": False, "error": "routine"})
                return self._json(200, {"ok": True, "result": APP.routines.run(str(body["id"]), "panel")})
            if path == "/api/onair":
                v = body.get("value", "toggle")
                APP.onair.set_manual(None if v == "auto" else (not APP.onair.active) if v == "toggle" else bool(v))
                return self._json(200, {"ok": True, "onair": APP.onair.public()})
            if path == "/api/voice":
                if not APP.cfg.get()["voice"]["on"]:
                    return self._json(403, {"ok": False, "error": "voice off"})
                return self._json(200, APP.voice.handle(body.get("text", ""), body.get("lang", "es")))
            if path == "/api/notif-open":
                it = APP.live.get(str(body.get("id")))
                if not it or not it.get("app"):
                    return self._json(404, {"ok": False})
                APP.live.remove(it["id"])
                w = next((w for w in APP.desktop.list_windows() if (w.get("app") or "").lower() == it["app"].lower()), None)
                if w:
                    APP.desktop.focus_window(w["id"])
                return self._json(200, {"ok": bool(w)})
            if path == "/api/widget-size":
                # The tablet may change only a widget's size (its own layout), nothing else in the config.
                from .config import WIDGET_SIZES
                wtype, size = str(body.get("type", "")), body.get("size")
                if size not in WIDGET_SIZES:
                    return self._json(400, {"ok": False, "error": "size"})
                d = copy.deepcopy(APP.cfg.get())
                w = next((w for w in d["widgets"] if w["type"] == wtype), None)
                if not w:
                    return self._json(404, {"ok": False, "error": "widget"})
                w["size"] = size
                APP.cfg.save(d)
                return self._json(200, {"ok": True, "size": size})
            if path == "/api/activity":
                APP.live.remove(str(body.get("id")))
                return self._json(200, {"ok": True})
            if path == "/api/ai":
                if not pro.active():
                    return self._json(403, {"ok": False, "error": str(pro.ProRequired("ai")), "pro": True})
                act = {"type": "ai", "prompt": str(body.get("prompt")), "source": body.get("source", "clipboard"),
                       "output": body.get("output", "show")}
                check_action(act, "AI")
                return self._json(200, {"ok": True, "result": run_action(act)})
            if path == "/api/xinput":
                rc = APP.cfg.get()["remote"]
                if not pro.active():
                    return self._json(403, {"ok": False, "error": "pro"})
                if not (rc.get("extend") and rc.get("trackpad")):
                    return self._json(403, {"ok": False, "error": "extend/trackpad off"})
                act = body.get("act")
                if act not in ("move", "click", "double", "right", "down", "up", "scroll"):
                    return self._json(400, {"ok": False, "error": "act"})
                APP.input.touch(int(body.get("m", rc.get("monitor", 1))), act, float(body.get("x", 0)), float(body.get("y", 0)),
                                max(-200, min(200, float(body.get("dx", 0)))), max(-200, min(200, float(body.get("dy", 0)))))
                return self._json(200, {"ok": True})
            if path in ("/api/pointer", "/api/key"):
                rc = APP.cfg.get()["remote"]
                if not rc["trackpad"]:
                    return self._json(403, {"ok": False, "error": "trackpad off"})
                inp = APP.input
                if path == "/api/key":
                    if "text" in body:
                        actions.type_text(str(body["text"])[:500])
                    else:
                        from .remote import KEYS
                        if str(body.get("key")) not in KEYS:
                            return self._json(400, {"ok": False, "error": "key not allowed"})
                        inp.key(str(body.get("key")))
                    return self._json(200, {"ok": True})
                sp = max(0.3, min(5.0, float(rc.get("speed", 1.6))))
                mx = sum(float(m[0]) for m in body.get("m") or [])
                my = sum(float(m[1]) for m in body.get("m") or [])
                if mx or my:
                    inp.move(max(-2000, min(2000, mx * sp)), max(-2000, min(2000, my * sp)))
                if body.get("click") in ("left", "right", "middle", "double"):
                    inp.button("left" if body["click"] == "double" else body["click"],
                               "double" if body["click"] == "double" else "click")
                if body.get("drag") in ("down", "up"):
                    inp.button("left", body["drag"])
                if body.get("scroll"):
                    inp.scroll(float(body["scroll"][0]) * sp, float(body["scroll"][1]) * sp)
                if body.get("gesture") in ("up", "down", "left", "right"):
                    inp.gesture(body["gesture"])
                return self._json(200, {"ok": True})
        except Exception as e:
            log.warning("[http] POST %s: %s", path, e)
            return self._json(500, {"ok": False, "error": str(e)})
        self._json(404, {"error": "not found"})

    do_PUT = do_POST

    # ---------------------------------------------------------- panel
    def _state(self, q):
        cfg = APP.cfg
        cfg.get()
        st = dict(APP.stats.state)
        st["rev"] = cfg.rev
        st["host"] = socket.gethostname()
        st["now"] = time.time()
        st["version"] = VERSION
        if q.get("v", [""])[0] != str(cfg.rev):
            st["cfg"] = cfg.public()
            st["cfg"]["pluginWidgets"] = {wid: w["title"] for wid, w in APP.plugins.widget_types().items()}
        st["media"] = APP.media.state if APP.media.available else None
        st["mediaAvailable"] = APP.media.available
        st["weather"] = APP.weather.data
        st["cal"] = {"rev": APP.calendar.rev, "events": APP.calendar.events, "error": APP.calendar.error}
        st["audio"] = APP.audio.state if APP.audio.available else None
        st["audioReason"] = None if APP.audio.available else APP.audio.reason
        if cfg.widget("powerbi").get("on"):
            st["pbi"] = {"items": APP.pbi.items, "error": APP.pbi.error}
        dk = APP.desktop
        st["platform"] = PLATFORM
        st["activeApp"] = {"key": dk.active_app.lower().replace(".exe", ""), "name": dk.active_pretty}
        on = {w["type"] for w in cfg.get()["widgets"] if w.get("on")}
        if "windows" in on:
            st["windows"] = dk.windows
        if "clipboard" in on:
            st["clip"] = {"rev": dk.clip_rev, "items": [h[:160] for h in dk.clip_history]}
        if "control" in on:
            st["control"] = {"brightness": dk.brightness, "dnd": dk.dnd}
        if "screen" in on:
            st["screenRev"] = dk.shot_rev
        if "fx" in on:
            st["fx"] = {"data": APP.fx.data, "error": APP.fx.error}
        if "reminders" in on:
            st["reminders"] = {"items": APP.reminders.items, "error": APP.reminders.error}
        pw = {wid: APP.plugins.data.get(wid) for wid in APP.plugins.widget_types() if wid in on}
        if pw:
            st["plugins"] = pw
        st["live"] = APP.live.public()
        st["cmd"] = APP.live.cmd
        st["onair"] = APP.onair.public()
        st["routines"] = APP.routines.public()
        if "usage" in on:
            st["usage"] = APP.usage.public()
        if APP.updater.available():
            st["update"] = APP.updater.latest["version"]
        api38.state(APP, st, (cfg.get()["theme"].get("language") or "es")[:2])
        if os.path.exists(WALLPAPER_PATH):
            st["wallpaperV"] = int(os.path.getmtime(WALLPAPER_PATH))
        return st

    def _press(self, body):
        try:
            b = resolve_button(APP.cfg.get(), body["page"], body["button"], body.get("sub"))
        except Exception:
            return self._json(400, {"ok": False, "error": "Ese botón ya no existe / button no longer exists"})
        act = b.get("hold") if body.get("hold") else b.get("action")
        if not act:
            return self._json(400, {"ok": False, "error": "Sin acción / no action"})
        try:
            res = run_action(act)
            if body.get("sub") in (None, "") and not body.get("hold"):
                APP.smart.record(body["page"], body["button"])
            log.info("[button] %s%s", b.get("label", "?"), " (hold)" if body.get("hold") else "")
            return self._json(200, {"ok": True, "result": res})
        except Exception as e:
            log.warning("[button] '%s': %s", b.get("label", "?"), e)
            return self._json(500, {"ok": False, "error": str(e)})

    # ---------------------------------------------------------- editor
    def _admin_get(self, path, q):
        if api38.admin_get(self, path, q):
            return
        if path in ("/editor", "/editor/"):
            return self._file(os.path.join(WEB_DIR, "editor.html"), "text/html; charset=utf-8")
        if path == "/api/admin/config":
            return self._json(200, APP.cfg.get())
        if path == "/api/admin/away":
            return self._json(200, APP.away.public())
        if path == "/api/admin/siri":
            return self._json(200, {"items": APP.shortcuts.public(), "bases": _sc_bases()})
        if path == "/api/admin/info":
            cfg = APP.cfg.get()
            return self._json(200, {
                "version": VERSION, "platform": platform.system(), "host": socket.gethostname(),
                "ips": lan_ips(), "port": cfg["port"], "runningPort": APP.port, "pin": cfg["pin"],
                "security": dict(GUARD.status(), weakPin=security.weak_pin(cfg["pin"])),
                "configPath": CONFIG_PATH, "demo": getattr(APP, "demo", False),
                "autostart": {"supported": autostart.supported(), "on": autostart.is_on()},
                "media": {"available": APP.media.available, "reason": APP.media.reason, "now": APP.media.state},
                "audio": {"available": APP.audio.available, "reason": APP.audio.reason, "now": APP.audio.state},
                "gpu": APP.stats.gpu_data, "cpuName": APP.stats.cpu_name,
                "calendar": {"error": APP.calendar.error, "count": len(APP.calendar.events)},
                "weather": {"error": APP.weather.error, "data": APP.weather.data},
                "pbi": {"error": APP.pbi.error, "items": APP.pbi.items, "login": APP.pbi.login},
                "os": PLATFORM, "brightness": APP.desktop.brightness, "fx": {"error": APP.fx.error},
                "reminders": {"error": APP.reminders.error},
                "wallpaper": os.path.exists(WALLPAPER_PATH),
                "plugins": len(APP.plugins.meta), "pluginErrors": len(APP.plugins.errors),
                "mdns": {"host": APP.discovery.host, "error": APP.discovery.error},
                "updates": APP.updater.public(), "onair": APP.onair.public(),
                "notifications": {"error": APP.notifications.error, "count": APP.notifications.count},
                "pro": pro.status(),
                "usage": APP.usage.public() if APP.cfg.widget("usage").get("on") else None,
            })
        if path == "/api/admin/qr.png":
            ip = q.get("ip", [""])[0]
            if ip not in lan_ips():
                return self._json(400, {"error": "unknown IP"})
            import qrcode
            url = "http://%s:%d/#k=%s" % (ip, APP.port, urllib.parse.quote(APP.cfg.get()["pin"]))
            if q.get("ca"):
                url = "http://%s:%d/paddesk-ca.crt" % (ip, APP.port)
            img = qrcode.make(url, box_size=8, border=2)
            buf = io.BytesIO()
            img.save(buf, "PNG")
            return self._send(200, buf.getvalue(), "image/png")
        if path == "/api/admin/community-pack" and q.get("url", [""])[0].startswith("local:"):
            try:
                return self._json(200, {"ok": True, "pack": local_community_item(q["url"][0])})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/community-pack":
            url = q.get("url", [""])[0]
            if not url.startswith("https://"):
                return self._json(400, {"error": "https only"})
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PadDesk/" + VERSION}), timeout=15) as r:
                    pack = json.loads(r.read(512 * 1024).decode("utf-8"))
                if not isinstance(pack, dict) or not isinstance((pack.get("page") or {}).get("buttons"), list):
                    raise ValueError("not a PadDesk pack")
                return self._json(200, {"ok": True, "pack": pack})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/monitors":
            try:
                return self._json(200, {"monitors": APP.monitors()})
            except Exception as e:
                return self._json(200, {"monitors": [], "error": str(e)})
        if path == "/api/admin/selftest":
            from . import selftest
            return self._json(200, {"checks": selftest.run(APP)})
        if path == "/api/admin/themes":
            themes = []
            for f in sorted(glob.glob(os.path.join(THEMES_DIR, "*.json"))):
                try:
                    with open(f, encoding="utf-8") as fh:
                        themes.append(json.load(fh))
                except Exception as e:
                    log.warning("[themes] %s: %s", f, e)
            return self._json(200, {"themes": themes})
        if path == "/api/admin/community-theme" and q.get("url", [""])[0].startswith("local:"):
            try:
                th = local_community_item(q["url"][0])
                th["theme"] = {k: v for k, v in (th.get("theme") or {}).items()
                               if k in ("mode", "accent", "wallpaper", "keyStyle", "glass", "keySize")}
                return self._json(200, {"ok": True, "theme": th})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/community-theme":
            url = q.get("url", [""])[0]
            if not url.startswith("https://"):
                return self._json(400, {"error": "https only"})
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PadDesk/" + VERSION}), timeout=15) as r:
                    th = json.loads(r.read(256 * 1024).decode("utf-8"))
                if not isinstance(th, dict) or not isinstance(th.get("theme"), dict):
                    raise ValueError("not a PadDesk theme")
                allowed = ("mode", "accent", "wallpaper", "keyStyle", "glass", "keySize")
                th["theme"] = {k: v for k, v in th["theme"].items() if k in allowed}
                return self._json(200, {"ok": True, "theme": th})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/geocode":
            return self._json(200, {"results": geocode(q.get("q", [""])[0])})
        if path == "/api/admin/packs":
            return self._json(200, {"packs": load_packs(), "platform": PLATFORM})
        if path == "/api/admin/plugins":
            return self._json(200, {"plugins": APP.plugins.describe(), "folder": APP.plugins.folder})
        if path == "/api/admin/apps":
            return self._json(200, {"recent": APP.desktop.recent_apps,
                                    "open": sorted({w["proc"] for w in APP.desktop.list_windows()})})
        if path == "/api/admin/shortcuts":
            from .paths import IS_MAC
            if not IS_MAC:
                return self._json(200, {"items": []})
            from . import platform_mac
            return self._json(200, {"items": platform_mac.list_shortcuts()})
        if path == "/api/admin/community":
            url = APP.cfg.get().get("communityUrl") or ""
            try:
                packs, themes = fetch_community(url, with_themes=True) if url else local_community()
                return self._json(200, {"ok": True, "packs": packs, "themes": themes})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/pbi/workspaces":
            try:
                return self._json(200, {"ok": True, "items": APP.pbi.workspaces()})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/pbi/datasets":
            try:
                return self._json(200, {"ok": True, "items": APP.pbi.datasets(q.get("ws", ["me"])[0])})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        self._json(404, {"error": "not found"})

    def _admin_post(self, path):
        body = self._body()
        if api38.admin_post(self, path, body):
            return
        if path == "/api/admin/unlock":
            GUARD.unlock()
            return self._json(200, {"ok": True})
        if path == "/api/admin/siri/new":
            try:
                item, token = APP.shortcuts.create(body.get("page"), body.get("button"))
            except (ValueError, IndexError, KeyError, TypeError) as e:
                return self._json(400, {"ok": False, "error": str(e) or "button"})
            urls = [dict(b, url=b["base"] + "/api/sc/" + token) for b in _sc_bases()]
            return self._json(200, {"ok": True, "item": item, "urls": urls, "qr": api38._qr(urls[0]["url"]) if urls else None})
        if path == "/api/admin/siri/revoke":
            return self._json(200, {"ok": APP.shortcuts.revoke(str(body.get("id", "")))})
        if path.startswith("/api/admin/away/"):
            return self._away_admin(path[len("/api/admin/away/"):], body)
        if path == "/api/admin/config":
            if security.weak_pin(body.get("pin", "")) and not getattr(APP, "demo", False):
                return self._json(400, {"ok": False, "error": "El PIN es muy fácil de adivinar: usa 6 dígitos o más que no sean una secuencia. "
                                                          "/ The PIN is too easy to guess: use 6+ digits that aren't a sequence.", "weakPin": True})
            try:
                saved = APP.cfg.save(body)
            except ValueError as e:
                return self._json(400, {"ok": False, "error": str(e)})
            if getattr(APP, "away", None):
                APP.away.apply()
            return self._json(200, {"ok": True, "config": saved, "restartNeeded": saved["port"] != APP.port})
        if path == "/api/admin/test":
            try:
                a = body.get("action")
                check_action(a, "Test")
                return self._json(200, {"ok": True, "result": run_action(a)})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/autostart":
            try:
                return self._json(200, {"ok": True, "on": autostart.set_on(bool(body.get("on")))})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/calendar-refresh":
            APP.calendar.refresh_now()
            return self._json(200, {"events": APP.calendar.events, "error": APP.calendar.error})
        if path == "/api/admin/pbi/login":
            try:
                return self._json(200, {"ok": True, "login": APP.pbi.start_device_login()})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/wallpaper":
            if body.get("remove"):
                if os.path.exists(WALLPAPER_PATH):
                    os.remove(WALLPAPER_PATH)
                return self._json(200, {"ok": True})
            import base64
            from PIL import Image
            raw = base64.b64decode(str(body.get("data", "")).split(",", 1)[-1])
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            im.thumbnail((2048, 2048))
            im.save(WALLPAPER_PATH, "JPEG", quality=82)
            return self._json(200, {"ok": True})
        if path == "/api/admin/update-check":
            APP.updater.check()
            return self._json(200, APP.updater.public())
        if path == "/api/admin/update-install":
            try:
                res = APP.updater.install()
                if not getattr(APP, "demo", False) and not res.get("installer"):
                    from .updates import restart_later
                    restart_later()
                return self._json(200, res)
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/license":
            from .license import LicenseError
            if body.get("remove"):
                return self._json(200, {"ok": True, "pro": pro.deactivate()})
            try:
                st = pro.activate(str(body.get("key", "")))
                return self._json(200, {"ok": True, "pro": st, "restart": True})
            except LicenseError as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/ai-test":
            if getattr(APP, "demo", False):
                return self._json(200, {"ok": True, "result": "OK (demo)"})
            if pro.module() is None:
                return self._json(200, {"ok": False, "error": str(pro.ProRequired("ai"))})
            ai = pro.module().ai
            try:
                a = dict(APP.cfg.get()["ai"])
                a.update({k: v for k, v in (body.get("ai") or {}).items() if k in ("provider", "apiKey", "model", "baseUrl")})
                out = ai.complete(a, "Responde solo: OK, PadDesk está conectado. / Reply only: OK, PadDesk is connected.", "test")
                return self._json(200, {"ok": True, "result": out[:200]})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/routine-run":
            try:
                return self._json(200, {"ok": True, "result": APP.routines.run(str(body.get("id")), "editor")})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        if path == "/api/admin/voice-test":
            return self._json(200, APP.voice.handle(body.get("text", ""), body.get("lang", "es")))
        if path == "/api/admin/usage-reset":
            APP.usage.reset()
            return self._json(200, {"ok": True})
        if path == "/api/admin/fx-refresh":
            APP.fx.refresh(APP.cfg.widget("fx"))
            return self._json(200, {"data": APP.fx.data, "error": APP.fx.error})
        if path == "/api/admin/pbi/logout":
            APP.pbi.logout()
            return self._json(200, {"ok": True})
        if path == "/api/admin/pbi/test":
            try:
                APP.pbi._tok = None
                APP.pbi.token()
                APP.pbi.refresh_now()
                return self._json(200, {"ok": True})
            except Exception as e:
                return self._json(200, {"ok": False, "error": str(e)})
        self._json(404, {"error": "not found"})


COMMUNITY_DIR = os.path.join(os.path.dirname(PACKS_DIR), "community")


def local_community():
    """The gallery that ships with PadDesk (works offline and before a community URL is set)."""
    with open(os.path.join(COMMUNITY_DIR, "index.json"), encoding="utf-8") as f:
        idx = json.load(f)

    def mark(items):
        return [dict(p, url="local:" + p["url"]) for p in (items or []) if p.get("url") and not p["url"].startswith("http")]
    return mark(idx.get("packs")), mark(idx.get("themes"))


def local_community_item(url):
    rel = url[len("local:"):].replace("\\", "/")
    folder, name = os.path.split(rel)
    if folder not in ("packs", "themes") or not name.endswith(".json") or name != os.path.basename(name):
        raise ValueError("bad path")
    with open(os.path.join(COMMUNITY_DIR, folder, name), encoding="utf-8") as f:
        return json.load(f)


def fetch_community(url, with_themes=False):
    """Community pack index: {"packs": [{"id", "name", "description", "icon", "url", "author", "platforms"}]}.
    Each pack URL points to a pack JSON like the ones in packs/."""
    req = urllib.request.Request(url, headers={"User-Agent": "PadDesk/" + VERSION})
    with urllib.request.urlopen(req, timeout=15) as r:
        idx = json.loads(r.read().decode("utf-8"))
    base = url.rsplit("/", 1)[0] + "/"
    def absolute(items):
        out = []
        for p in (items or [])[:200]:
            p = dict(p)
            if p.get("url") and not p["url"].startswith("http"):
                p["url"] = base + p["url"]
            out.append(p)
        return out
    if with_themes:
        return absolute(idx.get("packs")), absolute(idx.get("themes"))
    return absolute(idx.get("packs"))


class _DemoXSource:
    """Demo mode without the Pro package: same interface as paddesk_pro.xscreen.Engine, built on APP.capture_monitor."""

    def stream(self, mid, xmode, keep_going):
        last, sent = None, 0.0
        while keep_going():
            jpg = APP.capture_monitor(mid, 1024, 55)
            k = zlib.crc32(jpg)
            if k != last or time.time() - sent > 2:
                last, sent = k, time.time()
                yield jpg
            time.sleep(0.1)

    def snapshot(self, mid, xmode):
        return APP.capture_monitor(mid, 1024, 55)


_DEMO_XS = []


def _demo_xsource():
    if not _DEMO_XS:
        _DEMO_XS.append(_DemoXSource())
    return _DEMO_XS[0]


def _away_admin_impl(h, action, body):
    aw = APP.away
    if action == "code":
        url = aw.url()
        code, exp = aw.new_code()
        link = url + "/#pair=" + code if url else ""
        return h._json(200, {"code": code, "exp": exp, "url": link, "qr": api38._qr(link) if link else None})
    if action == "cancel":
        aw.cancel_code()
        return h._json(200, {"ok": True})
    if action == "revoke":
        return h._json(200, {"ok": aw.revoke(str(body.get("id", "")))})
    if action == "rename":
        return h._json(200, {"ok": aw.rename(str(body.get("id", "")), body.get("name", ""))})
    if action == "router":
        what = body.get("do")
        res = aw.router_open() if what == "open" else aw.router_close() if what == "close" else aw.router_check()
        return h._json(200, dict(res, mapped=aw.mapped))
    return h._json(404, {"error": "not found"})


Handler._away_admin = _away_admin_impl


def _sc_bases():
    """Where a Shortcuts link can be reached: this network (IP and .local name) and, if allowed, from outside."""
    out = [{"kind": "lan", "base": "http://%s:%d" % (ip, APP.port)} for ip in lan_ips()[:2]]
    host = getattr(getattr(APP, "discovery", None), "host", None)
    if host:
        out.append({"kind": "local", "base": "http://%s:%d" % (host, APP.port)})
    aw = getattr(APP, "away", None)
    if aw and aw.active() and aw.allowed("shortcuts") and aw.allowed("buttons") and aw.url():
        out.append({"kind": "remote", "base": aw.url()})
    return out


class RemoteHandler(Handler):
    """The remote-access port (see away.py): pairing, then the same panel API minus the editor, per-feature."""
    timeout = 30                      # slow or silent clients don't hold a thread forever

    def _origin_ok(self):
        o = (self.headers.get("Origin") or "").lower()
        return not o or o == "https://" + (self.headers.get("Host") or "").lower()

    def _cors(self):
        for k, v in getattr(self, "_extra", ()):
            self.send_header(k, v)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")

    def _is_admin(self):
        return False

    def _still_ok(self):
        aw = APP.away
        return aw.active() and aw.check(getattr(self, "_token", ""), self._ip()) is not None

    def _refuse(self, code, obj):
        self.close_connection = True
        return self._json(code, obj)

    def _bad_link(self, ip):
        APP.away.fail(ip)

    def _gate(self):
        from . import away
        aw, ip = APP.away, self._ip()
        path = urllib.parse.urlparse(self.path).path
        self._extra = []
        if not aw.active():
            self._refuse(503, {"error": "remote access is off"})
            return False
        if aw.banned(ip):
            self._refuse(429, {"error": "blocked"})
            return False
        if path.startswith("/editor") or path.startswith("/api/admin"):
            self._json(404, {"error": "not found"})
            return False
        if self.command in ("GET", "HEAD") and away.public_path(path):
            return True
        if path.startswith("/api/sc/"):                     # Siri links carry their own one-button key
            if not (aw.allowed("shortcuts") and aw.allowed("buttons")):
                self._json(403, {"ok": False, "error": "remote:shortcuts", "remote": True})
                return False
            return True
        if path == "/away/pair":
            if self.command != "POST":
                self._json(405, {"error": "POST"})
                return False
            self._pair(ip)
            return False
        self._token = away.cookie_token(self.headers.get("Cookie"))
        dev = aw.check(self._token, ip)
        if not dev:
            if path in ("/", "/index.html") and self.command in ("GET", "HEAD"):
                self._file(os.path.join(WEB_DIR, "pair.html"), "text/html; charset=utf-8")
                return False
            if self._token:
                aw.fail(ip)
            self._refuse(401, {"error": "device"})
            return False
        need = away.feature(path)
        if need is None or not aw.allowed(need):
            self._json(403, {"ok": False, "error": "remote:%s" % (need or "never"), "remote": True})
            return False
        if path in ("/", "/index.html"):
            self._extra = [("Set-Cookie", away.cookie_header(self._token))]       # keeps the pairing alive
        return True

    def _pair(self, ip):
        from . import away
        if not self._origin_ok():
            return self._refuse(403, {"error": "origin"})
        try:
            body = self._body()
        except Exception:
            return self._refuse(400, {"error": "body"})
        try:
            token = APP.away.pair(body.get("code"), body.get("name"), ip)
        except ValueError:
            return self._json(409, {"ok": False, "error": "full"})
        if not token:
            APP.away.fail(ip)
            time.sleep(1.0)
            return self._json(401, {"ok": False, "error": "code"})
        self._extra = [("Set-Cookie", away.cookie_header(token))]
        return self._json(200, {"ok": True})

    def do_GET(self):
        if self._gate():
            Handler.do_GET(self)

    def do_HEAD(self):
        if self._gate():
            Handler.do_GET(self)

    def do_POST(self):
        if self._gate():
            Handler.do_POST(self)

    do_PUT = do_POST

    def do_OPTIONS(self):
        self.send_response(403)
        self.send_header("Content-Length", "0")
        self.end_headers()


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        import sys
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError)):
            return
        log.warning("[http] error with %s: %s", client_address[0], exc)


def make_server(port, handler=None):
    return QuietServer(("0.0.0.0", port), handler or Handler)


class DualStackServer(QuietServer):
    """Listens on IPv4 and IPv6 at once: with IPv6 a PC behind CGNAT can still be reachable."""
    address_family = socket.AF_INET6

    def server_bind(self):
        try:
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        except (AttributeError, OSError):
            pass
        super().server_bind()


def make_remote_server(port):
    try:
        return DualStackServer(("::", port), RemoteHandler)
    except OSError:
        return make_server(port, RemoteHandler)
