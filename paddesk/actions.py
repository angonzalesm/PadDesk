"""Actions executed by buttons. Windows and Mac implementations behind one entry point."""
import json
import os
import subprocess
import time
import urllib.request
import webbrowser

from . import keys as K
from .paths import IS_MAC, IS_WIN, PLATFORM

AUDIO = None      # set by app.py
DESKTOP = None    # set by app.py (paddesk.desktop.Desktop)
PLUGINS = None    # set by app.py (paddesk.plugins.Plugins)
APP = None        # set by app.py: live activities, routines, On Air, AI

# ------------------------------------------------------------------ Windows keys
VK = {
    "ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B,
    "enter": 0x0D, "esc": 0x1B, "tab": 0x09, "space": 0x20, "backspace": 0x08, "delete": 0x2E, "insert": 0x2D,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26, "right": 0x27,
    "down": 0x28, "printscreen": 0x2C, "capslock": 0x14, "numlock": 0x90, "scrolllock": 0x91, "pause": 0x13,
    "play_pause": 0xB3, "next": 0xB0, "prev": 0xB1, "stop": 0xB2, "vol_up": 0xAF, "vol_down": 0xAE, "mute": 0xAD,
    ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF, "`": 0xC0, "[": 0xDB, "\\": 0xDC,
    "]": 0xDD, "'": 0xDE, "num*": 0x6A, "num+": 0x6B, "num-": 0x6D, "num.": 0x6E, "num/": 0x6F,
}
VK.update({"num%d" % i: 0x60 + i for i in range(10)})
EXTENDED = {0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28, 0x5B, 0x6F,
            0xB3, 0xB0, 0xB1, 0xB2, 0xAF, 0xAE, 0xAD}


def _vk(k):
    if k in VK:
        return VK[k]
    if len(k) == 1 and k.isalnum():
        return ord(k.upper())
    if k.startswith("f"):
        return 0x6F + int(k[1:])
    raise ValueError("unknown key " + k)


def parse_combo(combo):
    """Validate a shortcut and return Windows virtual-key codes (kept for tests/back-compat)."""
    mods, key = K.parse(combo)
    codes = [_vk(m) for m in K.resolve_mods(mods, "windows")]
    if key:
        codes.append(_vk(key))
    return codes


def _not_supported(what):
    raise RuntimeError("%s: no disponible en %s / not available on %s" % (what, PLATFORM, PLATFORM))


def _win_keys(combo, repeat):
    import ctypes
    user32 = ctypes.windll.user32
    codes = parse_combo(combo)
    for _ in range(max(1, min(int(repeat or 1), 50))):
        for c in codes:
            user32.keybd_event(c, 0, 1 if c in EXTENDED else 0, 0)
        time.sleep(0.03)
        for c in reversed(codes):
            user32.keybd_event(c, 0, (1 if c in EXTENDED else 0) | 2, 0)
        time.sleep(0.025)


def _win_type(text):
    """Type Unicode text (accents, ñ, emoji) into the active window."""
    import ctypes
    from ctypes import wintypes
    ULONG_PTR = ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    send = ctypes.windll.user32.SendInput

    def key(vk=0, scan=0, flags=0):
        inp = INPUT(type=1)
        inp.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
        return inp

    for i, line in enumerate(str(text).replace("\r\n", "\n").split("\n")):
        if i:
            send(2, (INPUT * 2)(key(0x0D), key(0x0D, flags=2)), ctypes.sizeof(INPUT))
        raw = line.encode("utf-16-le")
        for u in [int.from_bytes(raw[j:j + 2], "little") for j in range(0, len(raw), 2)]:
            send(2, (INPUT * 2)(key(scan=u, flags=4), key(scan=u, flags=6)), ctypes.sizeof(INPUT))
            time.sleep(0.004)


# ------------------------------------------------------------------ public helpers
def send_keys(combo, repeat=1):
    if IS_WIN:
        return _win_keys(combo, repeat)
    if IS_MAC:
        from . import platform_mac
        return platform_mac.send_keys(combo, repeat)
    _not_supported("Atajos / shortcuts")


def type_text(text):
    if IS_WIN:
        return _win_type(text)
    if IS_MAC:
        from . import platform_mac
        return platform_mac.type_text(text)
    _not_supported("Escribir texto / type text")


def paste_text(text):
    """Put text on the clipboard and paste it (fast and reliable for long text)."""
    if DESKTOP is None:
        _not_supported("Pegar / paste")
    DESKTOP.set_clipboard(text)
    time.sleep(0.08)
    send_keys("mod+v")


def media_key(key, repeat=1):
    if IS_MAC:
        from . import platform_mac
        return platform_mac.media(key, repeat)
    return send_keys(key, repeat)


