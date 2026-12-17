"""3.3: voice commands, notifications parsing, self-test, profiles, themes, plugin settings, i18n files."""
import json
import os

import pytest

from paddesk import config
from paddesk.voice import Voice, norm
from tests.test_server import PIN, call, srv  # noqa: F401

ADMIN = {"X-PadDesk-Admin": "1", "Content-Type": "application/json"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FakeApp:
    class C:
        def get(self):
            return {"pages": [{"name": "Teams", "buttons": [{"label": "Levantar mano", "action": {"type": "keys", "keys": "ctrl+shift+k"}},
                                                             {"label": "Cámara", "action": {"type": "keys", "keys": "ctrl+shift+o"}}]},
                              {"name": "Audio", "buttons": []}],
                    "routines": [{"id": "focus", "name": "Modo foco", "on": True}], "ai": {}}
    cfg = C()

    class D:
        def list_windows(self):
            return [{"id": "1", "app": "Excel"}, {"id": "2", "app": "Chrome"}]
    desktop = D()


@pytest.mark.parametrize("text,expect", [
    ("silencia el micrófono", {"type": "intent", "name": "mic_mute"}),
    ("mute mic", {"type": "intent", "name": "mic_mute"}),
    ("pausa la música", {"type": "intent", "name": "pause"}),
    ("volumen al 30", {"type": "intent", "name": "vol_set", "value": 30}),
    ("activa no molestar", {"type": "intent", "name": "dnd_on"}),
    ("levanta la mano", {"type": "button", "page": 0, "button": 0}),
    ("ejecuta modo foco", {"type": "routine", "id": "focus"}),
    ("ve a la página audio", {"type": "page", "page": 1}),
    ("abre excel", {"type": "focus", "app": "Excel"}),
])
def test_voice_rules(text, expect):
    v = Voice(FakeApp())
    assert v.match(text, v.catalog()) == expect


def test_voice_never_runs_unknown_things():
    v = Voice(FakeApp())
    cat = v.catalog()
    assert v.match("abre calc.exe y borra todo", cat) is None
    assert not v.valid({"type": "focus", "app": "cmd.exe"}, cat)
    assert not v.valid({"type": "button", "page": 5, "button": 0}, cat)
    assert not v.valid({"type": "intent", "name": "format_disk"}, cat)


def test_voice_endpoint_runs_and_reports(srv):  # noqa: F811
    code, r, _ = call(srv + "/api/voice", "POST", {"text": "silencia el micrófono y activa no molestar"}, PIN)
    assert code == 200 and len(r["done"]) == 2, r
    st = call(srv + "/api/state", headers=PIN)[1]
    assert st["audio"]["micMuted"] is True
    assert any(a["kind"] == "voice" for a in st["live"])
    assert call(srv + "/api/voice", "POST", {"text": "x"})[0] == 401


def test_norm():
    assert norm("¡Página  Teams!") == "pagina teams"


def test_selftest_runs(srv):  # noqa: F811
    code, r, _ = call(srv + "/api/admin/selftest")
    assert code == 200 and any(c["id"] == "pin" for c in r["checks"])
    assert all(c["status"] in ("ok", "warn", "fail", "na") for c in r["checks"])


def test_profiles_public_and_themes(srv):  # noqa: F811
    cfg = call(srv + "/api/admin/config")[1]
    cfg["profiles"] = [{"id": "door", "name": "Puerta", "mode": "sign"}]
    assert call(srv + "/api/admin/config", "POST", cfg, ADMIN)[0] == 200
    st = call(srv + "/api/state", headers=PIN)[1]
    assert st["cfg"]["profiles"][0]["mode"] == "sign"
    themes = call(srv + "/api/admin/themes")[1]["themes"]
    assert len(themes) >= 5 and all("accent" in t["theme"] for t in themes)
    for t in themes:
        d = config.normalize({"theme": t["theme"]})
        config.validate(d)


def test_i18n_files_are_valid_and_served(srv):  # noqa: F811
    folder = os.path.join(ROOT, "web", "i18n")
    langs = [f[:-5] for f in os.listdir(folder) if f.endswith(".json")]
    assert {"pt", "fr", "de"} <= set(langs)
    for lg in langs:
        with open(os.path.join(folder, lg + ".json"), encoding="utf-8") as f:
            d = json.load(f)
        assert d["panel"] and isinstance(d["panel"], dict)
    assert call(srv + "/i18n/pt.json")[0] == 200
    assert call(srv + "/i18n/../config.json")[0] == 404


def test_qr_code_png(srv):  # noqa: F811
    from paddesk.server import lan_ips
    import urllib.request as ur
    with ur.urlopen(srv + "/api/admin/qr.png?ip=" + lan_ips()[0], timeout=5) as r:
        assert r.headers["Content-Type"] == "image/png"


def test_widget_sizes(srv):  # noqa: F811
    cfg = call(srv + "/api/admin/config")[1]
    sizes = {w["type"]: w["size"] for w in cfg["widgets"]}
    assert sizes["calendar"] == "t" and sizes["clock"] == "s"
    assert config.normalize({"widgets": [{"type": "clock", "on": True, "size": "huge"}]})["widgets"][0]["size"] == "s"
    code, r, _ = call(srv + "/api/widget-size", "POST", {"type": "clock", "size": "l"}, PIN)
    assert code == 200 and r["size"] == "l"
    st = call(srv + "/api/state", headers=PIN)[1]
    assert next(w for w in st["cfg"]["widgets"] if w["type"] == "clock")["size"] == "l"
    assert call(srv + "/api/widget-size", "POST", {"type": "clock", "size": "xl"}, PIN)[0] == 400
    assert call(srv + "/api/widget-size", "POST", {"type": "clock", "size": "w"})[0] == 401
    before = call(srv + "/api/admin/config")[1]["pin"]
    call(srv + "/api/widget-size", "POST", {"type": "clock", "size": "s", "pin": "0000"}, PIN)
    assert call(srv + "/api/admin/config")[1]["pin"] == before          # only the size can change


def test_extended_screen(client_factory=None):
    """3.6: /api/xframe and /api/xinput are PIN-protected and off unless the editor turns them on."""
    import paddesk.config as c
    d = c.normalize({})
    assert d["remote"]["extend"] is False and d["theme"]["keySize"] == "auto"
    assert "extend" in c.PROFILE_MODES


def test_extended_screen_endpoints(srv):  # noqa: F811
    import copy
    import socket
    import urllib.request as ur
    from paddesk import pro
    mons = call(srv + "/api/admin/monitors")[1]["monitors"]
    assert len(mons) == 2 and mons[0]["primary"]
    assert call(srv + "/api/xframe?m=1")[0] == 401                       # PIN needed
    assert call(srv + "/api/xframe?m=1", headers=PIN)[0] == 403          # off by default
    assert call(srv + "/api/xinput", "POST", {"act": "click", "x": .5, "y": .5}, PIN)[0] == 403
    cfg = copy.deepcopy(call(srv + "/api/admin/config")[1])
    cfg["remote"].update(extend=True, trackpad=True, monitor=1)
    assert call(srv + "/api/admin/config", "POST", cfg, ADMIN)[0] == 200
    with ur.urlopen(ur.Request(srv + "/api/xframe?m=1", headers=PIN), timeout=10) as r:
        h = r.headers["X-Hash"]
        assert r.status == 200 and r.headers["Content-Type"] == "image/jpeg" and r.read()[:2] == b"\xff\xd8"
    with ur.urlopen(ur.Request(srv + "/api/xframe?m=1&h=" + h, headers=PIN), timeout=10) as r:
        assert r.status in (200, 204)
    # MJPEG stream: PIN in ?k= (an <img> can't send headers), first frame arrives right away
    host, port = srv.split("//")[1].split(":")
    s = socket.create_connection((host, int(port)), timeout=5)
    s.sendall(b"GET /api/xstream?k=246810&m=1 HTTP/1.0\r\n\r\n")
    data = b""
    while data.count(b"--pdframe") < 2:
        data += s.recv(65536)
    s.close()
    assert b"multipart/x-mixed-replace" in data and b"\xff\xd8" in data
    assert call(srv + "/api/xstream?k=0000&m=1")[0] == 401
    assert call(srv + "/api/xinput", "POST", {"m": 1, "act": "click", "x": .5, "y": .5}, PIN)[0] == 200
    assert call(srv + "/api/xinput", "POST", {"m": 1, "act": "rm -rf", "x": .5, "y": .5}, PIN)[0] == 400
    # Pro feature: without Pro, both endpoints refuse and the tablet doesn't see it as on
    pro.init(demo=False)
    try:
        assert call(srv + "/api/xframe?m=1", headers=PIN)[0] == 403
        assert call(srv + "/api/xinput", "POST", {"m": 1, "act": "click", "x": .5, "y": .5}, PIN)[0] == 403
        assert call(srv + "/api/state", headers=PIN)[1]["cfg"]["remote"]["extend"] is False
    finally:
        pro.init(demo=True)
    cfg["remote"].update(extend=False, trackpad=False)
    call(srv + "/api/admin/config", "POST", cfg, ADMIN)


def test_panel_has_no_duplicate_functions():
    """Two `function x()` with the same name in the panel silently replace each other (3.3 alarm broke the System rings)."""
    import re
    from collections import Counter
    js = open(os.path.join(ROOT, "web", "panel.html"), encoding="utf-8").read()
    dup = [n for n, c in Counter(re.findall(r"^  function (\w+)\s*\(", js, re.M)).items() if c > 1]
    assert dup == []
