"""Собирает вязаную шапочку жабы: .blend, FBX и картинки (сантиметры, морда жабы в -Y).

Начало координат общее с жабой. Если есть FBX жабы, нижний край ложится на её голову,
иначе на временную сферу (такой результат не итоговый).
"""
import argparse
import math
import pathlib
import sys

import bpy
import bmesh  # доступен только после bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = pathlib.Path(__file__).resolve().parent
TOAD = HERE.parent / "Toad" / "SM_Toad.fbx"
VIEWS = {"front": 0, "side": 90, "back": 180, "three_quarter": 35}  # азимут камеры

CENTER = (0.0, 1.0)   # середина шапочки на макушке (x, y)
RADIUS = 5.2          # радиус нижнего края по горизонтали
HEIGHT = 6.0          # высота купола над головой в середине
LEAN = (1.2, 0.8)     # макушка набекрень (x, y)
SINK = 0.25           # насколько низ утоплен в голову
CUFF = 0.75           # радиус валика-отворота
POMPOM = 1.8
SEGMENTS, RIBS = 64, 16
PROXY_CENTER, PROXY_RADIUS = Vector((0.0, 1.0, 12.0)), 14.0  # временная «голова»


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = 0.01


def import_toad(path):
    """Ставит жабу в сцену и возвращает BVH её мирового меша в сантиметрах."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path))
    bpy.context.view_layer.update()
    verts, faces = [], []
    for o in set(bpy.data.objects) - before:
        if o.type == "MESH":
            base = len(verts)
            verts += [o.matrix_world @ v.co for v in o.data.vertices]
            faces += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, faces)


def head_height(toad, x, y):
    if toad is None:
        d = PROXY_RADIUS ** 2 - (x - PROXY_CENTER.x) ** 2 - (y - PROXY_CENTER.y) ** 2
        return PROXY_CENTER.z + math.sqrt(max(d, 0.0))
    hit = toad.ray_cast(Vector((x, y, 1000.0)), Vector((0.0, 0.0, -1.0)))[0]
    if hit is None:
        raise RuntimeError(f"под шапочкой нет жабы: x={x:.2f} y={y:.2f}")
    return hit.z


def material(name, color, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = (*color, 1.0)
    return mat


def loft(bm, rings, slot, closed=False):
    """Соединяет кольца вершин гранями; кольцо из одной точки даёт веер."""
    pairs = list(zip(rings, rings[1:]))
    if closed:
        pairs.append((rings[-1], rings[0]))
    for a, b in pairs:
        n = max(len(a), len(b))
        for i in range(n):
            j = (i + 1) % n
            quad = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
            face = bm.faces.new(dict.fromkeys(quad))
            face.material_index = slot
            face.smooth = True


def build_mesh(toad):
    cx, cy = CENTER
    angles = [2 * math.pi * i / SEGMENTS for i in range(SEGMENTS)]

    def on_head(angle, r, lift):
        x, y = cx + r * math.cos(angle), cy + r * math.sin(angle)
        return Vector((x, y, head_height(toad, x, y) + lift))

    rim = [on_head(a, RADIUS, -SINK) for a in angles]
    top = Vector((cx + LEAN[0], cy + LEAN[1], head_height(toad, cx, cy) + HEIGHT))
    bm = bmesh.new()

    # Купол и дно: замкнутая оболочка, дно повторяет макушку.
    edge = [bm.verts.new(p) for p in rim]
    dome = [edge]
    for k in range(1, 8):
        t = k / 8 * math.pi / 2
        ring = []
        for a, p in zip(angles, rim):
            flat = math.cos(t) ** 0.7 * (1.0 + 0.035 * math.cos(RIBS * a))  # рёбра вязки
            x = top.x + (p.x - top.x) * flat
            y = top.y + (p.y - top.y) * flat
            ring.append(bm.verts.new((x, y, p.z + (top.z - p.z) * math.sin(t) ** 0.85)))
        dome.append(ring)
    dome.append([bm.verts.new(top)])
    loft(bm, dome, 0)
    under = [edge]
    for f in (0.75, 0.5, 0.25):
        under.append([bm.verts.new(on_head(a, RADIUS * f, -SINK)) for a in angles])
    under.append([bm.verts.new((cx, cy, head_height(toad, cx, cy) - SINK))])
    loft(bm, under[::-1], 0)

    # Отворот: валик вдоль края с рёбрами «вязки».
    cuff = []
    for i, (a, p) in enumerate(zip(angles, rim)):
        out = Vector((math.cos(a), math.sin(a), 0.0))
        r = CUFF * (1.0 + 0.22 * math.cos(RIBS * a))
        mid = p + Vector((0.0, 0.0, CUFF * 0.7))
        cuff.append([bm.verts.new(mid + out * (r * math.cos(s)) + Vector((0, 0, 1.3 * CUFF * math.sin(s))))
                     for s in (2 * math.pi * k / 8 for k in range(8))])
    loft(bm, cuff, 1, closed=True)

    # Помпон: шар с пушистыми бугорками.
    centre = top + Vector((0.0, 0.0, POMPOM * 0.65))

    def tuft(theta, phi):
        d = Vector((math.sin(theta) * math.cos(phi), math.sin(theta) * math.sin(phi), math.cos(theta)))
        return bm.verts.new(centre + d * POMPOM * (1.0 + 0.09 * math.sin(7 * phi) * math.sin(6 * theta)))

    ball = [[tuft(0.0, 0.0)]]
    ball += [[tuft(math.pi * k / 12, 2 * math.pi * i / 24) for i in range(24)] for k in range(1, 12)]
    ball.append([tuft(math.pi, 0.0)])
    loft(bm, ball, 1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_ToadHat")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material("M_Hat_Coral", (0.80, 0.09, 0.07), 0.8))
    mesh.materials.append(material("M_Hat_Cream", (0.90, 0.74, 0.48), 0.85))
    hat = bpy.data.objects.new("SM_ToadHat", mesh)
    bpy.context.scene.collection.objects.link(hat)
    return hat


def render(folder):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 64
    sc.render.resolution_x = sc.render.resolution_y = 800
    sc.view_settings.view_transform = "Standard"
    world = sc.world = bpy.data.worlds.new("W")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (1, 1, 1, 1)
    bg.inputs["Strength"].default_value = 0.6
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 2.0
    sun.rotation_euler = (math.radians(45), 0, math.radians(30))
    sc.collection.objects.link(sun)

    bpy.context.view_layer.update()
    points = [o.matrix_world @ Vector(c) for o in sc.objects if o.type == "MESH" for c in o.bound_box]
    low = Vector([min(p[i] for p in points) for i in range(3)])
    high = Vector([max(p[i] for p in points) for i in range(3)])
    middle = (low + high) / 2
    cam = sc.camera = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(high - low) * 1.3
    cam.data.clip_end = 1000.0
    sc.collection.objects.link(cam)
    for name, azimuth in VIEWS.items():
        a = math.radians(azimuth)
        lift = math.radians(15 if name == "three_quarter" else 0)
        away = Vector((math.sin(a) * math.cos(lift), -math.cos(a) * math.cos(lift), math.sin(lift)))
        cam.location = middle + away * 200.0
        cam.rotation_euler = (-away).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(folder / f"{name}.png")
        bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=pathlib.Path, default=HERE)
    parser.add_argument("--toad", type=pathlib.Path, default=TOAD)
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    reset()
    toad = None
    if args.toad.is_file():
        toad = import_toad(args.toad)
        reset()  # в .blend и FBX шапочки жабы нет
    else:
        print(f"ВНИМАНИЕ: нет {args.toad}, посадка по временной сфере", file=sys.stderr)
    hat = build_mesh(toad)

    bpy.ops.wm.save_as_mainfile(filepath=str(out / "SM_ToadHat.blend"), compress=True)
    hat.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(out / "SM_ToadHat.fbx"), object_types={"MESH"},
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             axis_forward="-Z", axis_up="Y", use_triangles=True,
                             mesh_smooth_type="FACE")
    if not args.no_render:
        if toad is not None:
            import_toad(args.toad)
        render(out / "renders")


if __name__ == "__main__":
    main()