def open_target(target):
    target = str(target).strip()
    if IS_WIN:
        os.startfile(target)                    # apps, files, websites, URIs (spotify:, msteams:)
    elif IS_MAC:
        if os.path.isabs(target) or "://" in target or target.endswith(":"):
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["open", "-a", target])       # app name, e.g. "Calculator"
    elif target.startswith(("http://", "https://")):
        webbrowser.open(target)
    else:
        subprocess.Popen(["xdg-open", target])


def lock_pc():
    if IS_WIN:
        import ctypes
        ctypes.windll.user32.LockWorkStation()
    elif IS_MAC:
        from . import platform_mac
        platform_mac.lock()
    else:
        _not_supported("Bloquear / lock")


def http_request(a):
    """Webhook / Power Automate / Home Assistant call."""
    method = (a.get("method") or "POST").upper()
    body = a.get("body")
    data = None
    headers = {"User-Agent": "PadDesk"}
    if body not in (None, ""):
        if isinstance(body, (dict, list)):
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        else:
            data = str(body).encode("utf-8")
            s = str(body).strip()
            headers["Content-Type"] = "application/json" if s[:1] in "{[" else "text/plain; charset=utf-8"
    for k, v in (a.get("headers") or {}).items():
        headers[str(k)] = str(v)
    req = urllib.request.Request(a["url"], data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=float(a.get("timeout", 15))) as r:
        return r.status


def _desk(what):
    if DESKTOP is None:
        _not_supported(what)
    return DESKTOP


def run_action(a):
    t = (a or {}).get("type")
    if t == "keys":
        send_keys(a["keys"], a.get("repeat", 1))
    elif t == "media":
        media_key(a["key"], a.get("repeat", 1))
    elif t == "open":
        open_target(a["target"])
    elif t == "text":
        if a.get("paste"):
            paste_text(a["text"])
        else:
            type_text(a["text"])
    elif t == "cmd":
        flags = 0x08000000 if (IS_WIN and a.get("hidden")) else 0
        subprocess.Popen(a["command"], shell=True, cwd=a.get("cwd") or None, creationflags=flags)
    elif t == "lock":
        lock_pc()
    elif t == "wait":
        time.sleep(min(max(float(a.get("ms", 300)), 0), 10000) / 1000.0)
    elif t == "sequence":
        for step in a.get("steps", []):
            run_action(step)
    elif t == "mic_toggle":
        if AUDIO is None:
            _not_supported("Audio")
        return AUDIO.toggle_mic()
    elif t == "mute_toggle":
        if AUDIO is None:
            _not_supported("Audio")
        return AUDIO.toggle_output()
    elif t == "http":
        return http_request(a)
    elif t == "focus":
        return _desk("Ventanas / windows").focus_app(a["app"])
    elif t == "output_next":
        if AUDIO is None:
            _not_supported("Audio")
        return AUDIO.next_output(a.get("devices") or [])
    elif t == "dnd_toggle":
        return _desk("No molestar / DND").toggle_dnd()
    elif t == "brightness":
        return _desk("Brillo / brightness").change_brightness(a.get("value"), a.get("delta"))
    elif t == "shortcut":
        if not IS_MAC:
            _not_supported("Atajos de Apple / Apple Shortcuts")
        from . import platform_mac
        return platform_mac.run_shortcut(a["name"], a.get("input"))
    elif t == "plugin":
        if PLUGINS is None:
            _not_supported("Plugins")
        return PLUGINS.run(a.get("plugin"), a.get("action"), a.get("params") or {})
    elif t == "ai":
        if APP is None:
            _not_supported("IA / AI")
        from . import pro
        pro.require("ai")
        return pro.module().ai.run_async(APP, a)
    elif t == "macro":
        if getattr(APP, "demo", False):
            return True
        from . import macros
        return macros.play(a)
    elif t == "home":
        if APP is None or getattr(APP, "home", None) is None:
            _not_supported("Home Assistant")
        return APP.home.toggle(a["entity"], a.get("service") or None, trusted=True)
    elif t == "sendwin":
        if APP is None:
            _not_supported("Pantalla extendida / extended screen")
        from . import pro
        pro.require("sendwin")
        if getattr(APP, "demo", False) or pro.feature_module() is None:
            return True
        return pro.feature_module().sendwin.send(APP, back=bool(a.get("back")))
    elif t == "routine":
        if APP is None:
            _not_supported("Rutinas / routines")
        return APP.routines.run(a["routine"], "button")
    elif t == "page":
        if APP is None:
            _not_supported("Páginas / pages")
        APP.live.goto_page(a["page"])
        return None
    elif t == "onair_toggle":
        if APP is None:
            _not_supported("En el aire / On Air")
        APP.onair.set_manual(None if APP.onair.manual is not None else not APP.onair.active)
        return APP.onair.active
    elif t == "folder":
        return None
    else:
        raise ValueError("Acción desconocida / unknown action: %r" % t)
