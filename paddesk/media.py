"""Canción/video sonando en Windows (Spotify, navegador, YouTube Music, etc.)
vía Global System Media Transport Controls (paquetes winrt)."""
import asyncio
import base64
import hashlib
import io
import threading
import time
from datetime import datetime, timezone

from .log import log
from .paths import IS_MAC, IS_WIN

PLAYING, PAUSED = 4, 5


def _pretty_app(aumid):
    s = (aumid or "").split("!")[-1]
    s = s.rsplit("\\", 1)[-1]
    if s.lower().endswith(".exe"):
        s = s[:-4]
    names = {"spotify": "Spotify", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox",
             "app": "", "microsoft.zunemusic": "Reproductor multimedia", "vlc": "VLC"}
    return names.get(s.lower(), s[:1].upper() + s[1:])


class MediaWatcher:
    def __init__(self, cfg):
        self.cfg = cfg
        self.state = None
        self.art = None           # data URI
        self.artv = None
        self.available = False
        self.reason = ""
        if IS_MAC:
            self.available = True
            threading.Thread(target=self._run_mac, daemon=True, name="media-mac").start()
            return
        if not IS_WIN:
            self.reason = "Solo Windows y Mac / Windows and Mac only"
            return
        try:
            from winrt.windows.media.control import \
                GlobalSystemMediaTransportControlsSessionManager as Manager
            self._Manager = Manager
        except Exception as e:
            self.reason = "Falta winrt / winrt missing (run iniciar.bat again)"
            log.info("[musica] no disponible: %s", e)
            return
        try:
            from winrt.windows.storage.streams import Buffer, InputStreamOptions
            self._Buffer, self._ISO = Buffer, InputStreamOptions
        except Exception:
            self._Buffer = None
        self.available = True
        threading.Thread(target=self._run, daemon=True, name="media").start()

    # ------------------------------------------------------------------
    def _run(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        mgr, last_key = None, None
        while True:
            try:
                if not self.cfg.widget("media").get("on", True):
                    time.sleep(3)
                    continue
                if mgr is None:
                    mgr = loop.run_until_complete(self._Manager.request_async())
                st, key, art = loop.run_until_complete(self._read(mgr, last_key))
                if key != last_key:
                    last_key = key
                    self.art = art
                    self.artv = hashlib.md5((key or "").encode("utf-8")).hexdigest()[:10] if art else None
                if st is not None:
                    st["artv"] = self.artv
                self.state = st
            except Exception as e:
                log.info("[musica] %s", e)
                mgr = None
                self.state = None
                time.sleep(4)
            time.sleep(1.2)

    def _run_mac(self):
        """Apple Music / Spotify via AppleScript."""
        import urllib.request
        from . import platform_mac
        last_key = None
        while True:
            try:
                if not self.cfg.widget("media").get("on", True):
                    time.sleep(3)
                    continue
                st = platform_mac.now_playing()
                if st:
                    key = st["title"] + "|" + st["artist"]
                    if key != last_key:
                        last_key = key
                        art = None
                        try:
                            if st.get("artUrl"):
                                with urllib.request.urlopen(st["artUrl"], timeout=8) as r:
                                    art = _to_data_uri(r.read())
                            elif st.get("player") == "Music":
                                with open(platform_mac.music_artwork_file(), "rb") as f:
                                    art = _to_data_uri(f.read())
                        except Exception as e:
                            log.info("[music] artwork: %s", e)
                        self.art = art
                        self.artv = hashlib.md5(key.encode("utf-8")).hexdigest()[:10] if art else None
                    st.pop("artUrl", None)
                    st["artv"] = self.artv
                    st["ts"] = time.time()
                self.state = st
            except Exception as e:
                log.info("[music] %s", e)
                self.state = None
            time.sleep(1.5)

    async def _read(self, mgr, last_key):
        s = mgr.get_current_session()
        if s is None:
            return None, None, None
        p = await s.try_get_media_properties_async()
        info = s.get_playback_info()
        status = int(info.playback_status) if info is not None else 0
        pos = dur = 0.0
        try:
            tl = s.get_timeline_properties()
            dur = tl.end_time.total_seconds()
            pos = tl.position.total_seconds()
            upd = tl.last_updated_time
            if status == PLAYING and upd is not None:
                if upd.tzinfo is None:
                    upd = upd.replace(tzinfo=timezone.utc)
                pos += max(0.0, (datetime.now(timezone.utc) - upd).total_seconds())
            pos = min(pos, dur) if dur > 0 else 0.0
        except Exception:
            pass
        title = (p.title or "").strip()
        artist = (p.artist or p.album_artist or "").strip()
        if not title:
            return None, None, None
        key = title + "|" + artist
        art = None
        if key != last_key and self._Buffer is not None and p.thumbnail is not None:
            try:
                art = await self._thumb(p.thumbnail)
            except Exception as e:
                log.info("[musica] sin carátula: %s", e)
        elif key == last_key:
            art = self.art
        st = {"title": title, "artist": artist, "album": (p.album_title or "").strip(),
              "app": _pretty_app(s.source_app_user_model_id), "playing": status == PLAYING,
              "paused": status == PAUSED, "pos": round(pos, 1), "dur": round(dur, 1),
              "ts": time.time()}
        return st, key, art

    async def _thumb(self, ref):
        stream = await ref.open_read_async()
        try:
            size = int(stream.size)
            if not size or size > 8_000_000:
                return None
            buf = self._Buffer(size)
            res = await stream.read_async(buf, size, self._ISO.READ_AHEAD)
            data = bytes(memoryview(res))[: int(res.length)]
        finally:
            try:
                stream.close()
            except Exception:
                pass
        return _to_data_uri(data)


def _to_data_uri(data):
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data)).convert("RGB")
        im.thumbnail((320, 320))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=82)
        return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")
    except Exception:
        mime = "image/png" if data[:4] == b"\x89PNG" else "image/jpeg"
        return "data:%s;base64,%s" % (mime, base64.b64encode(data).decode("ascii"))
