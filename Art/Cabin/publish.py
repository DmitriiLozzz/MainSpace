"""Файлы для Unreal: Art/Cabin/export и manifest.json. Общее для build.py --publish и export_blend.py.

В манифесте у каждого файла два хеша. content_sha256: содержимое, по нему Unreal решает, обновлять ли ассет.
file_sha256: сам файл, только для целостности (внутри FBX дата, при каждом экспорте он другой).
"""
import hashlib
import json
from pathlib import Path

import bpy
import numpy as np

import layout
from shiplib import export, palette

ROOT = Path(__file__).resolve().parent
BLEND = ROOT / "cabin.blend"
FOLDER = ROOT / "export"
MANIFEST = FOLDER / "manifest.json"
PREFIX = "SM_Cabin_"
MESHES = {PREFIX + name.capitalize(): layout.ORIGINS.get(name, (0.0, 0.0, 0.0)) for name in layout.PARTS}
KEPT = ("built_blend_sha256", "built_scene_sha256")   # пишет только --publish


class PublishError(Exception):
    """Понятный отказ: показывается без трассировки."""


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def need_real_files():
    """Без git lfs pull на диске лежат текстовые указатели: сравнивать и открывать нечего."""
    for path in (BLEND, *sorted(FOLDER.glob("*.*"))):
        if path.exists() and path.read_bytes()[:12] == b"version http":
            raise PublishError(f"{path.name} не скачан, это указатель Git LFS. Выполни: git lfs install, затем git lfs pull")


def read_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}


# --- Хеши содержимого --------------------------------------------------------
def _floats(collection, field, width, digits):
    data = np.empty(len(collection) * width, dtype=np.float32)
    collection.foreach_get(field, data)
    return (np.round(data.astype(np.float64), digits) + 0.0).tobytes()   # + 0.0: из -0 делает 0


def _ints(collection, field):
    data = np.empty(len(collection), dtype=np.int32)
    collection.foreach_get(field, data)
    return data.tobytes()


def describe(obj):
    """Меш с модификаторами: хеш, габариты в см и осях Unreal, слоты, треугольники."""
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    try:
        slots = [m.name if m else "" for m in mesh.materials]
        digest = hashlib.sha256(json.dumps([len(mesh.vertices), len(mesh.polygons), slots]).encode())
        digest.update(_floats(mesh.vertices, "co", 3, 5))
        for collection, field in ((mesh.loops, "vertex_index"), (mesh.polygons, "loop_total"), (mesh.polygons, "material_index")):
            digest.update(_ints(collection, field))
        digest.update(_floats(mesh.corner_normals, "vector", 3, 3))
        for layer in mesh.uv_layers:
            digest.update(_floats(layer.uv, "vector", 2, 5))
        filled = {p.material_index for p in mesh.polygons}
        points = [(v.co.x * 100, -v.co.y * 100, v.co.z * 100) for v in mesh.vertices]
        mesh.calc_loop_triangles()
        return {
            "content_sha256": digest.hexdigest(),
            "min": [round(min((p[k] for p in points), default=0), 2) + 0.0 for k in range(3)],
            "max": [round(max((p[k] for p in points), default=0), 2) + 0.0 for k in range(3)],
            "slots": slots,
            "empty_slots": [slot or "без материала" for i, slot in enumerate(slots) if i not in filled],
            "uv_layers": len(mesh.uv_layers),
            "triangles": len(mesh.loop_triangles),
        }
    finally:
        shown.to_mesh_clear()


def _pixels(image):
    data = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(data)
    return hashlib.sha256(json.dumps(list(image.size)).encode() + np.round(data * 255).astype(np.uint8).tobytes()).hexdigest()


def _tree(tree):
    """Узлы материала или мира: виды, значения, связи."""
    def plain(value):
        return [round(v, 5) for v in value] if hasattr(value, "__len__") and not isinstance(value, str) else round(value, 5) if isinstance(value, float) else str(value)

    nodes = [[n.bl_idname, [plain(s.default_value) for s in n.inputs if hasattr(s, "default_value")],
              [[round(e.position, 5), plain(e.color)] for e in n.color_ramp.elements] if hasattr(n, "color_ramp") else []] for n in tree.nodes]
    return [nodes, [[link.from_node.name, link.from_socket.name, link.to_node.name, link.to_socket.name] for link in tree.links]]


