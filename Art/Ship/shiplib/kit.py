"""Готовые предметы, общие для отсеков. Всё смотрит на зрителя, в сторону -Y."""
import math

from .shapes import rounded_rect

FLOOR = 0.14   # верх пола над началом координат отсека
BACK = 1.86    # передняя сторона задней стены
WALL = 0.12
CORNER = 0.38


def room(b, size, theme, glow, floor_glow=True):
    """Оболочка отсека: скруглённые стены, задняя стена с панелями, пол, свет под потолком."""
    w, _, h = size
    outer_x, outer_z = w / 2 - 0.004, h - 0.008
    shift = h / 2
    inner = [(x, z + shift) for x, z in rounded_rect(w - 2 * WALL, h - 2 * WALL, CORNER)]
    # Наружный контур с тем же числом точек: угол коробки повторяется на дуге.
    n = len(inner) // 4
    outer = []
    for q, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(n):
            t = i / (n - 1)
            cx, cz = sx * outer_x, shift + sz * outer_z / 2
            back_x = sx * (outer_x - CORNER - WALL)
            back_z = shift + sz * (outer_z / 2 - CORNER - WALL)
            # Половина дуги идёт по одной стороне коробки, половина по другой.
            first = (cx, back_z + (cz - back_z) * min(1, 2 * t))
            second = (cx + (back_x - cx) * max(0, 2 * t - 1), cz)
            a, c = (first, second) if q % 2 == 0 else ((back_x + (cx - back_x) * min(1, 2 * t), cz), (cx, cz + (back_z - cz) * max(0, 2 * t - 1)))
            outer.append(a if t <= 0.5 else c)
    rings = [[(x, y, z) for x, z in points] for points, y in ((outer, 1.98), (outer, -1.98), (inner, -1.98), (inner, 1.98))]
    b.loft(rings, [f"{theme}_wall", "steel", f"{theme}_wall"], cap="loop")
    b.box((0, (BACK + 1.98) / 2 + 0.005, h / 2), (w - 0.15, 1.98 - BACK - 0.01, h - 0.15), f"{theme}_back", r=0.02)
    b.box((0, -0.05, FLOOR / 2 + 0.01), (w - 2 * WALL - 0.36, 3.84, FLOOR - 0.02), f"{theme}_floor", r=0.02)
    # Плинтус и пояс на задней стене.
    b.box((0, BACK - 0.03, FLOOR + 0.12), (w - 0.5, 0.08, 0.2), f"{theme}_wall", r=0.03)
    # Швы пола.
    boards = max(3, round(w / 0.8))
    for i in range(1, boards):
        x = -w / 2 + 0.3 + (w - 0.6) * i / boards
        b.box((x, -0.05, FLOOR), (0.035, 3.7, 0.012), f"{theme}_wall", r=0)
    # Светильники под потолком.
    for x in ((-w / 4, w / 4) if w > 5 else (0,)):
        b.box((x, -0.7, h - WALL - 0.05), (w * 0.34, 0.34, 0.12), "steel", r=0.05)
        b.box((x, -0.7, h - WALL - 0.12), (w * 0.34 - 0.14, 0.2, 0.06), "warm_white", r=0.025)
    if floor_glow:
        b.tube([(-w / 2 + 0.42, BACK - 0.05, FLOOR + 0.26), (w / 2 - 0.42, BACK - 0.05, FLOOR + 0.26)], 0.025, glow, seg=6)


def entry(b, point, glow):
    """Круглая площадка, куда попадает игрок."""
    x, y, z = point
    b.cyl((x, y, z + 0.02), 0.42, 0.05, "steel", bevel=0.02, seg=24)
    b.ring((x, y, z + 0.045), 0.33, 0.025, glow, axis="Z", seg=24, tube_seg=6)


def crate(b, center, size, rot=0, color="wood_light"):
    """Ящик с рамкой; center: середина дна."""
    x, y, z = center
    s = size
    with b.at((x, y, z), rot=(0, 0, rot)):
        b.box((0, 0, s / 2), (s * 0.92, s * 0.92, s * 0.92), color, r=0.03)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.box((sx * s * 0.44, sy * s * 0.44, s / 2), (s * 0.14, s * 0.14, s), "wood", r=0.03)
        for sz in (0.07, 0.93):
            b.box((0, 0, s * sz), (s * 0.98, s * 0.98, s * 0.13), "wood", r=0.03)


def barrel(b, center, r=0.38, h=1.0, color="wood_light", band="steel", rot=(0, 0, 0)):
    with b.at(center, rot=rot):
        b.lathe((0, 0, 0), [(0, 0.03), (r * 0.76, 0.03), (r * 0.8, 0), (r * 0.94, h * 0.25), (r, h * 0.5), (r * 0.94, h * 0.75), (r * 0.8, h), (r * 0.76, h - 0.03), (0, h - 0.03)], color)
        for t, k in ((0.2, 0.925), (0.8, 0.925)):
            b.ring((0, 0, h * t), r * k, 0.035, band, axis="Z", seg=20, tube_seg=6)


