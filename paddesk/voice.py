"""Talk to your computer: "silencia el micrófono y ve a la página Teams", "pausa la música",
"ejecuta modo foco", "open Excel".

The tablet sends the text (from its keyboard's dictation mic — works on iOS 12 — or the browser's
speech recognition when available). PadDesk understands common commands by itself; if AI is set up
it also understands free-form requests. Either way it can only do things that are already set up:
press your buttons, run your routines, switch pages, media/mic/volume/Do Not Disturb/On Air, and
bring to front an app that is already open. It never runs arbitrary commands.
The built-in rules are free; understanding free-form requests with AI is PadDesk Pro.
"""
import difflib
import re
import unicodedata

from .log import log


def norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^\w\s%]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


VERBS = r"^(por favor |please |oye |hey )?(pon(er)? |ve a |ir a |anda a |cambia(r)? a |abre |abrir |open |go to |switch to |show |muestra |" \
        r"ejecuta(r)? |inicia(r)? |corre |run |start |activa(r)? |presiona(r)? |press |toca(r)? |tap |haz |do )?"
SPLIT = re.compile(r"\s*(?:,| y luego | y despues | y | and then | and | luego | then )\s*")

INTENTS = [
    ("mic_mute", r"\b(silencia|mutea|apaga|desactiva|calla|mute)\b.*\b(micro|microfono|mic|microphone)\b|^mute( the)? mic"),
    ("mic_unmute", r"\b(activa|prende|enciende|desmutea|unmute|turn on)\b.*\b(micro|microfono|mic|microphone)\b"),
    ("play", r"^(reproduce|play|pon (la )?musica|resume|continua|sigue)( la)?( musica| music| cancion)?$"),
    ("pause", r"^(pausa|pause|para|deten|stop)( la)?( musica| music| cancion)?$"),
    ("next", r"\b(siguiente|next|salta|skip)\b"),
    ("prev", r"\b(anterior|previous|prev|atras)\b"),
    ("vol_up", r"\b(sube|subir|aumenta|turn up|raise|louder)\b.*\b(volumen|volume|sonido)\b|^(more volume|louder)$"),
    ("vol_down", r"\b(baja|bajar|disminuye|turn down|lower|quieter)\b.*\b(volumen|volume|sonido)\b|^quieter$"),
    ("dnd_on", r"\b(activa|pon|enciende|turn on|enable)\b.*\b(no molestar|do not disturb|dnd|concentracion)\b|^(no molestar|do not disturb)$"),
    ("dnd_off", r"\b(desactiva|quita|apaga|turn off|disable)\b.*\b(no molestar|do not disturb|dnd|concentracion)\b"),
    ("onair_on", r"\b(activa|pon|enciende|turn on|start)\b.*\b(en el aire|on air|modo reunion|meeting mode)\b|^(en el aire|on air)$"),
    ("onair_off", r"\b(desactiva|quita|apaga|termina|turn off|end|stop)\b.*\b(en el aire|on air|modo reunion|meeting mode)\b"),
    ("lock", r"^(bloquea|lock)( la| the)?( pc| computadora| computer| pantalla| screen)?$"),
]
VOL_SET = re.compile(r"\b(volumen|volume)\b\D*(\d{1,3})\s*%?")

SAY = {
    "mic_mute": ("Micrófono silenciado", "Microphone muted"), "mic_unmute": ("Micrófono activado", "Microphone on"),
    "play": ("Música", "Music"), "pause": ("Pausa", "Paused"), "next": ("Siguiente", "Next"), "prev": ("Anterior", "Previous"),
    "vol_up": ("Volumen +", "Volume +"), "vol_down": ("Volumen −", "Volume −"), "dnd_on": ("No molestar", "Do Not Disturb"),
    "dnd_off": ("No molestar desactivado", "Do Not Disturb off"), "onair_on": ("En el aire", "On Air"),
    "onair_off": ("En el aire terminado", "On Air off"), "lock": ("PC bloqueada", "PC locked"),
}


