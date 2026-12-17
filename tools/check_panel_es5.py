"""Fail if web/panel.html uses JavaScript newer than ES5 (old tablets: Safari 12, old Android).
Requires Node.js; uses `npx acorn --ecma5`."""
import os
import re
import subprocess
import sys
import tempfile

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(root, "web", "panel.html"), encoding="utf-8").read()
js = re.search(r"<script>(.*)</script>", html, re.S).group(1)
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js)
r = subprocess.run("npx --yes acorn@8 --ecma5 --silent " + f.name, shell=True)
os.unlink(f.name)
print("panel.html is ES5 ✓" if r.returncode == 0 else "panel.html uses syntax newer than ES5 ✗")
sys.exit(r.returncode)
