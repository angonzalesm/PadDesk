"""Windows audio: real mic/output mute state, master volume and per-app volume (pycaw).

All COM calls run in one dedicated thread (COM objects are apartment-bound);
other threads talk to it through a command queue.
"""
import queue
import threading
import time

from .log import log
from .paths import IS_WIN

APP_NAMES = {"spotify": "Spotify", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox",
             "ms-teams": "Teams", "teams": "Teams", "discord": "Discord", "zoom": "Zoom",
             "vlc": "VLC", "obs64": "OBS", "slack": "Slack", "brave": "Brave", "opera": "Opera"}


def _pretty(name):
    n = name[:-4] if name.lower().endswith(".exe") else name
    return APP_NAMES.get(n.lower(), n[:1].upper() + n[1:])


class Audio:
    def __init__(self):
        self.available = False
        self.reason = ""
        self.state = None
        self._q = queue.Queue()
        if not IS_WIN:
            self.reason = "Solo Windows / Windows only"
            return
        try:
            import comtypes  # noqa: F401
            from pycaw.pycaw import AudioUtilities  # noqa: F401
        except Exception as e:
            self.reason = "Falta pycaw / pycaw missing (%s)" % e
            log.info("[audio] %s", self.reason)
            return
        self.available = True
        threading.Thread(target=self._run, daemon=True, name="audio").start()

    # ------------------------------------------------------------ public API
    def call(self, fn, *args, timeout=3.0):
        """Run fn(self, *args) in the audio thread and return its result."""
        if not self.available:
            raise RuntimeError("Control de audio no disponible / audio control unavailable: " + self.reason)
        done = threading.Event()
        box = {}
        self._q.put((fn, args, done, box))
        if not done.wait(timeout):
            raise RuntimeError("El audio no respondió / audio did not respond")
        if "err" in box:
            raise box["err"]
        return box.get("res")

    def toggle_mic(self):
        return self.call(Audio._set_mute, "mic", None)

    def toggle_output(self):
        return self.call(Audio._set_mute, "master", None)

    def set_volume(self, target, value):
        return self.call(Audio._set_volume, target, float(value))

    def set_mute(self, target, muted):
        return self.call(Audio._set_mute, target, muted)

    def set_output(self, dev_id):
        return self.call(Audio._set_output, dev_id)

    def next_output(self, only=None):
        outs = [o for o in (self.state or {}).get("outputs", []) if not only or o["name"] in only]
        if not outs:
            raise RuntimeError("Sin salidas de audio / no audio outputs")
        i = next((k for k, o in enumerate(outs) if o["default"]), -1)
        nxt = outs[(i + 1) % len(outs)]
        self.set_output(nxt["id"])
        return nxt["name"]

    # ------------------------------------------------------------ COM thread
    def _run(self):
        import comtypes
        comtypes.CoInitialize()
        last = 0.0
        while True:
            try:
                fn, args, done, box = self._q.get(timeout=0.4)
                try:
                    box["res"] = fn(self, *args)
                except Exception as e:
                    box["err"] = e
                done.set()
                last = 0.0                     # refresh right after a change
            except queue.Empty:
                pass
            if time.time() - last > 1.0:
                last = time.time()
                try:
                    self.state = self._read()
                except Exception as e:
                    log.info("[audio] %s", e)
                    self.state = None

    @staticmethod
    def _endpoint(dev):
        if dev is None:
            return None
        ep = getattr(dev, "EndpointVolume", None)      # pycaw AudioDevice wrapper
        if ep is not None:
            return ep
        import comtypes
        from pycaw.pycaw import IAudioEndpointVolume
        iface = dev.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None)  # raw IMMDevice
        return iface.QueryInterface(IAudioEndpointVolume)

    def _devices(self):
        from pycaw.pycaw import AudioUtilities
        out = None
        mic = None
        try:
            out = self._endpoint(AudioUtilities.GetSpeakers())
        except Exception:
            pass
        try:
            mic = self._endpoint(AudioUtilities.GetMicrophone())
        except Exception:
            pass
        return out, mic

    def _sessions(self):
        from pycaw.pycaw import AudioUtilities
        groups = {}
        for s in AudioUtilities.GetAllSessions():
            try:
                p = s.Process
                if p is None:
                    continue                                # system sounds
                name = _pretty(p.name())
                groups.setdefault(name, []).append(s)
            except Exception:
                continue
        return groups

    def _read(self):
        out, mic = self._devices()
        st = {"master": None, "masterMuted": None, "mic": None, "micMuted": None, "apps": []}
        if out is not None:
            st["master"] = round(out.GetMasterVolumeLevelScalar(), 3)
            st["masterMuted"] = bool(out.GetMute())
        if mic is not None:
            st["mic"] = round(mic.GetMasterVolumeLevelScalar(), 3)
            st["micMuted"] = bool(mic.GetMute())
        apps = []
        for name, sessions in sorted(self._sessions().items()):
            v = sessions[0].SimpleAudioVolume
            apps.append({"id": name, "name": name, "vol": round(v.GetMasterVolume(), 3), "muted": bool(v.GetMute())})
        st["apps"] = apps[:8]
        if time.time() - getattr(self, "_out_t", 0) > 5:
            self._out_t = time.time()
            self._outs = self._outputs()
        st["outputs"] = self._outs
        return st

    def _outputs(self):
        try:
            from pycaw.pycaw import AudioUtilities
            cur = AudioUtilities.GetSpeakers()
            cur_id = getattr(cur, "id", None)
            devs = AudioUtilities.GetAllDevices(data_flow=0, device_state=1)      # render, active
            return [{"id": d.id, "name": d.FriendlyName or "?", "default": d.id == cur_id} for d in devs]
        except Exception as e:
            log.info("[audio] outputs: %s", e)
            return []

    def _set_output(self, dev_id):
        from pycaw.pycaw import AudioUtilities
        from pycaw.constants import ERole
        if not hasattr(AudioUtilities, "SetDefaultDevice"):
            raise RuntimeError("Actualiza pycaw / update pycaw (pip install -U pycaw)")
        AudioUtilities.SetDefaultDevice(dev_id, roles=[ERole.eConsole, ERole.eMultimedia, ERole.eCommunications])
        self._out_t = 0
        return dev_id

    def _set_volume(self, target, value):
        value = max(0.0, min(1.0, value))
        if target in ("master", "mic"):
            out, mic = self._devices()
            ep = out if target == "master" else mic
            if ep is None:
                raise RuntimeError("Dispositivo no encontrado / device not found")
            ep.SetMasterVolumeLevelScalar(value, None)
            return value
        sessions = self._sessions().get(target)
        if not sessions:
            raise RuntimeError("La app ya no está sonando / app is no longer playing")
        for s in sessions:
            s.SimpleAudioVolume.SetMasterVolume(value, None)
        return value

    def _set_mute(self, target, muted):
        """muted=None toggles. Returns the new muted state."""
        if target in ("master", "mic"):
            out, mic = self._devices()
            ep = out if target == "master" else mic
            if ep is None:
                raise RuntimeError("Dispositivo no encontrado / device not found")
            new = (not bool(ep.GetMute())) if muted is None else bool(muted)
            ep.SetMute(1 if new else 0, None)
            return new
        sessions = self._sessions().get(target)
        if not sessions:
            raise RuntimeError("La app ya no está sonando / app is no longer playing")
        new = (not bool(sessions[0].SimpleAudioVolume.GetMute())) if muted is None else bool(muted)
        for s in sessions:
            s.SimpleAudioVolume.SetMute(1 if new else 0, None)
        return new
