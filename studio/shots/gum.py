"""Test story: 'What happens if you swallow gum?' (about 20 s, five shots)."""
import math
import random

import bpy
from mathutils import Vector

from .. import organs, sets
from ..human import aim, build_human, key_pose, relaxed, turn
from ..scenes import hex_rgba
from .common import camera_path, dim_lights

MAN = dict(location=(0.35, -0.3, 0))


def _man():
    rig, body = build_human(name="man", skin="#c98b62", shirt="#3a7bd5", pants="#2b2d42", hair="#2b1a10")
    rig.location = MAN["location"]
    rig.rotation_euler.z = math.radians(-12)
    relaxed(rig)
    return rig, body


def _jaw(rig, keys):
    """keys: [(frame, degrees open)]. Keyframes the jaw in quaternions (what key_pose uses)."""
    from mathutils import Euler
    jaw = rig.pose.bones["jaw"]
    jaw.rotation_mode = "QUATERNION"
    for f, a in keys:
        jaw.rotation_quaternion = Euler((math.radians(a), 0, 0)).to_quaternion()
        jaw.keyframe_insert("rotation_quaternion", frame=f)


def _chew(rig, f0, f1, step=5):
    _jaw(rig, [(f, 8 if i % 2 else 0) for i, f in enumerate(range(f0, f1, step))])


def _body_bones(rig):
    return [b.name for b in rig.pose.bones if b.name != "jaw"]


def _mouth(rig):
    bpy.context.view_layer.update()
    pb = rig.pose.bones
    m = rig.matrix_world
    return (m @ pb["oris01"].tail + m @ pb["oris05"].tail) / 2


def _head_fwd(rig):
    bpy.context.view_layer.update()
    pb = rig.pose.bones["head"]
    return ((rig.matrix_world @ pb.matrix).to_3x3() @ Vector((0, 0, 1))).normalized()


def _stick_to_bone(obj, rig, bone):
    """Parent obj to a bone, keeping its current world placement."""
    mw = obj.matrix_world.copy()
    obj.parent, obj.parent_type, obj.parent_bone = rig, "BONE", bone
    bpy.context.view_layer.update()
    obj.matrix_world = mw


def _throat_bulge(rig, body, f0, f1):
    """A lump that slides down the front of the neck: displace driven by a moving empty."""
    vg = body.vertex_groups.new(name="throat")
    groups = {body.vertex_groups[n].index for n in ("neck01", "neck02", "neck03") if n in body.vertex_groups}
    for v in body.data.vertices:
        w = sum(g.weight for g in v.groups if g.group in groups)
        if w > 0.05:
            vg.add([v.index], min(1.0, w), "REPLACE")
    em = bpy.data.objects.new("bulge", None)
    bpy.context.collection.objects.link(em)
    em.scale = (0.045, 0.045, 0.05)
    tex = bpy.data.textures.new("bulge_t", "BLEND")
    tex.progression = "SPHERICAL"
    d = body.modifiers.new("gulp", "DISPLACE")
    d.texture, d.texture_coords, d.texture_coords_object = tex, "OBJECT", em
    d.vertex_group, d.mid_level, d.strength = "throat", 0.0, 0.0
    body.modifiers.move(body.modifiers.find("gulp"), 1)  # right after the armature, before subsurf
    m = rig.matrix_world
    top = m @ rig.pose.bones["neck03"].head
    bot = m @ rig.pose.bones["neck01"].head + Vector((0, 0, -0.015))
    fwd = (m.to_3x3() @ Vector((0, -1, 0))).normalized()
    for f, p, s in ((f0 - 1, top, 0.0), (f0 + 3, top, 0.06), (f1 - 3, bot, 0.055), (f1 + 2, bot, 0.0)):
        em.location = p + fwd * 0.055
        em.keyframe_insert("location", frame=f)
        d.strength = s
        d.keyframe_insert("strength", frame=f)
    return em


