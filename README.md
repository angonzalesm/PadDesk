<div align="center">
  <img src="assets/icon.png" width="96" alt="PadDesk">
  <h1>PadDesk</h1>
  <p><b>Turn an old tablet into a modern touch panel for your PC or Mac.</b><br>
  Control Center, live widgets and a Stream Deck–style button dock. Local network only: no cloud, no accounts.</p>
  <p><a href="README.es.md">🇵🇪 Leer en español</a></p>
</div>

<img src="docs/panel-dark.png" alt="PadDesk panel">

<p align="center"><b><a href="https://USER.github.io/PadDesk/">▶ Try it live in your browser</a></b> (simulated data, nothing to install)</p>

PadDesk gives a second life to tablets that can no longer install new apps, like the
**1st-gen iPad Air (iOS 12)** or old Android tablets. The panel is a web page written for old
browsers (ES5, Safari 12), served by a small agent on your **Windows PC or Mac**.

## Features

| | |
|---|---|
| 🏝️ **Live Island** | A black island at the top, in the style of Dynamic Island, showing what's happening now: a meeting about to start, music, the timer, AI at work or a routine. Tap to expand it or for quick actions |
| 🔴 **On Air** | Detects your calls and turns the tablet into a red sign with the elapsed time and a mute button |
| ✨ **AI on what you copy** | Summarize, translate, fix or turn copied text into an email, and paste the result. Claude, OpenAI or local Ollama |
| ⚡ **Routines** | At a time, when an app opens, when a meeting starts or ends, or by hand: several automatic steps |
| ⏳ **Screen Time** | How long you use each app on your computer, today and this week |
| 🖱️ **Trackpad & live windows** | Use the tablet as a trackpad with gestures and a keyboard, or watch any window of your computer (optional) |
| ⭐ **A dock that knows you** | “For you” tab with the buttons you use at this time and, with Pro, ready-made shortcuts for the app in front (Teams, Excel, VS Code, Figma…) |
| ✍️ **Gestures** | Draw ○ ✓ → M… on the tablet to press a button without looking for it |
| 👁 **Presence** | The tablet's camera notices when you arrive or leave: wakes the panel, pauses music, locks the computer (pictures never leave the tablet) |
| 📁 **Files** | Move photos and files between tablet and computer, and text to the clipboard |
| 🌐 **Remote access, no middleman** | Use your panel from your phone when you’re away, straight to your PC: no accounts, no third-party servers. Pairing + PIN, encrypted and off by default ([guide](docs/REMOTE-ACCESS.md)) |
| 📱 **iPhone & Siri** | On iPhone the panel adapts by itself (portrait or landscape, around the Dynamic Island) and any button can be pressed with “Hey Siri”, the Action button or Back Tap ([guide](docs/IPHONE.md)) |
| ⏺ **Recorded macros** | Do something once on the computer and turn it into a button |
| 🏠 **Home Assistant** | Lights, plugs and scenes in a widget |
| 🔗 **Share designs** | Share a page as a code or QR; import the community's with a safety review |
| 🎛️ **Automatic modes** | Work, Meeting, Home and Night: the whole panel changes with the time, the app in front, a call, or when you leave |
| 🔋 **Battery care** | With a smart plug it keeps the tablet's battery between 40% and 80% so it doesn't wear out or swell |
| 📝 **Meeting copilot** ⭐ Pro | Quick notes during the call and an AI summary at the end |
| 🖥️ **Extended screen** ⭐ Pro | Show one of your monitors on the tablet and control it by touch, with the island and the floating dock of shortcuts always in view (optional) |
| 🎙️ **Talk to your computer** | “Mute the mic and go to the Teams page”: type or dictate in the island (works with the iPad keyboard’s dictation) |
| 🔔 **Notifications** | Teams, Outlook or WhatsApp alerts show up in the island; tap to open the app (Windows) |
| 🚪 **Door sign & bedside clock** | Per-tablet profiles: one iPad on the door (Available / In a meeting), another as a clock with an alarm, another with buttons only |
| 📊 **Work widgets** ⭐ | Official plugins: your Power Automate flows, GitHub pull requests and unread email from key people |
| 🎛️ **Control Center** | Microphone, sound, Do Not Disturb, audio output (speakers ↔ headphones ↔ HDMI), volume and brightness with iOS-style sliders |
| ⚡ **Pages follow your app** | Open Teams and the panel jumps to your Teams buttons; go back to Chrome and the browser page appears |
| 🧩 **Button dock** | Shortcuts (`mod` = Ctrl on Windows, ⌘ on Mac), media keys, open apps/sites, type or paste text, bring an app to the front, webhooks (Power Automate, Home Assistant, IFTTT), Apple Shortcuts, macros |
| 🔴 **Live state** | Mic, mute and Do Not Disturb buttons light up with the real state of the computer |
| 🪟 **Windows & clipboard** | Open apps to jump between; send text from the tablet to the PC and see what you copied last |
| ⏱️ **Utilities** | Timer and stopwatch, exchange rates, a thumbnail of your screen, weather, system, Pomodoro |
| 🎵 **Music & calendar** | Now playing with artwork (Spotify, Apple Music, any Windows app); Outlook, ICS or macOS Calendar with a **Join** button |
| ☑️ **Apple Reminders** | Your to-dos on the tablet; tap to complete (Mac) |
| 🍎 **Apple-style design** | Widgets in 4 sizes (long-press to resize), iOS-style icons, wallpapers (or your own photo), glass effect, light/dark mode |
| ⛶ **Full screen** | A ⛶ button on the panel, or automatic full screen on tap; from the Home Screen it opens with no bars |
| 🔌 **Plugins & gallery** | Add actions and widgets with one Python file; install community button packs from the editor |
| ☀︎ **Always-on screen** | Keeps old iPads awake (NoSleep technique) |
| 🖥️ **Multiple PCs · 🌎 English & Spanish** | Switch computers from the same tablet; bilingual panel and editor |

