"""Home Assistant: lights, plugs and scenes on the tablet.

The agent talks to Home Assistant with a long-lived access token that stays in config.json on this PC; the tablet
only sees names and on/off states, and can only toggle the entities you picked in the editor.
"""
import json
import threading
import time
import urllib.request

from .log import log

DOMAINS = ("light", "switch", "fan", "input_boolean", "scene", "script", "cover", "media_player", "climate")
ONE_SHOT = ("scene", "script")
ICONS = {"light": "💡", "switch": "🔌", "fan": "🌀", "input_boolean": "🔘", "scene": "🎬", "script": "▶️",
         "cover": "↕️", "media_player": "🔊", "climate": "🌡️"}


def _req(base, token, path, body=None, timeout=6):
    url = base.rstrip("/") + path
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET",
                               headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read() or b"null")


class Client:
    def __init__(self, base, token):
        self.base, self.token = base, token

    def states(self):
        return _req(self.base, self.token, "/api/states")

    def call(self, domain, service, entity):
        return _req(self.base, self.token, "/api/services/%s/%s" % (domain, service), {"entity_id": entity})


def item(st):
    eid = st.get("entity_id", "")
    dom = eid.split(".")[0]
    attrs = st.get("attributes") or {}
    return {"id": eid, "name": attrs.get("friendly_name") or eid, "domain": dom, "state": st.get("state"),
            "icon": ICONS.get(dom, "🏠"), "on": st.get("state") in ("on", "open", "playing", "heat", "cool", "auto")}


class Home:
    """Polls the chosen entities while the Home widget is on."""

    def __init__(self, cfg, client_factory=Client):
        self.cfg, self.factory = cfg, client_factory
        self.items, self.error, self.rev = [], None, 0
        self._kick = threading.Event()
        threading.Thread(target=self._run, daemon=True, name="home").start()

    def _conf(self):
        return self.cfg.get().get("homeassistant") or {}

    def client(self):
        c = self._conf()
        if not c.get("url") or not c.get("token"):
            raise RuntimeError("Configura Home Assistant en el editor / set up Home Assistant in the editor")
        return self.factory(c["url"], c["token"])

    def _run(self):
        while True:
            if self.cfg.widget("home").get("on") and self._conf().get("entities"):
                self.refresh()
            self._kick.wait(5)
            self._kick.clear()

    def refresh(self):
        want = list(self._conf().get("entities") or [])
        try:
            sts = {s["entity_id"]: s for s in self.client().states()}
            self.items = [item(sts[e]) for e in want if e in sts]
            self.error = None
        except Exception as e:
            self.error = str(e)
            log.debug("[home] %s", e)
        self.rev += 1

    def all_entities(self):
        out = [item(s) for s in self.client().states() if s.get("entity_id", "").split(".")[0] in DOMAINS]
        out.sort(key=lambda x: (x["domain"], x["name"].lower()))
        return out

    def toggle(self, entity, service=None, trusted=False):
        """From the tablet: only entities picked in the editor. trusted=True: a button set up in the editor."""
        if not trusted and entity not in (self._conf().get("entities") or []):
            raise PermissionError("Esa entidad no está en tu panel / entity not on your panel")
        dom = entity.split(".")[0]
        if dom not in DOMAINS:
            raise PermissionError("Tipo no permitido / domain not allowed")
        svc = service or ("turn_on" if dom in ONE_SHOT else "toggle")
        if svc not in ("toggle", "turn_on", "turn_off"):
            raise ValueError("Servicio no permitido / service not allowed")
        if dom == "media_player" and svc == "toggle":
            svc = "media_play_pause"
        self.client().call(dom, svc, entity)
        time.sleep(0.25)
        self._kick.set()
        return True

    def public(self):
        return {"items": self.items, "error": self.error, "rev": self.rev}


class FakeClient:
    """Demo / tests."""
    STATES = {}

    def __init__(self, base="", token=""):
        if not FakeClient.STATES:
            for eid, name, st in (("light.sala", "Luz de la sala", "on"), ("light.escritorio", "Lámpara del escritorio", "off"),
                                  ("switch.cafetera", "Cafetera", "off"), ("fan.ventilador", "Ventilador", "off"),
                                  ("scene.pelicula", "Modo película", "scening"), ("cover.persiana", "Persiana", "open")):
                FakeClient.STATES[eid] = {"entity_id": eid, "state": st, "attributes": {"friendly_name": name}}

    def states(self):
        return list(FakeClient.STATES.values())

    def call(self, domain, service, entity):
        s = FakeClient.STATES.get(entity)
        if s and service == "toggle":
            s["state"] = {"on": "off", "off": "on", "open": "closed", "closed": "open"}.get(s["state"], s["state"])
        return []
