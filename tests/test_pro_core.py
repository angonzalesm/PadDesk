"""Free core vs PadDesk Pro: offline license check and what stays locked without Pro."""
import base64
import json

import pytest

from paddesk import config, license as lic, pro
from paddesk.live import Activities
from paddesk.routines import Routines


def keypair():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    sk = Ed25519PrivateKey.generate()
    pub = sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return sk, base64.urlsafe_b64encode(pub).decode().rstrip("=")


def issue(sk, **over):
    payload = dict({"v": 1, "id": "t1", "email": "ana@example.com", "name": "Ana", "plan": "pro", "issued": "2026-12-16",
                    "major": 3}, **over)
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    sig = base64.urlsafe_b64encode(sk.sign(body.encode("ascii"))).decode().rstrip("=")
    return "PADDESK-%s.%s" % (body, sig)


@pytest.fixture
def free(tmp_path, monkeypatch):
    sk, pub = keypair()
    monkeypatch.setattr(lic, "PUBLIC_KEY", pub)
    monkeypatch.setattr(pro, "LICENSE_PATH", str(tmp_path / "license.key"))
    monkeypatch.setattr(pro, "DATA_DIR", str(tmp_path))
    pro.init(demo=False)
    yield sk
    pro.init(demo=True)                    # back to what the server fixture uses


def test_license_roundtrip_and_tampering(free):
    key = issue(free)
    assert lic.verify(key)["email"] == "ana@example.com"
    body, sig = key[8:].split(".")
    forged = json.loads(base64.urlsafe_b64decode(body + "==").decode())
    forged["plan"] = "team"
    fake = "PADDESK-" + base64.urlsafe_b64encode(json.dumps(forged).encode()).decode().rstrip("=") + "." + sig
    with pytest.raises(lic.LicenseError):
        lic.verify(fake)
    with pytest.raises(lic.LicenseError):
        lic.verify(issue(free, major=2))
    with pytest.raises(lic.LicenseError):
        lic.verify("hola")


def test_build_without_public_key_refuses(monkeypatch):
    monkeypatch.setattr(lic, "PUBLIC_KEY", "")
    with pytest.raises(lic.LicenseError):
        lic.verify("PADDESK-abc.def")


def test_free_mode_locks_pro_features(free):
    assert not pro.active()
    d = config.normalize({"profiles": [{"id": "door", "mode": "sign"}]})
    cfg = type("C", (), {"get": lambda self: d})()
    pub = config.Config.public(cfg) if hasattr(config.Config, "public") else None
    if pub is not None:
        assert pub["profiles"] == [] and pub["ai"] == []
    with pytest.raises(pro.ProRequired):
        pro.require("ai")


def test_free_mode_runs_only_two_routines(free):
    rs = [{"id": "r%d" % i, "name": "R%d" % i, "trigger": {"type": "manual"}, "steps": [{"type": "lock"}]} for i in range(4)]
    cfg = type("C", (), {"get": lambda self: {"routines": rs}})()
    assert len(Routines(cfg, Activities(), start=False).items()) == pro.FREE_ROUTINES


def test_activate_needs_the_pro_package(free):
    st = pro.activate(issue(free))
    assert st["licensed"] and st["email"] == "ana@example.com"
    assert st["active"] is False and st["installed"] is False      # licensed, but paddesk_pro isn't installed here
    assert pro.deactivate()["licensed"] is False
