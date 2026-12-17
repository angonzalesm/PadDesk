# Contributing to PadDesk · Cómo contribuir

Thanks for helping! · ¡Gracias por ayudar! Issues and pull requests are welcome in **English or Spanish**.

## Run it locally

```bash
python -m pip install -r requirements-dev.txt
python PadDesk.py --demo          # simulated data, any OS, no keystrokes sent
```

- Panel: <http://127.0.0.1:8787/#k=1234> (default PIN `1234`)
- Editor: <http://127.0.0.1:8787/editor>

## Before opening a PR

```bash
python -m pytest -q tests
python tools/check_panel_es5.py   # needs Node.js; only if you touched web/panel.html
```

## Ground rules

- **`web/panel.html` must stay ES5.** It runs on iOS 12 Safari and old Android browsers:
  no `let/const`, arrow functions, template literals, `fetch`, `Promise`-only APIs, flex `gap`, `color-mix`…
  CSS variables and grid are fine. CI checks the JavaScript.
- **The tablet never decides what runs on the PC.** It sends only `{page, button, sub, hold}`;
  actions live in `config.json` on the PC. Keep it that way.
- **Editor/admin endpoints are localhost-only** (`_is_admin` in `paddesk/server.py`).
- Every user-facing text needs **Spanish and English** (`I18N` in `panel.html` and `editor.html`).
- Windows-only features must fail gracefully elsewhere and explain why (see `audio.py`, `media.py`).

## Adding a button pack (easiest first contribution)

Create `packs/<id>.json`:

```json
{
  "id": "obs",
  "icon": "🎬",
  "name": {"es": "OBS Studio", "en": "OBS Studio"},
  "description": {"es": "Escenas y grabación…", "en": "Scenes and recording…"},
  "page": {
    "name": {"es": "OBS", "en": "OBS"},
    "buttons": [
      {"label": {"es": "Grabar", "en": "Record"}, "icon": "⏺️", "color": "#d64545",
       "action": {"type": "keys", "keys": "ctrl+alt+r"}}
    ]
  }
}
```

`tests/test_config.py::test_packs_are_valid` validates every pack in both languages — add your id there.

## Adding a widget

1. Backend: a watcher class (see `weather.py`) and its data in `_state()` in `server.py`.
2. Defaults in `DEFAULT_WIDGETS` (`config.py`); hide secrets in `Config.public()`.
3. Panel: a template in `TPL` and an `upXxx()` updater in `panel.html` (ES5!).
4. Editor: settings in `widgetSettings()` and texts `wd.<type>` / `wd.<type>.d` in both languages.
5. Demo data in `demo.py` so it can be tried on any OS.

## Releases

Push a tag `vX.Y.Z`: GitHub Actions builds `PadDesk.exe` on Windows, smoke-tests it and attaches it to the release.

## Plugins

See [plugins/README.md](plugins/README.md). Keep plugins dependency-free when possible, never block in an action
for more than a few seconds, and don't send data off the computer without saying so in the plugin description.

## Community packs

Add your pack to `community/packs/` and list it in `community/index.json`. Use `mod+…` for Ctrl/⌘ shortcuts and
`"platforms"` when it only works on one OS. `python tools/check_packs.py` must pass.

## Testing on Mac

Mac code lives in `paddesk/platform_mac.py` and uses AppleScript (`osascript`). Please report the macOS version
you tested on in the PR.
