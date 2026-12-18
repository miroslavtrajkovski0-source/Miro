# Miro: free 3D explainer studio

Pipeline: `episode.json` -> `studio.tts` (Kokoro) -> `studio.plan` -> `studio.render` (Blender/Cycles CPU, parallel on GitHub Actions) -> `studio.assemble` (ffmpeg: captions, SFX, music ducking, -14 LUFS) -> `studio.qc` -> `studio.package`.

To make a new episode use the `explainer-episode` skill (.claude/skills/explainer-episode/SKILL.md).
Narration: house voice `preset:cb_default_hype` (Chatterbox), backup `preset:cb_default`; see voices/README.md.
Before any job read docs/LESSONS.md (mistakes log) and add every new mistake to it.
Rules: long video must be >= 5:00 (qc fails otherwise); Shorts come from chapters marked `short`; never commit API keys or downloaded models; keep the look original (no other creator's branding).
