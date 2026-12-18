"""Animation polish applied to every story shot after it is built (scenes.build_beat).

* smooth(): every key becomes Bezier with auto-clamped handles, so moves ease in and out.
  Linear keys (robotic starts/stops) were a recurring complaint.
* life(): people never freeze. They breathe, sway a little, blink and move their eyes.
* physics helpers for props: parabola() for throws, drop_bounce() for things landing on a surface.
"""
import math
import random

import bpy
from mathutils import Vector


def _fcurves(action):
    """All F-curves of an action. Blender 5 keeps them in layers/strips/channelbags."""
    if hasattr(action, "layers") and action.layers:
        for layer in action.layers:
            for strip in layer.strips:
                for cb in getattr(strip, "channelbags", []):
                    yield from cb.fcurves
    elif hasattr(action, "fcurves"):
        yield from action.fcurves


def _obj_fcurves(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    slot = getattr(ad, "action_slot", None)
    if slot is not None and hasattr(act, "layers") and act.layers:
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                cb = strip.channelbag(slot) if hasattr(strip, "channelbag") else None
                if cb:
                    out.extend(cb.fcurves)
        return out
    return list(_fcurves(act))


def smooth(keep_linear=("frame",)):
    """Bezier + auto-clamped handles everywhere (keeps CONSTANT keys used for on/off switches)."""
    n = 0
    for act in bpy.data.actions:
        for fc in _fcurves(act):
            if any(k in fc.data_path for k in keep_linear):
                continue
            for kp in fc.keyframe_points:
                if kp.interpolation == "CONSTANT":
                    continue
                kp.interpolation = "BEZIER"
                kp.easing = "AUTO"
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
            fc.update()
            n += 1
    return n


def _ensure_keys(rig, bone, frames):
    pb = rig.pose.bones[bone]
    pb.rotation_mode = "QUATERNION"
    for f in frames:
        pb.keyframe_insert("rotation_quaternion", frame=f)


def _bone_curves(rig, bone):
    path = f'pose.bones["{bone}"].rotation_quaternion'
    return {fc.array_index: fc for fc in _obj_fcurves(rig) if fc.data_path == path}


def _noise(fc, strength, scale, phase):
    m = fc.modifiers.new("NOISE")
    m.strength, m.scale, m.phase = strength, scale, phase
    m.blend_type = "ADD"
    return m


def life(rig, frames, seed=0, blink=True, sway=1.0):
    """Breathing, a slow sway of spine/neck/head, eye darts and blinks."""
    rnd = random.Random(seed)
    names = set(rig.pose.bones.keys())
    # make sure the bones have curves to put modifiers on
    for b in ("spine03", "spine05", "neck01", "head"):
        if b in names and not _bone_curves(rig, b):
            _ensure_keys(rig, b, (1,))
    for b, amp, sc in (("spine05", 0.010, 55), ("spine03", 0.006, 70), ("neck01", 0.012, 45), ("head", 0.016, 38)):
        if b not in names:
            continue
        for idx, fc in _bone_curves(rig, b).items():
            if idx == 0:
                continue
            _noise(fc, amp * sway, sc, rnd.uniform(0, 100))
    # breathing: a gentle chest lift every ~3.6 s
    if "spine04" in names:
        if not _bone_curves(rig, "spine04"):
            _ensure_keys(rig, "spine04", (1,))
        fc = _bone_curves(rig, "spine04").get(1)
        if fc:
            m = fc.modifiers.new("FNGENERATOR")
            m.function_type = "SIN"
            m.amplitude, m.phase_multiplier, m.phase_offset = 0.012, 2 * math.pi / 86, rnd.uniform(0, 6)
            m.use_additive = True
    # eyes dart a little
    for s in ("L", "R"):
        b = f"eye.{s}"
        if b in names and not _bone_curves(rig, b):
            _ensure_keys(rig, b, (1,))
    if {"eye.L", "eye.R"} <= names:
        f, q = 1, (1, 0, 0, 0)
        ph = rnd.uniform(0, 100)
        for s in ("L", "R"):
            for idx, fc in _bone_curves(rig, f"eye.{s}").items():
                if idx in (1, 3):
                    m = _noise(fc, 0.05, 25, ph + idx)  # same phase for both eyes: they look together
    if blink:
        _blinks(rig, frames, rnd)


BLINK_DEG = 35.0  # upper lid (orbicularis03) local-X rotation that fully closes the eye (tested); -35 = wide eyes


def _blinks(rig, frames, rnd):
    bones = [b for b in ("orbicularis03.L", "orbicularis03.R") if b in rig.pose.bones]
    if not bones or rig.get("has_face_track"):
        _blink_additive(rig, frames, rnd, bones)
        return
    t = rnd.randint(8, 30)
    times = []
    while t < frames - 6:
        times.append(t)
        t += rnd.randint(55, 100)  # every 2.3-4 s at 24 fps
    for b in bones:
        pb = rig.pose.bones[b]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.keyframe_insert("rotation_quaternion", frame=1)
        closed = _axis_quat(BLINK_DEG)
        for t in times:
            for f, q in ((t, (1, 0, 0, 0)), (t + 2, closed), (t + 3, closed), (t + 6, (1, 0, 0, 0))):
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=f)


