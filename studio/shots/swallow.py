"""Episode 'What happens if you swallow...': seven objects, from harmless to dangerous.

Shots are generic and driven by the beat's scene spec, so one function covers many beats:
    {"type": "shot", "shot": "swallow.room",   "item": "coin", "act": "swallow", "person": "c"}
    {"type": "shot", "shot": "swallow.xray",   "item": "coin", "mode": "stuck"}
    {"type": "shot", "shot": "swallow.inside", "place": "stomach", "item": "seed", "fx": "sprout"}
    {"type": "shot", "shot": "swallow.lineup", "fx": "danger"}
"""
import math
import random

import bpy
from mathutils import Euler, Vector

from .. import anim, organs, sets
from ..human import aim, build_human, key_pose, relaxed, turn
from ..scenes import hex_rgba
from . import gum as G
from .common import camera_path, dim_lights

# ONE main character in every story (user: the man's colour kept changing; he must stay a white man).
# Same face, skin, hair and clothes in every shot, so viewers follow one person through the video.
MAN_LOOK = dict(G.MAN_LOOK)
PEOPLE = {k: MAN_LOOK for k in "abcde"}
DANGER = {"gum": "#3ddc84", "seed": "#3ddc84", "bug": "#3ddc84", "coin": "#ffd23f", "bone": "#ffd23f",
          "magnet": "#ff3b3b", "battery": "#ff3b3b"}


# ---------------------------------------------------------------- materials + items

def _mat(name, color, rough=0.4, metal=0.0, coat=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgba(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = hex_rgba(color)
        b.inputs["Emission Strength"].default_value = emit
    return m


def _smooth(o):
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def make_item(kind, r=0.012, name=None):
    """One swallowable thing, about r metres across. Returns the root object (children follow it)."""
    if kind == "gum":
        o = organs.chewed_gum(r=r, color="#ff3f9e")
    elif kind == "seed":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r)
        o = _smooth(bpy.context.object)
        o.scale = (0.62, 1.0, 0.32)
        tp = o.modifiers.new("tip", "SIMPLE_DEFORM")
        tp.deform_method, tp.deform_axis, tp.factor = "TAPER", "Y", 0.55
        o.data.materials.append(_mat("seed_m", "#1a120d", rough=0.12, coat=1.0))
    elif kind == "coin":
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r, depth=r * 0.16)
        o = bpy.context.object
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width, bv.segments = r * 0.05, 3
        tex = bpy.data.textures.new("coin_relief", "CLOUDS")
        tex.noise_scale = 0.25
        # not a perfect mirror: a mirror coin reflects the pink gut and disappears into it
        o.data.materials.append(_mat("coin_m", "#e3b341", rough=0.42, metal=1.0, emit=0.12))
    elif kind == "battery":
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r, depth=r * 0.32)
        o = bpy.context.object
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width, bv.segments = r * 0.06, 3
        o.data.materials.append(_mat("battery_m", "#c3c8cf", rough=0.4, metal=1.0, emit=0.08))
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r * 0.8, depth=r * 0.06, location=(0, 0, r * 0.17))
        cap = bpy.context.object
        cap.data.materials.append(_mat("battery_cap", "#3b3f46", rough=0.45, metal=0.6))
        cap.parent = o
        plus = _mat("battery_plus", "#e8eaee", rough=0.3, metal=1.0)
        for sx, sy in ((0.45, 0.1), (0.1, 0.45)):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, r * 0.205))
            pl = bpy.context.object
            pl.scale = (r * sx, r * sy, r * 0.02)
            pl.data.materials.append(plus)
            pl.parent = o
    elif kind == "magnet":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r * 0.55)
        o = _smooth(bpy.context.object)
        o.data.materials.append(_mat("magnet_m", "#d9dde3", rough=0.25, metal=1.0, emit=0.08))
    elif kind == "bone":
        pts = [Vector((math.sin(t * 0.9) * r * 0.25, (t - 1) * r * 1.2, 0)) for t in (0, 0.5, 1.0, 1.5, 2.0)]
        o = organs.tube("bone", pts, r * 0.07, _mat("bone_m", "#f3ead7", rough=0.35, coat=0.3), resolution=12)
        o.data.bevel_resolution = 4
        o.data.taper_radius_mode = "MULTIPLY"
    elif kind == "bug":
        o = _bug(r)
    else:
        raise ValueError(kind)
    o.name = name or kind
    return o


def _bug(r):
    """Little cartoon fly: body, head, two flapping wings."""
    black = _mat("bug_body", "#14161a", rough=0.3, coat=0.6)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r * 0.5)
    body = _smooth(bpy.context.object)
    body.scale = (0.75, 1.25, 0.7)
    body.data.materials.append(black)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=r * 0.3, location=(0, -r * 0.7, r * 0.05))
    head = _smooth(bpy.context.object)
    head.data.materials.append(_mat("bug_eye", "#7a1f1f", rough=0.15, coat=1.0))
    head.parent = body
    wing_m = _mat("bug_wing", "#cfe8ff", rough=0.05)
    wb = wing_m.node_tree.nodes["Principled BSDF"]
    wb.inputs["Alpha"].default_value = 0.35
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_plane_add(size=r * 1.2, location=(sx * r * 0.55, r * 0.1, r * 0.35))
        w = bpy.context.object
        w.name = "bug_wing"
        w.scale = (1.0, 0.45, 1)
        w.data.materials.append(wing_m)
        w.parent = body
        for f in range(1, 400, 2):  # buzz
            w.rotation_euler = (0, sx * (0.5 if f % 4 == 1 else -0.3), 0)
            w.keyframe_insert("rotation_euler", frame=f)
    return body


