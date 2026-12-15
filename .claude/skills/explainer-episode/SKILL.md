---
name: explainer-episode
description: Write a new 3D explainer episode (episode.json) for this repo from a topic - a 5-8 minute long video plus Shorts - and start the cloud render.
---

# Writing an episode

Goal: a fast, curious, 3D-animated explainer in our own toy-clay look. Long video 5-8 minutes (16:9) plus 3-5 Shorts (9:16) cut from it. Original look and writing only: never use another creator's name, characters, logo, intro or catchphrases.

## Steps
1. Pick the topic and research it. Every number in the script needs a real source; prefer "about", "around", "studies suggest" over exact claims you can't back up. Put the sources in `episodes/<id>/sources.md`.
2. Write `episodes/<id>/episode.json` (schema below). Target **850-1100 words** of narration: at speed 1.0 the Kokoro voice reads ~160 words/min, so this lands at 5.3-7 min.
3. Structure:
   - `hook`: 2-4 beats, the question plus the stakes, under 15 s.
   - 5-7 `chapters` of 45-75 s, each one a step further ("hour 1", "day 3", "the record", ...). End each chapter on a small cliffhanger line.
   - Mark 3-5 chapters with `"short": {"title": "..."}`. Those chapters must make sense on their own: start with a punchy question line, stay under 60 s.
4. Beats: one sentence of 6-22 words each, 2-6 s. Change the scene type or camera every beat. Put 1-2 key words in `emph` (shown in yellow in captions).
5. Run locally to check length: `python -m studio.tts episodes/<id>` prints the total. Fix until the total is >= 5:00.
6. Commit, push, then start the workflow: Actions -> render-episode -> Run workflow (episode=<id>, quality=draft first, then final).

## episode.json
```json
{
  "id": "slug", "title": "Question-style title?", "voice": "am_michael", "lang": "en-us", "speed": 1.0,
  "quality": "final",
  "palette": {"bg": "#1d3557", "floor": "#264b73", "accent": "#ffd166"},
  "upload": {"title": "...", "description": "...", "tags": ["..."]},
  "hook": [ BEAT, ... ],
  "chapters": [ {"title": "...", "short": {"title": "..."}, "beats": [ BEAT, ... ]} ]
}
```
BEAT = `{"say": "...", "emph": ["word"], "scene": SCENE}`

SCENE fields (all optional except `type`):
- `type`: `hero` (one object), `xray` (outer shell fades as camera dives in; best with `cell`), `swarm` (many copies flying out; `count`, `item_scale`), `big_text` (`text`), `count` (number counts up; `to`, `from`, `prefix`, `suffix`), `compare` (`left`, `right` sub-specs each with `preset`, `scale`, `color`), `character` (toy bean person; `action`: jump | shake | fall; optional `prop` preset).
- `preset`: planet (`ring`, `color2`), heart, cell, bacteria, coin (`symbol`), rocket, drop, bean, tree, building, brain, box.
- Or `objects`: custom model from primitives `[{"kind": "sphere|cube|cylinder|cone|torus|ico|blob|text", "loc": [x,y,z], "scale": [..], "rot": [..], "color": "#hex"}]`, about 2 units tall, centred on 0.
- `camera`: push_in | pull_out | orbit | dolly | xray | static. Every beat starts with a fast whip-in.
- `color`, `scale`, `bg`, `floor_color`, `label` (on-screen callout box), `distance`, `angle`, `height`.

Voices (Kokoro): am_michael, am_adam, am_eric, af_heart, af_bella, bm_george, bf_emma. `lang`: en-us / en-gb (also es, fr-fr, it, pt-br, hi, ja, cmn).

Music: drop a royalty-free track into `episodes/<id>/` or `assets/music/` (e.g. from the YouTube Audio Library). It is looped and ducked under the voice automatically.
