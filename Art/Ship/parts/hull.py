"""Корпус: обшивка внахлёст с вырезом под отсеки, корма, палуба, мачты, двигатели."""
import math

from mathutils import Vector

from shiplib import kit
from shiplib.shapes import Builder, rounded_rect

# уровень: (корма x, нос x, полуширина y)
LEVELS = [(-3.1, -2.4, 0.2, 0.5), (-2.5, -3.9, 2.6, 1.4), (-1.4, -5.0, 4.7, 2.4), (0.0, -5.5, 5.8, 2.8), (3.0, -5.8, 6.6, 3.05), (6.0, -6.0, 7.0, 3.1),
          (10.0, -6.3, 7.3, 3.15), (13.5, -6.7, 7.6, 3.2), (17.0, -7.2, 8.1, 3.3)]
KEEL = LEVELS[0][0]
DECK = 17.0
CUT_Y = -2.06       # плоскость разреза
CUT_MARGIN = 0.34   # насколько вырез шире отсека
N = 48


def level(z):
    """Размеры корпуса на уровне z, гладко между строками LEVELS."""
    z = max(LEVELS[0][0], min(z, 21.0))
    i = max(0, min(len(LEVELS) - 2, sum(z >= row[0] for row in LEVELS) - 1))
    p = [LEVELS[max(0, min(len(LEVELS) - 1, k))] for k in (i - 1, i, i + 1, i + 2)]
    t = (z - p[1][0]) / (p[2][0] - p[1][0])
    result = []
    for c in (1, 2, 3):
        step = p[2][0] - p[1][0]
        m1 = (p[2][c] - p[0][c]) / (p[2][0] - p[0][0]) * step
        m2 = (p[3][c] - p[1][c]) / (p[3][0] - p[1][0]) * step
        if t > 1:
            result.append(p[2][c] + (p[2][c] - p[1][c]) * (t - 1))
        else:
            result.append((2 * t**3 - 3 * t**2 + 1) * p[1][c] + (t**3 - 2 * t**2 + t) * m1 + (3 * t**2 - 2 * t**3) * p[2][c] + (t**3 - t**2) * m2)
    return result


def sheer(x, z):
    """Подъём палуб к носу и корме."""
    return (x / 7.5) ** 2 * (1.5 if x > 0 else 1.1) * max(0.0, (z - KEEL) / 20.1) ** 1.6


def outline(z, grow=0.0):
    """Контур корпуса на уровне z: тупая корма, острый нос."""
    stern, bow, half = level(z)
    points = []
    for i in range(N):
        a = 2 * math.pi * i / N
        c, s = math.cos(a), math.sin(a)
        x_power, y_power = (0.72, 0.92) if c > 0 else (0.42, 0.42)
        x = abs(c) ** x_power * (bow + grow if c > 0 else stern - grow)
        y = math.copysign(abs(s) ** y_power, s) * (half + grow)
        points.append((x, y, z + sheer(x, z)))
    return points


def side_y(x, z, grow=0.0):
    """Полуширина обшивки в точке (x, z), где z уже с учётом подъёма палуб."""
    zl = z
    for _ in range(6):
        zl = z - sheer(x, zl)
    ring = [p for p in outline(zl, grow) if p[1] >= 0]
    ring.sort()
    for a, b in zip(ring, ring[1:]):
        if a[0] <= x <= b[0] and b[0] > a[0]:
            return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
    return 0.0


def _shell(b):
    """Обшивка: каждая доска снизу чуть выступает над предыдущей."""
    rings, colors = [outline(KEEL, -0.3)], []
    edges = [KEEL, -2.4, -1.6, -0.8, 0.0]
    edges += [i * DECK / 18 for i in range(1, 19)]
    for i, (low, high) in enumerate(zip(edges, edges[1:])):
        rings += [outline(low, 0.09), outline(low + (high - low) * 0.88, 0.05), outline(high, 0.0)]
        color = "hull" if i % 2 else "hull_b"
        colors += ["hull_dark", color, "hull_dark"]
    b.loft(rings, colors)