def s1(frames, vertical, spec):
    """Close on his face: he blows a bubble, it pops, he gasps - and the gum slides down his throat (gulp)."""
    sets.living_room()
    rig, body = _man()
    F = frames
    fb0, fpop, fgasp, fg0, fg1 = int(F * .16), int(F * .35), int(F * .42), int(F * .5), int(F * .8)
    key_pose(rig, 1)
    _chew(rig, 1, fb0 + 4)
    mouth, fwd = _mouth(rig), _head_fwd(rig)
    # the bubble grows out of his lips
    lips = mouth.copy()
    mouth = mouth + Vector((0, 0, 0.012))
    bub = organs.gum_ball(mouth + fwd * 0.004, r=0.07, color="#ff7ab8")
    bub.name = "bubble"
    bub.modifiers["lumpy"].strength = 0.002
    bub.scale = (1, 1, 1)
    bm = bub.active_material.node_tree.nodes["Principled BSDF"]
    bm.inputs["Roughness"].default_value = 0.15
    bm.inputs["Coat Weight"].default_value = 0.6
    _stick_to_bone(bub, rig, "head")
    loc0 = bub.location.copy()
    off = bub.matrix_world.to_3x3().inverted() @ fwd
    for f, sc_ in ((1, 0.02), (fb0, 0.05), (fpop - 1, 1.0), (fpop, 0.0)):
        bub.scale = (sc_, sc_, sc_)
        bub.location = loc0 + off * 0.07 * sc_
        bub.keyframe_insert("scale", frame=f)
        bub.keyframe_insert("location", frame=f)
    # pop: thin shreds fly out and fall
    rnd = random.Random(1)
    centre = mouth + fwd * 0.07
    for i in range(5):
        sh = organs.gum_ball(centre, r=0.008, color="#ff7ab8")
        sh.name = "shred"
        sh.scale = (1.4, 1.4, 0.25)
        sh.hide_render = True
        sh.keyframe_insert("hide_render", frame=fpop - 1)
        sh.hide_render = False
        sh.keyframe_insert("hide_render", frame=fpop)
        sh.keyframe_insert("location", frame=fpop)
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.3, 1))).normalized()
        sh.location = centre + d * 0.16 + Vector((0, 0, -0.08))
        sh.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), 0)
        sh.keyframe_insert("location", frame=fpop + 4)
        sh.keyframe_insert("rotation_euler", frame=fpop + 4)
        sh.hide_render = True
        sh.keyframe_insert("hide_render", frame=fpop + 5)
    # the leftover wad sits on his lips, then he gasps and it's sucked in
    wad = organs.chewed_gum(lips + fwd * 0.004 + Vector((0, 0, 0.004)), r=0.011, color="#ff5fa8")
    wad.name = "gum_wad"
    _stick_to_bone(wad, rig, "head")
    wl = wad.location.copy()
    for f, sc_, inward in ((fpop - 1, 0.0, 0), (fpop, 1.0, 0), (fgasp, 1.0, 0), (fgasp + 5, 0.5, 0.03), (fgasp + 6, 0.0, 0.03)):
        wad.scale = (sc_, sc_, sc_)
        wad.location = wl - off * inward
        wad.keyframe_insert("scale", frame=f)
        wad.keyframe_insert("location", frame=f)
    # gasp, then gulp: chin up, hand flies to the throat
    nb = _body_bones(rig)
    key_pose(rig, fgasp, nb)
    turn(rig, "head", "X", -8)
    key_pose(rig, fgasp + 4, nb)
    key_pose(rig, fg0, nb)
    turn(rig, "head", "X", -10)
    turn(rig, "neck01", "X", -6)
    aim(rig, "upperarm01.R", (-0.25, -0.75, -0.35))
    nk = rig.matrix_world @ rig.pose.bones["neck02"].head
    wr = rig.matrix_world @ rig.pose.bones["lowerarm01.R"].head
    aim(rig, "lowerarm01.R", (nk - wr) + Vector((0, -0.06, -0.13)))
    key_pose(rig, fg0 + 8, nb)
    key_pose(rig, F, nb)
    _jaw(rig, [(fb0 + 4, 0), (fgasp, 0), (fgasp + 4, 10), (fg0 - 2, 10), (fg0 + 3, 0), (F, 0)])
    _throat_bulge(rig, body, fg0, fg1)
    head = rig.matrix_world @ rig.pose.bones["head"].head
    side = Vector((fwd.y, -fwd.x, 0)).normalized()
    eye = lambda dist, lift, sd: head + fwd * dist + side * sd + Vector((0, 0, lift))  # noqa: E731
    camera_path([(0, eye(0.8, 0.02, 0.25)), (0.4, eye(0.6, 0.0, 0.2)), (1, eye(0.95, -0.1, 0.35))],
                [(0, mouth + fwd * 0.04), (0.3, mouth + fwd * 0.05 + Vector((0, 0, -0.035))), (0.4, mouth + fwd * 0.05), (0.55, mouth + Vector((0, 0, -0.04))),
                 (1, mouth + Vector((0, 0, -0.06)))],
                frames, vertical, lens=50, fstop=2.0)


