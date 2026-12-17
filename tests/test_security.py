"""3.9.1: the PIN can't be brute-forced, websites can't talk to the agent, no guessable PINs."""
import concurrent.futures as cf
import copy
import urllib.request as ur

from paddesk import security, server
from paddesk.config import Config
from tests.test_server import PIN, call, srv  # noqa: F401
from tests.test_v38 import ADMIN


def test_guard_counts_parallel_guesses_atomically():
    now = [1000.0]
    g = security.PinGuard(clock=lambda: now[0])
    with cf.ThreadPoolExecutor(64) as ex:
        res = list(ex.map(lambda i: g.check("%06d" % i, "482913"), range(500)))
    assert res.count(False) == security.MAX_FAILS          # only 10 guesses ever got checked
    assert res.count("locked") == 500 - security.MAX_FAILS
    assert g.check("482913", "482913") == "locked"          # not even the right PIN while locked
    now[0] += security.BASE_LOCK + 1
    assert g.check("482913", "482913") is True
    for i in range(10):
        g.check("x", "482913")
    first = g.locked_until - now[0]
    now[0] = g.locked_until + 1
    for i in range(10):
        g.check("x", "482913")
    assert g.locked_until - now[0] == 2 * first             # each new lock doubles until a good PIN
    g.unlock()
    assert g.status()["locked"] is False


def test_weak_pins_and_random_pins():
    for p in ("1234", "123456", "000000", "121212", "987654", "4567890", "11112222"):
        assert security.weak_pin(p), p
    for p in ("482913", "70315264"):
        assert not security.weak_pin(p), p
    for _ in range(50):
        p = security.random_pin()
        assert len(p) == 6 and not security.weak_pin(p)


def test_origin_rules():
    ok = [None, "", "http://192.168.1.20:8787", "https://10.0.0.5:8788", "http://paddesk.local:8787", "http://localhost:8787",
          "http://[::1]:8787", "http://172.20.1.1", "http://100.101.2.3:8787", "http://mi-pc.tailnet.ts.net:8787"]
    bad = ["https://sitio-malicioso.com", "http://8.8.8.8", "null", "http://192.168.1.20.evil.com", "file://"]
    assert all(security.origin_allowed(o) for o in ok)
    assert not any(security.origin_allowed(o) for o in bad)


def test_first_run_pin_is_random(tmp_path):
    c = Config(str(tmp_path / "config.json"))
    assert not security.weak_pin(c.get()["pin"])


def _try(base, pin, origin=None):
    h = {"X-PIN": pin}
    if origin:
        h["Origin"] = origin
    try:
        with ur.urlopen(ur.Request(base + "/api/state", headers=h), timeout=20) as r:
            return r.status
    except ur.HTTPError as e:
        return e.code


def test_attack_is_stopped(srv):  # noqa: F811
    try:
        # 1) A website (any internet origin) can't even try: rejected before the PIN is checked, never counts
        with cf.ThreadPoolExecutor(40) as ex:
            codes = list(ex.map(lambda i: _try(srv, "%06d" % i, "https://sitio-malicioso.com"), range(40)))
        assert set(codes) == {401} and not server.GUARD.status()["locked"]
        assert _try(srv, "246810", "https://sitio-malicioso.com") == 401
        req = ur.Request(srv + "/api/state", method="OPTIONS", headers={"Origin": "https://sitio-malicioso.com",
                                                                          "Access-Control-Request-Method": "GET"})
        try:
            ur.urlopen(req, timeout=5)
            raise AssertionError("preflight should fail")
        except ur.HTTPError as e:
            assert e.code == 403
        req = ur.Request(srv + "/api/state", method="OPTIONS", headers={"Origin": "http://192.168.1.50:8787",
                                                                          "Access-Control-Request-Method": "GET"})
        with ur.urlopen(req, timeout=5) as r:
            assert r.headers["Access-Control-Allow-Origin"] == "http://192.168.1.50:8787"
        # 2) A program on the network firing guesses in parallel: locked after 10, even the right PIN waits
        with cf.ThreadPoolExecutor(60) as ex:
            codes = list(ex.map(lambda i: _try(srv, "%06d" % (100000 + i)), range(120)))
        assert codes.count(401) <= security.MAX_FAILS and codes.count(429) >= 100
        assert _try(srv, "246810") == 429
        assert call(srv + "/api/admin/info")[1]["security"]["locked"] is True
        # 3) The editor on the PC unlocks it
        assert call(srv + "/api/admin/unlock", "POST", {}, ADMIN)[0] == 200
        assert _try(srv, "246810") == 200
        assert _try(srv, "246810", "http://192.168.1.50:8787") == 200        # the panel served by another PC
    finally:
        server.GUARD.unlock()


def test_weak_pin_cant_be_saved(srv):  # noqa: F811
    cfg = copy.deepcopy(call(srv + "/api/admin/config")[1])
    was = getattr(server.APP, "demo", False)
    server.APP.demo = False
    try:
        cfg["pin"] = "1234"
        st, r, _ = call(srv + "/api/admin/config", "POST", cfg, ADMIN)
        assert st == 400 and r.get("weakPin")
        cfg["pin"] = "246810"
        assert call(srv + "/api/admin/config", "POST", cfg, ADMIN)[0] == 200
    finally:
        server.APP.demo = was
