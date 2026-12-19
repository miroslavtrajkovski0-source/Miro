# Mistakes log: read before every job, add to it after every mistake

Each entry: what went wrong -> the rule that prevents it. Newest at the bottom of each section.

## Story and content
- v1 was abstract clay shapes and "a random chicken", with no meaning -> every shot shows a real
  cause -> effect mini-story with humans in a furnished, semi-realistic world.
- Hook was weak ("terrible") -> run `python -m studio.hooks text` and use the top hook. Always try
  the owner's 5 house tactics. Fact keys must be TRUE; never invent a fact to fit a formula.
- Scary hook on a harmless topic feels like a trick -> "never/begging/bad outcome" only for real risk.

## Voice and audio
- Kokoro voices were judged "terrible" -> house voice is Chatterbox `preset:cb_default_hype`
  (backup `preset:cb_default`). See voices/README.md. Never clone a real creator's voice.
- Kokoro rushed or swallowed a short sentence after a long one in the same batch -> voice ONE
  sentence at a time and join with a pause (studio/tts.py speak()).
- Music felt weird -> mood "playful", volume ~0.22, ducked under the voice.
- 2-3.6 s of silence before some cuts (min_dur longer than the line) -> keep min_dur at most
  speech + 0.6 s; inspect.py warns about "silence before the cut".
- Whisper "missed words" at chapter openers were the whoosh SFX covering the first word -> keep the
  whoosh before the first word (t <= 0.02) and quieter.

## Animation and rig (Blender 5, MakeHuman rig)
- key_pose() forces QUATERNION rotation; Euler keys on the jaw never played -> key the jaw (and
  every bone) in quaternions (`_jaw` in shots/gum.py).
- Blender 5 slotted actions: copying `animation_data.action` or reading `action.fcurves` fails ->
  use COPY_LOCATION/COPY_ROTATION constraints to make things follow each other.
- IK hand-to-mouth looked broken -> toss the item in an arc into the open mouth instead.
- Throat bulge invisible: empty in the wrong place, strength too low -> neck03 -> neck01, offset
  forward 0.055, strength 0.06, Displace right after the Armature modifier.
- Linear/constant keys look robotic -> every key uses Bezier with ease in/out (studio/anim.py).

## Look and materials
- Mirror-like metal reflected the pink gut and vanished -> metals roughness >= 0.35 plus a hint of
  emission or a rim light when inside the body.
- Opaque organs hid the item in x-ray shots -> glassy() organs (transparent mix) in x-ray.
- Voronoi SMOOTH_F1 in a bump node made the intestine shot 60 s/frame -> F1 voronoi, no subsurface
  (16 s/frame). Check s/frame on one frame before any full render.
- Crew-neck collar edge was jagged -> neck cut rule in human.py (do not simplify it).

## Checks and tooling
- Prefix matching in the checker ("gum" matched "gum_pack") -> match exact names or "name.NNN".
- Objects embedded in another counted as hidden -> a first ray hit on the object itself = visible.
- Items off-screen in 9:16 -> camera aim follows the item; run `inspect scenes --vertical` too.
- Whisper in CI crashed on av.open -> feed it 16 kHz numpy samples.
- voice-lab first run: ffmpeg missing on the runner -> apt-get install ffmpeg in every job that encodes.
- Chatterbox Turbo on CPU: float64 from loudness normalisation crashed the tokenizer ->
  prepare_conditionals(..., norm_loudness=False). One bad preset must not kill a batch (try/except).
- Render workflow grepped episode.json for "chatterbox" and missed `preset:` voices -> resolve the
  voice with tts.resolve_voice() before deciding what to install.

## Network and environment
- huggingface.co and archive.org are blocked in the sandbox -> models that need HF run only in
  GitHub Actions. Never proxy a blocked host through Actions to bring files back.
- PC folder ~/Animacije-videi: access was denied -> don't ask again.

## 2026-12-18 polish pass
- Eyebrows painted face-by-face looked like blocky lightning bolts -> shader brows from a "rest"
  attribute (human._brow_shader): soft arch, hair streaks, follow the face.
- Blinks: orbicularis03.L/R local X +35 deg closes the eye fully, -35 widens it (tested on renders).
  When testing a pose by hand, clear the rig's animation first or the keys overwrite it.
- Hair particles inside the x-ray glass head looked spooky -> set_xray() hides particle systems.
- swallow-7 episode.json is hand-edited after make_episode.py (new hooks/openers): don't regenerate
  it from the script without porting the edits.
