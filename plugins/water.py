"""PadDesk example plugin: water tracker.

Adds an action "+1 glass" (use it on a button) and a widget with today's count.
Copy this file as a starting point for your own plugin. Enable it in the editor (Extensions).
"""
import datetime
import json
import os

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "water_state.json")


def _load():
    today = datetime.date.today().isoformat()
    try:
        with open(STATE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    if d.get("day") != today:
        d = {"day": today, "glasses": 0}
    return d


def _save(d):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(d, f)


def register(api):
    api.info(name="Water tracker / Agua", version="1.0", author="PadDesk",
             description="Cuenta vasos de agua al día · Counts glasses of water per day")

    @api.action("add", label={"es": "+1 vaso de agua", "en": "+1 glass of water"},
                fields=[{"key": "goal", "label": {"es": "Meta diaria", "en": "Daily goal"}, "default": "8"}])
    def add(params):
        d = _load()
        d["glasses"] += 1
        d["goal"] = int(params.get("goal") or d.get("goal") or 8)
        _save(d)
        return d["glasses"]

    @api.action("reset", label={"es": "Reiniciar contador", "en": "Reset counter"})
    def reset(params):
        _save({"day": datetime.date.today().isoformat(), "glasses": 0})
        return 0

    @api.widget("today", title={"es": "💧 Agua hoy", "en": "💧 Water today"}, every=5)
    def today():
        d = _load()
        goal = int(d.get("goal") or 8)
        return {"big": "%d / %d" % (d["glasses"], goal), "sub": "💧" * min(d["glasses"], 12) or "—",
                "progress": min(1.0, d["glasses"] / float(goal))}