# ---------------------------------------------------------------- people + poses

def _person(key="a"):
    p = PEOPLE.get(key, PEOPLE["a"])
    rig, body = build_human(name="man", **p)
    rig.location = G.MAN["location"]
    rig.rotation_euler.z = math.radians(-12)
    relaxed(rig)
    return rig, body


def _W(rig, bone, tail=False):
    pb = rig.pose.bones[bone]
    return rig.matrix_world @ (pb.tail if tail else pb.head)


def _pose_pain(rig):
    for s in ("L", "R"):
        sx = -1 if s == "R" else 1
        aim(rig, f"upperarm01.{s}", (sx * 0.2, -0.35, -0.9))
        bpy.context.view_layer.update()
        belly = _W(rig, "spine04") + Vector((sx * -0.02, -0.2, 0.0))
        aim(rig, f"lowerarm01.{s}", belly - _W(rig, f"lowerarm01.{s}"))
    turn(rig, "spine03", "X", 12)
    turn(rig, "head", "X", 14)


def _hands_to_throat(rig):
    for s, sx in (("L", 1), ("R", -1)):
        aim(rig, f"upperarm01.{s}", (sx * 0.3, -0.7, -0.4))
        bpy.context.view_layer.update()
        nk, wr = _W(rig, "neck02"), _W(rig, f"lowerarm01.{s}")
        aim(rig, f"lowerarm01.{s}", (nk - wr) + Vector((sx * 0.03, -0.07, -0.02)))


def _choke(rig, body, nb, F):
    """Something is stuck: hands fly to the throat, he doubles over coughing in jerks, mouth gaping,
    and his face goes red (skin 'flush'), then he gets a breath at the end. Must read as 'in trouble'."""
    f_up = max(3, int(F * .08))
    _hands_to_throat(rig)
    turn(rig, "head", "X", 4)
    key_pose(rig, f_up, nb)
    jaw = [(1, 0), (f_up, 8)]
    f, k = int(F * .16), 0
    while f + 8 < int(F * .9):
        relaxed(rig)
        _hands_to_throat(rig)
        turn(rig, "spine03", "X", 11 + 3 * (k % 2))  # cough: jerk forward
        turn(rig, "neck01", "X", 8)
        turn(rig, "head", "X", 10)
        key_pose(rig, f, nb)
        jaw += [(f, 22)]
        relaxed(rig)
        _hands_to_throat(rig)
        turn(rig, "spine03", "X", 4)
        turn(rig, "head", "X", -6)  # gasping back up
        key_pose(rig, f + 5, nb)
        jaw += [(f + 5, 12)]
        f += 9 + (k % 3)
        k += 1
    relaxed(rig)
    _hands_to_throat(rig)
    turn(rig, "head", "X", -8)
    key_pose(rig, F, nb)
    jaw += [(F, 10)]
    G._jaw(rig, jaw)
    body["flush"] = 0.0
    body.keyframe_insert('["flush"]', frame=1)
    body.keyframe_insert('["flush"]', frame=int(F * .12))
    body["flush"] = 1.0
    body.keyframe_insert('["flush"]', frame=int(F * .55))
    body.keyframe_insert('["flush"]', frame=F)


def _pose_shrug(rig):
    for s, sx in (("L", 1), ("R", -1)):
        turn(rig, f"clavicle.{s}", "Y", sx * -8)
        aim(rig, f"lowerarm01.{s}", (sx * 0.55, -0.7, -0.1))
    turn(rig, "head", "Y", 8)


def _pose_phone(rig, phone):
    bpy.context.view_layer.update()
    ear = _W(rig, "head") + Vector((-0.09, 0.0, 0.02))
    aim(rig, "upperarm01.R", (-0.35, -0.25, -0.6))
    bpy.context.view_layer.update()
    aim(rig, "lowerarm01.R", (ear - _W(rig, "lowerarm01.R")) + Vector((0, 0, -0.08)))
    bpy.context.view_layer.update()
    phone.location = _W(rig, "finger2-1.R") + Vector((0.0, 0.0, 0.03))
    G._stick_to_bone(phone, rig, "wrist.R")


