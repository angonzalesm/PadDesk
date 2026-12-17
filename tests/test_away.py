"""Remote access without third parties (3.10): pairing, keys, permissions, knocking, router helpers."""
import json
import threading
import urllib.error
import urllib.request

import pytest

from paddesk import away, server
from tests.test_server import free_port, srv  # noqa: F401

PIN = {"X-PIN": "246810"}


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_settings_are_normalized():
    a = away.normalize({"on": 1, "port": "99999", "host": "https://Mi.Casa.example.com:8790/x", "hours": 5,
                        "allow": {"trackpad": 1, "evil": True}})
    assert a["on"] is True and a["port"] == 65535 and a["host"] == "mi.casa.example.com"
    assert a["hours"] == 0 and a["allow"] == {"buttons": True, "trackpad": True, "screen": False, "files": False, "shortcuts": False}
    assert away.normalize({"host": "<script>"})["host"] == ""
    assert away.normalize(None)["on"] is False


def test_feature_map():
    assert away.feature("/api/state") == "read"
    assert away.feature("/api/press") == "buttons"
    assert away.feature("/api/pointer") == "trackpad"
    assert away.feature("/api/xstream") == "screen"
    assert away.feature("/api/upload") == "files"
    assert away.feature("/api/presence") is None
    assert away.public_path("/i18n/es.json") and not away.public_path("/i18n/../x.json")


def test_classify_addresses():
    assert away.classify("100.72.1.9") == "cgnat"
    assert away.classify("192.168.1.10") == "private"
    assert away.classify("190.42.11.7") == "public"
    assert away.classify("nope") == "none"


def test_code_is_single_use_and_expires(tmp_path):
    c = Clock()
    a = away.Away(store=str(tmp_path / "a.json"), clock=c)
    code, _ = a.new_code()
    assert len(code) == 8 and all(ch in away.CODE_ALPHABET for ch in code)
    tok = a.pair(code[:4] + "-" + code[4:].lower(), "Mi iPhone", "1.2.3.4")      # dash and case don't matter
    assert tok and len(tok) >= 40
    assert a.pair(code, "again") is None                                        # single use
    code, _ = a.new_code()
    c.t += away.CODE_TTL + 1
    assert a.pair(code) is None                                                 # expired


def test_code_dies_after_wrong_tries(tmp_path):
    a = away.Away(store=str(tmp_path / "a.json"), clock=Clock())
    code, _ = a.new_code()
    for _ in range(away.CODE_TRIES):
        assert a.pair("WRONG000") is None
    assert a.pair(code) is None


def test_only_hashes_are_stored_and_revoke_works(tmp_path):
    p = tmp_path / "a.json"
    a = away.Away(store=str(p), clock=Clock())
    code, _ = a.new_code()
    tok = a.pair(code, "<b>Phone</b>", "1.2.3.4")
    text = p.read_text()
    assert tok not in text and "<b>" not in text
    dev = a.check(tok, "1.2.3.4")
    assert dev and dev["name"] == "bPhone/b"
    assert away.Away(store=str(p)).check(tok)                                   # survives a restart
    assert a.check(tok + "x") is None and a.check("") is None
    assert a.revoke(dev["id"]) and a.check(tok) is None


def test_knocking_gets_blocked(tmp_path):
    c = Clock()
    a = away.Away(store=str(tmp_path / "a.json"), clock=c)
    for _ in range(away.IP_FAILS):
        a.fail("6.6.6.6")
    assert a.banned("6.6.6.6") and not a.banned("7.7.7.7")
    c.t += away.IP_BAN + 1
    assert not a.banned("6.6.6.6")


def test_cookie_helpers():
    h = away.cookie_header("abc")
    assert "HttpOnly" in h and "Secure" in h and "SameSite=Strict" in h
    assert away.cookie_token("x=1; pd_dev=abc") == "abc" and away.cookie_token("") == ""


def test_router_description_and_soap_parsing():
    xml = b"""<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0"><device><friendlyName>Router Casa</friendlyName>
      <deviceList><device><deviceList><device><serviceList><service>
      <serviceType>urn:schemas-upnp-org:service:WANIPConnection:1</serviceType><controlURL>/ctl/IPConn</controlURL>
      </service></serviceList></device></deviceList></device></deviceList></device></root>"""
    url, st, name = away.parse_description(xml, "http://192.168.1.1:5000/rootDesc.xml")
    assert url == "http://192.168.1.1:5000/ctl/IPConn" and st.endswith("WANIPConnection:1") and name == "Router Casa"
    resp = b"""<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><u:GetExternalIPAddressResponse
      xmlns:u="urn:schemas-upnp-org:service:WANIPConnection:1"><NewExternalIPAddress>100.70.3.4</NewExternalIPAddress>
      </u:GetExternalIPAddressResponse></s:Body></s:Envelope>"""
    assert away.parse_soap(resp) == {"NewExternalIPAddress": "100.70.3.4"}
    env = away.soap_envelope("urn:x", "AddPortMapping", [("NewPortMappingDescription", "a<b")])
    assert b"a&lt;b" in env


