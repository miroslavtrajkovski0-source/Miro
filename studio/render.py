"""Render beats of an episode with Blender (bpy module).

    python -m studio.render episodes/<id> --part ch01            # 16:9 chapter
    python -m studio.render episodes/<id> --part short01 --vertical
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

import bpy

from . import scenes
from .config import QUALITY, load_episode, parts


def setup_render(sc, out_dir, vertical, quality):
    q = QUALITY[quality]
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = q["samples"]
    c = sc.cycles
    c.use_denoising = True
    c.denoising_prefilter = "FAST"
    c.use_light_tree = False
    c.max_bounces = c.diffuse_bounces = c.glossy_bounces = 2
    c.transmission_bounces = c.transparent_max_bounces = 4
    c.caustics_reflective = c.caustics_refractive = False
    c.use_adaptive_sampling = False
    sc.render.use_persistent_data = True
    sc.render.use_motion_blur = q.get("motion_blur", False)
    sc.render.motion_blur_shutter = 0.35  # soft on fast moves, invisible on slow ones
    w, h = q["res"]
    sc.render.resolution_x, sc.render.resolution_y = (h, w) if vertical else (w, h)
    sc.render.resolution_percentage = 100
    sc.render.fps = q["fps"]
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    sc.render.filepath = str(out_dir / "f_")
    sc.render.threads_mode = "AUTO"


def render_beat(spec, seconds, out_mp4, palette, vertical, quality):
    fps = QUALITY[quality]["fps"]
    frames = max(12, round(seconds * fps))
    frame_dir = out_mp4.with_suffix("")
    frame_dir.mkdir(parents=True, exist_ok=True)
    sc = scenes.build_beat(spec, frames, palette, vertical)
    setup_render(sc, frame_dir, vertical, quality)
    bpy.ops.render.render(animation=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frame_dir / "f_%04d.jpg"),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(out_mp4)], check=True)
    for f in frame_dir.iterdir():
        f.unlink()
    frame_dir.rmdir()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--part", required=True, help="ch01.. or short01..")
    ap.add_argument("--vertical", action="store_true")
    ap.add_argument("--quality", default=None)
    ap.add_argument("--beats", default=None, help="comma-separated beat ids (one render job's share)")
    a = ap.parse_args(argv)
    ep_dir = Path(a.episode)
    ep = load_episode(ep_dir)
    quality = a.quality or ep.get("quality", "final")
    timing = json.loads((ep_dir / "build" / "audio" / "timing.json").read_text())
    part = parts(ep)[a.part]
    vertical = a.vertical or a.part.startswith("short")
    out = ep_dir / "build" / "clips" / a.part
    out.mkdir(parents=True, exist_ok=True)
    wanted = set(a.beats.split(",")) if a.beats else None
    for beat_id in part["beats"]:
        if wanted and beat_id not in wanted:
            continue
        beat = ep["_beats"][beat_id]
        dst = out / f"{beat_id}.mp4"
        if dst.exists():
            continue
        t = time.time()
        render_beat(beat["scene"], timing[beat_id]["dur"], dst, ep.get("palette", {}), vertical, quality)
        print(f"[render] {a.part} {beat_id} {timing[beat_id]['dur']:.1f}s in {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
