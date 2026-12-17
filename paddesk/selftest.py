"""Self-test for Editor → Diagnóstico: checks each feature on THIS computer and says how to fix it."""
import os
import platform
import subprocess
import sys

from . import VERSION
from .paths import IS_MAC, IS_WIN, PLATFORM


def _c(cid, es, en, status, detail="", fix_es="", fix_en=""):
    return {"id": cid, "label": {"es": es, "en": en}, "status": status, "detail": str(detail)[:300],
            "fix": {"es": fix_es, "en": fix_en} if (fix_es or fix_en) else None}


def run(app):
    out = []
    cfg = app.cfg.get()
    out.append(_c("python", "Python y sistema", "Python and system", "ok",
                  "PadDesk %s · Python %s · %s %s" % (VERSION, platform.python_version(), platform.system(), platform.release())))
    # network
    from .server import lan_ips
    ips = [i for i in lan_ips() if not i.startswith("127.")]
    out.append(_c("lan", "Red local", "Local network", "ok" if ips else "fail", ", ".join(ips) or "sin IP / no IP",
                  "Conecta la PC a la misma Wi‑Fi que la tablet.", "Connect the computer to the same Wi‑Fi as the tablet."))
    pin = str(cfg["pin"])
    out.append(_c("pin", "PIN", "PIN", "fail" if pin == "1234" else "warn" if __import__("paddesk.security", fromlist=["weak_pin"]).weak_pin(pin) else "ok", "%d dígitos / digits" % len(pin),
                  "Usa un PIN de 6 dígitos o más (Conexión → Generar).", "Use a 6+ digit PIN (Connection → Generate)."))
    disc = getattr(app, "discovery", None)
    if disc is not None:
        st = "ok" if disc.host else ("na" if disc.error == "off" else "warn")
        out.append(_c("mdns", "Bonjour (paddesk.local)", "Bonjour (paddesk.local)", st, disc.host or disc.error or "",
                      "Instala el paquete: pip install zeroconf", "Install the package: pip install zeroconf"))
    # keystrokes
    if IS_WIN:
        out.append(_c("keys", "Enviar atajos de teclado", "Send keyboard shortcuts", "ok", "Win32 SendInput"))
    elif IS_MAC:
        r = subprocess.run(["osascript", "-e", 'tell application "System Events" to return name of first process'],
                           capture_output=True, text=True, timeout=8)
        ok = r.returncode == 0
        out.append(_c("keys", "Enviar atajos de teclado", "Send keyboard shortcuts", "ok" if ok else "fail", (r.stderr or "").strip(),
                      "Ajustes del Sistema → Privacidad y seguridad → Accesibilidad: activa Terminal (o Python).",
                      "System Settings → Privacy & Security → Accessibility: turn on Terminal (or Python)."))
    else:
        out.append(_c("keys", "Enviar atajos de teclado", "Send keyboard shortcuts", "na", "Linux: solo modo demo / demo only"))
    # audio, media
    au = app.audio
    out.append(_c("audio", "Audio (micrófono, volumen, salida)", "Audio (mic, volume, output)",
                  "ok" if getattr(au, "available", False) else "fail", getattr(au, "reason", "") or "",
                  "Windows: pip install -U pycaw comtypes. Mac: brew install switchaudio-osx.",
                  "Windows: pip install -U pycaw comtypes. Mac: brew install switchaudio-osx."))
    md = app.media
    out.append(_c("media", "Música (lo que suena)", "Now playing", "ok" if getattr(md, "available", False) else "warn",
                  getattr(md, "reason", "") or ""))
    # on air detection (PadDesk Pro)
    from . import pro
    mod = pro.module()
    if mod is None:
        out.append(_c("onair", "Detección automática de llamadas", "Automatic call detection", "na", "PadDesk Pro",
                      "Con la versión gratis, activa “En el aire” a mano desde la isla.", "On the free version, turn On Air on by hand from the island."))
    elif IS_WIN:
        try:
            users = mod.onair.win_mic_users()
            out.append(_c("onair", "Detección automática de llamadas", "Automatic call detection", "ok",
                          ("usando el micrófono ahora: " + ", ".join(users)) if users else "listo; nadie usa el micrófono ahora"))
        except Exception as e:
            out.append(_c("onair", "Detección automática de llamadas", "Automatic call detection", "fail", e,
                          "Configuración → Privacidad → Micrófono: permite el acceso a las apps de escritorio.",
                          "Settings → Privacy → Microphone: allow desktop apps."))
    else:
        out.append(_c("onair", "Detección automática de llamadas", "Automatic call detection", "warn", "Mac: por agenda / by calendar",
                      "Activa “Usar también la agenda” en Automatizar → En el aire.", "Turn on “Also use the calendar” in Automate → On Air."))
    st = pro.status()
    out.append(_c("pro", "PadDesk Pro", "PadDesk Pro", "ok" if st["active"] else ("fail" if st["error"] else "na"),
                  st["error"] or (st["email"] or "demo" if st["active"] else ("instalado, sin licencia" if st["installed"] else "versión gratis / free version")),
                  "Revisa la licencia en Conexión → PadDesk Pro.", "Check the license in Connection → PadDesk Pro."))
    # clipboard
    try:
        import pyperclip
        pyperclip.paste()
        out.append(_c("clip", "Portapapeles", "Clipboard", "ok"))
    except Exception as e:
        out.append(_c("clip", "Portapapeles", "Clipboard", "fail", e, "pip install pyperclip", "pip install pyperclip"))
    # screen capture
    try:
        from PIL import ImageGrab
        im = ImageGrab.grab()
        blank = im.convert("L").getextrema() == (0, 0)
        out.append(_c("screen", "Captura de pantalla (ver ventanas)", "Screen capture (view windows)", "warn" if blank else "ok",
                      "%dx%d" % im.size + (" · imagen negra / black image" if blank else ""),
                      "Mac: Privacidad y seguridad → Grabación de pantalla: activa Terminal.",
                      "Mac: Privacy & Security → Screen Recording: turn on Terminal."))
    except Exception as e:
        out.append(_c("screen", "Captura de pantalla (ver ventanas)", "Screen capture (view windows)", "fail" if PLATFORM != "linux" else "na", e))
    # trackpad
    if IS_MAC:
        try:
            import Quartz  # noqa: F401
            out.append(_c("pointer", "Trackpad (mover el mouse)", "Trackpad (move the mouse)", "ok"))
        except ImportError:
            out.append(_c("pointer", "Trackpad (mover el mouse)", "Trackpad (move the mouse)", "fail", "Quartz",
                          "pip3 install pyobjc-framework-Quartz", "pip3 install pyobjc-framework-Quartz"))
    elif IS_WIN:
        out.append(_c("pointer", "Trackpad (mover el mouse)", "Trackpad (move the mouse)", "ok", "Win32"))
    # brightness
    b = getattr(app.desktop, "brightness", None)
    try:
        b = app.desktop.get_brightness()
    except Exception:
        pass
    out.append(_c("bright", "Brillo del monitor", "Monitor brightness", "ok" if b is not None else "warn", "%s%%" % b if b is not None else "",
                  "Solo laptops o monitores con DDC/CI. Mac: brew install brightness.", "Laptops or DDC/CI monitors only. Mac: brew install brightness."))
    # notifications
    n = getattr(app, "notifications", None)
    if n is not None and mod is None:
        out.append(_c("notif", "Notificaciones de la PC", "Computer notifications", "na", "PadDesk Pro"))
    elif n is not None:
        if IS_WIN:
            ok = os.path.exists(mod.notifications.DB)
            out.append(_c("notif", "Notificaciones de la PC", "Computer notifications", "ok" if ok and not n.error else "warn",
                          n.error or ("%d mostradas / shown" % n.count)))
        else:
            out.append(_c("notif", "Notificaciones de la PC", "Computer notifications", "na", "Solo Windows / Windows only"))
    # services
    cal = app.calendar
    out.append(_c("calendar", "Agenda", "Calendar", "fail" if cal.error else "ok", cal.error or "%d eventos" % len(cal.events or [])))
    wx = app.weather
    out.append(_c("weather", "Clima", "Weather", "fail" if wx.error else "ok", wx.error or ""))
    ai = cfg.get("ai") or {}
    has_ai = bool(ai.get("apiKey") or (ai.get("provider") == "openai" and ai.get("baseUrl")))
    out.append(_c("ai", "IA", "AI", "ok" if has_ai else "na", "%s · %s" % (ai.get("provider"), ai.get("model")) if has_ai else "sin configurar / not set",
                  "Automatizar → IA: pega tu clave y toca “Probar conexión”.", "Automate → AI: paste your key and click “Test connection”."))
    up = getattr(app, "updater", None)
    if up is not None:
        out.append(_c("updates", "Actualizaciones", "Updates", "ok" if up.repo() and not up.error else "na",
                      up.error if up.error and up.error != "no-repo" else (up.repo() or "sin repositorio / no repo")))
    out.append(_c("frozen", "Tipo de instalación", "Install type", "ok", "PadDesk.exe" if getattr(sys, "frozen", False) else "Python"))
    # 3.8
    try:
        import pynput  # noqa: F401  (only checks that it is installed)
        mst, mdet = "ok", "pynput"
    except Exception as e:
        mst, mdet = "warn", str(e)[:80]
    out.append(_c("macros", "Grabar macros", "Record macros", mst, mdet,
                  "Ejecuta: pip install pynput (en Mac, da permiso de Accesibilidad).", "Run: pip install pynput (on Mac, allow Accessibility)."))
    cfg = app.cfg.get()
    if cfg.get("presence", {}).get("on") and not cfg.get("secure", {}).get("on"):
        out.append(_c("presence", "Presencia", "Presence", "warn", "https",
                      "Activa la conexión segura en 🪄 Inteligente y reinicia PadDesk.", "Turn on the secure connection in 🪄 Smart and restart PadDesk."))
    ha = cfg.get("homeassistant", {})
    if ha.get("url") and getattr(app, "home", None) is not None:
        err = app.home.error
        out.append(_c("home", "Home Assistant", "Home Assistant", "warn" if err else "ok", err or ha["url"],
                      "Revisa la URL y el token en 🪄 Inteligente.", "Check the URL and token in 🪄 Smart."))
    return out
