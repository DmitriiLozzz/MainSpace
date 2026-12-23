"""FBX for Unreal and the numbers of a plant."""
import bpy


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
        "triangles": len(mesh.loop_triangles), "max_triangles": plant.max_triangles,
        "vertices": len(mesh.vertices), "materials": len(mesh.materials),
        "height": round(max(z), 2), "bottom": round(min(z), 2),
        "size": [round(max(x) - min(x), 2), round(max(y) - min(y), 2)],
        "bones": [b.name for b in rig.data.bones],
        "unweighted": sum(1 for v in mesh.vertices if sum(g.weight for g in v.groups) < 0.99),
        "influences": max(len(v.groups) for v in mesh.vertices),
    }
