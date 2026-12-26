"""Проверка кабины: python3 Art/Cabin/check.py. Код 0: всё в порядке.

--break ПОЛОМКА нарочно портит собранную кабину: проверка обязана это заметить.
"""
import argparse
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent / "Ship")]

import bpy  # noqa: E402  (первым: без него нет bmesh и mathutils)
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import header  # noqa: E402
import layout  # noqa: E402
import scene  # noqa: E402
from shiplib import stage  # noqa: E402

TALL, WIDE = layout.REFERENCE_ASPECT, 16 / 9
TOUCH = 0.006        # детали ближе этого считаются соединёнными, метры
RAYS = 90            # лучей по короткой стороне кадра
SHIFTS = {"garden": ("garden", (0, 0.5, 0)), "float": ("comms", (0, 0, 0.1)), "camera": ("helm", (-1.3, 0, 0.7)), "wheel": ("wheel", (0.12, 0, 0))}
BREAKS = (*SHIFTS, "wall", "header", "slots")
ERRORS = []


def expect(ok, message):
    if not ok:
        ERRORS.append(message)
    return ok


def check_layout():
    expect(set(layout.CAMERAS) == {"seat", "helm", "garden", "comms"}, f"ракурсы другие: {sorted(layout.CAMERAS)}")
    for name, cam in layout.CAMERAS.items():
        expect(len(cam.get("target", ())) == 3 and len(cam.get("location", ())) == 3 and cam.get("fov_h", 0) > 0, f"{name}: у камеры нет места, цели или угла")
    expect(len(layout.pots()) == 6, "горшков не 6")
    expect(set(layout.CLICK_BOXES) == {"helm", "garden", "comms"}, f"коробки другие: {sorted(layout.CLICK_BOXES)}")
    x0, x1 = layout.CHAIR["back_x"]
    expect(layout.BACK_X + 0.2 < x0 < x1 < layout.CAMERAS["seat"]["location"][0] - layout.LIMITS["camera_clearance"], "спинка кресла не помещается между глазами и задней стеной")


def check_header(broken):
    text = header.text() + ("\n// испорчено" if broken else "")
    expect(header.PATH.exists() and header.PATH.read_text(encoding="utf-8") == text, "CabinLayout.h устарел: запусти python3 Art/Cabin/header.py")


class Model:
    """Все части в одном дереве лучей; номер грани -> часть."""

    def __init__(self, parts):
        self.points, self.faces, self.owner = [], [], []
        for name, obj in parts.items():
            start = len(self.points)
            self.points += [obj.matrix_world @ v.co for v in obj.data.vertices]
            self.faces += [tuple(start + i for i in p.vertices) for p in obj.data.polygons]
            self.owner += [name] * len(obj.data.polygons)
        self.tree = BVHTree.FromPolygons(self.points, self.faces)

    def ray(self, start, way):
        """(точка, нормаль, часть, расстояние) или None."""
        spot, normal, index, distance = self.tree.ray_cast(Vector(start), Vector(way).normalized())
        return None if spot is None else (spot, normal, self.owner[index], distance)

    def subset(self, names, keep=lambda points: True):
        faces = [f for f, owner in zip(self.faces, self.owner) if owner in names and keep([self.points[i] for i in f])]
        return BVHTree.FromPolygons(self.points, faces) if faces else None


def check_part(name, obj):
    expect(max(abs(s - 1) for s in obj.scale) < 1e-6, f"{name}: масштаб не применён {tuple(obj.scale)}")
    expect(max(abs(a) for a in obj.rotation_euler) < 1e-6, f"{name}: поворот не применён")
    expect((Vector(layout.ORIGINS.get(name, (0, 0, 0))) - obj.location).length < 1e-5, f"{name}: начало координат не на месте")
    used = {obj.data.materials[p.material_index].name for p in obj.data.polygons}
    filled = {p.material_index for p in obj.data.polygons}
    empty = [m.name if m else "без материала" for i, m in enumerate(obj.data.materials) if i not in filled]
    expect(not empty, f"{name}: пустые слоты материалов: {', '.join(empty)}")
    expect(len(obj.data.uv_layers) == 1, f"{name}: слоёв UV {len(obj.data.uv_layers)}")
    obj.data.calc_loop_triangles()
    print(f"  {obj.name:<16} {len(obj.data.loop_triangles):>6} треугольников, материалов {len(used)}")
    return len(obj.data.loop_triangles), used