- A push failed (RPC disconnect) and a render was dispatched on the OLD commit -> before every
  dispatch, check that remote main's sha equals the local HEAD (gh api repos/.../commits/main).
- Swallow looked like teleportation: the item flew to the REST-pose mouth while the head was
  tilted back, then was scaled to 0 in 2 frames -> pose the body first, aim the throw at the POSED
  mouth (frame_set + G._mouth), let the item drop past the lips into the mouth, close the jaw on it,
  hide it only after the lips shut (hide_render key), never scale things away.
- A light parented to a flying item lit the face orange when it got close -> fade it out ~10 frames
  before it reaches the face.
- The first frame showed hips because the hand only came up later -> the starting pose must already
  be "ready" on frame 1 (the camera aims at the item from frame 1).
- Mouth-corner bones (oris03/06/07) barely move this rig's skin: no smiles. Expressions use lids,
  oris04 (lip tension), jaw and shader brows (studio/anim.py EXPRESSIONS).
- Chatterbox reads faster than Kokoro and the 0.7 s hold cap removed the long pauses, so the long
  video came out 4:07 and qc failed AFTER a 4 h render -> tts.py now fails in `prepare` when the
  narration is under 5:00. After changing voice or pacing, re-check the length before rendering.
- The 0.7 s hold cap squeezed the swallow beats to ~3 s, so the toss/catch/gulp went by too fast and
  the camera spent it out of focus -> action beats (act swallow/yawn_bug, lineup drop) get
  "hold": 2.6 so the animation keeps its time; the cap is only for talking beats.
- Chatterbox hype voice reads ~265 wpm (Kokoro was ~200); inspect warns above 260. If it feels
  rushed, set "speed" < 1 in the episode (time-stretch) rather than changing the preset.

## 2026-12-19 feedback on swallow-7-16 (user: "same peristalsis, floating objects, boring lineup")
- Every gut shot used one fixed tunnel, colour and camera, and the item floated in empty air with a
  squeeze that never travelled -> gum.s4 now: chyme fluid stream (organs.fluid_ribbon), item and food
  bits/bubbles ride IN it, rings travel from behind and push, bend/colour/spot/camera vary per shot
  (spec "var"/"cam", else a hash of the spec). Wrappers must pass `spec` down (swallow._gut passed {}).
- Overlapping shape keys ADD up: a ring spread over ~9 keys each pinching 50% collapsed the wall into
  a starburst -> normalise the key weights so the total pinch is what you meant.
- A camera locked to the item hides travel (looks static) -> move the camera at a different speed
  than the item (lead 0.8x, chase 0.7x) so walls stream past and the item grows/shrinks.
- The same lineup shot was used as filler ~13 times -> lineup only for hook/outro; fillers use
  swallow.hero (one item on a plate, 4 camera moves, danger-coloured rim light) or a room act.
- Five different skin tones for "the man" read as a colour glitch -> ONE character (gum.MAN_LOOK,
  caucasian, same clothes) in every shot. Don't vary the main character between stories.
- Choking with a calm face reads as "nothing happens" -> act "choke": hands to throat, cough jerks,
  jaw gasps, face flush (object prop "flush" in the skin shader).
- Flat narration: one emotion setting for 84 lines -> studio/director.py picks mood per sentence and
  adds Turbo non-verbal tags ([laugh] [groan] [cough] [sigh] [gasp]). Tags only work in Turbo; the
  original model reads them as words.
- Patch scripts writing ASS override tags must keep backslashes escaped ("\\pos"), or Python turns
  \b, \t, \f, \1 into control chars. Check with `python -W error -c "import studio.assemble"`.
- Parallel local test renders wrote the same /tmp file names and showed the wrong frames -> unique
  output names per test.
- Local inspect passed with guessed durations, CI failed with the real (longer) voice timing: a long
  gut shot travelled so far the tunnel bend hid the coin, and a camera BEHIND the item looked through
  the closing squeeze ring -> gut speed scales down for long shots, chase camera only on request, and
  test gut shots at 96/150/220 frames before dispatching.
- User called Chatterbox (both presets) "fake, without emotions" even with the director -> Orpheus
  (Apache 2.0, llama.cpp on CPU, ~6x realtime, <laugh> <cough> <groan> tags) presets orp_leo/dan/zac/tara.
  Always let the user hear a voice sample BEFORE a 5 h render.
