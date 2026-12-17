"""Shows which strings are missing in each translation (web/i18n/*.json) — for translators.

    python tools/i18n_status.py          # summary
    python tools/i18n_status.py pt       # list missing keys for Portuguese
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def english(part):
    src = open(os.path.join(ROOT, "web", part + ".html"), encoding="utf-8").read()
    block = src[src.index("en: {"):]
    return set(re.findall(r"'([\w.]+)':", block[:block.index("\n  }")]))


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else None
    en = {"panel": english("panel"), "editor": english("editor")}
    for f in sorted(os.listdir(os.path.join(ROOT, "web", "i18n"))):
        lg = f[:-5]
        if want and lg != want:
            continue
        d = json.load(open(os.path.join(ROOT, "web", "i18n", f), encoding="utf-8"))
        for part in ("panel", "editor"):
            have = set((d.get(part) or {}).keys())
            miss = sorted(en[part] - have)
            print("%s %-6s %3d/%3d" % (lg, part, len(en[part] & have), len(en[part])))
            if want:
                for k in miss:
                    print("   ", k)


if __name__ == "__main__":
    main()
