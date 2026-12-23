"""Checks GitHub Releases for a newer PadDesk and updates in one click.

* Source installs: downloads the release zip and copies it over (keeping config.json, plugins, wallpaper and usage
  data; a backup zip of the old version is kept).
* Installed app on Windows (3.10.3): downloads PadDesk-Setup-X.exe from the release, checks that its size and SHA-256
  match what GitHub publishes for that file, starts it in silent mode and quits; the installer replaces PadDesk.exe
  and opens it again. Settings, license, Pro and plugins live next to the .exe and are kept.

It checks a few seconds after PadDesk opens and then every 6 hours. Settings → "updates": "ask" (default: tell you in
the island, tray and editor), "auto" (install by itself when found at start-up) or "off"."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile

from . import VERSION
from .log import log
from .paths import DATA_DIR, IS_WIN, RES_DIR

SETUP_RE = re.compile(r"^PadDesk-Setup-[\w.\-]+\.exe$")
MODES = ("ask", "auto", "off")
KEEP = {"config.json", "config.backup.json", "usage.json", "wallpaper.jpg", "PadDesk.log"}
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


def _get(url, timeout=20, limit=60 * 1024 * 1024):
    req = urllib.request.Request(url, headers={"User-Agent": "PadDesk/" + VERSION, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        host = urllib.parse.urlparse(r.geturl()).hostname or ""
        if not (host == "github.com" or host.endswith(".github.com") or host.endswith(".githubusercontent.com")):
            raise RuntimeError("descarga fuera de GitHub / download outside GitHub: %s" % host)
        return r.read(limit)


class Updater:
    def __init__(self, cfg, live=None, start=True, quit=None):
        self.cfg, self.live, self.quit = cfg, live, quit
        self.on_change = None       # the tray refreshes its menu with this
        self.latest = None          # {"version", "url", "notes", "zip"}
        self.error = None
        self.checked = 0
        self.busy = False
        if start:
            threading.Thread(target=self._run, daemon=True, name="updates").start()

    def repo(self):
        r = str(self.cfg.get().get("updateRepo") or "").strip()
        return r if REPO_RE.match(r) else ""

    def mode(self):
        m = str(self.cfg.get().get("updates") or "ask")
        return m if m in MODES else "ask"

    @staticmethod
    def frozen_win():
        return bool(getattr(sys, "frozen", False)) and IS_WIN

    def can_install(self):
        if not getattr(sys, "frozen", False):
            return True
        return self.frozen_win() and bool(self.latest and self.latest.get("setup"))

    def check(self):
        repo = self.repo()
        if not repo:
            self.error, self.latest = "no-repo", None
            return None
        try:
            d = json.loads(_get("https://api.github.com/repos/%s/releases/latest" % repo).decode("utf-8"))
            self.latest = {"version": d.get("tag_name", "").lstrip("v"), "url": d.get("html_url"),
                           "notes": (d.get("body") or "")[:1500], "zip": d.get("zipball_url"), "setup": None}
            for a in d.get("assets") or []:
                if SETUP_RE.match(str(a.get("name") or "")):
                    dig = str(a.get("digest") or "")
                    self.latest["setup"] = {"name": a["name"], "url": a.get("browser_download_url"),
                                            "size": int(a.get("size") or 0),
                                            "sha256": dig[7:].lower() if dig.startswith("sha256:") else ""}
            self.error = None
            if self.available() and self.live:
                self.live.add("update", "PadDesk %s" % self.latest["version"], "Nueva versión / new version", icon="⬆️",
                              ttl=30, aid="update")
        except Exception as e:
            self.error = str(e)
        self.checked = time.time()
        if self.on_change:
            try:
                self.on_change()
            except Exception:
                pass
        return self.latest

    def available(self):
        return bool(self.latest and vtuple(self.latest["version"]) > vtuple(VERSION))

    def _run(self):
        time.sleep(8)                       # right after start-up, like other apps
        first = True
        while True:
            if self.repo() and self.mode() != "off":
                self.check()
                if first and self.mode() == "auto" and self.available() and self.can_install():
                    log.info("[update] installing %s automatically", self.latest["version"])
                    try:
                        self.install()
                    except Exception as e:
                        self.error = str(e)
                        log.warning("[update] %s", e)
            first = False
            time.sleep(6 * 3600)

    def public(self):
        return {"current": VERSION, "latest": self.latest, "available": self.available(), "error": self.error,
                "repo": self.repo(), "canInstall": self.can_install(), "exe": bool(getattr(sys, "frozen", False)),
                "mode": self.mode(), "busy": self.busy, "checked": self.checked}

    def install(self):
        """Source installs: copy the new code over (the caller restarts). Installed app on Windows: run the new
        installer silently and quit (it reopens PadDesk)."""
        if getattr(sys, "frozen", False):
            if not self.frozen_win():
                raise RuntimeError("En Mac descarga la nueva versión desde la página / on Mac download it from the release page")
            return self.install_setup()
        if not self.available():
            raise RuntimeError("Ya tienes la última versión / already up to date")
        self.busy = True
        try:
            data = _get(self.latest["zip"], timeout=120)
            z = zipfile.ZipFile(io.BytesIO(data))
            names = z.namelist()
            top = names[0].split("/")[0] + "/"
            if top + "PadDesk.py" not in names or top + "paddesk/__init__.py" not in names:
                raise RuntimeError("El archivo no parece PadDesk / not a PadDesk release")
            backup = os.path.join(DATA_DIR, "paddesk-%s-backup.zip" % VERSION)
            with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as bz:
                for root, dirs, files in os.walk(RES_DIR):
                    dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
                    for f in files:
                        full = os.path.join(root, f)
                        rel = os.path.relpath(full, RES_DIR)
                        if f not in KEEP and not rel.endswith("-backup.zip"):
                            bz.write(full, rel)
            for n in names:
                rel = n[len(top):]
                if not rel or n.endswith("/") or ".." in rel.split("/"):
                    continue
                if os.path.basename(rel) in KEEP:
                    continue
                dest = os.path.join(RES_DIR, *rel.split("/"))
                if rel.startswith("plugins/") and os.path.exists(dest):
                    continue                                 # never overwrite the user's plugins
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(n) as src, open(dest + ".new", "wb") as out:
                    shutil.copyfileobj(src, out)
                os.replace(dest + ".new", dest)
            log.info("[update] installed %s (backup: %s)", self.latest["version"], backup)
            return {"ok": True, "version": self.latest["version"], "backup": backup}
        finally:
            self.busy = False


    def install_setup(self, run=True):
        """Download PadDesk-Setup-X.exe, verify it, start it silently and quit PadDesk."""
        if not self.available():
            raise RuntimeError("Ya tienes la última versión / already up to date")
        st = (self.latest or {}).get("setup")
        if not st or not st.get("url"):
            raise RuntimeError("Esta versión no trae instalador para Windows / this release has no Windows installer")
        if not st.get("sha256"):
            raise RuntimeError("GitHub no publicó la huella del instalador; descárgalo desde la página / "
                               "no checksum published, download it from the release page")
        self.busy = True
        try:
            data = _get(st["url"], timeout=300, limit=300 * 1024 * 1024)
            if st.get("size") and len(data) != st["size"]:
                raise RuntimeError("Descarga incompleta / incomplete download")
            if hashlib.sha256(data).hexdigest() != st["sha256"]:
                raise RuntimeError("El instalador no coincide con el publicado en GitHub / installer checksum mismatch")
            if data[:2] != b"MZ":
                raise RuntimeError("El archivo no es un instalador de Windows / not a Windows installer")
            folder = tempfile.mkdtemp(prefix="paddesk-update-")
            path = os.path.join(folder, os.path.basename(st["name"]))
            with open(path, "wb") as f:
                f.write(data)
            args = [path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/MERGETASKS=!firewall"]
            log.info("[update] starting %s", st["name"])
            if run:
                flags = 0x00000008 | 0x00000200 if IS_WIN else 0     # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
                subprocess.Popen(args, close_fds=True, creationflags=flags)
                if self.quit:
                    threading.Thread(target=lambda: (time.sleep(1.5), self.quit()), daemon=True).start()
            return {"ok": True, "version": self.latest["version"], "installer": True, "args": args}
        finally:
            self.busy = False


def restart_later(delay=1.5):
    def go():
        time.sleep(delay)
        os.execv(sys.executable, [sys.executable] + sys.argv)
    threading.Thread(target=go, daemon=True).start()
