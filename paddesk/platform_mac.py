"""macOS support through AppleScript and built-in command-line tools (no extra dependencies).

macOS will ask once for permissions:
  * Accessibility (System Settings → Privacy & Security → Accessibility) for shortcuts and typing.
  * Automation for System Events, Music, Spotify, Calendar and Reminders.
"""
import os
import re
import shutil
import subprocess
import threading
import time

from . import keys as K
from .log import log

KEY_CODES = {
    "enter": 36, "tab": 48, "space": 49, "backspace": 51, "esc": 53, "delete": 117, "home": 115, "end": 119,
    "pageup": 116, "pagedown": 121, "left": 123, "right": 124, "down": 125, "up": 126,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101,
    "f10": 109, "f11": 103, "f12": 111, "f13": 105, "f14": 107, "f15": 113, "f16": 106, "f17": 64,
    "f18": 79, "f19": 80, "f20": 90, "num0": 82, "num1": 83, "num2": 84, "num3": 85, "num4": 86, "num5": 87,
    "num6": 88, "num7": 89, "num8": 91, "num9": 92, "num*": 67, "num+": 69, "num-": 78, "num.": 65, "num/": 75,
}
MOD_AS = {"cmd": "command down", "ctrl": "control down", "alt": "option down", "shift": "shift down"}
PLAYERS = ("Spotify", "Music")


def osa(script, timeout=8):
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("AppleScript: " + (r.stderr.strip() or "error"))
    return r.stdout.strip()


def _q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _running(app):
    return subprocess.run(["pgrep", "-x", app], capture_output=True).returncode == 0


# ------------------------------------------------------------------ keyboard
def send_keys(combo, repeat=1):
    mods, key = K.parse(combo)
    using = ", ".join(MOD_AS[m] for m in K.resolve_mods(mods, "mac") if m in MOD_AS)
    if key in ("play_pause", "next", "prev", "stop", "vol_up", "vol_down", "mute"):
        return media(key, repeat)
    if key is None:
        raise ValueError("Falta la tecla principal / missing main key")
    stroke = ("key code %d" % KEY_CODES[key]) if key in KEY_CODES else ("keystroke " + _q(key))
    stroke += (" using {%s}" % using) if using else ""
    n = max(1, min(int(repeat or 1), 50))
    osa('tell application "System Events"\nrepeat %d times\n%s\ndelay 0.03\nend repeat\nend tell' % (n, stroke))


def type_text(text):
    """Paste through the clipboard (handles accents and emoji), then restore the previous clipboard."""
    old = subprocess.run(["pbpaste"], capture_output=True).stdout
    subprocess.run(["pbcopy"], input=str(text).encode("utf-8"))
    osa('tell application "System Events" to keystroke "v" using {command down}')
    threading.Timer(0.8, lambda: subprocess.run(["pbcopy"], input=old)).start()


def lock():
    osa('tell application "System Events" to keystroke "q" using {control down, command down}')


# ------------------------------------------------------------------ media & volume
def _player():
    """The player that is playing, otherwise the first one open."""
    running = [p for p in PLAYERS if _running(p)]
    for p in running:
        try:
            if osa('tell application "%s" to player state as string' % p) == "playing":
                return p
        except Exception:
            pass
    return running[0] if running else None


def media(key, repeat=1):
    if key in ("vol_up", "vol_down"):
        step = 6 * max(1, int(repeat or 1)) * (1 if key == "vol_up" else -1)
        return osa("set volume output volume ((output volume of (get volume settings)) + %d)" % step)
    if key == "mute":
        return osa("set volume output muted (not (output muted of (get volume settings)))")
    p = _player()
    if not p:
        raise RuntimeError("Abre Música o Spotify / open Music or Spotify")
    cmd = {"play_pause": "playpause", "next": "next track", "prev": "previous track", "stop": "pause"}[key]
    osa('tell application "%s" to %s' % (p, cmd))


