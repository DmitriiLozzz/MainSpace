"""Торговый трюм: прилавок с четырьмя товарами под навесом, бочки, ящики, сундук."""
import math

from shiplib import kit


def _counter(b, goods):
    y, top = -0.75, goods[0][2] - 0.08
    b.box((0, y, kit.FLOOR + 0.5), (3.9, 0.72, 0.96), "wood", r=0.06)
    for i in range(6):
        b.box((-1.6 + i * 0.64, y - 0.37, kit.FLOOR + 0.5), (0.56, 0.07, 0.8), "wood_light", r=0.03)
    b.box((0, y, top - 0.08), (4.1, 0.94, 0.14), "wood_dark", r=0.05)
    b.tube([(-1.95, y - 0.49, top - 0.09), (1.95, y - 0.49, top - 0.09)], 0.03, "amber", seg=6)
    kit.skull(b, (0, y - 0.43, kit.FLOOR + 0.52), 0.5, bone="gold", eyes="pink", depth=0.35)
    # Подставки под товары.
    for i, (x, gy, z) in enumerate(goods):
        b.cyl((x, gy, z - 0.05), 0.33, 0.1, "steel", bevel=0.03, seg=24)
        b.ring((x, gy, z - 0.005), 0.27, 0.025, ("cyan", "pink", "green_glow", "amber")[i], axis="Z", seg=24, tube_seg=6)


def _awning(b):
    """Полосатый навес, как у лавок в порту."""
    n, z = 8, 2.86
    for i in range(n):
        x, w = -1.96 + 3.92 * (i + 0.5) / n, 3.92 / n
        color = "sail" if i % 2 else "cream"
        with b.at((x, -0.72, z), (22, 0, 0)):
            b.box((0, 0, 0), (w, 1.25, 0.07), color, r=0.02)
        b.cyl((x, -1.30, z - 0.27), w / 2, 0.06, color, axis="Y", bevel=0.02, seg=14)
        b.box((x, -1.285, z - 0.19), (w, 0.05, 0.16), color, r=0.02)
    for x in (-1.9, 1.9):
        b.cyl((x, -0.95, 1.72), 0.055, 2.05, "brass", seg=10)


def _lantern(b, x, y, z):
    b.tube([(x, y, z + 0.55), (x, y, 3.47)], 0.02, "rope", seg=5)
    b.lathe((x, y, z), [(0, 0), (0.17, 0), (0.19, 0.06), (0.13, 0.08)], "brass", seg=12)
    b.ball((x, y, z + 0.24), (0.3, 0.3, 0.36), "amber", seg=12)
    b.lathe((x, y, z + 0.38), [(0.16, 0), (0.18, 0.04), (0.06, 0.16), (0, 0.2)], "brass", seg=12)


def _chest(b, x, y, z):
    with b.at((x, y, z), (0, 0, -16)):
        b.box((0, 0, 0.26), (0.96, 0.62, 0.52), "leather", r=0.05)
        for sx in (-0.4, 0, 0.4):
            b.box((sx, 0, 0.27), (0.1, 0.66, 0.56), "gold", r=0.02)
        with b.at((0, 0.3, 0.54), (-62, 0, 0)):
            b.lathe((0, -0.31, 0), [(0, -0.48), (0.31, -0.48), (0.31, 0.48), (0, 0.48)], "leather", axis="X", seg=20)
        for i in range(9):
            a = i * 2.4
            b.ball((0.32 * math.cos(a), 0.15 * math.sin(a) - 0.03, 0.56 + 0.05 * (i % 3)), (0.24, 0.24, 0.16), "gold", seg=8)
        b.ball((0.05, -0.05, 0.72), 0.2, "pink", seg=6)


def build(ctx):
    b, room, floor = ctx.b, ctx.room, kit.FLOOR
    kit.room(b, ctx.size, "hold", "amber")
    # Стеллаж у задней стены.
    for z in (0.95, 1.85, 2.72):
        b.box((0, 1.52, z), (3.9, 0.6, 0.09), "wood_dark", r=0.03)
    for x in (-1.95, -0.65, 0.65, 1.95):
        b.box((x, 1.52, 1.45), (0.1, 0.6, 2.62), "wood", r=0.03)
    for x, z, s in ((-1.55, 0.14, 0.72), (1.35, 0.14, 0.74), (-1.05, 1.0, 0.66), (1.62, 1.9, 0.6)):
        kit.crate(b, (x, 1.45, z), s)
    for x, z in ((-0.35, 0.14), (0.32, 0.14), (1.0, 0.995)):
        kit.barrel(b, (x, 1.46, z), 0.3, 0.76, color="wood_light", band="brass")
    colors = ("cyan", "red", "teal", "pink", "yellow", "blue", "green_glow", "magenta")
    for i in range(4):
        kit.bottle(b, (-0.42 + i * 0.29, 1.35, 0.995), 0.12, 0.5 + 0.1 * (i % 2), colors[i])
        kit.bottle(b, (-0.42 + i * 0.29, 1.4, 1.895), 0.12, 0.46 + 0.1 * ((i + 1) % 2), colors[i + 4])
    for x, color in ((-1.65, "blue"), (-1.33, "red"), (-1.0, "yellow")):   # рулоны ткани
        b.cyl((x, 1.5, 2.06), 0.15, 0.56, color, axis="Y", seg=14)
        b.cyl((x, 1.2, 2.06), 0.05, 0.03, "wood_dark", axis="Y", seg=8, bevel=0.005)
    _awning(b)
    _counter(b, room["goods"])
    # Весы и сундук.
    _chest(b, 1.72, -1.45, floor)
    _lantern(b, -1.95, 0.4, 2.3)
    _lantern(b, 1.95, 0.4, 2.3)
    kit.entry(b, room["entry"], "amber")
