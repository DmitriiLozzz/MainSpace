"""Мини-сад: два яруса по три горшка, фитолампа, лианы. Растения ставит игра."""
import math
import random


def _ivy(b, x, y, z, length, rnd, side=0.0):
    n = max(3, round(length / 0.09))
    points = [(x + 0.02 * math.sin(i * 1.4) + side * i / n, y, z - length * i / n) for i in range(n + 1)]
    b.tube(points, 0.010, "leaf", seg=5)
    for i, (px, py, pz) in enumerate(points[1:]):
        s = 1 if i % 2 else -1
        b.ball((px + s * 0.032, py - 0.012, pz + 0.015), (0.085, 0.035, 0.062), rnd.choice(("leaf", "leaf_light", "leaf_light")), seg=6, rot=(0, s * 35, 0))


def _pot(b, x, y, soil, r, h):
    """Глиняный горшок. soil: верх земли; r: радиус по ободу."""
    b.lathe((x, y, soil - h + 0.06), [(0, 0), (r * 0.60, 0), (r * 0.66, 0.015), (r * 0.86, h - 0.085), (r * 0.97, h - 0.08), (r, h - 0.07), (r, h - 0.01), (r * 0.96, h), (r * 0.85, h), (r * 0.82, h - 0.06)],
            ["clay"] * 3 + ["clay_light"] * 6, seg=24)
    b.lathe((x, y, soil - 0.03), [(0, 0), (r * 0.84, 0), (r * 0.84, 0.015), (r * 0.5, 0.03), (0, 0.03)], "soil", seg=20)


def _can(b, x, y, z, turn):
    """Лейка."""
    with b.at((x, y, z), (0, 0, turn), 0.62):
        b.lathe((0, 0, 0), [(0, 0), (0.17, 0), (0.18, 0.03), (0.15, 0.3), (0.12, 0.3), (0.12, 0.26), (0, 0.26)], "teal", seg=18)
        b.tube([(0.14, 0, 0.09), (0.30, 0, 0.23), (0.37, 0, 0.36)], 0.032, "teal", seg=8)
        b.cyl((0.39, 0, 0.39), 0.045, 0.05, "cab_gold", top=0.08, seg=12, rot=(0, 35, 0), bevel=0.01)
        b.tube([(-0.13, 0, 0.26), (-0.28, 0, 0.26), (-0.30, 0, 0.13), (-0.16, 0, 0.07)], 0.023, "cab_gold", seg=8)


def build(ctx):
    b, lay = ctx.b, ctx.layout
    place = lay.GARDEN
    w = place["width"]
    rnd = random.Random(4)
    (up_front, up_soil), (low_front, low_soil) = lay.POT_ROWS
    under = lay.POT_HEIGHT - 0.06            # от верха земли до дна горшка
    up, low = up_soil - under, low_soil - under   # верх полок
    with b.at((*place["center"], 0), (0, 0, place["turn"] - 90)):
        # Тумба с дверцами.
        b.box((0, 0.03, (low - 0.06) / 2), (w - 0.10, 0.54, low - 0.06), "cab_mint", r=0.03)
        for x in (-0.25, 0.25):
            b.box((x, -0.245, 0.40), (0.42, 0.04, 0.54), "leaf_light", r=0.02)
            b.ball((x - math.copysign(0.16, x), -0.275, 0.42), 0.05, "cab_gold", seg=8)
        # Полки.
        b.box((0, 0.0, low - 0.035), (w, 0.66, 0.07), "cab_wood_b", r=0.02)
        b.box((0, 0.115, up - 0.035), (w - 0.04, 0.38, 0.07), "cab_wood_b", r=0.02)
        for z, y in ((low - 0.035, -0.335), (up - 0.035, -0.08)):
            b.tube([(-w / 2 + 0.06, y, z), (w / 2 - 0.06, y, z)], 0.016, "green_glow", seg=6)
        # Задний щит и столбы.
        top = 2.49
        b.box((0, 0.29, (low + top) / 2 - 0.03), (w - 0.08, 0.04, top - low), "cab_mint", r=0.01)
        for i in range(-2, 3):
            b.box((i * 0.2, 0.265, (low + top) / 2 - 0.03), (0.025, 0.025, top - low - 0.05), "plant_back", r=0)
        for x in (-w / 2 + 0.035, w / 2 - 0.035):
            b.box((x, 0.27, (low + top) / 2), (0.07, 0.07, top - low + 0.06), "cab_beam", r=0.015)
            b.ball((x, 0.27, top + 0.035), 0.07, "cab_gold", seg=10)
        # Козырёк с фитолампой.
        b.box((0, 0.13, top - 0.02), (w - 0.06, 0.36, 0.06), "cab_beam", r=0.02)
        b.box((0, 0.10, top - 0.065), (w - 0.26, 0.20, 0.05), "pink", r=0.02)
        for front, soil in lay.POT_ROWS:
            for i in range(3):
                x = (i - 1) * lay.POT_STEP
                _pot(b, x, -front, soil, lay.POT_RADIUS, lay.POT_HEIGHT)
                b.ball((x, -front - 0.118, soil - 0.10), (0.055, 0.03, 0.055), ("pink", "cyan", "amber")[i], seg=8)
        # Лианы с козырька и огоньки.
        for x, length, side in ((-0.50, 0.62, 0), (-0.40, 0.22, 0), (0.42, 0.18, 0), (0.50, 0.42, 0)):
            _ivy(b, x, -0.055, top - 0.02, length, rnd, side)
        cord = [(-w / 2 + 0.06 + (w - 0.12) * i / 12, -0.062, top - 0.035 - 0.05 * abs(math.sin(math.pi * i / 4))) for i in range(13)]
        b.tube(cord, 0.007, "dark", seg=5)
        for i in range(0, 13, 2):
            b.ball((cord[i][0], cord[i][1] - 0.006, cord[i][2] - 0.018), 0.045, "warm_white", seg=8)
        _can(b, 0.20, -0.47, 0.0, 200)