The **visual editor** runs on your computer: drag buttons, record shortcuts by pressing them, pick icons,
colors and wallpaper, assign apps to pages, enable plugins, back up your setup and scan a **QR code** to
connect the tablet without typing the PIN.

## Quick start

📘 **Step-by-step guide, including the Windows and Mac warnings:** [docs/INSTALL.md](docs/INSTALL.md)

### Windows
**Option A (recommended):** download **`PadDesk-Setup.exe`** from [Releases](../../releases): installer with shortcut, autostart and an optional firewall rule. A portable `PadDesk.exe` is there too. (SmartScreen: *More info → Run anyway*.)
**Option B:** install **Python 3.10+** (tick *"Add python.exe to PATH"*) and double-click **`PadDesk.bat`**.

### Mac
**Option A:** download **`PadDesk.dmg`** from [Releases](../../releases), drag PadDesk to Applications and open it with right-click → Open.

**Option B, from source:**
1. Install **Python 3.10+** from python.org.
2. Right-click **`PadDesk.command` → Open** (first run installs components).
3. macOS will ask for **Accessibility** (to send shortcuts) and **Automation** (Music, Calendar, Reminders). Grant them in *System Settings → Privacy & Security*.
4. Optional: `brew install switchaudio-osx brightness` to switch audio output and brightness.

The first time, an **assistant** walks you through language, a safe PIN, what you want on your panel and the QR code. If something doesn't work, **Editor → 🩺 Diagnostics** checks each feature and tells you how to fix it.

### Then, on the tablet
1. In the editor open **Connection**, generate a new **PIN** and click **Save changes**.
2. If the firewall asks, allow PadDesk on **private networks**.
3. Scan the **QR code**. For full screen: on iPad *Share → Add to Home Screen*; on Android *⋮ → Add to Home screen*. Or tap **⛶** on the panel.

No IP needed: on the iPad open **http://paddesk.local:8787** (Bonjour).

