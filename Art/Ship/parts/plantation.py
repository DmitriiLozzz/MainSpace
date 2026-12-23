"""Плантация: шесть горшков на двух уступах, фитолампы, полив, лозы. Растения ставит игра."""
import math
import random

from shiplib import kit


def _ivy(b, x, y, z, length, rnd):
    """Лоза, свисающая с потолка."""
    points = [(x + 0.06 * math.sin(i * 1.3), y, z - length * i / 6) for i in range(7)]
    b.tube(points, 0.025, "leaf", seg=5)
    for i, (px, py, pz) in enumerate(points[1:]):
        for s in (-1, 1):
            b.ball((px + s * 0.09, py - 0.05, pz + 0.05), (0.2, 0.07, 0.15), rnd.choice(("leaf", "leaf_light")), seg=8, rot=(0, s * 35, 0))


def _tank(b, x, y):
    floor = kit.FLOOR
    b.cyl((x, y, floor + 0.12), 0.36, 0.24, "steel", seg=20)
    b.cyl((x, y, floor + 0.85), 0.3, 1.3, "cyan", seg=20)
    b.cyl((x, y, floor + 1.6), 0.36, 0.24, "steel", seg=20)
    for a in (45, 135, 225, 315):
        b.cyl((x + 0.33 * math.cos(math.radians(a)), y + 0.33 * math.sin(math.radians(a)), floor + 0.85), 0.03, 1.3, "steel", seg=6, bevel=0.005)


def _can(b, x, y, z):
    """Лейка."""
    with b.at((x, y, z), (0, 0, 12)):
        b.lathe((0, 0, 0), [(0, 0), (0.24, 0), (0.26, 0.04), (0.21, 0.42), (0.17, 0.42), (0.17, 0.36), (0, 0.36)], "teal", seg=18)
        b.tube([(0.2, 0, 0.12), (0.42, 0, 0.32), (0.52, 0, 0.5)], 0.045, "teal", seg=8)
        b.cyl((0.55, 0, 0.54), 0.06, 0.07, "brass", top=0.11, seg=12, rot=(0, 35, 0), bevel=0.01)
        b.tube([(-0.2, 0, 0.36), (-0.4, 0, 0.36), (-0.42, 0, 0.18), (-0.23, 0, 0.1)], 0.032, "brass", seg=8)


def build(ctx):
    b, pots, floor = ctx.b, ctx.room["pots"], kit.FLOOR
    w, _, h = ctx.size
    rnd = random.Random(4)
    kit.room(b, ctx.size, "plant", "green_glow", floor_glow=False)
    kit.star_window(b, (0, kit.BACK - 0.02, 3.02), 2.3, 1.15, "steel", seed=3)
    for x in (-2.0, 2.0):
        kit.star_window(b, (x, kit.BACK - 0.02, 3.02), 1.15, 1.15, "steel", stars=7, seed=int(x + 9))
    # Задний уступ: стол с баками под ним.
    top = pots[3][2] - 0.62
    b.box((0, 1.12, (floor + top) / 2), (5.5, 1.24, top - floor), "plant_wall", r=0.08)
    b.box((0, 1.10, top - 0.04), (5.66, 1.36, 0.14), "steel", r=0.05)
    b.tube([(-2.7, 0.41, top - 0.05), (2.7, 0.41, top - 0.05)], 0.035, "green_glow", seg=6)
    for x in (-1.9, 0.0, 1.9):
        b.box((x, 0.5, 0.86), (1.5, 0.06, 0.74), "plant_floor", r=0.05)
        for i in range(4):
            b.box((x, 0.46, 0.62 + i * 0.16), (1.2, 0.05, 0.06), "steel", r=0.015)
    # Передний уступ, ниже.
    low = pots[0][2] - 0.62
    b.box((0, -0.95, (floor + low) / 2 + 0.02), (5.5, 1.16, low - floor + 0.04), "steel", r=0.06)
    b.tube([(-2.7, -1.54, low - 0.03), (2.7, -1.54, low - 0.03)], 0.03, "green_glow", seg=6)
    for i, point in enumerate(pots):
        kit.pot(b, point)
        x, y, z = point
        b.ball((x, y - 0.5, z - 0.3), (0.14, 0.08, 0.14), ("pink", "cyan", "amber")[i % 3], seg=8)
    # Полив: труба над задним рядом и капельницы.
    for z, row in ((2.36, pots[3:]), (1.16, pots[:3])):
        back = row[0][1] + 0.62
        b.tube([(-2.62, back, z), (2.62, back, z)], 0.05, "brass", seg=8, balls=True)
        for x, y, soil in row:
            b.tube([(x + 0.3, back, z), (x + 0.3, y + 0.28, z), (x + 0.28, y + 0.22, soil + 0.1)], 0.028, "brass", seg=6)
    for s in (-1, 1):
        b.tube([(s * 2.62, 1.62, 2.36), (s * 2.62, 1.62, top)], 0.05, "brass", seg=8)
        b.tube([(s * 2.62, -0.33, 1.16), (s * 2.62, -0.40, low)], 0.05, "brass", seg=8)
    # Фитолампы.
    for x, y in ((-1.55, 0.35), (1.55, 0.35)):
        for dx in (-0.55, 0.55):
            b.tube([(x + dx, y, 3.72), (x + dx, y, 4.07)], 0.02, "steel", seg=5)
        b.box((x, y, 3.68), (1.9, 0.42, 0.13), "light_metal", r=0.05)
        b.box((x, y, 3.60), (1.7, 0.26, 0.07), "pink", r=0.03)
    _tank(b, 2.72, 0.05)
    for x, y, length in ((-2.92, -0.9, 1.5), (-2.78, 0.0, 1.0), (-2.9, 1.0, 1.7), (2.92, -0.9, 1.3), (2.8, 0.9, 1.0), (0.0, 1.55, 0.35)):
        _ivy(b, x, y, 3.98, length, rnd)
    # Мешки с семенами и лейка на полу.
    _can(b, -0.95, -1.35, low + 0.03)
    for x, y, s in ((-2.76, 0.0, 1.0),):
        b.ball((x, y, floor + 0.28), (0.52, 0.5, 0.6), "rope", seg=12)
        b.ball((x, y, floor + 0.62), (0.3, 0.3, 0.16), "leaf_light", seg=10)
    kit.entry(b, (*ctx.room["entry"][:2], low + 0.03), "green_glow")
