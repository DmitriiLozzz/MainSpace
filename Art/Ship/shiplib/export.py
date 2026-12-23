"""Экспорт в FBX: по файлу на часть, начало координат в точке отсека."""
import json
from pathlib import Path

import bpy

import layout


def export(parts, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, obj in parts.items():
        place = obj.location.copy()
        obj.location = (0, 0, 0)
        for other in bpy.context.view_layer.objects:
            other.select_set(other is obj)
        bpy.context.view_layer.objects.active = obj
        path = folder / f"SM_Ship_{name.capitalize()}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(path), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            mesh_smooth_type="FACE", use_tspace=False, bake_anim=False, path_mode="COPY", embed_textures=True, axis_forward="-Z", axis_up="Y")
        obj.location = place
        print("FBX:", path, f"{path.stat().st_size / 1e6:.2f} МБ")
    (folder / "layout.json").write_text(json.dumps(layout.as_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
