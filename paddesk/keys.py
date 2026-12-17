"""Cross-platform keyboard shortcut parsing.

Shortcuts are written like ``ctrl+shift+m``, ``win+d`` or ``mod+c``:
  * ``mod``  = Ctrl on Windows/Linux, ⌘ Command on Mac (use it in packs meant for both)
  * ``cmd`` / ``command`` = ⌘ on Mac (Ctrl on Windows)
  * ``win``  = Windows key (⌘ on Mac)
  * ``alt`` / ``option`` / ``opt``
"""

MODIFIERS = {
    "ctrl": "ctrl", "control": "ctrl", "shift": "shift", "alt": "alt", "option": "alt", "opt": "alt",
    "win": "win", "super": "win", "cmd": "cmd", "command": "cmd", "mod": "mod",
}
NAMED = {
    "enter", "return", "esc", "escape", "tab", "space", "backspace", "delete", "del", "insert",
    "home", "end", "pageup", "pagedown", "left", "up", "right", "down", "printscreen", "capslock",
    "numlock", "scrolllock", "pause", "play_pause", "next", "prev", "stop", "vol_up", "vol_down", "mute",
    "num0", "num1", "num2", "num3", "num4", "num5", "num6", "num7", "num8", "num9",
    "num*", "num+", "num-", "num.", "num/",
}
ALIASES = {"return": "enter", "escape": "esc", "del": "delete"}
PUNCT = set(";=,-./`[\\]'")


def parse(combo):
    """Return (modifiers, key) with canonical names, or raise ValueError."""
    parts = str(combo).replace(" ", "").lower().split("+")
    keys, i = [], 0
    while i < len(parts):                      # "ctrl++" means the + key
        p = parts[i]
        if p == "" and i + 1 < len(parts) and parts[i + 1] == "":
            keys.append("num+")
            i += 2
            continue
        if p:
            keys.append(p)
        i += 1
    if not keys:
        raise ValueError("El atajo está vacío / empty shortcut")
    mods, main = [], []
    for k in keys:
        if k in MODIFIERS:
            mods.append(MODIFIERS[k])
        elif k in NAMED or k in ALIASES:
            main.append(ALIASES.get(k, k))
        elif len(k) == 1 and (k.isascii() and (k.isalnum() or k in PUNCT)):
            main.append(k)
        elif k.startswith("f") and k[1:].isdigit() and 1 <= int(k[1:]) <= 24:
            main.append(k)
        else:
            raise ValueError("Tecla desconocida / unknown key: '%s'" % k)
    if len(main) > 1:
        raise ValueError("Solo una tecla principal por atajo / only one main key per shortcut: %s" % combo)
    return mods, (main[0] if main else None)


def resolve_mods(mods, platform):
    """Map the abstract modifiers to the real ones for this platform."""
    out = []
    for m in mods:
        if platform == "mac":
            m = {"mod": "cmd", "win": "cmd"}.get(m, m)
        else:
            m = {"mod": "ctrl", "cmd": "ctrl"}.get(m, m)
        if m not in out:
            out.append(m)
    return out
