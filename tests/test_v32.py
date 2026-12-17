"""3.2: live events (SSE), On Air, routines, AI, trackpad/mirror switches, Screen Time, updates."""
import json
import os
import time
import urllib.request

import pytest

from paddesk import config, updates
from paddesk.live import Activities, Usage
from paddesk.routines import Routines
from tests.test_server import PIN, call, srv  # noqa: F401

ADMIN = {"X-PadDesk-Admin": "1", "Content-Type": "application/json"}


def admin_cfg(srv, change):  # noqa: F811
    cfg = call(srv + "/api/admin/config")[1]
    change(cfg)
    code, r, _ = call(srv + "/api/admin/config", "POST", cfg, ADMIN)
    assert code == 200, r
    return r["config"]


def test_events_stream_requires_pin_and_sends_state(srv):  # noqa: F811
    assert call(srv + "/api/events?k=0000")[0] == 401
    with urllib.request.urlopen(srv + "/api/events?k=246810", timeout=5) as r:
        assert r.headers["Content-Type"].startswith("text/event-stream")
        buf = b""
        while b"data: " not in buf or not buf.rstrip(b"\n").endswith(b"}"):
            buf += r.read1(65536)
        line = [l for l in buf.split(b"\n") if l.startswith(b"data: ")][0]
        st = json.loads(line[6:])
    assert "cfg" in st and "onair" in st and "live" in st


def test_onair_toggle(srv):  # noqa: F811
    code, r, _ = call(srv + "/api/onair", "POST", {"value": True}, PIN)
    assert code == 200 and r["onair"]["active"]
    assert call(srv + "/api/onair", "POST", {"value": "auto"}, PIN)[1]["onair"]["active"] is False


def test_trackpad_and_mirror_off_by_default(srv):  # noqa: F811
    assert call(srv + "/api/pointer", "POST", {"m": [[3, 4]]}, PIN)[0] == 403
    assert call(srv + "/api/frame?k=246810")[0] == 403
    admin_cfg(srv, lambda c: c["remote"].update(trackpad=True, mirror=True))
    assert call(srv + "/api/pointer", "POST", {"m": [[3, 4]], "click": "left", "scroll": [0, 2]}, PIN)[0] == 200
    assert call(srv + "/api/key", "POST", {"key": "rm -rf"}, PIN)[0] == 400          # only a few named keys
    with urllib.request.urlopen(srv + "/api/frame?k=246810&w=1", timeout=5) as r:
        assert r.headers["Content-Type"] == "image/jpeg" and r.read(3) == b"\xff\xd8\xff"
    admin_cfg(srv, lambda c: c["remote"].update(trackpad=False, mirror=False))


def test_manual_routine_from_panel_only_if_manual(srv):  # noqa: F811
    def add(c):
        c["routines"] = [
            {"id": "focus", "name": "Foco", "icon": "🎯", "trigger": {"type": "manual"}, "page": 0,
             "steps": [{"type": "dnd_toggle"}]},
            {"id": "morning", "name": "Mañana", "trigger": {"type": "time", "at": "08:30", "days": [1]},
             "steps": [{"type": "media", "key": "play_pause"}]}]
    admin_cfg(srv, add)
    st = call(srv + "/api/state", headers=PIN)[1]
    assert [r["id"] for r in st["routines"]] == ["focus"]
    assert call(srv + "/api/routine", "POST", {"id": "morning"}, PIN)[0] == 404
    before = st["cmd"]["seq"]
    assert call(srv + "/api/routine", "POST", {"id": "focus"}, PIN)[0] == 200
    time.sleep(0.5)
    assert call(srv + "/api/state", headers=PIN)[1]["cmd"]["seq"] == before + 1


@pytest.mark.parametrize("routine", [
    {"id": "Bad Id", "name": "x", "trigger": {"type": "manual"}, "steps": [{"type": "lock"}]},
    {"id": "t", "name": "x", "trigger": {"type": "time", "at": "25:00"}, "steps": [{"type": "lock"}]},
    {"id": "t", "name": "x", "trigger": {"type": "manual"}, "steps": [{"type": "routine", "routine": "t"}]},
    {"id": "t", "name": "x", "trigger": {"type": "app"}, "steps": [{"type": "lock"}]},
])
def test_invalid_routines(routine):
    d = config.normalize({"routines": [routine]})
    with pytest.raises(ValueError):
        config.validate(d)


