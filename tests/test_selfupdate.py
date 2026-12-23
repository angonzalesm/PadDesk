"""3.10.3: the installed app on Windows updates itself from the GitHub release (verified installer, silent install)."""
import hashlib
import json
import sys

import pytest

from paddesk import updates


class Cfg:
    def __init__(self, **kw):
        self.d = {"updateRepo": "angonzalesm/PadDesk", "updates": "ask"}
        self.d.update(kw)

    def get(self):
        return self.d


SETUP = b"MZ" + b"\0" * 1000


def release(digest=True, version="99.0.0", data=SETUP):
    a = {"name": "PadDesk-Setup-%s.exe" % version, "browser_download_url": "https://github.com/x/y/releases/download/v/s.exe",
         "size": len(data)}
    if digest:
        a["digest"] = "sha256:" + hashlib.sha256(data).hexdigest()
    return {"tag_name": "v" + version, "html_url": "https://github.com/x", "body": "", "zipball_url": "z",
            "assets": [a, {"name": "PadDesk.exe", "browser_download_url": "u", "size": 1}]}


@pytest.fixture()
def frozen_win(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(updates, "IS_WIN", True)


def make(monkeypatch, rel, payload=SETUP):
    def fake_get(url, timeout=20, limit=0):
        return json.dumps(rel).encode() if "api.github.com" in url else payload
    monkeypatch.setattr(updates, "_get", fake_get)
    u = updates.Updater(Cfg(), start=False)
    u.check()
    return u


def test_check_finds_the_windows_installer(monkeypatch, frozen_win):
    u = make(monkeypatch, release())
    st = u.latest["setup"]
    assert st["name"] == "PadDesk-Setup-99.0.0.exe" and len(st["sha256"]) == 64
    assert u.available() and u.can_install() and u.public()["canInstall"]


def test_verified_installer_runs_silently(monkeypatch, frozen_win):
    u = make(monkeypatch, release())
    r = u.install_setup(run=False)
    assert r["installer"] and "/SILENT" in r["args"] and "/MERGETASKS=!firewall" in r["args"]
    assert open(r["args"][0], "rb").read() == SETUP


def test_tampered_installer_is_refused(monkeypatch, frozen_win):
    u = make(monkeypatch, release(), payload=b"MZ" + b"\1" * 1000)
    with pytest.raises(RuntimeError, match="checksum|coincide"):
        u.install_setup(run=False)


def test_installer_without_checksum_is_refused(monkeypatch, frozen_win):
    u = make(monkeypatch, release(digest=False))
    with pytest.raises(RuntimeError, match="huella|checksum"):
        u.install_setup(run=False)


def test_not_newer_or_not_windows(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(updates, "IS_WIN", False)
    u = make(monkeypatch, release())
    assert not u.can_install()                         # Mac app: open the release page instead
    monkeypatch.setattr(updates, "IS_WIN", True)
    u = make(monkeypatch, release(version="0.0.1"))
    with pytest.raises(RuntimeError):
        u.install_setup(run=False)


def test_update_mode_is_normalized():
    from paddesk.config import normalize
    from paddesk.config import DEFAULT_CONFIG_PATH
    d = json.load(open(DEFAULT_CONFIG_PATH, encoding="utf-8"))
    d["updates"] = "whatever"
    assert normalize(d)["updates"] == "ask"
    d["updates"] = "auto"
    assert normalize(d)["updates"] == "auto"