def room(frames, vertical, spec):
    """Living room with one person. act: swallow | yawn_bug | relief | pain | worry | phone | look."""
    sets.living_room()
    F = frames
    item_kind, act = spec.get("item", "coin"), spec.get("act", "swallow")
    rig, body = _person(spec.get("person", "a"))
    nb = G._body_bones(rig)
    key_pose(rig, 1, nb)
    mouth, fwd = G._mouth(rig), G._head_fwd(rig)
    head = _W(rig, "head")
    side = Vector((fwd.y, -fwd.x, 0)).normalized()
    look = None
    if act in ("swallow", "yawn_bug"):
        f_in, g0, g1 = int(F * .42), int(F * .5), int(F * .82)
        if act == "swallow":
            # Tosses it up like a snack, head back, mouth wide... it drops IN past the lips, the mouth
            # snaps shut on it, eyes go wide, then a visible gulp. The item is never scaled away:
            # it goes inside the head and the closed lips hide it (no "teleport").
            f_fl, f_lip = int(F * .10), int(F * .36)
            f_in, f_cl = f_lip + 3, f_lip + 6
            # 1) body poses first (the mouth moves when the head tilts back, so aim at the POSED mouth)
            aim(rig, "upperarm01.R", (-0.25, -0.6, -0.55))
            bpy.context.view_layer.update()
            aim(rig, "lowerarm01.R", (-0.05, -0.9, 0.25))
            key_pose(rig, 1, nb)  # already holding it up at chest height on the first frame
            key_pose(rig, int(F * .06), nb)
            aim(rig, "lowerarm01.R", (-0.05, -0.55, 0.75))  # flick
            turn(rig, "head", "X", -8)
            key_pose(rig, f_fl + 3, nb)
            relaxed(rig)
            turn(rig, "neck01", "X", -8)
            turn(rig, "head", "X", -16)
            key_pose(rig, f_lip, nb)
            relaxed(rig)
            turn(rig, "head", "X", -4)  # small forward recoil as it catches
            key_pose(rig, f_cl + 2, nb)
            G._jaw(rig, [(1, 0), (int(F * .2), 0), (int(F * .3), 20), (f_in, 21), (f_cl, 0), (F, 0)])
            sc0 = bpy.context.scene
            sc0.frame_set(f_lip)
            lip, fwd_l = G._mouth(rig), G._head_fwd(rig)
            sc0.frame_set(f_in)
            inner = G._mouth(rig) - G._head_fwd(rig) * 0.045 + Vector((0, 0, -0.012))
            sc0.frame_set(1)
            # 2) the item: rests on the palm, then a real throw that lands on the tongue
            it = make_item(item_kind, r=0.015 if item_kind != "bone" else 0.025, name="item")
            for f in list(range(1, f_fl, 2)) + [f_fl]:  # sits on the fingers until the flick
                sc0.frame_set(f)
                hand = _W(rig, "finger2-1.R") + Vector((0, 0, 0.025))
                it.location = hand
                it.keyframe_insert("location", frame=f)
            sc0.frame_set(1)
            anim.key_path(it, anim.parabola(hand, lip + fwd_l * 0.012, 0.2, n=12), f_fl, f_lip)
            it.location = inner
            it.keyframe_insert("location", frame=f_in)
            it.keyframe_insert("location", frame=f_cl + 4)
            it.rotation_euler = (0, 0, 0)
            it.keyframe_insert("rotation_euler", frame=f_fl)
            it.rotation_euler = (math.radians(540), math.radians(160), 0)
            it.keyframe_insert("rotation_euler", frame=f_lip)
            it.hide_render = False
            it.keyframe_insert("hide_render", frame=f_cl + 3)
            it.hide_render = True  # only after the lips have closed over it
            it.keyframe_insert("hide_render", frame=f_cl + 4)
            bpy.ops.object.light_add(type="POINT")
            gl = bpy.context.object
            gl.data.energy, gl.data.shadow_soft_size = 1.5, 0.05
            gl.parent = it
            gl.location = (0.03, -0.05, 0.03)
            gl.data.keyframe_insert("energy", frame=f_lip - 10)
            gl.data.energy = 0.0  # fades out near the face, or it lights the chin orange
            gl.data.keyframe_insert("energy", frame=f_lip - 4)
            anim.face_track(rig, body, [(1, "neutral"), (f_lip - 4, "neutral"), (f_cl + 2, "surprise"),
                                        (g0 - 2, "surprise"), (g0 + 6, "gulp"), (g1, "gulp"), (F, "worry")])
            look = [(0, it), (0.35, None)]
            f_in = f_cl
        else:  # a fly buzzes around and goes into a yawning mouth
            it = make_item("bug", r=0.012)
            rnd = random.Random(3)
            pts = [mouth + fwd * 0.7 + side * 0.4 + Vector((0, 0, 0.25))]
            for k in range(5):
                pts.append(mouth + fwd * (0.55 - 0.1 * k) + side * rnd.uniform(-0.3, 0.3) + Vector((0, 0, rnd.uniform(-0.1, 0.2))))
            pts += [mouth + fwd * 0.08, mouth - fwd * 0.03 + Vector((0, 0, -0.01))]
            organs.along(it, pts, 1, f_in, ease=False)
            it.keyframe_insert("hide_render", frame=f_in + 3)
            it.hide_render = True  # hidden only once the mouth has shut on it
            it.keyframe_insert("hide_render", frame=f_in + 4)
            G._jaw(rig, [(1, 0), (int(F * .2), 0), (int(F * .26), 16), (f_in, 16), (f_in + 3, 0), (F, 0)])
            anim.face_track(rig, body, [(1, "neutral"), (f_in, "neutral"), (f_in + 4, "surprise"),
                                        (g0 - 2, "surprise"), (g0 + 6, "gulp"), (g1, "gulp"), (F, "worry")])
            turn(rig, "head", "X", -10)
            key_pose(rig, int(F * .26), nb)
            relaxed(rig)
            key_pose(rig, g0, nb)
            look = [(0, None)]
        # gulp: chin dips and pushes (the effort of swallowing), hand to the chest, then the head comes up
        relaxed(rig)
        turn(rig, "head", "X", 4)
        key_pose(rig, g0, nb)
        aim(rig, "upperarm01.R", (-0.25, -0.75, -0.35))
        nk, wr = _W(rig, "neck02"), _W(rig, "lowerarm01.R")
        aim(rig, "lowerarm01.R", (nk - wr) + Vector((0, -0.06, -0.13)))
        turn(rig, "neck01", "X", 6)
        turn(rig, "head", "X", 8)
        key_pose(rig, (g0 + g1) // 2, nb)
        turn(rig, "head", "X", -14)
        turn(rig, "neck01", "X", -6)
        key_pose(rig, g1, nb)
        turn(rig, "head", "X", -3)
        key_pose(rig, F, nb)
        G._throat_bulge(rig, body, g0, g1)
        cams = [(0, head + fwd * 0.75 + side * 0.25 + Vector((0, 0, -0.05))), (0.45, head + fwd * 0.62 + side * 0.18),
                (1, head + fwd * 0.95 + side * 0.32 + Vector((0, 0, -0.1)))]
        if act == "swallow":  # follow the toss, then settle on the face
            sc0 = bpy.context.scene
            aims = []
            for t in (0.0, 0.12, 0.22, 0.32):
                sc0.frame_set(max(1, round(1 + (F - 1) * t)))
                aims.append((t, it.matrix_world.translation * 0.7 + mouth * 0.3))
            sc0.frame_set(1)
            aims += [(0.45, mouth + fwd * 0.04), (0.6, mouth + Vector((0, 0, -0.04))), (1, mouth + Vector((0, 0, -0.07)))]
            cams[0] = (0, head + fwd * 0.9 + side * 0.25 + Vector((0, 0, -0.2)))
        else:
            aims = [(0, mouth + fwd * 0.3 * 0.6), (0.35, mouth + fwd * 0.04), (0.55, mouth + Vector((0, 0, -0.04))),
                    (1, mouth + Vector((0, 0, -0.07)))]
        camera_path(cams, aims, F, vertical, lens=50, fstop=2.4)
    else:
        if act == "relief":
            key_pose(rig, int(F * .12), nb)
            _pose_shrug(rig)
        elif act == "pain":
            key_pose(rig, int(F * .1), nb)
            _pose_pain(rig)
        elif act == "worry":
            key_pose(rig, int(F * .1), nb)
            turn(rig, "head", "X", -6)
            aim(rig, "upperarm01.R", (-0.25, -0.75, -0.35))
            nk, wr = _W(rig, "neck02"), _W(rig, "lowerarm01.R")
            aim(rig, "lowerarm01.R", (nk - wr) + Vector((0, -0.05, 0)))
        elif act == "choke":
            _choke(rig, body, nb, F)
        elif act == "phone":
            key_pose(rig, int(F * .1), nb)
            bpy.ops.mesh.primitive_cube_add(size=1)
            ph = bpy.context.object
            ph.name = "phone"
            ph.scale = (0.012, 0.07, 0.14)
            ph.data.materials.append(_mat("phone_m", "#111318", rough=0.2, coat=1.0))
            _pose_phone(rig, ph)
        if act != "choke":
            key_pose(rig, int(F * .3), nb)
            turn(rig, "head", "Y", 4)
            key_pose(rig, F, nb)
            G._jaw(rig, [(1, 0), (F, 0)])
        mood = {"relief": "relief", "pain": "pain", "worry": "worry", "phone": "worry", "choke": "pain"}.get(act, "neutral")
        anim.face_track(rig, body, [(1, "neutral"), (int(F * .12), "neutral"), (int(F * .3), mood), (F, mood)])
        wide = act in ("relief",)
        camera_path([(0, head + fwd * 1.1 + side * 0.3 + Vector((0, 0, -0.05))),
                     (1, head + fwd * (2.6 if wide else 1.5) + side * 0.5 + Vector((0, 0, -0.15)))],
                    [(0, head + Vector((0, 0, -0.15))), (1, head + Vector((0, 0, -0.35 if wide else -0.25)))],
                    F, vertical, lens=40, fstop=2.4)
    return look


# ---------------------------------------------------------------- x-ray

def xray(frames, vertical, spec):
    """See-through body. mode: travel (mouth -> stomach) | stuck (lodges in the throat) |
    pass (stomach -> through the intestines) | two (two magnets meet across loops) | hold (sits in the stomach, glowing)."""
    sets.living_room()
    F = frames
    rig, body = _person(spec.get("person", "a"))
    turn(rig, "head", "X", -6)
    key_pose(rig, 1)
    dim_lights(0.07)
    eyes = [o for o in bpy.data.objects if o.name.startswith("man_eyes")]
    organs.set_xray([body])
    for e in eyes:  # glass eyeballs in a glass head looked like goggles
        e.hide_render = True
    g = organs.gut(rig)
    kind, mode = spec.get("item", "coin"), spec.get("mode", "travel")
    r = {"bug": 0.016, "bone": 0.025}.get(kind, 0.016)
    it = make_item(kind, r=r, name="item")
    _xray_glow(it, kind)
    if kind in ("coin", "battery"):
        it.rotation_euler = (math.radians(80), 0, math.radians(-12))  # rides edge-on down the tube
    eso = [Vector(p) for p in g["eso_pts"]]
    stomach = g["stomach_center"] + Vector((0.01, 0, -0.03))
    coil = [Vector(p) for p in g["coil"]]
    chest, head = _W(rig, "spine03"), _W(rig, "head")
    belly = _W(rig, "spine05")
    focus_pts = []
    if mode == "travel":
        organs.along(it, eso + [stomach], int(F * .1), int(F * .8))
    elif mode == "stuck":
        stop = eso[0].lerp(eso[1], 0.85)
        organs.along(it, [eso[0], eso[0].lerp(stop, 0.5), stop], int(F * .08), int(F * .35))
        it.location = stop
        it.keyframe_insert("location", frame=F)
        _pulse_light(stop, F, int(F * .35), color=(1, 0.15, 0.1))
        focus_pts = [stop]
    elif mode == "pass":
        it.location = stomach
        it.keyframe_insert("location", frame=1)
        organs.along(it, [stomach] + coil[:: max(1, len(coil) // 10)], int(F * .12), int(F * .95), ease=False)
    elif mode == "hold":
        it.location = stomach
        _pulse_light(stomach, F, int(F * .2), color=(0.7, 0.9, 1.0), energy=4)
        focus_pts = [stomach]
    elif mode == "two":
        it2 = make_item(kind, r=r, name="item2")
        _xray_glow(it2, kind)
        a, b = coil[3], coil[16]  # two different loops of the gut, one row apart
        mid = (a + b) / 2
        organs.along(it, eso + [stomach, a], int(F * .02), int(F * .4))
        organs.along(it2, eso + [stomach, b], int(F * .22), int(F * .62))
        for o, p in ((it, a), (it2, b)):
            o.location = p
            o.keyframe_insert("location", frame=int(F * .72))
            o.location = mid + (p - mid).normalized() * 0.006
            o.keyframe_insert("location", frame=int(F * .78))
            o.keyframe_insert("location", frame=F)
        _pulse_light(mid, F, int(F * .78), color=(1, 0.15, 0.1))
        focus_pts = [mid]
    bpy.ops.object.light_add(type="POINT")
    L = bpy.context.object
    L.data.energy, L.data.color = 5, (1.0, 0.85, 0.6)
    L.parent = it
    # camera: aim follows the item
    sc = bpy.context.scene
    aims = []
    for i in range(7):
        t = i / 6
        sc.frame_set(max(1, round(1 + (F - 1) * t)))
        p = it.matrix_world.translation
        if focus_pts and t > 0.5:
            p = focus_pts[0]
        aims.append((t, p * 0.75 + chest * 0.25 + Vector((0, 0, 0.02))))
    sc.frame_set(1)
    close = mode in ("stuck", "two", "hold")
    end = (focus_pts[0] if focus_pts else (belly if mode == "pass" else chest))
    camera_path([(0, head + Vector((0.35, -0.95, 0.0))), (1, end + Vector((0.18, -0.55 if close else -1.0, 0.05)))],
                aims, F, vertical, lens=35, fstop=None)


def _xray_glow(o, kind):
    """On an x-ray, dense things light up: give the item (and its parts) a bright emissive look."""
    col = {"gum": "#ff7ab8", "seed": "#c8ffb0", "bug": "#ffe08a"}.get(kind, "#ffffff")
    m = _mat(f"xglow_{kind}", col, rough=0.3, emit=4.0 if kind in ("coin", "battery", "magnet") else 2.0)
    for ob in [o] + list(o.children):
        if ob.type == "MESH" or ob.type == "CURVE":
            for sl in ob.material_slots:
                sl.material = m


def _pulse_light(p, F, f0, color=(1, 0.2, 0.1), energy=3.0):
    bpy.ops.object.light_add(type="POINT", location=p + Vector((0, -0.03, 0)))
    L = bpy.context.object
    L.name = "alarm"
    L.data.color, L.data.shadow_soft_size = color, 0.02
    L.data.energy = 0
    L.data.keyframe_insert("energy", frame=max(1, f0 - 1))
    for k, f in enumerate(range(f0, F + 1, 6)):
        L.data.energy = energy if k % 2 == 0 else energy * 0.3
        L.data.keyframe_insert("energy", frame=f)


# ---------------------------------------------------------------- inside the body

def inside(frames, vertical, spec):
    """place: stomach | gut | eso. fx: none | dissolve (food melts) | sprout | wither | digest_bug |
    current (electric sparks) | burn (tissue darkens) | scratch | pinch (two magnets squeeze the wall)."""
    place, fx, kind = spec.get("place", "stomach"), spec.get("fx", "none"), spec.get("item", "gum")
    if place == "stomach":
        return _stomach(frames, vertical, kind, fx)
    if place == "gut":
        return _gut(frames, vertical, kind, fx, spec)
    return _eso(frames, vertical, kind, fx)


def _world(color):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = hex_rgba(color)


def _stomach(F, vertical, kind, fx):
    G.s3(F, vertical, {})  # cave, acid, bubbles, food (dissolving)
    old = bpy.data.objects["gum"]
    loc = old.location.copy()
    anim = old.animation_data.action if old.animation_data else None
    if kind != "gum":
        r = {"bone": 0.3 if vertical else 0.45, "magnet": 0.34, "coin": 0.26, "battery": 0.26}.get(kind, 0.22)
        it = make_item(kind, r=r, name="item")
        it.location = loc + Vector((0, 0, 0.06 if kind in ("coin", "battery") else 0.02))
        if kind in ("coin", "battery"):
            it.rotation_euler = (math.radians(62), 0, 0)
        if kind == "bone":
            it.rotation_euler = (math.radians(30), 0, math.radians(20))
        if anim and kind != "bug":
            _follow(it, old, rotate=kind not in ("coin", "battery"))
        old.hide_render = True
        old.name = "gum_hidden"
    else:
        it = old
        it.name = "item"
    if fx == "digest_bug":
        for o in [it] + list(it.children):
            o.keyframe_insert("scale", frame=1)
        it.scale = it.scale * 0.35
        it.keyframe_insert("scale", frame=F)
    if fx in ("sprout", "wither"):
        _vine(it.location, F, grow=fx == "sprout")
    return it


def _follow(o, src, rotate=True):
    """o rides along with src's animation (constraints: no action copying needed)."""
    c = o.constraints.new("COPY_LOCATION")
    c.target = src
    if rotate:
        c2 = o.constraints.new("COPY_ROTATION")
        c2.target = src


def _vine(base, F, grow=True):
    """The myth, drawn: a vine shoots up from the seed and a little watermelon swells (or it all shrivels)."""
    rnd = random.Random(8)
    pts = [base + Vector((0, 0, 0.05))]
    for k in range(1, 7):
        pts.append(base + Vector((math.sin(k * 1.3) * 0.18, rnd.uniform(-0.05, 0.05), 0.18 * k)))
    green = _mat("vine_m", "#3fa34d", rough=0.5)
    v = organs.tube("vine", pts, 0.035, green, resolution=16)
    cu = v.data
    a, b = (1, F * .7) if grow else (1, F * .6)
    cu.bevel_factor_end = 0.0 if grow else 1.0
    cu.keyframe_insert("bevel_factor_end", frame=int(a))
    cu.bevel_factor_end = 1.0 if grow else 0.0
    cu.keyframe_insert("bevel_factor_end", frame=int(b))
    for k in (2, 4):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.09, location=pts[k] + Vector((0.08, 0, 0)))
        lf = _smooth(bpy.context.object)
        lf.name = "leaf"
        lf.scale = (1.0, 0.25, 0.5)
        lf.data.materials.append(green)
        f_on = int(F * (0.25 + 0.12 * k / 2)) if grow else 1
        f_off = int(F * 0.45) if not grow else F
        lf.scale = (0, 0, 0) if grow else (1.0, 0.25, 0.5)
        lf.keyframe_insert("scale", frame=1 if grow else f_off - 8)
        lf.scale = (1.0, 0.25, 0.5) if grow else (0, 0, 0)
        lf.keyframe_insert("scale", frame=f_on if grow else f_off)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.28, location=pts[-1] + Vector((0.05, 0, 0.1)))
    mel = _smooth(bpy.context.object)
    mel.name = "melon"
    mel.scale = (1.2, 1, 0.95)
    mm = _mat("melon_m", "#2d6a2e", rough=0.35, coat=0.6)
    wave = mm.node_tree.nodes.new("ShaderNodeTexWave")
    wave.wave_type, wave.bands_direction = "BANDS", "Z"
    wave.inputs["Scale"].default_value = 3.0
    wave.inputs["Distortion"].default_value = 4.0
    ramp = mm.node_tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = hex_rgba("#1f4d20")
    ramp.color_ramp.elements[1].color = hex_rgba("#6fbf4a")
    mm.node_tree.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    mm.node_tree.links.new(ramp.outputs["Color"], mm.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    mel.data.materials.append(mm)
    s_full = Vector((1.2, 1, 0.95))
    if grow:
        mel.scale = (0, 0, 0)
        mel.keyframe_insert("scale", frame=int(F * .55))
        mel.scale = s_full
        mel.keyframe_insert("scale", frame=int(F * .85))
    else:  # shrivels and pops: no sunlight, no soil
        mel.keyframe_insert("scale", frame=1)
        mel.keyframe_insert("scale", frame=int(F * .2))
        mel.scale = (0, 0, 0)
        mel.keyframe_insert("scale", frame=int(F * .32))


def _gut(F, vertical, kind, fx, spec=None):
    G.s4(F, vertical, dict(spec or {}))
    old = bpy.data.objects["gum"]
    old.name = "item"
    if kind != "gum":
        r = {"bone": 0.24 if vertical else 0.32, "magnet": 0.26, "seed": 0.2, "bug": 0.2}.get(kind, 0.17)
        it = make_item(kind, r=r, name="item_" + kind)
        _follow(it, old, rotate=kind not in ("coin", "battery", "bone"))
        it.constraints[0].use_offset = True
        it.location = (0, 0, 0.07)
        if kind in ("coin", "battery"):
            it.rotation_euler = (math.radians(-60), 0, math.radians(15))  # face the camera ahead of it
        old.hide_render = True
        old.name = "gum_hidden"
        it.name = "item"
    return bpy.data.objects["item"]


def _eso_path(u):
    y = u * 10.0
    return Vector((0.25 * math.sin(y * 0.4), y, 0.15 * math.sin(y * 0.6)))


def _eso(F, vertical, kind, fx):
    """Inside the throat: a smooth pink tube; the item is lodged against the wall."""
    _world("#22080c")
    tun, _total = organs.intestine_tunnel(_eso_path, length_segs=260, ring=64, radius=0.55, seed=11)
    tun.name = "esophagus"
    m = tun.active_material
    m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.08
    u = 0.32
    p, t, s, up = organs._frame(_eso_path, u)
    it = make_item(kind, r=0.16 if kind != "bone" else (0.22 if vertical else 0.35), name="item")
    it.location = p - up * 0.32
    if kind in ("coin", "battery"):
        it.rotation_euler = t.to_track_quat("Z", "Y").to_euler()
        it.rotation_euler.rotate(Euler((0, math.radians(90), 0)))
    if kind == "bone":
        it.location = p + s * 0.1
        it.rotation_euler = (0, math.radians(70), math.radians(25))
    for k in range(5):
        bpy.ops.object.light_add(type="POINT", location=organs._frame(_eso_path, 0.15 + k * 0.08)[0])
        L = bpy.context.object
        L.data.energy, L.data.color = 18, (1, 0.75, 0.65)
    if fx in ("current", "burn"):
        _burn(it, p, up, F, sparks=fx == "current")
    if fx == "scratch":
        _pulse_light(it.location, F, int(F * .3), color=(1, 0.2, 0.15), energy=20)
    cam_a = organs._frame(_eso_path, u - 0.1)[0] + up * 0.05
    cam_b = organs._frame(_eso_path, u - (0.075 if vertical else 0.045))[0] + up * 0.02 + s * 0.08
    camera_path([(0, cam_a), (1, cam_b)], [(0, it.location + up * 0.05), (1, it.location)], F, vertical,
                lens=22, fstop=4.0, focus=it)
    return it


def _burn(it, p, up, F, sparks=True):
    """Where the battery touches the wet wall: blue sparks (current), then a spreading dark-red burn + fizz."""
    burn_m = _mat("burn_m", "#2a0606", rough=0.9)
    bn = burn_m.node_tree.nodes["Principled BSDF"]
    bn.inputs["Emission Color"].default_value = hex_rgba("#ff3a12")
    bn.inputs["Emission Strength"].default_value = 0.0
    bn.inputs["Emission Strength"].keyframe_insert("default_value", frame=1)
    bn.inputs["Emission Strength"].default_value = 0.6
    bn.inputs["Emission Strength"].keyframe_insert("default_value", frame=F)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.3, location=p - up * 0.5)
    spot = _smooth(bpy.context.object)
    spot.name = "burn"
    spot.data.materials.append(burn_m)
    spot.scale = (0.2, 0.2, 0.06)
    spot.keyframe_insert("scale", frame=1 if not sparks else F)
    spot.scale = (0.9, 0.9, 0.08) if not sparks else (0.2, 0.2, 0.06)
    spot.keyframe_insert("scale", frame=F)
    rnd = random.Random(4)
    if sparks:
        for k in range(4):
            bpy.ops.object.light_add(type="POINT", location=it.location + Vector((rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), -0.05)))
            L = bpy.context.object
            L.name = "spark"
            L.data.color, L.data.shadow_soft_size = (0.4, 0.7, 1.0), 0.01
            for f in range(1, F + 1, 3):
                L.data.energy = rnd.choice((0, 0, 40, 90))
                L.data.keyframe_insert("energy", frame=f)
    fizz = _mat("fizz", "#ffe0d0", rough=0.05)
    fizz.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.9
    for i in range(18):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=rnd.uniform(0.012, 0.03))
        b = bpy.context.object
        b.data.materials.append(fizz)
        start = it.location + Vector((rnd.uniform(-.25, .25), rnd.uniform(-.25, .25), -0.08))
        f0 = rnd.randint(1, max(2, F - 20))
        b.location = start
        b.keyframe_insert("location", frame=f0)
        b.location = start + up * rnd.uniform(0.2, 0.45)
        b.keyframe_insert("location", frame=f0 + 20)


