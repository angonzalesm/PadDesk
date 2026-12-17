# Kit de lanzamiento de PadDesk

Reemplaza `angonzalesm` por tu usuario de GitHub. Publica primero el repositorio y el Release (ver PUBLICAR.md),
activa la demo en GitHub Pages y luego comparte en este orden: LinkedIn (tu red) → Reddit → X/Bluesky → Product Hunt.

## GitHub
- **Descripción:** Turn an old iPad or Android tablet into a touch control panel for your PC or Mac — live island, On Air sign, AI, routines. Local, no cloud.
- **Temas (topics):** `ipad` `stream-deck` `control-panel` `home-office` `windows` `macos` `python` `self-hosted` `old-ipad` `productivity`
- **Imagen social** (Settings → Social preview): `docs/panel-dark.png`.

## LinkedIn (español)
> Tenía un iPad Air de 2013 guardado en un cajón: ya no instala apps, iOS 12, “inútil”.
> Lo convertí en el panel de control de mi escritorio y lo publiqué como open source: **PadDesk**.
>
> 🔴 Cuando entro a una llamada de Teams, el iPad se vuelve un letrero “En reunión” para que en casa sepan que no pueden interrumpir.
> 🏝️ Una isla arriba (estilo Dynamic Island) me avisa la próxima reunión con botón para unirme.
> ✨ Copio un texto y desde el iPad lo resumo, traduzco o convierto en correo con IA.
> ⚡ Rutinas: a las 8:30 abre Outlook y Teams y pone mi página de trabajo.
> 📊 Y como trabajo con Power BI y Power Automate: widgets con el estado de mis flujos y modelos.
>
> Funciona en Windows y Mac, sin nube ni cuentas. Pruébalo en vivo en el navegador: https://angonzalesm.github.io/PadDesk/
> Código: https://github.com/angonzalesm/PadDesk
>
> ¿Tienes una tablet vieja olvidada? Dale una segunda vida. #OpenSource #Productividad #PowerAutomate #HomeOffice #Reciclaje

## Reddit
**r/ipad** — *I turned my 2013 iPad Air (stuck on iOS 12) into a control panel for my PC — open source*
> My first-gen iPad Air couldn't install anything anymore, so I wrote a web panel that still runs on Safari 12. It now sits next to my monitor:
> a live island at the top (next meeting, music, timer), an "On Air" sign when I'm on a call, Stream Deck–style buttons, a trackpad mode and AI actions on whatever I copy.
> No App Store, no cloud — the computer runs a small Python agent. Live demo in your browser: https://angonzalesm.github.io/PadDesk/ · Code (MIT): https://github.com/angonzalesm/PadDesk
> Happy to hear what you'd add!

**r/selfhosted** — *PadDesk: a local-only touch panel for your desktop using an old tablet (no cloud, no accounts)*
> Everything stays on your LAN: PIN-protected panel, the tablet never sends commands (only "button 3 pressed"), editor reachable only from localhost,
> remote control and notification mirroring are opt-in. Plugins are a single Python file. Bonjour (`paddesk.local`), SSE updates, one-click updates from GitHub Releases.

**r/WorkFromHome / r/productivity** — enfoca en el letrero En el aire y las rutinas, con un GIF de 10 s.

> Lee las reglas de cada subreddit antes de publicar (algunos piden flair o no permiten autopromoción los fines de semana).

## X / Bluesky (hilo)
1. My 2013 iPad was collecting dust. Now it's the control panel of my desk. Open source, works on iOS 12. 🧵
2. 🔴 Join a Teams call → the iPad becomes an "On Air" sign. My family finally knows when not to walk in. [video]
3. 🏝️ A live island shows what's next: meeting in 5 min → tap Join.
4. ✨ Copy text → summarize/translate/fix it from the tablet. Works with Claude, OpenAI or local Ollama.
5. Try it in your browser: https://angonzalesm.github.io/PadDesk/ — code: https://github.com/angonzalesm/PadDesk

## Product Hunt
- **Nombre:** PadDesk · **Tagline:** Your old tablet, your new desk control panel
- **Primer comentario:** cuenta la historia del iPad en el cajón, qué problema resuelve (llamadas en casa, cambiar de app) y pide feedback.

## Video promocional
`docs/promo.mp4` (≈30 s, 1280×960): úsalo en LinkedIn, X y el README. Súbelo directo a cada red (no como enlace) para que se reproduzca solo.

## Firma de los instaladores (opcional, recomendado si crece)
- **Windows:** sin firma aparece SmartScreen. Proyectos open source pueden firmar gratis con SignPath.io (Foundation).
- **Mac:** sin firma hay que hacer clic derecho → Abrir. Para notarizar se necesita la cuenta de Apple Developer (USD 99/año).