def s2(frames, vertical, spec):
    """X-ray: the room goes dark, his body turns see-through, the gum slides down into the stomach."""
    sets.living_room()
    rig, body = _man()
    turn(rig, "head", "X", -8)
    key_pose(rig, 1)
    dim_lights(0.07)
    eyes = [o for o in bpy.data.objects if o.name.startswith("man_eyes")]
    organs.set_xray([body] + eyes)
    g = organs.gut(rig)
    gum = organs.chewed_gum(r=0.02, color="#ff3f9e")
    pts = [Vector(p) for p in g["eso_pts"]] + [g["stomach_center"] + Vector((0.01, 0, -0.03))]
    organs.along(gum, pts, int(frames * 0.12), int(frames * 0.85))
    # pulse light that follows the gum so the eye goes to it
    bpy.ops.object.light_add(type="POINT")
    L = bpy.context.object
    L.data.energy, L.data.color = 6, (1.0, 0.5, 0.75)
    L.parent = gum
    chest = rig.matrix_world @ rig.pose.bones["spine03"].head
    head = rig.matrix_world @ rig.pose.bones["head"].head
    # the camera's aim follows the gum (sampled from its own animation) so it never leaves the frame
    sc = bpy.context.scene
    aim_keys = []
    for i in range(7):
        t = i / 6
        sc.frame_set(max(1, round(1 + (frames - 1) * t)))
        aim_keys.append((t, gum.matrix_world.translation * 0.75 + chest * 0.25 + Vector((0, 0, 0.03))))
    sc.frame_set(1)
    camera_path([(0, head + Vector((0.35, -0.9, 0.05))), (1, chest + Vector((0.3, -1.05, -0.15)))],
                aim_keys, frames, vertical, lens=35, fstop=None)


