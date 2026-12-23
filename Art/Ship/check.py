"""Проверка корабля: python3 Art/Ship/check.py. Код 0: всё в порядке.

--break ОТСЕК сдвигает собранную геометрию отсека на полметра: проверка обязана это заметить.
"""
import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import layout  # noqa: E402
from shiplib import scene  # noqa: E402

BREAK_SHIFT = 0.5
REQUIRED = ("title", "theme", "origin", "size", "entry")
ERRORS = []


def expect(ok, message):
    if not ok:
        ERRORS.append(message)
    return ok


def check_layout():
    expect(set(layout.ROOMS) == {"bridge", "plantation", "comms", "hold", "herbarium", "airlock"}, f"состав отсеков другой: {sorted(layout.ROOMS)}")
    expect(len(layout.ROOMS["plantation"].get("pots", ())) == 6, "у плантации не 6 горшков")
    expect(len(layout.ROOMS["hold"].get("goods", ())) == 4, "у трюма не 4 товара")
    names = list(layout.ROOMS)
    for name, room in layout.ROOMS.items():
        if not expect(all(key in room for key in REQUIRED), f"{name}: нет полей {[k for k in REQUIRED if k not in room]}"):
            continue
        lo, hi = layout.bounds(name)
        points = [room["entry"], *room.get("pots", ()), *room.get("goods", ()), *([room["trader"]] if "trader" in room else [])]
        for point in points:
            place = layout.world(name, point)
            expect(all(a <= p <= b for a, p, b in zip(lo, place, hi)), f"{name}: точка {point} вне отсека")
        for other in names[names.index(name) + 1:]:
            lo2, hi2 = layout.bounds(other)
            expect(any(b <= c or d <= a for a, b, c, d in zip(lo, hi, lo2, hi2)), f"{name} пересекается с {other}")


def check_files():
    for name in layout.PARTS:
        path = ROOT / "parts" / f"{name}.py"
        if not expect(path.exists(), f"нет файла {path.name}"):
            continue
        public = [n.name for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
        # У корпуса и отсеков одна функция сборки; остальное (расчёт обводов) не строит части.
        expect("build" in public, f"parts/{path.name}: нет функции build")
        expect(name == layout.HULL or public == ["build"], f"parts/{path.name}: лишние открытые функции {public}")


def check_part(name, obj):
    tolerance = layout.LIMITS["bounds_tolerance"]
    lo, hi = layout.bounds(name)
    points = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if not expect(points, f"{name}: пустая часть"):
        return 0, set()
    for axis, label in enumerate("XYZ"):
        low, high = min(p[axis] for p in points), max(p[axis] for p in points)
        expect(low >= lo[axis] - tolerance, f"{name}: выходит за границы на {lo[axis] - low:.3f} м в сторону -{label}")
        expect(high <= hi[axis] + tolerance, f"{name}: выходит за границы на {high - hi[axis]:.3f} м в сторону +{label}")
        if name in layout.ROOMS:
            expect(high - low >= 0.9 * (hi[axis] - lo[axis]), f"{name}: по оси {label} занимает {high - low:.2f} м из {hi[axis] - lo[axis]:.2f}, отсек не достроен")
    expect(max(abs(s - 1) for s in obj.scale) < 1e-6, f"{name}: масштаб не применён {tuple(obj.scale)}")
    expect(max(abs(a) for a in obj.rotation_euler) < 1e-6, f"{name}: поворот не применён")
    used = {obj.data.materials[p.material_index].name for p in obj.data.polygons if obj.data.materials[p.material_index]}
    expect(len(used) <= layout.LIMITS["part_materials"], f"{name}: материалов {len(used)}")
    expect(len(obj.data.uv_layers) == 1, f"{name}: слоёв UV {len(obj.data.uv_layers)}")
    obj.data.calc_loop_triangles()
    triangles = len(obj.data.loop_triangles)
    limit = layout.LIMITS["hull_triangles" if name == layout.HULL else "room_triangles"]
    expect(triangles <= limit, f"{name}: треугольников {triangles}, можно {limit}")
    print(f"  {name:<11} {triangles:>6} треугольников, материалов {len(used)}")
    return triangles, used


def check_hull_clear(hull):
    """Корпус (двигатели, пушки, доски) не торчит внутрь отсеков."""
    points = [hull.matrix_world @ v.co for v in hull.data.vertices]
    tree = BVHTree.FromPolygons(points, [tuple(p.vertices) for p in hull.data.polygons])
    for name in layout.ROOMS:
        lo, hi = ([a + s * 0.02 for a in side] for side, s in zip(layout.bounds(name), (1, -1)))
        corners = [Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        box = BVHTree.FromPolygons(corners, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        inside = any(all(a < c < b for a, c, b in zip(lo, p, hi)) for p in points)
        expect(not inside and not tree.overlap(box), f"{name}: корпус заходит внутрь отсека")


def check_cameras():
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y = 1080, 1920
    for name in layout.ROOMS:
        camera = bpy.data.objects.get("Cam_" + name)
        expect(bpy.data.objects.get("Entry_" + name), f"{name}: нет точки входа")
        if not expect(camera and camera.type == "CAMERA", f"{name}: нет камеры"):
            continue
        (x0, y0, z0), (x1, _, z1) = layout.bounds(name)
        for corner in ((x0, y0, z0), (x1, y0, z0), (x0, y0, z1), (x1, y0, z1)):
            u, v, depth = world_to_camera_view(s, camera, Vector(corner))
            expect(depth > 0 and 0 <= u <= 1 and 0 <= v <= 1, f"{name}: угол отсека не попал в кадр камеры ({u:.2f}, {v:.2f})")
    for label, count in (("Pot", 6), ("Good", 4)):
        expect(all(bpy.data.objects.get(f"{label}_{i}") for i in range(1, count + 1)), f"не все точки {label}_1..{count}")


def main():
    parser = argparse.ArgumentParser(description="Проверка корабля-хаба")
    parser.add_argument("--break", dest="broken", choices=list(layout.ROOMS), metavar="ОТСЕК", help="нарочно сдвинуть отсек, чтобы проверить саму проверку")
    args = parser.parse_args()

    check_layout()
    check_files()
    scene.reset()
    parts = scene.build()
    if args.broken:
        parts[args.broken].data.transform(Matrix.Translation((BREAK_SHIFT, 0, 0)))
        print(f"Нарочно сдвинут отсек {args.broken}: {BREAK_SHIFT} м в сторону +X")
    bpy.context.view_layer.update()
    total, materials = 0, set()
    for name in layout.PARTS:
        if expect(name in parts, f"{name}: не собран"):
            triangles, used = check_part(name, parts[name])
            total, materials = total + triangles, materials | used
    check_hull_clear(parts[layout.HULL])
    check_cameras()
    expect(total <= layout.LIMITS["total_triangles"], f"всего треугольников {total}, можно {layout.LIMITS['total_triangles']}")
    expect(len(materials) <= layout.LIMITS["materials"], f"материалов на корабль {len(materials)}, можно {layout.LIMITS['materials']}")
    print(f"  всего       {total:>6} треугольников, материалов {len(materials)}")
    for error in ERRORS:
        print("ОШИБКА:", error)
    print("Проверка не пройдена" if ERRORS else "Проверка пройдена")
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
