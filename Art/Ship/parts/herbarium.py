"""Гербарий: шкаф с книгами и банками, рамки с листьями, книга на подставке, стеклянный купол."""
import math
import random

from shiplib import kit


def _leaf(b, x, y, z, s, color, tilt=0):
    """Плоский лист с жилкой, остриём вверх."""
    with b.at((x, y, z), (0, tilt, 0), s):
        half = [(0.0, -0.5), (0.2, -0.32), (0.29, -0.05), (0.22, 0.24), (0.0, 0.55)]
        b.plate(half + [(-u, v) for u, v in half[-2:0:-1]], 0, 0.03, color, r=0)
        b.box((0, -0.01, -0.06), (0.03, 0.03, 1.05), "leaf_light" if color != "leaf_light" else "leaf", r=0)


def _frame(b, x, z, w, h, color, tilt=0):
    y = kit.BACK
    b.box((x, y - 0.03, z), (w, 0.08, h), "brass", r=0.03)
    b.box((x, y - 0.075, z), (w - 0.13, 0.03, h - 0.13), "cream", r=0.01)
    _leaf(b, x, y - 0.12, z, h * 0.62, color, tilt)


def _shelves(b, x, w, rnd):
    y, d, h, floor = 1.52, 0.56, 2.72, kit.FLOOR
    b.box((x, y + 0.24, floor + h / 2), (w, 0.08, h), "wood_dark", r=0.02)
    for s in (-1, 1):
        b.box((x + s * (w / 2 - 0.05), y, floor + h / 2), (0.1, d, h), "wood", r=0.03)
    b.box((x, y - 0.02, floor + h), (w + 0.12, d + 0.08, 0.12), "wood_light", r=0.04)
    levels = [0.06, 0.72, 1.36, 2.0]
    for z in levels:
        b.box((x, y, floor + z), (w - 0.1, d - 0.04, 0.07), "wood", r=0.02)
    glow = ["green_glow", "amber", "pink", "cyan", "teal_glow"]
    for k, z in enumerate(levels):
        u = x - w / 2 + 0.16
        right = x + w / 2 - 0.14
        jars = k in (1, 3)
        while u < right - 0.1:
            if jars:
                r = 0.13
                if u + 2 * r > right:
                    break
                kit.bottle(b, (u + r, y - 0.05, floor + z + 0.035), r, rnd.uniform(0.38, 0.5), glow[rnd.randrange(5)])
                u += 2 * r + 0.07
            else:
                t = rnd.uniform(0.09, 0.15)
                if u + t > right:
                    break
                height = rnd.uniform(0.36, 0.5)
                color = rnd.choice(("red", "blue", "yellow", "teal", "leather", "magenta", "leaf"))
                b.box((u + t / 2, y - 0.04, floor + z + 0.035 + height / 2), (t, 0.34, height), color, r=0.02)
                b.box((u + t / 2, y - 0.212, floor + z + 0.035 + height * 0.72), (t * 0.9, 0.012, 0.04), "gold", r=0)
                u += t + 0.012


def _lectern(b, x, y):
    """Раскрытая книга на подставке."""
    floor = kit.FLOOR
    b.lathe((x, y, floor), [(0, 0), (0.36, 0), (0.36, 0.08), (0.12, 0.18), (0.09, 0.7), (0.16, 0.86), (0, 0.9)], ["brass"] * 3 + ["wood"] * 3, seg=18)
    with b.at((x, y - 0.05, floor + 1.02), (48, 0, 0)):
        b.box((0, 0, 0), (1.12, 0.78, 0.08), "wood_dark", r=0.03)
        b.box((0, 0, 0.06), (1.04, 0.70, 0.04), "leather", r=0.015)
        for s in (-1, 1):
            with b.at((s * 0.25, 0, 0.12), (0, s * 9, 0)):
                b.box((0, 0, 0), (0.48, 0.64, 0.09), "cream", r=0.03)
        for i in range(4):
            b.box((0.27, 0.2 - 0.13 * i, 0.172), (0.32, 0.035, 0.012), "wood", r=0, rot=(0, 9, 0))
        with b.at((-0.26, 0, 0.185), (-90, 0, 0)):
            _leaf(b, 0, 0, 0, 0.5, "leaf")


