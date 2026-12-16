import bpy


def camera_path(keys, target_keys, frames, vertical=False, lens=30, fstop=2.8, focus=None):
    """keys / target_keys: list of (t 0..1, (x,y,z)). Smooth ease between keys."""
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    bpy.context.scene.camera = cam
    cam.data.lens = lens * (0.9 if vertical else 1.0)
    cam.data.clip_start = 0.01
    tgt = bpy.data.objects.new("cam_target", None)
    bpy.context.collection.objects.link(tgt)
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    for obj, ks in ((cam, keys), (tgt, target_keys)):
        for t, p in ks:
            obj.location = p
            obj.keyframe_insert("location", frame=max(1, int(round(1 + (frames - 1) * t))))
    cam.data.dof.use_dof = fstop is not None
    if fstop:
        cam.data.dof.aperture_fstop = fstop
        cam.data.dof.focus_object = focus or tgt
    return cam, tgt


def dim_lights(factor):
    for o in bpy.context.scene.objects:
        if o.type == "LIGHT":
            o.data.energy *= factor
    w = bpy.context.scene.world
    if w and w.use_nodes:
        w.node_tree.nodes["Background"].inputs["Strength"].default_value *= factor
    for m in bpy.data.materials:
        if m.use_nodes and "Principled BSDF" in m.node_tree.nodes:
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value *= factor
