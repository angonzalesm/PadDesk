# Changelog

## 3.10.3 — Updates itself

- **The installed app on Windows updates itself.** A few seconds after PadDesk opens (and every 6 hours) it looks for a
  new release. Click **Update** in the editor or in the tray menu: PadDesk downloads the new installer, checks that its
  size and SHA-256 match what GitHub publishes, closes, installs it silently and opens again. Settings, license, Pro and
  plugins are kept. No admin rights, no firewall prompt.
- New setting (Editor → Connection → Updates): *look and tell me* (default), *look and install automatically*, or
  *don't look*.
- The tray shows a one-time notice for each new version and an "Update to X" item.

## 3.10.2 — Smoother in Safari

- The panel now writes to the page only when something actually changed. Before, every update from the PC (about
  twice a second) rewrote the system numbers, mixer, music bar, weather, island and status bar even when nothing
  changed, and each rewrite made Safari recalculate styles and layout. Idle page writes went from ~120 to ~5 a second.
- The CPU/RAM rings no longer animate non-stop: they move in 3-point steps with a shorter transition, and not at all in
  lite mode. Idle style recalculations dropped from ~53 to ~5 a second.

## 3.10.1 — Pro works in the installed app

- The Windows and Mac installers now include everything PadDesk Pro needs (`sqlite3` for PC notifications and `mss`
  for the extended screen). Before, Pro couldn't load in the installed app and the editor said the `paddesk_pro`
  folder was missing.
- When `paddesk_pro` is present but can't load, the editor now shows the real reason instead of "folder missing".

## 3.10.0 — Remote access with no middleman, iPhone and Siri

- **iPhone and phones:** the panel adapts by itself. Portrait: full-width widget cards that scroll and a 4-column
  dock that scrolls inside. Landscape: a swipeable widget row and one row of buttons. The island sits below the
  iPhone's Dynamic Island and everything respects the notch and home indicator. Keep-awake is off on phones (it would
  drain the battery and stop your music). A one-time "Add to Home Screen" tip in iPhone Safari. Guide: `docs/IPHONE.md`.
- **Siri, Action button and Back Tap:** Editor → Connection → Siri and Shortcuts makes a secret link for any button
  for the iPhone Shortcuts app (also Android HTTP Shortcuts, Stream Deck…). Each link presses only its button, acts
  only on POST, is stored as a hash, follows the button if you move it, can be removed anytime, and works from outside
  home only if remote access allows it.

- **Use PadDesk from outside home**, straight from your phone or tablet to your PC: no account, no relay server, no
  company in between. Editor → Connection → Remote access.
- **Safe by design:** off by default, HTTPS only, device pairing with one-time codes (10 min, single use), a 256-bit key
  per device in a cookie scripts can't read (only its hash is stored), then the PIN. The editor never answers from
  outside. Per-feature permissions (trackpad, screen and files off by default), addresses that knock with forged keys
  are blocked for an hour, every connection shows in the island, optional auto-off timer.
- **Router help with no internet service:** "Ask the router" (UPnP) finds your public IP and warns when your provider
  uses CGNAT; PadDesk can forward the port and removes the rule when you turn access off.
- IPv4 and IPv6, and the certificate includes your public IP or your own domain.
- Guides: `docs/ACCESO-REMOTO.md` and `docs/REMOTE-ACCESS.md`.

## 3.9.4 — Store-ready website

- The website now includes **Terms, Refunds and Privacy** pages in Spanish and English (what Paddle and other stores
  ask for before approving a seller), linked from the footer. Seller name, country, contact and store come from
  `tools/build_site.py --owner --country --contact --store` or the repository variables `PADDESK_CONTACT` and
  `PADDESK_STORE`.

## 3.9.3 — Ready for GitHub

- **The design gallery works out of the box**: with no community URL set (or no internet), the editor shows the 15
  designs that ship with PadDesk; installers now include them.
- **Extended screen shows the first picture at once**: browsers paint an MJPEG frame only when the next one starts,
  so a still desktop used to appear after the 2-second keep-alive; the first frame is now sent twice.
