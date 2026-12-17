"""Checks GitHub Releases for a newer PadDesk and, for source installs, updates in one click
(keeping config.json, plugins, wallpaper and usage data; a backup zip of the old version is kept)."""
import io
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.parse
import urllib.request
import zipfile

from . import VERSION
from .log import log
from .paths import DATA_DIR, RES_DIR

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
    def __init__(self, cfg, live=None, start=True):
        self.cfg, self.live = cfg, live
        self.latest = None          # {"version", "url", "notes", "zip"}
        self.error = None
        self.checked = 0
        self.busy = False
        if start:
            threading.Thread(target=self._run, daemon=True, name="updates").start()

    def repo(self):
        r = str(self.cfg.get().get("updateRepo") or "").strip()
        return r if REPO_RE.match(r) else ""

    def check(self):
        repo = self.repo()
        if not repo:
            self.error, self.latest = "no-repo", None
            return None
        try:
            d = json.loads(_get("https://api.github.com/repos/%s/releases/latest" % repo).decode("utf-8"))
            self.latest = {"version": d.get("tag_name", "").lstrip("v"), "url": d.get("html_url"),
                           "notes": (d.get("body") or "")[:1500], "zip": d.get("zipball_url")}
            self.error = None
            if self.available() and self.live:
                self.live.add("update", "PadDesk %s" % self.latest["version"], "Nueva versión / new version", icon="⬆️",
                              ttl=30, aid="update")
        except Exception as e:
            self.error = str(e)
        self.checked = time.time()
        return self.latest

    def available(self):
        return bool(self.latest and vtuple(self.latest["version"]) > vtuple(VERSION))

    def _run(self):
        time.sleep(20)
        while True:
            if self.repo():
                self.check()
            time.sleep(12 * 3600)

    def public(self):
        return {"current": VERSION, "latest": self.latest, "available": self.available(), "error": self.error,
                "repo": self.repo(), "canInstall": not getattr(sys, "frozen", False), "checked": self.checked}

    def install(self):
        """Source installs only. Downloads the release zip, checks it is PadDesk, backs up the current
        code, copies the new files over and returns; the caller restarts."""
        if getattr(sys, "frozen", False):
            raise RuntimeError("Con PadDesk.exe descarga la nueva versión desde la página / download it from the release page")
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


def restart_later(delay=1.5):
    def go():
        time.sleep(delay)
        os.execv(sys.executable, [sys.executable] + sys.argv)
    threading.Thread(target=go, daemon=True).start()
