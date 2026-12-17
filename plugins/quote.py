"""PadDesk example plugin: quote of the day (widget only, works offline)."""
import datetime

QUOTES = [
    ("Simplicity is the ultimate sophistication.", "Leonardo da Vinci"),
    ("Lo que se mide, se mejora.", "Peter Drucker"),
    ("Done is better than perfect.", "Sheryl Sandberg"),
    ("La mejor forma de predecir el futuro es crearlo.", "Peter Drucker"),
    ("Stay hungry, stay foolish.", "Stewart Brand"),
    ("Sin datos, solo eres otra persona con una opinión.", "W. Edwards Deming"),
    ("Make it work, make it right, make it fast.", "Kent Beck"),
]


def register(api):
    api.info(name="Quote of the day / Frase del día", version="1.0", author="PadDesk",
             description="Una frase distinta cada día · A different quote every day")

    @api.widget("today", title={"es": "💬 Frase del día", "en": "💬 Quote of the day"}, every=3600)
    def today():
        text, who = QUOTES[datetime.date.today().toordinal() % len(QUOTES)]
        return {"quote": text, "sub": "— " + who}
