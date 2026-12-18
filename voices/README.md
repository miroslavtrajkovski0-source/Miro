# House voices (narration)

Chosen by miroslav on 2026-12-18 from the voice lab (release `voice-lab-3`).
Use these in every project unless told otherwise.

| | preset name | sounds like | settings |
|---|---|---|---|
| **Main** | `cb_default_hype` | Chatterbox built-in voice, extra dramatic | exaggeration 0.95, cfg_weight 0.3, temperature 0.8, seed 7 |
| Backup | `cb_default` | Chatterbox built-in voice, lively | exaggeration 0.65, cfg_weight 0.4, temperature 0.8, seed 7 |

Both use the **built-in voice of Chatterbox** (Resemble AI, MIT licence, free). No reference
clip is needed, and the voice is not a clone of a real creator.

## Where to find them

- Repo: https://github.com/miroslavtrajkovski0-source/Miro
- Presets: `voices/presets.json` (the `cb_default_hype` and `cb_default` entries)
- Engine code: `studio/tts.py` (class `Chatterbox`, `resolve_voice`)
- Samples to listen to: https://github.com/miroslavtrajkovski0-source/Miro/releases/tag/voice-lab-3
  (`02_cb_default_hype.mp3` = main, `01_cb_default.mp3` = backup)
- Make new samples: Actions -> **voice-lab** -> Run workflow (optional text, optional preset names)

## Use it in this repo

In `episodes/<id>/episode.json`:

```json
"voice": "preset:cb_default_hype"
```

`preset:cb_default` for the backup. With no `voice` key, the main voice is used.

## Use it in any other project (Python)

```bash
pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu
pip install chatterbox-tts==0.1.7
```

```python
import torch, torchaudio as ta
from chatterbox.tts import ChatterboxTTS

model = ChatterboxTTS.from_pretrained(device="cpu")    # or "cuda"
torch.manual_seed(7)                                   # same seed = same delivery
wav = model.generate(
    "This is what happens if you swallow gum.",
    exaggeration=0.95, cfg_weight=0.3, temperature=0.8,  # main voice
    # exaggeration=0.65, cfg_weight=0.4                  # backup voice
)
ta.save("line.wav", wav, model.sr)                     # 24 kHz
```

Tips:
- Voice **one sentence at a time** and join them with ~0.25 s of silence. It keeps the energy up
  and lets you sync captions.
- Re-seed (`torch.manual_seed(7)`) before every sentence so the voice stays consistent.
- On CPU, expect about 2-3 minutes per 12 s of speech. The model downloads from Hugging Face
  on first run (about 3 GB). Cache `~/.cache/huggingface`.
- Chatterbox adds an inaudible watermark (Resemble's Perth) to its output. That is normal.
- English only. (Chatterbox-Multilingual exists for other languages.)

## Rules

- Reference clips for cloning must be synthetic, your own voice, or clearly licensed.
  Never a real creator's or celebrity's voice.
