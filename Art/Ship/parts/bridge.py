"""Мостик, центр хаба: штурвал перед обзорным окном, пульты, звёздный глобус, кресло капитана."""
import math

from shiplib import kit


def _wheel(b, x, y, z, r):
    """Большой штурвал на тумбе."""
    b.lathe((x, y, kit.FLOOR), [(0, 0), (0.42, 0), (0.42, 0.1), (0.26, 0.2), (0.17, 0.5), (0.17, z - 0.35), (0.22, z - 0.2), (0.22, z), (0, z + 0.06)], ["brass"] * 3 + ["wood"] * 3 + ["brass"] * 2, seg=20)
    front = y - 0.32
    b.cyl((x, y - 0.2, z), 0.1, 0.4, "brass", axis="Y", seg=14)
    b.ring((x, front, z), r, 0.085, "wood_light", seg=32, tube_seg=8)
    b.ring((x, front - 0.03, z), r * 0.985, 0.075, "brass", seg=36, tube_seg=6)
    b.ring((x, front - 0.02, z), r * 0.72, 0.03, "cyan", seg=32, tube_seg=6)
    b.cyl((x, front, z), 0.2, 0.2, "brass", axis="Y", seg=20)
    b.cyl((x, front - 0.11, z), 0.11, 0.05, "pink", axis="Y", seg=16, bevel=0.015)
    for i in range(8):
        a = math.radians(45 * i + 22.5)
        c, s = math.cos(a), math.sin(a)
        b.tube([(x + 0.15 * c, front, z + 0.15 * s), (x + r * 1.08 * c, front, z + r * 1.08 * s)], 0.045, "wood_light", seg=8)
        b.tube([(x + r * 1.1 * c, front, z + r * 1.1 * s), (x + r * 1.36 * c, front, z + r * 1.36 * s)], 0.062, "wood", seg=8, balls=True)


def _console(b, x, y, turn, faces):
    with b.at((x, y, kit.FLOOR), (0, 0, turn)):
        b.box((0, 0.05, 0.42), (1.35, 0.62, 0.84), "steel", r=0.09)
        b.box((0, -0.27, 0.42), (1.1, 0.05, 0.56), "bridge_floor", r=0.04)
        b.tube([(-0.5, -0.31, 0.2), (0.5, -0.31, 0.2)], 0.022, "cyan", seg=6)
        with b.at((0, -0.12, 0.93), (28, 0, 0)):
            b.box((0, 0, 0), (1.4, 0.62, 0.12), "light_metal", r=0.05)
            for i in range(5):
                for j in range(2):
                    b.box((-0.44 + 0.22 * i, -0.13 + 0.2 * j, 0.07), (0.14, 0.12, 0.05), ("amber", "cyan", "pink", "green_glow", "red_glow")[(i * 2 + j * 3) % 5], r=0.02)
        for i, face in enumerate(faces):
            kit.screen(b, (-0.36 + 0.72 * i, 0.2, 1.42), 0.68, 0.56, face, rot=(-8, 0, 0))
        # Кривая на левом экране, цель на правом.
        b.tube([(-0.6 + 0.08 * i, 0.105, 1.42 + 0.12 * math.sin(i * 1.4)) for i in range(7)], 0.018, "green_glow", seg=5)
        b.ring((0.36, 0.11, 1.42), 0.14, 0.018, "amber", seg=18, tube_seg=5)
        b.ball((0.36, 0.1, 1.42), 0.07, "red_glow", seg=8)
        b.box((0, 0.22, 1.05), (0.3, 0.14, 0.3), "steel", r=0.04)


def _globe(b, x, y):
    """Голографический звёздный глобус."""
    z = kit.FLOOR
    b.lathe((x, y, z), [(0, 0), (0.46, 0), (0.46, 0.08), (0.2, 0.2), (0.17, 0.62), (0.44, 0.82), (0.5, 0.86), (0.5, 0.95), (0.4, 0.97), (0, 0.97)], ["brass"] * 3 + ["steel"] * 3 + ["brass"] * 3, seg=24)
    b.ring((x, y, z + 0.97), 0.38, 0.03, "cyan", axis="Z", seg=24, tube_seg=6)
    center = (x, y, z + 1.62)
    b.lathe((x, y, z + 0.95), [(0.08, 0), (0.2, 0.2), (0, 0.24)], "cyan", seg=12)
    b.ball(center, 0.62, "blue_glow", seg=20)
    for tilt in (0, 60, 120):
        b.ring(center, 0.345, 0.014, "cyan", axis="X", rot=(0, 0, tilt), seg=20, tube_seg=4)
    b.ring(center, 0.35, 0.014, "cyan", axis="Z", seg=20, tube_seg=4)
    b.ring(center, 0.56, 0.028, "brass", axis="Z", rot=(24, 14, 0), seg=32, tube_seg=6)
    b.ball((x - 0.5, y - 0.2, z + 1.66), 0.13, "amber", seg=10)


