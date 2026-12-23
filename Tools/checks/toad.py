"""Проверка жабы: пересборка с нуля, FBX (свежий и из репозитория), картинки.

uv run --no-project --python 3.13 --with bpy==5.3.1 python Tools/checks/toad.py
Файлы репозитория не меняет (кроме скачивания содержимого LFS вместо ссылок).
"""
import pathlib
import struct
import subprocess
import sys
import tempfile

import bpy  # первым: bmesh и mathutils появляются только после него
import bmesh
from mathutils.bvhtree import BVHTree

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOAD = ROOT / "SourceArt" / "Toad"
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOAD))
import build_toad  # noqa: E402


def require(condition, message):
    if not condition:
        sys.exit(f"ЖАБА, ОШИБКА: {message}")


def pull_lfs(files):
    def pointer(path):
        with path.open("rb") as stream:
            return stream.read(40).startswith(b"version https://git-lfs")

    for path in files:
        require(path.is_file(), f"нет файла {path.relative_to(ROOT)}")
    if any(map(pointer, files)):
        subprocess.run(["git", "lfs", "pull", "--include=SourceArt/Toad/**"], cwd=ROOT, check=True)
        require(not any(map(pointer, files)), "вместо файлов жабы остались ссылки LFS")


def parts(bm):
    """Связные куски меша как списки граней."""
    seen, result = set(), []
    for face in bm.faces:
        if face in seen:
            continue
        seen.add(face)
        stack, part = [face], []
        while stack:
            current = stack.pop()
            part.append(current)
            for edge in current.edges:
                for other in edge.link_faces:
                    if other not in seen:
                        seen.add(other)
                        stack.append(other)
        result.append(part)
    return result


def check_solid(mesh, label):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    require(all(len(e.link_faces) == 2 for e in bm.edges), f"{label}: в меше есть дыры")
    bm.verts.ensure_lookup_table()
    trees = []
    for part in parts(bm):
        ids = {}
        faces = [[ids.setdefault(v.index, len(ids)) for v in face.verts] for face in part]
        trees.append(BVHTree.FromPolygons([bm.verts[i].co.copy() for i in ids], faces))
    bm.free()
    joined, queue = {0}, [0]
    while queue:
        current = queue.pop()
        for i, tree in enumerate(trees):
            if i not in joined and trees[current].overlap(tree):
                joined.add(i)
                queue.append(i)
    require(len(joined) == len(trees), f"{label}: {len(trees) - len(joined)} частей висят отдельно")


def check_fbx(path, label):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    require("FINISHED" in bpy.ops.import_scene.fbx(filepath=str(path)), f"{label}: FBX не открылся")
    objects = list(bpy.context.scene.objects)
    require(len(objects) == 1 and objects[0].type == "MESH" and objects[0].name == build_toad.NAME,
            f"{label}: нужен один меш {build_toad.NAME}, а есть {[o.name for o in objects]}")
    obj = objects[0]
    mesh = obj.data

    heights = [(obj.matrix_world @ v.co).z * 100 for v in mesh.vertices]  # в сантиметрах
    height = max(heights) - min(heights)
    require(27 <= height <= 33, f"{label}: высота {height:.2f} см вместо 27–33")
    require(abs(min(heights)) <= 0.1, f"{label}: низ на {min(heights):.2f} см, а не на нуле")

    mesh.calc_loop_triangles()
    triangles = len(mesh.loop_triangles)
    require(triangles <= 10000, f"{label}: {triangles} треугольников, больше 10 000")

    names = [m.name for m in mesh.materials]
    require(names == list(build_toad.MATERIALS), f"{label}: материалы {names}")
    require({p.material_index for p in mesh.polygons} == set(range(len(names))),
            f"{label}: есть материалы без граней")
    for material in mesh.materials:
        color = material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
        expected = build_toad.linear(build_toad.MATERIALS[material.name])
        require(all(abs(a - b) < 0.01 for a, b in zip(color, expected)),
                f"{label}: у {material.name} потерялся цвет")

    check_solid(mesh, label)
    print(f"{label}: высота {height:.2f} см, {triangles} треугольников, материалов {len(names)}")


def main():
    fbx = TOAD / f"{build_toad.NAME}.fbx"
    pictures = [TOAD / "renders" / f"{view}.png" for view in build_toad.VIEWS]
    pull_lfs([fbx, TOAD / f"{build_toad.NAME}.blend", *pictures])
    for picture in pictures:
        header = picture.read_bytes()[:24]
        require(header[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", header[16:24]) == (800, 800),
                f"{picture.name}: не картинка PNG 800×800")

    with tempfile.TemporaryDirectory() as folder:
        out = pathlib.Path(folder)
        code = subprocess.run([sys.executable, "-B", str(TOAD / "build_toad.py"), "--out", folder,
                               "--no-render"]).returncode
        require(code == 0, f"сборка упала с кодом {code}")
        for suffix in ("blend", "fbx"):
            require((out / f"{build_toad.NAME}.{suffix}").is_file(), f"сборка не создала .{suffix}")
        check_fbx(out / f"{build_toad.NAME}.fbx", "свежая сборка")
    check_fbx(fbx, "файл из репозитория")
    print("ЖАБА: всё в порядке")


if __name__ == "__main__":
    main()
