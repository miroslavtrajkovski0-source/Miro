"""Frame-logic checker: catches shots that don't make sense *before* and *after* the cloud render.

    python -m studio.inspect scenes episodes/<id> [--vertical]   # before render: builds every shot, no rendering
    python -m studio.inspect video  episodes/<id>                # after assemble: frames, narration, contact sheets

Scene checks (Blender, a few seconds per shot):
  * every rule in the shot module's CHECKS table - is the gum on screen, big enough, not hidden behind
    something solid, and does it actually move when the story says it moves;
  * generic rules for every beat - the shot is not frozen (camera or something moves), the camera is
    not stuck inside a wall, nothing important is cut off at the frame edge.
Video checks (numpy + ffmpeg):
  * black, blown-out or frozen stretches; a contact sheet per video for a human (or Claude) to eyeball;
  * narration pace per beat (words per minute), dead air between the end of a line and the cut;
  * optional speech-to-text check with faster-whisper (if installed): did the voice say the script?
Writes <episode>/output/inspect.md and exits 1 if anything FAILs.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

FAIL, WARN, OK = "FAIL", "WARN", "ok"


# ---------------------------------------------------------------- scene checks (bpy)

def _objs(prefix):
    import bpy
    return [o for o in bpy.context.scene.objects if (o.name == prefix or o.name.startswith(prefix + "."))
            and o.type in ("MESH", "META", "CURVE", "EMPTY")]


def _see_through(o):
    for s in getattr(o, "material_slots", []):
        if s.material and (s.material.name.startswith("xray") or s.material.get("see_through")):
            return True
    return o.hide_render


def _screen_box(sc, cam, o):
    """Projected bounding box of o in camera view (0..1 coords) and its area fraction."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box] if o.type != "EMPTY" else [o.matrix_world.translation]
    co = [world_to_camera_view(sc, cam, p) for p in pts]
    front = [c for c in co if c.z > 0]
    if not front:
        return None, 0.0
    xs = [min(max(c.x, 0), 1) for c in front]
    ys = [min(max(c.y, 0), 1) for c in front]
    box = (min(xs), min(ys), max(xs), max(ys))
    return box, (box[2] - box[0]) * (box[3] - box[1])


def _occluded(sc, cam, o):
    """Rays from the camera to the object's centre and to 6 points halfway to its bounding-box faces.
    Returns the blocking object's name only if *every* ray hits something solid first (fully hidden)."""
    import bpy
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    origin = cam.matrix_world.translation
    if o.type == "EMPTY":
        targets = [o.matrix_world.translation]
    else:
        bb = [Vector(c) for c in o.bound_box]
        c = sum(bb, Vector()) / 8
        half = [(max(v[i] for v in bb) - min(v[i] for v in bb)) / 4 for i in range(3)]
        offs = [Vector()] + [Vector([half[i] * sgn if i == ax else 0 for i in range(3)]) for ax in range(3) for sgn in (-1, 1)]
        targets = [o.matrix_world @ (c + d) for d in offs]
    blocker = None
    for target in targets:
        d = target - origin
        dist = d.length
        d.normalize()
        start, hidden = origin.copy(), None
        for _ in range(12):
            left = dist - (start - origin).length
            if left <= 1e-4:
                break
            hit, loc, _n, _i, obj, _m = sc.ray_cast(dg, start, d, distance=left)
            if not hit:
                break
            if obj == o or obj.parent == o:
                break  # reached the object itself first: this part of it is on screen
            if _see_through(obj):
                start = loc + d * 0.002
                continue
            hidden = obj.name
            break
        if hidden is None:
            return None
        blocker = hidden
    return blocker


def _world_state(o):
    m = o.matrix_world
    return np.array([*m.translation, *m.to_scale(), *m.to_euler()])


