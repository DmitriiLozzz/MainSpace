"""Расположение отсеков корабля. Единственное место, где заданы координаты.

Метры. X: корма (-) -> нос (+). Z: вверх. Зритель смотрит со стороны -Y.
origin отсека: середина пола. Все точки внутри отсека местные, от origin.
Здесь нет bpy: файл можно читать из любого скрипта.
"""
import math

DEPTH = 4.0            # глубина отсеков по Y: от -2 до +2
CAMERA_FOV_H = 28.0    # горизонтальный угол камеры отсека, градусы
CAMERA_MARGIN = 1.10   # запас по ширине кадра

ROOMS = {
    "hold": {
        "title": "Торговый трюм", "theme": "amber",
        "origin": (-2.6, 0.0, 0.0), "size": (4.6, DEPTH, 3.6),
        "entry": (-1.75, -1.2, 0.14),
        # Места товаров: верх подставок на прилавке.
        "goods": [(-1.44, -0.75, 1.32), (-0.48, -0.75, 1.32), (0.48, -0.75, 1.32), (1.44, -0.75, 1.32)],
        "trader": (0.0, 0.35, 0.14),
    },
    "airlock": {
        "title": "Шлюз на арену", "theme": "red",
        "origin": (2.1, 0.0, 0.0), "size": (4.0, DEPTH, 3.6),
        "entry": (0.0, -1.2, 0.14),
    },
    "plantation": {
        "title": "Плантация", "theme": "green",
        "origin": (0.0, 0.0, 4.0), "size": (6.4, DEPTH, 4.2),
        "entry": (0.95, -1.55, 0.14),
        # Точка растения: верх земли в горшке. Сначала передний ряд, затем задний.
        "pots": [(-1.9, -0.65, 0.95), (0.0, -0.65, 0.95), (1.9, -0.65, 0.95),
                 (-1.9, 1.0, 2.15), (0.0, 1.0, 2.15), (1.9, 1.0, 2.15)],
    },
    "bridge": {
        "title": "Мостик", "theme": "blue",
        "origin": (0.0, 0.0, 8.6), "size": (6.4, DEPTH, 4.0),
        "entry": (-0.95, -1.3, 0.14),
    },
    "comms": {
        "title": "Рубка связи", "theme": "violet",
        "origin": (-2.5, 0.0, 13.0), "size": (4.6, DEPTH, 3.4),
        "entry": (0.3, -1.3, 0.14),
    },
    "herbarium": {
        "title": "Гербарий", "theme": "teal",
        "origin": (2.5, 0.0, 13.0), "size": (4.6, DEPTH, 3.4),
        "entry": (-0.5, -1.3, 0.14),
    },
}

HULL = "hull"
PARTS = [HULL, *ROOMS]

# Корпус вместе с мачтами и пламенем не выходит за эти границы (мировые координаты).
SHIP_MIN = (-9.6, -4.6, -3.7)
SHIP_MAX = (9.6, 4.6, 30.6)

LIMITS = {
    "room_triangles": 15000,
    "hull_triangles": 50000,
    "total_triangles": 150000,
    "materials": 8,
    "part_materials": 3,
    "bounds_tolerance": 0.01,
}


def bounds(name):
    """Границы части в мировых координатах: (min, max)."""
    if name == HULL:
        return SHIP_MIN, SHIP_MAX
    (x, y, z), (w, d, h) = ROOMS[name]["origin"], ROOMS[name]["size"]
    return (x - w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z + h)


def camera(name):
    """Камера отсека в мировых координатах: место, цель, горизонтальный угол."""
    (x, y, z), (w, d, h) = ROOMS[name]["origin"], ROOMS[name]["size"]
    distance = w / 2 * CAMERA_MARGIN / math.tan(math.radians(CAMERA_FOV_H / 2))
    return {"location": (x, y - d / 2 - distance, z + h * 0.62), "target": (x, y, z + h * 0.48), "fov_h": CAMERA_FOV_H}


def world(name, point):
    return tuple(a + b for a, b in zip(ROOMS[name]["origin"], point))


def as_dict():
    """Всё для игры: пишется в out/layout.json при экспорте."""
    rooms = {}
    for name, room in ROOMS.items():
        rooms[name] = {**room, "camera": camera(name), "entry_world": world(name, room["entry"])}
        for key in ("pots", "goods"):
            if key in room:
                rooms[name][key + "_world"] = [world(name, p) for p in room[key]]
    return {"units": "m", "axes": "X fore, Z up, viewer at -Y", "rooms": rooms, "ship": {"min": SHIP_MIN, "max": SHIP_MAX}}
