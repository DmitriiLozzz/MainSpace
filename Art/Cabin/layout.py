"""Расположение кабины капитана. Единственное место, где заданы координаты.

Метры, градусы. X: вперёд, к окну. Y: влево. Z: вверх. Ноль: на полу посередине между креслом и штурвалом.
Здесь нет bpy: файл читают build.py, check.py и header.py, который пересчитывает всё в оси Unreal.
"""
import math

# --- Оболочка ---------------------------------------------------------------
HALF_WIDTH = 2.1       # внутренняя сторона боковых стен
HEIGHT = 3.5           # верх свода
BACK_X = -2.2          # внутренняя сторона задней стены
FRONT_X = 3.6          # передняя стена у пола
FRONT_SLOPE = 0.25     # насколько передняя стена уходит назад на метр высоты
WALL = 0.16
VAULT_RADIUS = 1.1     # скругление свода

# Проём окна в передней стене: полуширина, низ, верх, радиус верхних и нижних углов.
WINDOW = {"half": 1.72, "bottom": 1.12, "top": 3.22, "r_top": 0.85, "r_bottom": 0.4}

# --- Кресло капитана (часть оболочки): стоит позади глаз, спинкой к задней стене ---
# Глаза над передним краем сиденья. Спинка по X от -1.72 до -1.50, за ней до стены больше 0.4 м.
CHAIR = {"x": -1.25, "seat_z": 0.72, "back_x": (-1.72, -1.50), "back_top": 1.45}

# --- Предметы ---------------------------------------------------------------
WHEEL = {"axis": (0.66, 0.0, 0.74), "radius": 0.32, "reach": 0.42}   # reach: до конца ручек; ось вращения вдоль X

# center: середина предмета на полу. turn: на сколько предмет повёрнут от оси X лицом к середине кабины.
GARDEN = {"center": (2.30, 1.20), "turn": 20.0, "width": 1.12}
COMMS = {"center": (2.30, -1.20), "turn": -20.0, "width": 1.12}

# Горшки: сдвиг вправо вдоль стеллажа, вперёд к игроку, верх земли. Верхний ярус слева направо, затем нижний.
POT_RADIUS, POT_HEIGHT = 0.152, 0.27
POT_ROWS = ((-0.12, 1.80), (0.17, 1.10))   # (вперёд, верх земли) верхнего и нижнего яруса
POT_STEP = 0.375
PLANT_CLEARANCE = 0.60   # свободно над землёй каждого горшка


def local(place, right, front, z):
    """Точка предмета в осях кабины. right: вправо для зрителя, front: от предмета к зрителю."""
    a = math.radians(place["turn"])
    x, y = place["center"]
    return (x + right * math.sin(a) - front * math.cos(a), y - right * math.cos(a) - front * math.sin(a), z)


def pots():
    return [local(GARDEN, (i - 1) * POT_STEP, front, z) for front, z in POT_ROWS for i in range(3)]


# --- Камеры: fov_h для кадра 9:16 --------------------------------------------
REFERENCE_ASPECT = 9 / 16
MAX_FOV_H = 100.0      # на широком экране угол по горизонтали не растёт дальше
CAMERAS = {
    "seat": {"location": (-1.05, 0.0, 1.62), "target": (2.0, 0.0, 1.22), "fov_h": 64.0},
    "helm": {"location": (-0.50, 0.0, 1.25), "target": (0.66, 0.0, 0.74), "fov_h": 56.0},
    "garden": {"location": (0.18, 0.50, 1.80), "target": (2.05, 1.13, 1.28), "fov_h": 50.0},
    "comms": {"location": (0.18, -0.50, 1.80), "target": (2.05, -1.13, 1.28), "fov_h": 50.0},
}

# --- Коробки нажатия ---------------------------------------------------------
# center и half: вперёд, влево, вверх в осях коробки; yaw: поворот вокруг Z.


def _box(place, front, low, high, depth, width):
    x, y, z = local(place, 0.0, front, (low + high) / 2)
    return {"center": (x, y, z), "half": (depth / 2, width / 2, (high - low) / 2), "yaw": place["turn"]}


CLICK_BOXES = {
    "helm": {"center": WHEEL["axis"], "half": (0.10, WHEEL["reach"], WHEEL["reach"]), "yaw": 0.0},
    "garden": _box(GARDEN, 0.03, 0.86, 2.40, 0.60, GARDEN["width"]),
    "comms": _box(COMMS, 0.03, 0.86, 2.40, 0.60, COMMS["width"]),
}