def test_time_trigger_fires_once():
    class Cfg:
        def get(self):
            return {"routines": [{"id": "a", "name": "A", "trigger": {"type": "time", "at": "08:30", "days": [1]},
                                  "steps": [{"type": "wait", "ms": 1}]}]}
    r = Routines(Cfg(), Activities(), start=False)
    ran = []
    r.run = lambda rid, why="": ran.append(rid)
    monday = time.strptime("2026-12-14 08:30", "%Y-%m-%d %H:%M")
    r.check_time(monday)
    r.check_time(monday)
    r.check_time(time.strptime("2026-12-15 08:30", "%Y-%m-%d %H:%M"))      # Tuesday: not in days
    assert ran == ["a"]


def test_ai_action_validation_and_public_hides_key():
    config.check_action({"type": "ai", "prompt": "summary", "output": "paste"}, "t")
    with pytest.raises(ValueError):
        config.check_action({"type": "ai", "prompt": "summary", "output": "email-it"}, "t")
    d = config.normalize({"ai": {"apiKey": "sk-secret"}})
    assert d["ai"]["apiKey"] == "sk-secret" and len(d["ai"]["prompts"]) >= 4


def test_public_config_never_has_api_key(srv):  # noqa: F811
    admin_cfg(srv, lambda c: c["ai"].update(apiKey="sk-ant-secret"))
    st = call(srv + "/api/state", headers=PIN)[1]
    assert "sk-ant-secret" not in json.dumps(st)


def test_ai_from_panel_shows_activity(srv):  # noqa: F811
    code, r, _ = call(srv + "/api/ai", "POST", {"prompt": "summary"}, PIN)
    assert code == 200 and r["result"]["async"]
    live = call(srv + "/api/state", headers=PIN)[1]["live"]
    assert any(a["kind"] == "ai" for a in live)


def test_usage_counts(tmp_path):
    class Cfg:
        def widget(self, t):
            return {"on": False}
    u = Usage(Cfg(), None, path=str(tmp_path / "u.json"))
    u.tick("excel", "Excel", 120)
    u.tick("chrome", "Chrome", 60)
    p = u.public()
    assert p["total"] == 180 and p["top"][0]["name"] == "Excel"
    u.save()
    assert json.loads((tmp_path / "u.json").read_text())["days"]


def test_version_compare_and_repo():
    assert updates.vtuple("v3.10.0") > updates.vtuple("3.9.9")
    assert updates.REPO_RE.match("angel/PadDesk") and not updates.REPO_RE.match("https://evil/x")


def test_update_install_keeps_user_files(tmp_path, monkeypatch):
    import io as _io
    import zipfile as _zf
    res = tmp_path / "app"
    (res / "paddesk").mkdir(parents=True)
    (res / "PadDesk.py").write_text("old")
    (res / "config.json").write_text('{"pin": "999999"}')
    (res / "plugins").mkdir()
    (res / "plugins" / "mine.py").write_text("# my plugin")
    buf = _io.BytesIO()
    with _zf.ZipFile(buf, "w") as z:
        z.writestr("user-PadDesk-abc/PadDesk.py", "new")
        z.writestr("user-PadDesk-abc/paddesk/__init__.py", "VERSION = '9.9.9'")
        z.writestr("user-PadDesk-abc/config.json", '{"pin": "1234"}')
        z.writestr("user-PadDesk-abc/plugins/mine.py", "# overwritten!")
        z.writestr("user-PadDesk-abc/plugins/new_example.py", "# example")
    monkeypatch.setattr(updates, "RES_DIR", str(res))
    monkeypatch.setattr(updates, "DATA_DIR", str(res))
    monkeypatch.setattr(updates, "_get", lambda url, timeout=20, limit=0: buf.getvalue())
    u = updates.Updater(type("C", (), {"get": lambda self: {"updateRepo": "u/PadDesk"}})(), start=False)
    u.latest = {"version": "9.9.9", "url": "https://github.com/u/PadDesk", "zip": "https://api.github.com/x"}
    r = u.install()
    assert r["ok"] and (res / "PadDesk.py").read_text() == "new"
    assert "999999" in (res / "config.json").read_text()
    assert (res / "plugins" / "mine.py").read_text() == "# my plugin"
    assert (res / "plugins" / "new_example.py").exists()
    assert os.path.exists(r["backup"])


def test_update_rejects_non_paddesk_zip(tmp_path, monkeypatch):
    import io as _io
    import zipfile as _zf
    buf = _io.BytesIO()
    with _zf.ZipFile(buf, "w") as z:
        z.writestr("evil/run.py", "x")
    monkeypatch.setattr(updates, "RES_DIR", str(tmp_path))
    monkeypatch.setattr(updates, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(updates, "_get", lambda url, timeout=20, limit=0: buf.getvalue())
    u = updates.Updater(type("C", (), {"get": lambda self: {}})(), start=False)
    u.latest = {"version": "99.0.0", "zip": "https://api.github.com/x", "url": ""}
    with pytest.raises(RuntimeError):
        u.install()
