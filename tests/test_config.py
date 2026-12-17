import copy
import json

import pytest

from paddesk.config import Config, normalize, pack_to_page, load_pack, validate
from paddesk import config


def base():
    return normalize({"pin": "482913", "pages": [{"name": "P", "buttons": [
        {"label": "A", "color": "#112233", "action": {"type": "keys", "keys": "ctrl+shift+m"}}]}]})


def test_normalize_adds_new_widgets_and_theme_defaults():
    d = normalize({"widgets": [{"type": "clock", "on": False}]})
    types = [w["type"] for w in d["widgets"]]
    assert types[0] == "clock" and d["widgets"][0]["on"] is False
    assert "mixer" in types and "powerbi" in types
    assert d["theme"]["night"]["from"] == "22:00"
    assert d["pages"]                                       # never empty


def test_validate_ok():
    validate(base())


@pytest.mark.parametrize("mutate, msg", [
    (lambda d: d.update(pin="12"), "PIN"),
    (lambda d: d["pages"][0]["buttons"][0]["action"].update(keys="ctrl+pez"), "pez"),
    (lambda d: d["pages"][0]["buttons"][0].update(color="red"), "color"),
    (lambda d: d["pages"][0]["buttons"][0].update(action={"type": "sequence", "steps": []}), "pasos"),
    (lambda d: d["theme"]["night"].update({"from": "25:00"}), "HH:MM"),
])
def test_validate_rejects(mutate, msg):
    d = base()
    mutate(d)
    with pytest.raises(ValueError, match=msg):
        validate(d)


def test_folder_rules():
    d = base()
    d["pages"][0]["buttons"].append({"label": "F", "action": {"type": "folder"}, "folder": [
        {"label": "x", "action": {"type": "keys", "keys": "win+d"}}]})
    validate(d)
    nested = copy.deepcopy(d)
    nested["pages"][0]["buttons"][1]["folder"].append({"label": "n", "action": {"type": "folder"}, "folder": []})
    with pytest.raises(ValueError, match="nested"):
        validate(nested)


def test_hold_cannot_be_folder():
    d = base()
    d["pages"][0]["buttons"][0]["hold"] = {"type": "folder"}
    with pytest.raises(ValueError):
        validate(d)


def test_public_hides_secrets(tmp_path):
    p = tmp_path / "config.json"
    d = base()
    for w in d["widgets"]:
        if w["type"] == "calendar":
            w["icsUrl"] = "https://secret.example/cal.ics"
        if w["type"] == "powerbi":
            w["clientId"] = "abc"
    p.write_text(json.dumps(d), encoding="utf-8")
    pub = json.dumps(Config(str(p)).public())
    assert "secret.example" not in pub and "482913" not in pub and "abc" not in pub
    assert "ctrl+shift+m" not in pub                         # actions never reach the tablet


def test_packs_are_valid():
    for pid in ("teams", "windows", "audio", "browser", "office", "powerbi"):
        pack = load_pack(pid)
        for lang in ("es", "en"):
            page = pack_to_page(pack, lang)
            d = base()
            d["pages"] = [page]
            validate(d)
            assert all(isinstance(b["label"], str) for b in page["buttons"])


def test_first_run_creates_starter_pages(tmp_path, monkeypatch):
    monkeypatch.setenv("LANG", "es_PE.UTF-8")
    monkeypatch.setattr("os.name", "posix", raising=False)
    c = Config(str(tmp_path / "config.json"))
    names = [p["name"] for p in c.get()["pages"]]
    assert c.created and names[1:3] == ["Teams", "Audio"] and names[0] in ("Día a día", "Everyday")
    # platform-only packs (Windows / Mac) only appear on their own system
    assert ("Windows" in names) == (config.PLATFORM == "windows") and ("Mac" in names) == (config.PLATFORM == "mac")
