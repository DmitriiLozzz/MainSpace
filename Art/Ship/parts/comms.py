"""Рубка связи с кланом: большой экран, радиостол, антенна, знамя клана, стойка приборов."""
import math

from shiplib import kit


def _desk(b):
    floor = kit.FLOOR
    y = 0.55
    b.box((0.1, y + 0.1, floor + 0.38), (2.0, 0.7, 0.76), "steel", r=0.08)
    b.box((0.1, y - 0.27, floor + 0.36), (1.7, 0.05, 0.5), "comms_floor", r=0.03)
    b.tube([(-0.7, y - 0.31, floor + 0.36 - 0.17), (0.9, y - 0.31, floor + 0.36 - 0.17)], 0.022, "violet_glow", seg=6)
    with b.at((0.1, y - 0.02, floor + 0.86), (20, 0, 0)):
        b.box((0, 0, 0), (2.16, 0.78, 0.12), "light_metal", r=0.05)
        for i in range(7):
            b.box((-0.84 + 0.2 * i, -0.2, 0.07), (0.13, 0.13, 0.06), ("pink", "cyan", "amber")[i % 3], r=0.025)
        for i in range(3):
            b.cyl((-0.74 + 0.34 * i, 0.12, 0.1), 0.1, 0.1, "brass", seg=16, bevel=0.02)
        for i in range(4):
            x = 0.34 + 0.16 * i
            b.box((x, 0.12, 0.065), (0.035, 0.36, 0.02), "dark", r=0)
            b.box((x, 0.04 + 0.07 * (i % 3), 0.1), (0.1, 0.07, 0.07), "bone", r=0.02)
    # Микрофон.
    b.tube([(0.98, y, floor + 0.95), (0.98, y - 0.05, floor + 1.25), (0.82, y - 0.2, floor + 1.4)], 0.03, "steel", seg=8)
    b.ball((0.76, y - 0.25, floor + 1.42), (0.2, 0.2, 0.24), "pink", seg=12, rot=(30, 0, 0))


def _dish(b, x, y):
    floor = kit.FLOOR
    for a in (90, 210, 330):
        b.tube([(x, y, floor + 0.55), (x + 0.42 * math.cos(math.radians(a)), y + 0.42 * math.sin(math.radians(a)), floor + 0.04)], 0.045, "steel", seg=8, balls=True)
    b.ball((x, y, floor + 0.58), 0.2, "brass", seg=12)
    with b.at((x, y - 0.04, floor + 0.92), (-24, 0, 24), 0.82):
        b.lathe((0, 0, 0), [(0, -0.04), (0.35, 0.06), (0.6, 0.28), (0.66, 0.36), (0.6, 0.36), (0.33, 0.14), (0, 0.06)], ["steel", "steel", "brass", "brass", "grey", "grey"], axis="Y", rot=(180, 0, 0), seg=28)
        for a in (90, 210, 330):
            b.tube([(0.5 * math.cos(math.radians(a)), -0.28, 0.5 * math.sin(math.radians(a))), (0, -0.56, 0)], 0.018, "steel", seg=5)
        b.ball((0, -0.58, 0), 0.17, "violet_glow", seg=12)
    b.tube([(x, y, floor + 0.58), (x, y + 0.02, floor + 0.9)], 0.07, "steel", seg=8)


def _banner(b, x, y, z):
    """Знамя клана с черепом."""
    b.tube([(x - 0.52, y, z), (x + 0.52, y, z)], 0.05, "gold", seg=8, balls=True)
    b.plate([(x - 0.42, z - 0.03), (x - 0.42, z - 1.6), (x, z - 1.32), (x + 0.42, z - 1.6), (x + 0.42, z - 0.03)], y - 0.03, 0.05, "magenta", r=0.01)
    for s in (-1, 1):
        b.box((x + s * 0.36, y - 0.035, z - 0.72), (0.04, 0.02, 1.36), "gold", r=0)
    kit.skull(b, (x, y - 0.06, z - 0.58), 0.46, bone="bone", eyes="pink", depth=0.3, bones="gold")


def _rack(b, x, y):
    """Стойка приборов."""
    floor = kit.FLOOR
    b.box((x, y, floor + 1.1), (0.82, 0.6, 2.2), "metal", r=0.07)
    for i in range(5):
        z = floor + 0.3 + i * 0.4
        b.box((x, y - 0.3, z), (0.68, 0.06, 0.32), "grey", r=0.03)
        if i % 2:
            b.box((x - 0.1, y - 0.335, z), (0.38, 0.03, 0.18), "screen_violet", r=0.01)
            for k in range(4):
                b.box((x - 0.23 + 0.085 * k, y - 0.355, z - 0.02), (0.045, 0.02, 0.05 + 0.03 * ((k * 3 + i) % 4)), "pink", r=0)
        else:
            for k in range(3):
                b.ball((x - 0.2 + 0.16 * k, y - 0.34, z), 0.08, ("green_glow", "amber", "cyan")[(k + i) % 3], seg=8)
        b.cyl((x + 0.24, y - 0.34, z), 0.055, 0.06, "brass", axis="Y", seg=10, bevel=0.01)


def build(ctx):
    b, floor = ctx.b, kit.FLOOR
    kit.room(b, ctx.size, "comms", "violet_glow")
    # Главный экран: волна сигнала и собеседники.
    y = 1.68
    kit.screen(b, (0.1, y, 2.18), 2.1, 1.35, "screen_violet", "light_metal", depth=0.2)
    front = y - 0.13
    b.tube([(-0.78 + 0.11 * i, front, 1.78 + 0.13 * math.sin(i * 1.25) * (0.35 + abs(math.sin(i * 0.5)))) for i in range(17)], 0.025, "cyan", seg=5)
    for i, color in enumerate(("pink", "amber", "green_glow")):   # лица соклановцев
        x = 0.1 + (i - 1) * 0.6
        b.ring((x, front, 2.4), 0.22, 0.025, color, seg=24, tube_seg=5)
        b.ball((x, front, 2.44), (0.17, 0.05, 0.17), color, seg=10)
        b.ball((x, front, 2.29), (0.27, 0.05, 0.14), color, seg=10)
    _desk(b)
    _dish(b, -1.55, 0.35)
    _rack(b, 1.72, 1.3)
    _banner(b, -1.5, 1.72, 2.78)
    # Табурет.
    b.lathe((0.1, -0.45, floor), [(0, 0), (0.28, 0), (0.28, 0.05), (0.07, 0.1), (0.07, 0.42), (0.27, 0.46), (0.3, 0.52), (0.27, 0.6), (0, 0.62)], ["steel"] * 5 + ["sail"] * 3, seg=18)
    # Ящик с рациями и бухта кабеля.
    kit.crate(b, (1.65, -0.75, floor), 0.66, -14, "comms_back")
    b.box((1.62, -0.78, floor + 0.86), (0.2, 0.14, 0.4), "yellow", r=0.05)
    b.box((1.62, -0.86, floor + 0.93), (0.13, 0.03, 0.12), "screen", r=0.01)
    b.tube([(1.68, -0.76, floor + 1.02), (1.68, -0.76, floor + 1.3)], 0.018, "steel", seg=6, balls=True)
    for i in range(3):
        b.ring((-1.55, -0.95, floor + 0.05 + 0.08 * i), 0.3 - 0.015 * i, 0.045, ("dark", "violet_glow", "dark")[i], axis="Z", seg=24)
    kit.entry(b, ctx.room["entry"], "violet_glow")
