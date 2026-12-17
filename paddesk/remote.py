"""Trackpad / keyboard from the tablet, and live mirroring of one window (or the whole screen).
Both are OFF by default (Editor → Control remoto) because they let the tablet control the computer."""
import io
import subprocess
import tempfile
import os

from .paths import IS_MAC, IS_WIN

# ------------------------------------------------------------------ pointer
if IS_WIN:
    import ctypes
    from ctypes import wintypes
    _u32 = ctypes.windll.user32
    _FLAGS = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}


def _mac():
    import Quartz
    return Quartz


def move(dx, dy):
    dx, dy = int(round(dx)), int(round(dy))
    if IS_WIN:
        pt = wintypes.POINT()
        _u32.GetCursorPos(ctypes.byref(pt))
        _u32.SetCursorPos(pt.x + dx, pt.y + dy)
    elif IS_MAC:
        Q = _mac()
        loc = Q.CGEventGetLocation(Q.CGEventCreate(None))
        p = (loc.x + dx, loc.y + dy)
        ev = Q.CGEventCreateMouseEvent(None, Q.kCGEventMouseMoved, p, Q.kCGMouseButtonLeft)
        Q.CGEventPost(Q.kCGHIDEventTap, ev)
    else:
        raise RuntimeError("No disponible / not available")


def button(which="left", action="click"):
    """action: click | double | down | up"""
    if IS_WIN:
        down, up = _FLAGS.get(which, _FLAGS["left"])
        seq = {"click": [down, up], "double": [down, up, down, up], "down": [down], "up": [up]}[action]
        for f in seq:
            _u32.mouse_event(f, 0, 0, 0, 0)
    elif IS_MAC:
        Q = _mac()
        loc = Q.CGEventGetLocation(Q.CGEventCreate(None))
        if which == "right":
            d, u, b = Q.kCGEventRightMouseDown, Q.kCGEventRightMouseUp, Q.kCGMouseButtonRight
        else:
            d, u, b = Q.kCGEventLeftMouseDown, Q.kCGEventLeftMouseUp, Q.kCGMouseButtonLeft
        seq = {"click": [d, u], "double": [d, u, d, u], "down": [d], "up": [u]}[action]
        clicks = 0
        for i, t in enumerate(seq):
            if t == d:
                clicks += 1
            ev = Q.CGEventCreateMouseEvent(None, t, loc, b)
            Q.CGEventSetIntegerValueField(ev, Q.kCGMouseEventClickState, clicks)
            Q.CGEventPost(Q.kCGHIDEventTap, ev)
    else:
        raise RuntimeError("No disponible / not available")


def scroll(dx, dy):
    if IS_WIN:
        if dy:
            _u32.mouse_event(0x0800, 0, 0, int(-dy * 4), 0)
        if dx:
            _u32.mouse_event(0x1000, 0, 0, int(dx * 4), 0)
    elif IS_MAC:
        Q = _mac()
        ev = Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitPixel, 2, int(-dy * 2), int(-dx * 2))
        Q.CGEventPost(Q.kCGHIDEventTap, ev)
    else:
        raise RuntimeError("No disponible / not available")


GESTURES = {
    "windows": {"up": "win+tab", "down": "win+d", "left": "ctrl+win+right", "right": "ctrl+win+left"},
    "mac": {"up": "ctrl+up", "down": "f11", "left": "ctrl+right", "right": "ctrl+left"},
}


def gesture(direction):
    from . import actions
    from .paths import PLATFORM
    combo = GESTURES.get(PLATFORM, GESTURES["windows"]).get(direction)
    if combo:
        actions.send_keys(combo)


KEYS = {"enter", "backspace", "tab", "esc", "left", "right", "up", "down", "delete", "space", "home", "end"}


def key(name):
    from . import actions
    if name not in KEYS:
        raise ValueError("tecla no permitida / key not allowed")
    actions.send_keys(name)