def scene_sha():
    """Всё, что лежит в cabin.blend: предметы, свет, камеры, материалы. Прежнее значит, что файл можно не переписывать."""
    items = []
    for obj in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        item = [obj.name, obj.type, [[round(v, 4) + 0.0 for v in row] for row in obj.matrix_world], [c.name for c in obj.users_collection]]
        if obj.type == "MESH":
            item.append(describe(obj)["content_sha256"])
        elif obj.type == "LIGHT":
            item += [obj.data.type, round(obj.data.energy, 4), [round(c, 4) for c in obj.data.color]]
        elif obj.type == "CAMERA":
            item.append(round(obj.data.angle, 5))
        items.append(item)
    trees = [[m.name, _tree(m.node_tree)] for m in sorted(bpy.data.materials, key=lambda m: m.name) if m.node_tree]
    world = bpy.context.scene.world
    image = bpy.data.images.get(palette.TEXTURE_NAME)
    text = json.dumps([items, trees, _tree(world.node_tree) if world and world.node_tree else None, _pixels(image) if image else None], ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- Проверка перед записью ----------------------------------------------------
def find_meshes():
    """Пять частей из открытой сцены или PublishError со всем, что не так."""
    errors, found = [], {}
    cabin = bpy.data.collections.get("Cabin")
    for obj in cabin.all_objects if cabin else ():
        if obj.type == "MESH" and obj.name not in MESHES:
            errors.append(f"в коллекции Cabin лишний предмет {obj.name}: присоедини его к нужной части (Ctrl+J) или вынеси в другую коллекцию")
    for name, origin in MESHES.items():
        obj = bpy.context.scene.objects.get(name)
        if obj is None or obj.type != "MESH":
            errors.append(f"нет части {name}: её удалили или переименовали")
            continue
        if not obj.visible_get():
            errors.append(f"{name} скрыта: включи её видимость")
            continue
        place, turn, scale = obj.matrix_world.decompose()
        if max(abs(s - 1) for s in scale) > 1e-4 or turn.angle > 1e-4 and abs(turn.angle - 6.2831853) > 1e-4:
            errors.append(f"{name}: масштаб или поворот не применён, выдели и нажми Ctrl+A > Rotation & Scale")
        if max(abs(a - b) for a, b in zip(place, origin)) > 1e-4:
            errors.append(f"{name}: сдвинут сам предмет, игра этого не увидит. Верни Location {tuple(round(v, 3) for v in origin)} и двигай точки в режиме правки")
        about = describe(obj)
        strange = [slot or "пусто" for slot in about["slots"] if slot not in palette.MATERIAL_NAMES]
        if strange:
            errors.append(f"{name}: чужой материал ({', '.join(strange)}), можно только {', '.join(palette.MATERIAL_NAMES)}")
        elif len(set(about["slots"])) != len(about["slots"]):
            errors.append(f"{name}: один материал в двух слотах, удали лишний")
        elif about["empty_slots"]:
            errors.append(f"{name}: слот без граней ({', '.join(about['empty_slots'])}), удали его: Material > Remove Unused Slots")
        if not about["triangles"]:
            errors.append(f"{name}: пустая часть")
        if about["uv_layers"] != 1:
            errors.append(f"{name}: слоёв UV {about['uv_layers']}, нужен один")
        found[name] = (obj, about)
    if palette.TEXTURE_NAME not in bpy.data.images:
        errors.append(f"нет картинки {palette.TEXTURE_NAME}")
    if errors:
        raise PublishError("\n".join(errors))
    return found


def guard(force):
    """--publish не затирает cabin.blend, который правили руками."""
    need_real_files()
    if force or not BLEND.exists():
        return
    built = read_manifest().get("built_blend_sha256")
    if built != file_sha(BLEND):
        raise PublishError("cabin.blend правили руками, пересборка затрёт правки. Экспорт правок: export_blend.py. Всё равно пересобрать: --publish --force")


# --- Запись ------------------------------------------------------------------
def _same(entry, content):
    """Содержимое прежнее и файл на диске цел."""
    path = FOLDER / entry["file"] if entry else None
    return bool(entry) and entry["content_sha256"] == content and path.exists() and file_sha(path) == entry["file_sha256"]


def _write_png(image, path):
    copy = image.copy()
    copy.filepath_raw, copy.file_format = str(path), "PNG"
    copy.save()
    bpy.data.images.remove(copy)


def write_export(built=None):
    """FBX, PNG и манифест. Неизменённое не трогает. built: новые built_*, иначе переносятся прежние."""
    found, old = find_meshes(), read_manifest()
    FOLDER.mkdir(exist_ok=True)
    changed, meshes = [], {}
    for name, (obj, about) in found.items():
        entry = old.get("meshes", {}).get(name)
        file = name + ".fbx"
        if not _same(entry, about["content_sha256"]):
            export.write_fbx(obj, FOLDER / file, embed=False)
            changed.append(file)
            sha = file_sha(FOLDER / file)
        else:
            sha = entry["file_sha256"]
        meshes[name] = {"file": file, "file_sha256": sha, **{k: about[k] for k in ("content_sha256", "min", "max", "slots", "triangles")}}
    image, file = bpy.data.images[palette.TEXTURE_NAME], palette.TEXTURE_NAME + ".png"
    texture = {"name": palette.TEXTURE_NAME, "file": file, "content_sha256": _pixels(image)}
    entry = old.get("texture")
    if not _same(entry, texture["content_sha256"]):
        _write_png(image, FOLDER / file)
        changed.append(file)
    texture["file_sha256"] = file_sha(FOLDER / file)
    kept = built or {key: old[key] for key in KEPT if key in old}
    text = json.dumps({**kept, "texture": texture, "materials": palette.for_game(), "meshes": meshes}, ensure_ascii=False, indent=2) + "\n"
    if not MANIFEST.exists() or MANIFEST.read_text(encoding="utf-8") != text:
        MANIFEST.write_text(text, encoding="utf-8")
    print("Для Unreal изменилось:", ", ".join(changed) or "ничего")
    return changed


def write_blend():
    """Сохраняет cabin.blend, если собранное изменилось. Возвращает built_* для манифеста."""
    old, scene = read_manifest(), scene_sha()
    same = BLEND.exists() and old.get("built_scene_sha256") == scene and old.get("built_blend_sha256") == file_sha(BLEND)
    if same:
        print("cabin.blend прежний")
    else:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
        print("Сохранено:", BLEND)
    return {"built_blend_sha256": file_sha(BLEND), "built_scene_sha256": scene}