def now_playing():
    """Returns dict or None. Artwork: Spotify gives a URL; Music writes the image to a temp file."""
    for p in PLAYERS:
        if not _running(p):
            continue
        art = ' & "|" & (artwork url of current track)' if p == "Spotify" else ' & "|"'
        dur = "(duration of current track) / 1000" if p == "Spotify" else "duration of current track"
        script = ('tell application "%s"\nif player state is stopped then return ""\n'
                  'return (player state as string) & "|" & (name of current track) & "|" & (artist of current track)'
                  ' & "|" & (album of current track) & "|" & (%s) & "|" & (player position)%s\nend tell') % (p, dur, art)
        try:
            out = osa(script)
        except Exception as e:
            log.info("[music] %s: %s", p, e)
            continue
        if not out:
            continue
        f = out.split("|")
        num = lambda s: float(s.replace(",", ".")) if s else 0.0   # noqa: E731  (locale decimal comma)
        return {"app": "Apple Music" if p == "Music" else p, "playing": f[0] == "playing", "paused": f[0] == "paused",
                "title": f[1], "artist": f[2], "album": f[3], "dur": round(num(f[4]), 1), "pos": round(num(f[5]), 1),
                "artUrl": f[6] if len(f) > 6 and f[6].startswith("http") else None, "player": p}
    return None


def music_artwork_file():
    path = "/tmp/paddesk_art.jpg"
    osa('tell application "Music"\nset a to raw data of artwork 1 of current track\nend tell\n'
        'set f to open for access (POSIX file "%s") with write permission\nset eof f to 0\nwrite a to f\nclose access f' % path)
    return path


def volume_settings():
    out = osa("get volume settings")
    d = dict(re.findall(r"(\w[\w ]*?):(\S+?)(?:,|$)", out))
    v = lambda k: (None if d.get(k, "missing value") == "missing value" else d[k])  # noqa: E731
    return {"output": int(v("output volume") or 0), "input": int(v("input volume") or 0),
            "muted": v("output muted") == "true"}


class MacAudio:
    """Output volume/mute, microphone (input volume) and output device switching (needs SwitchAudioSource)."""
    available, reason = True, ""

    def __init__(self):
        self.state = None
        self._mic_restore = 75
        self.sas = shutil.which("SwitchAudioSource")
        threading.Thread(target=self._run, daemon=True, name="mac-audio").start()

    def _run(self):
        while True:
            try:
                v = volume_settings()
                st = {"master": v["output"] / 100.0, "masterMuted": v["muted"], "mic": v["input"] / 100.0,
                      "micMuted": v["input"] == 0, "apps": []}
                if v["input"] > 0:
                    self._mic_restore = v["input"]
                st["outputs"] = self._outputs()
                self.state = st
            except Exception as e:
                log.info("[audio] %s", e)
                self.state = None
            time.sleep(1.5)

    def _outputs(self):
        if not self.sas:
            return []
        names = subprocess.run([self.sas, "-a", "-t", "output"], capture_output=True, text=True).stdout.splitlines()
        cur = subprocess.run([self.sas, "-c", "-t", "output"], capture_output=True, text=True).stdout.strip()
        return [{"id": n, "name": n, "default": n == cur} for n in names if n.strip()]

    def toggle_mic(self):
        v = volume_settings()
        if v["input"] == 0:
            osa("set volume input volume %d" % self._mic_restore)
            return False
        self._mic_restore = v["input"]
        osa("set volume input volume 0")
        return True

    def toggle_output(self):
        osa("set volume output muted (not (output muted of (get volume settings)))")
        return volume_settings()["muted"]

    def set_volume(self, target, value):
        value = max(0.0, min(1.0, float(value)))
        if target == "master":
            osa("set volume output volume %d" % round(value * 100))
        elif target == "mic":
            osa("set volume input volume %d" % round(value * 100))
        else:
            raise RuntimeError("En Mac no hay volumen por app / no per-app volume on Mac")
        return value

    def set_mute(self, target, muted):
        if target == "master":
            cur = volume_settings()["muted"]
            new = (not cur) if muted is None else bool(muted)
            osa("set volume output muted %s" % ("true" if new else "false"))
            return new
        if target == "mic":
            cur = volume_settings()["input"] == 0
            if (muted is None) or (bool(muted) != cur):
                return self.toggle_mic()
            return cur
        raise RuntimeError("En Mac no hay volumen por app / no per-app volume on Mac")

    def set_output(self, dev_id):
        if not self.sas:
            raise RuntimeError("Instala SwitchAudioSource: brew install switchaudio-osx")
        subprocess.run([self.sas, "-s", dev_id, "-t", "output"], check=True, capture_output=True)
        return dev_id

    def next_output(self, only=None):
        outs = [o for o in self._outputs() if not only or o["name"] in only]
        if not outs:
            raise RuntimeError("Sin salidas de audio / no audio outputs")
        i = next((k for k, o in enumerate(outs) if o["default"]), -1)
        return self.set_output(outs[(i + 1) % len(outs)]["id"])


