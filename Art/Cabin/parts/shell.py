"""Оболочка кабины: свод, пол, рама окна, пульт под окном, кресло капитана, фонари и мелочи."""
import math

from shiplib import kit

INWARD = (0, 0, -90)   # местный -Y смотрит к игроку, местный +X вправо от игрока


def _vault(b, lay):
    """Стены, свод и передняя стена с проёмом: одно замкнутое тело с толщиной."""
    inner, outer = lay.profile(), lay.profile(-lay.WALL)
    hole = lay.window()
    # Доски по сечению: внизу дерево, выше крашеные.
    names = []
    for i, (_, z) in enumerate(inner):
        middle = (z + inner[(i + 1) % len(inner)][1]) / 2
        names.append(("cab_wood" if i % 2 else "cab_wood_b") if middle < 1.0 else ("cab_wall" if i % 2 else "cab_wall_b"))
    flat = lambda ring, x: [(x, y, z) for y, z in ring]
    tilted = lambda ring, shift=0.0: [(lay.front_x(z) + shift, y, z) for y, z in ring]
    wall = lay.WALL
    b.loft([flat(inner, lay.BACK_X), tilted(inner), tilted(hole), tilted(hole, wall), tilted(outer, wall), flat(outer, lay.BACK_X - wall)],
           lambda k, i: names[i] if k == 0 else "cab_wall" if k == 1 else "cab_brass" if k == 2 else "hull")


def _rib(b, lay, x, width=0.17, depth=0.13):
    """Шпангоут: деревянная дуга от пола до пола."""
    start = [lay.profile(0.0), lay.profile(depth)]
    order = [i % len(start[0]) for i in range(-6, 9 + 5 + 9 + 6)]
    rings = []
    for i in order:
        (yo, zo), (yi, zi) = start[0][i], start[1][i]
        out = 1.15
        yo, zo = yi + (yo - yi) * out, zi + (zo - zi) * out
        e = 0.03
        rings.append([(x - width / 2, yo, zo), (x + width / 2, yo, zo), (x + width / 2, yi + (yo - yi) * e / depth, zi + (zo - zi) * e / depth), (x + width / 2 - e, yi, zi),
                      (x - width / 2 + e, yi, zi), (x - width / 2, yi + (yo - yi) * e / depth, zi + (zo - zi) * e / depth)])
    b.loft(rings, "cab_beam")


def _floor(b, lay):
    boards, width = 14, 2 * lay.HALF_WIDTH / 14
    for i in range(boards):
        y = -lay.HALF_WIDTH + width * (i + 0.5)
        b.box(((lay.BACK_X + lay.FRONT_X) / 2, y, -0.03), (lay.FRONT_X - lay.BACK_X + 0.04, width - 0.008, 0.06), "cab_floor" if i % 2 else "cab_floor_b", r=0.008)


def _rug(b, x, y):
    """Ковёр с розой ветров."""
    with b.at((x, y, 0.0), (0, 0, -90)):
        b.cyl((0, 0, 0.012), 0.86, 0.024, "cab_gold", seg=72, bevel=0.008)
        b.cyl((0, 0, 0.018), 0.80, 0.028, "cab_red", seg=72, bevel=0.008)
        b.ring((0, 0, 0.032), 0.70, 0.012, "cab_gold", axis="Z", seg=72, tube_seg=4)
        for i in range(16):   # лучи: длинные по сторонам света
            length, half = ((0.62, 0.075), (0.36, 0.035), (0.50, 0.055), (0.36, 0.035))[i % 4]
            with b.at((0, 0, 0.0335), (90, 0, 22.5 * i)):
                for side, color in ((-1, "cab_gold"), (1, "cream")):
                    b.plate([(0, 0.0), (side * half, 0.16), (0, length)], -0.001 * (4 - i % 4), 0.004, color, r=0)


def _window_frame(b, lay):
    """Толстая латунная рама, неон и переплёт."""
    at = lambda ring, shift: [(lay.front_x(z) - shift, y, z) for y, z in ring]
    b.tube(at(lay.window(0.03), 0.02), 0.085, "cab_brass", closed=True, seg=8)
    b.tube(at(lay.window(-0.045), 0.055), 0.022, "cyan", closed=True, seg=6)
    w = lay.WINDOW
    for y in (-0.98, 0.98):
        points = [(lay.front_x(z) + 0.05, y * (1 - 0.06 * k), z) for k, z in enumerate((w["bottom"] - 0.02, (w["bottom"] + w["top"]) / 2, w["top"] + 0.02))]
        b.tube(points, 0.04, "cab_brass", seg=8)


