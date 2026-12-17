"""Macro recorder: do something once on the PC, get a button that repeats it.

Recording (started from the editor, on this PC only) listens to the keyboard and mouse with `pynput` after a
3-second countdown, until you press F9 (not recorded) or 2 minutes pass. Steps are compact:
  {"k": "down"|"up", "key": "ctrl"|"a"|…, "t": ms}
  {"m": "click", "b": "left"|"right"|"middle", "p": true|false, "x": px, "y": px, "t": ms}
  {"m": "scroll", "dx": n, "dy": n, "x": px, "y": px, "t": ms}
`t` is the pause before the step. Playback caps each pause at 2 s and runs at the chosen speed.
On a Mac, PadDesk needs Accessibility permission (System Settings → Privacy & Security → Accessibility).
"""
import threading
import time

STOP_KEY = "f9"
MAX_SECONDS = 120
MAX_STEPS = 3000
COUNTDOWN = 3


def _key_name(key):
    try:
        from pynput.keyboard import Key
        if isinstance(key, Key):
            n = key.name
            return {"ctrl_l": "ctrl", "ctrl_r": "ctrl", "shift_l": "shift", "shift_r": "shift", "shift": "shift",
                    "alt_l": "alt", "alt_r": "alt", "alt_gr": "alt_gr", "cmd_l": "cmd", "cmd_r": "cmd"}.get(n, n)
    except Exception:
        pass
    ch = getattr(key, "char", None)
    if ch:
        return ch
    vk = getattr(key, "vk", None)
    return "vk%d" % vk if vk is not None else str(key)


class Recorder:
    def __init__(self):
        self.state, self.steps, self.error, self.left = "idle", [], None, 0
        self._last = 0.0
        self._ls = []
        self._lock = threading.Lock()

    def status(self):
        return {"state": self.state, "steps": len(self.steps), "left": self.left, "error": self.error,
                "macro": self.steps if self.state == "done" else None, "summary": summary(self.steps) if self.state == "done" else ""}

    def start(self):
        if self.state in ("countdown", "recording"):
            return self.status()
        self.state, self.steps, self.error = "countdown", [], None
        threading.Thread(target=self._run, daemon=True, name="macro-rec").start()
        return self.status()

    def stop(self):
        if self.state == "recording":
            self._finish()
        elif self.state == "countdown":
            self.state = "idle"
        return self.status()

    def _run(self):
        for i in range(COUNTDOWN, 0, -1):
            if self.state != "countdown":
                return
            self.left = i
            time.sleep(1)
        self.left = 0
        try:
            self._listen()
        except Exception as e:
            self.state, self.error = "error", "No pude escuchar el teclado/mouse (%s). En Mac da permiso de Accesibilidad. / %s" % (e, e)
            return
        end = time.time() + MAX_SECONDS
        while self.state == "recording" and time.time() < end:
            time.sleep(0.1)
        if self.state == "recording":
            self._finish()

    def _listen(self):
        from pynput import keyboard, mouse
        self._last = time.time()
        self.state = "recording"
        self._ls = [keyboard.Listener(on_press=lambda k: self._key(k, "down"), on_release=lambda k: self._key(k, "up")),
                    mouse.Listener(on_click=self._click, on_scroll=self._scroll)]
        for li in self._ls:
            li.start()

    def _dt(self):
        now = time.time()
        dt, self._last = int((now - self._last) * 1000), now
        return dt

    def _add(self, step):
        with self._lock:
            if self.state != "recording":
                return
            step["t"] = self._dt()
            self.steps.append(step)
            if len(self.steps) >= MAX_STEPS:
                self.state = "stopping"
                threading.Thread(target=self._finish, daemon=True).start()

    def _key(self, key, kind):
        name = _key_name(key)
        if name == STOP_KEY:
            if kind == "up" and self.state == "recording":
                threading.Thread(target=self._finish, daemon=True).start()
            return
        self._add({"k": kind, "key": name})

    def _click(self, x, y, button, pressed):
        self._add({"m": "click", "b": getattr(button, "name", "left"), "p": bool(pressed), "x": int(x), "y": int(y)})

    def _scroll(self, x, y, dx, dy):
        self._add({"m": "scroll", "dx": int(dx), "dy": int(dy), "x": int(x), "y": int(y)})

    def _finish(self):
        for li in self._ls:
            try:
                li.stop()
            except Exception:
                pass
        self._ls = []
        with self._lock:
            self.steps = tidy(self.steps)
            self.state = "done"