def test_certificate_covers_public_name(tmp_path):
    from cryptography import x509
    from paddesk import secure
    crt, _, _ = secure.ensure(["192.168.1.5"], folder=str(tmp_path), names=["casa.example.com", "190.42.11.7"], leaf="away")
    san = x509.load_pem_x509_certificate(open(crt, "rb").read()).extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert "casa.example.com" in san.get_values_for_type(x509.DNSName)
    assert "190.42.11.7" in [str(i) for i in san.get_values_for_type(x509.IPAddress)]
    crt2, _, _ = secure.ensure(["192.168.1.5"], folder=str(tmp_path))                 # the LAN certificate is separate
    assert crt2 != crt


# ------------------------------------------------------------------ end to end on the remote port
@pytest.fixture()
def remote(srv, tmp_path):  # noqa: F811
    app = server.APP
    d = app.cfg.get()
    d["away"] = {"on": True, "allow": {"buttons": True}}
    app.cfg.save(d)
    app.away = away.Away(app.cfg, app.live, store=str(tmp_path / "away.json"))
    port = free_port()
    httpd = server.make_server(port, server.RemoteHandler)          # plain HTTP here; real use wraps it in TLS
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d" % port
    httpd.shutdown()
    d = app.cfg.get()
    d["away"] = {"on": False}
    app.cfg.save(d)


def rcall(url, method="GET", body=None, headers=None):
    req = urllib.request.Request(url, method=method, headers=dict(headers or {}),
                                 data=json.dumps(body).encode() if body is not None else None)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def pair(base):
    code, _ = server.APP.away.new_code()
    st, _, h = rcall(base + "/away/pair", "POST", {"code": code, "name": "test"})
    assert st == 200
    return {"Cookie": h["Set-Cookie"].split(";")[0]}


def test_unpaired_device_only_sees_pairing(remote):
    st, body, _ = rcall(remote + "/")
    assert st == 200 and b"/away/pair" in body and b"PadDesk" in body
    assert rcall(remote + "/api/state", headers=PIN)[0] == 401          # right PIN, no device key
    assert rcall(remote + "/icon.png")[0] == 200
    assert rcall(remote + "/editor")[0] == 404
    assert rcall(remote + "/api/admin/config")[0] == 404


def test_pairing_then_pin(remote):
    assert rcall(remote + "/away/pair", "POST", {"code": "AAAAAAAA"})[0] == 401
    dev = pair(remote)
    st, _, h = rcall(remote + "/", headers=dev)
    assert st == 200 and "SameSite=Strict" in h.get("Set-Cookie", "")
    assert rcall(remote + "/api/state", headers=dev)[0] == 401                       # still needs the PIN
    assert rcall(remote + "/api/state", headers=dict(dev, **PIN))[0] == 200
    evil = dict(dev, **PIN)
    evil["Origin"] = "https://evil.example"
    assert rcall(remote + "/api/state", headers=evil)[0] == 401                     # other sites can't drive it
    same = dict(dev, **PIN)
    same["Origin"] = "https://" + remote.split("//")[1]
    assert rcall(remote + "/api/state", headers=same)[0] == 200
    assert rcall(remote + "/api/admin/config", headers=dict(dev, **PIN))[0] == 404


def test_permissions_per_feature(remote):
    h = dict(pair(remote), **PIN)
    assert rcall(remote + "/api/press", "POST", {"page": 0, "button": 0}, h)[0] == 200
    st, body, _ = rcall(remote + "/api/pointer", "POST", {"m": [[1, 1]]}, h)
    assert st == 403 and b"remote:trackpad" in body
    assert rcall(remote + "/api/presence", "POST", {"present": False}, h)[0] == 403
    assert rcall(remote + "/api/upload?name=x.txt", "POST", {}, h)[0] == 403
    d = server.APP.cfg.get()
    d["away"]["allow"]["buttons"] = False
    server.APP.cfg.save(d)
    assert rcall(remote + "/api/press", "POST", {"page": 0, "button": 0}, h)[0] == 403
    assert rcall(remote + "/api/state", headers=h)[0] == 200                        # view-only still works


def test_revoke_and_turn_off(remote):
    h = dict(pair(remote), **PIN)
    did = server.APP.away.devices[0]["id"]
    assert server.APP.away.revoke(did)
    assert rcall(remote + "/api/state", headers=h)[0] == 401
    h = dict(pair(remote), **PIN)
    d = server.APP.cfg.get()
    d["away"]["on"] = False
    server.APP.cfg.save(d)
    assert rcall(remote + "/api/state", headers=h)[0] == 503


def test_bad_keys_get_the_address_blocked(remote):
    for _ in range(away.IP_FAILS):
        rcall(remote + "/api/state", headers={"Cookie": "pd_dev=forged"})
    assert rcall(remote + "/")[0] == 429
