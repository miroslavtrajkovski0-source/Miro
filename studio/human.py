"""Semi-realistic human from the MakeHuman CC0 base mesh, rigged with the MakeHuman default skeleton.

Runs inside Blender (bpy). Units are metres, character faces -Y, feet on z=0.

    from studio.human import build_human
    rig, body = build_human(name="Max", skin="#e0ac8a", shirt="#3a7bd5", pants="#2b2d42", hair="#3b2416")
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "makehuman"
SCALE = 0.1  # MakeHuman decimetres -> metres

_cache = {}


def _load_obj():
    if "obj" in _cache:
        return _cache["obj"]
    verts, uvs, faces, group = [], [], [], None
    for line in (ASSETS / "base.obj").read_text().splitlines():
        if line.startswith("v "):
            x, y, z = map(float, line.split()[1:4])
            verts.append([x, y, z])
        elif line.startswith("vt "):
            uvs.append(tuple(map(float, line.split()[1:3])))
        elif line.startswith("g "):
            group = line.split()[1]
        elif line.startswith("f "):
            idx = [p.split("/") for p in line.split()[1:]]
            faces.append((group, [int(i[0]) - 1 for i in idx], [int(i[1]) - 1 if len(i) > 1 and i[1] else None for i in idx]))
    _cache["obj"] = (verts, uvs, faces)
    return _cache["obj"]


def _apply_target(verts, name, weight):
    path = ASSETS / f"{name}.target"
    for line in path.read_text().splitlines():
        if not line or line[0] == "#":
            continue
        p = line.split()
        i = int(p[0])
        verts[i][0] += float(p[1]) * weight
        verts[i][1] += float(p[2]) * weight
        verts[i][2] += float(p[3]) * weight


def _to_blender(v):
    # MakeHuman: Y up, faces +Z  ->  Blender: Z up, faces -Y ; metres
    return Vector((v[0] * SCALE, -v[2] * SCALE, v[1] * SCALE))


def _mat(name, color, rough=0.5, sss=0.0, sheen=0.0):
    from .scenes import hex_rgba
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgba(color)
    b.inputs["Roughness"].default_value = rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        b.inputs["Subsurface Scale"].default_value = 0.012
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    return m


def build_human(name="human", skin="#c98b62", shirt="#2f6fde", pants="#2b2d42", hair="#2b1a10", shoes="#1b1b1b",
                muscle=0.25, sleeves="short", location=(0, 0, 0), hair_strands=True, ethnicity=None):
    verts, uvs, faces = _load_obj()
    v = [list(x) for x in verts]
    for eth, wt in (ethnicity or {"caucasian": 1 / 3, "african": 1 / 3, "asian": 1 / 3}).items():
        _apply_target(v, f"{eth}-male-young", wt)
    if muscle:
        _apply_target(v, "universal-male-young-maxmuscle-averageweight", muscle)
    bv = [_to_blender(x) for x in v]
    ground = min(bv[i].z for g, f, _ in faces if g == "body" for i in f)
    for p in bv:
        p.z -= ground

    skel = json.loads((ASSETS / "default.mhskel").read_text())
    joints = {k: sum((bv[i] for i in ids), Vector()) / len(ids) for k, ids in skel["joints"].items()}
    J = lambda n: joints[n + "____head"]  # noqa: E731

    pelvis_z = J("pelvis.L").z + 0.02
    neck_z = J("neck01").z
    neck_j = J("neck01")
    arms = [(J("upperarm01.L"), J("wrist.L")), (J("upperarm01.R"), J("wrist.R"))]

    def arm_t(p):
        """0 at the shoulder, ~0.5 at the elbow, 1 at the wrist (>1 = hand); 9 if not on an arm."""
        for sh, wr in arms:
            d = wr - sh
            t = (p - sh).dot(d) / d.length_squared
            perp = ((p - sh) - d * t).length
            if -0.05 < t < 1.6 and perp < 0.11 + 0.04 * max(0.0, -t):
                if abs(p.x) > abs(sh.x) - 0.06:
                    return t
        return 9

    # scalp = head skin above the hairline: used for a short procedural haircut
    head_c = J("head")
    eye_z = (J("eye.L").z + J("eye.R").z) / 2

    weights_all = json.loads((ASSETS / "default_weights.mhw").read_text())["weights"]
    vregion = {}

    def cat(bn):
        for key, names in (("hand", ("wrist", "finger", "metacarpal")), ("forearm", ("lowerarm",)),
                           ("upperarm2", ("upperarm02",)), ("upperarm", ("upperarm01", "shoulder01")),
                           ("lowerleg", ("lowerleg",)), ("upperleg", ("upperleg",)), ("foot", ("foot", "toe")),
                           ("neck", ("neck",)), ("torso", ("spine", "pelvis", "breast", "clavicle", "root"))):
            if bn.startswith(names):
                return key
        return "head"
    for bn, pairs in weights_all.items():
        c = cat(bn)
        for vi, w in pairs:
            d = vregion.setdefault(vi, {})
            d[c] = d.get(c, 0) + w

    def region(f):
        acc = {}
        for i in f:
            for c, w in vregion.get(i, {}).items():
                acc[c] = acc.get(c, 0) + w
        return max(acc, key=acc.get) if acc else "head"

    covered_arm = {"short": {"upperarm", "upperarm2"}, "long": {"upperarm", "upperarm2", "forearm"}, "none": set()}[sleeves]
    keep_groups = {"body", "helper-tights"}
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    idx_layer = bm.verts.layers.int.new("mh_index")
    uv_layer = bm.loops.layers.uv.new("UV")
    bverts = [bm.verts.new(p) for p in bv]
    for i, bvx in enumerate(bverts):
        bvx[idx_layer] = i
    mats = {"skin": 0, "shirt": 1, "pants": 2, "hair": 3, "shoes": 4, "brow": 5}
    for g, f, ft in faces:
        if g not in keep_groups:
            continue
        cen = sum((bv[i] for i in f), Vector()) / len(f)
        reg = region(f)
        if g == "helper-tights":
            waist = pelvis_z + 0.04
            if reg in ("torso", "neck") and cen.z >= waist:
                # crew neck: a clean tilted cut (lower in front, higher at the back)
                dy = cen.y - neck_j.y
                if cen.z > neck_z - 0.03 + 0.5 * max(0.0, dy) - 0.35 * max(0.0, -dy):
                    continue
                mi = mats["shirt"]
            elif reg in covered_arm:
                mi = mats["shirt"]
            elif reg in ("upperleg", "lowerleg") or (reg == "torso" and cen.z < waist):
                mi = mats["pants"]
            else:
                continue
        else:  # body skin stays under the clothes (no holes); clothes are pushed out a bit
            if reg == "foot":
                mi = mats["shoes"]
            else:
                mi = mats["skin"]
                rel = cen - head_c
                if reg == "head" and eye_z + 0.006 < cen.z < eye_z + 0.04 and rel.y < -0.06 and 0.006 < abs(cen.x - head_c.x) < 0.07:
                    mi = mats["brow"]
                elif reg == "head" and (cen.z > eye_z + 0.055 + max(0.0, -rel.y) * 0.1 or (cen.z > eye_z + 0.01 and rel.y > -0.035)
                                      or (cen.z > eye_z - 0.07 and rel.y > 0.03)):
                    if cen.z > neck_z + 0.04:
                        mi = mats["hair"]
        try:
            face = bm.faces.new([bverts[i] for i in f])
        except ValueError:
            continue
        face.material_index = mi
        face.smooth = True
        if ft[0] is not None:
            for loop, ti in zip(face.loops, ft):
                loop[uv_layer].uv = uvs[ti]
    # drop unused verts but remember the original index for skin weights
    bmesh.ops.delete(bm, geom=[x for x in bverts if not x.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    body = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(body)
    for key, col, kw in (("skin", skin, {"rough": 0.45, "sss": 0.15}), ("shirt", shirt, {"rough": 0.8, "sheen": 0.4}),
                         ("pants", pants, {"rough": 0.85, "sheen": 0.3}), ("hair", hair, {"rough": 0.6}),
                         ("shoes", shoes, {"rough": 0.35}), ("brow", skin, {"rough": 0.45, "sss": 0.15})):
        me.materials.append(_mat(f"{name}_{key}", col, **kw))
    rest = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    rest.data.foreach_set("vector", [c for vx in me.vertices for c in vx.co])
    _brow_shader(me.materials[mats["brow"]], skin, hair, head_c.x, eye_z)
    for key in ("skin", "brow"):
        _flush_shader(me.materials[mats[key]], eye_z)
    # clothes and hair sit slightly off the skin; push them out a touch along normals
    me_bm = bmesh.new()
    me_bm.from_mesh(me)
    me_bm.normal_update()
    offset = {mats["shirt"]: 0.018, mats["pants"]: 0.02, mats["hair"]: 0.012, mats["shoes"]: 0.014}
    moved = set()
    for fc in me_bm.faces:
        if fc.material_index in offset:
            for vx in fc.verts:
                if vx.index not in moved:
                    vx.co += vx.normal * offset[fc.material_index]
                    moved.add(vx.index)
    me_bm.to_mesh(me)
    me_bm.free()

    # ---- armature
    arm_data = bpy.data.armatures.new(name + "_rig")
    rig = bpy.data.objects.new(name + "_rig", arm_data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    for bn, b in skel["bones"].items():
        e = eb.new(bn)
        e.head = joints[b["head"]]
        e.tail = joints[b["tail"]]
        if (e.tail - e.head).length < 1e-4:
            e.tail = e.head + Vector((0, 0, 0.01))
    for bn, b in skel["bones"].items():
        if b["parent"]:
            eb[bn].parent = eb[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")

    weights = json.loads((ASSETS / "default_weights.mhw").read_text())["weights"]
    remap = {}
    attr = me.attributes["mh_index"].data
    for new_i, a in enumerate(attr):
        remap[a.value] = new_i
    for bn, pairs in weights.items():
        vg = body.vertex_groups.new(name=bn)
        for vi, w in pairs:
            if vi in remap:
                vg.add([remap[vi]], w, "REPLACE")
    body.parent = rig
    mod = body.modifiers.new("rig", "ARMATURE")
    mod.object = rig
    sub = body.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 1

    _add_eyes(rig, v, ground, name)
    if hair_strands:
        _add_hair_strands(body, mats["hair"], hair)
    rig.location = location
    return rig, body


def _flush_shader(m, eye_z, red="#d6453f"):
    """Face goes red when the object's custom prop 'flush' (0..1) rises: choking, straining, pain.
    Strongest on the face, fading out down the neck (uses the rest-pose 'rest' attribute)."""
    from .scenes import hex_rgba
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    bsdf = nt.nodes["Principled BSDF"]
    sock = bsdf.inputs["Base Color"]
    src = sock.links[0].from_socket if sock.links else None
    mix = N("ShaderNodeMix")
    mix.data_type = "RGBA"
    if src is not None:
        L(src, mix.inputs["A"])
    else:
        mix.inputs["A"].default_value = sock.default_value[:]
    mix.inputs["B"].default_value = hex_rgba(red)
    rest = N("ShaderNodeAttribute")
    rest.attribute_name = "rest"
    sep = N("ShaderNodeSeparateXYZ")
    L(rest.outputs["Vector"], sep.inputs[0])
    mask = N("ShaderNodeMapRange")
    mask.inputs["From Min"].default_value = eye_z - 0.17
    mask.inputs["From Max"].default_value = eye_z - 0.07
    L(sep.outputs["Z"], mask.inputs["Value"])
    fl = N("ShaderNodeAttribute")
    fl.attribute_type, fl.attribute_name = "OBJECT", "flush"
    k = N("ShaderNodeMath")
    k.operation = "MULTIPLY"
    L(fl.outputs["Fac"], k.inputs[0])
    L(mask.outputs["Result"], k.inputs[1])
    k2 = N("ShaderNodeMath")
    k2.operation, k2.use_clamp = "MULTIPLY", True
    k2.inputs[1].default_value = 0.55
    L(k.outputs[0], k2.inputs[0])
    L(k2.outputs[0], mix.inputs["Factor"])
    L(mix.outputs["Result"], sock)


def _brow_shader(m, skin, hair, cx, eye_z):
    """Painted eyebrows with a soft arched shape and hair-like streaks, computed from the rest pose
    (a 'rest' attribute), so they follow the face. The old face-by-face brows looked blocky."""
    from .scenes import hex_rgba
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    bsdf = nt.nodes["Principled BSDF"]
    attr = N("ShaderNodeAttribute")
    attr.attribute_name = "rest"
    sep = N("ShaderNodeSeparateXYZ")
    L(attr.outputs["Vector"], sep.inputs[0])

    def op(kind, a, b=None, clamp=False):
        n = N("ShaderNodeMath")
        n.operation = kind
        n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    def smooth(v, lo, hi):
        n = N("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        L(v, n.inputs["Value"])
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        return n.outputs["Result"]

    x = op("ABSOLUTE", op("SUBTRACT", sep.outputs["X"], cx))
    u = op("DIVIDE", op("SUBTRACT", x, 0.014), 0.048, clamp=True)            # 0 inner end, 1 tail
    centre = op("ADD", op("MULTIPLY", op("SINE", op("MULTIPLY", u, 2.6)), 0.0065), eye_z + 0.02)
    # expressions move the brows: object properties brow_up (whole brow) and brow_in (inner ends)
    up, inner = N("ShaderNodeAttribute"), N("ShaderNodeAttribute")
    up.attribute_type = inner.attribute_type = "OBJECT"
    up.attribute_name, inner.attribute_name = "brow_up", "brow_in"
    centre = op("ADD", centre, op("ADD", up.outputs["Fac"], op("MULTIPLY", inner.outputs["Fac"], op("SUBTRACT", 1.0, u))))
    half = op("ADD", op("MULTIPLY", u, -0.0036), 0.0068)                      # thicker near the nose
    d = op("DIVIDE", op("ABSOLUTE", op("SUBTRACT", sep.outputs["Z"], centre)), half)
    body_m = op("SUBTRACT", 1.0, smooth(d, 0.55, 1.05))
    ends = op("MULTIPLY", smooth(op("SUBTRACT", x, 0.0), 0.012, 0.02), op("SUBTRACT", 1.0, smooth(x, 0.056, 0.064)))
    noise = N("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.0
    mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (900, 900, 160)
    L(attr.outputs["Vector"], mp.inputs["Vector"])
    L(mp.outputs["Vector"], noise.inputs["Vector"])
    streak = op("ADD", op("MULTIPLY", noise.outputs["Fac"], 0.55), 0.55)
    mask = op("MINIMUM", op("MULTIPLY", op("MULTIPLY", body_m, ends), streak), 1.0)
    mix = N("ShaderNodeMix")
    mix.data_type = "RGBA"
    L(mask, mix.inputs["Factor"])
    mix.inputs["A"].default_value = hex_rgba(skin)
    r, g, b, _ = hex_rgba(hair)
    mix.inputs["B"].default_value = (r * 1.15 + 0.01, g * 1.1 + 0.006, b + 0.004, 1)
    L(mix.outputs["Result"], bsdf.inputs["Base Color"])


def _add_hair_strands(body, hair_mat_index, color):
    """Short particle hair on the scalp faces: hides the jagged hairline and reads as real hair."""
    vg = body.vertex_groups.new(name="scalp")
    ids = set()
    for p in body.data.polygons:
        if p.material_index == hair_mat_index:
            ids.update(p.vertices)
    vg.add(list(ids), 1.0, "REPLACE")
    ps_mod = body.modifiers.new("hair", "PARTICLE_SYSTEM")
    # keep the hair after the armature so it follows the head, before subsurf
    while body.modifiers.find("hair") > 1:
        body.modifiers.move(body.modifiers.find("hair"), body.modifiers.find("hair") - 1)
    ps = ps_mod.particle_system
    st = ps.settings
    st.type = "HAIR"
    st.count = 2500
    st.hair_length = 0.035
    st.child_type = "INTERPOLATED"
    st.child_percent = st.rendered_child_count = 14
    st.child_length = 1.0
    st.clump_factor = 0.3
    st.roughness_2 = 0.004
    st.roughness_endpoint = 0.004
    st.root_radius = 0.0015
    st.radius_scale = 1.0
    st.use_hair_bspline = True
    st.display_step = st.render_step = 3
    st.use_advanced_hair = True
    st.normal_factor = 0.007
    st.object_align_factor = (0, 0.002, -0.006)
    st.factor_random = 0.001
    ps.vertex_group_density = "scalp"
    st.material = hair_mat_index + 1
    hm = body.data.materials[hair_mat_index]
    hb = hm.node_tree.nodes["Principled BSDF"]
    hb.inputs["Roughness"].default_value = 0.45
    hb.inputs["Coat Weight"].default_value = 0.2


def _add_eyes(rig, morphed_mh_verts, ground, name):
    """Fit the CC0 high-poly eyes proxy and paint iris/pupil by direction."""
    lines = (ASSETS / "eyes.mhclo").read_text().splitlines()
    scales, refs, in_verts = {}, [], False
    for ln in lines:
        p = ln.split()
        if not p or p[0] == "#":
            continue
        if p[0] in ("x_scale", "y_scale", "z_scale"):
            scales[p[0][0]] = (int(p[1]), int(p[2]), float(p[3]))
        elif p[0] == "verts":
            in_verts = True
        elif in_verts and len(p) == 9:
            refs.append(p)
        elif in_verts and len(p) == 1 and p[0].isdigit():
            refs.append(p)
    V = morphed_mh_verts

    def sc(axis):
        a, b, ref = scales[axis]
        k = {"x": 0, "y": 1, "z": 2}[axis]
        return abs(V[a][k] - V[b][k]) / ref
    sx, sy, sz = sc("x"), sc("y"), sc("z")
    pos = []
    for p in refs:
        if len(p) == 1:
            pos.append(list(V[int(p[0])]))
            continue
        i, j, k = map(int, p[:3])
        w = list(map(float, p[3:6]))
        o = list(map(float, p[6:9]))
        pos.append([w[0] * V[i][d] + w[1] * V[j][d] + w[2] * V[k][d] + o[d] * s for d, s in zip(range(3), (sx, sy, sz))])
    faces = []
    for ln in (ASSETS / "eyes.obj").read_text().splitlines():
        if ln.startswith("f "):
            faces.append([int(x.split("/")[0]) - 1 for x in ln.split()[1:]])
    bp = [_to_blender(x) - Vector((0, 0, ground)) for x in pos]
    me = bpy.data.meshes.new(name + "_eyes")
    me.from_pydata([tuple(p) for p in bp], [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    eyes = bpy.data.objects.new(name + "_eyes", me)
    bpy.context.collection.objects.link(eyes)
    # colour attribute: sclera / iris / pupil by angle to forward (-Y) from each eye's centre
    import numpy as np
    co = np.array([tuple(p) for p in bp])
    left = co[:, 0] > 0
    col = me.color_attributes.new("eyecol", "FLOAT_COLOR", "POINT")
    for side in (left, ~left):
        c = co[side].mean(0)
        d = co[side] - c
        cosang = -d[:, 1] / (np.linalg.norm(d, axis=1) + 1e-9)
        ids = np.where(side)[0]
        for i, ca in zip(ids, cosang):
            if ca > 0.955:
                rgb = (0.005, 0.005, 0.005)
            elif ca > 0.80:
                rgb = (0.16, 0.08, 0.03) if ca < 0.9 else (0.09, 0.045, 0.02)
            else:
                rgb = (0.85, 0.82, 0.8)
            col.data[i].color = (*rgb, 1)
    m = bpy.data.materials.new(name + "_eyemat")
    m.use_nodes = True
    nt = m.node_tree
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "eyecol"
    b = nt.nodes["Principled BSDF"]
    nt.links.new(attr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Coat Weight"].default_value = 1.0
    me.materials.append(m)
    vg = eyes.vertex_groups.new(name="head")
    vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    eyes.parent = rig
    md = eyes.modifiers.new("rig", "ARMATURE")
    md.object = rig


# ------------------------------------------------------------------ posing helpers

def aim(rig, bone, direction, roll_keep=True):
    """Rotate a pose bone so it points along `direction` (world/armature space). Children follow."""
    bpy.context.view_layer.update()
    pb = rig.pose.bones[bone]
    cur = (pb.tail - pb.head).normalized()
    want = Vector(direction).normalized()
    q = cur.rotation_difference(want)
    m = pb.matrix.copy()
    loc = m.translation.copy()
    m2 = q.to_matrix().to_4x4() @ m.to_3x3().to_4x4()
    m2.translation = loc
    pb.matrix = m2
    bpy.context.view_layer.update()


def turn(rig, bone, axis, degrees):
    """Extra rotation around a world axis ('X','Y','Z') at the bone's head."""
    from mathutils import Matrix
    bpy.context.view_layer.update()
    pb = rig.pose.bones[bone]
    m = pb.matrix.copy()
    loc = m.translation.copy()
    r = Matrix.Rotation(math.radians(degrees), 4, axis)
    m2 = r @ m.to_3x3().to_4x4()
    m2.translation = loc
    pb.matrix = m2
    bpy.context.view_layer.update()


def key_pose(rig, frame, bones=None):
    for pb in rig.pose.bones:
        if bones and pb.name not in bones:
            continue
        pb.rotation_mode = "QUATERNION"
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        if pb.name == "root":
            pb.keyframe_insert("location", frame=frame)


def reset_pose(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    bpy.context.view_layer.update()


def relaxed(rig):
    """Arms down by the sides, slight bend at elbows - a natural standing pose."""
    reset_pose(rig)
    for s, sx in (("L", 1), ("R", -1)):
        aim(rig, f"upperarm01.{s}", (sx * 0.18, 0.02, -1))
        aim(rig, f"lowerarm01.{s}", (sx * 0.08, -0.25, -1))
