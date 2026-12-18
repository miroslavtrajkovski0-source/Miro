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
  "id": "slug", "title": "Question-style title?", "voice": "preset:cb_default_hype", "lang": "en-us", "speed": 1.0,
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
- `mood` for characters: happy | sad | shock (default follows the action). Characters blink, wave and squash on their own.
- `deco: false` hides the soft background shapes; `dof: false` / `fstop` control background blur.

Voices (Kokoro): am_michael, am_adam, am_eric, af_heart, af_bella, bm_george, bf_emma. `lang`: en-us / en-gb (also es, fr-fr, it, pt-br, hi, ja, cmn).

Music: by default an original loop is synthesised for every episode (`studio/music.py`, no samples, no licence needed). Tune it with `"music": {"bpm": 96, "key": "D", "mood": "curious|mystery|tense", "seed": 4}`. To use your own track instead, drop it into `episodes/<id>/` or `assets/music/` and check its licence allows YouTube use. It is looped and ducked under the voice automatically.

Shorts must stay under 60 s: pick a subset with `"short": {"title": "...", "beats": [1, 2, 3, 5]}` (1-based beat numbers within the chapter) and make sure the first beat works as an opener.

## Story mode (preferred since gum-test): real mini-stories in a furnished world
The person liked this much more than abstract clay scenes: a person in a furnished room, cause -> effect, x-ray and inside-the-body shots. Use `"scene": {"type": "shot", "shot": "<module>.<fn>", ...}`; shots live in `studio/shots/`. `studio/shots/swallow.py` is generic and reusable:
- `swallow.room` - `act`: swallow (tosses `item` into the mouth, gulp with throat bulge) | yawn_bug | relief | pain | worry; `person`: a-e.
- `swallow.xray` - `item`, `mode`: travel | stuck | pass | hold | two (two magnets).
- `swallow.inside` - `place`: stomach | gut | eso; `item`; `fx`: sprout | wither | digest_bug | current | burn | scratch.
- `swallow.lineup` - all items on the coffee table; `fx`: danger | none.
Items: gum, seed, bug, coin, bone, magnet, battery (`make_item`). Add a `CHECKS` table (or a function of the spec) for every new shot so the logic checker knows what must be on screen.

## Before the render
1. Hooks + titles: put a `topic` block on the episode and each chapter, run `python -m studio.hooks text episodes/<id>`, fill the optional fact keys (`habit`, `fact`, `bad_outcome`, `stat`, `mistake`, `impossible`) with TRUE facts only so the owner's 5 house tactics can be tried (I'm begging you to stop X / Why is nobody talking about X / Did you know X / This is how you <bad outcome> / Here's the thing about X), then use the best-scoring hook as each chapter's first line (it is also the Short's first second) and the best title for `upload.title`.
2. Voice: house voice `"voice": "preset:cb_default_hype"` (Chatterbox, chosen by the user 2026-12-18; backup `preset:cb_default`). See voices/README.md. Chatterbox runs in CI only (HF is blocked in the sandbox). Never clone a real person's voice. Per-beat `speed` slows punchlines. Short sentences, second person, ~200 wpm.
3. SFX per beat: `"sfx": [[0.35, "pop"], [0.52, "gulp"]]` (fraction of the beat or seconds) from `studio/sfx.py`: whoosh pop chew gasp gulp squish bubbles plop ding flush.
4. Music: `"music": {"mood": "playful", "volume": 0.2}`.
5. Logic checker: `python -m studio.inspect scenes episodes/<id>` and `--vertical`; fix every FAIL (the workflow refuses to render otherwise). After the render the workflow also runs `inspect video` (black/frozen frames, pace, speech-to-text) and the thumbnail bot (`thumbnail_text` on the episode: 2-4 words).