def _belt(b, z, height, grow, color):
    """Пояс вокруг корпуса, повторяет изгиб палуб."""
    e = min(0.06, height / 3)
    b.loft([outline(z - height / 2, grow - e), outline(z - height / 2 + e, grow), outline(z + height / 2 - e, grow), outline(z + height / 2, grow - e),
            outline(z + height / 2, -0.4), outline(z - height / 2, -0.4)], color, cap="loop")


def _knife(ctx, g=0.003):
    k = Builder("Knife")
    for name in ctx.layout.ROOMS:
        (x0, _, z0), (x1, _, z1) = ctx.layout.bounds(name)
        k.box(((x0 + x1) / 2, -3 + 2.5 + g / 2, (z0 + z1) / 2), (x1 - x0 + 2 * g, 5 + g, z1 - z0 + 2 * g), "cut", r=0)
    return k


def _recess(ctx, cut_y=CUT_Y):
    """Общая ниша, снимающая переднюю обшивку вокруг отсеков."""
    knives = []
    for name in ctx.layout.ROOMS:
        k = Builder("Recess")
        (x0, _, z0), (x1, _, z1) = ctx.layout.bounds(name)
        m = CUT_MARGIN
        shape = [((x0 + x1) / 2 + x, (z0 + z1) / 2 + z) for x, z in rounded_rect(x1 - x0 + 2 * m, z1 - z0 + 2 * m, 0.5)]
        k.plate(shape, -8, 8 + cut_y, "cut", r=0)
        knives.append(k)
    return knives


def _carve(b, ctx, deeper=0.0):
    """Вырезает нишу и отсеки. deeper прячет срез поясов внутрь корпуса, чтобы плоскости не совпали."""
    for knife in _recess(ctx, CUT_Y + deeper):
        b.cut(knife)
    return b.cut(_knife(ctx, 0.003 + deeper))


def _hull_point(x, z, side, out=0.0):
    """Точка на обшивке и поворот вокруг Z, чтобы предмет смотрел наружу. side: -1 к зрителю."""
    y, d = side_y(x, z, 0.07), 0.15
    slope = (side_y(x + d, z, 0.07) - side_y(x - d, z, 0.07)) / (2 * d)
    turn = math.degrees(math.atan(slope))
    if side < 0:
        return (x, -y - out, z), (0, 0, -turn)
    return (x, y + out, z), (0, 0, 180 + turn)


def _porthole(b, x, z, side, r=0.42, glow="amber", rim="brass"):
    place, rot = _hull_point(x, z, side)
    with b.at(place, rot):
        b.cyl((0, 0.0, 0), r * 0.9, 0.16, glow, axis="Y", seg=20, bevel=0.02)
        b.ring((0, -0.07, 0), r * 0.95, 0.08, rim, seg=20, tube_seg=6)
        b.box((0, -0.10, 0), (r * 1.7, 0.05, 0.06), rim, r=0.015)
        b.box((0, -0.10, 0), (0.06, 0.05, r * 1.7), rim, r=0.015)


def _window(b, x, z, w, h, glow, side=1, bars=1, rim="steel"):
    place, rot = _hull_point(x, z, side)
    with b.at(place, rot):
        shape = rounded_rect(w, h, min(w, h) * 0.42, 6)
        b.plate(shape, -0.07, 0.3, glow, r=0)
        b.tube([(u, -0.07, v) for u, v in shape], 0.09, rim, closed=True, seg=6)
        for i in range(bars):
            b.box((w * ((i + 1) / (bars + 1) - 0.5), -0.09, 0), (0.08, 0.08, h), rim, r=0.02)


def _cannon(b, x, z, side, s=1.0):
    """Плазменная пушка в порту."""
    place, rot = _hull_point(x, z, side)
    with b.at(place, rot, s):
        b.box((0, 0.0, 0), (1.35, 0.3, 1.2), "steel", r=0.14)
        b.box((0, -0.10, 0), (1.05, 0.18, 0.9), "dark", r=0.12)
        b.lathe((0, 0.05, 0), [(0, 0), (0.36, 0), (0.36, 0.3), (0.42, 0.33), (0.42, 0.45), (0.31, 0.5), (0.27, 1.0), (0.38, 1.06), (0.38, 1.24), (0.32, 1.3), (0.23, 1.3), (0.2, 1.15), (0, 1.15)],
                ["light_metal"] * 2 + ["brass"] * 3 + ["light_metal"] * 2 + ["brass"] * 3 + ["dark", "cyan"], axis="Y", rot=(180, 0, 0), seg=16)


