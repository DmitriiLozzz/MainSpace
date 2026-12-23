"""Собирает мультяшную жабу с нуля: SM_Toad.blend, SM_Toad.fbx и четыре картинки.

uv run --no-project --python 3.13 --with bpy==5.3.1 python SourceArt/Toad/build_toad.py
Ключи: --out <папка> (по умолчанию папка скрипта), --no-render.

Единица сцены — 1 см, морда смотрит в -Y, низ стоит на z = 0.
"""
import argparse
import math
import pathlib

import bpy  # первым: bmesh и mathutils появляются только после него
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

NAME = "SM_Toad"
HEIGHT = 30.0
VIEWS = ("front", "side", "back", "three_quarter")

# Цвета заданы как в палитре (sRGB); в материал идут линейные значения.
MATERIALS = {
    "M_Toad_Green": "#6CC247",
    "M_Toad_DarkGreen": "#46962F",
    "M_Toad_Belly": "#F3EDB0",
    "M_Toad_White": "#FFFFFF",
    "M_Toad_Black": "#17140F",
    "M_Toad_Pink": "#F58E93",
}
GREEN, DARK, BELLY, WHITE, BLACK, PINK = range(len(MATERIALS))


def linear(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


class Mesh:
    """Копит замкнутые части будущего единого меша."""

    def __init__(self):
        self.verts, self.faces, self.mats = [], [], []

    def add(self, verts, faces, mat):
        start = len(self.verts)
        self.verts += [Vector(v) for v in verts]
        self.faces += [[start + i for i in face] for face in faces]
        self.mats += [mat] * len(faces)


def sphere(center, radii, segments=16, rings=10, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1)
    turn = Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(
        math.radians(rot[1]), 3, "Y") @ Matrix.Rotation(math.radians(rot[0]), 3, "X")
    bm.verts.ensure_lookup_table()
    verts = [Vector(center) + turn @ Vector([c * r for c, r in zip(v.co, radii)]) for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


def mirrored(part):
    verts, faces = part
    return [Vector((-v.x, v.y, v.z)) for v in verts], [face[::-1] for face in faces]


def tube(points, radii, sides=8):
    """Трубка переменной толщины с закруглёнными концами."""
    points = [Vector(p) for p in points]
    tangents = [(points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
                for i in range(len(points))]
    rings = [(points[0] - tangents[0] * radii[0] * 0.7, radii[0] * 0.7, tangents[0])]
    rings += list(zip(points, radii, tangents))
    rings.append((points[-1] + tangents[-1] * radii[-1] * 0.7, radii[-1] * 0.7, tangents[-1]))
    verts = []
    side = tangents[0].orthogonal().normalized()
    for center, radius, tangent in rings:
        side = (side - tangent * side.dot(tangent)).normalized()
        other = tangent.cross(side)
        verts += [center + (side * math.cos(a) + other * math.sin(a)) * radius
                  for a in (2 * math.pi * k / sides for k in range(sides))]
    faces = [[r * sides + k, r * sides + (k + 1) % sides,
              (r + 1) * sides + (k + 1) % sides, (r + 1) * sides + k]
             for r in range(len(rings) - 1) for k in range(sides)]
    last = (len(rings) - 1) * sides
    faces.append(list(range(sides))[::-1])
    faces.append([last + k for k in range(sides)])
    return verts, faces


def body_surface():
    """Тело, голова и бугры под глаза, слитые в одну гладкую поверхность."""
    blobs = [
        sphere((0, 1.0, 10.5), (11.5, 10.5, 10.0), 48, 32),
        sphere((0, -0.8, 17.5), (12.4, 9.4, 7.6), 48, 32),
        sphere((6.0, -1.8, 23.0), (5.6, 5.2, 5.6), 32, 24),
        sphere((-6.0, -1.8, 23.0), (5.6, 5.2, 5.6), 32, 24),
    ]
    raw = Mesh()
    for verts, faces in blobs:
        raw.add(verts, faces, GREEN)
    data = bpy.data.meshes.new("blob")
    data.from_pydata(raw.verts, [], raw.faces)
    obj = bpy.data.objects.new("blob", data)
    bpy.context.scene.collection.objects.link(obj)
    remesh = obj.modifiers.new("remesh", "REMESH")
    remesh.mode, remesh.voxel_size = "VOXEL", 0.35
    smooth = obj.modifiers.new("smooth", "SMOOTH")
    smooth.factor, smooth.iterations = 0.6, 12

    def evaluated():
        depsgraph = bpy.context.evaluated_depsgraph_get()
        result = obj.evaluated_get(depsgraph).to_mesh()
        result.calc_loop_triangles()
        return result

    decimate = obj.modifiers.new("decimate", "DECIMATE")
    decimate.ratio = min(1.0, 2600 / len(evaluated().loop_triangles))
    result = evaluated()
    verts = [v.co.copy() for v in result.vertices]
    faces = [list(t.vertices) for t in result.loop_triangles]
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(data)
    return relax_folds(verts, faces)


def relax_folds(verts, faces):
    """Разглаживает складки, которые упрощение сетки иногда оставляет на стыках."""
    bm = bmesh.new()
    points = [bm.verts.new(v) for v in verts]
    for face in faces:
        bm.faces.new([points[i] for i in face])
    for _ in range(10):
        bm.normal_update()
        folded = {v for e in bm.edges if e.calc_face_angle(0) > 1.0 for v in e.verts}
        if not folded:
            break
        bmesh.ops.smooth_vert(bm, verts=list(folded), factor=0.7,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    verts = [v.co.copy() for v in points]
    bm.free()
    return verts, faces


def patch(surface, origin, aim, half_w, half_h, lift=0.3, sink=0.5, rings=6, sides=28):
    """Тонкая замкнутая «нашлёпка», лежащая на поверхности: брюшко, пятна, зрачки.

    Лучи из origin в сторону aim находят точки поверхности; half_w и half_h —
    полуоси пятна в сантиметрах.
    """
    origin, aim = Vector(origin), Vector(aim)
    distance = (aim - origin).length
    forward = (aim - origin).normalized()
    right = forward.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(forward)

    def on_surface(r, angle):
        target = origin + forward * distance + right * (half_w * r * math.cos(angle)) + up * (
            half_h * r * math.sin(angle))
        hit, normal, _, _ = surface.ray_cast(origin, (target - origin).normalized())
        if normal.dot(hit - origin) < 0:
            normal = -normal
        return hit, normal

    front, back = [], []
    center, normal = on_surface(0, 0)
    front.append(center + normal * lift)
    back.append(center - normal * sink)
    for i in range(1, rings + 1):
        r = i / rings
        for k in range(sides):
            hit, normal = on_surface(r, 2 * math.pi * k / sides)
            front.append(hit + normal * (lift * (1 - r ** 4) + 0.04))
            if i < rings:
                back.append(hit - normal * sink)

    def cap(offset):
        faces = [[offset[0], offset[1][k], offset[1][(k + 1) % sides]] for k in range(sides)]
        for i in range(1, rings):
            faces += [[offset[i][k], offset[i + 1][k], offset[i + 1][(k + 1) % sides],
                       offset[i][(k + 1) % sides]] for k in range(sides)]
        return faces

    front_ids = [0] + [[1 + (i - 1) * sides + k for k in range(sides)] for i in range(1, rings + 1)]
    n = len(front)
    back_ids = [n] + [[n + 1 + (i - 1) * sides + k for k in range(sides)] for i in range(1, rings)]
    back_ids.append(front_ids[rings])  # общий край
    faces = cap(front_ids) + [face[::-1] for face in cap(back_ids)]
    return front + back, faces


def on_body(surface, origin, target, lift):
    origin = Vector(origin)
    direction = (Vector(target) - origin).normalized()
    hit, _, _, _ = surface.ray_cast(origin, direction)
    return hit + direction * lift


def build_parts():
    toad = Mesh()
    verts, faces = body_surface()
    toad.add(verts, faces, GREEN)
    body = BVHTree.FromPolygons(verts, faces)
    core = (0, 1.0, 14.0)

    toad.add(*patch(body, (0, 1.0, 9.5), (0, -12, 8.0), 8.6, 7.6, lift=0.35, rings=6, sides=28), BELLY)

    # Улыбка: широкая дуга с приподнятыми уголками.
    mouth = [on_body(body, core, (x, -12, 16.2 + 2.6 * (x / 7.0) ** 2), 0.12)
             for x in (7.0 * (i / 9 - 1) for i in range(19))]
    toad.add(*tube(mouth, [0.28] + [0.42] * 17 + [0.28], 6), BLACK)

    for side in (1, -1):
        toad.add(*patch(body, core, (side * 9.4, -10, 16.3), 2.0, 1.25, lift=0.25, rings=3, sides=16), PINK)
        toad.add(*sphere(on_body(body, core, (side * 1.5, -12, 20.2), 0.0), (0.45, 0.45, 0.35), 8, 5), DARK)

        # Глаз: белок, радужка-зрачок на нём и два блика.
        eye = Vector((side * 6.1, -4.7, 23.9))
        radius = 4.3
        verts, faces = sphere(eye, (radius,) * 3, 18, 12)
        toad.add(verts, faces, WHITE)
        ball = BVHTree.FromPolygons(verts, faces)
        look = Vector((side * 0.12, -1.0, 0.04)).normalized()
        pupil_center = eye + look * radius
        verts, faces = patch(ball, eye, pupil_center, 2.9, 3.1, lift=0.3, sink=0.3, rings=4, sides=20)
        toad.add(verts, faces, BLACK)
        pupil = BVHTree.FromPolygons(verts, faces)
        for dx, dz, size in ((1.1, 1.2, 0.85), (-0.9, -1.1, 0.42)):
            aim = pupil_center + Vector((dx, 0, dz))
            spot = on_body(pupil, aim + look * 8, aim, 0.0)  # луч снаружи, на лицевую сторону
            toad.add(*sphere(spot, (size, size * 0.3, size), 10, 6), WHITE)

    # Бородавки-пятнышки на спине.
    for x, z, size in ((-5.5, 17.5, 2.0), (4.0, 19.5, 1.4), (6.5, 12.0, 1.7),
                       (-2.0, 10.5, 1.3), (1.0, 15.0, 1.0), (-7.5, 11.0, 0.9)):
        toad.add(*patch(body, (0, 1.0, z), (x, 13, z), size, size * 0.85, lift=0.25, rings=3, sides=14), DARK)

    # Лапы: правая сторона, левая — зеркальная копия.
    legs = [
        (sphere((10.0, 2.2, 6.6), (4.8, 7.0, 5.6), 18, 12, rot=(-18, 0, -12)), GREEN),  # бедро
        (sphere((11.2, -3.6, 1.5), (3.2, 4.8, 1.5), 12, 8, rot=(0, 0, 24)), GREEN),    # ступня
        (tube([(6.6, -6.4, 11.0), (7.2, -8.8, 6.6), (6.6, -10.0, 2.4)], [2.5, 2.0, 1.7], 10), GREEN),
        (sphere((6.6, -10.6, 1.3), (2.6, 2.8, 1.3), 12, 8), GREEN),                    # кисть
    ]
    for x, y in ((4.9, -12.4), (6.7, -13.1), (8.5, -12.3)):
        legs.append((sphere((x, y, 0.95), (1.05, 1.3, 0.95), 8, 6), GREEN))
    for x, y in ((11.7, -8.4), (13.5, -7.7), (14.9, -6.3)):
        legs.append((sphere((x, y, 0.95), (1.05, 1.25, 0.95), 8, 6), GREEN))
    for part, mat in legs:
        toad.add(*part, mat)
        toad.add(*mirrored(part), mat)
    return toad


def build_object():
    toad = build_parts()
    low = min(v.z for v in toad.verts)
    scale = HEIGHT / (max(v.z for v in toad.verts) - low)
    verts = [Vector((v.x, v.y, v.z - low)) * scale for v in toad.verts]

    data = bpy.data.meshes.new(NAME)
    data.from_pydata(verts, [], toad.faces)
    for name, color in MATERIALS.items():
        material = bpy.data.materials.new(name)
        shader = material.node_tree.nodes["Principled BSDF"]
        rgba = (*linear(color), 1.0)
        shader.inputs["Base Color"].default_value = rgba
        shader.inputs["Roughness"].default_value = 0.25 if name.endswith(("Black", "White")) else 0.6
        material.diffuse_color = rgba
        data.materials.append(material)
    data.polygons.foreach_set("material_index", toad.mats)
    data.shade_smooth()
    data.validate()
    obj = bpy.data.objects.new(NAME, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def render(folder):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.render.resolution_x = scene.render.resolution_y = 800
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("world")
    scene.world = world
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (1, 1, 1, 1)
    background.inputs["Strength"].default_value = 0.62

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 1.8, math.radians(25)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type, camera.data.ortho_scale = "ORTHO", 40
    camera.data.clip_end = 1000
    scene.collection.objects.link(sun)
    scene.collection.objects.link(camera)
    scene.camera = camera

    # Азимут камеры от морды (-Y) и высота над горизонтом, в градусах.
    angles = {"front": (0, 4), "side": (90, 4), "back": (180, 8), "three_quarter": (35, 18)}
    target = Vector((0, 0, HEIGHT / 2))
    folder.mkdir(parents=True, exist_ok=True)
    for view in VIEWS:
        azimuth, elevation = (math.radians(a) for a in angles[view])
        away = Vector((math.sin(azimuth) * math.cos(elevation),
                       -math.cos(azimuth) * math.cos(elevation), math.sin(elevation)))
        camera.location = target + away * 100
        camera.rotation_euler = (-away).to_track_quat("-Z", "Y").to_euler()
        light = Matrix.Rotation(math.radians(-35), 3, "Z") @ Vector((away.x, away.y, 0)).normalized()
        sun.rotation_euler = (-(light + Vector((0, 0, 0.9))).normalized()).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(folder / f"{view}.png")
        bpy.ops.render.render(write_still=True)


def build(out, with_render=True):
    out = pathlib.Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = 0.01
    bpy.context.scene.unit_settings.length_unit = "CENTIMETERS"
    build_object()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{NAME}.blend"), compress=True)
    bpy.ops.export_scene.fbx(
        filepath=str(out / f"{NAME}.fbx"), object_types={"MESH"}, apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z", axis_up="Y",
        use_triangles=True, mesh_smooth_type="FACE")
    if with_render:
        render(out / "renders")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=pathlib.Path(__file__).parent)
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args()
    build(args.out, not args.no_render)
