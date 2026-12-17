"""Day-to-day desktop features (Windows and Mac): active app, open windows, clipboard,
screen preview, monitor brightness and Do Not Disturb."""
import base64
import io
import shutil
import subprocess
import threading
import time

import psutil

from .log import log
from .paths import IS_MAC, IS_WIN

APP_NAMES = {"ms-teams": "Teams", "teams": "Teams", "msedge": "Edge", "chrome": "Chrome", "firefox": "Firefox",
             "excel": "Excel", "winword": "Word", "powerpnt": "PowerPoint", "outlook": "Outlook", "olk": "Outlook",
             "pbidesktop": "Power BI", "code": "VS Code", "explorer": "Explorador", "spotify": "Spotify",
             "notepad": "Notepad", "slack": "Slack", "discord": "Discord", "zoom": "Zoom", "obs64": "OBS"}
SKIP_PROCS = {"textinputhost", "applicationframehost", "searchhost", "shellexperiencehost", "startmenuexperiencehost",
              "systemsettings", "lockapp", "paddesk", "python", "pythonw"}


def pretty(proc):
    n = proc[:-4] if proc.lower().endswith(".exe") else proc
    return APP_NAMES.get(n.lower(), n[:1].upper() + n[1:])


# ------------------------------------------------------------------ Windows helpers
def _win_windows():
    """Visible top-level windows: [(hwnd, process, title)]."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):        # GW_OWNER
            return True
        ex = user32.GetWindowLongW(hwnd, -20)                                    # GWL_EXSTYLE
        if ex & 0x80:                                                            # WS_EX_TOOLWINDOW
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        try:
            proc = psutil.Process(pid.value).name()
        except Exception:
            return True
        if proc.lower().replace(".exe", "") in SKIP_PROCS:
            return True
        out.append((hwnd, proc, buf.value))
        return True

    user32.EnumWindows(cb, 0)
    return out


def _win_foreground():
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        return psutil.Process(pid.value).name()
    except Exception:
        return ""


def _win_focus(hwnd):
    import ctypes
    user32 = ctypes.windll.user32
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)                                              # SW_RESTORE
    user32.keybd_event(0x12, 0, 0, 0)                                           # Alt tap: lets us take focus
    user32.keybd_event(0x12, 0, 2, 0)
    user32.SetForegroundWindow(hwnd)


DND_KEY = r"Software\Microsoft\Windows\CurrentVersion\Notifications\Settings"
DND_VAL = "NOC_GLOBAL_SETTING_TOASTS_ENABLED"


class Desktop:
    def __init__(self, cfg):
        self.cfg = cfg
        self.active_app = ""          # process name (Windows) / app name (Mac)
        self.active_pretty = ""
        self.recent_apps = []         # for the editor's "apps for this page" suggestions
        self.clip_text = ""
        self.clip_history = []
        self.clip_rev = 0
        self.windows = []
        self.shot = None              # data URI of the latest screen preview
        self.shot_rev = 0
        self.brightness = None
        self.dnd = None
        self._sbc = None
        try:
            import pyperclip
            self._clip = pyperclip
        except Exception:
            self._clip = None
        threading.Thread(target=self._run, daemon=True, name="desktop").start()

    # ---------------------------------------------------------- polling
    def _wanted(self, wtype):
        return bool(self.cfg.widget(wtype).get("on"))

    def _run(self):
        tick = 0
        while True:
            tick += 1
            try:
                self._poll_active()
            except Exception as e:
                log.debug("[desktop] active app: %s", e)
            if self._wanted("clipboard") and self._clip:
                try:
                    self._poll_clipboard()
                except Exception as e:
                    log.debug("[desktop] clipboard: %s", e)
            if self._wanted("windows") and tick % 2 == 0:
                try:
                    self.windows = self.list_windows()
                except Exception as e:
                    log.debug("[desktop] windows: %s", e)
            if self._wanted("control") and tick % 5 == 1:
                self.brightness = self.get_brightness()
                self.dnd = self.get_dnd()
            if self._wanted("screen"):
                every = max(2, int(self.cfg.widget("screen").get("every", 5)))
                if tick % every == 0:
                    try:
                        self._grab()
                    except Exception as e:
                        log.info("[desktop] screen: %s", e)
            time.sleep(1)

    def _poll_active(self):
        if IS_WIN:
            name = _win_foreground()
        elif IS_MAC:
            from . import platform_mac
            name = platform_mac.front_app()
        else:
            return
        if name and name != self.active_app:
            self.active_app = name
            self.active_pretty = pretty(name)
            key = name.lower().replace(".exe", "")
            if key not in SKIP_PROCS:
                self.recent_apps = ([key] + [a for a in self.recent_apps if a != key])[:15]

    def _poll_clipboard(self):
        txt = self._clip.paste() or ""
        if txt and txt != self.clip_text:
            self.clip_text = txt
            self.clip_history = ([txt] + [h for h in self.clip_history if h != txt])[:8]
            self.clip_rev += 1

    def _grab(self):
        from PIL import ImageGrab
        im = ImageGrab.grab(all_screens=bool(self.cfg.widget("screen").get("allScreens"))) if IS_WIN else ImageGrab.grab()
        im = im.convert("RGB")
        im.thumbnail((900, 900))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=62)
        self.shot = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        self.shot_rev += 1

    # ---------------------------------------------------------- windows / apps
    def list_windows(self):
        if IS_WIN:
            seen, out = set(), []
            for hwnd, proc, title in _win_windows():
                out.append({"id": str(hwnd), "app": pretty(proc), "proc": proc.lower().replace(".exe", ""),
                            "title": title[:80]})
                seen.add(proc)
            return out[:20]
        if IS_MAC:
            from . import platform_mac
            return [{"id": a, "app": a, "proc": a.lower(), "title": a} for a in platform_mac.app_list()][:20]
        return []

    def focus_window(self, wid):
        if IS_WIN:
            _win_focus(int(wid))
        elif IS_MAC:
            from . import platform_mac
            platform_mac.activate(wid)
        else:
            raise RuntimeError("No disponible / not available")
        return True

    def focus_app(self, app):
        """Bring an app to the front by process/app name (e.g. 'excel', 'Teams'); opens it on Mac if closed."""
        want = str(app).lower().replace(".exe", "")
        if IS_MAC:
            from . import platform_mac
            platform_mac.activate(app)
            return True
        for w in (self.list_windows() if IS_WIN else []):
            if want in (w["proc"], w["app"].lower()):
                self.focus_window(w["id"])
                return True
        raise RuntimeError("'%s' no está abierta / is not open" % app)

    # ---------------------------------------------------------- clipboard
    def get_clipboard(self):
        if not self._clip:
            raise RuntimeError("Falta pyperclip / pyperclip missing")
        return self._clip.paste() or ""

    def set_clipboard(self, text):
        if not self._clip:
            raise RuntimeError("Falta pyperclip / pyperclip missing")
        self._clip.copy(str(text))
        self.clip_text = str(text)
        return True

    # ---------------------------------------------------------- brightness
    def get_brightness(self):
        try:
            if IS_MAC:
                exe = shutil.which("brightness")
                if not exe:
                    return None
                out = subprocess.run([exe, "-l"], capture_output=True, text=True, timeout=5).stdout
                for line in out.splitlines():
                    if "brightness" in line and "display 0" in line:
                        return round(float(line.rsplit(" ", 1)[-1]) * 100)
                return None
            if self._sbc is None:
                import screen_brightness_control as sbc
                self._sbc = sbc
            vals = self._sbc.get_brightness()
            return int(vals[0]) if vals else None
        except Exception as e:
            log.debug("[brightness] %s", e)
            return None

    def change_brightness(self, value=None, delta=None):
        cur = self.get_brightness()
        if value is None:
            if cur is None:
                raise RuntimeError("No pude leer el brillo de este monitor / brightness not available")
            value = cur + int(delta or 10)
        value = max(0, min(100, int(value)))
        if IS_MAC:
            exe = shutil.which("brightness")
            if not exe:
                raise RuntimeError("Instala 'brightness': brew install brightness")
            subprocess.run([exe, str(value / 100.0)], check=True, timeout=5)
        else:
            if self._sbc is None:
                import screen_brightness_control as sbc
                self._sbc = sbc
            self._sbc.set_brightness(value)
        self.brightness = value
        return value

    # ---------------------------------------------------------- do not disturb
    def get_dnd(self):
        if IS_WIN:
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, DND_KEY) as k:
                    return winreg.QueryValueEx(k, DND_VAL)[0] == 0
            except OSError:
                return False
        return None                                  # Mac: state unknown (toggled through a Shortcut)

    def toggle_dnd(self):
        if IS_WIN:
            import winreg
            new = not bool(self.get_dnd())
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, DND_KEY) as k:
                winreg.SetValueEx(k, DND_VAL, 0, winreg.REG_DWORD, 0 if new else 1)
            self.dnd = new
            return new
        if IS_MAC:
            from . import platform_mac
            name = self.cfg.widget("control").get("dndShortcut") or "PadDesk No molestar"
            platform_mac.run_shortcut(name)
            return None
        raise RuntimeError("No disponible / not available")
