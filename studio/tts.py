"""Narration (free, local, CPU). One WAV per beat + timing.json.

Two engines:
  * Kokoro (default): "voice": "am_fenrir*0.7+am_puck*0.3"
  * Chatterbox (Resemble AI, MIT, zero-shot cloning from a ~10 s reference clip):
      "voice": {"engine": "chatterbox", "ref": "voices/puck_ref.wav", "exaggeration": 0.7, "cfg": 0.35}
    "ref" is optional (built-in voice). Use only reference clips we have the right to use:
    synthetic voices (voices/*.wav made by studio.voicelab), our own recordings, or clearly
    licensed ones. Never a real creator's or celebrity's voice.

    python -m studio.tts episodes/<id>
"""
import argparse
import json
import os
import re
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from .config import load_episode

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")
SR = 24000
TAIL = 0.18  # breath after each beat, seconds


def ensure_models(model_dir):
    model_dir.mkdir(parents=True, exist_ok=True)
    for name in MODEL_FILES:
        dst = model_dir / name
        if not dst.exists():
            print(f"[tts] downloading {name}", flush=True)
            urllib.request.urlretrieve(MODEL_URL + name, dst)
    return [model_dir / n for n in MODEL_FILES]


def word_times(text, dur):
    """Approximate per-word timings by character weight (fallback when there is no audio)."""
    words = text.split()
    weights = [len(re.sub(r"\W", "", w)) + 1.5 + (2.0 if w[-1:] in ",.;:!?" else 0) for w in words]
    total = sum(weights) or 1
    t, out = 0.0, []
    for w, k in zip(words, weights):
        d = dur * k / total
        out.append({"w": w, "s": round(t, 3), "e": round(t + d, 3)})
        t += d
    return out


