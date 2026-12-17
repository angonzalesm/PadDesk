"""3.8: smart dock, files, sharing, Home Assistant, macros, HTTPS, presence, gestures, Pro gating."""
import copy
import io
import os
import urllib.request as ur

import pytest

from paddesk import config, macros, share, smart, transfer
from paddesk.homeassistant import FakeClient, Home
from tests.test_server import PIN, call, srv  # noqa: F401

ADMIN = {"X-PadDesk-Admin": "1", "Content-Type": "application/json"}


class Cfg:
    def __init__(self, d):
        self.d = config.normalize(d)

    def get(self):
        return self.d

    def widget(self, t):
        return next((w for w in self.d["widgets"] if w["type"] == t), {})


def _pages():
    return [{"name": "A", "buttons": [{"label": "x", "action": {"type": "keys", "keys": "ctrl+c"}},
                                      {"label": "y", "action": {"type": "keys", "keys": "ctrl+v"}},
                                      {"label": "f", "action": {"type": "folder"}, "folder": []}]}]


# ------------------------------------------------------------------ smart dock
def test_smart_suggests_by_time_of_day(tmp_path):
    s = smart.Smart(Cfg({"pages": _pages()}), path=str(tmp_path / "s.json"))
    morning = 1765900800 + 9 * 3600        # a weekday, ~9:00 local-ish
    for _ in range(3):
        s.record(0, 1, ts=morning)
    s.record(0, 0, ts=morning)              # once: not enough to be suggested
    s.record(0, 2, ts=morning)
    s.record(0, 2, ts=morning)              # folders are never suggested
    assert s.suggest(ts=morning) == [[0, 1]]
    s2 = smart.Smart(Cfg({"pages": _pages()}), path=str(tmp_path / "s.json"))     # persisted
    assert s2.suggest(ts=morning) == [[0, 1]]
    s2.reset()
    assert s2.suggest(ts=morning) == []


# ------------------------------------------------------------------ files
def test_transfer_names_are_safe(tmp_path):
    cfg = Cfg({"transfer": {"on": True, "folder": str(tmp_path)}})
    assert transfer.clean_name("../../etc/passwd") == "passwd"
    assert transfer.clean_name('a<b>:"c".jpg') == "a_b___c_.jpg"
    n1 = transfer.receive(cfg, "foto.jpg", 3, io.BytesIO(b"abc"))
    n2 = transfer.receive(cfg, "foto.jpg", 3, io.BytesIO(b"xyz"))
    assert (n1, n2) == ("foto.jpg", "foto (2).jpg")
    assert open(tmp_path / "foto.jpg", "rb").read() == b"abc"
    with pytest.raises(IOError):
        transfer.receive(cfg, "corta.bin", 10, io.BytesIO(b"abc"))
    assert not any(f.endswith(".part") for f in os.listdir(tmp_path))
    open(tmp_path / transfer.OUTBOX / "informe.pdf", "wb").write(b"%PDF")
    assert [x["name"] for x in transfer.outbox(cfg)] == ["informe.pdf"]
    assert transfer.outbox_path(cfg, "../config.json") is None


# ------------------------------------------------------------------ sharing
def test_share_strips_secrets_and_filters_risky():
    page = {"name": "Mía", "apps": ["excel"], "buttons": [
        {"label": "Copiar", "icon": "📋", "action": {"type": "keys", "keys": "mod+c"}},
        {"label": "Webhook", "action": {"type": "http", "url": "https://x.io/h", "headers": {"Authorization": "Bearer SECRETO"}}},
        {"label": "Borrar", "action": {"type": "cmd", "command": "del /q C:\\*"}},
        {"label": "Rutina", "action": {"type": "routine", "routine": "r1"}}]}
    code = share.export_page(page)
    assert code.startswith("PD1.") and "SECRETO" not in str(share.decode(code))
    data = share.decode(code)
    assert [b["label"] for b in data["buttons"]] == ["Copiar", "Webhook", "Borrar"]       # routine: only on your PC
    assert {r["label"] for r in share.risky_buttons(data)} == {"Webhook", "Borrar"}
    assert [b["label"] for b in share.to_page(data)["buttons"]] == ["Copiar"]
    assert len(share.to_page(data, allow_risky=True)["buttons"]) == 3
    with pytest.raises(Exception):
        share.decode("PD1.!!!")