def _console(b, lay):
    """Пульт под окном: циферблаты, кнопки, полоса света."""
    with b.at((3.08, 0, 0), INWARD):
        b.box((0, 0.08, 0.42), (1.36, 0.50, 0.84), "cab_wood", r=0.05)
        b.box((0, -0.17, 0.44), (1.14, 0.05, 0.54), "cab_wall", r=0.03)
        b.tube([(-0.5, -0.205, 0.66), (0.5, -0.205, 0.66)], 0.018, "cyan", seg=6)
        for x in (-0.36, 0, 0.36):
            b.ring((x, -0.2, 0.42), 0.12, 0.016, "cab_gold", seg=18, tube_seg=5)
            b.cyl((x, -0.195, 0.42), 0.115, 0.02, "screen", axis="Y", seg=18, bevel=0.005)
        with b.at((0, 0.02, 0.92), (34, 0, 0)):
            b.box((0, 0, 0), (1.44, 0.46, 0.09), "steel", r=0.04)
            for x, color, turn in ((-0.46, "amber", 40), (0.46, "pink", -50)):
                b.cyl((x, 0, 0.05), 0.15, 0.05, "cab_gold", seg=24, bevel=0.015)
                b.cyl((x, 0, 0.07), 0.125, 0.03, "cream", seg=24, bevel=0.005)
                b.box((x, 0, 0.09), (0.02, 0.19, 0.014), "red", r=0, rot=(0, 0, turn))
                b.ball((x, 0, 0.09), 0.04, color, seg=8)
            for i in range(4):
                for j in range(2):
                    b.box((-0.21 + 0.14 * i, -0.08 + 0.16 * j, 0.055), (0.095, 0.095, 0.04), ("amber", "cyan", "pink", "green_glow", "red_glow")[(i * 2 + j * 3) % 5], r=0.015)


def _chair(b, lay):
    """Кресло на помосте. Спинка кончается раньше задней стены."""
    c = lay.CHAIR
    x, seat = c["x"], c["seat_z"]
    x0, x1 = c["back_x"]
    b.box((x, 0, 0.09), (1.15, 1.3, 0.2), "cab_wood_b", r=0.03)
    b.lathe((x, 0, 0.18), [(0, 0), (0.28, 0), (0.28, 0.06), (0.08, 0.12), (0.08, seat - 0.32), (0, seat - 0.32)], "cab_brass", seg=18)
    b.box((x, 0, seat - 0.08), (0.62, 0.66, 0.18), "cab_red", r=0.07)
    b.box(((x0 + x1) / 2 + 0.02, 0, (seat + c["back_top"]) / 2 - 0.05), (0.15, 0.66, c["back_top"] - seat + 0.06), "cab_red", r=0.06)
    b.tube([((x0 + x1) / 2, s * 0.35, z) for s, z in ((-1, seat - 0.1), (-1, c["back_top"] - 0.08))] + [((x0 + x1) / 2, 0, c["back_top"] + 0.02)]
           + [((x0 + x1) / 2, 0.35, z) for z in (c["back_top"] - 0.08, seat - 0.1)], 0.045, "cab_gold", seg=8, balls=True)
    for s in (-1, 1):
        b.box((x - 0.03, s * 0.37, seat + 0.2), (0.62, 0.11, 0.09), "cab_gold", r=0.035)
        b.cyl((x + 0.2, s * 0.37, seat + 0.06), 0.035, 0.26, "cab_gold", seg=8)


def _lantern(b, x, y, top, z, color="flame"):
    """Фонарь на цепи. z: середина стекла."""
    b.tube([(x, y, top), (x, y, z + 0.2)], 0.012, "cab_gold", seg=6)
    b.cyl((x, y, z + 0.17), 0.09, 0.10, "cab_brass", top=0.03, seg=12, bevel=0.012)
    b.cyl((x, y, z), 0.078, 0.25, color, seg=12, bevel=0.03)
    b.cyl((x, y, z - 0.14), 0.1, 0.05, "cab_brass", seg=12, bevel=0.012)
    for a in range(45, 360, 90):
        dx, dy = 0.088 * math.cos(math.radians(a)), 0.088 * math.sin(math.radians(a))
        b.tube([(x + dx, y + dy, z - 0.13), (x + dx, y + dy, z + 0.14)], 0.011, "cab_brass", seg=5)