# ------------------------------------------------------------------ apps & windows
def front_app():
    return osa('tell application "System Events" to get name of first application process whose frontmost is true')


def app_list():
    out = osa('tell application "System Events" to get name of every application process whose background only is false')
    return [a.strip() for a in out.split(",") if a.strip()]


def activate(app):
    osa('tell application %s to activate' % _q(app))


# ------------------------------------------------------------------ Apple apps
def run_shortcut(name, text_input=None):
    if not shutil.which("shortcuts"):
        raise RuntimeError("La app Atajos requiere macOS 12 o superior / Shortcuts needs macOS 12+")
    cmd = ["shortcuts", "run", str(name)]
    if text_input:
        r = subprocess.run(cmd + ["--input-path", "-"], input=str(text_input).encode("utf-8"), capture_output=True, timeout=60)
    else:
        r = subprocess.run(cmd, capture_output=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError("Atajo / Shortcut: " + (r.stderr.decode("utf-8", "replace").strip() or "error"))
    return True


def list_shortcuts():
    if not shutil.which("shortcuts"):
        return []
    return [s for s in subprocess.run(["shortcuts", "list"], capture_output=True, text=True).stdout.splitlines() if s]


def calendar_events(days):
    """Events from the macOS Calendar app (iCloud, Google, Exchange accounts added to the Mac).
    Note: AppleScript does not expand recurring events; for those prefer an ICS link."""
    script = '''set now to current date
set d0 to now - (time of now)
set d1 to d0 + (%d * days)
set out to ""
tell application "Calendar"
  repeat with c in calendars
    try
      set evs to (every event of c whose start date < d1 and end date > d0)
      repeat with e in evs
        set loc to ""
        try
          set loc to (location of e) as string
        end try
        if loc is "missing value" then set loc to ""
        set u to ""
        try
          set u to (url of e) as string
        end try
        set out to out & (summary of e) & tab & ((start date of e) - now) & tab & ((end date of e) - now) & tab & (allday event of e) & tab & loc & tab & u & linefeed
      end repeat
    end try
  end repeat
end tell
return out''' % days
    out = osa(script, timeout=60)
    now = time.time()
    events = []
    for line in out.splitlines():
        f = line.split("\t")
        if len(f) < 4:
            continue
        events.append({"title": f[0], "start_ts": now + float(f[1]), "end_ts": now + float(f[2]),
                       "allDay": f[3] == "true", "location": f[4] if len(f) > 4 else "",
                       "link": f[5] if len(f) > 5 and f[5].startswith("http") else None})
    return events


def reminders(limit=12):
    script = '''set now to current date
set out to ""
tell application "Reminders"
  set rs to (reminders whose completed is false)
  repeat with r in rs
    set dd to ""
    try
      set dd to ((due date of r) - now) as string
    end try
    set out to out & (id of r) & tab & (name of r) & tab & dd & tab & (name of container of r) & linefeed
  end repeat
end tell
return out'''
    out = osa(script, timeout=60)
    now = time.time()
    items = []
    for line in out.splitlines():
        f = line.split("\t")
        if len(f) < 2:
            continue
        due = None
        if len(f) > 2 and f[2] not in ("", "missing value"):
            try:
                due = int(now + float(f[2].replace(",", ".")))
            except ValueError:
                due = None
        items.append({"id": f[0], "title": f[1], "due": due, "list": f[3] if len(f) > 3 else ""})
    items.sort(key=lambda r: (r["due"] is None, r["due"] or 0))
    return items[:limit]


def complete_reminder(rid):
    osa('tell application "Reminders" to set completed of (first reminder whose id is %s) to true' % _q(rid), timeout=30)


# ------------------------------------------------------------------ login item
PLIST = os.path.expanduser("~/Library/LaunchAgents/com.paddesk.agent.plist")


def autostart_set(on, command):
    if on:
        os.makedirs(os.path.dirname(PLIST), exist_ok=True)
        args = "".join("<string>%s</string>" % a for a in command)
        with open(PLIST, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                    '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>'
                    '<key>Label</key><string>com.paddesk.agent</string>'
                    '<key>ProgramArguments</key><array>%s</array>'
                    '<key>RunAtLoad</key><true/></dict></plist>\n' % args)
    elif os.path.exists(PLIST):
        os.remove(PLIST)
    return os.path.exists(PLIST)


def autostart_on():
    return os.path.exists(PLIST)
