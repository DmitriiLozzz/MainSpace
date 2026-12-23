"""Простые скруглённые формы. Builder складывает их в один объект без модификаторов."""
import math

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from . import palette

AXES = {"X": Euler((0, math.pi / 2, 0)), "Y": Euler((-math.pi / 2, 0, 0)), "Z": Euler((0, 0, 0))}


def rounded_rect(w, h, r, n=5):
    """Точки скруглённого прямоугольника с центром в нуле, против часовой стрелки."""
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    points = []
    for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(n + 1):
            a = math.pi / 2 * (q + i / n)
            points.append((sx * (w / 2 - r) + r * math.cos(a), sy * (h / 2 - r) + r * math.sin(a)))
    return points


def circle(r, n=24, start=0.0):
    return [(r * math.cos(start + 2 * math.pi * i / n), r * math.sin(start + 2 * math.pi * i / n)) for i in range(n)]


class Builder:
    def __init__(self, name, prefix="SM_Ship_"):
        self.name, self.prefix = name, prefix
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.stack = [Matrix.Identity(4)]

    # --- вложенные системы координат: with b.at((x, y, z), rot=(...)): ...
    def at(self, location=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
        return _Frame(self, Matrix.LocRotScale(Vector(location), Euler([math.radians(a) for a in rot]), Vector((scale,) * 3)))

    def _take(self, bm, color, matrix=None, fix=True):
        """Красит временную сетку и переносит в общую. color: имя или функция(грань) -> имя."""
        if fix:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
        for face in bm.faces:
            name = color(face) if callable(color) else color
            face.material_index, face.smooth = palette.material_index(name), True
            for loop in face.loops:
                loop[layer].uv = palette.uv(name)
        bm.transform(self.stack[-1] @ (matrix or Matrix.Identity(4)))
        mesh = bpy.data.meshes.new("tmp")
        bm.to_mesh(mesh)
        bm.free()
        self.bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)

    @staticmethod
    def _matrix(location, rot, axis="Z"):
        return Matrix.LocRotScale(Vector(location), Euler([math.radians(a) for a in rot]), None) @ AXES[axis].to_matrix().to_4x4()

    def box(self, center, size, color, r=0.05, rot=(0, 0, 0), seg=None):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        r = min(r, min(size) * 0.49)
        # Мелким предметам хватает одной грани на фаску.
        seg = seg or (1 if r < 0.032 else 2)
        if r > 0:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r, segments=seg, profile=0.5, affect="EDGES")
        self._take(bm, color, self._matrix(center, rot))

    def lathe(self, center, profile, color, axis="Z", seg=20, rot=(0, 0, 0)):
        """Тело вращения. profile: [(радиус, высота)] снизу вверх; радиус 0 закрывает торец. color: имя или список на участок."""
        bm = bmesh.new()
        rings = []
        for radius, z in profile:
            if radius < 1e-6:
                rings.append([bm.verts.new((0, 0, z))])
            else:
                rings.append([bm.verts.new((radius * math.cos(2 * math.pi * i / seg), radius * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
        colors = {}
        for k, (a, b) in enumerate(zip(rings, rings[1:])):
            for i in range(seg):
                j = (i + 1) % seg
                corners = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
                corners = list(dict.fromkeys(corners))
                if len(corners) > 2:
                    colors[bm.faces.new(corners)] = color if isinstance(color, str) else color[k]
        for ring, k in ((rings[0], 0), (rings[-1], -1)):
            if len(ring) > 2:
                colors[bm.faces.new(ring)] = color if isinstance(color, str) else color[k]
        self._take(bm, lambda f: colors[f], self._matrix(center, rot, axis))

    def cyl(self, center, r, h, color, axis="Z", top=None, bevel=0.04, seg=20, rot=(0, 0, 0)):
        """Цилиндр или усечённый конус с фасками; center: середина."""
        t = r if top is None else top
        b = min(bevel, h * 0.45, r * 0.9, t * 0.9)
        k = b * 0.3
        profile = [(r - b, -h / 2), (r - k, -h / 2 + k), (r, -h / 2 + b), (t, h / 2 - b), (t - k, h / 2 - k), (t - b, h / 2)]
        self.lathe(center, profile, color, axis, seg, rot)

    def ball(self, center, size, color, seg=16, rot=(0, 0, 0)):
        """Шар или эллипсоид; size: диаметр или три диаметра."""
        size = (size,) * 3 if isinstance(size, (int, float)) else size
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(4, seg * 2 // 3), radius=0.5)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        self._take(bm, color, self._matrix(center, rot))

    def tube(self, points, r, color, closed=False, seg=8, balls=False):
        """Труба по точкам: провода, неон, канаты, поручни."""
        points = [Vector(p) for p in points]
        n, bm, rings = len(points), bmesh.new(), []
        side = None
        for i, p in enumerate(points):
            before = points[i - 1] if i or closed else p
            after = points[(i + 1) % n] if i < n - 1 or closed else p
            a, b = (p - before).normalized(), (after - p).normalized()
            along = (a + b).normalized()
            if side is None:
                side = along.orthogonal().normalized()
            side = (side - along * side.dot(along)).normalized()
            other = along.cross(side)
            # Уширение на изломе, чтобы труба не сплющивалась.
            stretch = 1.0 / max(0.6, along.dot(b if b.length else a))
            rings.append([bm.verts.new(p + (side * math.cos(t) + other * math.sin(t)) * r * stretch) for t in (2 * math.pi * k / seg for k in range(seg))])
        pairs = list(zip(rings, rings[1:]))
        for a, b in pairs:
            for k in range(seg):
                bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
        if closed:
            # Рамка поворачивается вдоль кольца: соединяем с ближайшим сдвигом.
            a, b = rings[-1], rings[0]
            shift = min(range(seg), key=lambda s: (a[0].co - b[s].co).length)
            for k in range(seg):
                bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1 + shift) % seg], b[(k + shift) % seg]))
        else:
            bm.faces.new(rings[0])
            bm.faces.new(rings[-1])
        self._take(bm, color)
        if balls:
            self.ball(points[0], r * 2, color, min(seg, 10))
            self.ball(points[-1], r * 2, color, min(seg, 10))

    def ring(self, center, radius, r, color, axis="Y", seg=28, rot=(0, 0, 0), tube_seg=8):
        bm = bmesh.new()
        rings = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            rings.append([bm.verts.new(((radius + r * math.cos(t)) * math.cos(a), (radius + r * math.cos(t)) * math.sin(a), r * math.sin(t))) for t in (2 * math.pi * k / tube_seg for k in range(tube_seg))])
        for i in range(seg):
            a, b = rings[i], rings[(i + 1) % seg]
            for k in range(tube_seg):
                bm.faces.new((a[k], b[k], b[(k + 1) % tube_seg], a[(k + 1) % tube_seg]))
        self._take(bm, color, self._matrix(center, rot, axis))

    def plate(self, outline, y, depth, color, r=0.03):
        """Плоская фигура из точек (x, z), выдавленная от y на depth назад."""
        bm = bmesh.new()
        front = [bm.verts.new((x, y, z)) for x, z in outline]
        back = [bm.verts.new((x, y + depth, z)) for x, z in outline]
        face = bm.faces.new(front)
        bm.faces.new(back[::-1])
        for i in range(len(outline)):
            j = (i + 1) % len(outline)
            bm.faces.new((front[i], front[j], back[j], back[i]))
        if r > 0:
            bmesh.ops.bevel(bm, geom=list(face.edges), offset=r, segments=2, profile=0.5, affect="EDGES")
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        self._take(bm, color)

    def loft(self, rings, colors, cap=True):
        """Поверхность через кольца с равным числом точек. colors: имя, список по участкам или функция(участок, точка) -> имя."""
        bm = bmesh.new()
        rows = [[bm.verts.new(p) for p in ring] for ring in rings]
        paint = {}
        n, last = len(rows[0]), len(rows) - 2
        pick = colors if callable(colors) else (lambda k, i: colors if isinstance(colors, str) else colors[k])
        for k, (a, b) in enumerate(zip(rows, rows[1:])):
            for i in range(n):
                j = (i + 1) % n
                paint[bm.faces.new((a[i], a[j], b[j], b[i]))] = pick(k, i)
        if cap is True:
            paint[bm.faces.new(rows[0])] = pick(0, 0)
            paint[bm.faces.new(rows[-1])] = pick(last, 0) if callable(colors) or isinstance(colors, str) else colors[-1]
        elif cap == "loop":
            for i in range(n):
                j = (i + 1) % n
                paint[bm.faces.new((rows[-1][i], rows[-1][j], rows[0][j], rows[0][i]))] = pick(last, i) if callable(colors) or isinstance(colors, str) else colors[-1]
        self._take(bm, lambda f: paint[f])

    def sheet(self, grid, thickness, color):
        """Ткань из сетки точек grid[строка][столбец]; толщина вдоль Y. color: имя или функция(строка, столбец)."""
        bm = bmesh.new()
        half = Vector((0, thickness / 2, 0))
        front = [[bm.verts.new(Vector(p) - half) for p in row] for row in grid]
        back = [[bm.verts.new(Vector(p) + half) for p in row] for row in grid]
        paint = {}
        pick = color if callable(color) else (lambda row, col: color)
        rows, cols = len(grid) - 1, len(grid[0]) - 1
        for i in range(rows):
            for j in range(cols):
                paint[bm.faces.new((front[i][j], front[i][j + 1], front[i + 1][j + 1], front[i + 1][j]))] = pick(i, j)
                paint[bm.faces.new((back[i + 1][j], back[i + 1][j + 1], back[i][j + 1], back[i][j]))] = pick(i, j)
        for i in range(rows):
            for j in (0, cols):
                paint[bm.faces.new((front[i][j], front[i + 1][j], back[i + 1][j], back[i][j]))] = pick(i, min(j, cols - 1))
        for j in range(cols):
            for i in (0, rows):
                paint[bm.faces.new((front[i][j], front[i][j + 1], back[i][j + 1], back[i][j]))] = pick(min(i, rows - 1), j)
        self._take(bm, lambda f: paint[f])

    # --- вырез: вычитает из уже построенного тела коробки другого Builder
    def cut(self, cutter):
        body, knife = self.finish(weighted=False), cutter.finish(weighted=False)
        modifier = body.modifiers.new("cut", "BOOLEAN")
        modifier.operation, modifier.object, modifier.solver = "DIFFERENCE", knife, "EXACT"
        mesh = _evaluated(body)
        self.bm = bmesh.new()
        self.bm.from_mesh(mesh)
        self.uv = self.bm.loops.layers.uv.active
        for thing in (body, knife):
            data = thing.data
            bpy.data.objects.remove(thing)
            bpy.data.meshes.remove(data)
        bpy.data.meshes.remove(mesh)
        return self

    def join(self, other):
        mesh = bpy.data.meshes.new("tmp")
        other.bm.to_mesh(mesh)
        self.bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)

    def finish(self, location=(0, 0, 0), weighted=True):
        """Один объект с масштабом 1. Материалы без граней убираются; промежуточным сеткам (weighted=False) нужны все три."""
        mesh = bpy.data.meshes.new(self.prefix + self.name)
        for material in palette.materials():
            mesh.materials.append(material)
        stable_mesh(self.bm, mesh)
        self.bm.free()
        obj = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if weighted:
            mesh.set_sharp_from_angle(angle=math.radians(42))
            modifier = obj.modifiers.new("normals", "WEIGHTED_NORMAL")
            modifier.keep_sharp = True
            result = _evaluated(obj)
            obj.modifiers.clear()
            obj.data = result
            bpy.data.meshes.remove(mesh)
            result.name = obj.name
            _drop_unused_materials(result)
        obj.location = location
        return obj


