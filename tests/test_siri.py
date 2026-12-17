"""Siri / Shortcuts links (3.10): one secret address per button, nothing else."""
import copy
import threading

import pytest

from paddesk import away, server, siri
from tests.test_away import rcall
from tests.test_server import free_port, srv  # noqa: F401


@pytest.fixture()
def sc(srv, tmp_path):  # noqa: F811
    server.APP.shortcuts = siri.Shortcuts(server.APP.cfg, store=str(tmp_path / "sc.json"))
    yield srv


def test_link_presses_only_its_button(sc, tmp_path):
    item, tok = server.APP.shortcuts.create(0, 0)
    assert tok.startswith("pd_") and tok not in open(tmp_path / "sc.json").read()
    st, body, _ = rcall(sc + "/api/sc/" + tok, "POST", {})
    assert st == 200, body
    assert server.APP.shortcuts.items[0]["uses"] == 1
    st, body, _ = rcall(sc + "/api/sc/" + tok)                 # GET only explains, never presses
    assert st == 200 and b"POST" in body and server.APP.shortcuts.items[0]["uses"] == 1
    assert rcall(sc + "/api/sc/pd_wrong", "POST", {})[0] == 404
    assert rcall(sc + "/api/sc/" + tok, "POST", {}, {"Origin": "https://evil.example"})[0] == 403
    assert server.APP.shortcuts.revoke(item["id"])
    assert rcall(sc + "/api/sc/" + tok, "POST", {})[0] == 404


def test_label_is_escaped_on_the_setup_page(sc):
    d = copy.deepcopy(server.APP.cfg.get())
    keep = copy.deepcopy(d)
    d["pages"][0]["buttons"][0]["label"] = '<img src=x onerror=alert(1)>'
    server.APP.cfg.save(d)
    try:
        _, tok = server.APP.shortcuts.create(0, 0)
        body = rcall(sc + "/api/sc/" + tok)[1]
        assert b"<img src=x" not in body and b"&lt;img" in body
    finally:
        server.APP.cfg.save(keep)


def test_link_follows_a_moved_button(sc):
    keep = copy.deepcopy(server.APP.cfg.get())
    it_pub, tok = server.APP.shortcuts.create(0, 1)
    d = copy.deepcopy(keep)
    b = d["pages"][0]["buttons"].pop(1)
    d["pages"][0]["buttons"].insert(0, b)
    server.APP.cfg.save(d)
    try:
        it = server.APP.shortcuts.find(tok)
        assert server.APP.shortcuts.resolve(it) == (0, 0)
        d["pages"][0]["buttons"].pop(0)
        server.APP.cfg.save(d)
        if not any(x.get("label") == it["label"] for p in d["pages"] for x in p["buttons"]):
            assert rcall(sc + "/api/sc/" + tok, "POST", {})[0] == 410
    finally:
        server.APP.cfg.save(keep)


def test_wrong_links_get_blocked(tmp_path):
    c = [1000.0]
    s = siri.Shortcuts(store=str(tmp_path / "x.json"), clock=lambda: c[0])
    for _ in range(siri.FAILS):
        s.fail("5.5.5.5")
    assert s.banned("5.5.5.5")
    c[0] += siri.BAN + 1
    assert not s.banned("5.5.5.5")


def test_remote_port_needs_permission(sc, tmp_path):
    app = server.APP
    d = app.cfg.get()
    d["away"] = {"on": True, "allow": {"buttons": True, "shortcuts": False}}
    app.cfg.save(d)
    app.away = away.Away(app.cfg, app.live, store=str(tmp_path / "away.json"))
    port = free_port()
    httpd = server.make_server(port, server.RemoteHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % port
    try:
        _, tok = app.shortcuts.create(0, 0)
        assert rcall(base + "/api/sc/" + tok, "POST", {})[0] == 403
        d = app.cfg.get()
        d["away"]["allow"]["shortcuts"] = True
        app.cfg.save(d)
        assert rcall(base + "/api/sc/" + tok, "POST", {})[0] == 200        # no pairing needed: the link is the key
        assert rcall(base + "/api/state", headers={"X-PIN": "246810"})[0] == 401   # …and it opens nothing else
        for _ in range(away.IP_FAILS):
            rcall(base + "/api/sc/pd_forged", "POST", {})
        assert rcall(base + "/")[0] == 429
    finally:
        httpd.shutdown()
        d = app.cfg.get()
        d["away"] = {"on": False}
        app.cfg.save(d)