Just want a look? Try the [live demo](https://USER.github.io/PadDesk/) or run `python PadDesk.py --demo`.

## Live Island, On Air and AI

<img src="docs/island-ai.png" width="49%" alt="Island with an AI result"> <img src="docs/onair.png" width="49%" alt="On Air sign">

- **AI:** in *Editor → Automate → AI* paste your API key (or use Ollama on your computer, no key). Then on the tablet tap the island → ✨ and pick *Summarize*, *Translate*… You can also make buttons with the *AI* action.
- **On Air:** on Windows it turns on by itself when an app uses the microphone; on Mac, with your calendar meeting. There's a manual button in the island.
- **Routines:** in *Editor → Automate*. Example: “Start of day” at 8:30 on weekdays that opens Outlook and Teams and switches to your work page.
- **Updates:** in *Editor → Connection* set the GitHub repository and update with one click.

## Plugins

A plugin is a `.py` file in `plugins/` that adds actions or widgets:

```python
def register(api):
    api.info(name="Hello", version="1.0")

    @api.action("greet", label="Greet", fields=[{"key": "who", "label": "Who?"}])
    def greet(params):
        return "Hello " + params.get("who", "")
```

Enable it in **Editor → Extensions**. Two examples are included (water tracker and quote of the day); see
[plugins/README.md](plugins/README.md). Plugins run code on your computer: only install ones you trust.

## Community gallery

In **Editor → Extensions → Gallery** paste the URL of an `index.json` (e.g. this repo's
[`community/`](community) folder) to install packs with one tap. To publish yours, see
[community/README.md](community/README.md).

## Security

- PadDesk only listens on your local network. **Never expose port 8787 to the internet.**
- The tablet never sends commands, only "button 3 was pressed". The computer runs what **you** configured.
- The editor, plugins and settings only accept requests from the computer itself.
- The **screen** and **clipboard** widgets, the **trackpad**, **view windows** and **extended screen** give the tablet access to your computer: they're off by default; only enable them on a trusted network.
- The AI key stays on your computer and is never sent to the tablet. The text you process goes to the provider you choose.
- Use a PIN of 6+ digits. Details in [SECURITY.md](SECURITY.md).

## Troubleshooting

| Symptom | Fix |
|---|---|
| The tablet can't load the page | Firewall (private networks), network set to **Private**, same Wi‑Fi (not guest) |
| The iPad screen turns off | Auto-Lock to **Never**. Tap the panel once: ☀︎ should appear |
| An ✕ shows in full screen on iPad | That's iOS 12. Open the panel from the Home Screen icon instead |
| A shortcut does nothing on Mac | Grant **Accessibility** to Terminal/Python |
| "Do Not Disturb" doesn't change | Windows: beta (notification banners only). Mac: create the Shortcut named in *Widgets → Control Center* |
| Audio output won't switch | Windows: update `pycaw`. Mac: `brew install switchaudio-osx` |
| A widget shows no data | Editor → **Connection → Info** tells you what's missing |

## PadDesk Pro ⭐

PadDesk is free and open source (MIT). **PadDesk Pro**, a one-time purchase, adds what saves time when you work from home:

| Free | Pro ⭐ |
|---|---|
| Panel for any tablet, buttons, pages, packs and themes | Everything free, plus: |
| Live island, Control Center, widgets | AI on what you copy and free-form voice requests |
| “On Air” sign turned on by hand | Automatic call detection |
| 2 active routines | Unlimited routines |
| One layout for every tablet | Per-tablet profiles (door sign, bedside clock…) |
| Trackpad, live windows, basic voice commands | Computer notifications and work plugins |
| | Fluid extended screen (up to 30 fps) with the island and shortcuts in view |
| “For you” in the dock | Automatic shortcuts for 16 apps, window to iPad and meeting copilot |

The license is checked on your computer, with no internet or account. Activate it in *Editor → Connection → PadDesk Pro*.
Buying Pro keeps the free project alive.

## Themes and languages

Pick a theme in *Appearance → Themes* or export yours to share it (the community gallery accepts themes too).
The panel speaks **Spanish, English, Portuguese, French and German**; to add more, see `web/i18n/` and `python tools/i18n_status.py`.

## Setups gallery

How do you use PadDesk? Open an issue with the **📸 My setup** template and it shows up in [community/showcase](community/showcase).

## Contributing

Ideas, packs, plugins and fixes are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [contributor agreement](CLA.md). The easiest way to
start is contributing a **button pack** to [`community/packs/`](community/packs).

## License

[MIT](LICENSE). PadDesk is an independent project, not affiliated with Apple, Microsoft or Elgato.
"iPad", "Mac", "Apple Music" and "Dynamic Island" are trademarks of Apple Inc., mentioned only to describe compatibility.