# ------------------------------------------------------------------ window mirroring
def _win_capture(hwnd):
    """PrintWindow captures the window even if it's behind others (not minimized)."""
    from PIL import Image
    gdi = ctypes.windll.gdi32
    rect = wintypes.RECT()
    _u32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w <= 0 or h <= 0:
        raise RuntimeError("ventana minimizada / window minimized")
    hdc = _u32.GetWindowDC(hwnd)
    mdc = gdi.CreateCompatibleDC(hdc)
    bmp = gdi.CreateCompatibleBitmap(hdc, w, h)
    gdi.SelectObject(mdc, bmp)
    ok = _u32.PrintWindow(hwnd, mdc, 2)                     # PW_RENDERFULLCONTENT

    class BMI(ctypes.Structure):
        _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32), ("biHeight", ctypes.c_int32),
                    ("biPlanes", ctypes.c_uint16), ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                    ("biSizeImage", ctypes.c_uint32), ("x", ctypes.c_int32), ("y", ctypes.c_int32),
                    ("clrUsed", ctypes.c_uint32), ("clrImp", ctypes.c_uint32)]
    bi = BMI(ctypes.sizeof(BMI), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi.DeleteObject(bmp)
    gdi.DeleteDC(mdc)
    _u32.ReleaseDC(hwnd, hdc)
    if not ok:
        from PIL import ImageGrab
        return ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom))
    return Image.frombuffer("RGBA", (w, h), buf.raw, "raw", "BGRA", 0, 1).convert("RGB")


def mac_windows():
    """[(window id, app, title)] using Quartz (titles need the Screen Recording permission)."""
    Q = _mac()
    out = []
    for w in Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly | Q.kCGWindowListExcludeDesktopElements,
                                          Q.kCGNullWindowID) or []:
        if w.get("kCGWindowLayer", 1) != 0:
            continue
        out.append((str(w["kCGWindowNumber"]), w.get("kCGWindowOwnerName", ""), w.get("kCGWindowName") or ""))
    return out


def capture(target, max_w=1280):
    """target: 'screen' or a window id. Returns JPEG bytes."""
    from PIL import ImageGrab
    if target == "screen":
        im = ImageGrab.grab()
    elif IS_WIN:
        im = _win_capture(int(target))
    elif IS_MAC:
        path = os.path.join(tempfile.gettempdir(), "paddesk_win.jpg")
        subprocess.run(["screencapture", "-x", "-o", "-l" + str(int(target)), "-t", "jpg", path],
                       capture_output=True, timeout=5)
        from PIL import Image
        im = Image.open(path)
        im.load()
    else:
        raise RuntimeError("No disponible / not available")
    im = im.convert("RGB")
    if im.width > max_w:
        im.thumbnail((max_w, max_w * 2))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=60)
    return buf.getvalue()


def mirror_targets(desktop):
    if IS_MAC:
        try:
            return [{"id": i, "app": a, "title": t or a} for i, a, t in mac_windows()][:20]
        except Exception:
            return []
    return desktop.list_windows()


# ------------------------------------------------------------------ extended screen (3.6)
# The tablet shows one of the computer's monitors and controls it by touch. To EXTEND the desktop
# (not just mirror it) Windows needs a second monitor: a virtual display driver (e.g. the open-source
# "Virtual Display Driver") or a $5 HDMI dummy plug. PadDesk then streams that monitor.
if IS_WIN:
    try:                                   # real pixels, so capture and clicks line up on scaled screens
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def monitors():
    """[{id, name, x, y, w, h, primary}] in desktop coordinates."""
    out = []
    if IS_WIN:
        class MONITORINFOEXW(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                        ("dwFlags", wintypes.DWORD), ("szDevice", ctypes.c_wchar * 32)]
        proc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

        def cb(hmon, hdc, rect, data):
            mi = MONITORINFOEXW()
            mi.cbSize = ctypes.sizeof(mi)
            _u32.GetMonitorInfoW(hmon, ctypes.byref(mi))
            r = mi.rcMonitor
            out.append({"id": len(out), "name": mi.szDevice.replace("\\\\.\\", ""), "x": r.left, "y": r.top,
                        "w": r.right - r.left, "h": r.bottom - r.top, "primary": bool(mi.dwFlags & 1)})
            return 1
        _u32.EnumDisplayMonitors(None, None, proc(cb), 0)
    elif IS_MAC:
        Q = _mac()
        err, ids, n = Q.CGGetActiveDisplayList(16, None, None)
        for i, did in enumerate(ids[:n]):
            b = Q.CGDisplayBounds(did)
            out.append({"id": i, "name": "Display %d" % (i + 1), "x": int(b.origin.x), "y": int(b.origin.y),
                        "w": int(b.size.width), "h": int(b.size.height), "primary": bool(Q.CGDisplayIsMain(did))})
    return out


