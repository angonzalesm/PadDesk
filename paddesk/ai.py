"""AI action settings shared by the free core and PadDesk Pro (prompts live in config.json).
The calls to the AI providers are part of PadDesk Pro (paddesk_pro.ai)."""
DEFAULT_PROMPTS = [
    {"id": "summary", "icon": "📝", "label": {"es": "Resumir", "en": "Summarize"},
     "prompt": "Resume el texto en 3 a 5 viñetas claras, en el mismo idioma del texto."},
    {"id": "translate", "icon": "🌐", "label": {"es": "Traducir", "en": "Translate"},
     "prompt": "Si el texto está en español, tradúcelo al inglés; si está en otro idioma, tradúcelo al español. "
               "Devuelve solo la traducción, conservando el formato."},
    {"id": "fix", "icon": "✍️", "label": {"es": "Corregir", "en": "Fix writing"},
     "prompt": "Corrige ortografía, gramática y puntuación sin cambiar el tono ni el idioma. Devuelve solo el texto corregido."},
    {"id": "email", "icon": "✉️", "label": {"es": "Correo formal", "en": "Formal email"},
     "prompt": "Convierte el texto en un correo profesional, cordial y breve, en el mismo idioma. "
               "Incluye saludo y despedida. Devuelve solo el correo."},
    {"id": "explain", "icon": "💡", "label": {"es": "Explicar", "en": "Explain"},
     "prompt": "Explica el texto (o el código) de forma simple, en 4 a 6 frases, en español."},
]
DEFAULT_AI = {"provider": "anthropic", "apiKey": "", "model": "claude-sonnet-5-5", "baseUrl": "", "prompts": DEFAULT_PROMPTS}
SYSTEM = ("You are a writing helper inside PadDesk. Follow the instruction exactly and reply ONLY with the "
          "resulting text: no preamble, no quotes, no explanations unless asked.")


def find_prompt(ai, pid):
    for p in ai.get("prompts") or []:
        if p.get("id") == pid:
            return p
    raise RuntimeError("Indicación de IA no encontrada / AI prompt not found: %s" % pid)


def label(p, lang="es"):
    v = p.get("label", "")
    return v.get(lang) or v.get("en") or "" if isinstance(v, dict) else v


