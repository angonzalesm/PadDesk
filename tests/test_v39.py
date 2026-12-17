"""3.9: battery care, automatic modes."""
import copy
import time

import pytest

from paddesk import config, modes
from paddesk.battery import BatteryCare
from tests.test_server import PIN, call, srv  # noqa: F401
from tests.test_v38 import ADMIN, Cfg


class FakeHome:
    def __init__(self, level=None):
        self.calls, self.level = [], level

    def toggle(self, entity, service=None, trusted=False):
        assert trusted
        self.calls.append((entity, service))

    def client(self):
        lv = self.level
        return type("C", (), {"states": lambda s: [{"entity_id": "sensor.ipad_battery", "state": str(lv)}]})()


def _care(**b):
    now = [1_000_000.0]
    cfg = Cfg({"battery": dict({"on": True, "plug": "switch.cargador"}, **b)})
    home = FakeHome(b.pop("_lv", None))
    return BatteryCare(cfg, home, clock=lambda: now[0]), home, now


def test_battery_keeps_between_low_and_high():
    care, home, now = _care()
    care.report(0.35)                       # Battery API style 0-1
    care.tick()
    assert home.calls[-1] == ("switch.cargador", "turn_on") and care.level == 35
    care.report(60)
    care.tick()
    assert len(home.calls) == 1             # between 40 and 80: leave it
    care.report(81)
    care.tick()
    assert home.calls[-1] == ("switch.cargador", "turn_off")
    now[0] += 31 * 60                       # the tablet stopped reporting: charge, never let it die
    care.tick()
    assert home.calls[-1] == ("switch.cargador", "turn_on") and care.reason == "no-data"


def test_battery_from_sensor_and_schedule():
    care, home, now = _care(source="sensor", sensor="sensor.ipad_battery")
    home.level = 92
    care.tick()
    assert home.calls[-1] == ("switch.cargador", "turn_off")
    care, home, now = _care(source="schedule", onMin=60, offMin=120)
    care.tick()
    assert home.calls[-1][1] == "turn_on"
    now[0] += 61 * 60
    care.tick()
    assert home.calls[-1][1] == "turn_off"
    now[0] += 120 * 60
    care.tick()
    assert home.calls[-1][1] == "turn_on"


def test_battery_limits_are_sane():
    d = config.normalize({"battery": {"low": 70, "high": 72, "source": "x"}})["battery"]
    assert d["high"] - d["low"] >= 10 and d["source"] == "tablet"


def _modes(t, onair=False, app="", away=None):
    cfg = Cfg({"modes": {"on": True}})
    o = type("O", (), {"public": lambda s: {"active": onair}})()
    dk = type("D", (), {"active_app": app})()
    return modes.Modes(cfg, o, dk, presence=lambda: None if away is None else {"present": not away}, clock=lambda: t)


def _ts(wday, hh, mm=0):
    """A local timestamp on a given weekday (0 = Monday) at hh:mm."""
    base = time.mktime((2026, 12, 14, hh, mm, 0, 0, 0, -1))      # 14 Dec 2026 is a Monday
    return base + wday * 86400


def test_modes_pick_by_trigger_order():
    assert _modes(_ts(1, 10)).current()["id"] == "work"            # Tuesday 10:00
    assert _modes(_ts(5, 11)).current()["id"] == "home"            # Saturday 11:00
    assert _modes(_ts(2, 23)).current()["id"] == "night"           # Wednesday 23:00
    assert _modes(_ts(3, 3)).current()["id"] == "night"            # after midnight still night
    assert _modes(_ts(1, 10), onair=True).current()["id"] == "meeting"   # On Air beats the clock
    assert _modes(_ts(1, 19)).current() is None                    # nothing matches: default panel


def test_manual_mode_until_next_change():
    t = [_ts(1, 10)]
    cfg = Cfg({"modes": {"on": True}})
    m = modes.Modes(cfg, None, None, clock=lambda: t[0])
    assert m.current()["id"] == "work"
    m.set_manual("home")
    assert m.current()["id"] == "home" and m.current()["manual"]
    t[0] = _ts(2, 23)                                              # automatic change → back to automatic
    assert m.current()["id"] == "night"
    with pytest.raises(ValueError):
        m.set_manual("nope")


def test_v39_endpoints(srv):  # noqa: F811
    cfg = copy.deepcopy(call(srv + "/api/admin/config")[1])
    assert call(srv + "/api/battery", "POST", {"level": 0.5}, PIN)[0] == 403        # off by default
    assert "mode" in call(srv + "/api/state", headers=PIN)[1]
    cfg["modes"]["on"] = True
    cfg["battery"].update(on=True, plug="switch.cafetera")
    assert call(srv + "/api/admin/config", "POST", cfg, ADMIN)[0] == 200
    assert call(srv + "/api/battery", "POST", {"level": 0.5, "charging": True}, PIN)[0] == 200
    st = call(srv + "/api/state", headers=PIN)[1]
    assert st["battery"]["level"] == 50 and len(st["mode"]["list"]) == 4
    assert call(srv + "/api/mode", "POST", {"id": "night"}, PIN)[1]["mode"] == "night"
    assert call(srv + "/api/state", headers=PIN)[1]["mode"]["current"]["id"] == "night"
    assert call(srv + "/api/mode", "POST", {"id": "zzz"}, PIN)[0] == 400
    call(srv + "/api/mode", "POST", {"id": "auto"}, PIN)
    cfg["modes"]["on"] = False
    cfg["battery"]["on"] = False
    call(srv + "/api/admin/config", "POST", cfg, ADMIN)


def test_bundled_gallery_without_url(srv):  # noqa: F811
    """3.9.2: the editor's gallery shows the designs that ship with PadDesk when no community URL is set."""
    from paddesk import server
    keep = server.APP.cfg.get()["communityUrl"]
    d = server.APP.cfg.get()
    d["communityUrl"] = ""
    server.APP.cfg.save(d)
    try:
        r = call(srv + "/api/admin/community")[1]
    finally:
        d = server.APP.cfg.get()
        d["communityUrl"] = keep
        server.APP.cfg.save(d)
    assert r["ok"] and len(r["packs"]) >= 15 and all(p["url"].startswith("local:") for p in r["packs"])
    one = next(p for p in r["packs"] if p["id"] == "oficina")
    pk = call(srv + "/api/admin/community-pack?url=" + one["url"])[1]
    assert pk["ok"] and pk["pack"]["page"]["buttons"]
    assert call(srv + "/api/admin/community-pack?url=local:../config.json")[1]["ok"] is False
    assert call(srv + "/api/admin/community-pack?url=local:packs/../../config.json")[1]["ok"] is False
