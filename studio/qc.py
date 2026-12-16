"""Quality checks on finished outputs. Exits non-zero on a hard failure.

    python -m studio.qc episodes/<id>
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

MIN_LONG = 300.0   # 5 minutes
MAX_SHORT = 60.0   # longer Shorts are allowed by YouTube, but reach drops


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height,codec_type",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def silence(path, max_gap=1.2):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"silencedetect=n=-45dB:d={max_gap}", "-f", "null", "-"],
                       capture_output=True, text=True)
    return r.stderr.count("silence_start")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    a = ap.parse_args(argv)
    out = Path(a.episode) / "output"
    ep = json.loads((Path(a.episode) / "episode.json").read_text(encoding="utf-8"))
    min_long = float(ep.get("min_long_seconds", MIN_LONG))
    fail, report = False, []
    for f in sorted(out.glob("*.mp4")):
        info = probe(f)
        dur = float(info["format"]["duration"])
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        gaps = silence(f)
        line = f"{f.name}: {dur / 60:.2f} min, {v['width']}x{v['height']}, silent gaps>1.2s: {gaps}"
        if f.stem == "long" and dur < min_long:
            line += f"  FAIL: shorter than {min_long:.0f} s"
            fail = True
        if f.stem.startswith("short") and dur > MAX_SHORT:
            line += "  WARN: over 60 s"
        if f.stem.startswith("short") and v["height"] <= v["width"]:
            line += "  FAIL: Short is not vertical"
            fail = True
        report.append(line)
    text = "\n".join(report) or "no outputs found"
    print(text)
    (out / "qc.txt").write_text(text + "\n")
    sys.exit(1 if fail or not report else 0)


if __name__ == "__main__":
    main()
