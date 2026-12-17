# Community packs · Packs de la comunidad

This folder is PadDesk's **community gallery**. The editor (Extensions → Community gallery) reads
`index.json` from its raw GitHub URL, e.g.
`https://raw.githubusercontent.com/<user>/PadDesk/main/community/index.json`.

## Share your pack / Comparte tu pack

1. In the editor, go to **Buttons → ⬇ Export page** (or write the JSON by hand — see `packs/obs.json`).
2. Translate the labels if you can: `"label": {"es": "Grabar", "en": "Record"}`.
3. Prefer `mod+...` for shortcuts that use Ctrl on Windows and ⌘ on Mac. Add `"platforms": ["windows"]` or `["mac"]` if it only works on one.
4. Put the file in `community/packs/` and add an entry to `index.json`.
5. Open a pull request. CI validates every pack automatically.

Packs must not contain `cmd` actions that download or run software, and must not contain personal data (PINs, URLs with tokens).