def _cave(color="#c2566a", r=3.0, seed=3):
    """Inside of an organ: a lumpy fleshy sphere seen from the inside."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=r)
    o = bpy.context.object
    o.name = "cave"
    for p in o.data.polygons:
        p.use_smooth = True
    tex = bpy.data.textures.new("cave_n", "CLOUDS")
    tex.noise_scale = 0.9
    d = o.modifiers.new("lumps", "DISPLACE")
    d.texture, d.strength = tex, 0.55
    o.data.materials.append(organs.flesh_material("cave_m", color, emit=0.25))
    return o


def s3(frames, vertical, spec):
    """Inside the stomach: green acid, bubbles, food bits - the gum bobs there, untouched."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = hex_rgba("#2a0b12")
    _cave()
    # acid pool
    bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, -0.9))
    pool = bpy.context.object
    sub = pool.modifiers.new("s", "SUBSURF")
    sub.subdivision_type, sub.levels, sub.render_levels = "SIMPLE", 6, 6
    tex = bpy.data.textures.new("waves", "CLOUDS")
    tex.noise_scale = 0.5
    dp = pool.modifiers.new("w", "DISPLACE")
    dp.texture, dp.strength = tex, 0.12
    acid = bpy.data.materials.new("acid")
    acid.use_nodes = True
    b = acid.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgba("#9be15d")
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Transmission Weight"].default_value = 0.6
    b.inputs["Emission Color"].default_value = hex_rgba("#7bd44a")
    b.inputs["Emission Strength"].default_value = 1.2
    pool.data.materials.append(acid)
    # animate the waves by moving the texture origin
    em = bpy.data.objects.new("wave_origin", None)
    sc.collection.objects.link(em)
    dp.texture_coords, dp.texture_coords_object = "OBJECT", em
    em.keyframe_insert("location", frame=1)
    em.location = (0.4, 0.3, 0)
    em.keyframe_insert("location", frame=frames)
    gum = organs.chewed_gum(r=0.22, color="#ff3f9e")
    for i, f in enumerate(range(1, frames + 1, 10)):
        gum.location = (0.0, 0.0, -0.78 + (0.06 if i % 2 else 0.0))
        gum.rotation_euler = (0.04 * math.sin(i), 0.05 * math.cos(i), 0.12 * i)
        gum.keyframe_insert("location", frame=f)
        gum.keyframe_insert("rotation_euler", frame=f)
    rnd = random.Random(2)
    bub = bpy.data.materials.new("bubble")
    bub.use_nodes = True
    bb = bub.node_tree.nodes["Principled BSDF"]
    bb.inputs["Base Color"].default_value = hex_rgba("#d9ffb8")
    bb.inputs["Transmission Weight"].default_value = 0.9
    bb.inputs["Roughness"].default_value = 0.02
    for i in range(26):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=rnd.uniform(0.02, 0.07))
        o = bpy.context.object
        o.data.materials.append(bub)
        x, y = rnd.uniform(-1.6, 1.6), rnd.uniform(-1.2, 1.6)
        f0 = rnd.randint(1, frames)
        o.location = (x, y, -0.9)
        o.keyframe_insert("location", frame=f0)
        o.location = (x + rnd.uniform(-0.1, 0.1), y, -0.9 + rnd.uniform(0.6, 1.4))
        o.keyframe_insert("location", frame=f0 + 40)
    food = organs.flesh_material("food", "#d9a066", wet=True)
    spots = [(-0.5, 0.05), (0.55, 0.25), (-0.25, 0.7), (0.3, 0.9), (-1.2, 0.6), (1.2, 0.8), (-0.8, 1.5), (0.9, 1.6)]
    for x, y in spots:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=rnd.uniform(0.1, 0.17), location=(x, y, -0.85))
        o = bpy.context.object
        o.scale = (1.0, rnd.uniform(0.6, 1.0), rnd.uniform(0.5, 0.8))
        for pp in o.data.polygons:
            pp.use_smooth = True
        o.data.materials.append(food)
        o.keyframe_insert("rotation_euler", frame=1)
        o.keyframe_insert("scale", frame=1)
        o.keyframe_insert("location", frame=1)
        o.rotation_euler.z += 1.0
        o.scale = o.scale * 0.2  # the acid eats the food away... but not the gum
        o.location.z -= 0.06
        o.keyframe_insert("rotation_euler", frame=frames)
        o.keyframe_insert("scale", frame=frames)
        o.keyframe_insert("location", frame=frames)
    for loc, col, e in (((0, -1.2, 0.8), (1, 0.6, 0.5), 350), ((1.5, 1.0, 0.5), (0.6, 1, 0.5), 160), ((-1.4, 0.8, 0.6), (1, 0.5, 0.6), 160)):
        bpy.ops.object.light_add(type="POINT", location=loc)
        L = bpy.context.object
        L.data.energy, L.data.color = e, col
    camera_path([(0, (0.9, -1.9, -0.35)), (1, (0.35, -0.95, -0.55))], [(0, (0, 0, -0.75)), (1, (0, 0, -0.72))],
                frames, vertical, lens=28, fstop=2.4)


def _gut_path(u):
    y = u * 16.0
    return Vector((0.9 * math.sin(y * 0.35), y, 0.35 * math.sin(y * 0.5 + 1.0)))


def _surge(t, n=3):
    """0..1 progress that moves in pushes (peristalsis): fast during a squeeze, nearly still between."""
    x = t * n
    k = int(min(x, n - 1e-6))
    f = x - k
    s = 0.5 - 0.5 * math.cos(math.pi * min(1.0, f / 0.6))
    return (k + s) / n


