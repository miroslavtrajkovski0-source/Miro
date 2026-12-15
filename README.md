# Miro – besplatni 3D explainer studio

Pravi **duge videe (5–8 min, 16:9)** i **Shortove (9:16)** u 3D "clay toy" explainer stilu: brz ritam, kamera stalno u pokretu, veliki titlovi, zvučni efekti. Sve je besplatno: Blender (Cycles), Kokoro glas, ffmpeg. Render ide u oblaku na GitHub Actions (do 20 mašina paralelno), tako da tvoj PC ne radi ništa.

## Kako napraviti video

1. Napiši epizodu: `episodes/<ime>/episode.json` (Claude Code to radi sam preko skill-a `explainer-episode`, samo mu daj temu).
2. Na GitHub-u: **Actions → render-episode → Run workflow**.
   - `episode`: ime foldera (npr. `never-sleep`)
   - `quality`: `draft` za brzu probu (480p), `final` za objavu (1080p)
   - `shorts`: `yes`
3. Kad se završi (~30–60 min za `final`), videi su u **Releases** (direktan .mp4 download) i kao artifact `videos-<ime>`.

Šta dobiješ:
- `long.mp4` – dugi video sa poglavljima
- `short01.mp4` … – vertikalni Shortovi iz označenih poglavlja
- `package.md` – naslovi, opis sa vremenskim oznakama poglavlja, tagovi
- `qc.txt` – provera (dužina ≥ 5:00, rezolucija, tišine)

## Muzika
Svaka epizoda automatski dobija originalnu pozadinsku muziku koju program sam generiše (`studio/music.py`), pa nema problema sa autorskim pravima. Ako hoćeš svoju, stavi je u `episodes/<ime>/` ili `assets/music/` (proveri da licenca dozvoljava YouTube). Muzika se automatski ponavlja i utišava ispod glasa.

## Lokalno (opciono, sporo na slabom PC-u)
```
pip install -r requirements-voice.txt -r requirements-render.txt
python -m studio.tts episodes/never-sleep
python -m studio.render episodes/never-sleep --part ch01 --quality draft
python -m studio.assemble episodes/never-sleep --quality draft --only long
```

## Struktura
- `studio/scenes.py` – biblioteka 3D scena (7 tipova, 12 modela, pokreti kamere)
- `studio/tts.py` – naracija (Kokoro, lokalno, bez ključa)
- `studio/plan.py` – deli render na paralelne poslove
- `studio/render.py` – Blender render po kadrovima
- `studio/assemble.py` – montaža: titlovi, SFX, muzika, glasnoća −14 LUFS
- `studio/qc.py`, `studio/package.py` – provera i paket za upload