def check_shot(spec, frames, vertical, rules):
    """Build one shot and apply its rules plus the generic ones. Returns [(level, message)]."""
    import bpy
    from mathutils import Vector
    from . import scenes
    from .config import DEFAULT_PALETTE
    sc = scenes.build_beat(spec, frames, DEFAULT_PALETTE, vertical)
    cam = sc.camera
    out = []
    sc.render.resolution_x, sc.render.resolution_y = (1080, 1920) if vertical else (1920, 1080)
    samples = sorted({1, frames} | {max(1, round(frames * k / 8)) for k in range(1, 8)})

    def frame_of(t):
        return max(1, min(frames, round(1 + (frames - 1) * t)))

    # generic: something must move (camera or any object)
    snap = {}
    for f in (1, frames):
        sc.frame_set(f)
        snap[f] = {o.name: _world_state(o) for o in sc.objects if o.type in ("MESH", "CAMERA", "EMPTY", "META")}
    moved = max((np.abs(snap[1][k] - snap[frames][k]).max() for k in snap[1] if k in snap[frames]), default=0)
    out.append((OK if moved > 1e-3 else FAIL, f"something moves in the shot (max change {moved:.3f})"))
    # generic: camera not buried inside geometry (very short ray hit straight ahead)
    dg = bpy.context.evaluated_depsgraph_get()
    for f in samples:
        sc.frame_set(f)
        fwd = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
        hit, loc, *_r, obj, _m = sc.ray_cast(dg, cam.matrix_world.translation, fwd, distance=0.03)
        if hit and not _see_through(obj):
            out.append((FAIL, f"frame {f}: camera is inside/against '{obj.name}'"))
            break
    for rule, name, t0, t1, param in rules:
        objs = _objs(name)
        if not objs:
            out.append((FAIL, f"{rule} {name}: no object called '{name}' in the scene"))
            continue
        if rule == "visible":
            bad = []
            for f in range(frame_of(t0), frame_of(t1) + 1, max(1, frames // 24)):
                sc.frame_set(f)
                best = max(((o, *_screen_box(sc, cam, o)) for o in objs if not o.hide_render), key=lambda x: x[2],
                           default=(None, None, 0))
                o, box, area = best
                if o is None or area < param:
                    bad.append(f"f{f} off screen/too small ({area:.4f} < {param})")
                    continue
                edge = box[0] <= 0.0 or box[1] <= 0.0 or box[2] >= 1.0 or box[3] >= 1.0
                if edge and area < 0.25:
                    bad.append(f"f{f} cut off at the frame edge")
                    continue
                blk = _occluded(sc, cam, o)
                if blk:
                    bad.append(f"f{f} hidden behind '{blk}'")
            lvl = OK if not bad else (FAIL if len(bad) > 2 else WARN)
            out.append((lvl, f"'{name}' visible {t0:.2f}-{t1:.2f}" + ("" if not bad else ": " + "; ".join(bad[:4]))))
        elif rule == "moves":
            sc.frame_set(frame_of(t0))
            a = {o.name: _world_state(o) for o in objs}
            sc.frame_set(frame_of(t1))
            b = {o.name: _world_state(o) for o in objs}
            ch = max(float(np.abs(a[k] - b[k]).max()) for k in a)
            out.append((OK if ch >= param else FAIL, f"'{name}' changes {t0:.2f}-{t1:.2f} by {ch:.3f} (need {param})"))
    return out


def scenes_main(ep_dir, vertical, only=None):
    import importlib
    from .config import QUALITY, load_episode
    ep = load_episode(ep_dir)
    fps = QUALITY[ep.get("quality", "final")]["fps"]
    tim_path = ep_dir / "build" / "audio" / "timing.json"
    timing = json.loads(tim_path.read_text()) if tim_path.exists() else {}
    report = []
    for bid, beat in ep["_beats"].items():
        spec = beat["scene"]
        if spec.get("type") != "shot" or (only and bid not in only):
            continue
        mod, fn = spec["shot"].split(".")
        rules = getattr(importlib.import_module(f"studio.shots.{mod}"), "CHECKS", {}).get(fn, [])
        if callable(rules):  # rules can depend on the beat (e.g. only a swallow shot has to show the item)
            rules = rules(spec)
        dur = timing.get(bid, {}).get("dur", beat.get("min_dur", 4))
        res = check_shot(spec, max(12, round(dur * fps)), vertical, rules)
        report.append((f"{bid} {spec['shot']} ({'9:16' if vertical else '16:9'})", res))
        print(f"[inspect] {bid}: " + ", ".join(lvl for lvl, _ in res), flush=True)
    return report


# ---------------------------------------------------------------- video + narration checks

def _frames(mp4, fps=4, w=192):
    """Small grey frames from a video (fps per second)."""
    h = int(w * 16 / 9) if "short" in mp4.name else int(w * 9 / 16)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(mp4), "-vf", f"fps={fps},scale={w}:{h},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w), fps


def contact_sheet(mp4, dst, n=12):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                               capture_output=True, text=True).stdout)
    cols = 4 if "short" not in mp4.name else 6
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf",
                    f"fps={n / dur:.4f},scale=480:-2,tile={cols}x{(n + cols - 1) // cols}", "-frames:v", "1", str(dst)], check=True)


