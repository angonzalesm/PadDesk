"""Validates every pack in packs/ and community/ (used by CI): structure, actions and index entries."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from paddesk import config  # noqa: E402

def check(path):
    with open(path, encoding="utf-8") as f:
        p = json.load(f)
    errs = []
    for k in ("id", "name", "page"):
        if k not in p:
            errs.append("missing '%s'" % k)
    for i, b in enumerate((p.get("page") or {}).get("buttons") or []):
        try:
            config.check_action(b.get("action") or {}, "button %d" % (i + 1))
        except Exception as e:
            errs.append("button %d: %s" % (i + 1, e))
        if b.get("action", {}).get("type") == "cmd" and "community" in path:
            errs.append("button %d: 'cmd' actions are not allowed in community packs" % (i + 1))
    return errs

bad = 0
files = [os.path.join(ROOT, "packs", f) for f in sorted(os.listdir(os.path.join(ROOT, "packs"))) if f.endswith(".json")]
cdir = os.path.join(ROOT, "community", "packs")
files += [os.path.join(cdir, f) for f in sorted(os.listdir(cdir)) if f.endswith(".json")]
for f in files:
    e = check(f)
    print(("FAIL " if e else "ok   ") + os.path.relpath(f, ROOT) + ("" if not e else ": " + "; ".join(e)))
    bad += bool(e)
with open(os.path.join(ROOT, "community", "index.json"), encoding="utf-8") as f:
    idx = json.load(f)
for p in idx["packs"]:
    if not os.path.exists(os.path.join(ROOT, "community", p["url"])):
        print("FAIL index: %s -> %s not found" % (p["id"], p["url"])); bad += 1
sys.exit(1 if bad else 0)
