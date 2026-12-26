"""Экспорт в FBX: по файлу на часть, начало координат в точке части."""
import json
from pathlib import Path

import bpy


def write_fbx(obj, path, embed=True):
    """Один объект в один файл. Место объекта в сцене в файл не попадает. embed: положить палитру внутрь."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    place = obj.location.copy()
    obj.location = (0, 0, 0)
    for other in bpy.context.view_layer.objects:
        other.select_set(other is obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        mesh_smooth_type="FACE", use_tspace=False, bake_anim=False, path_mode="COPY" if embed else "STRIP", embed_textures=embed, axis_forward="-Z", axis_up="Y")
    obj.location = place
    print("FBX:", path, f"{path.stat().st_size / 1e6:.2f} МБ")


def export(parts, folder):
    """Части корабля и layout.json."""
    import layout
    folder = Path(folder)
    for name, obj in parts.items():
        write_fbx(obj, folder / f"SM_Ship_{name.capitalize()}.fbx")
    (folder / "layout.json").write_text(json.dumps(layout.as_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