def _voiced_span(a, sr):
    """Start/end (seconds) of the audible part of a clip."""
    hop = int(sr * 0.01)
    x = a[: len(a) // hop * hop].reshape(-1, hop)
    rms = np.sqrt((x.astype(np.float64) ** 2).mean(axis=1))
    on = np.nonzero(rms > max(rms.max() * 0.05, 1e-4))[0]
    return (on[0] / 100, (on[-1] + 1) / 100) if len(on) else (0.0, len(a) / sr)


DEFAULT_VOICE = "preset:cb_default_hype"  # picked by the user 2026-12-18 (backup: preset:cb_default)


def resolve_voice(voice):
    """'preset:<name>' -> the matching entry of voices/presets.json (house voices)."""
    if isinstance(voice, str) and voice.startswith("preset:"):
        name = voice.split(":", 1)[1]
        presets = json.loads((Path(__file__).resolve().parent.parent / "voices" / "presets.json").read_text())
        p = next(x for x in presets if x["name"] == name)
        if p["engine"] == "kokoro":
            return p["voice"]
        return {k: v for k, v in p.items() if k not in ("name", "label", "ref_from")}
    return voice


class Chatterbox:
    """Same create() shape as kokoro_onnx.Kokoro so speak() works with either engine.

    With a director plan, every sentence gets its own emotion settings, and a sentence with a
    non-verbal sound ([gasp], [cough], [laugh]...) is voiced by Chatterbox Turbo, which is the only
    model that performs those tags. Turbo is cloned from a clip of the house voice itself."""

    HOUSE_REF_TEXT = ("Okay, so here's the crazy part. Your body is way smarter than you think, "
                      "and today we're finding out exactly what happens inside it.")

    def __init__(self, cfg, work_dir=None):
        import torch
        torch.set_num_threads(os.cpu_count() or 4)
        if cfg.get("model") == "turbo":
            from chatterbox.tts_turbo import ChatterboxTurboTTS as M
        else:
            from chatterbox.tts import ChatterboxTTS as M
        self.torch, self.cfg, self.work_dir = torch, cfg, Path(work_dir or ".")
        self.model = M.from_pretrained(device="cpu")
        self.sr = self.model.sr
        self._turbo = None
        ref = cfg.get("ref")
        if ref:
            self._prep(self.model, ref, cfg.get("exaggeration", 0.5))

    @staticmethod
    def _prep(model, ref, ex=0.5):
        try:  # Turbo's loudness normalisation hands float64 to the tokenizer on CPU
            model.prepare_conditionals(str(ref), exaggeration=ex, norm_loudness=False)
        except TypeError:
            model.prepare_conditionals(str(ref), exaggeration=ex)

    def turbo(self):
        """Turbo, cloned from a clip of the house voice (made once per episode, then reused)."""
        if self._turbo is None:
            import soundfile as _sf
            if self.cfg.get("model") == "turbo":
                self._turbo = self.model
                return self._turbo
            ref = self.work_dir / "house_ref.wav"
            if not ref.exists():
                a, sr = self._gen(self.model, self.HOUSE_REF_TEXT, {})
                _sf.write(ref, a, sr)
            from chatterbox.tts_turbo import ChatterboxTurboTTS
            self._turbo = ChatterboxTurboTTS.from_pretrained(device="cpu")
            self._prep(self._turbo, ref)
        return self._turbo

    def _gen(self, model, text, plan):
        c = {**self.cfg, **{k: v for k, v in plan.items() if v is not None}}
        self.torch.manual_seed(int(c.get("seed", 7)))
        kw = {"temperature": c.get("temperature", 0.8)}
        if model is not self._turbo:
            kw.update(exaggeration=c.get("exaggeration", 0.5), cfg_weight=c.get("cfg", 0.5))
        with self.torch.inference_mode():
            wav = model.generate(text, **kw)
        return wav.squeeze(0).cpu().numpy().astype(np.float32), model.sr

    def create(self, text, voice=None, speed=1.0, lang=None, clause_pause=None, plan=None):
        plan = dict(plan or {})
        tags = plan.pop("before", None), plan.pop("after", None)
        plan.pop("mood", None)
        speed = speed * plan.pop("speed", 1.0)
        a = None
        if any(tags):
            from studio.director import tagged
            try:
                a, sr = self._gen(self.turbo(), tagged(text, dict(zip(("before", "after"), tags))), plan)
            except Exception as e:  # never lose a line over a sound effect
                print(f"[tts] turbo failed ({e}); voicing without the sound", flush=True)
        if a is None:
            a, sr = self._gen(self.model, text, plan)
        if sr != self.sr:
            import librosa
            a = librosa.resample(a, orig_sr=sr, target_sr=self.sr).astype(np.float32)
        if abs(speed - 1.0) > 0.01:  # Chatterbox has no speed knob; stretch without pitch change
            import librosa
            a = librosa.effects.time_stretch(a, rate=speed).astype(np.float32)
        s0, s1 = _voiced_span(a, self.sr)  # trim model's leading/trailing silence
        pad = int(0.04 * self.sr)
        return a[max(0, int(s0 * self.sr) - pad): int(s1 * self.sr) + pad], self.sr


def speak(k, text, style, speed, lang, pauses, pitch=0.0, plans=None):
    """One sentence at a time, joined with a pause. Returns audio, sample rate and word timings.

    Kokoro can rush a short sentence that follows a longer one in the same batch; voicing each
    sentence alone avoids that, and because we know where every sentence lands, captions stay
    in sync (words inside a sentence are spread by length)."""
    parts = [p for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p]
    out, words, sr, t = [], [], 24000, 0.0
    for i, p in enumerate(parts):
        kw = {"plan": plans[i][1]} if plans else {}
        a, sr = k.create(p, voice=style, speed=speed, lang=lang, clause_pause=pauses["clause"], **kw)
        if pitch:  # brighter / younger timbre without changing timing
            import librosa
            a = librosa.effects.pitch_shift(a, sr=sr, n_steps=pitch).astype(np.float32)
        s0, s1 = _voiced_span(a, sr)
        for w in word_times(p, s1 - s0):
            words.append({"w": w["w"], "s": round(t + s0 + w["s"], 3), "e": round(t + s0 + w["e"], 3)})
        out.append(a)
        t += len(a) / sr
        if i < len(parts) - 1:
            out.append(np.zeros(int(pauses["sentence"] * sr), dtype=a.dtype))
            t += pauses["sentence"]
    return np.concatenate(out), sr, words


def voice_style(k, spec):
    """'am_michael' or a blend like 'am_fenrir*0.5+am_puck*0.5' (a new voice, not anyone's clone)."""
    if "+" not in spec and "*" not in spec:
        return spec
    total, acc = 0.0, None
    for part in spec.split("+"):
        name, _, w = part.partition("*")
        w = float(w or 1)
        v = k.get_voice_style(name.strip()) * w
        acc = v if acc is None else acc + v
        total += w
    return (acc / total).astype(np.float32)


MAX_HOLD = 0.7  # at most this much silence after a line, or the cut feels late


def beat_len(beat, speech):
    """min_dur gives an animation room to play out, but never more than MAX_HOLD of silence."""
    return max(speech, min(beat.get("min_dur", 0), speech + beat.get("hold", MAX_HOLD)))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--models", default=os.environ.get("KOKORO_DIR", "models"))
    a = ap.parse_args(argv)

    ep_dir = Path(a.episode)
    ep = load_episode(ep_dir)
    out = ep_dir / "build" / "audio"
    out.mkdir(parents=True, exist_ok=True)
    tim_path = out / "timing.json"
    timing = json.loads(tim_path.read_text()) if tim_path.exists() else {}
    voice, lang, speed = ep.get("voice", DEFAULT_VOICE), ep.get("lang", "en-us"), ep.get("speed", 1.08)
    voice = resolve_voice(voice)
    if isinstance(voice, dict) and voice.get("engine") == "orpheus":
        from .orpheus import Orpheus
        k, style = Orpheus(voice), None
        speed = voice.get("speed", 1.0)
        ep = {**ep, "pitch": 0}
        voice = json.dumps(voice, sort_keys=True)
    elif isinstance(voice, dict) and voice.get("engine") == "chatterbox":
        k, style = Chatterbox(voice, out), None
        speed = voice.get("speed", 1.0)  # Kokoro-era episode speed/pitch don't apply here
        ep = {**ep, "pitch": voice.get("pitch", 0)}
        voice = json.dumps(voice, sort_keys=True)
    else:
        from kokoro_onnx import Kokoro
        k = Kokoro(*map(str, ensure_models(Path(a.models))))
        style = voice_style(k, voice)
    pauses = ep.get("pauses", {"sentence": 0.22, "clause": 0.08})
    pitch = float(ep.get("pitch", 0))
    direct = type(k).__name__ in ("Chatterbox", "Orpheus") and ep.get("director", True)
    stakes_of = {f"c{i:02d}": ch.get("topic", {}).get("stakes", "low")
                 for i, ch in enumerate(ep.get("chapters", []), 1)}
    for bid, beat in ep["_beats"].items():
        text = beat["say"].strip()
        wav = out / f"{bid}.wav"
        sp = beat.get("speed", speed)  # a beat can slow down for a punchline
        plans = None
        if direct:
            from studio.director import plan_beat
            plans = plan_beat(beat, stakes_of.get(bid[:3], "high"))
            if [p for p, _ in plans] != [p for p in re.split(r"(?<=[.!?])\s+", text) if p]:
                plans = None  # sentence split mismatch: fall back to the plain voice
        key = f"{voice}|{sp}|{pitch}|{pauses}|{text}|{json.dumps(plans, sort_keys=True) if plans else ''}"
        if bid in timing and timing[bid].get("key") == key and wav.exists():
            speech_len = sf.info(wav).duration
            timing[bid]["dur"] = round(beat_len(beat, speech_len), 3)
            continue
        samples, sr, words = speak(k, text, style, sp, lang, pauses, pitch, plans)
        samples = np.concatenate([samples, np.zeros(int(TAIL * sr), dtype=samples.dtype)])
        sf.write(wav, samples, sr)
        dur = beat_len(beat, len(samples) / sr)
        timing[bid] = {"text": text, "key": key, "dur": round(dur, 3), "words": words}
        print(f"[tts] {bid} {dur:.2f}s", flush=True)
    tim_path.write_text(json.dumps(timing, indent=1))
    total = sum(timing[b]["dur"] for b in ep["_beats"])
    print(f"[tts] total narration {total / 60:.2f} min", flush=True)
    min_s = ep.get("min_seconds", 300 if len(ep.get("chapters", [])) >= 3 else 0)
    if total < min_s + 5:  # fail BEFORE hours of rendering, not in qc at the end
        raise SystemExit(f"[tts] FAIL: narration is {total:.0f}s, the long video needs >= {min_s}s. Add beats.")


if __name__ == "__main__":
    main()
