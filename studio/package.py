"""Upload package: titles, descriptions with chapter timestamps, tags.

    python -m studio.package episodes/<id>
"""
import argparse
import json
from pathlib import Path

from .config import load_episode, parts


def stamp(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    a = ap.parse_args(argv)
    ep_dir = Path(a.episode)
    ep = load_episode(ep_dir)
    man = json.loads((ep_dir / "output" / "manifest.json").read_text())
    meta = ep.get("upload", {})
    tags = meta.get("tags", [])
    lines = [f"# {ep['title']}", "", "## Long video (long.mp4)", "", f"**Title:** {meta.get('title', ep['title'])}", "",
             "**Description:**", "", meta.get("description", ep["chapters"][0]["beats"][0]["say"]), ""]
    if "long" in man:
        chs = man["long"]["chapters"]
        if chs:
            chs[0] = (chs[0][0], 0)
        lines += [f"{stamp(t)} {n}" for n, t in chs]
    lines += ["", f"**Tags:** {', '.join(tags)}", ""]
    for name, part in parts(ep).items():
        if name.startswith("short") and name in man:
            lines += [f"## {name}.mp4 ({man[name]['seconds']:.0f} s)", "", f"**Title:** {part['title']} #shorts", "",
                      f"**Description:** Full video on the channel: {ep['title']}", "", ""]
    text = "\n".join(lines)
    (ep_dir / "output" / "package.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
