"""Agenda: desktop Outlook (COM) or an ICS link (Outlook web, Google Calendar...)."""
import locale
import re
import threading
import time
import urllib.request
from datetime import date, datetime, timedelta

from .log import log
from .paths import IS_WIN

LINK_RE = re.compile(
    r"https://(?:teams\.microsoft\.com/l/meetup-join/[^\s<>\"']+"
    r"|teams\.live\.com/meet/[^\s<>\"']+"
    r"|[\w.-]*zoom\.us/j/[^\s<>\"']+"
    r"|meet\.google\.com/[a-z\-]+)", re.I)


def _find_link(*texts):
    for t in texts:
        if t:
            m = LINK_RE.search(str(t))
            if m:
                return m.group(0).rstrip(">.)")
    return None


def _naive_local(dt):
    if isinstance(dt, datetime):
        if dt.tzinfo is not None:
            return dt.astimezone().replace(tzinfo=None)
        return dt
    if isinstance(dt, date):
        return datetime(dt.year, dt.month, dt.day)
    raise ValueError("fecha no válida")


# ---------------------------------------------------------------- Outlook
def _outlook_events(start, end):
    if not IS_WIN:
        raise RuntimeError("Outlook solo funciona en Windows / Outlook only works on Windows")
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        raise RuntimeError("Falta pywin32 / pywin32 missing (run iniciar.bat again)")
    pythoncom.CoInitialize()
    try:
        try:
            ns = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
        except Exception:
            raise RuntimeError("No encuentro Outlook clásico; el 'nuevo Outlook' no se puede leer, usa ICS / "
                               "classic Outlook not found; the 'new Outlook' can't be read, use an ICS link")
        items = ns.GetDefaultFolder(9).Items           # 9 = calendario
        items.IncludeRecurrences = True
        items.Sort("[Start]")
        try:
            locale.setlocale(locale.LC_TIME, "")
        except Exception:
            pass
        restricted = None
        for fmt in ("%x %H:%M", "%m/%d/%Y %I:%M %p", "%d/%m/%Y %H:%M"):
            try:
                q = "[Start] < '%s' AND [End] > '%s'" % (end.strftime(fmt), start.strftime(fmt))
                restricted = items.Restrict(q)
                break
            except Exception:
                continue
        if restricted is None:
            raise RuntimeError("Outlook no aceptó el filtro de fechas / Outlook rejected the date filter")
        out = []
        it = restricted.GetFirst()
        n = 0
        while it is not None and n < 300:
            n += 1
            try:
                s = _naive_local(it.Start).replace(tzinfo=None)
                e = _naive_local(it.End).replace(tzinfo=None)
                if e > start and s < end and getattr(it, "MeetingStatus", 0) not in (5, 7):  # cancelada
                    link = None
                    try:
                        link = _find_link(it.Location, it.Body)
                    except Exception:
                        link = _find_link(it.Location)
                    out.append({"title": it.Subject or "(—)", "start": s, "end": e,
                                "allDay": bool(it.AllDayEvent), "location": it.Location or "",
                                "link": link})
            except Exception as ex:
                log.info("[agenda] cita omitida: %s", ex)
            it = restricted.GetNext()
        return out
    finally:
        pythoncom.CoUninitialize()


# ---------------------------------------------------------------- ICS
def _ics_events(url, start, end):
    try:
        import icalendar
        import recurring_ical_events
    except ImportError:
        raise RuntimeError("Faltan icalendar y recurring-ical-events / missing icalendar packages")
    url = url.strip()
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    req = urllib.request.Request(url, headers={"User-Agent": "PadDesk/3"})
    with urllib.request.urlopen(req, timeout=20) as r:
        cal = icalendar.Calendar.from_ical(r.read())
    out = []
    for ev in recurring_ical_events.of(cal).between(start, end):
        try:
            ds, de = ev.get("DTSTART"), ev.get("DTEND")
            s = _naive_local(ds.dt)
            all_day = not isinstance(ds.dt, datetime)
            e = _naive_local(de.dt) if de is not None else s + (timedelta(days=1) if all_day else timedelta(hours=1))
            if str(ev.get("STATUS", "")).upper() == "CANCELLED":
                continue
            out.append({"title": str(ev.get("SUMMARY", "(—)")), "start": s, "end": e,
                        "allDay": all_day, "location": str(ev.get("LOCATION", "") or ""),
                        "link": _find_link(ev.get("X-MICROSOFT-SKYPETEAMSMEETINGURL"), ev.get("LOCATION"),
                                           ev.get("URL"), ev.get("DESCRIPTION"))})
        except Exception as ex:
            log.info("[agenda] evento omitido: %s", ex)
    return out


# ---------------------------------------------------------------- Watcher
class CalendarWatcher:
    EVERY = 120

    def __init__(self, cfg):
        self.cfg = cfg
        self.events = []          # públicos
        self._links = []
        self.error = None
        self.rev = 0
        self._sig = None
        self._last = 0
        self._force = threading.Event()
        threading.Thread(target=self._run, daemon=True, name="calendar").start()

    def _run(self):
        while True:
            w = self.cfg.widget("calendar")
            sig = (w.get("on"), w.get("source"), w.get("icsUrl"), w.get("days"))
            due = time.time() - self._last > self.EVERY
            if w.get("on") and (sig != self._sig or due or self._force.is_set()):
                self._force.clear()
                self._sig, self._last = sig, time.time()
                self.refresh(w)
            self._force.wait(5)

    def refresh_now(self, timeout=25):
        rev = self.rev
        self._force.set()
        t0 = time.time()
        while self.rev == rev and time.time() - t0 < timeout:
            time.sleep(0.2)

    def refresh(self, w):
        src = w.get("source", "none")
        days = max(1, min(int(w.get("days", 2) or 2), 7))
        start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=days)
        try:
            if src == "outlook":
                evs = _outlook_events(start, end)
            elif src == "macos":
                from . import platform_mac
                evs = []
                for e in platform_mac.calendar_events(days):
                    e["start"] = datetime.fromtimestamp(e.pop("start_ts"))
                    e["end"] = datetime.fromtimestamp(e.pop("end_ts"))
                    evs.append(e)
            elif src == "ics" and w.get("icsUrl"):
                evs = _ics_events(w["icsUrl"], start, end)
            elif src == "ics":
                raise RuntimeError("Falta el enlace ICS en el editor / ICS link missing in the editor")
            else:
                evs = []
            now = datetime.now()
            evs = [e for e in evs if e["end"] > now]
            evs.sort(key=lambda e: (not e["allDay"], e["start"]))
            evs = evs[:10]
            self._links = [e["link"] for e in evs]
            self.events = [{"id": i, "title": e["title"], "start": int(time.mktime(e["start"].timetuple())),
                            "end": int(time.mktime(e["end"].timetuple())), "allDay": e["allDay"],
                            "location": e["location"][:80], "join": bool(e["link"])}
                           for i, e in enumerate(evs)]
            self.error = None
        except Exception as e:
            self.error = str(e)
            log.info("[agenda] %s", e)
        self.rev += 1

    def link(self, idx):
        try:
            return self._links[int(idx)]
        except (IndexError, ValueError, TypeError):
            return None