def _cloche(b, x, y):
    """Столик со светящимся образцом под куполом."""
    floor = kit.FLOOR
    b.cyl((x, y, floor + 0.36), 0.42, 0.72, "wood", top=0.36, seg=20)
    b.cyl((x, y, floor + 0.77), 0.5, 0.12, "brass", seg=24)
    z = floor + 0.83
    b.lathe((x, y, z), [(0, 0), (0.34, 0), (0.34, 0.04), (0, 0.1)], "soil", seg=20)
    b.tube([(x, y, z + 0.05), (x - 0.04, y, z + 0.3), (x + 0.02, y, z + 0.52)], 0.03, "leaf_light", seg=6)
    for a, h in ((20, 0.22), (160, 0.3), (260, 0.38)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        b.ball((x + 0.13 * c, y + 0.13 * s, z + h), (0.24, 0.13, 0.07), "leaf_light", seg=10, rot=(0, -24, a))
    b.ball((x + 0.02, y, z + 0.58), 0.22, "pink", seg=12)
    # Каркас купола: стекло без прозрачности заменяют рёбра.
    for a in (0, 60, 120):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        b.tube([(x + 0.39 * math.cos(t) * c, y + 0.39 * math.cos(t) * s, z + 0.32 + 0.52 * math.sin(t)) for t in (math.pi * i / 10 for i in range(11))], 0.02, "teal_glow", seg=5)
        for e in (-1, 1):
            b.tube([(x + e * 0.39 * c, y + e * 0.39 * s, z), (x + e * 0.39 * c, y + e * 0.39 * s, z + 0.32)], 0.02, "teal_glow", seg=5)
    b.ring((x, y, z + 0.02), 0.4, 0.035, "brass", axis="Z", seg=24, tube_seg=6)
    b.ball((x, y, z + 0.88), 0.12, "brass", seg=10)


def build(ctx):
    b, floor = ctx.b, kit.FLOOR
    rnd = random.Random(11)
    kit.room(b, ctx.size, "herb", "teal_glow", floor_glow=False)
    _shelves(b, -1.08, 1.95, rnd)
    # Лестница у шкафа.
    with b.at((-0.02, 1.02, floor), (-9, 0, 0)):
        for s in (-1, 1):
            b.box((s * 0.24, 0, 1.18), (0.07, 0.09, 2.36), "wood_light", r=0.02)
        for i in range(6):
            b.box((0, 0, 0.3 + 0.36 * i), (0.46, 0.08, 0.06), "wood_light", r=0.02)
    _frame(b, 0.78, 2.35, 0.72, 0.92, "leaf", 8)
    _frame(b, 1.62, 2.5, 0.66, 0.78, "sail", -10)
    _frame(b, 1.62, 1.62, 0.66, 0.78, "leaf_light", 6)
    _frame(b, 0.78, 1.42, 0.72, 0.72, "clay", -8)
    # Ковёр, книга, купол.
    b.cyl((0, -0.5, floor + 0.01), 1.3, 0.03, "magenta", seg=40, bevel=0.01)
    b.ring((0, -0.5, floor + 0.02), 1.16, 0.03, "gold", axis="Z", seg=40, tube_seg=5)
    _cloche(b, 1.5, 0.45)
    _lectern(b, 0.45, -0.35)
    # Стопка книг и свисающая лампа.
    for i, (c, t) in enumerate((("red", 0), ("teal", 14), ("yellow", -9), ("blue", 6))):
        b.box((-1.6, -0.55, floor + 0.08 + 0.15 * i), (0.7 - 0.05 * i, 0.5, 0.14), c, r=0.03, rot=(0, 0, t))
        b.box((-1.6, -0.56, floor + 0.08 + 0.15 * i), (0.66 - 0.05 * i, 0.51, 0.08), "cream", r=0.01, rot=(0, 0, t))
    kit.entry(b, ctx.room["entry"], "teal_glow")
