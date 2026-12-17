"""Files between the tablet and the PC.

* Tablet → PC: photos and files are saved in one folder (default: Downloads/PadDesk). Names are cleaned, never
  overwrite anything, and nothing can be written outside that folder.
* PC → tablet: whatever you drop in "<folder>/Para la tablet" can be opened or saved from the tablet.
Off by default; turned on in the editor.
"""
import os
import re
import time

OUTBOX = "Para la tablet"
CHUNK = 256 * 1024


def default_folder():
    home = os.path.expanduser("~")
    dl = os.path.join(home, "Downloads")
    return os.path.join(dl if os.path.isdir(dl) else home, "PadDesk")


def folder(cfg):
    f = (cfg.get().get("transfer") or {}).get("folder") or default_folder()
    os.makedirs(os.path.join(f, OUTBOX), exist_ok=True)
    return f


def clean_name(name):
    name = os.path.basename(str(name or "").replace("\\", "/"))
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    if not name or name.upper().split(".")[0] in ("CON", "PRN", "AUX", "NUL", "COM1", "LPT1"):
        name = time.strftime("archivo-%Y%m%d-%H%M%S")
    base, ext = os.path.splitext(name)
    return base[:100] + ext[:12]


def unique_path(dirpath, name):
    base, ext = os.path.splitext(name)
    p, n = os.path.join(dirpath, name), 2
    while os.path.exists(p):
        p = os.path.join(dirpath, "%s (%d)%s" % (base, n, ext))
        n += 1
    return p


def receive(cfg, name, length, rfile):
    """Stream an upload to disk. Returns the saved file name."""
    t = cfg.get().get("transfer") or {}
    limit = int(t.get("maxMB", 500)) * 1024 * 1024
    if length <= 0:
        raise ValueError("Archivo vacío / empty file")
    if length > limit:
        raise ValueError("Archivo muy grande (máx. %d MB) / file too large" % (limit // 1048576))
    d = folder(cfg)
    path = unique_path(d, clean_name(name))
    tmp = path + ".part"
    left = length
    try:
        with open(tmp, "wb") as f:
            while left > 0:
                chunk = rfile.read(min(CHUNK, left))
                if not chunk:
                    raise IOError("La subida se cortó / upload interrupted")
                f.write(chunk)
                left -= len(chunk)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return os.path.basename(path)


def outbox(cfg):
    d = os.path.join(folder(cfg), OUTBOX)
    out = []
    for n in os.listdir(d):
        p = os.path.join(d, n)
        if os.path.isfile(p) and not n.startswith("."):
            st = os.stat(p)
            out.append({"name": n, "size": st.st_size, "mtime": int(st.st_mtime)})
    out.sort(key=lambda x: -x["mtime"])
    return out[:60]


def outbox_path(cfg, name):
    """Absolute path of a file in the outbox, only if it is listed there (no path tricks)."""
    d = os.path.join(folder(cfg), OUTBOX)
    if name in os.listdir(d) and os.path.isfile(os.path.join(d, name)):
        return os.path.join(d, name)
    return None
