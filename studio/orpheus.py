"""Orpheus TTS (Canopy Labs, Apache 2.0, Llama-3.2-3B based) on CPU through llama.cpp.

Very human, emotional delivery with real non-verbal sounds written inline:
    <laugh> <chuckle> <sigh> <cough> <sniffle> <groan> <yawn> <gasp>
English voices: tara, leah, jess, leo, dan, mia, zac, zoe (built-in, nobody's clone).

The LM writes SNAC audio codes (7 tokens per 12 ms frame group); the SNAC 24 kHz decoder turns them
into audio. Runs in CI only (models come from Hugging Face, blocked in the sandbox).

    model:   ORPHEUS_GGUF (default: isaiahbjork/orpheus-3b-0.1-ft-Q4_K_M-GGUF)
"""
import os

import numpy as np

GGUF_REPO = os.environ.get("ORPHEUS_REPO", "isaiahbjork/orpheus-3b-0.1-ft-Q4_K_M-GGUF")
GGUF_FILE = os.environ.get("ORPHEUS_FILE", "orpheus-3b-0.1-ft-q4_k_m.gguf")
SR = 24000
START_HUMAN, END_TEXT, END_HUMAN, START_AI, START_SPEECH = 128259, 128009, 128260, 128261, 128257
END_SPEECH = 128258
AUDIO_BASE = 128266  # <custom_token_10>
VOICES = ["tara", "leah", "jess", "leo", "dan", "mia", "zac", "zoe"]


class Orpheus:
    def __init__(self, cfg=None):
        from huggingface_hub import hf_hub_download
        from llama_cpp import Llama
        import torch
        from snac import SNAC
        self.cfg = cfg or {}
        path = hf_hub_download(GGUF_REPO, GGUF_FILE)
        self.llm = Llama(model_path=path, n_ctx=8192, n_threads=os.cpu_count() or 4, verbose=False)
        torch.set_num_threads(os.cpu_count() or 4)
        self.torch = torch
        self.snac = SNAC.from_pretrained("hubertsiuzdak/snac_24khz").eval()
        self.sr = SR

    def _codes(self, text, voice, temperature, top_p, rep, seed):
        ids = ([START_HUMAN] + self.llm.tokenize(f"{voice}: {text}".encode(), add_bos=True, special=False)
               + [END_TEXT, END_HUMAN, START_AI, START_SPEECH])
        self.llm.reset()
        self.llm.set_seed(seed)
        out = []
        limit = 84 * (6 + len(text.split()) * 0.9) + 400  # ~84 tokens per second of audio
        for tok in self.llm.generate(ids, temp=temperature, top_p=top_p, top_k=40, repeat_penalty=rep, reset=True):
            if tok in (END_SPEECH, END_TEXT) or len(out) > limit:
                break
            if tok >= AUDIO_BASE:
                out.append(tok)
        n = len(out) // 7 * 7
        return [t - AUDIO_BASE - (i % 7) * 4096 for i, t in enumerate(out[:n])]

    def _decode(self, c):
        f = np.array(c).reshape(-1, 7)
        if f.size == 0 or f.min() < 0 or f.max() >= 4096:
            f = np.clip(f, 0, 4095)
        T = self.torch
        l0 = T.tensor(f[:, 0]).unsqueeze(0)
        l1 = T.tensor(f[:, [1, 4]].reshape(-1)).unsqueeze(0)
        l2 = T.tensor(f[:, [2, 3, 5, 6]].reshape(-1)).unsqueeze(0)
        with T.inference_mode():
            a = self.snac.decode([l0.long(), l1.long(), l2.long()])
        return a.squeeze().cpu().numpy().astype(np.float32)

    TAG = {"laugh": "laugh", "chuckle": "chuckle", "sigh": "sigh", "cough": "cough", "groan": "groan",
           "gasp": "gasp", "sniff": "sniffle", "clear throat": "cough", "shush": None}

    def create(self, text, voice=None, speed=1.0, lang=None, clause_pause=None, plan=None):
        c = self.cfg
        plan = plan or {}
        b, a_ = self.TAG.get(plan.get("before") or ""), self.TAG.get(plan.get("after") or "")
        text = (f"<{b}> " if b else "") + text + (f" <{a_}>" if a_ else "")
        speed = speed * (1.0 if plan.get("speed", 1.0) > 0.97 else 0.96)
        v = c.get("voice", "leo")
        tries = 0
        while True:  # a rare bad sample comes out empty or garbled-short: retry with another seed
            codes = self._codes(text, v, c.get("temperature", 0.6), c.get("top_p", 0.9),
                                c.get("repetition_penalty", 1.1), int(c.get("seed", 7)) + tries)
            dur = len(codes) / 7 / 12
            if dur > 0.25 * max(1, len(text.split())) or tries >= 2:
                break
            tries += 1
        a = self._decode(codes) if codes else np.zeros(SR // 2, np.float32)
        if abs(speed - 1.0) > 0.01:
            import librosa
            a = librosa.effects.time_stretch(a, rate=speed).astype(np.float32)
        from .tts import _voiced_span
        s0, s1 = _voiced_span(a, SR)
        pad = int(0.04 * SR)
        return a[max(0, int(s0 * SR) - pad): int(s1 * SR) + pad], SR