def _evaluated(obj):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)


def stable_mesh(bm, mesh):
    """bmesh в mesh с постоянным порядком граней: фаски Blender при каждом запуске нумеруют их по-своему,
    а от порядка зависят и нормали, и хеш содержимого."""
    layer = bm.loops.layers.uv.active
    bm.verts.index_update()
    rows = []
    for face in bm.faces:
        corners = [(loop.vert.index, tuple(loop[layer].uv) if layer else ()) for loop in face.loops]
        first = min(range(len(corners)), key=lambda i: corners[i][0])
        rows.append((corners[first:] + corners[:first], face.material_index, face.smooth))
    rows.sort()
    mesh.from_pydata([v.co for v in bm.verts], [], [[index for index, _ in corners] for corners, _, _ in rows])
    if layer:
        mesh.uv_layers.new(name=layer.name).uv.foreach_set("vector", [c for corners, _, _ in rows for _, uv in corners for c in uv])
    mesh.polygons.foreach_set("material_index", [material for _, material, _ in rows])
    mesh.polygons.foreach_set("use_smooth", [smooth for _, _, smooth in rows])
    mesh.update()


def _drop_unused_materials(mesh):
    """Пустой слот в Unreal: лишняя запись, которую никто не видит."""
    indices = [0] * len(mesh.polygons)
    mesh.polygons.foreach_get("material_index", indices)
    used = sorted(set(indices))
    if len(used) == len(mesh.materials):
        return
    keep, place = [mesh.materials[i] for i in used], {old: new for new, old in enumerate(used)}
    mesh.materials.clear()
    for material in keep:
        mesh.materials.append(material)
    mesh.polygons.foreach_set("material_index", [place[i] for i in indices])
    mesh.update()


class _Frame:
    def __init__(self, builder, matrix):
        self.builder, self.matrix = builder, matrix

    def __enter__(self):
        self.builder.stack.append(self.builder.stack[-1] @ self.matrix)
        return self.builder

    def __exit__(self, *_):
        self.builder.stack.pop()