def _mast(b, x, y, z0, z1, r):
    b.lathe((x, y, 0), [(0, z0), (r * 1.7, z0), (r * 1.7, z0 + 0.3), (r * 1.1, z0 + 0.5), (r * 0.65, z1), (0, z1)], ["brass", "brass", "brass", "steel", "steel"], seg=16)


def _sail(b, x, z, top, bottom, h, belly, turn, y, mast_y=0.0):
    """Квадратный парус на рее, развёрнутый к зрителю. Возвращает функцию поверхности (u, v) -> точка, u и v от -1 до 1."""
    a = math.radians(turn)

    def point(u, v):
        half = (bottom + (top - bottom) * (v + 1) / 2) / 2
        lift = -0.28 * (1 - v) / 2 * math.cos(math.pi * u / 2) * -1.0   # нижний край дугой
        out = -belly * (1 - abs(u) ** 2.2) * math.cos(math.pi / 2 * v * 0.92)
        px, py = u * half, out
        return (x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a), z + v * h / 2 + lift * 1.6)

    cols, rows = 15, 10
    grid = [[point(-1 + 2 * j / cols, 1 - 2 * i / rows) for j in range(cols + 1)] for i in range(rows + 1)]
    b.sheet(grid, 0.07, lambda i, j: "sail_light" if (j // 3) % 2 else "sail")
    # Кант и рея.
    b.tube([grid[-1][j] for j in range(cols + 1)], 0.05, "pink", seg=6)
    for sign in (1,):
        ends = [point(-1.12, 1), point(1.12, 1)]
        ends = [(p[0], p[1], z + h / 2 + 0.06) for p in ends]
        b.tube(ends, 0.13, "brass", seg=10, balls=True)
        middle = [(ends[0][k] + ends[1][k]) / 2 for k in range(3)]
        b.tube([(middle[0], middle[1], middle[2]), (x, mast_y, middle[2])], 0.12, "steel", seg=8)
        for j in range(0, cols + 1, 3):
            p = grid[0][j]
            b.ring((p[0], p[1], z + h / 2 + 0.06), 0.15, 0.045, "rope", axis="X", seg=8, tube_seg=5, rot=(0, 0, turn))
    return point


def _emblem(b, point, size, turn, v=0.0):
    """Неоновый череп с костями на передней стороне паруса."""
    x, y, z = point(0, v)
    with b.at((x, y - 0.22, z), (0, 0, turn)):
        kit.skull(b, (0, 0, 0), size, bone="pink", eyes="dark", depth=0.13, bones="cyan", bones_y=0.03)


def _sign(b, x, z, size):
    """Неоновая вывеска на закрытом борту, как в порту."""
    place, rot = _hull_point(x, z, 1)
    with b.at(place, rot):
        b.plate(rounded_rect(size * 2.2, size * 1.9, 0.3), -0.12, 0.45, "metal", r=0.05)
        b.tube([(u, -0.13, v) for u, v in rounded_rect(size * 2.1, size * 1.8, 0.26, 4)], 0.04, "cyan", closed=True, seg=6)
        kit.skull(b, (0, -0.22, 0.08), size, bone="pink", eyes="dark", depth=0.2, bones="cyan")


def _engine(b, x, y, z, r, flame):
    with b.at((x, y, z)):
        b.lathe((0, 0, 0), [(0, -0.3), (r * 0.7, -0.3), (r * 0.98, -0.15), (r, 0.5), (r * 0.86, 0.75), (r * 0.8, 0.95), (r * 1.08, 1.5), (r * 1.08, 1.66), (r * 0.92, 1.66), (r * 0.6, 1.2), (0, 1.2)],
                ["light_metal"] * 3 + ["brass"] * 2 + ["steel"] * 3 + ["dark", "flame"], axis="X", rot=(0, 180, 0), seg=22)
        b.ring((-0.12, 0, 0), r * 1.0, 0.07, "cyan", axis="X", seg=22, tube_seg=5)
        b.lathe((0, 0, 0), [(0, 1.25), (r * 0.70, 1.3), (r * 0.82, 1.75), (r * 0.74, 1.66 + flame * 0.3), (r * 0.5, 1.66 + flame * 0.55), (r * 0.2, 1.66 + flame * 0.82), (0, 1.66 + flame)], ["flame", "flame", "flame", "amber", "amber", "red_glow"], axis="X", rot=(0, 180, 0), seg=20)
        for a in range(0, 360, 60):
            b.box((-0.2, r * 1.02 * math.cos(math.radians(a)), r * 1.02 * math.sin(math.radians(a))), (0.8, 0.14, 0.14), "steel", r=0.04, rot=(a, 0, 0))


def _stern_castle(b):
    """Надстройка на корме с большими окнами и фонарём."""
    x, z0, z1 = -5.35, DECK - 0.1, 20.2
    rings, colors = [], []
    for z, w, d, c in ((z0, 3.3, 5.0, "hull"), (18.4, 3.5, 5.3, "hull_b"),
                       (z1 - 0.1, 3.75, 5.6, "hull_b"), (z1 - 0.05, 4.1, 5.95, "brass"), (z1 + 0.22, 4.1, 5.95, "brass"), (z1 + 0.28, 3.9, 5.7, "hull_dark")):
        rings.append([(x + u - (z - z0) * 0.09, v, z) for u, v in rounded_rect(w, d, 0.6, 5)])
        colors.append(c)
    b.loft(rings, colors[1:])
    for side in (-1, 1):
        for i in (-1, 0, 1):
            with b.at((x - 0.22 + i * 1.02, side * 2.74, 19.25), (0, 0, 0 if side < 0 else 180)):
                shape = rounded_rect(0.72, 1.0, 0.33, 4)
                b.plate(shape, -0.05, 0.25, "amber", r=0)
                b.tube([(u, -0.05, v) for u, v in shape], 0.06, "brass", closed=True, seg=6)
                b.box((0, -0.07, 0), (0.05, 0.05, 0.95), "brass", r=0.01)
    # Поручни.
    top = z1 + 0.28
    rail = [(x - 0.28 + u, v, top + 0.62) for u, v in rounded_rect(3.7, 5.5, 0.6, 5)]
    b.tube(rail, 0.07, "brass", closed=True, seg=6)
    for i in range(0, len(rail), 2):
        px, py, pz = rail[i]
        b.cyl((px, py, top + 0.28), 0.05, 0.62, "steel", seg=8, bevel=0.01)
    for t in (-0.6, 0.0, 0.6):
        for sy in (-2.75, 2.75):
            b.cyl((x - 0.28 + t * 1.6, sy, top + 0.28), 0.05, 0.62, "steel", seg=8, bevel=0.01)
    # Кормовой фонарь.
    b.tube([(-7.2, 0, 20.6), (-7.75, 0, 20.9), (-7.95, 0, 21.4)], 0.08, "brass")
    b.lathe((-7.95, 0, 21.35), [(0, 0), (0.3, 0), (0.34, 0.1), (0.24, 0.12)], "brass", seg=12)
    b.ball((-7.95, 0, 21.78), (0.52, 0.52, 0.66), "amber", seg=14)
    b.lathe((-7.95, 0, 22.0), [(0.3, 0), (0.33, 0.06), (0.12, 0.3), (0, 0.44)], "brass", seg=12)


def _dish(b, x, y, z):
    """Тарелка связи над рубкой."""
    b.cyl((x, y, z + 0.4), 0.12, 0.9, "steel", seg=12)
    with b.at((x, y, z + 1.0), (-38, 0, 18)):
        b.lathe((0, 0, 0), [(0, 0.0), (0.45, 0.08), (0.85, 0.32), (0.95, 0.46), (0.88, 0.46), (0.45, 0.16), (0, 0.08)], ["steel", "steel", "brass", "brass", "grey", "grey"], axis="Y", rot=(180, 0, 0), seg=24)
        b.tube([(0, 0, 0), (0, -0.75, 0)], 0.04, "steel", seg=6)
        b.ball((0, -0.8, 0), 0.22, "violet_glow", seg=10)


def _deck(b):
    # Настил и борт.
    b.loft([outline(DECK - 0.02, -0.28), outline(DECK + 0.05, -0.3)], "wood")
    rim = DECK + 0.85
    b.loft([outline(DECK - 0.35, 0.08), outline(rim - 0.05, 0.0), outline(rim, -0.05), outline(rim, -0.2), outline(rim - 0.05, -0.26), outline(DECK - 0.1, -0.3)], ["hull_b", "brass", "brass", "brass", "hull_dark"], cap="loop")
    for x in (3.4, 5.0, 6.5):
        for side in (-1, 1):
            place, rot = _hull_point(x, DECK + 0.45 + sheer(x, DECK), side)
            with b.at(place, rot):
                b.box((0, 0.02, 0), (0.7, 0.16, 0.34), "dark", r=0.07)
                b.box((0, -0.06, 0), (0.5, 0.06, 0.16), "cyan", r=0.025)
    b.cyl((-1.9, -1.2, DECK + 0.45), 0.4, 0.8, "wood_light", seg=16)
    kit.crate(b, (3.0, -1.4, DECK + 0.1), 0.95, 14)


def _bow(b):
    """Форштевень, бушприт и череп-фигура."""
    stem = [(level(z)[0] - 0.05, 0, z + sheer(level(z)[0], z)) for z in (0.4, -0.6, -1.4, -2.0, -2.5, -2.9)]
    stem.append((-1.6, 0, KEEL - 0.1))
    for i in range(21):
        z = KEEL + 0.1 + (DECK + 0.8 - KEEL) * (i / 20) ** 1.3
        x = level(z)[1]
        stem.append((x + 0.12, 0, z + sheer(x, z)))
    b.tube(stem, 0.3, "brass", seg=8, balls=True)
    b.tube([(6.3, 0, 18.5), (9.0, 0, 21.0)], 0.2, "brass", seg=12, balls=True)
    b.ring((7.7, 0, 19.8), 0.24, 0.07, "steel", axis="X", rot=(0, -43, 0), seg=16)
    with b.at((8.3, -0.3, 17.75), (0, 0, 38)):
        kit.skull(b, (0, 0, 0), 1.9, eyes="pink", depth=0.95)
        b.lathe((0, 0.7, 0), [(0, 0), (0.75, 0), (0.75, 0.55), (0, 0.55)], "brass", axis="Y", seg=20)


def _anchor(b, x, z):
    place, rot = _hull_point(x, z, -1, 0.16)
    with b.at(place, rot):
        b.tube([(0, 0, 0.85), (0, 0, -0.75)], 0.09, "steel", seg=10)
        b.tube(kit.arc((0, 0.05), 0.8, 205, 335, 9), 0.1, "steel", seg=8)
        for way in (-1, 1):
            b.box((way * 0.74, 0, -0.2), (0.32, 0.12, 0.32), "steel", r=0.05, rot=(0, 45, 0))
        b.tube([(-0.38, 0, 0.6), (0.38, 0, 0.6)], 0.07, "brass", seg=8, balls=True)
        b.ring((0, 0, 0.98), 0.17, 0.05, "brass", seg=16)


def build(ctx):
    b, rooms = ctx.b, ctx.layout.ROOMS
    _shell(b)
    _carve(b, ctx)
    for z, height, grow, color in ((-0.7, 0.3, 0.2, "steel"), (3.8, 0.3, 0.17, "brass"), (8.4, 0.3, 0.17, "brass"), (12.8, 0.3, 0.17, "brass"), (16.75, 0.34, 0.2, "brass")):
        belts = Builder("Belts")
        _belt(belts, z, height, grow, color)
        _carve(belts, ctx, 0.05)
        b.join(belts)
        belts.bm.free()
    # Неоновые линии по всему борту.
    for z, color in ((12.52, "pink"), (-1.0, "cyan")):
        neon = Builder("Neon")
        _belt(neon, z, 0.1, 0.16, color)
        _carve(neon, ctx, 0.05)
        b.join(neon)
        neon.bm.free()
    glow = {"amber": "amber", "red": "red_glow", "green": "green_glow", "blue": "cyan", "violet": "violet_glow", "teal": "teal_glow"}
    for name, room in rooms.items():
        # Неоновая рамка вокруг отсека.
        (x0, _, z0), (x1, _, z1) = ctx.layout.bounds(name)
        shape = rounded_rect(x1 - x0 + 0.2, z1 - z0 + 0.2, 0.3)
        b.tube([((x0 + x1) / 2 + u, CUT_Y - 0.03, (z0 + z1) / 2 + v) for u, v in shape], 0.06, glow[room["theme"]], closed=True)
    # Окна отсеков на закрытом борту: форма и цвет у каждого свои.
    _window(b, -3.2, 1.9, 1.3, 1.1, "amber", bars=2, rim="brass")
    _window(b, -1.4, 1.9, 1.3, 1.1, "amber", bars=2, rim="brass")
    _porthole(b, 2.1, 1.9, 1, 1.0, "red_glow", "steel")
    for x in (-2.0, 0.0, 2.0):
        _window(b, x, 6.2, 1.5, 2.1, "green_glow", bars=1, rim="steel")
    _window(b, 0.0, 10.8, 5.4, 1.7, "cyan", bars=4, rim="steel")
    for x in (-3.6, -2.5, -1.4):
        _porthole(b, x, 14.8, 1, 0.45, "violet_glow", "steel")
    for x in (1.5, 3.3):
        _window(b, x, 14.8, 1.2, 1.4, "teal_glow", bars=1, rim="brass")
    for side in (-1, 1):
        for x, z in ((-4.75, 6.1), (4.7, 6.1), (-4.85, 10.7)):
            _cannon(b, x, z, side)
        _porthole(b, 5.9, 14.6, side)
        _porthole(b, -5.75, 14.6, side, 0.36)
    _sign(b, 4.85, 10.7, 0.95)
    _anchor(b, 4.75, 10.7)
    _deck(b)
    _bow(b)
    _stern_castle(b)
    _dish(b, -4.2, -1.6, 20.45)
    _engine(b, -5.35, 0, 2.3, 1.5, 2.3)
    for y in (-1.5, 1.5):
        _engine(b, -5.75, y, 6.0, 0.8, 1.5)
    # Мачты и паруса.
    turn = 14
    _mast(b, 1.2, 0, DECK, 30.0, 0.26)
    _mast(b, -5.6, 0.3, 20.3, 27.2, 0.2)
    big = _sail(b, 1.2, 22.4, 6.2, 7.0, 5.6, 0.75, turn, -0.45)
    _emblem(b, big, 2.3, turn, 0.05)
    _sail(b, 1.2, 27.3, 4.2, 5.4, 2.9, 0.5, turn, -0.4)
    _sail(b, -5.6, 24.3, 2.9, 3.6, 3.4, 0.45, turn, -0.1, 0.3)
    b.cyl((1.2, 0, 29.35), 0.5, 0.45, "wood", top=0.62, seg=16)
    b.plate([(1.2, 30.4), (-0.3, 30.15), (0.05, 29.98), (-0.3, 29.75), (1.2, 29.8)], -0.02, 0.05, "pink", r=0)
    # Косой парус к бушприту.
    grid, head = [], Vector((4.35, 0, 25.75))
    for i in range(9):
        t = i / 8
        a, c = head.lerp(Vector((5.15, 0, 19.9)), t), head.lerp(Vector((8.75, 0, 21.0)), t)
        grid.append([a.lerp(c, j / 8) + Vector((0, -0.5 * math.sin(math.pi * j / 8) * t, 0)) for j in range(9)])
    grid[0] = [p + Vector((0.05 * j / 8, 0, 0)) for j, p in enumerate(grid[0])]
    b.sheet(grid, 0.06, lambda i, j: "sail_light" if (i // 2) % 2 else "sail")
    b.tube([(1.3, 0.1, 29.2), (8.9, 0, 21.0)], 0.04, "rope", seg=6)
    for side in (-1, 1):
        for way, x in ((-1, -2.9), (1, 5.0)):
            end = (1.2 + way * 3.45 * math.cos(math.radians(turn)), -0.45 + way * 3.45 * math.sin(math.radians(turn)), 25.2)
            b.tube([end, (x, side * 3.05, DECK + 0.85 + sheer(x, DECK))], 0.035, "rope", seg=5)
        b.tube([(-5.6, 0.3, 27.0), (-4.0, side * 2.7, 21.1)], 0.03, "rope", seg=5)
    b.tube([(-5.6, 0.3, 27.0), (1.2, 0, 29.2)], 0.03, "rope", seg=5)
