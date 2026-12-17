"""HTTP routes added in 3.8 (kept apart from server.py so it stays readable).

Each function returns True if it handled the request. `h` is the server's request handler.
Panel routes need the PIN; admin routes are only reachable from this PC (checked by server.py).
"""
import json
import mimetypes
import os
import time

from . import pro, share, transfer
from . import actions
from .log import log

PANEL_ROUTES = ("/api/outbox", "/api/outbox/file", "/api/upload", "/api/apppress", "/api/sendwin", "/api/presence",
                "/api/home", "/api/meeting", "/api/battery", "/api/mode")


def _app():
    from . import server
    return server.APP


# ------------------------------------------------------------------ state additions
def state(app, st, lang):
    cfg = app.cfg.get()
    st["suggest"] = app.smart.suggest() if cfg["smart"]["on"] else []
    pack = app_pack(app, lang)
    if pack:
        st["appPack"] = pack
    if app.cfg.widget("home").get("on"):
        st["home"] = app.home.public()
    m = meeting(app)
    if m is not None:
        st["meeting"] = m.public()
    st["presence"] = getattr(app, "presence_state", None)
    if getattr(app, "modes", None) is not None:
        st["mode"] = app.modes.public(lang)
    if getattr(app, "battery", None) is not None and cfg["battery"]["on"]:
        st["battery"] = app.battery.public()
    return st


def app_pack(app, lang):
    """Ready-made shortcuts for the app in front (Pro), unless one of your pages is already for that app."""
    cfg = app.cfg.get()
    mod = pro.feature_module()
    if not cfg["appPacks"]["on"] or mod is None or not hasattr(mod, "apppacks"):
        return None
    key = (app.desktop.active_app or "").lower().replace(".exe", "")
    if not key:
        return None
    for p in cfg["pages"]:
        for a in p.get("apps") or []:
            if key == a or a in key or key in a:
                return None
    pk = mod.apppacks.find(key)
    return mod.apppacks.public(pk, lang) if pk else None


def meeting(app):
    m = getattr(app, "meeting", None)
    if m is None and pro.feature_module() is not None and hasattr(pro.feature_module(), "meeting") and pro.active():
        m = app.meeting = pro.feature_module().meeting.Meeting(app)
    return m if pro.active() and app.cfg.get()["meeting"]["on"] else None


# ------------------------------------------------------------------ panel GET
def panel_get(h, path, q):
    app = _app()
    if path == "/api/outbox":
        if not h._authed():
            return h._json(401, {"error": "pin"}) or True
        if not app.cfg.get()["transfer"]["on"]:
            return h._json(403, {"error": "transfer off"}) or True
        return h._json(200, {"items": transfer.outbox(app.cfg)}) or True
    if path == "/api/outbox/file":
        if not h._authed_q(q):
            return h._json(401, {"error": "pin"}) or True
        if not app.cfg.get()["transfer"]["on"]:
            return h._json(403, {"error": "transfer off"}) or True
        p = transfer.outbox_path(app.cfg, q.get("n", [""])[0])
        if not p:
            return h._json(404, {"error": "not found"}) or True
        ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
        return h._ranged(p, ctype) or True
    if path == "/api/meeting":
        if not h._authed():
            return h._json(401, {"error": "pin"}) or True
        m = meeting(app)
        return h._json(200, m.public() if m else {"error": "pro"}) or True
    return False


