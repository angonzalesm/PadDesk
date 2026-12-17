"""End-to-end API tests against a real server in demo mode (any OS)."""
import json
import socket
import threading
import urllib.error
import urllib.request

import pytest

from paddesk import actions, demo, server
from paddesk.config import Config
from paddesk.plugins import Plugins
from paddesk.stats import Stats


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="module")
def srv(tmp_path_factory):
    path = tmp_path_factory.mktemp("cfg") / "config.json"
    app = type("App", (), {})()
    app.cfg = Config(str(path))
    d = app.cfg.get()
    d["pin"] = "246810"
    d["port"] = free_port()
    app.cfg.save(d)
    app.port = d["port"]
    app.stats = Stats()
    app.plugins = Plugins(app.cfg, folder=str(tmp_path_factory.mktemp("plugins")))
    from paddesk.live import Activities
    from paddesk.routines import Routines
    from paddesk.updates import Updater
    app.live = Activities()
    from paddesk import pro
    pro.init(demo=True)
    real = demo.install(app)
    app.routines = Routines(app.cfg, app.live, app.desktop, app.onair, start=False)
    app.updater = Updater(app.cfg, start=False)
    app.discovery = type("D", (), {"host": None, "error": "test"})()
    from paddesk.voice import Voice
    app.voice = Voice(app)
    actions.APP = app
    actions.AUDIO = app.audio
    actions.DESKTOP = app.desktop
    server.APP = app
    httpd = server.make_server(app.port)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d" % app.port
    httpd.shutdown()
    actions.run_action = real


def call(url, method="GET", body=None, headers=None):
    req = urllib.request.Request(url, method=method, headers=headers or {},
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}"), r.headers
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), e.headers


PIN = {"X-PIN": "246810"}


def test_state_requires_pin(srv):
    assert call(srv + "/api/state")[0] == 401
    code, d, _ = call(srv + "/api/state", headers=PIN)
    assert code == 200 and "cfg" in d and d["audio"]["master"] is not None


def test_cfg_only_sent_when_changed(srv):
    _, d, _ = call(srv + "/api/state", headers=PIN)
    _, d2, _ = call(srv + "/api/state?v=%s" % d["rev"], headers=PIN)
    assert "cfg" not in d2


def test_press_and_live_state(srv):
    _, d, _ = call(srv + "/api/state", headers=PIN)
    pages = d["cfg"]["pages"]
    pi, bi = next((p, b) for p, pg in enumerate(pages) for b, k in enumerate(pg["buttons"]) if k["state"] == "mic")
    before = d["audio"]["micMuted"]
    code, r, _ = call(srv + "/api/press", "POST", {"page": pi, "button": bi}, PIN)
    assert code == 200 and r["result"] is (not before)


def test_volume(srv):
    code, r, _ = call(srv + "/api/volume", "POST", {"target": "master", "value": 0.3}, PIN)
    assert code == 200 and abs(r["value"] - 0.3) < 1e-6


def test_cors_preflight_only_on_panel_api(srv):
    req = urllib.request.Request(srv + "/api/state", method="OPTIONS", headers={"Origin": "http://192.168.1.20:8787"})
    with urllib.request.urlopen(req) as r:          # 3.9.1: only PadDesk pages on the local network, never "*"
        assert r.status == 204 and r.headers["Access-Control-Allow-Origin"] == "http://192.168.1.20:8787"
    req = urllib.request.Request(srv + "/api/admin/config", method="OPTIONS")
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(req)


def test_admin_rules(srv):
    assert call(srv + "/api/admin/config")[0] == 200                       # GET from this PC
    assert call(srv + "/api/admin/config", headers={"Host": "192.168.1.9"})[0] == 403
    assert call(srv + "/api/admin/test", "POST", {})[0] == 403             # missing admin header
    code, r, _ = call(srv + "/api/admin/config", "POST", {"pin": "1"}, {"X-PadDesk-Admin": "1"})
    assert code == 400 and "PIN" in r["error"]


def test_nosleep_video_supports_range(srv):
    req = urllib.request.Request(srv + "/nosleep.mp4", headers={"Range": "bytes=0-1"})
    with urllib.request.urlopen(req) as r:
        assert r.status == 206 and len(r.read()) == 2 and r.headers["Accept-Ranges"] == "bytes"


def test_packs_endpoint(srv):
    code, d, _ = call(srv + "/api/admin/packs")
    assert code == 200 and len(d["packs"]) >= 6
