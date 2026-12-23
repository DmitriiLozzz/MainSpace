"""Проверка шапочки жабы: сборка с нуля, FBX в пустой сцене, треугольники, материалы, целостность."""
import pathlib
import subprocess
import sys
import tempfile

import bpy
import bmesh  # доступен только после bpy
from mathutils.bvhtree import BVHTree

ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCE = ROOT / "SourceArt" / "ToadHat"
MATERIALS = {"M_Hat_Coral": (0.80, 0.09, 0.07), "M_Hat_Cream": (0.90, 0.74, 0.48)}


def check(condition, message):
    if not condition:
        raise SystemExit(f"toad_hat: {message}")


def parts(bm):
    """Связные куски меша как списки граней."""
    left = set(bm.faces)
    while left:
        stack, part = [left.pop()], []
        while stack:
            face = stack.pop()
            part.append(face)
            for edge in face.edges:
                for other in edge.link_faces:
                    if other in left:
                        left.remove(other)
                        stack.append(other)
        yield part


def check_fbx(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    bpy.context.view_layer.update()
    check([o.type for o in bpy.data.objects] == ["MESH"], f"{path}: нужен ровно один меш")
    hat = bpy.data.objects[0]
    check(hat.name == "SM_ToadHat", f"имя объекта {hat.name}")
    mesh = hat.data

    mesh.calc_loop_triangles()
    check(0 < len(mesh.loop_triangles) <= 3000, f"треугольников {len(mesh.loop_triangles)}")

    check({m.name for m in mesh.materials} == set(MATERIALS), "не те материалы")
    used = {p.material_index for p in mesh.polygons}
    check(used == set(range(len(mesh.materials))), "есть материал без граней")
    for mat in mesh.materials:
        color = mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
        check(all(abs(a - b) < 0.02 for a, b in zip(color, MATERIALS[mat.name])), f"цвет {mat.name}")
        check(not any(n.type == "TEX_IMAGE" for n in mat.node_tree.nodes), f"текстура в {mat.name}")

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    check(all(e.is_manifold for e in bm.edges), "есть дыры или не замкнутые части")
    trees = []
    for part in parts(bm):
        verts = list({v for f in part for v in f.verts})
        index = {v: i for i, v in enumerate(verts)}
        trees.append(BVHTree.FromPolygons([hat.matrix_world @ v.co for v in verts],
                                          [[index[v] for v in f.verts] for f in part]))
    linked, queue = {0}, [0]
    while queue:
        i = queue.pop()
        for j in range(len(trees)):
            if j not in linked and trees[i].overlap(trees[j]):
                linked.add(j)
                queue.append(j)
    check(len(linked) == len(trees), "часть шапочки висит отдельно")
    bm.free()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(SOURCE / "build_hat.py"), "--out", tmp, "--no-render"], check=True)
        built = pathlib.Path(tmp)
        check((built / "SM_ToadHat.blend").is_file(), "нет .blend")
        check_fbx(built / "SM_ToadHat.fbx")
    print("toad_hat: OK")


if __name__ == "__main__":
    main()
