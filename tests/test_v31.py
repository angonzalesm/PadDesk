"""Tests for 3.1: cross-platform keys, new actions, plugins and the new panel endpoints."""
import base64
import io
import json
import os
import textwrap

import pytest

from paddesk import config, keys
from paddesk.plugins import Plugins
from tests.test_server import PIN, call, srv  # noqa: F401  (fixture)

ADMIN = {"X-PadDesk-Admin": "1", "Content-Type": "application/json"}


def test_mod_maps_per_platform():
    mods, key = keys.parse("mod+shift+k")
    assert key == "k"
    assert keys.resolve_mods(mods, "windows")[0] == "ctrl"
    assert keys.resolve_mods(mods, "mac")[0] == "cmd"
    assert keys.resolve_mods(keys.parse("win+d")[0], "mac") == ["cmd"]


@pytest.mark.parametrize("bad", ["ctrl+a+b", "mod+nope", ""])
def test_keys_reject(bad):
    with pytest.raises(ValueError):
        keys.parse(bad)


@pytest.mark.parametrize("action", [
    {"type": "http", "url": "https://example.com/hook", "method": "POST"},
    {"type": "brightness", "delta": -10},
    {"type": "brightness", "value": 60},
    {"type": "focus", "app": "excel"},
    {"type": "output_next"},
    {"type": "dnd_toggle"},
    {"type": "shortcut", "name": "Modo foco"},
    {"type": "sequence", "steps": [{"type": "focus", "app": "teams"}, {"type": "keys", "keys": "mod+shift+m"}]},
])
def test_new_actions_valid(action):
    config.check_action(action, "test")


@pytest.mark.parametrize("action", [
    {"type": "http", "url": "file:///etc/passwd"},
    {"type": "http", "url": "https://x.com", "method": "TRACE"},
    {"type": "brightness", "value": 150},
    {"type": "keys", "keys": "mod+foo"},
])
def test_new_actions_invalid(action):
    with pytest.raises(ValueError):
        config.check_action(action, "test")


def test_plugin_loader(tmp_path):
    (tmp_path / "hello.py").write_text(textwrap.dedent('''
        def register(api):
            api.info(name="Hello", version="1.0")
            @api.action("say", label="Say", fields=[{"key": "who", "label": "Who"}])
            def say(params):
                return "hi " + params.get("who", "")
    '''), encoding="utf-8")
    (tmp_path / "broken.py").write_text("raise RuntimeError('boom')", encoding="utf-8")
    cfg = type("C", (), {"get": lambda self: {"plugins": {"hello": True}, "widgets": []}})()
    p = Plugins(cfg, folder=str(tmp_path))
    d = {x["id"]: x for x in p.describe()}
    assert d["hello"]["enabled"] and d["hello"]["actions"][0]["name"] == "say"
    assert "boom" in d["broken"]["error"]
    assert p.run("hello", "say", {"who": "Angel"}) == "hi Angel"


def test_new_endpoints_need_pin(srv):  # noqa: F811
    for path, body in [("/api/clipboard", {"text": "x"}), ("/api/output", {"next": True}),
                       ("/api/brightness", {"value": 50}), ("/api/dnd", {}), ("/api/window", {"id": 1})]:
        code, _, _ = call(srv + path, "POST", body)
        assert code == 401, path


def test_control_endpoints(srv):  # noqa: F811
    assert call(srv + "/api/brightness", "POST", {"value": 40}, PIN)[0] == 200
    assert call(srv + "/api/dnd", "POST", {}, PIN)[0] == 200
    assert call(srv + "/api/clipboard", "POST", {"text": "hola", "paste": False}, PIN)[0] == 200
    code, st, _ = call(srv + "/api/state", headers=PIN)
    assert code == 200 and st["control"]["brightness"] == 40


def test_cors_on_new_endpoints(srv):  # noqa: F811
    code, _, h = call(srv + "/api/brightness", "OPTIONS", None,
                      {"Origin": "http://192.168.1.20:8787", "Access-Control-Request-Headers": "X-PIN"})
    assert code in (200, 204)
    assert h.get("Access-Control-Allow-Origin") == "http://192.168.1.20:8787"


def test_wallpaper_admin_only_and_pin(srv):  # noqa: F811
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (10, 120, 200)).save(buf, "PNG")
    data = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    # without the admin header it is refused
    assert call(srv + "/api/admin/wallpaper", "POST", {"data": data}, {"Content-Type": "application/json"})[0] == 403
    assert call(srv + "/api/admin/wallpaper", "POST", {"data": data}, ADMIN)[1]["ok"]
    import urllib.request, urllib.error
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(srv + "/wallpaper.jpg?k=wrong", timeout=5)
    with urllib.request.urlopen(srv + "/wallpaper.jpg?k=246810", timeout=5) as r:
        assert r.headers["Content-Type"] == "image/jpeg"
    assert call(srv + "/api/admin/wallpaper", "POST", {"remove": True}, ADMIN)[1]["ok"]


def test_bundled_packs_are_valid():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for folder in ("packs", os.path.join("community", "packs")):
        for f in os.listdir(os.path.join(root, folder)):
            with open(os.path.join(root, folder, f), encoding="utf-8") as fh:
                p = json.load(fh)
            for i, b in enumerate(p["page"]["buttons"]):
                config.check_action(b["action"], "%s #%d" % (f, i))
