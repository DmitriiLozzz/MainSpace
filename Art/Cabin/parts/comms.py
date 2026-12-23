"""Рация клана: пульт с микрофоном и трубкой, большой экран с чатом, тарелка антенны."""
import math

from shiplib import kit
from shiplib.shapes import rounded_rect


def _bubble(b, x, z, w, h, y, color, side):
    """Облачко сообщения с хвостиком и строками текста."""
    shape = [(x + u, z + v) for u, v in rounded_rect(w, h, 0.035, 3)]
    b.plate(shape, y, 0.014, color, r=0)
    tail = x + side * (w / 2 - 0.05)
    b.plate([(tail - 0.028, z - h / 2 + 0.006), (tail + side * 0.045, z - h / 2 - 0.045), (tail + 0.028, z - h / 2 + 0.006)], y, 0.014, color, r=0)
    for i in range(3):
        b.ball((x + (i - 1) * 0.065, y - 0.004, z), (0.036, 0.016, 0.036), "space", seg=8)


def _face(b, x, z, y, color):
    """Соклановец в кружке."""
    b.ring((x, y, z), 0.095, 0.012, color, seg=22, tube_seg=5)
    b.ball((x, y, z + 0.02), (0.076, 0.02, 0.076), color, seg=10)
    b.ball((x, y, z - 0.047), (0.118, 0.02, 0.06), color, seg=10)


def _dish(b, x, y, z):
    b.cyl((x, y, z + 0.03), 0.06, 0.08, "cab_brass", seg=12, bevel=0.015)
    b.tube([(x, y, z + 0.05), (x, y, z + 0.16)], 0.018, "steel", seg=8)
    with b.at((x, y - 0.01, z + 0.19), (-20, 0, 25), 0.26):
        b.lathe((0, 0, 0), [(0, -0.04), (0.35, 0.06), (0.6, 0.28), (0.66, 0.36), (0.6, 0.36), (0.33, 0.14), (0, 0.06)], ["steel", "steel", "cab_gold", "cab_gold", "bone", "bone"], axis="Y", rot=(180, 0, 0), seg=24)
        for a in (90, 210, 330):
            b.tube([(0.5 * math.cos(math.radians(a)), -0.28, 0.5 * math.sin(math.radians(a))), (0, -0.56, 0)], 0.03, "steel", seg=5)
        b.ball((0, -0.58, 0), 0.2, "pink", seg=12)


