"""FBX for Unreal and the numbers of a plant."""
import bpy

REST_FRAME = -10  # Outside of every clip, so it is not written to the file.


def write_fbx(rig, body, path):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, object_types={"ARMATURE", "MESH"},
        axis_forward="-Z", axis_up="Y", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        mesh_smooth_type="FACE", use_tspace=False, colors_type="SRGB", prioritize_active_color=True,
        add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False, path_mode="STRIP")


def describe(plant, rig, body):
    mesh = body.data
    mesh.calc_loop_triangles()
    z = [v.co.z for v in mesh.vertices]
    x = [v.co.x for v in mesh.vertices]
    y = [v.co.y for v in mesh.vertices]
    return {
        "name": plant.name, "title": plant.title, "species": plant.species,
        "triangles": len(mesh.loop_triangles),
        "vertices": len(mesh.vertices), "materials": len(mesh.materials),
        "height": round(max(z), 2), "bottom": round(min(z), 2),
        "size": [round(max(x) - min(x), 2), round(max(y) - min(y), 2)],
        "bones": [b.name for b in rig.data.bones],
        "unweighted": sum(1 for v in mesh.vertices if sum(g.weight for g in v.groups) < 0.99),
        "influences": max(len(v.groups) for v in mesh.vertices),
    }


def write_clip(actor, clip, path):
    """One clip for the skeleton of the plant, without the mesh."""
    from mathutils import Matrix, Quaternion
    from .motion import FPS
    rig, scene = actor.rig, bpy.context.scene
    scene.render.fps, scene.render.fps_base = FPS, 1.0
    scene.frame_start, scene.frame_end = 0, clip.frames
    rig.animation_data_create()
    rig.animation_data.action = bpy.data.actions.new(path.stem)
    # The file takes the standing pose of the bones from the current frame, so they stand still before the clip begins.
    reset_pose(rig)
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.keyframe_insert("location", frame=REST_FRAME)
        bone.keyframe_insert("rotation_quaternion", frame=REST_FRAME)
    last = {}
    for frame in range(clip.frames + 1):
        for name, rest, m in zip(actor.names, actor.rest, actor.local(clip, frame / FPS)):
            bone = rig.pose.bones[name]
            rest = Matrix(rest)
            basis = rest.inverted() @ Matrix(m) @ rest
            turn = basis.to_quaternion()
            if name in last and turn.dot(last[name]) < 0:
                turn = Quaternion(-turn)
            last[name] = turn
            bone.location, bone.rotation_quaternion = basis.to_translation(), turn
            bone.keyframe_insert("location", frame=frame)
            bone.keyframe_insert("rotation_quaternion", frame=frame)
    action = rig.animation_data.action
    # Without this Blender quietly goes to frame 0 instead.
    bpy.context.preferences.edit.use_negative_frames = True
    scene.frame_set(REST_FRAME)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, object_types={"ARMATURE"},
        axis_forward="-Z", axis_up="Y", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", path_mode="STRIP",
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=0.0)
    rig.animation_data.action = None
    bpy.data.actions.remove(action)
    reset_pose(rig)


def reset_pose(rig):
    from mathutils import Matrix
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