# ---------------------------------------------------------------- line-up (episode hook / outro)

def lineup(frames, vertical, spec):
    """All seven things on the coffee table; the camera slides along them. fx=danger lights each by risk."""
    sets.living_room()
    F = frames
    order = ["gum", "seed", "bug", "coin", "bone", "magnet", "battery"]
    for o in list(bpy.data.objects):  # clear the props off the table
        if o.name.split(".")[0] in ("mug", "book", "book2", "gum_pack"):
            bpy.data.objects.remove(o)
    x0, y, z = -0.3 - 0.39, 0.16, 0.445
    items = []
    for i, k in enumerate(order):
        it = make_item(k, r=0.028 if k not in ("bone",) else 0.045, name=f"line_{k}")
        lift = {"coin": 0.003, "battery": 0.005, "seed": 0.008, "gum": 0.014, "bug": 0.018, "magnet": 0.016}.get(k, 0.004)
        it.location = (x0 + i * 0.13, y, z + lift)
        if k == "bone":
            it.rotation_euler = (0, 0, math.radians(90))
        items.append(it)
        if spec.get("drop"):  # they fall onto the table one by one, bounce and settle
            anim.drop_bounce(it, it.location.z, 1 + int(F * 0.055 * i), height=0.5, squash=0.22)
        if spec.get("fx") == "danger":
            bpy.ops.object.light_add(type="POINT", location=(it.location.x, y - 0.06, z + 0.07))
            L = bpy.context.object
            L.data.color = hex_rgba(DANGER[k])[:3]
            L.data.shadow_soft_size = 0.02
            L.data.energy = 0
            L.data.keyframe_insert("energy", frame=max(1, int(F * (0.1 + 0.1 * i)) - 4))
            L.data.energy = 1.5
            L.data.keyframe_insert("energy", frame=int(F * (0.1 + 0.1 * i)))
    a, b = items[0].location, items[-1].location
    back = -0.55 if vertical else -0.42
    camera_path([(0, a + Vector((0.0, back, 0.1))), (1, b + Vector((0.0, back, 0.1)))],
                [(0, a + Vector((0.0 if vertical else 0.05, 0, 0.0))), (1, b + Vector((0.0 if vertical else -0.05, 0, 0)))],
                F, vertical, lens=42, fstop=4.0)