def s4(frames, vertical, spec):
    """Inside the small intestine: a ring of muscle squeezes shut behind the gum and pushes it (and the food) forward."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = hex_rgba("#2a0a10")
    u0, u1 = 0.10, 0.30
    keys_u = [0.06 + i * 0.008 for i in range(36)]
    tun, total = organs.intestine_tunnel(_gut_path, squeeze_at=keys_u)
    blocks = tun.data.shape_keys.key_blocks
    gum = organs.chewed_gum(r=0.23, color="#ff3f9e")
    food_m = organs.flesh_material("chyme", "#c99a4e", emit=0.05)
    rnd = random.Random(9)
    food = []
    for k in range(7):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=rnd.uniform(0.07, 0.14))
        o = bpy.context.object
        o.scale = (1, rnd.uniform(0.7, 1), rnd.uniform(0.5, 0.8))
        for pp in o.data.polygons:
            pp.use_smooth = True
        o.data.materials.append(food_m)
        food.append((o, rnd.uniform(-0.045, -0.012), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 6)))

    def at(u, side=0.0, down=0.38):
        p, t, s, up = organs._frame(_gut_path, u)
        return p + s * side - up * down

    step = 2
    for f in range(1, frames + 1, step):
        tt = (f - 1) / max(1, frames - 1)
        ug = u0 + (u1 - u0) * _surge(tt)
        gum.location = at(ug)
        gum.rotation_euler = (ug * 40, 0.3, ug * 15)
        gum.keyframe_insert("location", frame=f)
        gum.keyframe_insert("rotation_euler", frame=f)
        for o, du, sd, ph in food:
            o.location = at(ug + du, sd, 0.5)
            o.rotation_euler = (ph + ug * 30, ph, 0)
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
        # the squeeze ring sits just behind the gum, strongest while it pushes
        x = tt * 3 - int(min(tt * 3, 2.999))
        amp = math.sin(math.pi * min(1.0, x / 0.75)) if x < 0.75 else 0.0
        wave = ug - 0.042  # squeeze ring stays behind the item (it pushes, it never swallows it)
        for uk, kb in zip(keys_u, blocks[1:]):
            kb.value = amp * math.exp(-((uk - wave) / 0.012) ** 2)
            kb.keyframe_insert("value", frame=f)
    # light: one soft light near the camera, warm lights down the tunnel
    for k in range(9):
        bpy.ops.object.light_add(type="POINT", location=at(0.01 + k * 0.045, 0, -0.2))
        L = bpy.context.object
        L.data.energy, L.data.color, L.data.shadow_soft_size = 40, (1, 0.75, 0.65), 0.3
    ck, tk = [], []
    for i in range(9):
        tt = i / 8
        ug = u0 + (u1 - u0) * _surge(tt)
        ck.append((tt, at(ug + 0.07, 0.1, -0.2)))
        tk.append((tt, at(ug - 0.004, 0, 0.36)))
    cam, _ = camera_path(ck, tk, frames, vertical, lens=20, fstop=3.5, focus=gum)
    bpy.ops.object.light_add(type="POINT")
    L = bpy.context.object
    L.data.energy, L.data.shadow_soft_size = 25, 0.4
    L.parent = cam


def _bez(pts, u):
    """Catmull-Rom position along points, u in 0..1."""
    n = len(pts) - 1
    x = max(0.0, min(0.999, u)) * n
    i = int(x)
    t = x - i
    p0, p1 = pts[max(i - 1, 0)], pts[i]
    p2, p3 = pts[min(i + 1, n)], pts[min(i + 2, n)]
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)


def s5(frames, vertical, spec):
    """Back in the room: relief. Shrug, camera pulls back."""
    sets.living_room()
    rig, body = _man()
    key_pose(rig, 1)
    # shrug: shoulders up, forearms out, palms up
    for s, sx in (("L", 1), ("R", -1)):
        turn(rig, f"clavicle.{s}", "Y", sx * -8)
        aim(rig, f"lowerarm01.{s}", (sx * 0.55, -0.7, -0.1))
    turn(rig, "head", "Y", 8)
    key_pose(rig, int(frames * 0.35))
    key_pose(rig, frames)
    head = rig.matrix_world @ rig.pose.bones["head"].head
    camera_path([(0, (0.7, -1.3, 1.55)), (1, (1.4, -3.0, 1.4))],
                [(0, head + Vector((0, 0, -0.15))), (1, head + Vector((-0.2, 0.2, -0.55)))],
                frames, vertical, lens=32, fstop=2.2)


# What the frame-logic checker (studio/inspect.py) must see in each shot.
# (rule, object name prefix, from, to [fraction of the shot], parameter)
CHECKS = {
    "s1": [("visible", "man", 0.0, 1.0, 0.05), ("visible", "bubble", 0.2, 0.34, 0.01), ("visible", "gum_wad", 0.36, 0.41, 0.0003),
           ("moves", "bubble", 0.16, 0.34, 0.01), ("moves", "bulge", 0.5, 0.8, 0.02)],
    "s2": [("visible", "gum", 0.15, 0.85, 0.0003), ("moves", "gum", 0.12, 0.85, 0.2), ("visible", "stomach", 0.6, 1.0, 0.002)],
    "s3": [("visible", "gum", 0.0, 1.0, 0.01), ("moves", "Icosphere", 0.0, 1.0, 0.03)],
    "s4": [("visible", "gum", 0.0, 1.0, 0.004), ("moves", "gum", 0.0, 1.0, 1.0)],
    "s5": [("visible", "man", 0.0, 1.0, 0.05)],
}