def _chair(b, x, y, turn):
    with b.at((x, y, kit.FLOOR), (0, 0, turn)):
        b.lathe((0, 0, 0), [(0, 0), (0.36, 0), (0.36, 0.07), (0.1, 0.14), (0.1, 0.42), (0, 0.42)], "brass", seg=18)
        b.box((0, 0, 0.52), (0.8, 0.74, 0.22), "sail", r=0.09)
        b.box((0, 0.34, 1.06), (0.8, 0.2, 1.05), "sail", r=0.1, rot=(-8, 0, 0))
        b.tube([(-0.4, 0.34, 0.62), (-0.4, 0.42, 1.55), (0, 0.44, 1.72), (0.4, 0.42, 1.55), (0.4, 0.34, 0.62)], 0.06, "gold", seg=8, balls=True)
        for s in (-1, 1):
            b.box((s * 0.45, -0.02, 0.82), (0.15, 0.62, 0.12), "gold", r=0.05)
            b.cyl((s * 0.45, -0.22, 0.64), 0.05, 0.3, "gold", seg=8)


def build(ctx):
    b, floor = ctx.b, kit.FLOOR
    kit.room(b, ctx.size, "bridge", "cyan")
    # Панорамное окно с планетой.
    kit.star_window(b, (0, kit.BACK - 0.03, 2.28), 5.2, 2.1, "steel", stars=34, seed=5, r=0.7, mullions=2)
    b.ball((1.55, kit.BACK - 0.05, 2.62), (0.95, 0.08, 0.95), "space_violet", seg=24)
    b.ball((1.62, kit.BACK - 0.08, 2.70), (0.72, 0.06, 0.72), "violet_glow", seg=20)
    ring = [(0.74 * math.cos(math.radians(a)), 0.2 * math.sin(math.radians(a))) for a in range(150, 391, 12)]
    b.tube([(1.62 + 0.95 * u - 0.31 * v, kit.BACK - 0.15, 2.70 + 0.31 * u + 0.95 * v) for u, v in ring], 0.03, "pink", seg=6, balls=True)
    # Помост со штурвалом.
    b.cyl((0, 0.3, floor + 0.08), 1.25, 0.16, "steel", seg=40, bevel=0.05)
    b.ring((0, 0.3, floor + 0.13), 1.24, 0.03, "cyan", axis="Z", seg=40, tube_seg=6)
    with b.at((0, 0, 0.16)):
        _wheel(b, 0, 0.35, 1.32, 0.72)
    _console(b, -1.9, 1.05, 10, ("screen", "screen"))
    _globe(b, 2.15, 0.55)
    _chair(b, -2.4, -1.0, 40)
    # Сундук-стол с картой.
    with b.at((2.05, -1.1, floor), (0, 0, -8)):
        b.box((0, 0, 0.3), (1.1, 0.7, 0.6), "wood", r=0.06)
        for sx in (-0.42, 0.42):
            b.box((sx, 0, 0.31), (0.1, 0.74, 0.64), "brass", r=0.02)
        b.box((0, -0.36, 0.42), (0.2, 0.06, 0.2), "gold", r=0.03)
        b.box((0, 0, 0.635), (0.86, 0.56, 0.03), "cream", r=0.01)
        b.tube([(-0.3, -0.14, 0.655), (-0.1, 0.05, 0.655), (0.1, -0.05, 0.655), (0.28, 0.14, 0.655)], 0.014, "red", seg=5)
        b.cyl((0, 0.27, 0.68), 0.05, 0.9, "cream", axis="X", seg=10)
    # Подвесной экран и флажки над окном.
    for s in (-1, 1):
        b.tube([(s * 2.98, -1.5, 3.35), (s * 2.98, 1.7, 3.35)], 0.06, "steel", seg=8)
    kit.entry(b, ctx.room["entry"], "cyan")
