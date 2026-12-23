"""Сборка сцены: части корабля, точки, камеры, свет и фон."""
import importlib
import math
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import layout  # noqa: E402
from .shapes import Builder  # noqa: E402
from .stage import add_camera, light, place_in, planet, reset, space_world, stars  # noqa: E402,F401  (reset нужен build.py и check.py)

LIGHT_TINT = {"amber": (1, 0.80, 0.55), "red": (1, 0.72, 0.66), "green": (0.92, 1, 0.82), "blue": (0.75, 0.88, 1),
              "violet": (0.90, 0.80, 1), "teal": (0.95, 1, 0.92)}


class Context:
    """Передаётся в build(ctx) каждой части."""

    def __init__(self, name):
        self.name = name
        self.room = layout.ROOMS.get(name)
        self.size = self.room["size"] if self.room else None
        self.layout = layout
        self.b = Builder(name.capitalize())


def build_part(name):
    ctx = Context(name)
    importlib.import_module(f"parts.{name}").build(ctx)
    origin = ctx.room["origin"] if ctx.room else (0, 0, 0)
    return place_in(ctx.b.finish(origin), "Ship")


def build(names=None):
    """Собирает части и точки. Возвращает {имя: объект}."""
    parts = {}
    for name in names or layout.PARTS:
        parts[name] = build_part(name)
        if name in layout.ROOMS:
            _points(name)
    _cameras()
    return parts


def _points(name):
    room = layout.ROOMS[name]
    points = {"Entry": room["entry"]}
    if "trader" in room:
        points["Trader"] = room["trader"]
    for key, label in (("pots", "Pot"), ("goods", "Good")):
        for i, point in enumerate(room.get(key, ()), 1):
            points[f"{label}_{i}"] = point
    for label, point in points.items():
        empty = bpy.data.objects.new(f"{label}_{name}" if label in ("Entry", "Trader") else label, None)
        empty.empty_display_size, empty.location = 0.25, layout.world(name, point)
        bpy.context.scene.collection.objects.link(empty)
        place_in(empty, "Points")


def _cameras():
    for name in layout.ROOMS:
        add_camera("Cam_" + name, **layout.camera(name))
    # Корабль по ширине с запасом.
    lo, hi = layout.SHIP_MIN, layout.SHIP_MAX
    x, z = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    fov = 17.0
    distance = (hi[0] - lo[0]) / 2 * 1.04 / math.tan(math.radians(fov / 2))
    bpy.context.scene.camera = add_camera("Cam_cutaway", (x, -distance - 2, z + 2), (x, 0, z), fov)
    add_camera("Cam_side", (x - 14, distance + 2, z + 3), (x, 0, z), fov)


def add_lights(names=None):
    """Свет только для рендера: в игру не экспортируется."""
    for name in names or layout.ROOMS:
        if name not in layout.ROOMS:
            continue
        room = layout.ROOMS[name]
        (x, y, z), (w, _, h) = room["origin"], room["size"]
        tint = LIGHT_TINT[room["theme"]]
        light("L_top_" + name, "AREA", (x, -0.9, z + h - 0.34), (x, -0.2, z), 20 * w, tint, shape="RECTANGLE", size=w * 0.8, size_y=1.2)
        light("L_back_" + name, "AREA", (x, 0.7, z + h - 0.34), (x, 1.1, z), 14 * w, tint, shape="RECTANGLE", size=w * 0.8, size_y=0.8)
        light("L_front_" + name, "AREA", (x, -4.2, z + h * 0.8), (x, 1.0, z + h * 0.45), 22 * w, tint, shape="RECTANGLE", size=w * 0.8, size_y=h * 0.5)
    light("Key", "SUN", (-20, -40, 45), (0, 0, 10), 1.5, (0.86, 0.90, 1.0), angle=0.15)
    light("KeyBack", "SUN", (16, 40, 45), (0, 0, 10), 1.9, (0.86, 0.90, 1.0), angle=0.15)
    light("RimCyan", "AREA", (-24, 6, 14), (0, 0, 12), 9000, (0.15, 0.65, 1.0), size=14)
    light("RimPink", "AREA", (24, 6, 18), (0, 0, 14), 8000, (1.0, 0.18, 0.6), size=14)


def add_backdrop():
    """Туманность, звёзды и планета с кольцом, как в порту."""
    space_world()
    stars(lambda rnd: (rnd.uniform(-95, 95), rnd.choice((-300, 300)) + rnd.uniform(-8, 8), rnd.uniform(-90, 120)))
    planet("Planet", (32, 260, 57), 13, (0.50, 0.13, 0.52), (0.20, 0.10, 0.12), (-0.7, -0.6, 0.6))
    planet("Moon", (-38, 270, -11), 4.5, (0.22, 0.36, 0.50), (0.1, 0.2, 0.3), (-0.7, -0.6, 0.6))
    planet("PlanetBack", (44, -250, 50), 13, (0.50, 0.13, 0.52), (0.20, 0.10, 0.12), (0.7, 0.6, 0.6))