# ------------------------------------------------------------------ Home Assistant
def test_home_only_toggles_chosen_entities():
    FakeClient.STATES.clear()
    cfg = Cfg({"homeassistant": {"url": "http://ha", "token": "t", "entities": ["light.sala"]}})
    h = Home(cfg, client_factory=FakeClient)
    h.refresh()
    assert [i["id"] for i in h.items] == ["light.sala"] and h.items[0]["on"] is True
    h.toggle("light.sala")
    h.refresh()
    assert h.items[0]["on"] is False
    with pytest.raises(PermissionError):
        h.toggle("switch.cafetera")                       # not picked for the panel
    assert h.toggle("switch.cafetera", trusted=True)      # a button set up in the editor
    with pytest.raises(PermissionError):
        h.toggle("lock.puerta", trusted=True)             # locks are never allowed
    assert any(e["id"] == "scene.pelicula" for e in h.all_entities())


# ------------------------------------------------------------------ macros
def test_macro_summary_tidy_and_playback():
    steps = [{"k": "up", "key": "enter", "t": 0},
             {"k": "down", "key": "ctrl", "t": 10}, {"k": "down", "key": "c", "t": 10}, {"k": "up", "key": "c", "t": 10},
             {"k": "up", "key": "ctrl", "t": 10}, {"m": "click", "b": "left", "p": True, "x": 5, "y": 6, "t": 10},
             {"m": "click", "b": "left", "p": False, "x": 5, "y": 6, "t": 10},
             {"k": "down", "key": "h", "t": 10}, {"k": "up", "key": "h", "t": 10}, {"k": "down", "key": "i", "t": 10}]
    clean = macros.tidy(steps)
    assert clean[0]["key"] == "ctrl"                       # the stray Enter key-up is gone
    assert macros.summary(clean) == 'Ctrl+C · clic (5, 6) · "hi"'
    macros.check({"steps": clean})
    with pytest.raises(ValueError):
        macros.check({"steps": [{"m": "click", "x": "1"}]})
    log = []

    class KB:
        def press(self, k): log.append(("p", str(k)))
        def release(self, k): log.append(("r", str(k)))

    class MS:
        position = (0, 0)
        def press(self, b): log.append(("click", self.position))
        def release(self, b): pass
        def scroll(self, dx, dy): pass
    macros.play({"steps": clean}, kb=KB(), ms=MS(), sleep=lambda s: None, key=str, button=str)
    assert ("click", (5, 6)) in log
    assert log[-1][0] == "r"                               # 'i' was left down: released at the end
    config.validate(config.normalize({"pages": [{"name": "M", "buttons": [{"label": "m", "action": {"type": "macro", "steps": clean}}]}]}))


# ------------------------------------------------------------------ HTTPS for the camera
def test_secure_certificates(tmp_path):
    from cryptography import x509
    from paddesk import secure
    crt, key, ca = secure.ensure(["192.168.1.20"], folder=str(tmp_path))
    c = x509.load_pem_x509_certificate(open(crt, "rb").read())
    ips = [str(i) for i in c.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress)]
    assert "192.168.1.20" in ips
    ca_before = open(ca, "rb").read()
    crt2, _, _ = secure.ensure(["192.168.1.33"], folder=str(tmp_path))      # new IP: new server cert, same authority
    assert open(ca, "rb").read() == ca_before
    assert "192.168.1.33" in str(x509.load_pem_x509_certificate(open(crt2, "rb").read()).extensions)
    assert secure.ca_der(str(tmp_path))[:1] == b"\x30"


