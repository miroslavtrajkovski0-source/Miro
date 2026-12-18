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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default=LINES)
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default="build/voicelab")
    ap.add_argument("--models", default=os.environ.get("KOKORO_DIR", "models"))
    a = ap.parse_args(argv)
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