- The website workflow takes the Pro price and checkout link from repository variables (`PADDESK_PRICE`,
  `PADDESK_BUY_URL`); the default store placeholder no longer points to Lemon Squeezy, which closed new sign-ups.
- PadDesk Pro: `tools/sales_to_licenses.py` turns a Paddle or Gumroad order export into licenses and ready-to-send
  emails; `docs/TIENDA.md` explains the store setup; CI runs the Pro tests against the public core.

## 3.9.2 — Ready to launch

- **New landing page** (`site_src/landing.html`, built by `tools/build_site.py`): Spanish/English, the live demo inside an
  iPad frame, the three hero uses, features, a compatibility table, free vs Pro (`--price`, `--buy`) and an FAQ.
- **Install guides** for non-technical people: `docs/INSTALAR.md` and `docs/INSTALL.md`, with what to do about Windows
  SmartScreen, macOS's “can't check for malicious software” (Sequoia and older), the Firewall and the tablet setup.
- **Design gallery**: 13 new ready-made designs (office, accounting, coding, streaming, study, design, remote work,
  music, video editing, presentations, writing, gaming and a big-button simple layout), 15 in total.

## 3.9.1 — Security hardening

A review found that a 4-digit PIN could be guessed in under two minutes by firing guesses in parallel, and that any
website could try (CORS was open to every origin). Fixed:

