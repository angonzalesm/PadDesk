"""Announces PadDesk on the local network with Bonjour/mDNS, so the tablet can open
http://paddesk.local:8787 instead of typing the IP (iPad, Mac and recent Android/Windows resolve .local)."""
import re
import socket

from .log import log


def slug(name):
    s = re.sub(r"[^a-z0-9-]+", "-", (name or "paddesk").lower()).strip("-")
    return s[:40] or "paddesk"


class Discovery:
    def __init__(self, cfg, port, ips):
        self.zc = None
        self.host = None
        self.error = None
        m = cfg.get().get("mdns") or {}
        if not m.get("on", True):
            self.error = "off"
            return
        try:
            from zeroconf import ServiceInfo, Zeroconf
        except ImportError:
            self.error = "Falta el paquete zeroconf / zeroconf package missing"
            log.info("[mdns] %s", self.error)
            return
        try:
            name = slug(m.get("name") or "paddesk")
            addrs = [socket.inet_aton(ip) for ip in ips if not ip.startswith("127.")]
            info = ServiceInfo("_http._tcp.local.", "PadDesk %s._http._tcp.local." % socket.gethostname()[:30],
                               addresses=addrs, port=port, properties={"path": "/", "app": "paddesk"},
                               server=name + ".local.")
            self.zc = Zeroconf()
            self.zc.register_service(info, allow_name_change=True)
            self.host = name + ".local"
            log.info("  Tablet (Bonjour):  http://%s:%d", self.host, port)
        except Exception as e:
            self.error = str(e)
            log.info("[mdns] %s", e)

    def close(self):
        if self.zc:
            try:
                self.zc.unregister_all_services()
                self.zc.close()
            except Exception:
                pass