def _cursor_pos():
    if IS_WIN:
        pt = wintypes.POINT()
        _u32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y
    if IS_MAC:
        Q = _mac()
        loc = Q.CGEventGetLocation(Q.CGEventCreate(None))
        return int(loc.x), int(loc.y)
    return None


def capture_monitor(mid, max_w=1280, quality=55):
    """JPEG bytes of one monitor, scaled to max_w, with the mouse pointer drawn on it."""
    from PIL import Image, ImageDraw, ImageGrab
    mons = monitors()
    m = next((x for x in mons if x["id"] == mid), None)
    if m is None:
        raise RuntimeError("Monitor no encontrado / monitor not found")
    if IS_MAC:
        path = os.path.join(tempfile.gettempdir(), "paddesk_mon.png")
        subprocess.run(["screencapture", "-x", "-D", str(mid + 1), path], capture_output=True, timeout=5)
        im = Image.open(path)
        im.load()
    else:
        im = ImageGrab.grab(bbox=(m["x"], m["y"], m["x"] + m["w"], m["y"] + m["h"]), all_screens=True)
    im = im.convert("RGB")
    scale = min(1.0, float(max_w) / im.width)
    if scale < 1:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.BILINEAR)
    cp = _cursor_pos()
    if cp and m["x"] <= cp[0] < m["x"] + m["w"] and m["y"] <= cp[1] < m["y"] + m["h"]:
        cx = (cp[0] - m["x"]) * im.width / m["w"]
        cy = (cp[1] - m["y"]) * im.height / m["h"]
        d = ImageDraw.Draw(im)
        d.polygon([(cx, cy), (cx, cy + 16), (cx + 4.5, cy + 12), (cx + 8, cy + 19), (cx + 10.5, cy + 18), (cx + 7, cy + 11),
                   (cx + 12, cy + 11)], fill=(255, 255, 255), outline=(0, 0, 0))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=int(quality))
    return buf.getvalue()


def move_abs(x, y):
    x, y = int(round(x)), int(round(y))
    if IS_WIN:
        _u32.SetCursorPos(x, y)
    elif IS_MAC:
        Q = _mac()
        Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateMouseEvent(None, Q.kCGEventMouseMoved, (x, y), Q.kCGMouseButtonLeft))
    else:
        raise RuntimeError("No disponible / not available")


def touch(mid, act, fx, fy, dx=0, dy=0):
    """A touch on the tablet at (fx, fy) ∈ [0,1]² of monitor `mid`: move | click | right | double | down | up | scroll."""
    m = next((x for x in monitors() if x["id"] == mid), None)
    if m is None:
        raise RuntimeError("Monitor no encontrado / monitor not found")
    fx, fy = max(0.0, min(1.0, float(fx))), max(0.0, min(1.0, float(fy)))
    move_abs(m["x"] + fx * (m["w"] - 1), m["y"] + fy * (m["h"] - 1))
    if act == "click":
        button("left", "click")
    elif act == "double":
        button("left", "double")
    elif act == "right":
        button("right", "click")
    elif act in ("down", "up"):
        button("left", act)
    elif act == "scroll":
        scroll(float(dx), float(dy))
