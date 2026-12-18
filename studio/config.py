import json
from pathlib import Path

QUALITY = {
    # Cycles CPU on a 4-core GitHub runner: draft ~1.5 s, final ~3.5 s, hq ~15 s per frame.
    # "final" renders 720p and is upscaled to 1080p in assembly (smooth clay look survives that well).
    "smoke": {"res": (426, 240), "samples": 2, "fps": 12},  # pipeline test only
    "draft": {"res": (854, 480), "samples": 3, "fps": 24},
    "final": {"res": (1280, 720), "samples": 6, "fps": 24, "motion_blur": True},
    "hq": {"res": (1920, 1080), "samples": 16, "fps": 30, "motion_blur": True},
}

DEFAULT_PALETTE = {"bg": "#1d3557", "floor": "#264b73", "accent": "#ffd166"}


def load_episode(ep_dir):
    """Load episode.json and give every beat a stable id like c02b05."""
    ep = json.loads((Path(ep_dir) / "episode.json").read_text(encoding="utf-8"))
    ep["palette"] = {**DEFAULT_PALETTE, **ep.get("palette", {})}
    beats = {}
    if ep.get("hook"):
        for j, b in enumerate(ep["hook"]):
            beats[f"h00b{j + 1:02d}"] = b
    for i, ch in enumerate(ep["chapters"], 1):
        for j, b in enumerate(ch["beats"], 1):
            beats[f"c{i:02d}b{j:02d}"] = b
    ep["_beats"] = beats
    return ep


def parts(ep):
    """Render units: one per chapter (16:9) plus one per Short (9:16)."""
    out = {}
    hook = [k for k in ep["_beats"] if k.startswith("h00")]
    for i, ch in enumerate(ep["chapters"], 1):
        ids = [k for k in ep["_beats"] if k.startswith(f"c{i:02d}")]
        out[f"ch{i:02d}"] = {"beats": (hook if i == 1 else []) + ids, "title": ch["title"]}
    n = 0
    for i, ch in enumerate(ep["chapters"], 1):
        sh = ch.get("short")
        if not sh:
            continue
        n += 1
        ids = [k for k in ep["_beats"] if k.startswith(f"c{i:02d}")]
        if isinstance(sh, dict) and sh.get("beats"):
            ids = [ids[j - 1] for j in sh["beats"]]
        out[f"short{n:02d}"] = {"beats": ids, "title": (sh.get("title") if isinstance(sh, dict) else None) or ch["title"],
                                "chapter": i}
    return out
