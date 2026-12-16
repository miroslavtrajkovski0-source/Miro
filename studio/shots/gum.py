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


def _chew(rig, f0, f1, step=6):
    jaw = rig.pose.bones["jaw"]
    jaw.rotation_mode = "XYZ"
    for i, f in enumerate(range(f0, f1, step)):
        jaw.rotation_euler = (math.radians(7 if i % 2 else 0), 0, 0)
        jaw.keyframe_insert("rotation_euler", frame=f)


def s1(frames, vertical, spec):
    """Living room. He chews... and gulps. Camera pushes in to his face."""
    sets.living_room()
    rig, body = _man()
    g = int(frames * 0.62)
    key_pose(rig, 1)
    _chew(rig, 1, g)
    key_pose(rig, g - 4)
    # gulp: chin up, hand flies to the throat
    turn(rig, "head", "X", -16)
    turn(rig, "neck01", "X", -6)
    aim(rig, "upperarm01.R", (-0.25, -0.75, -0.35))
    nk = rig.matrix_world @ rig.pose.bones["neck02"].head
    wr = rig.matrix_world @ rig.pose.bones["lowerarm01.R"].head
    aim(rig, "lowerarm01.R", (nk - wr) + Vector((0, -0.05, 0)))
    key_pose(rig, g + 5)
    key_pose(rig, frames)
    head = rig.matrix_world @ rig.pose.bones["head"].head
    camera_path([(0, (1.5, -3.2, 1.45)), (0.55, (1.0, -2.2, 1.55)), (1, (0.55, -1.15, 1.62))],
                [(0, head + Vector((-0.3, 0.3, -0.45))), (0.6, head + Vector((-0.05, 0, -0.1))), (1, head + Vector((0, 0, -0.05)))],
                frames, vertical, lens=32, fstop=2.0)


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
    gum = organs.gum_ball()
    pts = [Vector(p) for p in g["eso_pts"]] + [g["stomach_center"] + Vector((0.01, 0, -0.03))]
    organs.along(gum, pts, int(frames * 0.12), int(frames * 0.85))
    # pulse light that follows the gum so the eye goes to it
    bpy.ops.object.light_add(type="POINT")
    L = bpy.context.object
    L.data.energy, L.data.color = 6, (1.0, 0.5, 0.75)
    L.parent = gum
    chest = rig.matrix_world @ rig.pose.bones["spine03"].head
    head = rig.matrix_world @ rig.pose.bones["head"].head
    camera_path([(0, head + Vector((0.35, -0.9, 0.05))), (1, chest + Vector((0.3, -1.05, -0.15)))],
                [(0, head + Vector((0, 0, -0.12))), (1, g["stomach_center"] + Vector((0, 0, 0.02)))],
                frames, vertical, lens=35, fstop=None)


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
    gum = organs.gum_ball(r=0.22)
    for i, f in enumerate(range(1, frames + 1, 10)):
        gum.location = (0.0, 0.0, -0.78 + (0.06 if i % 2 else 0.0))
        gum.rotation_euler = (0.1 * i, 0.15 * i, 0.05 * i)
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
    for i in range(8):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=rnd.uniform(0.08, 0.18),
                                              location=(rnd.uniform(-1.8, 1.8), rnd.uniform(-0.5, 1.8), -0.85))
        o = bpy.context.object
        o.scale = (1.0, rnd.uniform(0.6, 1.0), rnd.uniform(0.5, 0.8))
        for pp in o.data.polygons:
            pp.use_smooth = True
        o.data.materials.append(food)
        o.keyframe_insert("rotation_euler", frame=1)
        o.rotation_euler.z += 1.0
        o.keyframe_insert("rotation_euler", frame=frames)
    for loc, col, e in (((0, -1.2, 0.8), (1, 0.6, 0.5), 350), ((1.5, 1.0, 0.5), (0.6, 1, 0.5), 160), ((-1.4, 0.8, 0.6), (1, 0.5, 0.6), 160)):
        bpy.ops.object.light_add(type="POINT", location=loc)
        L = bpy.context.object
        L.data.energy, L.data.color = e, col
    camera_path([(0, (0.9, -1.9, -0.35)), (1, (0.35, -0.95, -0.55))], [(0, (0, 0, -0.75)), (1, (0, 0, -0.72))],
                frames, vertical, lens=28, fstop=2.4)


def s4(frames, vertical, spec):
    """Through the intestine: ribbed tunnel, the gum gets squeezed along with everything else."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = hex_rgba("#1a0508")
    pts = [Vector((math.sin(i * 0.5) * 1.2, i * 1.6, math.cos(i * 0.4) * 0.6)) for i in range(12)]
    m = organs.flesh_material("tunnel", "#e38a7a", emit=0.3)
    t = organs.tube("tunnel", pts, 0.9, m, resolution=32)
    t.data.bevel_resolution = 12
    t.data.use_fill_caps = False
    # flip normals inward isn't needed for rendering; add rib rings
    for i in range(1, 60):
        u = i / 60
        p = _bez(pts, u)
        q = _bez(pts, min(1, u + 0.01)) - p
        bpy.ops.mesh.primitive_torus_add(major_radius=0.86, minor_radius=0.07, location=p)
        r = bpy.context.object
        r.rotation_euler = q.to_track_quat("Z", "Y").to_euler()
        r.data.materials.append(m)
        for pp in r.data.polygons:
            pp.use_smooth = True
    gum = organs.gum_ball(r=0.25)
    food = organs.flesh_material("food2", "#c9a05a")
    blobs = []
    for k in range(4):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.2)
        blobs.append(bpy.context.object)
        for pp in blobs[-1].data.polygons:
            pp.use_smooth = True
        blobs[-1].data.materials.append(food)
    u0, u1 = 0.18, 0.62
    for f in range(1, frames + 1, 4):
        tt = (f - 1) / max(1, frames - 1)
        u = u0 + (u1 - u0) * (tt + 0.03 * math.sin(tt * 18))  # pushed in waves (peristalsis)
        gum.location = _bez(pts, u) + Vector((0, 0, -0.4))
        gum.keyframe_insert("location", frame=f)
        for k, b in enumerate(blobs):
            b.location = _bez(pts, u + 0.035 * (k + 1)) + Vector((0.3 * math.sin(k * 2), 0, -0.45))
            b.keyframe_insert("location", frame=f)
    for k in range(6):
        bpy.ops.object.light_add(type="POINT", location=_bez(pts, 0.15 + k * 0.1))
        L = bpy.context.object
        L.data.energy, L.data.color = 90, (1, 0.7, 0.6)
    ck, tk = [], []
    for i in range(6):
        tt = i / 5
        u = u0 + (u1 - u0) * tt
        ck.append((tt, _bez(pts, u - 0.07) + Vector((0.1, 0, -0.05))))
        tk.append((tt, _bez(pts, u) + Vector((0, 0, -0.4))))
    camera_path(ck, tk, frames, vertical, lens=22, fstop=None)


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