- **Global brute-force lock**: 10 wrong PINs in 10 minutes lock tablet access for 15 minutes, counted atomically for the
  whole agent (parallel guesses don't help); every new lock doubles up to 24 h until the right PIN is used. The computer
  shows an alert on the island and in the log with the address that tried; the editor shows the lock and can unlock it.
  The tablet keeps its saved PIN and retries by itself.
- **Only PadDesk pages on your network** can talk to the agent: internet origins are refused before the PIN is checked
  (and can't lock you out). Private IPs, `.local`, localhost and Tailscale/ZeroTier addresses are allowed.
- **No more 1234**: new installs get a random 6-digit PIN; the editor refuses weak PINs (under 6 digits or sequences)
  and shows a banner with “Generate a secure PIN” until it's changed. Diagnostics marks 1234 as a failure.
- `tests/test_security.py` replays the attack (from a website and from a program on the network, in parallel) and fails
  if the PIN could be found.

## 3.9.0 — Modes, battery care and a first-run tour

- **Automatic modes**: Work, Meeting, Home and Night (editable, up to 12). Each one decides which widgets show,
  which page of buttons opens, light/dark look and dimming. Triggers: On Air → app in front → away (presence) →
  days and hours (also across midnight). Pick one by hand in **More → Mode**; that lasts until the next automatic
  change or two hours. Off by default (🪄 Smart → Automatic modes).
- **Battery care**: a tablet plugged in 24/7 sits at 100% and wears its battery (old iPads can swell). PadDesk
  switches the charger's smart plug (Home Assistant) to keep it between 40–80%. Level from the tablet (Android;
  Safari on iPad can't read it), from any Home Assistant sensor, or a charge/rest schedule when there's no level.
  If the level stops arriving for 30 minutes the plug turns on, so the tablet never runs flat.
- **First-run tour on the tablet**: six short steps (island, pages, buttons, More, widget sizes), once per tablet;
  again from More → Show tour.
- Open sheets now sit above the night dimming, so they stay readable at night.

## 3.8.1 — Design pass (measured on an iPad-sized screen)

| | 3.8.0 | 3.8.1 |
|---|---|---|
| Dock height, landscape with Safari's bar (1024×690) | 38% | 28% |
| Widgets fully visible there | 2 of 8 | 5 of 8 |
| Touch targets under 44 px | 18 | 0 |
| Text under 12 px | 13 | 0 |
| Secondary text contrast (dark / light) | 3.4 / 3.1 : 1 | ≥ 4.5 : 1 |
| Emoji iOS 12 can't draw | 5 | 0 |

- **Compact dock**: page tabs are one row on top of the buttons instead of a tall column; the dock is more opaque
  and widgets now end above it instead of scrolling behind it (no more text showing through).
- **“More” button** with a grid of every tool, with names (trackpad, view windows, extended screen, window to iPad,
  gestures, files, meeting notes, On Air, bedside clock, my computers), replacing six tiny unlabeled icons.
- **Readable and touchable**: 44 px minimum for everything you tap, 12 px minimum text, lighter secondary gray.
- **Emoji for old iPads**: replaced 🧑‍💻 🩹 🪟 🪧 🪄 with ones iOS 12 can draw; `tools/check_emoji.py` and a test keep it
  that way; the editor warns if you pick an emoji an old iPad would show as a box.
- **Simple mode in the editor** (🙂 Simple / 🧰 Full, top right): new installs start in Simple, with the essential
  sections and button actions only.
- **Adaptive performance**: in “auto”, the panel measures once how smooth the tablet is and switches to the light
  look by itself if it can't keep up (iOS 12 tablets already used it).

## 3.8.0 — A panel that adapts to you

New editor section **🪄 Smart** with everything below.

- **“For you” tab** — the dock learns which buttons you press at each time of day (weekday/weekend) and shows them
  first. Stored only on your computer (`smart.json`), fades old habits, can be reset.
- **Automatic shortcuts per app** (Pro) — when the app in front has no page of yours, the dock shows a ready-made
  set for it: Teams, Zoom, Excel, Word, PowerPoint, Outlook, browsers, VS Code/Cursor, Explorer/Finder, Spotify,
  Slack, Discord, Photoshop, Figma, OBS, Notion. One click turns any of them into an editable page.
- **Window to the iPad** (Pro) — ⤵️ moves the window in front to the extended-screen monitor and ⤴️ puts it back
  (Windows; Mac with Accessibility). Also as a button action.
- **Presence** — the tablet's front camera notices when you arrive or leave: wakes the panel and greets you, pauses
  music, can lock the computer and run a routine. Pictures never leave the tablet (it only sends “arrived/left”).
  Needs the new **secure connection (https)**: PadDesk creates its own small certificate authority; install it on
  the tablet once (QR in the editor). Works in Safari (iOS 12 doesn't allow the camera from a home-screen app).
- **Gestures** — ✍️ draw ○ ✓ ∧ ∨ Z △ □ → ← ↑ ↓ M S L on the tablet to press the button you assigned.
- **Files** — send photos and files from the tablet to a folder on the computer (with progress), send text to the
  computer's clipboard (or paste it), and open files the computer leaves in “Para la tablet”. Off by default.
- **Macro recorder** — new action “Recorded macro”: record keys and clicks on the computer (F9 to stop), the button
  repeats them at 0.5×/1×/2×. Needs `pynput` (installed automatically; Accessibility permission on Mac).
- **Meeting copilot** (Pro) — when On Air turns on, take quick notes on the tablet (✅ agreement, ❗ to do,
  ❓ question), saved as Markdown in Documents/PadDesk/Reuniones. At the end, your AI adds a summary.
- **Share designs** — turn a page into a code, QR or `.paddesk` file and import other people's. Secrets (HTTP
  headers, plugin settings) are never exported; on import, buttons that run programs, call the internet or type
  into apps are left out unless you review and allow them. “Post to the community” opens a GitHub issue.
- **Home Assistant** — new “Home” widget and button action: lights, plugs, fans, scenes, scripts, covers. The token
  stays on the computer; the tablet can only toggle the devices you picked (locks and alarms are never allowed).
- Diagnostics: macros, presence and Home Assistant checks. Panel translations for pt/fr/de complete.

## 3.7.0 — Fluid extended screen (Pro)

- The extended screen is now a **PadDesk Pro** feature, and much smoother:
  - The picture arrives as a **continuous MJPEG stream** in a plain image: the tablet decodes each frame natively,
    with no request and no JavaScript per frame (before: one request per frame, about 5–10 fps).
  - New **capture engine** in Pro: fast grabs with `mss`, frames skipped when neither the screen nor the pointer
    changed, fast scaling, one capture shared by every tablet watching the same monitor.
  - **Picture modes**: ⚡ Fluid (up to 30 fps, 1024 px, default), ⚖️ Balanced (20 fps, 1280 px), 🔍 Sharp (12 fps, 1600 px).
  - **Responsive touch**: one input request in flight, newer moves replace waiting ones and scrolls add up, so the
    pointer follows your finger without lag building up. Frame-by-frame fallback for browsers without MJPEG.
  - The stream pauses when the tablet's screen goes off or the tab is hidden, and restarts by itself.
- Without Pro the editor shows the option locked, and the tablet endpoints refuse it.

## 3.6.0 — Floating dock and extended screen

- The shortcut buttons now live in a **floating dock** (glass, rounded, centered) and the widgets scroll behind it.
- **Buttons sized to the space**: new *Automatic* button size (the default) picks 1–3 rows and the biggest buttons
  that fit all of the page's shortcuts, in landscape and portrait. Small/Medium/Large still exist.
- **Extended screen**: show one of your computer's monitors on the tablet, with the live island on top and the
  dock of shortcuts always in view. Tap = click, long-press = right click, drag = drag, two fingers = scroll.
  Open it from the 🖥️ button, the island or a tablet profile (*Extended screen* mode). Off by default; touching it
  also needs the trackpad on. Pick the monitor, smoothness and quality in *Connection → Remote control*.
  Frames are only sent when the picture changes. For a monitor just for the tablet use a virtual display
  (Windows: *Virtual Display Driver*) or an HDMI dummy plug.
- Fix: the System widget's rings showed "undefined" since 3.3 (the alarm reused a function name). A test now
  catches duplicate function names in the panel.

## 3.5.0 — Widget sizes

- Every widget can be **small (1×1), wide (2×1), tall (1×2) or large (2×2)**.
- On the tablet: **long-press a widget** to resize it, iOS-style (it wiggles, pick a size, *Done*). The tablet can
  change only a widget's size, nothing else in the settings.
- In the editor: a size selector on each widget and a live preview of the tablet's layout.
- Bigger clock when wide or large; the weather shows 7 days when wide or large.

## 3.4.0 — Open core

- PadDesk is now **open core**: this repository (MIT) is complete on its own; **PadDesk Pro** is a separate package
  (`paddesk_pro`) activated with an offline license (Ed25519 signature, no internet or account).
- Pro features: AI actions and AI voice requests, automatic call detection, computer notifications, unlimited
  routines (free: 2), tablet profiles, work plugins (Power Automate, GitHub, Outlook VIP).
- Editor: *Connection → PadDesk Pro* card (buy, activate, remove), PRO badges and notes on Pro features.
- Diagnostics shows the Pro status. Demo mode shows every Pro feature.
- `CLA.md` for contributions. `.gitignore` keeps `paddesk_pro/`, `pro/` and `license.key` out of the public repo.

## 3.3.0 — Talk to it, share it, install it

- **Voice/text commands** from the island (keyboard dictation on iOS 12, Web Speech where available): built-in rules for
  mic/music/volume/DND/On Air/pages/routines/buttons/open apps, optional AI for free-form requests — limited to what's set up.
- **Computer notifications in the island** (Windows, read-only from the system notification database), open app on tap,
  private mode, allow/ignore lists.
- **Tablet profiles**: everything / buttons only / widgets only / **door sign** (Available · In a meeting · Focusing) /
  **bedside clock** with alarm; automatic offline clock with cached weather and agenda when the computer is off.
- **Official work plugins**: Power Automate flows (Azure CLI), GitHub pull requests, important unread email (Outlook/Mail).
  Plugin API: `api.setting()`, `api.get()`, `api.notify()`, `api.lang()`.
- **Themes**: 7 bundled, community themes, export/import.
- **Languages**: Portuguese, French and German for the panel (editor partially), `web/i18n/*.json` + `tools/i18n_status.py`.
- **First-run assistant** and **Diagnostics** page (checks every feature on the computer with a fix for each).
- **Installers**: Windows `PadDesk-Setup.exe` (Inno Setup, per-user, autostart and firewall options) and macOS `PadDesk.dmg`
  (menu-bar app, data in Application Support), built by the release workflow.
- Launch kit (`docs/LANZAMIENTO.md`), testing checklist (`docs/PRUEBAS.md`) and a 27 s promo video (`docs/promo.mp4`).
- Fix: the editor's QR code returned an error since 3.1.

## 3.2.0 — Live Island

- **Live Island + status bar**: a Dynamic Island–style pill that shows live activities (meeting soon with Join,
  On Air timer, AI progress and results, routines, timer, now playing, updates) and expands into a quick-actions hub.
- **On Air**: detects calls (Windows: microphone in use; Mac: calendar meeting + meeting app) and shows a full-screen sign
  with elapsed time and a mute button. Manual toggle and `onair_toggle` action.
- **AI actions** on copied/selected text (Anthropic or any OpenAI-compatible endpoint, incl. Ollama): paste, copy or show
  the result in the island. Editable prompts.
- **Routines** with time / app / On Air / startup / manual triggers, optional page switch; `routine` and `page` actions.
- **Screen Time** widget (per-app usage, week chart; local only, 30 days).
- **Trackpad & keyboard** (gestures, drag, scroll) and **live window mirroring** — both off by default.
- **Server-Sent Events** instead of polling (falls back automatically) and **lite mode** for old tablets.
- **Bonjour/mDNS**: `http://paddesk.local:8787`. **One-click updates** from GitHub Releases (source installs, keeps your data).
- **Live demo website** (`tools/build_site.py`, GitHub Pages workflow) and **setups showcase** (issue template).

## 3.1.0 — Everyday, Mac and community

- **macOS support**: `PadDesk.command` launcher, menu-bar icon, shortcuts via System Events, now playing from
  Spotify/Apple Music, macOS Calendar, Apple Reminders widget, Apple Shortcuts action, LaunchAgent autostart.
- **Cross-platform shortcuts**: `mod` means Ctrl on Windows and ⌘ on Mac; bundled packs use it.
- **Control Center widget**: mic, sound, Do Not Disturb, audio output picker, volume and brightness sliders.
- **Pages follow the active app** (per-page app list, editable in the editor; packs bring defaults).
- **New actions**: webhook (`http`), bring app to front (`focus`), next audio output, Do Not Disturb, monitor
  brightness, Apple Shortcut, plugin action; `text` can paste through the clipboard.
- **New widgets**: windows, clipboard, timer + stopwatch, exchange rates, PC screen thumbnail, reminders.
- **Plugins** (`plugins/*.py`) with actions and widgets, managed in *Editor → Extensions*.
- **Community gallery**: install packs from any `index.json`; `community/` folder with OBS and Zoom packs; CI validates packs.
- **Apple-style look**: iOS icon buttons, wallpapers (presets or your own image), glass effect.
- **Full screen**: ⛶ button on the panel, optional full screen on first tap, `manifest.json` for Android.
- **Backup / restore** of the whole setup from the editor.
- Everyday pack, Mac pack; Power BI widget is now optional (off by default, unchanged).
- CI runs on macOS too.

## 3.0.0 — PadDesk (first public release)

New name and open-source release (formerly a personal project called iPadBox).

- **Live-state buttons**: microphone / output mute toggles that reflect the real Windows state.
- **Mixer widget**: master, microphone and per-app volume sliders with mute.
- **Power BI widget**: last refresh status of chosen semantic models + refresh button (Azure CLI or Entra ID app sign-in).
- **Long press** second action and **folders** of buttons.
- **Packs gallery** (Teams, Windows, Audio, Browser, Productivity, Power BI) and page **export/import**.
- **Night screen** (dim by schedule) and **several PCs** from one tablet.
- **Spanish and English** in panel, editor and tray menu; starter pages created in the system language.
- **Demo mode** (`--demo`) with simulated data on any OS.
- Test suite, CI (Windows + Linux, ES5 check for the panel) and automatic `PadDesk.exe` builds on release.

## 2.x — iPadBox (private)

- Bento widget layout and compact button dock; keep-screen-on technique for iOS 12; visual editor;
  tray icon; QR pairing; agenda, music, weather, system and Pomodoro widgets.
