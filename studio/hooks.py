"""Hook, title and thumbnail bots: write many candidates, score them, keep the best.

    python -m studio.hooks text  episodes/<id>      # hooks + titles -> build/hooks.md (+ build/hooks.json)
    python -m studio.hooks thumb episodes/<id>      # thumbnails from the finished video -> output/thumb_*.jpg

The episode describes each story in a "topic" block (on the episode and/or on each chapter):
    "topic": {"object": "gum", "verb": "swallow", "verb_past": "swallowed", "myth": "it stays inside you for seven years",
              "twist": "your body has a trick for it", "stakes": "low", "consequence": "it comes out the other end"}

What the scores reward comes from what is known to work for short explainers (no paid tools, no scraping):
  hooks  - under ~3 s spoken (<= 12 words), talks to "you", names the concrete thing in the first 5 words,
           opens a question without answering it, raises stakes, no warm-up filler ("hey guys", "today"),
           and the first shot shows the action being described;
  titles - 30-55 characters (not cut off on phones), the concrete object early, a question or a clear promise,
           at most one hype word, plain words (easy to read in a second);
  thumbs - readable at phone size (big 2-4 word text), strong contrast and colour, one clear subject, little clutter.
Each candidate gets the reasons for its score so a person can overrule the bot.

Hook formulas come from two places:
  * HOUSE formulas, the five tactics the channel owner knows work (2026-12-18):
    "I'm begging you to stop X", "Why is nobody talking about X", "Did you know <obscure fact>",
    "This is how you <get a bad outcome>", "Here's the thing about X". They get a bonus.
  * Patterns from the 21-formula hook bank of Jakeschincariol/youtube-agent-skill (MIT): statistic,
    mistake, contrarian flip, warning, clock, impossible, direct address, list. Re-written here as
    templates for "what happens if" explainers, with their "fails when" rules turned into checks.
Optional topic keys these need: habit ("swallowing your gum"), fact ("your stomach makes new
lining every few days"), bad_outcome ("burn a hole in your throat"), stat ("1 in 3 kids"),
mistake ("pulling a fish bone out with your fingers"), impossible ("a magnet can rip through your gut").
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np

FILLER = {"hey", "guys", "today", "video", "welcome", "basically", "so", "um", "okay", "ok", "alright"}
HYPE = {"insane", "crazy", "shocking", "unbelievable", "secret", "amazing", "terrifying", "deadly", "never", "actually"}
STAKES = {"never", "die", "dangerous", "deadly", "emergency", "hole", "burn", "stuck", "hospital", "bad", "worst"}
YOU = {"you", "your", "you're", "you'll", "you've"}


# ---------------------------------------------------------------- hooks

HOOK_FORMULAS = [
    # (id, template, delivery) - delivery = where the voice leans in and pauses
    ("promise", "This is what happens if you {verb} {a_object}.", {"emph": "{object}", "speed": 1.0}),
    ("already", "You just {verb_past} {a_object}. Here's what happens next.", {"emph": "{verb_past}", "speed": 1.02}),
    ("myth", "People say {myth}. Is that true?", {"emph": "true?", "speed": 0.98}),
    ("never", "Never {verb} {a_object}. Here's why.", {"emph": "Never", "speed": 0.96}),
    ("watch", "Watch what happens when you {verb} {a_object}.", {"emph": "{object}", "speed": 1.0}),
    ("body", "Your body does something weird when you {verb} {a_object}.", {"emph": "weird", "speed": 1.0}),
    ("clock", "You have about {clock} after you {verb} {a_object}.", {"emph": "{clock}", "speed": 0.96}),
    ("stuck", "What if {a_object} gets stuck inside you?", {"emph": "stuck", "speed": 1.0}),
    # house tactics (owner's proven five)
    ("begging", "I'm begging you, stop {habit}.", {"emph": "begging", "speed": 0.92, "pause_after": "you,"}),
    ("nobody", "Why is nobody talking about what {a_object} does inside you?", {"emph": "nobody", "speed": 1.0}),
    ("did_you_know", "Did you know {fact}?", {"emph": "know", "speed": 1.0, "rise": True}),
    ("bad_outcome", "This is how you {bad_outcome}.", {"emph": "how", "speed": 0.95}),
    ("bad_outcome_auto", "This is how {a_object} ends up stuck inside you.", {"emph": "stuck", "speed": 0.95}),
    ("heres_thing", "Here's the thing about {verb_ing} {a_object}.", {"emph": "thing", "speed": 0.97, "pause_after": "thing"}),
    # hook-bank patterns (MIT, youtube-agent-skill), adapted
    ("statistic", "{stat}. And most people have no idea.", {"emph": "{stat}", "speed": 0.95}),
    ("mistake", "You're probably {mistake}, and it's a mistake.", {"emph": "mistake", "speed": 0.98}),
    ("contrarian", "Everyone says {myth}. That's wrong.", {"emph": "wrong", "speed": 0.96}),
    ("impossible", "{impossible}. Sounds fake, right?", {"emph": "fake", "speed": 1.0}),
    ("direct", "If you've ever {verb_past} {a_object}, watch this.", {"emph": "watch", "speed": 1.0}),
]
HOUSE = {"begging", "nobody", "did_you_know", "bad_outcome", "bad_outcome_auto", "heres_thing"}
NEEDS_STAKES = {"begging", "bad_outcome", "bad_outcome_auto", "mistake", "impossible"}  # "warning" rule: reserve for real risk


def _fill(t, topic):
    obj = topic["object"]
    a_obj = topic.get("a_object") or (("an " if obj[:1] in "aeiou" else "a ") + obj if not topic.get("mass") else obj)
    vals = {"object": obj, "a_object": a_obj, "verb": topic.get("verb", "swallow"),
            "verb_past": topic.get("verb_past", "swallowed"), "myth": topic.get("myth", ""),
            "clock": topic.get("clock", ""), "verb_ing": topic.get("verb_ing") or _ing(topic.get("verb", "swallow"))}
    for key in ("habit", "fact", "bad_outcome", "stat", "mistake", "impossible"):
        vals[key] = topic.get(key, "")
    for key, v in vals.items():
        if "{" + key + "}" in t and not v:
            return None  # formula needs a fact we don't have: never invent one
    s = t.format(**vals)
    if topic.get("plural"):
        s = s.replace(" gets ", " get ").replace(" does ", " do ").replace(" ends up ", " end up ")
    return s[0].upper() + s[1:]


def _ing(v):
    if v.endswith("e") and not v.endswith("ee"):
        return v[:-1] + "ing"
    return v + "ing"


def score_hook(line, topic, first_shot_action=None, formula=None):
    words = re.findall(r"[\w']+", line.lower())
    why, sc = [], 40.0
    n = len(words)
    if n <= 9:
        sc += 15
        why.append(f"short ({n} words, ~{n / 3.3:.1f}s)")
    elif n <= 12:
        sc += 6
        why.append(f"ok length ({n} words)")
    else:
        sc -= 3 * (n - 12)
        why.append(f"too long ({n} words) - viewers swipe in ~2 s")
    if YOU & set(words[:3]) or words[0] in ("this", "watch", "never", "what", "why", "did", "here's", "i'm", "everyone", "if"):
        sc += 10
        why.append("opens straight on the viewer/the action")
    obj = topic["object"].lower().split()[-1]
    pos = next((i for i, w in enumerate(words) if w.startswith(obj)), None)
    if pos is not None and pos < 8:
        sc += 10
        why.append(f"names the {obj} early")
    elif pos is None:
        sc -= 10
        why.append("never names the object")
    if formula in HOUSE:
        sc += 8
        why.append("house tactic (proven on this channel's niche)")
    if formula in NEEDS_STAKES and topic.get("stakes", "low") == "low":
        sc -= 12
        why.append("warning-style hook on a harmless topic: only if it's played as a joke")
    if line.rstrip().endswith("?") or "what happens" in line.lower() or "here's why" in line.lower() or "next" in words[-2:] \
            or "the thing about" in line.lower() or "nobody" in words or "watch this" in line.lower():
        sc += 8
        why.append("opens a question it doesn't answer yet")
    st = STAKES & set(words)
    if st and topic.get("stakes", "low") != "low":
        sc += 8
        why.append("stakes: " + ", ".join(sorted(st)))
    elif st:
        sc -= 20
        why.append("scary words for a harmless topic (misleading - viewers feel tricked and leave)")
    nums = re.findall(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|hours?|minutes?|days?|years?)\b", line.lower())
    if nums:
        sc += 6
        why.append("specific number/time (" + " ".join(nums[:3]) + ")")
    vivid = {"burn", "hole", "rip", "tear", "pinch", "melt", "dissolve", "grow", "stuck"} & set(words)
    if vivid and topic.get("stakes", "low") != "low":
        sc += 5
        why.append("vivid picture: " + ", ".join(sorted(vivid)))
    if " these " in f" {line.lower()} " and ("ever" in words or "thing about" in line.lower()):
        sc -= 15
        why.append("reads oddly with a list topic")
    fl = FILLER & set(words)
    if fl:
        sc -= 15
        why.append("filler: " + ", ".join(sorted(fl)))
    hype = HYPE & set(words)
    if len(hype) > 1:
        sc -= 6 * (len(hype) - 1)
        why.append("too many hype words")
    if first_shot_action and first_shot_action in words:
        sc += 6
        why.append("matches what the first shot shows")
    return round(max(0, min(100, sc))), why


def hook_candidates(topic, first_shot_action=None, extra=()):
    out = []
    for fid, tmpl, deliv in HOOK_FORMULAS:
        line = _fill(tmpl, topic)
        if not line:
            continue
        d = {k: (_fill(v, topic) if isinstance(v, str) else v) for k, v in deliv.items()}
        sc, why = score_hook(line, topic, first_shot_action, fid)
        out.append({"formula": fid, "line": line, "score": sc, "why": why, "delivery": d})
    for line in extra:
        sc, why = score_hook(line, topic, first_shot_action)
        out.append({"formula": "custom", "line": line, "score": sc, "why": why, "delivery": {"speed": 1.0}})
    return sorted(out, key=lambda c: -c["score"])


# ---------------------------------------------------------------- titles

TITLE_FORMULAS = [
    "What Happens If You {Verb} {A_object}?",
    "What If You {Verb} {A_object}?",
    "Why You Should Never {Verb} {A_object}",
    "{A_object_cap} vs Your Body",
    "This Is What {A_object_cap} Does Inside You",
    "Can You Survive {Verb_ing} {A_object}?",
    "What {Verb_ing} {A_object} Does to Your Body",
]


def _title_fill(t, topic):
    obj = topic["object"]
    a_obj = topic.get("a_object") or (("an " if obj[:1] in "aeiou" else "a ") + obj if not topic.get("mass") else obj)
    verb = topic.get("verb", "swallow")
    ing = topic.get("verb_ing") or (verb[:-1] + "ing" if verb.endswith("e") else verb + "ing")
    cap = " ".join(w.capitalize() if w not in ("a", "an", "of") else w for w in a_obj.split())
    return t.format(Verb=verb.capitalize(), A_object=cap, A_object_cap=cap[0].upper() + cap[1:], Verb_ing=ing.capitalize())


def score_title(title, topic):
    sc, why = 50.0, []
    n = len(title)
    if 30 <= n <= 55:
        sc += 15
        why.append(f"{n} chars, fits on a phone")
    elif n < 30:
        sc += 5
        why.append(f"{n} chars, short (fine for Shorts)")
    else:
        sc -= (n - 55)
        why.append(f"{n} chars, gets cut off")
    words = re.findall(r"[\w']+", title.lower())
    obj = topic["object"].lower().split()[-1]
    pos = next((i for i, w in enumerate(words) if w.startswith(obj)), None)
    if pos is not None:
        sc += 10 if pos < 6 else 4
        why.append(f"object '{obj}' at word {pos + 1}")
    if title.endswith("?"):
        sc += 8
        why.append("question = curiosity gap")
    if YOU & set(words):
        sc += 6
        why.append("speaks to 'you'")
    hype = HYPE & set(words)
    if len(hype) > 1:
        sc -= 8
        why.append("hype overload")
    long_words = [w for w in words if len(w) > 10]
    if long_words:
        sc -= 4 * len(long_words)
        why.append("hard words: " + ", ".join(long_words))
    if title.isupper():
        sc -= 10
        why.append("ALL CAPS reads as spam")
    return round(max(0, min(100, sc))), why


def title_candidates(topic):
    seen, out = set(), []
    for t in TITLE_FORMULAS:
        s = _title_fill(t, topic)
        if s in seen:
            continue
        seen.add(s)
        sc, why = score_title(s, topic)
        out.append({"title": s, "score": sc, "why": why})
    return sorted(out, key=lambda c: -c["score"])


def text_main(ep_dir):
    ep = json.loads((ep_dir / "episode.json").read_text())
    report, res = ["# Hooks and titles", ""], {}
    topics = [("episode", ep.get("topic"))] + [(c.get("title", f"ch{i + 1}"), c.get("topic")) for i, c in enumerate(ep["chapters"])]
    for name, topic in topics:
        if not topic:
            continue
        hooks = hook_candidates(topic, topic.get("first_action"), topic.get("hooks", []))
        titles = title_candidates(topic)
        res[name] = {"hooks": hooks, "titles": titles}
        report += [f"## {name}", "", "| score | hook | why |", "|---|---|---|"]
        report += [f"| {h['score']} | {h['line']} | {'; '.join(h['why'])} |" for h in hooks[:5]]
        report += ["", "| score | title | why |", "|---|---|---|"]
        report += [f"| {t['score']} | {t['title']} | {'; '.join(t['why'])} |" for t in titles[:4]]
        report.append("")
    out = ep_dir / "build"
    out.mkdir(parents=True, exist_ok=True)
    (out / "hooks.json").write_text(json.dumps(res, indent=1))
    (out / "hooks.md").write_text("\n".join(report))
    print("\n".join(report))


# ---------------------------------------------------------------- thumbnails

def _font(size):
    from PIL import ImageFont
    for p in ("/usr/share/fonts/opentype/inter/InterDisplay-Black.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def frame_score(img):
    """How good a frame is as a thumbnail background: colourful, contrasty, one clear subject, little clutter."""
    from PIL import ImageFilter
    small = img.convert("RGB").resize((320, 180))
    a = np.asarray(small).astype(np.float32) / 255
    mx, mn = a.max(2), a.min(2)
    sat = float(((mx - mn) / (mx + 1e-6)).mean())
    lum = a @ np.array([0.299, 0.587, 0.114])
    contrast = float(lum.std())
    edges = np.asarray(small.convert("L").filter(ImageFilter.FIND_EDGES)).astype(np.float32) / 255
    clutter = float((edges > 0.25).mean())
    # one clear subject: the middle is busier/brighter than the border
    h, w = lum.shape
    centre = float(edges[h // 4: 3 * h // 4, w // 4: 3 * w // 4].mean() - edges.mean())
    bright = float(lum.mean())
    s = 40 * sat + 60 * contrast - 80 * max(0, clutter - 0.12) + 60 * centre - 60 * abs(bright - 0.45)
    return s, {"saturation": round(sat, 3), "contrast": round(contrast, 3), "clutter": round(clutter, 3),
               "focus": round(centre, 3), "brightness": round(bright, 3)}


def compose_thumb(bg, words, size=(1280, 720), accent=(255, 214, 0)):
    """Big outlined text (2-4 words), a punchy grade, and a soft vignette - readable at phone size."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
    img = bg.convert("RGB")
    W, H = size
    r = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * r + 0.5), int(img.height * r + 0.5)), Image.LANCZOS)
    x0, y0 = (img.width - W) // 2, (img.height - H) // 2
    img = img.crop((x0, y0, x0 + W, y0 + H))
    img = ImageEnhance.Color(img).enhance(1.35)
    img = ImageEnhance.Contrast(img).enhance(1.12)
    vig = Image.new("L", size, 0)
    ImageDraw.Draw(vig).ellipse((-W * 0.15, -H * 0.2, W * 1.15, H * 1.2), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(W // 10))
    img = Image.composite(img, Image.new("RGB", size, (0, 0, 0)), vig.point(lambda v: 90 + v * 165 // 255))
    d = ImageDraw.Draw(img)
    text = words.upper()
    fs = int(H * 0.2)
    font = _font(fs)
    while d.textlength(text, font=font) > W * 0.9 and fs > 40:
        fs -= 6
        font = _font(fs)
    tw = d.textlength(text, font=font)
    x, y = (W - tw) / 2, H * 0.06
    d.text((x, y), text, font=font, fill=accent, stroke_width=max(6, fs // 9), stroke_fill=(0, 0, 0))
    return img, fs / H


def thumb_main(ep_dir, n_frames=24):
    import subprocess
    from PIL import Image
    ep = json.loads((ep_dir / "episode.json").read_text())
    out = ep_dir / "output"
    src = out / "long.mp4"
    if not src.exists():
        raise SystemExit("no output/long.mp4 yet")
    tmp = ep_dir / "build" / "thumb_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                               capture_output=True, text=True).stdout)
    frames = []
    for i in range(n_frames):
        t = dur * (i + 0.5) / n_frames
        f = tmp / f"f{i:02d}.jpg"
        # frames come from the clean edit (no captions) when it exists
        clean = ep_dir / "build" / "edit" / "long" / "video.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(clean if clean.exists() else src),
                        "-frames:v", "1", str(f)], check=True)
        s, feats = frame_score(Image.open(f))
        frames.append((s, t, f, feats))
    frames.sort(key=lambda x: -x[0])
    texts = ep.get("thumbnail_text") or [ep.get("topic", {}).get("object", ep["title"]).upper() + "?!"]
    report = ["# Thumbnails", "", "| file | background at | text | score | why |", "|---|---|---|---|---|"]
    made = []
    for k, (s, t, f, feats) in enumerate(frames[:3]):
        for j, words in enumerate(texts[:2]):
            img, text_h = compose_thumb(Image.open(f), words)
            phone = img.resize((168, 94))
            legible = text_h * 94 >= 12  # text at least ~12 px tall on a phone search result
            score = s + (15 if legible else -30) + (6 if len(words.split()) <= 3 else 0)
            name = f"thumb_{k + 1}{'ab'[j]}.jpg"
            img.save(out / name, quality=90)
            phone.save(ep_dir / "build" / f"phone_{name}")
            made.append((score, name))
            report.append(f"| {name} | {t:.1f}s | {words} | {score:.0f} | {feats}, text {text_h * 94:.0f}px on phone |")
    made.sort(key=lambda x: -x[0])
    report += ["", f"**Pick: {made[0][1]}**"]
    (out / "thumbnails.md").write_text("\n".join(report) + "\n")
    print("\n".join(report))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["text", "thumb"])
    ap.add_argument("episode")
    a = ap.parse_args(argv)
    (text_main if a.mode == "text" else thumb_main)(Path(a.episode))


if __name__ == "__main__":
    main()
