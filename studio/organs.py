"""X-ray body look and stylised organs (esophagus, stomach, intestines) placed from the rig's joints."""
import math

import bpy
from mathutils import Vector

from .scenes import hex_rgba


def xray_material(name="xray", color="#9fd8ff", strength=1.4):
    """See-through glowing shell: transparent in the middle, glowing at the silhouette (fresnel)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = nt.nodes["Material Output"]
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_rgba(color)
    em.inputs["Strength"].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 1.6
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    nt.links.new(pw.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def flesh_material(name, color, emit=0.0, wet=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgba(color)
    b.inputs["Roughness"].default_value = 0.25 if wet else 0.6
    b.inputs["Coat Weight"].default_value = 0.6 if wet else 0.0
    b.inputs["Subsurface Weight"].default_value = 0.3
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.3, 0.2)
    b.inputs["Subsurface Scale"].default_value = 0.05
    if emit:
        b.inputs["Emission Color"].default_value = hex_rgba(color)
        b.inputs["Emission Strength"].default_value = emit
    # soft bumpy surface
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 18
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def set_xray(objs, amount_frames=None, color="#9fd8ff"):
    """Swap every material on these objects for the x-ray shell (instant). Returns the material."""
    xm = xray_material(color=color)
    for o in objs:
        if o.type != "MESH":
            continue
        for i in range(len(o.material_slots)):
            o.material_slots[i].material = xm
    return xm


def tube(name, points, radius, mat, resolution=24):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 6
    cu.resolution_u = resolution
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, p in zip(sp.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat)
    return o


def body_landmarks(rig):
    bpy.context.view_layer.update()
    P = lambda b: rig.matrix_world @ rig.pose.bones[b].head  # noqa: E731
    T = lambda b: rig.matrix_world @ rig.pose.bones[b].tail  # noqa: E731
    return {"mouth": (P("head") * 0.4 + T("head") * 0.6) + Vector((0, -0.06, -0.02)),
            "neck": P("neck01"), "chest": P("spine03"), "belly": P("spine04"), "hip": P("spine05"),
            "head": P("head")}


def gut(rig):
    """Esophagus + stomach + coiled intestines inside the character. Returns dict of objects and path points."""
    L = body_landmarks(rig)
    mouth, neck, chest, belly, hip = L["mouth"], L["neck"], L["chest"], L["belly"], L["hip"]
    pink = flesh_material("eso", "#e07a8a", emit=0.6)
    eso_pts = [mouth + Vector((0, 0.05, 0)), neck + Vector((0, 0.02, 0)), chest + Vector((0.0, 0.03, 0)),
               belly + Vector((0.03, 0.0, 0.08))]
    eso = tube("esophagus", eso_pts, 0.017, pink)
    # stomach: J-shaped bean
    mb = bpy.data.metaballs.new("stomach")
    mb.resolution = mb.render_resolution = 0.012
    c = belly + Vector((0.04, 0.0, 0.03))
    for dx, dz, r in ((0.02, 0.04, 0.085), (0.06, -0.02, 0.09), (0.01, -0.07, 0.075), (-0.06, -0.08, 0.055)):
        e = mb.elements.new()
        e.co, e.radius = (c.x + dx, c.y, c.z + dz), r
    stomach = bpy.data.objects.new("stomach", mb)
    bpy.context.collection.objects.link(stomach)
    stomach.data.materials.append(flesh_material("stomach_m", "#ef8f6f", emit=0.5))
    # intestines: a meandering loop that fills the lower belly
    import random
    rnd = random.Random(5)
    coil = []
    base = hip + Vector((0, -0.01, 0.06))
    rows = 5
    for rI in range(rows):
        z = 0.06 - rI * 0.032
        xs = [-0.09 + k * 0.045 for k in range(5)]
        if rI % 2:
            xs.reverse()
        for x in xs:
            coil.append(base + Vector((x + rnd.uniform(-0.01, 0.01), rnd.uniform(-0.02, 0.02), z + rnd.uniform(-0.008, 0.008))))
    gut_m = flesh_material("gut_m", "#f2a07b", emit=0.45)
    intest = tube("intestines", coil, 0.016, gut_m, resolution=8)
    return {"eso": eso, "stomach": stomach, "intestines": intest, "eso_pts": eso_pts, "coil": coil,
            "stomach_center": c}


def gum_ball(loc=(0, 0, 0), r=0.018, color="#ff5fa2"):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r, location=loc)
    o = bpy.context.object
    o.name = "gum"
    o.scale = (1.15, 1.0, 0.85)
    for p in o.data.polygons:
        p.use_smooth = True
    tex = bpy.data.textures.new("gumbump", "CLOUDS")
    tex.noise_scale = 0.4
    d = o.modifiers.new("lumpy", "DISPLACE")
    d.texture = tex
    d.strength = r * 0.25
    m = bpy.data.materials.new("gum_m")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgba(color)
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Subsurface Weight"].default_value = 0.4
    b.inputs["Subsurface Radius"].default_value = (1, 0.4, 0.5)
    b.inputs["Subsurface Scale"].default_value = r
    b.inputs["Emission Color"].default_value = hex_rgba(color)
    b.inputs["Emission Strength"].default_value = 0.4
    o.data.materials.append(m)
    return o


def along(obj, points, f0, f1, ease=True):
    """Keyframe obj moving through points between frames f0..f1 (smooth)."""
    n = len(points)
    for i, p in enumerate(points):
        t = i / (n - 1)
        if ease:
            t = 0.5 - 0.5 * math.cos(math.pi * t)
        obj.location = p
        obj.keyframe_insert("location", frame=int(round(f0 + (f1 - f0) * t)))
