"""Тумба штурвала с компасом. Само колесо: parts/wheel.py."""
import math


def build(ctx):
    b, lay = ctx.b, ctx.layout
    ax, ay, az = lay.WHEEL["axis"]
    base = 0.03
    with b.at((ax, ay, 0), (0, 0, -90)):   # местный +Y к окну, -Y к игроку
        y = 0.27
        b.cyl((0, y, base + 0.04), 0.32, 0.09, "cab_brass", seg=32, bevel=0.025)
        b.ring((0, y, base + 0.085), 0.27, 0.016, "cyan", axis="Z", seg=32, tube_seg=6)
        b.lathe((0, y, base + 0.07), [(0, 0), (0.21, 0), (0.17, 0.08), (0.125, 0.2), (0.125, az - 0.34), (0.165, az - 0.22), (0.165, az + 0.03), (0.14, az + 0.06), (0, az + 0.06)],
                ["cab_beam"] * 4 + ["cab_brass"] + ["cab_wood_b"] + ["cab_brass"] * 2, seg=24)
        b.cyl((0, 0.13, az), 0.055, 0.17, "cab_gold", axis="Y", seg=14, bevel=0.01)   # ось до колеса
        b.cyl((0, 0.115, az), 0.09, 0.05, "cab_brass", axis="Y", seg=18, bevel=0.012)
        # Компас на тумбе.
        top = base + 0.07 + az + 0.06
        b.cyl((0, y, top + 0.03), 0.12, 0.08, "cab_gold", seg=20, bevel=0.015)
        b.ball((0, y, top + 0.075), (0.19, 0.19, 0.13), "cyan", seg=16)
        # Рычаги тяги по бокам.
        for s, color in ((-1, "pink"), (1, "amber")):
            b.box((s * 0.19, y, az - 0.06), (0.10, 0.16, 0.14), "cab_brass", r=0.025)
            b.tube([(s * 0.21, y, az), (s * 0.27, y - 0.02, az + 0.2)], 0.015, "steel", seg=6)
            b.ball((s * 0.27, y - 0.02, az + 0.22), 0.07, color, seg=10)
