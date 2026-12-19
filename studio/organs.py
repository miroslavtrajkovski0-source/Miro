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


def glassy(m, amount=0.45):
    """Make an organ material partly see-through, so what travels inside it stays visible."""
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    bsdf = nt.nodes["Principled BSDF"]
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = amount
    nt.links.new(bsdf.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m["see_through"] = True
    return m


def set_xray(objs, amount_frames=None, color="#9fd8ff"):
    """Swap every material on these objects for the x-ray shell (instant). Returns the material."""
    xm = xray_material(color=color)
    for o in objs:
        if o.type != "MESH":
            continue
        for md in o.modifiers:  # fuzzy particle hair inside a glass head read as spooky
            if md.type == "PARTICLE_SYSTEM":
                md.show_render = md.show_viewport = False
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
    pb = rig.pose.bones
    if "oris01" in pb and "oris05" in pb:  # lips -> back of the mouth (start of the throat)
        lips = (T("oris01") + T("oris05")) / 2
        fwd = (rig.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
        mouth = lips - fwd * 0.06 + Vector((0, 0, -0.01))
    else:
        mouth = (P("head") * 0.4 + T("head") * 0.6) + Vector((0, -0.06, -0.02))
    return {"mouth": mouth,
            "neck": P("neck01"), "chest": P("spine03"), "belly": P("spine04"), "hip": P("spine05"),
            "head": P("head")}


def gut(rig):
    """Esophagus + stomach + coiled intestines inside the character. Returns dict of objects and path points."""
    L = body_landmarks(rig)
    mouth, neck, chest, belly, hip = L["mouth"], L["neck"], L["chest"], L["belly"], L["hip"]
    pink = glassy(flesh_material("eso", "#e07a8a", emit=0.6), 0.55)
    eso_pts = [mouth, neck + Vector((0, 0.02, 0)), chest + Vector((0.0, 0.03, 0)),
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
    stomach.data.materials.append(glassy(flesh_material("stomach_m", "#ef8f6f", emit=0.5), 0.35))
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
    gut_m = glassy(flesh_material("gut_m", "#f2a07b", emit=0.45), 0.4)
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


def _frame(path, u, du=1e-3):
    p = path(u)
    t = (path(min(1.0, u + du)) - path(max(0.0, u - du))).normalized()
    side = t.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(t).normalized()
    return p, t, side, up


def villi_material(name="villi", color="#cf5a63", deep="#5e1222", emit=0.12):
    """Wet gut lining: fine velvet bumps (villi), darker in the creases, glossy mucus coat."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.44, 0.56
    ramp.color_ramp.elements[0].color = hex_rgba(deep)
    ramp.color_ramp.elements[1].color = hex_rgba(color)
    nt.links.new(geo.outputs["Pointiness"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.3
    b.inputs["Coat Weight"].default_value = 0.45
    b.inputs["Coat Roughness"].default_value = 0.18
    b.inputs["Subsurface Weight"].default_value = 0.0  # SSS cost ~30% render time for no visible gain here
    b.inputs["Emission Color"].default_value = hex_rgba(color)
    b.inputs["Emission Strength"].default_value = emit
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"  # smooth F1 looks similar but renders ~2.5x slower
    vor.inputs["Scale"].default_value = 55
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 6
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.3
    nt.links.new(nz.outputs["Fac"], add.inputs[0])
    nt.links.new(vor.outputs["Distance"], add.inputs[2])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(add.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Coat Normal"])
    return m


def intestine_tunnel(path, length_segs=520, ring=72, radius=0.8, squeeze_at=(), seed=4, colors=None, squeeze=0.5):
    """Inside of the small intestine as a mesh: wavy circular folds, lumpy walls, closed far end.

    path(u) -> Vector for u in 0..1. squeeze_at: list of u values; each gets a shape key that
    pinches the tube there (keyframe their values to make a travelling peristalsis wave).
    """
    import bmesh
    import random
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 6.28) for _ in range(6)]

    def rad(u, th, uL):
        fold = 0.5 + 0.5 * math.cos(2 * math.pi * uL / 0.32 + 0.9 * math.sin(3 * th + ph[0]) + 0.5 * math.sin(5 * th + uL))
        fold = fold ** 3  # sharp ridges, wide valleys
        lump = 0.06 * math.sin(2 * th + uL * 1.7 + ph[1]) + 0.05 * math.sin(3 * th - uL * 2.3 + ph[2])
        return radius * (1.0 - 0.2 * fold + lump)

    # arc length scale for fold spacing
    total = sum((path((i + 1) / 200) - path(i / 200)).length for i in range(200))
    me = bpy.data.meshes.new("intestine")
    bm = bmesh.new()
    frames = [_frame(path, i / length_segs) for i in range(length_segs + 1)]
    verts, base = [], []
    for i, (p, t, s, up) in enumerate(frames):
        u = i / length_segs
        row = []
        for j in range(ring):
            th = 2 * math.pi * j / ring
            d = s * math.cos(th) + up * math.sin(th)
            row.append(bm.verts.new(p + d * rad(u, th, u * total)))
            base.append((p, d))
        verts.append(row)
    for i in range(length_segs):
        for j in range(ring):
            a, b2 = verts[i][j], verts[i][(j + 1) % ring]
            c, d = verts[i + 1][(j + 1) % ring], verts[i + 1][j]
            bm.faces.new((a, d, c, b2))  # normals point inward
    # cap the far end so the camera never sees a black hole
    bm.faces.new(list(reversed(verts[-1])))
    bm.faces.new(list(verts[0]))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("intestine", me)
    bpy.context.collection.objects.link(o)
    for p in me.polygons:
        p.use_smooth = True
    if squeeze_at:
        o.shape_key_add(name="Basis")
        for k, uc in enumerate(squeeze_at):
            sk = o.shape_key_add(name=f"squeeze{k}")
            for i in range(length_segs + 1):
                u = i / length_segs
                w = math.exp(-((u - uc) * total / 0.4) ** 2)
                if w < 0.01:
                    continue
                for j in range(ring):
                    idx = i * ring + j
                    p, d = base[idx]
                    co = me.vertices[idx].co
                    r0 = (co - p).length
                    sk.data[idx].co = p + d * (r0 * (1 - squeeze * w))
    o.data.materials.append(villi_material(*(colors or ())))
    return o, total


def chewed_gum(loc=(0, 0, 0), r=0.2, color="#ff6fae"):
    """A chewed lump of gum: squashed, folded, with tooth dents - not a perfect ball."""
    o = gum_ball(loc, r, color)
    o.scale = (1.25, 0.95, 0.72)
    o.modifiers["lumpy"].strength = r * 0.45
    tex = bpy.data.textures.new("teeth", "VORONOI")
    tex.noise_scale = 0.35
    d = o.modifiers.new("dents", "DISPLACE")
    d.texture, d.strength, d.mid_level = tex, -r * 0.18, 0.0
    sub = o.modifiers.new("smooth", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return o


def chyme_material(name="chyme", color="#d8a23a", deep="#8a5a1c"):
    """Wet, glossy digestive fluid with streaks that can be scrolled along the flow (node 'flow')."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.name = "flow"
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type, wave.bands_direction = "BANDS", "X"
    wave.inputs["Scale"].default_value = 1.6
    wave.inputs["Distortion"].default_value = 9.0
    wave.inputs["Detail"].default_value = 3.0
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.5
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"
    mix.inputs[1].default_value = 0.6
    nt.links.new(wave.outputs["Fac"], mix.inputs[0])
    nt.links.new(nz.outputs["Fac"], mix.inputs[2])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.95
    ramp.color_ramp.elements[0].color = hex_rgba(deep)
    ramp.color_ramp.elements[1].color = hex_rgba(color)
    nt.links.new(mix.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.2
    b.inputs["Coat Weight"].default_value = 0.6
    b.inputs["Coat Roughness"].default_value = 0.12
    b.inputs["Emission Color"].default_value = hex_rgba(color)
    b.inputs["Emission Strength"].default_value = 0.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.3
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def fluid_ribbon(path, u0, u1, down, half_width, segs=300, across=24, mat=None):
    """A liquid surface lying in the bottom of a tube along path(u), u0..u1. UV.x = arc length (m)."""
    import bmesh
    me = bpy.data.meshes.new("chyme")
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rows, arc, prev = [], [], None
    for i in range(segs + 1):
        u = u0 + (u1 - u0) * i / segs
        p, t, s, up = _frame(path, u)
        c = p - up * down
        arc.append(0.0 if prev is None else arc[-1] + (c - prev).length)
        prev = c
        rows.append([bm.verts.new(c + s * (half_width * (2 * j / across - 1))) for j in range(across + 1)])
    for i in range(segs):
        for j in range(across):
            f = bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                lp[uvl].uv = (arc[ii], jj / across)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("chyme", me)
    bpy.context.collection.objects.link(o)
    for pg in me.polygons:
        pg.use_smooth = True
    if mat:
        me.materials.append(mat)
    return o
