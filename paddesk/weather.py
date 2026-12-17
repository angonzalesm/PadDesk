"""Weather from Open-Meteo (free, no account or API key)."""
import json
import threading
import time
import urllib.parse
import urllib.request

from .log import log

WMO = {  # code: (day icon, night icon, Spanish, English)
    0: ("☀️", "🌙", "Despejado", "Clear"), 1: ("🌤️", "🌙", "Mayormente despejado", "Mostly clear"),
    2: ("⛅", "☁️", "Parcialmente nublado", "Partly cloudy"), 3: ("☁️", "☁️", "Nublado", "Overcast"),
    45: ("🌫️", "🌫️", "Niebla", "Fog"), 48: ("🌫️", "🌫️", "Niebla con escarcha", "Rime fog"),
    51: ("🌦️", "🌧️", "Llovizna ligera", "Light drizzle"), 53: ("🌦️", "🌧️", "Llovizna", "Drizzle"),
    55: ("🌧️", "🌧️", "Llovizna intensa", "Heavy drizzle"), 56: ("🌧️", "🌧️", "Llovizna helada", "Freezing drizzle"),
    57: ("🌧️", "🌧️", "Llovizna helada", "Freezing drizzle"), 61: ("🌦️", "🌧️", "Lluvia ligera", "Light rain"),
    63: ("🌧️", "🌧️", "Lluvia", "Rain"), 65: ("🌧️", "🌧️", "Lluvia fuerte", "Heavy rain"),
    66: ("🌧️", "🌧️", "Lluvia helada", "Freezing rain"), 67: ("🌧️", "🌧️", "Lluvia helada", "Freezing rain"),
    71: ("🌨️", "🌨️", "Nevada ligera", "Light snow"), 73: ("🌨️", "🌨️", "Nevada", "Snow"),
    75: ("❄️", "❄️", "Nevada fuerte", "Heavy snow"), 77: ("🌨️", "🌨️", "Granizo fino", "Snow grains"),
    80: ("🌦️", "🌧️", "Chubascos", "Showers"), 81: ("🌧️", "🌧️", "Chubascos", "Showers"),
    82: ("⛈️", "⛈️", "Chubascos fuertes", "Violent showers"), 85: ("🌨️", "🌨️", "Chubascos de nieve", "Snow showers"),
    86: ("🌨️", "🌨️", "Chubascos de nieve", "Snow showers"), 95: ("⛈️", "⛈️", "Tormenta", "Thunderstorm"),
    96: ("⛈️", "⛈️", "Tormenta con granizo", "Thunderstorm with hail"),
    99: ("⛈️", "⛈️", "Tormenta con granizo", "Thunderstorm with hail"),
}
UA = {"User-Agent": "PadDesk/3"}


def describe(code, day=True):
    d = WMO.get(int(code), ("🌡️", "🌡️", "—", "—"))
    return (d[0] if day else d[1]), d[2], d[3]


def http_json(url, timeout=10):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def geocode(q):
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
        {"name": q, "count": 6, "language": "es", "format": "json"})
    res = http_json(url).get("results") or []
    return [{"name": r.get("name"), "admin": r.get("admin1", ""), "country": r.get("country", ""),
             "lat": r.get("latitude"), "lon": r.get("longitude")} for r in res]


class WeatherWatcher:
    EVERY = 15 * 60

    def __init__(self, cfg):
        self.cfg = cfg
        self.data = None
        self.error = None
        self._sig = None
        self._last = 0
        threading.Thread(target=self._run, daemon=True, name="weather").start()

    def _run(self):
        while True:
            w = self.cfg.widget("weather")
            sig = (w.get("lat"), w.get("lon"), w.get("city"))
            if w.get("on") and (sig != self._sig or time.time() - self._last > self.EVERY):
                self._sig, self._last = sig, time.time()
                self.refresh(w)
            time.sleep(5)

    def refresh(self, w):
        try:
            url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
                "latitude": w.get("lat"), "longitude": w.get("lon"), "timezone": "auto", "forecast_days": 4,
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,is_day,wind_speed_10m",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            })
            j = http_json(url)
            c = j["current"]
            icon, desc, desc_en = describe(c["weather_code"], bool(c.get("is_day", 1)))
            daily = []
            dj = j.get("daily", {})
            for i, day in enumerate(dj.get("time", [])):
                di, dd, _ = describe(dj["weather_code"][i])
                daily.append({"date": day, "icon": di, "desc": dd,
                              "max": round(dj["temperature_2m_max"][i]), "min": round(dj["temperature_2m_min"][i]),
                              "pop": dj.get("precipitation_probability_max", [None] * 9)[i]})
            self.data = {"city": w.get("city") or "", "temp": round(c["temperature_2m"]),
                         "feels": round(c.get("apparent_temperature", c["temperature_2m"])),
                         "humidity": c.get("relative_humidity_2m"), "wind": round(c.get("wind_speed_10m", 0)),
                         "icon": icon, "desc": desc, "descEn": desc_en, "daily": daily, "ts": int(time.time())}
            self.error = None
        except Exception as e:
            self.error = "Clima / weather: %s" % e
            log.info("[clima] %s", e)
            self._last = time.time() - self.EVERY + 120     # reintenta en 2 min
