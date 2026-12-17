# Plugins

Drop a `.py` file here to add **actions** (for buttons) and **widgets** to PadDesk,
then enable it in the editor → **Extensions**. See `water.py` and `quote.py`.

Plugin widgets can return any of these shapes:

| Shape | Looks like |
|---|---|
| `{"big": "8 / 8", "sub": "text", "progress": 0.5}` | Big number with optional progress bar |
| `{"quote": "text", "sub": "— author"}` | Quote card |
| `{"items": [{"icon": "✅", "label": "Build", "value": "OK", "color": "#2f9e6e"}]}` | List |

⚠️ Plugins run with the same permissions as PadDesk. Only install plugins you trust.