def hero(frames, vertical, spec):
    """One thing, up close, on a plate on the coffee table: a slow, different camera move every time and a
    rim light in its danger colour (green = harmless, amber = careful, red = emergency).
    spec: item, count (a little pile), with (a second kind next to it for size), cam (push|orbit|low|top)."""
    import zlib
    sets.living_room()
    F = frames
    kind = spec.get("item", "coin")
    var = spec.get("var", zlib.crc32(repr(sorted(spec.items())).encode()))
    rnd = random.Random(var)
    for o in list(bpy.data.objects):
        if o.name.split(".")[0] in ("mug", "book", "book2", "gum_pack"):
            bpy.data.objects.remove(o)
    c = Vector((-0.3, 0.16, 0.445))
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.11, depth=0.012, location=c + Vector((0, 0, 0.006)))
    plate = _smooth(bpy.context.object)
    plate.name = "plate"
    bev = plate.modifiers.new("bev", "BEVEL")
    bev.width, bev.segments = 0.004, 3
    # contrast: light things go on a dark slate plate, dark things on white
    plate.data.materials.append(_mat("plate_m", "#2c3a52" if kind in ("bone", "gum", "coin") else "#f7f5f0",
                                     rough=0.3, coat=0.8))
    top = c.z + 0.013
    r = 0.022 if kind != "bone" else 0.06
    n = int(spec.get("count", 1))
    items = []
    for i in range(n):
        it = make_item(kind, r=r, name="item" if i == 0 else f"item_{i}")
        xy = Vector((0, 0, 0))
        if i:
            for _try in range(60):  # scatter without overlapping (no objects inside each other)
                a, d = rnd.uniform(0, 6.28), rnd.uniform(0.03, 0.08)
                xy = Vector((math.cos(a) * d, math.sin(a) * d, 0))
                if all((xy - (o.location - c).to_2d().to_3d()).length > 2.3 * r for o in items):
                    break
            it.rotation_euler.z = rnd.uniform(0, 6.28)
        if kind == "bone":
            it.rotation_euler = (0, math.radians(90), math.radians(25))  # lie flat on the plate
        it.location = c + xy
        bpy.context.view_layer.update()
        zmin = min(((o.matrix_world @ Vector(b)).z for o in [it] + list(it.children_recursive)
                    if o.type in ("MESH", "CURVE", "SURFACE") for b in o.bound_box), default=top)
        it.location.z += top - zmin + 0.0005  # sits ON the plate, never floating or sunk
        items.append(it)
    if spec.get("with"):
        w = make_item(spec["with"], r=0.022, name="item_with")
        w.location = c + Vector((0.06, 0.02, top - c.z + 0.004))
    # a small drop-in so the shot starts with motion
    for k, it in enumerate(items):
        anim.drop_bounce(it, it.location.z, 1 + int(F * 0.03 * k), height=0.05, squash=0.18, bounces=2)
    col = hex_rgba(DANGER.get(kind, "#ffd23f"))[:3]
    for pos, e in (((0.12, 0.2, 0.12), 6.0), ((-0.15, 0.18, 0.08), 3.0)):
        bpy.ops.object.light_add(type="POINT", location=c + Vector(pos))
        L = bpy.context.object
        L.data.color, L.data.energy, L.data.shadow_soft_size = col, e, 0.03
    bpy.ops.object.light_add(type="AREA", location=c + Vector((-0.2, -0.35, 0.4)))
    key = bpy.context.object
    key.data.energy, key.data.size = 25, 0.5
    key.rotation_euler = (math.radians(45), 0, math.radians(-30))
    mode = spec.get("cam") or ["push", "orbit", "low", "top"][var % 4]
    tgt = c + Vector((0, 0, 0.02))
    dist = 0.42 if vertical else 0.36
    if mode == "push":
        keys = [(0, tgt + Vector((0.05, -dist * 1.3, 0.16))), (1, tgt + Vector((0.02, -dist * 0.8, 0.09)))]
    elif mode == "orbit":
        keys = []
        for i in range(5):
            a = math.radians(-120 + 60 * i / 4)
            keys.append((i / 4, tgt + Vector((math.cos(a) * dist, math.sin(a) * dist, 0.12))))
    elif mode == "low":
        keys = [(0, tgt + Vector((-0.2, -dist, 0.03))), (1, tgt + Vector((0.15, -dist * 0.9, 0.05)))]
    else:  # top: looks down, then tilts to a hero angle
        keys = [(0, tgt + Vector((0.0, -0.06, dist * 1.1))), (1, tgt + Vector((0.04, -dist * 0.85, 0.14)))]
    camera_path(keys, [(0, tgt), (1, tgt)], F, vertical, lens=55, fstop=2.0, focus=items[0])


CHECKS = {
    "room": lambda spec: [("visible", "man", 0.0, 1.0, 0.03)] + (
        [("visible", "item", 0.1, 0.38, 0.00005), ("moves", "item", 0.1, 0.4, 0.2)] if spec.get("act", "swallow") == "swallow" else []),
    "xray": [("visible", "item", 0.15, 0.85, 0.0002)],
    "inside": [("visible", "item", 0.0, 1.0, 0.002)],
    "hero": [("visible", "item", 0.1, 1.0, 0.002)],
    "lineup": [("visible", "line_gum", 0.0, 0.15, 0.002), ("visible", "line_battery", 0.85, 1.0, 0.002)],
}
