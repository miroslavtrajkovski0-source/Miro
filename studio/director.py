"""Voice director: decides HOW each sentence is performed, so the narration isn't flat.

For every sentence it picks a mood and turns it into Chatterbox settings:
  exaggeration (emotion intensity), cfg (pace/looseness), temperature, speed,
  and an optional non-verbal sound placed before or after the words:
  [gasp] [sigh] [chuckle] [laugh] [cough] [groan] [clear throat] [sniff]
Non-verbal sounds only exist in Chatterbox Turbo, so tagged sentences are voiced with Turbo,
cloned from a clip of the house voice (same timbre).

The beat can override anything:  "voice_fx": {"mood": "dramatic", "before": "gasp", "after": null}
and the scene gives context (a choking or pain shot makes a cough/groan natural).

    python -m studio.director episodes/<id>      # prints the performance plan (no audio)
"""
import json
import re
import sys
from pathlib import Path

MOODS = {
    # baseline "curious" = the house voice the user picked (cb_default_hype: exaggeration 0.95, cfg 0.3)
    #             exaggeration  cfg   temperature speed
    "calm":       (0.70,        0.42, 0.75,       0.97),
    "curious":    (0.95,        0.30, 0.80,       1.00),
    "excited":    (1.15,        0.28, 0.85,       1.00),
    "dramatic":   (1.30,        0.25, 0.85,       0.95),
    "scared":     (1.20,        0.28, 0.85,       0.97),
    "funny":      (1.05,        0.30, 0.90,       1.00),
    "serious":    (0.85,        0.40, 0.75,       0.95),
    "relieved":   (0.85,        0.38, 0.80,       0.98),
}
TAGS = {"gasp", "sigh", "chuckle", "laugh", "cough", "groan", "clear throat", "sniff", "shush"}

DANGER = re.compile(r"\b(burn|burns|hole|holes|emergency|surgery|tear|torn|stuck|dangerous|deadly|never|begging|"
                    r"pinch|pinched|drain cleaner|right away|hospital)\b", re.I)
EXCITE = re.compile(r"\b(wild|crazy|insane|huge|billions|seven|fun fact|in fact|gross)\b", re.I)
FUNNY = re.compile(r"(no problem|myth|just a little extra|snack|gross, right|no watermelon|tell me in the comments)", re.I)
RELIEF = re.compile(r"\b(harmless|totally fine|no big deal|completely fine|comes out|it's out)\b", re.I)
CALM = re.compile(r"\b(\d+|meters?|hours?|days?|protein|called|made of|usually|most)\b", re.I)


def plan_sentence(text, scene=None, stakes="low", prev_tags=()):
    """Return {"mood","exaggeration","cfg","temperature","speed","before","after"} for one sentence."""
    scene = scene or {}
    act = scene.get("act", "")
    t = text.strip()
    before = after = None
    if DANGER.search(t) and stakes != "low":
        mood = "dramatic"
    elif FUNNY.search(t):
        mood = "funny"
    elif RELIEF.search(t):
        mood = "relieved"
    elif t.endswith("?"):
        mood = "curious"
    elif t.endswith("!") or EXCITE.search(t):
        mood = "excited"
    elif CALM.search(t):
        mood = "calm"
    else:
        mood = "curious"
    # non-verbal sounds: sparing, and only where a person would really make them
    low = t.lower()
    if act == "pain" and "groan" not in prev_tags:
        before = "groan"
    elif act == "choke" and "cough" not in prev_tags:
        before = "cough"
    elif mood == "funny" and ("gross" in low or "myth" in low or "no problem" in low) and "chuckle" not in prev_tags:
        after = "laugh" if "gross" in low else "chuckle"
    elif mood == "relieved" and ("harmless" in low or "no big deal" in low) and "sigh" not in prev_tags:
        before = "sigh"
    elif re.match(r"(and once|then they find|did you know)", low) and "gasp" not in prev_tags:
        before = "gasp"
    ex, cfg, temp, speed = MOODS[mood]
    return {"mood": mood, "exaggeration": ex, "cfg": cfg, "temperature": temp, "speed": speed,
            "before": before, "after": after}


def plan_beat(beat, stakes="low"):
    """Sentence-by-sentence plan for a beat (respects beat["voice_fx"] overrides)."""
    parts = [p for p in re.split(r"(?<=[.!?])\s+", beat["say"].strip()) if p]
    fx = beat.get("voice_fx", {})
    out, used = [], []
    for i, p in enumerate(parts):
        pl = plan_sentence(p, beat.get("scene"), stakes, used)
        if fx.get("mood"):
            pl.update(zip(("exaggeration", "cfg", "temperature", "speed"), MOODS[fx["mood"]]), mood=fx["mood"])
        if i == 0 and "before" in fx:
            pl["before"] = fx["before"]
        if i == len(parts) - 1 and "after" in fx:
            pl["after"] = fx["after"]
        for k in ("before", "after"):
            if pl[k] and pl[k] not in TAGS:
                pl[k] = None
            if pl[k]:
                used.append(pl[k])
        out.append((p, pl))
    return out


def tagged(text, pl):
    """Text as Turbo reads it, with the non-verbal tags in place."""
    s = text
    if pl.get("before"):
        s = f"[{pl['before']}] " + s
    if pl.get("after"):
        s = s + f" [{pl['after']}]"
    return s


def main(argv=None):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from studio.config import load_episode
    ep = load_episode(Path((argv or sys.argv[1:])[0]))
    stakes_of = {}
    for i, ch in enumerate(ep.get("chapters", []), 1):
        stakes_of[f"c{i:02d}"] = ch.get("topic", {}).get("stakes", "low")
    moods = {}
    for bid, beat in ep["_beats"].items():
        for text, pl in plan_beat(beat, stakes_of.get(bid[:3], ep.get("topic", {}).get("stakes", "high"))):
            moods[pl["mood"]] = moods.get(pl["mood"], 0) + 1
            print(f"{bid} {pl['mood']:9s} ex={pl['exaggeration']:.2f} | {tagged(text, pl)}")
    print(json.dumps(moods))


if __name__ == "__main__":
    main()