def tidy(steps):
    """Drop key-ups with no key-down (e.g. the Enter that started recording) and a trailing click on the editor."""
    out, down = [], set()
    for s in steps:
        if s.get("k") == "down":
            down.add(s["key"])
        elif s.get("k") == "up":
            if s["key"] not in down:
                continue
            down.discard(s["key"])
        out.append(s)
    return out


def summary(steps, limit=12):
    """Readable description, e.g. 'Ctrl+C · click (500, 300) · types "hola"'."""
    parts, typed, mods = [], "", []

    def flush():
        nonlocal typed
        if typed:
            parts.append('"%s"' % typed)
            typed = ""
    for s in steps:
        if s.get("k") == "down":
            k = s["key"]
            if k in ("ctrl", "shift", "alt", "cmd", "alt_gr"):
                if k not in mods:
                    mods.append(k)
            elif mods and mods != ["shift"]:
                flush()
                parts.append("+".join([m.capitalize() for m in mods] + [k.upper() if len(k) == 1 else k]))
            elif len(k) == 1:
                typed += k
            else:
                flush()
                parts.append(k)
        elif s.get("k") == "up" and s["key"] in mods:
            mods.remove(s["key"])
        elif s.get("m") == "click" and s.get("p"):
            flush()
            parts.append("%s (%d, %d)" % ("clic" if s.get("b") == "left" else "clic " + s.get("b", ""), s["x"], s["y"]))
        elif s.get("m") == "scroll":
            flush()
            parts.append("scroll")
    flush()
    more = len(parts) - limit
    return " · ".join(parts[:limit]) + (" · +%d" % more if more > 0 else "")


def _pkey(name):
    from pynput.keyboard import Key, KeyCode
    if len(name) == 1:
        return KeyCode.from_char(name)
    if name.startswith("vk") and name[2:].isdigit():
        return KeyCode.from_vk(int(name[2:]))
    return getattr(Key, name)


def play(action, kb=None, ms=None, sleep=time.sleep, key=None, button=None):
    """Run a recorded macro. kb/ms/key/button: pynput controllers and factories (injectable for tests)."""
    if kb is None or ms is None:
        from pynput import keyboard, mouse
        kb, ms = kb or keyboard.Controller(), ms or mouse.Controller()
    if key is None:
        key = _pkey
    if button is None:
        from pynput.mouse import Button

        def button(n):
            return getattr(Button, n, Button.left)
    speed = max(0.25, min(4.0, float(action.get("speed", 1) or 1)))
    held = []
    try:
        for s in action.get("steps") or []:
            wait = min(2000, max(0, int(s.get("t", 0)))) / 1000.0 / speed
            if wait:
                sleep(wait)
            if "k" in s:
                k = key(s["key"])
                if s["k"] == "down":
                    kb.press(k)
                    held.append(k)
                else:
                    kb.release(k)
                    if k in held:
                        held.remove(k)
            elif s.get("m") == "click":
                ms.position = (s["x"], s["y"])
                b = button(s.get("b", "left"))
                (ms.press if s.get("p") else ms.release)(b)
            elif s.get("m") == "scroll":
                ms.position = (s["x"], s["y"])
                ms.scroll(s.get("dx", 0), s.get("dy", 0))
    finally:
        for k in held:                     # never leave Ctrl/Shift stuck down
            try:
                kb.release(k)
            except Exception:
                pass
    return True


def check(a):
    steps = a.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("La macro está vacía / macro is empty")
    if len(steps) > MAX_STEPS:
        raise ValueError("Macro demasiado larga / macro too long")
    for s in steps:
        if not isinstance(s, dict) or not (s.get("k") in ("down", "up") and isinstance(s.get("key"), str)
                                           or s.get("m") in ("click", "scroll") and isinstance(s.get("x"), int) and isinstance(s.get("y"), int)):
            raise ValueError("Paso de macro no válido / invalid macro step")


class FakeRecorder(Recorder):
    """Demo: 'records' a short sample after the countdown."""

    def _listen(self):
        self.state = "recording"

        def fake():
            time.sleep(1.5)
            for st in ({"k": "down", "key": "ctrl"}, {"k": "down", "key": "c"}, {"k": "up", "key": "c"}, {"k": "up", "key": "ctrl"},
                       {"m": "click", "b": "left", "p": True, "x": 640, "y": 360}, {"m": "click", "b": "left", "p": False, "x": 640, "y": 360},
                       {"k": "down", "key": "h"}, {"k": "up", "key": "h"}, {"k": "down", "key": "i"}, {"k": "up", "key": "i"}):
                st["t"] = 120
                self.steps.append(st)
            self._finish()
        threading.Thread(target=fake, daemon=True).start()