PARTS = ("shell", "helm", "wheel", "garden", "comms")
CLICK_PARTS = {"helm": ("helm", "wheel"), "garden": ("garden",), "comms": ("comms",)}
ORIGINS = {"wheel": WHEEL["axis"]}   # у остальных частей начало координат в нуле кабины

LIMITS = {
    "total_triangles": 80000,
    "materials": 4,
    "camera_clearance": 0.15,
    # Наименьшая доля кадра с кресла, где предмет виден первым (только видимая часть).
    "seat_share": {"helm": 0.04, "garden": 0.06, "comms": 0.06},
    # Коробка предмета в кадре с кресла 9:16 целиком внутри; доля, попавшая в 16:9, не меньше.
    "wide_visible": {"seat": 0.85, "helm": 1.0, "garden": 1.0, "comms": 1.0},
}


# --- Формы и проекция, общие для сборки и проверки -----------------------------
def rounded(half, bottom, top, r_top, r_bottom, corner=8, side=6):
    """Скруглённый контур (y, z) против часовой стрелки; число точек не зависит от размеров."""
    arcs = (((half - r_top, top - r_top), r_top, 0), ((-half + r_top, top - r_top), r_top, 90),
            ((-half + r_bottom, bottom + r_bottom), r_bottom, 180), ((half - r_bottom, bottom + r_bottom), r_bottom, 270))
    corners = [[(cy + r * math.cos(math.radians(a + 90 * i / corner)), cz + r * math.sin(math.radians(a + 90 * i / corner))) for i in range(corner + 1)]
               for (cy, cz), r, a in arcs]
    points = []
    for k, arc in enumerate(corners):
        end, start = arc[-1], corners[(k + 1) % 4][0]
        points += arc + [tuple(a + (b - a) * i / side for a, b in zip(end, start)) for i in range(1, side)]
    return points


def profile(inset=0.0):
    """Сечение кабины на расстоянии inset внутрь от стен."""
    return rounded(HALF_WIDTH - inset, inset, HEIGHT - inset, VAULT_RADIUS - inset, max(0.05, 0.25 - inset))


def window(grow=0.0):
    w = WINDOW
    return rounded(w["half"] + grow, w["bottom"] - grow, w["top"] + grow, w["r_top"] + grow, w["r_bottom"] + grow)


def front_x(z):
    """Внутренняя сторона передней стены на высоте z."""
    return FRONT_X - FRONT_SLOPE * z


def fov_for(name, aspect):
    """Угол по горизонтали для экрана: высота кадра та же, что в 9:16, но не шире MAX_FOV_H."""
    half = math.tan(math.radians(CAMERAS[name]["fov_h"] / 2)) * max(1.0, aspect / REFERENCE_ASPECT)
    return min(MAX_FOV_H, 2 * math.degrees(math.atan(half)))


def project(name, point, aspect=REFERENCE_ASPECT):
    """Место точки в кадре: доля ширины слева, доля высоты снизу, расстояние вперёд."""
    cam = CAMERAS[name]
    f = [b - a for a, b in zip(cam["location"], cam["target"])]
    n = math.sqrt(sum(c * c for c in f))
    f = [c / n for c in f]
    n = math.hypot(f[0], f[1])
    right = (f[1] / n, -f[0] / n, 0.0)
    up = (right[1] * f[2], -right[0] * f[2], right[0] * f[1] - right[1] * f[0])
    d = [a - b for a, b in zip(point, cam["location"])]
    u, v, depth = (sum(a * b for a, b in zip(axis, d)) for axis in (right, up, f))
    half = math.tan(math.radians(fov_for(name, aspect) / 2))
    return 0.5 + u / depth / (2 * half), 0.5 + v / depth / (2 * half / aspect), depth


def box_corners(name):
    box = CLICK_BOXES[name]
    a = math.radians(box["yaw"])
    (cx, cy, cz), (hx, hy, hz) = box["center"], box["half"]
    return [(cx + i * hx * math.cos(a) - j * hy * math.sin(a), cy + i * hx * math.sin(a) + j * hy * math.cos(a), cz + k * hz)
            for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]


def box_rect(view, name, aspect=REFERENCE_ASPECT):
    """Прямоугольник коробки в кадре: (слева, снизу, справа, сверху)."""
    spots = [project(view, p, aspect) for p in box_corners(name)]
    return min(p[0] for p in spots), min(p[1] for p in spots), max(p[0] for p in spots), max(p[1] for p in spots)
