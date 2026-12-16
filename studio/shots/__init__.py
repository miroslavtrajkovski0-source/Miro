"""Story shots: hand-made Blender scenes for one episode each (module = episode, function = shot).

A beat uses one with  "scene": {"type": "shot", "shot": "gum.s1"}  and the function is called as
shot(frames, vertical, spec) after the scene was reset. It must build everything, including the camera.
"""
import importlib


def run(name, frames, vertical, spec):
    mod, fn = name.split(".")
    return getattr(importlib.import_module(f"studio.shots.{mod}"), fn)(frames, vertical, spec)
