"""Builds the live demo website (GitHub Pages) into site/.

The panel runs in the visitor's browser with simulated data: this script starts PadDesk in demo
mode in-process, takes a snapshot of the panel state and bakes it into a small fake API (site/demo.js)
that answers the panel's requests. Nothing runs on a server.

    python tools/build_site.py --repo USER/PadDesk
"""
import argparse
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def snapshot(lang):
    os.environ["LANG"] = "es_PE.UTF-8" if lang == "es" else "en_US.UTF-8"
    from paddesk import actions, demo, server
    from paddesk.config import Config
    from paddesk.live import Activities
    from paddesk.plugins import Plugins
    from paddesk.routines import Routines
    from paddesk.stats import Stats
    from paddesk.updates import Updater
    import importlib
    importlib.reload(demo)
    tmp = tempfile.mkdtemp()
    app = type("App", (), {})()
    app.cfg = Config(os.path.join(tmp, "config.json"))
    d = app.cfg.get()
    d["pin"] = "246810"
    d["port"] = free_port()
    order = ["clock", "control", "media", "calendar", "usage", "weather", "timer", "fx", "windows", "system"]
    for w in d["widgets"]:
        w["on"] = w["type"] in order
    d["widgets"].sort(key=lambda w: order.index(w["type"]) if w["type"] in order else 99)
    d["theme"].update(wallpaper="aurora", mode="dark", perf="full")
    d["remote"].update(trackpad=True, mirror=False)
    d["routines"] = [
        {"id": "focus", "name": "Modo foco" if lang == "es" else "Focus mode", "icon": "🎯", "trigger": {"type": "manual"},
         "steps": [{"type": "dnd_toggle"}]},
        {"id": "day", "name": "Inicio de jornada" if lang == "es" else "Start of day", "icon": "☀️", "trigger": {"type": "manual"},
         "steps": [{"type": "wait", "ms": 500}]}]
    app.cfg.save(d)
    app.port = d["port"]
    app.stats = Stats()
    app.plugins = Plugins(app.cfg, folder=tmp)
    app.live = Activities()
    demo.install(app)
    app.routines = Routines(app.cfg, app.live, app.desktop, app.onair, start=False)
    app.updater = Updater(app.cfg, start=False)
    app.discovery = type("D", (), {"host": None, "error": None})()
    actions.APP = app
    server.APP = app
    httpd = server.make_server(app.port)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(1.5)
    base = "http://127.0.0.1:%d" % app.port

    def get(path):
        req = urllib.request.Request(base + path, headers={"X-PIN": "246810"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    st = get("/api/state")
    art = get("/api/art")
    httpd.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)
    return st, art


SHIM = r"""/* PadDesk live demo: a fake PadDesk API inside the browser (no server). */
(function () {
  var SNAP = { es: __ES__, en: __EN__ }, ART = __ART__;
  var lang = (navigator.language || 'es').toLowerCase().indexOf('es') === 0 ? 'es' : 'en';
  try { var p = localStorage.getItem('paddesk.demoLang'); if (p) lang = p; } catch (e) {}
  var st = JSON.parse(JSON.stringify(SNAP[lang])), shift = Date.now() / 1000 - st.now, live = [], seq = 0;
  st.cfg.theme.language = lang;
  (function fix() {
    var i, ev = (st.cal && st.cal.events) || [];
    for (i = 0; i < ev.length; i++) { ev[i].start += shift; ev[i].end += shift; }
    if (st.media) st.media.pos = 40;
  })();
  var t0 = Date.now();
  function state(url) {
    var d = JSON.parse(JSON.stringify(st)), now = Date.now() / 1000;
    d.now = now;
    if (d.media && d.media.playing) d.media.pos = Math.min(d.media.dur, 40 + (Date.now() - t0) / 1000);
    if (d.cpu !== undefined) d.cpu = Math.round(18 + 20 * Math.abs(Math.sin(now / 7)));
    var keep = [], i; for (i = 0; i < live.length; i++) if (!live[i].until || live[i].until > now) keep.push(live[i]);
    live = keep; d.live = live;
    if (url.indexOf('v=' + st.rev) >= 0) delete d.cfg;
    return d;
  }
  function act(kind, title, icon, sub, busy) { seq++; var a = { id: kind + seq, kind: kind, icon: icon, title: title, sub: sub, busy: busy, text: null, ts: Date.now() / 1000, until: 0, n: seq }; live.push(a); return a; }
  var AI_TXT = {
    es: '• El equipo cerró el presupuesto 2027 con 4% de ahorro.\n• Falta validar los gastos de viaje.\n• Próxima revisión: viernes 10:00.',
    en: '• The team closed the 2027 budget with 4% savings.\n• Travel expenses still need sign-off.\n• Next review: Friday 10:00.'
  };
  function route(m, url, b) {
    var path = url.split('?')[0].replace(/^.*\/api\//, '/api/'), now = Date.now() / 1000;
    b = b || {};
    if (path === '/api/state') return [200, state(url)];
    if (path === '/api/art') return [200, { artv: st.media && st.media.artv, data: ART }];
    if (path === '/api/onair') {
      var on = b.value === 'toggle' ? !st.onair.active : b.value === true;
      st.onair.active = on; st.onair.since = now; st.onair.app = on ? 'Teams' : ''; st.onair.manual = on ? true : null;
      return [200, { ok: true, onair: st.onair }];
    }
    if (path === '/api/ai') {
      var pr = null, i, ps = st.cfg.ai; for (i = 0; i < ps.length; i++) if (ps[i].id === b.prompt) pr = ps[i];
      var lb = pr ? (pr.label[lang] || pr.label.en || pr.label) : 'IA';
      var a = act('ai', lb, pr ? pr.icon : '✨', lang === 'es' ? 'Pensando…' : 'Thinking…', true);
      setTimeout(function () { a.busy = false; a.sub = lang === 'es' ? 'Listo · 2 s' : 'Done · 2 s'; a.text = AI_TXT[lang]; seq++; a.n = seq; a.until = Date.now() / 1000 + 60; }, 2200);
      return [200, { ok: true, result: { async: true } }];
    }
    if (path === '/api/routine') {
      var r = null, k; for (k = 0; k < st.routines.length; k++) if (st.routines[k].id === b.id) r = st.routines[k];
      var ra = act('routine', r ? r.name : '⚡', r ? r.icon : '⚡', '…', true);
      setTimeout(function () { ra.busy = false; ra.sub = '✓'; seq++; ra.n = seq; ra.until = Date.now() / 1000 + 4; if (st.control) st.control.dnd = !st.control.dnd; }, 1200);
      return [200, { ok: true }];
    }
    if (path === '/api/activity') { live = live.filter ? live.filter(function (x) { return x.id !== b.id; }) : live; return [200, { ok: true }]; }
    if (path === '/api/volume') {
      if (b.target === 'mic' && 'mute' in b && st.audio) st.audio.micMuted = !!b.mute;
      else if (st.audio && b.target === 'master' && 'value' in b) st.audio.master = b.value;
      return [200, { ok: true, value: b.value }];
    }
    if (path === '/api/dnd') { st.control.dnd = !st.control.dnd; return [200, { ok: true, value: st.control.dnd }]; }
    if (path === '/api/brightness') { st.control.brightness = b.value != null ? b.value : st.control.brightness; return [200, { ok: true, value: st.control.brightness }]; }
    if (path === '/api/media') { if (b.cmd === 'play_pause' && st.media) st.media.playing = !st.media.playing; return [200, { ok: true }]; }
    if (path === '/api/press') {
      var btn = st.cfg.pages[b.page] && st.cfg.pages[b.page].buttons[b.button];
      if (btn && btn.state === 'mic' && st.audio) { st.audio.micMuted = !st.audio.micMuted; return [200, { ok: true, result: st.audio.micMuted }]; }
      if (btn && btn.state === 'dnd') { st.control.dnd = !st.control.dnd; return [200, { ok: true, result: st.control.dnd }]; }
      if (btn && btn.state === 'onair') return route('POST', '/api/onair', { value: 'toggle' });
      return [200, { ok: true, result: null }];
    }
    return [200, { ok: true }];
  }
  function FX() { this.status = 0; this.responseText = ''; this.timeout = 0; }
  FX.prototype.open = function (m, u) { this.m = m; this.u = u; };
  FX.prototype.setRequestHeader = function () {};
  FX.prototype.send = function (body) {
    var self = this;
    setTimeout(function () {
      var r = route(self.m, self.u, body ? JSON.parse(body) : null);
      self.status = r[0]; self.responseText = JSON.stringify(r[1]);
      if (self.onload) self.onload();
    }, 40);
  };
  window.XMLHttpRequest = FX;
  window.EventSource = undefined;
  window.PADDESK_DEMO = true;
})();
"""

LANDING = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PadDesk — tu tablet vieja como panel táctil para tu PC</title>
<meta name="description" content="PadDesk convierte un iPad o Android viejo en un panel táctil para Windows y Mac: isla en vivo, centro de control, botones, IA, modo En el aire. Open source, sin nube.">
<link rel="icon" href="icon.png">
<style>
:root { --bg: #07080c; --tx: #eef1f7; --tx2: #9aa3b6; --acc: #4f8cff; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--tx); font-family: -apple-system, "SF Pro Display", "Segoe UI", Roboto, sans-serif; -webkit-font-smoothing: antialiased; }
a { color: inherit; }
.glow { position: fixed; inset: -20% -10% auto -10%; height: 90vh; z-index: -1; filter: blur(60px); opacity: .55;
  background: radial-gradient(circle at 20% 30%, #14b8a6, transparent 40%), radial-gradient(circle at 80% 20%, #8b5cf6, transparent 40%), radial-gradient(circle at 50% 80%, #2563eb, transparent 45%); }
header { display: flex; align-items: center; padding: 22px 6vw; }
header img { width: 36px; height: 36px; border-radius: 9px; margin-right: 10px; }
header b { font-size: 18px; flex: 1; }
header nav a { margin-left: 22px; color: var(--tx2); text-decoration: none; font-weight: 500; }
.lang { margin-left: 22px; background: rgba(255,255,255,.08); border: 0; color: var(--tx); border-radius: 999px; padding: 6px 12px; cursor: pointer; }
.hero { text-align: center; padding: 6vh 6vw 2vh; }
.hero h1 { font-size: clamp(36px, 6vw, 72px); letter-spacing: -.035em; line-height: 1.02; font-weight: 800; }
.hero h1 span { background: linear-gradient(90deg, #7dd3fc, #a78bfa, #f472b6); -webkit-background-clip: text; background-clip: text; color: transparent; }
.hero p { color: var(--tx2); font-size: clamp(17px, 2vw, 21px); max-width: 760px; margin: 20px auto 0; line-height: 1.5; }
.cta { margin-top: 30px; display: flex; gap: 12px; justify-content: center; flex-wrap: wrap; }
.btn { display: inline-block; padding: 14px 24px; border-radius: 999px; font-weight: 700; text-decoration: none; background: rgba(255,255,255,.1); }
.btn.pri { background: #fff; color: #000; }
.device { width: min(1100px, 92vw); margin: 40px auto 0; aspect-ratio: 4 / 3; background: #111; border-radius: 46px; padding: 22px;
  box-shadow: 0 40px 120px rgba(0,0,0,.6), inset 0 0 0 2px #2a2a2e; position: relative; }
.device iframe { width: 100%; height: 100%; border: 0; border-radius: 26px; background: #000; display: block; }
.hint { text-align: center; color: var(--tx2); margin-top: 14px; font-size: 14px; }
.feat { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; width: min(1100px, 92vw); margin: 80px auto; }
.feat div { background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.07); border-radius: 22px; padding: 22px; }
.feat i { font-style: normal; font-size: 28px; }
.feat h3 { margin: 10px 0 6px; font-size: 18px; }
.feat p { color: var(--tx2); line-height: 1.5; font-size: 15px; }
footer { text-align: center; color: var(--tx2); padding: 40px 6vw 60px; font-size: 14px; line-height: 1.7; }
[data-en] { display: none; } html[lang="en"] [data-en] { display: revert; } html[lang="en"] [data-es] { display: none; }
</style>
</head>
<body>
<div class="glow"></div>
<header><img src="icon.png" alt=""><b>PadDesk</b>
  <nav><a href="__REPO__#readme">GitHub</a><a href="__REPO__/releases"><span data-es>Descargar</span><span data-en>Download</span></a></nav>
  <button class="lang" id="lang">EN</button></header>
<section class="hero">
  <h1><span data-es>Tu tablet vieja,<br><span>tu nuevo panel de control.</span></span><span data-en>Your old tablet,<br><span>your new control panel.</span></span></h1>
  <p><span data-es>PadDesk convierte un iPad o Android que ya nadie usa en un panel táctil para tu PC o Mac: una isla en vivo al estilo Dynamic Island, centro de control, botones estilo Stream Deck, IA con lo que copias y un letrero “En el aire” para tus reuniones. Open source, sin nube, sin cuentas.</span>
     <span data-en>PadDesk turns an iPad or Android tablet nobody uses into a touch panel for your PC or Mac: a live island in the style of Dynamic Island, Control Center, Stream Deck–style buttons, AI on what you copy and an “On Air” sign for your meetings. Open source, no cloud, no accounts.</span></p>
  <div class="cta"><a class="btn pri" href="__REPO__/releases"><span data-es>Descargar gratis</span><span data-en>Download free</span></a><a class="btn" href="__REPO__">⭐ GitHub</a></div>
</section>
<div class="device"><iframe id="demo" src="panel.html#k=demo" title="PadDesk demo"></iframe></div>
<div class="hint"><span data-es>👆 Es la demo real, con datos simulados. Toca la isla negra de arriba, los botones o el centro de control.</span><span data-en>👆 This is the real panel with simulated data. Tap the black island at the top, the buttons or the Control Center.</span></div>
<section class="feat">
  <div><i>🏝️</i><h3 data-es>Isla en vivo</h3><h3 data-en>Live Island</h3><p data-es>Reuniones que empiezan, música, temporizador, resultados de IA y rutinas, en una isla que se expande al tocarla.</p><p data-en>Upcoming meetings, music, timer, AI results and routines in an island that expands when you tap it.</p></div>
  <div><i>🔴</i><h3 data-es>En el aire</h3><h3 data-en>On Air</h3><p data-es>Detecta tus llamadas y convierte la tablet en un letrero para que nadie te interrumpa.</p><p data-en>Detects your calls and turns the tablet into a sign so nobody walks in.</p></div>
  <div><i>✨</i><h3 data-es>IA con lo que copias</h3><h3 data-en>AI on what you copy</h3><p data-es>Resume, traduce o corrige el texto copiado y lo pega por ti. Claude, OpenAI u Ollama local.</p><p data-en>Summarize, translate or fix copied text and paste the result. Claude, OpenAI or local Ollama.</p></div>
  <div><i>⚡</i><h3 data-es>Rutinas</h3><h3 data-en>Routines</h3><p data-es>A una hora, al abrir una app o al empezar una reunión: abre apps, cambia el audio, activa No molestar.</p><p data-en>At a time, when an app opens or a meeting starts: open apps, switch audio, turn on Do Not Disturb.</p></div>
  <div><i>⏳</i><h3 data-es>Tiempo de uso</h3><h3 data-en>Screen Time</h3><p data-es>Cuánto usas cada app de tu PC, hoy y en la semana. Los datos no salen de tu equipo.</p><p data-en>How long you use each app on your computer, today and this week. Data never leaves it.</p></div>
  <div><i>🖱️</i><h3 data-es>Trackpad y ventanas</h3><h3 data-en>Trackpad &amp; windows</h3><p data-es>Usa la tablet como trackpad con gestos o mira en vivo cualquier ventana.</p><p data-en>Use the tablet as a trackpad with gestures, or watch any window live.</p></div>
  <div><i>🍎</i><h3 data-es>Hecho para iPads viejos</h3><h3 data-en>Made for old iPads</h3><p data-es>Funciona en Safari 12 (iPad Air 1) y Android antiguo, con modo ligero y pantalla siempre encendida.</p><p data-en>Runs on Safari 12 (iPad Air 1) and old Android, with a lite mode and always-on screen.</p></div>
  <div><i>🧩</i><h3 data-es>Plugins y packs</h3><h3 data-en>Plugins &amp; packs</h3><p data-es>Agrega acciones con un archivo Python o instala packs de botones de la comunidad.</p><p data-en>Add actions with one Python file or install community button packs.</p></div>
</section>
<footer><span data-es>PadDesk es open source (MIT) y funciona solo en tu red local.</span><span data-en>PadDesk is open source (MIT) and only works on your local network.</span><br>
  <span data-es>No está afiliado a Apple. “iPad”, “Mac” y “Dynamic Island” son marcas de Apple Inc.</span><span data-en>Not affiliated with Apple. “iPad”, “Mac” and “Dynamic Island” are trademarks of Apple Inc.</span></footer>
<script>
(function () {
  var lang = (navigator.language || 'es').toLowerCase().indexOf('es') === 0 ? 'es' : 'en';
  try { lang = localStorage.getItem('paddesk.demoLang') || lang; } catch (e) {}
  function set(l) {
    lang = l; document.documentElement.lang = l; document.getElementById('lang').textContent = l === 'es' ? 'EN' : 'ES';
    try { localStorage.setItem('paddesk.demoLang', l); } catch (e) {}
  }
  set(lang);
  document.getElementById('lang').onclick = function () { set(lang === 'es' ? 'en' : 'es'); document.getElementById('demo').contentWindow.location.reload(); };
})();
</script>
</body>
</html>
"""


LEGAL_PAGE = r"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>__T_ES__ · PadDesk</title><link rel="icon" href="icon.png"><style>
:root{color-scheme:dark}body{margin:0;background:#07090e;color:#eef1f7;font:17px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif}
main{max-width:760px;margin:0 auto;padding:40px 24px 80px}a{color:#7fb0ff}h1{font-size:40px;letter-spacing:-.02em;line-height:1.1;margin:28px 0 6px}
h2{font-size:21px;margin:34px 0 6px}p{color:#c4cad6;margin:0}.d{color:#7d869a;font-size:14px}.top{display:flex;justify-content:space-between;align-items:center}
button{border:1px solid rgba(255,255,255,.12);background:transparent;color:#a2abbd;border-radius:999px;padding:6px 12px;cursor:pointer}
.note{margin-top:44px;padding:14px 16px;border-radius:14px;background:rgba(255,255,255,.05);color:#7d869a;font-size:14px}
[data-en]{display:none}html[lang=en] [data-es]{display:none}html[lang=en] [data-en]{display:revert}</style></head><body><main>
<div class="top"><a href="index.html">← PadDesk</a><button id="lang">EN</button></div>
<h1><span data-es>__T_ES__</span><span data-en>__T_EN__</span></h1><p class="d"><span data-es>Última actualización:</span><span data-en>Last updated:</span> __DATE__</p>
__BODY__
<p class="note"><span data-es>Texto base para un proyecto pequeño; no es asesoría legal.</span><span data-en>Baseline text for a small project; not legal advice.</span></p>
</main><script>(function(){var l=(navigator.language||'es').slice(0,2)==='es'?'es':'en';try{l=localStorage.getItem('paddesk.demoLang')||l}catch(e){}
function s(x){l=x;document.documentElement.lang=x;document.getElementById('lang').textContent=x==='es'?'EN':'ES';try{localStorage.setItem('paddesk.demoLang',x)}catch(e){}}
s(l);document.getElementById('lang').onclick=function(){s(l==='es'?'en':'es')};})();</script></body></html>"""


def build_legal(args):
    """terminos.html, reembolsos.html and privacidad.html from site_src/legal.json (stores ask for these)."""
    import html
    import time
    with open(os.path.join(ROOT, "site_src", "legal.json"), encoding="utf-8") as f:
        pages = json.load(f)
    contact = args.contact or (("https://github.com/" + args.repo + "/issues") if args.repo else "GitHub")
    store_name = {"paddle": "Paddle.com", "gumroad": "Gumroad"}[args.store]
    if args.store == "paddle":
        st_es = ("Nuestro proceso de pedidos lo realiza nuestro revendedor en línea Paddle.com, que es el comerciante registrado "
                 "(Merchant of Record) de todos nuestros pedidos y gestiona las consultas de pago y las devoluciones.")
        st_en = ("Our order process is conducted by our online reseller Paddle.com. Paddle.com is the Merchant of Record for all "
                 "our orders and handles payment enquiries and returns.")
        rf_es, rf_en = "Puedes pedirlo desde el enlace de tu recibo de Paddle o escribiendo a %s." % contact, \
            "Ask through the link in your Paddle receipt or by writing to %s." % contact
    else:
        st_es = "Los pagos se procesan a través de Gumroad."
        st_en = "Payments are processed through Gumroad."
        rf_es, rf_en = "Escribe a %s." % contact, "Write to %s." % contact
    rep = {"__OWNER__": args.owner, "__COUNTRY__": args.country, "__COUNTRY_EN__": args.country_en, "__STORE_ES__": st_es,
           "__STORE_EN__": st_en, "__REFUND_ES__": rf_es, "__REFUND_EN__": rf_en, "__STORE_NAME__": store_name, "__CONTACT__": contact}

    def fill(t):
        t = html.escape(t)
        for k, v in rep.items():
            t = t.replace(k, html.escape(v))
        return t
    for slug, pg in pages.items():
        body = "".join('<h2><span data-es>%s</span><span data-en>%s</span></h2><p><span data-es>%s</span><span data-en>%s</span></p>\n'
                       % (fill(sec["h"]["es"]), fill(sec["h"]["en"]), fill(sec["p"]["es"]), fill(sec["p"]["en"])) for sec in pg["sections"])
        out = LEGAL_PAGE.replace("__T_ES__", pg["title"]["es"]).replace("__T_EN__", pg["title"]["en"]) \
                        .replace("__DATE__", time.strftime("%Y-%m-%d")).replace("__BODY__", body)
        with open(os.path.join(args.out, slug + ".html"), "w", encoding="utf-8") as f:
            f.write(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="", help="GitHub owner/repo for the download links")
    ap.add_argument("--out", default=os.path.join(ROOT, "site"))
    ap.add_argument("--price", default="US$ 19", help="PadDesk Pro price shown on the landing page")
    ap.add_argument("--buy", default="", help="checkout link for PadDesk Pro (default: paddesk/pro.py BUY_URL)")
    ap.add_argument("--paddle-token", default="live_1d5d1cd14a132fb7eb0d4145d06", help="Paddle client-side token (public) for the overlay checkout")
    ap.add_argument("--paddle-price", default="pri_01majh331jtjfbgcy7h2rj3k8z", help="Paddle price id of PadDesk Pro")
    ap.add_argument("--owner", default="Angel Gonzales", help="seller's name on the legal pages")
    ap.add_argument("--country", default="Perú", help="seller's country (Spanish name)")
    ap.add_argument("--country-en", default="Peru")
    ap.add_argument("--contact", default="", help="support email for refunds and privacy requests")
    ap.add_argument("--store", choices=("paddle", "gumroad"), default="paddle")
    args = ap.parse_args()
    repo = "https://github.com/" + args.repo if args.repo else "https://github.com"
    es, art = snapshot("es")
    en, _ = snapshot("en")
    os.makedirs(args.out, exist_ok=True)
    shim = SHIM.replace("__ES__", json.dumps(es, ensure_ascii=False)).replace("__EN__", json.dumps(en, ensure_ascii=False)) \
               .replace("__ART__", json.dumps(art.get("data")))
    with open(os.path.join(args.out, "demo.js"), "w", encoding="utf-8") as f:
        f.write(shim)
    with open(os.path.join(ROOT, "web", "panel.html"), encoding="utf-8") as f:
        panel = f.read()
    panel = panel.replace('<link rel="manifest" href="/manifest.json">', "")
    panel = panel.replace('href="/icon.png"', 'href="icon.png"')
    panel = panel.replace("<script>", '<script src="demo.js"></script>\n<script>', 1)
    with open(os.path.join(args.out, "panel.html"), "w", encoding="utf-8") as f:
        f.write(panel)
    from paddesk.pro import BUY_URL
    with open(os.path.join(ROOT, "site_src", "landing.html"), encoding="utf-8") as f:     # 3.9.2: the new landing page
        landing = f.read()
    landing = landing.replace("__REPO__", repo).replace("__PRICE__", args.price).replace("__BUY__", args.buy or BUY_URL)
    landing = landing.replace("__PADDLE_TOKEN__", args.paddle_token).replace("__PADDLE_PRICE__", args.paddle_price)
    with open(os.path.join(args.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(landing)
    build_legal(args)
    shutil.copy(os.path.join(ROOT, "assets", "icon.png"), os.path.join(args.out, "icon.png"))
    shutil.copy(os.path.join(ROOT, "assets", "nosleep.mp4"), os.path.join(args.out, "nosleep.mp4"))
    print("Site built in", args.out)


if __name__ == "__main__":
    main()