def check_wheel(model, obj):
    """Колесо отцентрировано на оси и крутится, ничего не задевая."""
    points = [v.co for v in obj.data.vertices]
    for axis in (1, 2):
        lo, hi = min(p[axis] for p in points), max(p[axis] for p in points)
        expect(abs(lo + hi) < 0.004, f"колесо: ось не в середине, сдвиг {(lo + hi) / 2:.3f} м")
        expect(abs(hi - layout.WHEEL["reach"]) < 0.01, f"колесо: вылет {hi:.3f} м, в layout {layout.WHEEL['reach']}")
    others = model.subset(set(layout.PARTS) - {"wheel"})
    rim = [tuple(p.vertices) for p in obj.data.polygons if min(math.hypot(points[i].y, points[i].z) for i in p.vertices) > 0.11]
    for angle in range(0, 45, 5):
        turned = [obj.matrix_world @ (Matrix.Rotation(math.radians(angle), 4, "X") @ p) for p in points]
        if not expect(not BVHTree.FromPolygons(turned, rim).overlap(others), f"колесо при повороте на {angle} градусов задевает соседей"):
            break


def _islands(obj):
    """Отдельные детали части: список (точки, грани)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    seen, result = set(), []
    for face in bm.faces:
        if face in seen:
            continue
        seen.add(face)
        stack, faces = [face], []
        while stack:
            current = stack.pop()
            faces.append(current)
            for vert in current.verts:
                for other in vert.link_faces:
                    if other not in seen:
                        seen.add(other)
                        stack.append(other)
        index, points = {}, []
        for f in faces:
            for v in f.verts:
                if v not in index:
                    index[v] = len(points)
                    points.append(v.co.copy())
        result.append((points, [tuple(index[v] for v in f.verts) for f in faces]))
    bm.free()
    return result


def _touching(a, b):
    if a["tree"].overlap(b["tree"]):
        return True
    small, big = (a, b) if len(a["points"]) < len(b["points"]) else (b, a)
    for one, other in ((small, big), (big, small)):
        for p in one["points"]:
            spot, normal, _, distance = other["tree"].find_nearest(p, 0.5)
            if spot is not None and (distance < TOUCH or (one is small and (p - spot).dot(normal) < 0)):
                return True
    return False


def check_connected(parts):
    """Каждая деталь через соседей держится за оболочку: ничего не висит в воздухе."""
    items = []
    for name, obj in parts.items():
        for points, faces in _islands(obj):
            lo, hi = ([f(p[k] for p in points) for k in range(3)] for f in (min, max))
            items.append({"part": name, "points": points, "tree": BVHTree.FromPolygons(points, faces), "lo": lo, "hi": hi})
    root = max(range(len(items)), key=lambda i: math.dist(items[i]["lo"], items[i]["hi"]))
    held, queue = {root}, [root]
    while queue:
        a = items[queue.pop()]
        for i, b in enumerate(items):
            if i not in held and all(a["lo"][k] - TOUCH < b["hi"][k] and b["lo"][k] - TOUCH < a["hi"][k] for k in range(3)) and _touching(a, b):
                held.add(i)
                queue.append(i)
    loose = [items[i] for i in range(len(items)) if i not in held]
    for item in loose[:8]:
        middle = ", ".join(f"{(a + b) / 2:.2f}" for a, b in zip(item["lo"], item["hi"]))
        expect(False, f"{item['part']}: деталь висит в воздухе около ({middle})")
    expect(len(loose) <= 8, f"висящих деталей всего {len(loose)}")
    print(f"  деталей {len(items)}, висит {len(loose)}")


def check_inside(model, parts):
    """Предметы не заходят в стены и друг в друга."""
    walls = layout.profile()
    for name in ("helm", "wheel", "garden", "comms"):
        out = 0.0
        for v in parts[name].data.vertices:
            x, y, z = parts[name].matrix_world @ v.co
            side = max((abs(yy) for yy, zz in walls if zz >= z), default=0.0) if z > 0.3 else layout.HALF_WIDTH
            out = max(out, abs(y) - side, x - layout.front_x(z), layout.BACK_X - x, -z - 0.005)
        expect(out <= 0, f"{name}: заходит в стену или пол на {out:.3f} м")
    above_floor = lambda points: max(p.z for p in points) > 0.05
    for name in ("garden", "comms"):
        rest = model.subset(set(layout.PARTS) - {name}, above_floor)
        expect(not model.subset({name}, above_floor).overlap(rest), f"{name}: пересекается с соседним предметом")
    expect(not model.subset({"helm"}, above_floor).overlap(model.subset({"shell"}, above_floor)), "helm: пересекается с оболочкой")


def check_boxes(parts):
    for name, box in layout.CLICK_BOXES.items():
        back = Matrix.LocRotScale(Vector(box["center"]), Matrix.Rotation(math.radians(box["yaw"]), 3, "Z"), None).inverted()
        half, low = box["half"], box["center"][2] - box["half"][2]
        for part in layout.CLICK_PARTS[name]:
            if part == "helm":
                continue   # у штурвала коробка охватывает колесо, тумба ниже
            points = [back @ (parts[part].matrix_world @ v.co) for v in parts[part].data.vertices]
            points = [p for p in points if p.z + box["center"][2] > low + 0.08]
            over = max(max(abs(p[k]) - half[k] for p in points) for k in range(3))
            expect(over < 0.05, f"{name}: предмет торчит из коробки нажатия на {over:.2f} м")
            for k, axis in enumerate(("глубине", "ширине", "высоте")):
                reach = max(p[k] for p in points) - min(p[k] for p in points)
                expect(reach > 1.4 * half[k], f"{name}: коробка нажатия велика по {axis}")
    for aspect, label in ((TALL, "9:16"), (WIDE, "16:9")):
        rects = {name: layout.box_rect("seat", name, aspect) for name in layout.CLICK_BOXES}
        names = list(rects)
        for i, a in enumerate(names):
            r = rects[a]
            expect(min(r) >= 0 and max(r) <= 1, f"{a}: коробка с кресла обрезана краем кадра {label} ({', '.join(f'{v:.2f}' for v in r)})")
            for c in names[i + 1:]:
                q = rects[c]
                expect(r[2] <= q[0] or q[2] <= r[0] or r[3] <= q[1] or q[3] <= r[1], f"коробки {a} и {c} перекрываются в кадре {label}")
        for name in names:
            r = layout.box_rect(name, name, aspect)
            expect(min(r) >= 0 and max(r) <= 1, f"{name}: предмет обрезан в своём ракурсе {label} ({', '.join(f'{v:.2f}' for v in r)})")
            expect((r[1] + r[3]) / 2 >= 0.5, f"{name}: предмет не в верхней половине своего ракурса {label}")


def _frame_rays(name, aspect):
    """Лучи через середины клеток кадра."""
    cam = layout.CAMERAS[name]
    turn = (Vector(cam["target"]) - Vector(cam["location"])).to_track_quat("-Z", "Y")
    half = math.tan(math.radians(layout.fov_for(name, aspect) / 2))
    cols, rows = (RAYS, round(RAYS / aspect)) if aspect < 1 else (round(RAYS * aspect), RAYS)
    for j in range(rows):
        for i in range(cols):
            yield turn @ Vector((half * (2 * (i + 0.5) / cols - 1), half / aspect * (2 * (j + 0.5) / rows - 1), -1))


def _through_window(start, way):
    """Луч, не встретивший ничего, проходит через проём окна."""
    slope = way.x + layout.FRONT_SLOPE * way.z
    if abs(slope) < 1e-9:
        return False
    t = (layout.FRONT_X - layout.FRONT_SLOPE * start[2] - start[0]) / slope
    y, z = start[1] + way.y * t, start[2] + way.z * t
    ring, inside = layout.window(0.01), False
    for (y1, z1), (y2, z2) in zip(ring, ring[1:] + ring[:1]):
        if (z1 > z) != (z2 > z) and y < y1 + (y2 - y1) * (z - z1) / (z2 - z1):
            inside = not inside
    return t > 0 and inside


def _in_box(name, point):
    box = layout.CLICK_BOXES[name]
    d = Matrix.Rotation(-math.radians(box["yaw"]), 3, "Z") @ (point - Vector(box["center"]))
    return all(abs(d[k]) <= box["half"][k] + 0.02 for k in range(3))


def check_views(model):
    owner = {part: name for name, parts in layout.CLICK_PARTS.items() for part in parts}
    for name, cam in layout.CAMERAS.items():
        start = cam["location"]
        nearest = model.tree.find_nearest(Vector(start))[3]
        expect(nearest >= layout.LIMITS["camera_clearance"], f"{name}: до ближайшей поверхности {nearest:.2f} м")
        for aspect, label in ((TALL, "9:16"), (WIDE, "16:9")):
            seen, total, holes, inside_out = {}, 0, 0, 0
            for way in _frame_rays(name, aspect):
                total += 1
                hit = model.ray(start, way)
                if hit is None:
                    holes += not _through_window(start, way)
                    continue
                inside_out += hit[1].dot(way) > 0
                thing = owner.get(hit[2])
                if thing and _in_box(thing, hit[0]):
                    seen[thing] = seen.get(thing, 0) + 1
            expect(not holes, f"{name}, {label}: дыра в стене, лучей {holes}")
            expect(inside_out <= total * 0.001, f"{name}, {label}: видна изнанка, лучей {inside_out} из {total}")
            if name == "seat":
                print(f"  с кресла {label}: " + ", ".join(f"{thing} {seen.get(thing, 0) / total:.1%}" for thing in layout.CLICK_BOXES))
                if aspect == TALL:
                    for thing, least in layout.LIMITS["seat_share"].items():
                        share = seen.get(thing, 0) / total
                        expect(share >= least, f"{thing}: с кресла занимает {share:.1%} кадра, нужно {least:.0%}")
    # Вокруг кресла: камера может повернуться куда угодно.
    rnd = random.Random(1)
    ways = [Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized() for _ in range(6000)]
    start = layout.CAMERAS["seat"]["location"]
    holes = sum(model.ray(start, way) is None and not _through_window(start, way) for way in ways)
    expect(not holes, f"дыра в стене при взгляде вокруг, лучей {holes}")


def check_targets(model):
    """К предмету своего ракурса луч доходит без помех."""
    def clear(view, point, label):
        start = Vector(layout.CAMERAS[view]["location"])
        way = Vector(point) - start
        hit = model.ray(start, way)
        expect(hit is None or hit[3] >= way.length - 0.03, f"{view}: {label} закрыто ({hit and hit[2]})")

    for i, (x, y, z) in enumerate(layout.pots(), 1):
        for up in (0.10, 0.20, 0.35):
            clear("garden", (x, y, z + up), f"растение {i}")
        up_hit = model.ray((x, y, z + 0.01), (0, 0, 1))
        expect(up_hit[3] >= layout.PLANT_CLEARANCE - 0.01, f"горшок {i}: над землёй свободно только {up_hit[3]:.2f} м")
        soil = model.ray((x, y, z + 0.05), (0, 0, -1))
        expect(soil and soil[2] == "garden" and abs(soil[3] - 0.05) < 0.01, f"горшок {i}: точка не на земле горшка")
    for right in (-0.35, 0, 0.35):
        for z in (1.35, 1.68, 2.0):
            clear("comms", layout.local(layout.COMMS, right, -0.03, z), "экран")
    x, y, z = layout.WHEEL["axis"]
    for i in range(8):
        a = math.radians(45 * i)
        r = layout.WHEEL["radius"]
        clear("helm", (x - 0.09, y + r * math.cos(a), z + r * math.sin(a)), "колесо")


def main():
    parser = argparse.ArgumentParser(description="Проверка кабины капитана")
    parser.add_argument("--break", dest="broken", choices=BREAKS, metavar="ПОЛОМКА", help="нарочно испортить кабину: " + ", ".join(BREAKS))
    broken = parser.parse_args().broken

    check_layout()
    check_header(broken == "header")
    stage.reset()
    parts = scene.build()
    if broken in SHIFTS:
        name, shift = SHIFTS[broken]
        parts[name].data.transform(Matrix.Translation(shift))
    if broken == "slots":
        parts["wheel"].data.materials.append(bpy.data.materials["M_Ship_Glow"])
    if broken == "wall":
        bm = bmesh.new()
        bm.from_mesh(parts["shell"].data)
        side = [f for f in bm.faces if abs(f.calc_center_median().y) > layout.HALF_WIDTH - 0.01 and f.calc_area() > 0.5]
        bmesh.ops.delete(bm, geom=side, context="FACES")
        bm.to_mesh(parts["shell"].data)
        bm.free()
    bpy.context.view_layer.update()

    total, materials = 0, set()
    expect(set(parts) == {"shell", "helm", "wheel", "garden", "comms"}, f"части другие: {sorted(parts)}")
    for name, obj in parts.items():
        if expect(obj.data.polygons, f"{name}: пустая часть"):
            triangles, used = check_part(name, obj)
            total, materials = total + triangles, materials | used
    expect(total <= layout.LIMITS["total_triangles"], f"треугольников {total}, можно {layout.LIMITS['total_triangles']}")
    expect(len(materials) <= layout.LIMITS["materials"], f"материалов {len(materials)}, можно {layout.LIMITS['materials']}")
    print(f"  всего            {total:>6} треугольников, материалов {len(materials)}")
    model = Model(parts)
    check_wheel(model, parts["wheel"])
    check_connected(parts)
    check_inside(model, parts)
    check_boxes(parts)
    check_views(model)
    check_targets(model)
    for error in ERRORS:
        print("ОШИБКА:", error)
    print("Проверка не пройдена" if ERRORS else "Проверка пройдена")
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
