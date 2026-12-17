"""Emoji that iOS 12 (iPad Air 1, iPad mini 2/3) can't draw: anything newer than Emoji 11.0.
They show as empty boxes or split in two. Run: python tools/check_emoji.py [files…]"""
import glob
import os
import re
import sys

NEW = [(0x1FA70, 0x1FAFF), (0x1F6D5, 0x1F6D7), (0x1F6FA, 0x1F6FC), (0x1F7E0, 0x1F7EB), (0x1F7F0, 0x1F7F0), (0x1F90C, 0x1F90F),
       (0x1F93F, 0x1F93F), (0x1F971, 0x1F972), (0x1F977, 0x1F978), (0x1F97B, 0x1F97B), (0x1F9A3, 0x1F9A4), (0x1F9AB, 0x1F9AD),
       (0x1F9BA, 0x1F9BF), (0x1F9C3, 0x1F9CA), (0x1F9CD, 0x1F9CF)]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = ["web/panel.html", "packs/*.json", "community/packs/*.json", "themes/*.json", "config.default.json", "paddesk/homeassistant.py"]


def bad_emoji(text):
    out = set()
    for ch in text:
        if any(a <= ord(ch) <= b for a, b in NEW):
            out.add(ch)
    for m in re.finditer("\U0001F9D1\u200d.", text):          # 🧑‍… people sequences arrived in Emoji 12.1
        out.add(m.group(0))
    return out


def scan(patterns, root=ROOT):
    found = {}
    for pat in patterns:
        for f in glob.glob(os.path.join(root, pat)):
            with open(f, encoding="utf-8") as fh:
                b = bad_emoji(fh.read())
            if b:
                found[os.path.relpath(f, root)] = sorted(b)
    return found


if __name__ == "__main__":
    res = scan(sys.argv[1:] or DEFAULT, root=os.getcwd() if len(sys.argv) > 1 else ROOT)
    for f, b in res.items():
        print("✗ %s: %s" % (f, " ".join(b)))
    print("emoji OK for iOS 12 ✓" if not res else "")
    sys.exit(1 if res else 0)