def _bunting(b, lay, x, z, drop):
    """Гирлянда флажков от стены до стены."""
    n = 26
    half = max(y for y, zz in lay.profile() if zz >= z) + 0.03
    rope = [(x, half * (2 * i / n - 1), z - drop * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]
    b.tube(rope, 0.012, "rope", seg=5, balls=True)
    for y in (-half + 0.05, half - 0.05):
        b.ball((x, y, z - 0.01), 0.09, "cab_gold", seg=10)
    with b.at((x, 0, 0), INWARD):
        for k, i in enumerate(range(2, n, 2)):
            px, pz = -rope[i][1], rope[i][2]
            b.plate([(px - 0.10, pz + 0.004), (px, pz - 0.21), (px + 0.10, pz + 0.004)], -0.008, 0.016, ("cab_red", "yellow", "teal", "magenta", "blue")[k % 5], r=0)


def _chest(b, x, y, turn):
    """Приоткрытый сундук с монетами."""
    with b.at((x, y, 0), (0, 0, turn)):
        w, d, h = 0.46, 0.32, 0.24
        b.box((0, 0, h / 2), (w, d, h), "cab_wood", r=0.02)
        for sx in (-0.18, 0.18):
            b.box((sx, 0, h / 2), (0.05, d + 0.025, h + 0.012), "cab_gold", r=0.01)
        b.box((0, -d / 2, h - 0.04), (0.09, 0.04, 0.1), "cab_gold", r=0.015)
        for i in range(9):
            b.ball((-0.17 + 0.043 * i, -0.07 + 0.07 * (i % 3), h + 0.01), (0.11, 0.11, 0.09), "cab_gold" if i % 4 else "amber", seg=8)
        with b.at((0, d / 2, h), (-62, 0, 0)):   # крышка на петле сзади
            b.box((0, -d / 2, 0.05), (w, d, 0.1), "cab_wood_b", r=0.045)
            for sx in (-0.18, 0.18):
                b.box((sx, -d / 2, 0.052), (0.05, d + 0.02, 0.115), "cab_gold", r=0.03)


def build(ctx):
    b, lay = ctx.b, ctx.layout
    _vault(b, lay)
    _floor(b, lay)
    for x in (-1.2, 0.35, 1.72):
        _rib(b, lay, x)
    _window_frame(b, lay)
    _console(b, lay)
    _rug(b, lay.WHEEL["axis"][0] + 0.1, 0)
    _chair(b, lay)
    # Череп над окном.
    z = 3.24
    with b.at((lay.front_x(z) - 0.09, 0, z), INWARD):
        kit.skull(b, (0, 0, 0), 0.30, eyes="cyan", depth=0.6, bones="cab_gold", bones_y=0.05)
    # Фонари висят на шпангоуте.
    for s in (-1, 1):
        y = s * 1.02
        top = max(z for (yy, z) in lay.profile(0.10) if abs(yy) >= 1.02 - 1e-6)
        _lantern(b, 1.72, y, top, 2.78)
    _bunting(b, lay, 1.05, 3.12, 0.12)
    _chest(b, 1.55, -1.12, -120)
    # Бочонок со свёрнутыми картами.
    with b.at((1.50, 1.18, 0), scale=0.45):
        kit.barrel(b, (0, 0, 0), r=0.38, h=0.92, color="cab_wood_b", band="cab_brass")
    for i, (dx, dy, tilt) in enumerate(((0.04, 0.05, 12), (-0.06, 0.02, -10), (0.02, -0.07, 6))):
        b.cyl((1.50 + dx, 1.18 + dy, 0.55), 0.036, 0.34, "cream", seg=10, bevel=0.008, rot=(tilt, tilt / 2, 0))
        b.cyl((1.50 + dx, 1.18 + dy, 0.55), 0.040, 0.04, ("cab_red", "blue", "teal")[i], seg=10, bevel=0.005, rot=(tilt, tilt / 2, 0))
    # Задняя стена: круглый люк.
    with b.at((lay.BACK_X, 0, 1.25), (0, 0, 90)):
        b.cyl((0, 0.0, 0), 0.92, 0.12, "steel", axis="Y", seg=32)
        b.ring((0, -0.06, 0), 0.9, 0.06, "cab_brass", seg=32, tube_seg=6)
        b.ring((0, -0.12, 0), 0.24, 0.03, "cab_gold", seg=20, tube_seg=6)
        for a in (0, 60, 120):
            c, s = 0.24 * math.cos(math.radians(a)), 0.24 * math.sin(math.radians(a))
            b.tube([(-c, -0.11, -s), (c, -0.11, s)], 0.022, "cab_gold", seg=6)
        b.cyl((0, -0.08, 0), 0.06, 0.1, "cab_gold", axis="Y", seg=12)
