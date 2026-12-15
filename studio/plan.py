"""Split an episode into parallel render jobs for GitHub Actions.

    python -m studio.plan episodes/<id> --jobs 20   -> prints JSON matrix
"""
import argparse
import json
from pathlib import Path

from .config import load_episode, parts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--jobs", type=int, default=20)
    ap.add_argument("--shorts", default="yes")
    a = ap.parse_args(argv)
    ep_dir = Path(a.episode)
    ep = load_episode(ep_dir)
    timing = json.loads((ep_dir / "build" / "audio" / "timing.json").read_text())
    units = []  # (seconds, part, beat)
    for name, part in parts(ep).items():
        if name.startswith("short") and a.shorts != "yes":
            continue
        units += [(timing[b]["dur"], name, b) for b in part["beats"]]
    # greedy balance: longest beats first into the least loaded job; a job keeps one part
    jobs = [{"load": 0.0, "items": {}} for _ in range(a.jobs)]
    for dur, name, b in sorted(units, reverse=True):
        j = min(jobs, key=lambda x: x["load"])
        j["load"] += dur
        j["items"].setdefault(name, []).append(b)
    matrix = []
    for i, j in enumerate(jobs):
        if j["items"]:
            spec = ";".join(f"{p}:{','.join(bs)}" for p, bs in j["items"].items())
            matrix.append({"id": i, "work": spec, "seconds": round(j["load"], 1)})
    print(json.dumps({"include": matrix}))


if __name__ == "__main__":
    main()
