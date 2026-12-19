"""Edit rendered beat clips into finished videos with ffmpeg.

    python -m studio.assemble episodes/<id>            # long video + all Shorts
    python -m studio.assemble episodes/<id> --only long
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from . import sfx as sfx_lib
from .config import QUALITY, load_episode, parts

SR = 24000
FONT = "Inter Display Black"


# voice chain: the 24 kHz TTS sounded hollow ("from a well") -> 48 kHz, cut the boxy low-mids,
# lift presence and add air with a harmonic exciter, then a gentle compressor for an up-front voice
VOICE_CHAIN = ("aresample=48000,highpass=f=85,equalizer=f=320:t=q:w=1.0:g=-4,equalizer=f=2800:t=q:w=1.2:g=3.5,"
               "equalizer=f=6500:t=q:w=1.4:g=2,aexciter=amount=1.2:drive=5:blend=0:freq=5500:ceil=16000,"
               "acompressor=threshold=0.08:ratio=3:attack=4:release=90:makeup=1.6")


def run(cmd):
    subprocess.run(cmd, check=True)


# ---------------------------------------------------------------- audio

def build_audio(beats, timing, ep_dir, fps, out_wav, ep=None):
    """Voice on the left channel, SFX on the right (mixed later). A soft whoosh on every cut,
    plus the foley each beat asks for in "sfx"."""
    cache = {}

    def snd(name):
        if name not in cache:
            cache[name] = sfx_lib.make(name)
        return cache[name]

    segs, t = [], 0.0
    lens = [max(12, round(timing[b]["dur"] * fps)) / fps for b in beats]
    total = int(sum(lens) * SR) + 2 * SR
    voice = np.zeros(total, np.float32)
    sfx = np.zeros(total, np.float32)
    beat_specs = (ep or {}).get("_beats", {})

    def put(sound, at):
        a = max(0, int(at * SR))
        sfx[a:a + len(sound)] += sound[: max(0, total - a)]

    for k, (b, L) in enumerate(zip(beats, lens)):
        s = int(t * SR)
        v, _ = sf.read(ep_dir / "build" / "audio" / f"{b}.wav", dtype="float32")
        v = v[: int(L * SR)]
        voice[s:s + len(v)] += v
        if k:
            put(snd("whoosh") * 0.7, t - 0.12)
        for at, name in beat_specs.get(b, {}).get("sfx", []):
            put(snd(name), t + (at * L if at <= 1.0 else at))
        segs.append((b, t, L))
        t += L
    n = int(t * SR)
    sf.write(out_wav, np.stack([voice[:n], sfx[:n]], 1), SR)  # L=voice, R=sfx, mixed later
    return segs, t


# ---------------------------------------------------------------- captions

def ass_time(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def build_ass(segs, timing, ep, vertical, out_ass, title=None, chapters=None):
    W, H = (1080, 1920) if vertical else (1920, 1080)
    size = 96 if vertical else 84
    marginv = 620 if vertical else 110
    acc = ep["palette"].get("caption_accent", "&H0066D1FF")  # BGR: warm yellow
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{FONT},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,7,3,2,60,60,{marginv},1
Style: Callout,{FONT},{int(size * 0.8)},&H00202020,&H00FFFFFF,{acc},&H00000000,1,0,0,0,100,100,0,0,3,18,0,8,60,60,{200 if vertical else 70},1
Style: Chapter,{FONT},{int(size * 0.6)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,2,0,3,14,0,7,70,70,60,1
Style: Hook,{FONT},{int(size * 1.0)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,8,4,8,60,60,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    popin = r"{\fscx70\fscy70\t(0,90,\fscx108\fscy108)\t(90,160,\fscx100\fscy100)}"
    for b, t0, L in segs:
        beat = ep["_beats"][b]
        emph = {e.lower().strip(",.!?") for e in beat.get("emph", [])}
        words = timing[b]["words"]
        chunk = 2 if vertical else 3
        for i in range(0, len(words), chunk):
            grp = words[i:i + chunk]
            s, e = t0 + grp[0]["s"], t0 + (words[i + chunk]["s"] if i + chunk < len(words) else min(L, grp[-1]["e"] + 0.25))
            txt = " ".join((r"{\c" + acc + "}" + g["w"] + r"{\c&H00FFFFFF&}") if g["w"].lower().strip(",.!?") in emph else g["w"]
                           for g in grp)
            ev.append(f"Dialogue: 1,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{popin}{txt.upper()}")
        lab = beat.get("scene", {}).get("label")
        if lab:
            ev.append(f"Dialogue: 2,{ass_time(t0 + 0.2)},{ass_time(t0 + L - 0.05)},Callout,,0,0,0,,{popin}{lab}")
    for name, t0, t1 in chapters or []:
        ev.append(f"Dialogue: 0,{ass_time(t0 + 0.1)},{ass_time(min(t1, t0 + 3.5))},Chapter,,0,0,0,,{{\\fad(150,250)}}{name}")
    if title:
        ev.append(f"Dialogue: 3,{ass_time(0)},{ass_time(2.4)},Hook,,0,0,0,,{popin}{title.upper()}")
    out_ass.write_text(head + "\n".join(ev) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- video

def find_music(ep_dir):
    """Your own track (episode folder, then assets/music) wins; else the generated original loop."""
    for d in (ep_dir, ep_dir.parent.parent / "assets" / "music"):
        for ext in ("mp3", "wav", "m4a", "ogg"):
            hits = sorted(d.glob(f"*.{ext}")) if d.exists() else []
            if hits:
                return hits[0]
    gen = ep_dir / "build" / "music.wav"
    if not gen.exists():
        from .music import main as make_music
        make_music([str(ep_dir)])
    return gen


def make_output(name, clip_list, ep, ep_dir, timing, vertical, title=None, chapters=None):
    fps = QUALITY[ep["_quality"]]["fps"]
    work = ep_dir / "build" / "edit" / name
    work.mkdir(parents=True, exist_ok=True)
    beats = [b for b, _ in clip_list]
    lst = work / "clips.txt"
    lst.write_text("".join(f"file '{Path(c).resolve()}'\n" for _, c in clip_list))
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(work / "video.mp4")])
    segs, total = build_audio(beats, timing, ep_dir, fps, work / "stems.wav", ep)
    if chapters is not None:
        chapters = [(n, segs[i][1], segs[j][1] + segs[j][2]) for n, i, j in chapters]
    build_ass(segs, timing, ep, vertical, work / "subs.ass", title, chapters)
    W, H = (1080, 1920) if vertical else (1920, 1080)
    music = find_music(ep_dir)
    inputs = ["-i", str(work / "stems.wav")]
    vchain = VOICE_CHAIN
    af = f"[0:a]pan=mono|c0=c0,{vchain}[v];[0:a]pan=mono|c0=c1,aresample=48000[s];"
    if music:
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        mvol = ep.get("music", {}).get("volume", 0.3)
        af += (f"[1:a]aresample=48000,pan=mono|c0=c0,volume={mvol}[m0];[v]asplit[v1][vk];"
               "[m0][vk]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[m];"
               "[v1][s][m]amix=inputs=3:normalize=0:duration=first[a]")
    else:
        af += "[v][s]amix=inputs=2:normalize=0:duration=first[a]"
    # pass 1: mix voice + sfx + music, then measure loudness for an exact two-pass loudnorm
    mix = work / "mix.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", af,
         "-map", "[a]", "-t", f"{total:.3f}", str(mix)])
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(mix), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000")
    subs = str(work / "subs.ass").replace(":", r"\:")
    grade = "eq=saturation=1.12:contrast=1.04,vignette=angle=PI/5"
    vf = f"[0:v]scale={W}:{H}:flags=lanczos,setsar=1,{grade},subtitles='{subs}'[vo];[1:a]{ln}[a]"
    out = ep_dir / "output" / f"{name}.mp4"
    out.parent.mkdir(exist_ok=True)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(work / "video.mp4"), "-i", str(mix), "-filter_complex", vf,
         "-map", "[vo]", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
    print(f"[edit] {out} {total / 60:.2f} min", flush=True)
    return out, total, [(n, round(t0, 2)) for n, t0, _ in (chapters or [])]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--only", default=None, help="long | shortNN")
    ap.add_argument("--quality", default=None)
    a = ap.parse_args(argv)
    ep_dir = Path(a.episode)
    ep = load_episode(ep_dir)
    ep["_quality"] = a.quality or ep.get("quality", "final")
    timing = json.loads((ep_dir / "build" / "audio" / "timing.json").read_text())
    P = parts(ep)
    clips = ep_dir / "build" / "clips"
    results = {}
    if a.only in (None, "long"):
        seq, chapters = [], []
        for name, part in P.items():
            if not name.startswith("ch"):
                continue
            first = len(seq)
            seq += [(b, clips / name / f"{b}.mp4") for b in part["beats"]]
            ch_beats = [i for i, (b, _) in enumerate(seq) if i >= first and not b.startswith("h00")]
            chapters.append((part["title"], ch_beats[0], len(seq) - 1))
        results["long"] = make_output("long", seq, ep, ep_dir, timing, False, chapters=chapters)
    for name, part in P.items():
        if name.startswith("short") and a.only in (None, name):
            seq = [(b, clips / name / f"{b}.mp4") for b in part["beats"]]
            results[name] = make_output(name, seq, ep, ep_dir, timing, True, title=part["title"])
    man_path = ep_dir / "output" / "manifest.json"
    man = json.loads(man_path.read_text()) if man_path.exists() else {}
    man.update({k: {"file": v[0].name, "seconds": round(v[1], 2), "chapters": v[2]} for k, v in results.items()})
    man_path.write_text(json.dumps(man, indent=1))


if __name__ == "__main__":
    main()