class Voice:
    def __init__(self, app):
        self.app = app

    # ---------------------------------------------------------- catalog of what can be done
    def catalog(self):
        cfg = self.app.cfg.get()
        btns = []
        for pi, p in enumerate(cfg["pages"]):
            for bi, b in enumerate(p["buttons"]):
                if (b.get("action") or {}).get("type") == "folder":
                    for si, sb in enumerate(b.get("folder") or []):
                        btns.append({"page": pi, "button": bi, "sub": si, "label": sb.get("label", ""), "pageName": p["name"]})
                    continue
                btns.append({"page": pi, "button": bi, "label": b.get("label", ""), "pageName": p["name"]})
        routines = [{"id": r["id"], "name": r.get("name", "")} for r in cfg.get("routines") or [] if r.get("on", True)]
        pages = [{"page": i, "name": p["name"]} for i, p in enumerate(cfg["pages"])]
        try:
            apps = sorted({(w.get("app") or "") for w in self.app.desktop.list_windows() if w.get("app")})
        except Exception:
            apps = []
        return {"buttons": btns, "routines": routines, "pages": pages, "openApps": apps}

    # ---------------------------------------------------------- rules
    @staticmethod
    def _best(text, items, key, cutoff=0.78):
        best, score = None, 0
        for it in items:
            lab = norm(it[key])
            if not lab:
                continue
            if text == lab:
                return it
            r = difflib.SequenceMatcher(None, text, lab).ratio()
            if len(lab) >= 4 and (lab in text.split(" ", 50) or (" " + lab + " ") in (" " + text + " ")):
                r = max(r, 0.9)
            if r > score:
                best, score = it, r
        return best if score >= cutoff else None

    def match(self, clause, cat):
        c = norm(clause)
        if not c:
            return None
        m = VOL_SET.search(c)
        if m:
            return {"type": "intent", "name": "vol_set", "value": max(0, min(100, int(m.group(2))))}
        for name, rx in INTENTS:
            if re.search(rx, c):
                return {"type": "intent", "name": name}
        bare = re.sub(VERBS, "", c).strip()
        bare = re.sub(r"^(la |el |los |las |the |a )?(rutina |routine |pagina |page |boton |button )?(de |del |of )?", "", bare).strip()
        r = self._best(bare, cat["routines"], "name")
        if r:
            return {"type": "routine", "id": r["id"]}
        if re.search(r"\b(pagina|page)\b", c):
            p = self._best(bare, cat["pages"], "name", 0.6)
            if p:
                return {"type": "page", "page": p["page"]}
        b = self._best(bare, cat["buttons"], "label")
        if b:
            return dict({"type": "button"}, **{k: b[k] for k in ("page", "button", "sub") if k in b})
        p = self._best(bare, cat["pages"], "name")
        if p:
            return {"type": "page", "page": p["page"]}
        a = self._best(bare, [{"app": x} for x in cat["openApps"]], "app", 0.7)
        if a:
            return {"type": "focus", "app": a["app"]}
        return None

    # ---------------------------------------------------------- AI fallback
    def ask_ai(self, text, cat):
        """Free-form requests ("prepárame para la reunión") are understood by AI — a PadDesk Pro feature."""
        from . import pro
        mod = pro.module()
        if mod is None or not self.app.cfg.get().get("voice", {}).get("ai", True):
            return None
        return mod.voice_ai.ask(self.app, text, cat, [n for n, _ in INTENTS] + ["vol_set"])

    def valid(self, cmd, cat):
        t = cmd.get("type")
        if t == "button":
            return any(b["page"] == cmd.get("page") and b["button"] == cmd.get("button") and b.get("sub") == cmd.get("sub")
                       for b in cat["buttons"])
        if t == "routine":
            return any(r["id"] == cmd.get("id") for r in cat["routines"])
        if t == "page":
            return any(p["page"] == cmd.get("page") for p in cat["pages"])
        if t == "focus":
            return cmd.get("app") in cat["openApps"]
        if t == "intent":
            return cmd.get("name") in dict(INTENTS) or cmd.get("name") == "vol_set"
        return False

    # ---------------------------------------------------------- run
    def describe(self, cmd, cat, es):
        t = cmd["type"]
        if t == "button":
            b = next(b for b in cat["buttons"] if b["page"] == cmd["page"] and b["button"] == cmd["button"] and b.get("sub") == cmd.get("sub"))
            return b["label"]
        if t == "routine":
            return next(r["name"] for r in cat["routines"] if r["id"] == cmd["id"])
        if t == "page":
            return ("Página " if es else "Page ") + cat["pages"][cmd["page"]]["name"]
        if t == "focus":
            return cmd["app"]
        if cmd["name"] == "vol_set":
            return ("Volumen " if es else "Volume ") + "%d%%" % cmd["value"]
        return SAY[cmd["name"]][0 if es else 1]

    def execute(self, cmd):
        from .actions import run_action
        from .config import resolve_button
        app, t = self.app, cmd["type"]
        if t == "button":
            b = resolve_button(app.cfg.get(), cmd["page"], cmd["button"], cmd.get("sub"))
            return run_action(b["action"])
        if t == "routine":
            return app.routines.run(cmd["id"], "voice")
        if t == "page":
            return app.live.goto_page(cmd["page"])
        if t == "focus":
            w = next((w for w in app.desktop.list_windows() if w.get("app") == cmd["app"]), None)
            return app.desktop.focus_window(w["id"]) if w else None
        n = cmd["name"]
        if n in ("mic_mute", "mic_unmute"):
            return app.audio.set_mute("mic", n == "mic_mute")
        if n in ("play", "pause"):
            playing = bool(app.media.state and app.media.state.get("playing")) if getattr(app.media, "state", None) else False
            if (n == "play") != playing:
                return run_action({"type": "media", "key": "play_pause"})
            return None
        if n in ("next", "prev", "vol_up", "vol_down"):
            return run_action({"type": "media", "key": n, "repeat": 3 if n.startswith("vol") else 1})
        if n == "vol_set":
            return app.audio.set_volume("master", cmd["value"])
        if n in ("dnd_on", "dnd_off"):
            if bool(app.desktop.dnd) != (n == "dnd_on"):
                return app.desktop.toggle_dnd()
            return None
        if n in ("onair_on", "onair_off"):
            return app.onair.set_manual(True if n == "onair_on" else None)
        if n == "lock":
            return run_action({"type": "lock"})

    def handle(self, text, lang="es"):
        es = lang != "en"
        text = str(text or "").strip()[:300]
        if not text:
            return {"ok": False, "error": "vacío / empty"}
        cat = self.catalog()
        clauses = [c for c in SPLIT.split(text) if c.strip()] or [text]
        cmds, unknown = [], []
        for c in clauses:
            m = self.match(c, cat)
            (cmds.append(m) if m else unknown.append(c))
        reply, used_ai = None, False
        if unknown:
            try:
                d = self.ask_ai(text, cat)
                if d is not None:
                    used_ai = True
                    cmds = [c for c in d.get("commands") or [] if isinstance(c, dict) and self.valid(c, cat)]
                    unknown, reply = [], d.get("reply")
            except Exception as e:
                log.info("[voice] AI: %s", e)
        done = []
        for c in cmds[:6]:
            try:
                self.execute(c)
                done.append(self.describe(c, cat, es))
            except Exception as e:
                done.append("⚠️ " + str(e)[:60])
        if not done and not reply:
            reply = ("No entendí: «%s». Prueba con el nombre de un botón, una rutina o una página." if es else
                     "Didn't get «%s». Try a button, routine or page name.") % (unknown[0] if unknown else text)
        sub = reply or " · ".join(done)
        self.app.live.add("voice", "«%s»" % text[:60], sub[:140], icon="🎙️", ttl=8 if done else 10,
                          text=reply if reply and len(reply) > 60 else None)
        log.info("[voice] %r -> %s%s", text, done, " (AI)" if used_ai else "")
        return {"ok": True, "done": done, "unknown": unknown, "reply": reply, "ai": used_ai}