# ------------------------------------------------------------------ panel POST
def upload(h, q):
    """Raw body (the file itself), name in ?name=. Handled before the JSON body is read."""
    app = _app()
    if not h._authed():
        return h._json(401, {"error": "pin"})
    if not app.cfg.get()["transfer"]["on"]:
        return h._json(403, {"error": "transfer off"})
    n = int(h.headers.get("Content-Length") or 0)
    saved = transfer.receive(app.cfg, q.get("name", ["archivo"])[0], n, h.rfile)
    log.info("[transfer] received %s (%d KB)", saved, n // 1024)
    app.live.add("transfer", saved, "Guardado en la PC / saved on the PC", icon="📥", ttl=5)
    return h._json(200, {"ok": True, "name": saved})


def panel_post(h, path, body):
    app = _app()
    cfg = app.cfg.get()
    if path == "/api/apppress":
        mod = pro.feature_module()
        if mod is None or not cfg["appPacks"]["on"]:
            return h._json(403, {"ok": False, "error": "pro"}) or True
        act = mod.apppacks.action(str(body.get("key")), int(body.get("i", -1)))
        if getattr(app, "demo", False):
            return h._json(200, {"ok": True}) or True
        return h._json(200, {"ok": True, "result": actions.run_action(act)}) or True
    if path == "/api/sendwin":
        if not pro.active():
            return h._json(403, {"ok": False, "error": "pro"}) or True
        if not cfg["remote"].get("extend"):
            return h._json(403, {"ok": False, "error": "extend off"}) or True
        actions.run_action({"type": "sendwin", "back": bool(body.get("back"))})
        return h._json(200, {"ok": True}) or True
    if path == "/api/battery":
        if not cfg["battery"]["on"]:
            return h._json(403, {"ok": False, "error": "battery off"}) or True
        app.battery.report(body.get("level"), body.get("charging"))
        return h._json(200, {"ok": True}) or True
    if path == "/api/mode":
        try:
            return h._json(200, {"ok": True, "mode": app.modes.set_manual(body.get("id"))}) or True
        except ValueError as e:
            return h._json(400, {"ok": False, "error": str(e)}) or True
    if path == "/api/presence":
        return presence(h, app, bool(body.get("present"))) or True
    if path == "/api/home":
        if not app.cfg.widget("home").get("on"):
            return h._json(403, {"ok": False, "error": "home off"}) or True
        app.home.toggle(str(body.get("entity", "")))
        return h._json(200, {"ok": True}) or True
    if path == "/api/meeting":
        m = meeting(app)
        if m is None:
            return h._json(403, {"ok": False, "error": "pro"}) or True
        if body.get("start"):
            return h._json(200, m.start(body.get("title"), manual=True)) or True
        if body.get("end"):
            return h._json(200, m.end()) or True
        m.set_notes(body.get("notes", ""))
        return h._json(200, {"ok": True}) or True
    return False


def presence(h, app, present):
    """The tablet saw you arrive / leave (its camera never sends pictures, only this yes/no)."""
    pc = app.cfg.get()["presence"]
    if not pc["on"]:
        return h._json(403, {"ok": False, "error": "presence off"})
    prev = getattr(app, "presence_state", None)
    app.presence_state = {"present": present, "since": time.time()}
    if prev is None or prev.get("present") != present:
        log.info("[presence] %s", "arrived" if present else "left")
        try:
            if present and pc.get("arrive"):
                app.routines.run(pc["arrive"], "presence")
            if not present:
                if pc.get("pause") and app.media.available and (app.media.state or {}).get("playing"):
                    actions.run_action({"type": "media", "key": "play_pause"})
                if pc.get("leave"):
                    app.routines.run(pc["leave"], "presence")
                if pc.get("lock") and not getattr(app, "demo", False):
                    actions.run_action({"type": "lock"})
        except Exception as e:
            log.warning("[presence] %s", e)
    return h._json(200, {"ok": True})


# ------------------------------------------------------------------ editor (this PC only)
def admin_get(h, path, q):
    app = _app()
    if path == "/api/admin/macro":
        return h._json(200, app.recorder.status()) or True
    if path == "/api/admin/home/entities":
        try:
            return h._json(200, {"items": app.home.all_entities()}) or True
        except Exception as e:
            return h._json(200, {"items": [], "error": str(e)}) or True
    if path == "/api/admin/apppacks":
        mod = pro.feature_module()
        if mod is None:
            return h._json(200, {"items": [], "pro": False}) or True
        return h._json(200, {"pro": True, "items": [{"id": p["id"], "name": p["name"], "icon": p["icon"], "apps": p["apps"],
                                                     "count": len(p["buttons"])} for p in mod.apppacks.PACKS]}) or True
    if path == "/api/admin/paddesk-ca.crt":
        return h._send(200, _ca(app), "application/x-x509-ca-cert") or True
    if path == "/api/admin/transfer/open":
        return h._json(200, {"folder": transfer.folder(app.cfg)}) or True
    return False


def _ca(app):
    from . import secure, server
    secure.ensure(server.lan_ips())
    return secure.ca_der()


def admin_post(h, path, body):
    app = _app()
    if path == "/api/admin/macro/start":
        return h._json(200, app.recorder.start()) or True
    if path == "/api/admin/macro/stop":
        return h._json(200, app.recorder.stop()) or True
    if path == "/api/admin/share/export":
        page = app.cfg.get()["pages"][int(body["page"])]
        code = share.export_page(page)
        return h._json(200, {"code": code, "qr": _qr(code), "file": json.dumps({"paddesk": 1, "name": page["name"], "code": code})}) or True
    if path == "/api/admin/share/preview":
        data = share.decode(body.get("code"))
        return h._json(200, {"name": data.get("name"), "count": len(data["buttons"]), "risky": share.risky_buttons(data),
                             "page": share.to_page(data, True)}) or True
    if path == "/api/admin/share/import":
        import copy
        data = share.decode(body.get("code"))
        cfg = copy.deepcopy(app.cfg.get())
        cfg["pages"].append(share.to_page(data, bool(body.get("allowRisky"))))
        app.cfg.save(cfg)                         # validates every action like the editor does
        return h._json(200, {"ok": True, "page": len(cfg["pages"]) - 1}) or True
    if path == "/api/admin/apppack-copy":
        import copy
        mod = pro.feature_module()
        if mod is None:
            return h._json(403, {"error": "pro"}) or True
        cfg = copy.deepcopy(app.cfg.get())
        cfg["pages"].append(mod.apppacks.as_page(str(body.get("id")), body.get("lang") or "es"))
        app.cfg.save(cfg)
        return h._json(200, {"ok": True, "page": len(cfg["pages"]) - 1}) or True
    if path == "/api/admin/smart-reset":
        app.smart.reset()
        return h._json(200, {"ok": True}) or True
    if path == "/api/admin/home/test":
        try:
            n = len(app.home.all_entities())
            return h._json(200, {"ok": True, "count": n}) or True
        except Exception as e:
            return h._json(200, {"ok": False, "error": str(e)}) or True
    if path == "/api/admin/transfer/open":
        f = transfer.folder(app.cfg)
        from .actions import open_target
        open_target(f)
        return h._json(200, {"ok": True, "folder": f}) or True
    return False


def _qr(code):
    """PNG data URI of a QR for short codes (a QR holds ~2.9 KB)."""
    if len(code) > 2300:
        return None
    try:
        import base64
        import io
        import qrcode
        img = qrcode.make(code, border=2)
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None


def ca_public(h):
    """/paddesk-ca.crt over plain HTTP so the tablet can install it (a public certificate, nothing secret)."""
    try:
        return h._send(200, _ca(_app()), "application/x-x509-ca-cert")
    except Exception as e:
        return h._json(500, {"error": str(e)})


def outbox_mtime(app):
    try:
        d = os.path.join(transfer.folder(app.cfg), transfer.OUTBOX)
        return int(os.path.getmtime(d))
    except OSError:
        return 0