def build(ctx):
    b, lay = ctx.b, ctx.layout
    place = lay.COMMS
    w = place["width"]
    with b.at((*place["center"], 0), (0, 0, place["turn"] - 90)):
        # Тумба.
        b.box((0, 0.04, 0.41), (w - 0.10, 0.52, 0.82), "cab_violet", r=0.03)
        b.box((0, -0.225, 0.42), (0.62, 0.04, 0.46), "comms_wall", r=0.02)
        for i in range(4):   # решётка динамика
            b.box((0, -0.25, 0.28 + 0.09 * i), (0.48, 0.02, 0.035), "cab_gold", r=0.008)
        for x in (-0.42, 0.42):
            b.cyl((x, -0.225, 0.56), 0.055, 0.05, "cab_gold", axis="Y", seg=14, bevel=0.01)
            b.cyl((x, -0.225, 0.34), 0.055, 0.05, "cab_gold", axis="Y", seg=14, bevel=0.01)
        # Наклонный пульт.
        b.box((0, 0.05, 0.86), (w, 0.62, 0.08), "cab_beam", r=0.025)
        with b.at((0, -0.09, 0.96), (24, 0, 0)):
            b.box((0, 0, 0), (w - 0.06, 0.40, 0.10), "steel", r=0.035)
            for i in range(5):
                b.box((-0.13 + 0.11 * i, -0.115, 0.055), (0.08, 0.08, 0.04), ("pink", "cyan", "amber", "green_glow", "pink")[i], r=0.014)
            for i in range(3):
                b.cyl((-0.10 + 0.15 * i, 0.06, 0.07), 0.05, 0.06, "cab_gold", seg=16, bevel=0.012)
                b.box((-0.10 + 0.15 * i, 0.08, 0.102), (0.012, 0.045, 0.008), "dark", r=0, rot=(0, 0, 30 * (i - 1)))
            # Трубка на рычаге.
            b.box((-0.38, 0.0, 0.07), (0.17, 0.32, 0.06), "cab_red", r=0.025)
            b.tube([(-0.38, -0.12, 0.135), (-0.38, 0.12, 0.135)], 0.030, "yellow", seg=10)
            for s in (-1, 1):
                b.cyl((-0.38, s * 0.135, 0.115), 0.055, 0.06, "yellow", seg=14, bevel=0.015)
        # Микрофон на гибкой ножке.
        b.cyl((0.42, -0.12, 1.02), 0.075, 0.05, "cab_gold", seg=16, bevel=0.015)
        b.tube([(0.42, -0.12, 1.02), (0.45, -0.14, 1.14), (0.42, -0.21, 1.23), (0.37, -0.26, 1.27)], 0.014, "steel", seg=8)
        with b.at((0.335, -0.285, 1.31), (-28, 18, 0)):
            b.cyl((0, 0, 0), 0.068, 0.17, "steel", seg=16, bevel=0.05)
            for z in (-0.035, 0.0, 0.035):
                b.ring((0, 0, z), 0.066, 0.008, "cab_gold", axis="Z", seg=18, tube_seg=5)
            b.ring((0, 0, -0.068), 0.050, 0.014, "pink", axis="Z", seg=16, tube_seg=5)
        # Экран.
        z, h, y = 1.68, 0.98, 0.12
        for x in (-0.36, 0.36):
            b.box((x, 0.18, 1.05), (0.10, 0.10, 0.40), "cab_gold", r=0.02)
        b.box((0, y + 0.03, z), (w, 0.13, h), "cab_beam", r=0.045)
        b.plate([(u, z + v) for u, v in rounded_rect(w - 0.12, h - 0.12, 0.06, 4)], y - 0.045, 0.04, "screen_violet", r=0)
        b.tube([(u, y - 0.045, z + v) for u, v in rounded_rect(w - 0.10, h - 0.10, 0.07, 4)], 0.016, "violet_glow", closed=True, seg=6)
        front = y - 0.055
        for i, (color, side) in enumerate((("pink", -1), ("amber", 1), ("green_glow", -1))):
            row = z + 0.30 - 0.245 * i
            _face(b, side * 0.36, row, front, color)
            _bubble(b, side * -0.03, row + 0.005, 0.44 if i != 1 else 0.50, 0.150, front, color if i else "cool_white", side)
        b.tube([(-0.42 + 0.84 * i / 24, front, z - 0.385 + 0.035 * math.sin(i * 1.25) * (0.35 + abs(math.sin(i * 0.5)))) for i in range(25)], 0.010, "cyan", seg=5)
        # Сверху: тарелка, маяк, усы антенны.
        top = z + h / 2
        _dish(b, -0.36, 0.14, top - 0.01)
        b.cyl((0.40, 0.14, top + 0.02), 0.06, 0.06, "cab_gold", seg=12, bevel=0.012)
        b.ball((0.40, 0.14, top + 0.08), (0.10, 0.10, 0.13), "amber", seg=12)
        for s in (-1, 1):
            b.tube([(0.08, 0.14, top - 0.01), (0.08 + s * 0.13, 0.14, top + 0.30)], 0.010, "steel", seg=6)
            b.ball((0.08 + s * 0.13, 0.14, top + 0.31), 0.045, "pink", seg=8)
        b.box((0.08, 0.14, top + 0.01), (0.12, 0.09, 0.05), "cab_gold", r=0.015)
