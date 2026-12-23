"""Простые растения-заглушки: стоят в горшках только в .blend и на рендерах, в FBX не попадают."""
import math

from shiplib.shapes import Builder
from shiplib.stage import place_in


def _eyes(b, y, z, gap=0.05, size=0.045):
    for s in (-1, 1):
        b.ball((s * gap, y, z), (size, size * 0.6, size * 1.25), "bone", seg=8)
        b.ball((s * gap, y - size * 0.25, z - 0.004), (size * 0.5, size * 0.35, size * 0.7), "dark", seg=6)


def _leaves(b, count=4, size=0.13, z=0.05, color="leaf_light"):
    for i in range(count):
        a = 360 * i / count + 30
        with b.at((0, 0, z), (0, 0, a)):
            b.ball((size * 0.7, 0, 0.01), (size * 1.3, size * 0.6, 0.03), color, seg=10, rot=(0, -28, 0))


def _flower(b, petal, center):
    b.tube([(0, 0, -0.02), (0.02, 0, 0.14), (0, 0, 0.27)], 0.02, "leaf", seg=8)
    _leaves(b)
    for i in range(10):
        a = 2 * math.pi * i / 10
        b.ball((0.115 * math.cos(a), 0.0, 0.33 + 0.115 * math.sin(a)), (0.115, 0.03, 0.07), petal, seg=8, rot=(0, -math.degrees(a), 0))
    b.ball((0, -0.012, 0.33), (0.17, 0.08, 0.17), center, seg=14)
    _eyes(b, -0.05, 0.345, 0.034, 0.036)


def _cactus(b):
    b.ball((0, 0, 0.19), (0.21, 0.20, 0.42), "teal", seg=16)
    for s, z in ((-1, 0.17), (1, 0.23)):
        b.tube([(s * 0.08, 0, z), (s * 0.165, 0, z + 0.01), (s * 0.17, 0, z + 0.11)], 0.036, "teal", seg=8, balls=True)
    b.ball((0, 0, 0.41), (0.10, 0.10, 0.06), "pink", seg=10)
    _eyes(b, -0.095, 0.24)


def _mushroom(b):
    b.lathe((0, 0, -0.02), [(0.055, 0), (0.05, 0.14), (0.06, 0.22), (0, 0.22)], "cream", seg=14)
    b.lathe((0, 0, 0.17), [(0, 0.01), (0.17, 0), (0.185, 0.04), (0.14, 0.13), (0.06, 0.18), (0, 0.185)], "violet_glow", seg=20)
    for x, y, z in ((-0.08, -0.12, 0.25), (0.07, -0.10, 0.29), (0.02, -0.155, 0.225)):
        b.ball((x, y, z), (0.05, 0.03, 0.045), "cool_white", seg=8)
    _eyes(b, -0.05, 0.10, 0.025, 0.032)
    _leaves(b, 3, 0.10, 0.01)


def _shooter(b):
    b.tube([(0, 0, -0.02), (0.02, 0.02, 0.12), (0, 0, 0.24)], 0.022, "leaf", seg=8)
    _leaves(b, 4, 0.14, 0.03, "leaf")
    b.ball((0, 0, 0.31), (0.22, 0.24, 0.21), "leaf_light", seg=16)
    b.cyl((0, -0.13, 0.29), 0.055, 0.10, "leaf_light", axis="Y", top=0.05, seg=14, bevel=0.015)
    b.cyl((0, -0.18, 0.29), 0.036, 0.02, "dark", axis="Y", seg=12, bevel=0.003)
    _eyes(b, -0.10, 0.365, 0.055)


def _tulip(b):
    b.tube([(0, 0, -0.02), (-0.015, 0, 0.12), (0, 0, 0.24)], 0.02, "leaf", seg=8)
    _leaves(b, 3, 0.16, 0.04)
    b.lathe((0, 0, 0.22), [(0, 0), (0.075, 0.03), (0.10, 0.10), (0.085, 0.19), (0.05, 0.17), (0, 0.12)], "magenta", seg=14)
    for i in range(5):
        a = 2 * math.pi * i / 5
        b.ball((0.075 * math.cos(a), 0.075 * math.sin(a), 0.38), (0.07, 0.07, 0.12), "pink", seg=8)
    _eyes(b, -0.085, 0.30, 0.036, 0.036)


KINDS = (lambda b: _flower(b, "yellow", "cab_beam"), _mushroom, _shooter, _cactus, _tulip, lambda b: _flower(b, "cream", "yellow"))


def add(layout):
    for i, ((x, y, z), kind) in enumerate(zip(layout.pots(), KINDS), 1):
        b = Builder(f"Plant_{i}", prefix="Dummy_")
        # Местный -Y к зрителю.
        with b.at((0, 0, 0), (0, 0, layout.GARDEN["turn"] - 90)):
            kind(b)
        place_in(b.finish((x, y, z)), "Dummies")
