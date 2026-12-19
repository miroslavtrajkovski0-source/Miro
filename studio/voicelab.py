"""Voice lab: audition narration voices side by side.

    python -m studio.voicelab [--text "..."] [--only name,name] [--out build/voicelab]

1. Makes synthetic reference clips (voices/<name>.wav) with Kokoro: brand-new voices that are
   nobody's clone, so we are free to use them as Chatterbox references.
2. Voices the same lines with every preset in voices/presets.json (Chatterbox and, for
   comparison, the current Kokoro voice) and writes one MP3 per preset plus one file with
   all of them in a row, separated by a short tick.

Reference rule: only synthetic clips, our own recordings, or clips with a licence that allows
voice cloning. Never a real creator's or celebrity's voice.
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from . import tts

ROOT = Path(__file__).resolve().parent.parent
VOICES = ROOT / "voices"
REF_TEXT = ("Okay, so here's something wild. Your stomach makes a brand new lining every few days! "
            "Isn't that crazy? Let's go inside and see how it actually works.")
LINES = ("Seven things you could swallow by accident. Some are totally harmless, "
         "and one of them can burn a hole in you in just two hours. "
         "Let's go from harmless, to emergency. "
         "This is what happens if you swallow gum.")
PAUSES = {"sentence": 0.26, "clause": 0.08}


def make_refs(presets, models):
    from kokoro_onnx import Kokoro
    need = {p["ref_from"]["name"]: p["ref_from"] for p in presets if p.get("ref_from")}
    need = {n: r for n, r in need.items() if not (VOICES / f"{n}.wav").exists()}
    if not need:
        return
    k = Kokoro(*map(str, tts.ensure_models(Path(models))))
    for name, r in need.items():
        a, sr, _ = tts.speak(k, REF_TEXT, tts.voice_style(k, r["kokoro"]), r.get("speed", 0.95),
                             "en-us", PAUSES, r.get("pitch", 0.0))
        sf.write(VOICES / f"{name}.wav", a, sr)
        print(f"[voicelab] reference {name}.wav {len(a) / sr:.1f}s", flush=True)


def voice_one(p, text, models):
    if p["engine"] == "kokoro":
        from kokoro_onnx import Kokoro
        k = Kokoro(*map(str, tts.ensure_models(Path(models))))
        return tts.speak(k, text, tts.voice_style(k, p["voice"]), p.get("speed", 0.93), "en-us",
                         PAUSES, p.get("pitch", 0.0))[:2]
    cfg = {kk: v for kk, v in p.items() if kk not in ("name", "label", "engine", "ref_from")}
    if p.get("ref_from"):
        cfg["ref"] = str(VOICES / f"{p['ref_from']['name']}.wav")
    elif cfg.get("ref"):
        cfg["ref"] = str(ROOT / cfg["ref"])
    return tts.speak(tts.Chatterbox(cfg), text, None, p.get("speed", 1.0), "en-us", PAUSES)[:2]


def loud(a, target=-16.0):
    rms = np.sqrt(np.mean(a ** 2)) + 1e-9
    a = a * (10 ** (target / 20) / rms)
    return np.clip(a, -0.98, 0.98).astype(np.float32)


def mp3(wav, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "160k", str(out)], check=True)


ORPHEUS_LINES = [
    "I'm begging you... never swallow these seven things.",
    "<gasp> Some are totally harmless. But one of them? It can burn a hole in you in just two hours!",
    "A bug flies right into your mouth. <cough> <cough> Gross, right? <laugh> But your body handles it like any other snack.",
    "Two tiny magnets find each other through your gut... <groan> and that's an emergency.",
    "<sigh> A couple of days later, it comes out the other end. Totally harmless.",
]


def orpheus_demo(voices, out):
    """Orpheus voices reading the same dramatic lines (with laughs, coughs, groans) for the user to pick."""
    import time
    from .orpheus import Orpheus
    out.mkdir(parents=True, exist_ok=True)
    notes = ["# Orpheus voices", "", "Lines:", ""] + [f"- {t}" for t in ORPHEUS_LINES] + [""]
    row, tick = [], (0.25 * np.sin(2 * np.pi * 1200 * np.arange(1440) / 24000)).astype(np.float32)
    k = None
    for i, v in enumerate(voices.split(","), 1):
        t = time.time()
        k = k or Orpheus({})
        k.cfg = {"voice": v}
        a, sr, _ = tts.speak(k, " ".join(ORPHEUS_LINES), None, 1.0, "en-us", {"sentence": 0.3, "clause": 0.08})
        a = loud(a)
        wav = out / f"{i:02d}_orpheus_{v}.wav"
        sf.write(wav, a, sr)
        mp3(wav, wav.with_suffix(".mp3"))
        wav.unlink()
        gap = np.zeros(int(0.8 * sr), np.float32)
        row += [tick, gap, a, gap]
        took = time.time() - t
        notes.append(f"{i}. **{v}** ({len(a) / sr:.1f}s audio, took {took / 60:.1f} min on CPU)")
        print(notes[-1], flush=True)
    sf.write(out / "all.wav", np.concatenate(row), 24000)
    mp3(out / "all.wav", out / "00_all_voices.mp3")
    (out / "all.wav").unlink()
    (out / "voicelab.md").write_text("\n".join(notes) + "\n")


def director_demo(episode, beats, out):
    """Same lines, before and after: A = flat house voice, B = directed performance + clarity EQ."""
    from .assemble import VOICE_CHAIN
    from .config import load_episode
    from .director import plan_beat, tagged
    ep = load_episode(Path(episode))
    presets = {p["name"]: p for p in json.loads((VOICES / "presets.json").read_text())}
    cfg = {k: v for k, v in presets["cb_default_hype"].items() if k not in ("name", "label", "engine")}
    out.mkdir(parents=True, exist_ok=True)
    k = tts.Chatterbox(cfg, out)
    stakes = {f"c{i:02d}": c.get("topic", {}).get("stakes", "low") for i, c in enumerate(ep["chapters"], 1)}
    rows = {"A": [], "B": []}
    notes = ["# Voice director test", "", "A = old flat voice, B = directed (emotion per line, sounds, clearer EQ)", ""]
    for bid in beats.split(","):
        beat = ep["_beats"][bid]
        plans = plan_beat(beat, stakes.get(bid[:3], "high"))
        a, sr, _ = tts.speak(k, beat["say"], None, 1.0, "en-us", PAUSES)
        b, _, _ = tts.speak(k, beat["say"], None, 1.0, "en-us", PAUSES, 0, plans)
        gap = np.zeros(int(0.6 * sr), np.float32)
        rows["A"] += [loud(a), gap]
        rows["B"] += [loud(b), gap]
        notes.append(f"- **{bid}**: " + " ".join(f"_({p['mood']})_ {tagged(t, p)}" for t, p in plans))
        print(notes[-1], flush=True)
    for name, r in rows.items():
        sf.write(out / f"{name}.wav", np.concatenate(r), sr)
    af = VOICE_CHAIN + ",loudnorm=I=-16"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / "A.wav"), "-af", "aresample=48000,loudnorm=I=-16",
                    "-b:a", "192k", str(out / "A_old_flat.mp3")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / "B.wav"), "-af", af,
                    "-b:a", "192k", str(out / "B_directed.mp3")], check=True)
    for name in rows:
        (out / f"{name}.wav").unlink()
    (out / "voicelab.md").write_text("\n".join(notes) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default=LINES)
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default="build/voicelab")
    ap.add_argument("--models", default=os.environ.get("KOKORO_DIR", "models"))
    ap.add_argument("--orpheus", default="", help="comma-separated Orpheus voices to audition")
    ap.add_argument("--director", default="", help="episode dir: A/B test of the voice director")
    ap.add_argument("--beats", default="h00b01,h00b02,c03b03,c05b07,c06b10,c01b12")
    a = ap.parse_args(argv)
    if a.orpheus:
        return orpheus_demo(a.orpheus, Path(a.out))
    if a.director:
        return director_demo(a.director, a.beats, Path(a.out))
    presets = json.loads((VOICES / "presets.json").read_text())
    if a.only:
        keep = set(a.only.split(","))
        presets = [p for p in presets if p["name"] in keep]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    make_refs(presets, a.models)
    sr_all, row, notes = 24000, [], ["# Voice lab", "", f"Lines: _{a.text}_", ""]
    tick = (0.25 * np.sin(2 * np.pi * 1200 * np.arange(int(0.06 * sr_all)) / sr_all)).astype(np.float32)
    for i, p in enumerate(presets, 1):
        try:
            audio, sr = voice_one(p, a.text, a.models)
        except Exception as e:  # one broken preset must not lose the others
            notes.append(f"{i}. **{p['name']}**: FAILED ({type(e).__name__}: {e})")
            print(f"[voicelab] {i:02d} {p['name']} FAILED: {e!r}", flush=True)
            continue
        audio = loud(audio)
        if sr != sr_all:
            import librosa
            audio = librosa.resample(audio, orig_sr=sr, target_sr=sr_all)
        wav = out / f"{i:02d}_{p['name']}.wav"
        sf.write(wav, audio, sr_all)
        mp3(wav, wav.with_suffix(".mp3"))
        wav.unlink()
        gap = np.zeros(int(0.7 * sr_all), np.float32)
        row += [tick, gap, audio, gap, gap]
        notes.append(f"{i}. **{p['name']}**: {p['label']} ({len(audio) / sr_all:.1f}s)")
        print(f"[voicelab] {i:02d} {p['name']} done", flush=True)
    sf.write(out / "all.wav", np.concatenate(row), sr_all)
    mp3(out / "all.wav", out / "00_all_voices.mp3")
    (out / "all.wav").unlink()
    (out / "voicelab.md").write_text("\n".join(notes) + "\n")
    print("\n".join(notes))


if __name__ == "__main__":
    main()
