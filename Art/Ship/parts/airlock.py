"""Шлюз на арену: круглая дверь с прожекторами, скрещённые клинки, стойка с оружием, скафандр."""
import math

from shiplib import kit


def _gate(b, z):
    y, r = 1.72, 1.12
    b.cyl((0, y, z), r + 0.3, 0.26, "grey", axis="Y", seg=40, bevel=0.06)
    # Жёлто-чёрное кольцо.
    n = 20
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        b.box(((r + 0.13) * math.cos(a), y - 0.15, z + (r + 0.13) * math.sin(a)), (0.2, 0.08, 0.36), "hazard" if i % 2 else "dark", r=0.02, rot=(0, -math.degrees(a), 0))
    b.ring((0, y - 0.17, z), r - 0.02, 0.055, "red_glow", seg=40)
    b.cyl((0, y - 0.05, z), r - 0.06, 0.24, "metal", axis="Y", seg=40, bevel=0.05)
    # Лепестки двери и засов-штурвал.
    for i in range(6):
        a = math.radians(60 * i + 30)
        b.box((0.62 * math.cos(a), y - 0.19, z + 0.62 * math.sin(a)), (0.76, 0.08, 0.1), "steel", r=0.03, rot=(0, -math.degrees(a), 0))
        b.cyl((0.9 * math.cos(a + 0.52), y - 0.19, z + 0.9 * math.sin(a + 0.52)), 0.06, 0.08, "brass", axis="Y", seg=10, bevel=0.02)
    kit.skull(b, (0, y - 0.28, z + 0.02), 0.78, bone="bone", eyes="red_glow", depth=0.45)


def _blade(b, length, glow):
    """Клинок остриём вверх, начало в рукояти."""
    b.box((0, 0, length * 0.55), (0.11, 0.05, length * 0.84), glow, r=0.022)
    b.box((0, 0, 0.1), (0.36, 0.1, 0.07), "brass", r=0.03)
    b.cyl((0, 0, -0.05), 0.045, 0.26, "leather", seg=10)
    b.ball((0, 0, -0.2), 0.12, "brass", seg=10)


def _suit(b, x, y):
    """Скафандр на подставке."""
    z = kit.FLOOR
    with b.at((x, y, z), (0, 0, -14)):
        b.cyl((0, 0, 0.05), 0.4, 0.1, "steel", seg=20)
        for s in (-1, 1):
            b.box((s * 0.14, 0, 0.42), (0.22, 0.26, 0.62), "cream", r=0.09)
            b.box((s * 0.14, -0.05, 0.17), (0.25, 0.38, 0.17), "red", r=0.06)
            b.tube([(s * 0.27, 0, 1.22), (s * 0.42, -0.02, 0.98), (s * 0.40, -0.1, 0.72)], 0.1, "cream", seg=10, balls=True)
            b.ball((s * 0.40, -0.12, 0.66), 0.22, "red", seg=10)
        b.box((0, 0, 1.02), (0.58, 0.4, 0.66), "cream", r=0.14)
        b.box((0, -0.21, 1.04), (0.3, 0.06, 0.22), "grey", r=0.03)
        for i, c in enumerate(("red_glow", "amber", "cyan")):
            b.ball((-0.08 + 0.08 * i, -0.245, 1.05), 0.055, c, seg=8)
        b.ring((0, 0, 1.37), 0.2, 0.05, "red", axis="Z", seg=20)
        b.ball((0, 0, 1.63), 0.6, "cream", seg=18)
        b.ball((0, -0.12, 1.64), (0.46, 0.44, 0.36), "blue_glow", seg=16)
        b.box((0, 0.27, 1.05), (0.42, 0.2, 0.56), "grey", r=0.07)


def build(ctx):
    b, floor = ctx.b, kit.FLOOR
    w, _, h = ctx.size
    kit.room(b, ctx.size, "airlock", "red_glow", floor_glow=False)
    _gate(b, 1.72)
    # Стойка с неоновыми клинками.
    x = -1.42
    b.box((x, 1.45, 0.62), (0.75, 0.42, 0.92), "metal", r=0.06)
    b.box((x, 1.23, 0.62), (0.6, 0.04, 0.7), "red", r=0.02)
    for i, (glow, tilt) in enumerate((("pink", -9), ("cyan", 0), ("amber", 9))):
        with b.at((x - 0.22 + 0.22 * i, 1.36, 1.28), (0, tilt, 0)):
            _blade(b, 1.15, glow)
    _suit(b, 1.32, 0.55)
    # Дорожка к двери.
    b.box((0, -0.25, floor + 0.01), (1.36, 3.2, 0.03), "metal", r=0.01)
    for s in (-1, 1):
        b.box((s * 0.74, -0.25, floor + 0.02), (0.1, 3.2, 0.05), "red_glow", r=0.02)
    for i in range(3):
        y = -0.55 + i * 0.62
        for s in (-1, 1):
            b.box((s * 0.17, y, floor + 0.03), (0.44, 0.12, 0.03), "hazard", r=0.01, rot=(0, 0, -s * 35))
    # Мигалки и лампы у потолка.
    for s in (-1, 1):
        b.cyl((s * 1.45, 1.5, 3.1), 0.2, 0.1, "steel", seg=16)
        b.ball((s * 1.45, 1.5, 3.02 - 0.05), (0.3, 0.3, 0.3), "red_glow", seg=14)
    # Скамья с шлемом и ящик с боеприпасами.
    kit.crate(b, (-1.38, -0.35, floor), 0.72, 12, "red")
    b.ball((-1.38, -0.35, floor + 0.98), (0.52, 0.56, 0.5), "hazard", seg=16)
    b.ball((-1.38, -0.50, floor + 0.98), (0.4, 0.36, 0.28), "dark", seg=14)
    b.cyl((-1.38, -0.35, floor + 0.75), 0.2, 0.08, "steel", seg=16)
    # Трубы по стенам.
    for z in (2.55, 2.75):
        b.tube([(-1.84, -1.6, z), (-1.84, 1.6, z)], 0.055, "steel", seg=8)
        b.tube([(1.84, -1.6, z), (1.84, 1.6, z)], 0.055, "steel", seg=8)
    kit.entry(b, ctx.room["entry"], "red_glow")