def screen(b, center, w, h, face="screen", frame="steel", rot=(0, 0, 0), depth=0.14):
    """Экран в рамке; center: середина, сам экран на передней стороне."""
    with b.at(center, rot=rot):
        b.box((0, 0, 0), (w, depth, h), frame, r=0.05)
        b.box((0, -depth / 2 - 0.005, 0), (w - 0.14, 0.03, h - 0.14), face, r=0.012)


def pot(b, soil, r=0.5, h=0.68, color="clay"):
    """Горшок с землёй. soil: точка растения, верх земли."""
    x, y, z = soil
    b.lathe((x, y, z - h + 0.06), [(0, 0), (r * 0.62, 0), (r * 0.7, 0.05), (r * 0.92, h * 0.68), (r * 1.04, h * 0.7), (r * 1.08, h * 0.76),
            (r * 1.08, h * 0.95), (r * 1.02, h), (r * 0.9, h), (r * 0.86, h - 0.07)], [color] * 3 + ["clay_light"] * 6, seg=24)
    b.lathe((x, y, z - 0.08), [(0, 0), (r * 0.89, 0), (r * 0.89, 0.04), (r * 0.5, 0.08), (0, 0.08)], "soil", seg=20)


def skull(b, center, size, bone="bone", eyes="pink", socket="dark", depth=1.0, bones=None, bones_y=0.0):
    """Череп лицом к -Y. size: ширина. depth < 1 сплющивает его в барельеф."""
    s = size
    d = depth
    with b.at(center):
        if bones:
            for way in (-1, 1):
                ends = [(-way * 0.86 * s, 0.10 * s * d + bones_y, -0.62 * s), (way * 0.86 * s, 0.10 * s * d + bones_y, 0.42 * s)]
                b.tube(ends, 0.07 * s, bones, seg=8)
                for ex, ey, ez in ends:
                    for dx, dz in ((0.05, -0.08), (-0.05, 0.08)):
                        b.ball((ex + dx * s * way * 1.2, ey, ez + dz * s), 0.2 * s, bones, seg=10)
        b.ball((0, 0, 0.1 * s), (s, s * d, 0.88 * s), bone, seg=24)
        b.box((0, -0.10 * s * d, -0.32 * s), (0.56 * s, 0.62 * s * d, 0.36 * s), bone, r=0.1 * s * min(1, d * 1.5))
        for x in (-1, 1):
            b.ball((x * 0.21 * s, -0.40 * s * d, 0.06 * s), (0.3 * s, 0.26 * s * d, 0.31 * s), socket, seg=14)
            b.ball((x * 0.21 * s, -0.49 * s * d, 0.06 * s), (0.13 * s, 0.13 * s * d, 0.14 * s), eyes, seg=10)
        b.plate([(-0.07 * s, -0.17 * s), (0.07 * s, -0.17 * s), (0, -0.03 * s)], -0.50 * s * d, 0.12 * s * d, socket, r=0)
        for x in (-0.14, 0, 0.14):
            b.box((x * s, -0.41 * s * d, -0.42 * s), (0.035 * s, 0.05 * s * d, 0.17 * s), socket, r=0)


def bottle(b, center, r, h, color, cap="brass"):
    """Банка с крышкой; center: середина дна."""
    x, y, z = center
    b.lathe((x, y, z), [(0, 0), (r * 0.85, 0), (r, h * 0.12), (r, h * 0.62), (r * 0.6, h * 0.8), (r * 0.6, h * 0.86)], color, seg=12)
    b.cyl((x, y, z + h * 0.92), r * 0.7, h * 0.16, cap, bevel=0.012, seg=12)


def star_window(b, center, w, h, frame, stars=14, seed=1, r=None, mullions=0):
    """Окно в космос: скруглённая рама, тёмно-синее стекло и звёзды."""
    import random
    rnd = random.Random(seed)
    x, y, z = center
    r = min(w, h) * 0.45 if r is None else r
    outline = rounded_rect(w, h, r, 7)
    b.plate([(x + u, z + v) for u, v in outline], y - 0.03, 0.05, "space", r=0)
    for _ in range(stars):
        u, v = rnd.uniform(-0.42, 0.42) * w, rnd.uniform(-0.38, 0.38) * h
        s = rnd.choice((0.03, 0.045, 0.065))
        b.ball((x + u, y - 0.04, z + v), (s, 0.02, s), rnd.choice(("cool_white", "cool_white", "warm_white", "cyan")), seg=6)
    b.tube([(x + u, y - 0.05, z + v) for u, v in outline], 0.08, frame, closed=True)
    for i in range(mullions):
        u = w * ((i + 1) / (mullions + 1) - 0.5)
        b.box((x + u, y - 0.06, z), (0.1, 0.1, h), frame, r=0.03)


def arc(center, radius, start, end, n=12, y=0.0):
    """Точки дуги в плоскости XZ, углы в градусах."""
    return [(center[0] + radius * math.cos(math.radians(start + (end - start) * i / n)), y, center[1] + radius * math.sin(math.radians(start + (end - start) * i / n))) for i in range(n + 1)]
