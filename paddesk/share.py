"""Share a page of buttons with a code (or QR / .paddesk file) and import other people's designs.

Code format: "PD1." + base64url(zlib(json)). Shared pages never carry secrets: HTTP headers/bodies, plugin settings
and AI prompts are removed on export. On import, buttons that run programs, call the internet or type into other
apps are dropped unless you explicitly allow them after reviewing the list.
"""
import base64
import copy
import json
import zlib

PREFIX = "PD1."
# Action types that can do something risky if a stranger wrote them
RISKY = ("cmd", "http", "open", "plugin", "macro", "text", "shortcut")
MAX_CODE = 200_000


def _clean_action(a):
    a = copy.deepcopy(a or {})
    if a.get("type") == "http":
        a.pop("headers", None)
        a.pop("body", None)
    if a.get("type") == "plugin":
        a.pop("params", None)
    if a.get("type") in ("routine", "page", "ai"):           # point at things that only exist on your PC
        return None
    if a.get("type") == "sequence":
        a["steps"] = [s for s in (_clean_action(s) for s in a.get("steps") or []) if s]
        if not a["steps"]:
            return None
    return a


def _clean_button(b):
    out = {k: b[k] for k in ("label", "icon", "color", "state") if k in b}
    if (b.get("action") or {}).get("type") == "folder":
        out["action"] = {"type": "folder"}
        out["folder"] = [x for x in (_clean_button(sb) for sb in b.get("folder") or []) if x]
    else:
        a = _clean_action(b.get("action"))
        if not a:
            return None
        out["action"] = a
    if b.get("hold"):
        h = _clean_action(b["hold"])
        if h:
            out["hold"] = h
    return out


def export_page(page):
    data = {"v": 1, "name": page.get("name", "Page"), "apps": page.get("apps", []),
            "buttons": [x for x in (_clean_button(b) for b in page.get("buttons") or []) if x]}
    raw = zlib.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    return PREFIX + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode(code):
    code = "".join(str(code or "").split())
    if code.startswith("{"):                              # a .paddesk file is plain JSON with a "code" key
        code = json.loads(code).get("code", "")
    if not code.startswith(PREFIX) or len(code) > MAX_CODE:
        raise ValueError("Código no válido / invalid code")
    body = code[len(PREFIX):]
    raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
    data = json.loads(zlib.decompress(raw, bufsize=65536).decode("utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("buttons"), list):
        raise ValueError("Código no válido / invalid code")
    return data


def _is_risky(a):
    if not isinstance(a, dict):
        return False
    if a.get("type") in RISKY:
        return True
    return any(_is_risky(s) for s in a.get("steps") or [])


def risky_buttons(data):
    out = []
    for b in data["buttons"]:
        items = b.get("folder") if (b.get("action") or {}).get("type") == "folder" else [b]
        for x in items or []:
            if _is_risky(x.get("action")) or _is_risky(x.get("hold")):
                a = x.get("action") or {}
                detail = a.get("command") or a.get("url") or a.get("target") or a.get("text") or a.get("type")
                out.append({"label": str(x.get("label", "?"))[:40], "type": a.get("type"), "detail": str(detail)[:120]})
    return out


def to_page(data, allow_risky=False):
    """A page ready to add to config.json (validated later by the normal config checks)."""
    def keep(b):
        if (b.get("action") or {}).get("type") == "folder":
            b = dict(b)
            b["folder"] = [x for x in (keep(sb) for sb in b.get("folder") or []) if x]
            return b
        if not allow_risky and (_is_risky(b.get("action")) or _is_risky(b.get("hold"))):
            return None
        return b
    btns = [x for x in (keep(copy.deepcopy(b)) for b in data["buttons"][:60]) if x]
    return {"name": str(data.get("name") or "Page")[:40], "apps": [str(a)[:40] for a in data.get("apps") or []][:20],
            "buttons": btns}
