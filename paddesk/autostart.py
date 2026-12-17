"""Start with the OS: Windows (HKCU Run key) or Mac (LaunchAgent). No admin rights needed."""
import os
import sys

from .paths import FROZEN, IS_MAC, IS_WIN, RES_DIR

KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "PadDesk"


def supported():
    return IS_WIN or IS_MAC


def _command_list():
    if FROZEN:
        return [sys.executable]
    exe = sys.executable
    if IS_WIN:
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pyw):
            exe = pyw
    return [exe, os.path.join(RES_DIR, "PadDesk.py")]


def is_on():
    if IS_MAC:
        from . import platform_mac
        return platform_mac.autostart_on()
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
            winreg.QueryValueEx(k, NAME)
            return True
    except OSError:
        return False


def set_on(on):
    if IS_MAC:
        from . import platform_mac
        return platform_mac.autostart_set(on, _command_list())
    if not IS_WIN:
        raise RuntimeError("Inicio automático no disponible / autostart not available")
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, " ".join('"%s"' % c for c in _command_list()))
        else:
            try:
                winreg.DeleteValue(k, NAME)
            except OSError:
                pass
    return is_on()