def video_checks(mp4):
    out = []
    fr, fps = _frames(mp4)
    mean = fr.reshape(len(fr), -1).mean(1)
    dark = np.nonzero(mean < 12)[0]
    blown = np.nonzero(mean > 240)[0]
    out.append((OK if len(dark) == 0 else FAIL, f"black frames: {len(dark)}" + (f" (first at {dark[0] / fps:.1f}s)" if len(dark) else "")))
    out.append((OK if len(blown) == 0 else WARN, f"blown-out frames: {len(blown)}"))
    diff = np.abs(np.diff(fr.astype(np.int16), axis=0)).reshape(len(fr) - 1, -1).mean(1)
    still, run_, worst = diff < 0.15, 0, 0
    for s in still:
        run_ = run_ + 1 if s else 0
        worst = max(worst, run_)
    out.append((OK if worst / fps < 1.5 else FAIL, f"longest frozen stretch: {worst / fps:.1f}s"))
    return out


def narration_checks(ep, timing):
    out = []
    for bid, beat in ep["_beats"].items():
        t = timing.get(bid)
        if not t or not t.get("words"):
            continue
        w = t["words"]
        speech = w[-1]["e"] - w[0]["s"]
        wpm = len(w) / max(speech, 0.1) * 60
        lvl = OK if 150 <= wpm <= 260 else WARN
        out.append((lvl, f"{bid} pace {wpm:.0f} wpm"))
        dead = t["dur"] - w[-1]["e"]
        if dead > 1.8:
            out.append((WARN, f"{bid} {dead:.1f}s of silence before the cut (shorten min_dur or add a line)"))
    return out


def whisper_checks(ep_dir, ep, timing):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return [(OK, "speech-to-text check skipped (faster-whisper not installed)")]
    try:
        model = WhisperModel("base.en", device="cpu", compute_type="int8")
    except Exception as e:  # no network for the model download, etc.
        return [(WARN, f"speech-to-text check skipped ({type(e).__name__})")]
    out = []

    def norm(s):
        return re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " ")).split()
    for bid in ep["_beats"]:
        wav = ep_dir / "build" / "audio" / f"{bid}.wav"
        if not wav.exists():
            continue
        import soundfile as sf
        a, sr = sf.read(str(wav), dtype="float32")
        if a.ndim > 1:
            a = a.mean(1)
        n = int(len(a) * 16000 / sr)  # whisper wants 16 kHz; pass samples so no audio decoder is needed
        a16 = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
        try:
            segs, _ = model.transcribe(a16, beam_size=1, language="en")
            segs = list(segs)
        except Exception as e:
            out.append((WARN, f"{bid} speech-to-text failed ({type(e).__name__})"))
            continue
        heard = norm(" ".join(s.text for s in segs))
        want = norm(timing[bid]["text"])
        missing = [x for x in want if x not in heard]
        miss = len(missing) / max(1, len(want))
        lvl = OK if miss <= 0.15 else (WARN if miss <= 0.3 else FAIL)
        out.append((lvl, f"{bid} heard {len(want) - len(missing)}/{len(want)} script words" + (f", missing: {' '.join(missing[:6])}" if missing else "")))
    return out


def video_main(ep_dir):
    from .config import load_episode
    ep = load_episode(ep_dir)
    timing = json.loads((ep_dir / "build" / "audio" / "timing.json").read_text())
    report = [("narration", narration_checks(ep, timing) + whisper_checks(ep_dir, ep, timing))]
    review = ep_dir / "output" / "review"
    review.mkdir(parents=True, exist_ok=True)
    for mp4 in sorted((ep_dir / "output").glob("*.mp4")):
        report.append((mp4.name, video_checks(mp4)))
        contact_sheet(mp4, review / f"{mp4.stem}_sheet.jpg")
    return report


def write_report(report, dst, title):
    lines = [f"# {title}", ""]
    worst = OK
    for name, res in report:
        lines.append(f"## {name}")
        for lvl, msg in res:
            lines.append(f"- **{lvl}** {msg}" if lvl != OK else f"- ok: {msg}")
            if lvl == FAIL or (lvl == WARN and worst == OK):
                worst = lvl
        lines.append("")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return worst


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["scenes", "video"])
    ap.add_argument("episode")
    ap.add_argument("--vertical", action="store_true")
    ap.add_argument("--beats", default=None, help="comma-separated beat ids (default: all)")
    a = ap.parse_args(argv)
    ep_dir = Path(a.episode)
    if a.mode == "scenes":
        rep = scenes_main(ep_dir, a.vertical, set(a.beats.split(",")) if a.beats else None)
        worst = write_report(rep, ep_dir / "build" / f"inspect_scenes{'_v' if a.vertical else ''}.md",
                             f"Shot logic ({'9:16' if a.vertical else '16:9'})")
    else:
        rep = video_main(ep_dir)
        worst = write_report(rep, ep_dir / "output" / "inspect.md", "Finished video")
    sys.exit(1 if worst == FAIL else 0)


if __name__ == "__main__":
    main()