# ------------------------------------------------------------------ config
def test_gestures_and_new_defaults():
    d = config.normalize({"gestures": {"map": {"circle": {"page": 0, "button": 1}, "hack": {"page": 0, "button": 0},
                                               "check": {"page": "0"}}}})
    assert d["gestures"]["map"] == {"circle": {"page": 0, "button": 1}}
    assert d["transfer"]["on"] is False and d["presence"]["on"] is False and d["secure"]["on"] is False
    assert any(w["type"] == "home" for w in d["widgets"])


# ------------------------------------------------------------------ endpoints (demo server)
def test_v38_endpoints(srv, tmp_path):  # noqa: F811
    cfg = copy.deepcopy(call(srv + "/api/admin/config")[1])
    st = call(srv + "/api/state", headers=PIN)[1]
    assert "suggest" in st and st["cfg"]["gestures"]["on"] is True
    # files: off by default
    req = ur.Request(srv + "/api/upload?name=a.txt", data=b"hola", headers=PIN, method="POST")
    with pytest.raises(ur.HTTPError) as e:
        ur.urlopen(req, timeout=5)
    assert e.value.code == 403
    cfg["transfer"].update(on=True, folder=str(tmp_path))
    cfg["presence"]["on"] = True
    cfg["widgets"] = [dict(w, on=True) if w["type"] == "home" else w for w in cfg["widgets"]]
    cfg["homeassistant"].update(url="http://ha", token="t", entities=["light.sala"])
    assert call(srv + "/api/admin/config", "POST", cfg, ADMIN)[0] == 200
    with ur.urlopen(ur.Request(srv + "/api/upload?name=../../x.txt", data=b"hola", headers=PIN, method="POST"), timeout=5) as r:
        assert r.status == 200
    assert open(tmp_path / "x.txt", "rb").read() == b"hola"
    assert call(srv + "/api/outbox", headers=PIN)[1]["items"] == []
    assert call(srv + "/api/outbox/file?k=246810&n=..%2Fx.txt")[0] == 404
    # presence
    assert call(srv + "/api/presence", "POST", {"present": False}, PIN)[0] == 200
    assert call(srv + "/api/state", headers=PIN)[1]["presence"]["present"] is False
    # home
    assert call(srv + "/api/home", "POST", {"entity": "switch.cafetera"}, PIN)[0] == 500   # not on the panel
    assert call(srv + "/api/home", "POST", {"entity": "light.sala"}, PIN)[0] == 200
    # share round trip through the editor API
    code = call(srv + "/api/admin/share/export", "POST", {"page": 0}, ADMIN)[1]["code"]
    pv = call(srv + "/api/admin/share/preview", "POST", {"code": code}, ADMIN)[1]
    assert pv["count"] >= 1
    n = len(cfg["pages"])
    assert call(srv + "/api/admin/share/import", "POST", {"code": code}, ADMIN)[1]["page"] == n
    # macro recorder (demo fake)
    assert call(srv + "/api/admin/macro/start", "POST", {}, ADMIN)[1]["state"] == "countdown"
    # CA certificate download (public, over HTTP)
    with ur.urlopen(srv + "/paddesk-ca.crt", timeout=10) as r:
        assert r.read()[:1] == b"\x30"
    # Pro: sending a window needs Pro + extended screen
    assert call(srv + "/api/sendwin", "POST", {}, PIN)[0] == 403
    cfg2 = copy.deepcopy(call(srv + "/api/admin/config")[1])
    cfg2["pages"] = cfg2["pages"][:n]
    cfg2["transfer"]["on"] = cfg2["presence"]["on"] = False
    call(srv + "/api/admin/config", "POST", cfg2, ADMIN)


def test_no_emoji_ios12_cant_draw():
    """The panel targets iPads stuck on iOS 12: newer emoji would show as empty boxes."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    import check_emoji
    assert check_emoji.scan(check_emoji.DEFAULT) == {}