def _blink_additive(rig, frames, rnd, bones):
    """Blink on top of keyed expressions: an additive pulse modifier on the lid's X curve."""
    t = rnd.randint(8, 30)
    for b in bones:
        fc = _bone_curves(rig, b).get(1)
        if not fc:
            continue
        tt = t
        while tt < frames - 6:
            m = fc.modifiers.new("FNGENERATOR")
            m.function_type = "SIN"
            m.amplitude = 0.3  # ~ +35 deg on the quaternion x part at the peak
            m.phase_multiplier = math.pi / 6
            m.phase_offset = -tt * math.pi / 6
            m.use_additive = True
            m.use_restricted_range = True
            m.frame_start, m.frame_end = tt, tt + 6
            tt += rnd.randint(55, 100)


def _axis_quat(deg, axis=(1, 0, 0)):
    h = math.radians(deg) / 2
    return (math.cos(h), axis[0] * math.sin(h), axis[1] * math.sin(h), axis[2] * math.sin(h))


# ---------------------------------------------------------------- facial expressions
# Tested on renders: orbicularis03 local X +35 closes the lid, negative opens wide; oris04 local X
# parts/tenses the lips (grimace); jaw opens the mouth; brows are shader-driven (body["brow_up"],
# body["brow_in"], metres). Mouth-corner bones carry almost no weight in this rig: no smiles.
EXPRESSIONS = {
    #            lids   lips  jaw  brow_up  brow_in
    "neutral":  (0.0,   0.0,  0.0,  0.0,    0.0),
    "surprise": (-16.0, 0.0,  9.0,  0.0045, 0.0),
    "worry":    (4.0,   14.0, 2.0,  0.0,    0.0045),
    "pain":     (20.0,  26.0, 3.0, -0.0015, 0.004),
    "relief":   (7.0,   0.0,  3.0,  0.0018, 0.0),
    "gulp":     (10.0,  8.0,  0.0,  0.0,    0.002),
}


def _face_bone(rig, name, deg, frame):
    if name not in rig.pose.bones:
        return
    pb = rig.pose.bones[name]
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = _axis_quat(deg)
    pb.keyframe_insert("rotation_quaternion", frame=frame)


def expression(rig, body, frame, kind, jaw=True):
    """Key a facial expression at `frame` (keys before/after shape the transition)."""
    lids, lips, jdeg, bup, bin_ = EXPRESSIONS[kind]
    rig["has_face_track"] = True
    for s in ("L", "R"):
        _face_bone(rig, f"orbicularis03.{s}", lids, frame)
        _face_bone(rig, f"oris04.{s}", lips, frame)
    if jaw and "jaw" in rig.pose.bones:
        _face_bone(rig, "jaw", jdeg, frame)
    if body is not None:
        body["brow_up"], body["brow_in"] = bup, bin_
        body.keyframe_insert('["brow_up"]', frame=frame)
        body.keyframe_insert('["brow_in"]', frame=frame)


def face_track(rig, body, keys, jaw=False):
    """keys: [(frame, kind), ...] - holds and blends between expressions."""
    for f, kind in keys:
        expression(rig, body, f, kind, jaw=jaw)


# ---------------------------------------------------------------- physics for props

def parabola(start, end, apex_h, n=12):
    """Points of a real throw (constant gravity) from start to end, peaking apex_h above the higher end."""
    start, end = Vector(start), Vector(end)
    top = max(start.z, end.z) + apex_h
    # solve times so the vertical motion is ballistic: z(t) = z0 + vz t - g t^2/2 on t in [0,1]
    a = start.z - top
    b = end.z - top
    # z(t) = top - k (t - tp)^2 ; z(0)=start.z, z(1)=end.z
    ra, rb = math.sqrt(-a), math.sqrt(-b)
    tp = ra / (ra + rb)
    k = -a / tp ** 2
    pts = []
    for i in range(n + 1):
        t = i / n
        p = start.lerp(end, t)
        p.z = top - k * (t - tp) ** 2
        pts.append(p)
    return pts


def key_path(obj, pts, f0, f1):
    """Key a point list at even time steps (a ballistic path is already evenly timed)."""
    n = len(pts) - 1
    for i, p in enumerate(pts):
        obj.location = p
        obj.keyframe_insert("location", frame=round(f0 + (f1 - f0) * i / n))


def drop_bounce(obj, rest_z, f0, height=0.25, fps=24, restitution=0.38, squash=0.18, bounces=3):
    """Fall from `height` above rest_z at frame f0, bounce a few times with squash on impact, settle."""
    g = 9.81
    base = obj.scale.copy()
    z0 = rest_z + height
    obj.location.z = z0
    obj.keyframe_insert("location", index=2, frame=f0)
    obj.keyframe_insert("scale", frame=f0)
    t = f0 + math.sqrt(2 * height / g) * fps
    v = math.sqrt(2 * g * height)
    for i in range(bounces + 1):
        f = round(t)
        obj.location.z = rest_z
        obj.keyframe_insert("location", index=2, frame=f)
        s = squash * (restitution ** i)
        obj.scale = Vector((base.x * (1 + s), base.y * (1 + s), base.z * (1 - s)))
        obj.keyframe_insert("scale", frame=f)
        obj.scale = base
        obj.keyframe_insert("scale", frame=f + 2)
        v *= restitution
        if v < 0.25 or i == bounces:
            break
        up = v / g * fps
        obj.location.z = rest_z + v * v / (2 * g)
        obj.keyframe_insert("location", index=2, frame=round(t + up))
        t += 2 * up
    return round(t)


def polish(frames):
    """Called once per built shot: people come alive, then every curve is smoothed."""
    for o in bpy.context.scene.objects:
        if o.type == "ARMATURE" and "orbicularis03.L" in o.pose.bones:
            life(o, frames, seed=hash(o.name) & 0xffff)
    smooth()
