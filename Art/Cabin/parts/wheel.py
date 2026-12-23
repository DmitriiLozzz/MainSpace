"""Колесо штурвала. Ноль на оси, ось вращения вдоль X: игра крутит его сама."""
import math


def build(ctx):
    b, lay = ctx.b, ctx.layout
    r, reach = lay.WHEEL["radius"], lay.WHEEL["reach"]
    with b.at((0, 0, 0), (0, 0, -90)):
        b.ring((0, 0, 0), r, 0.040, "cab_wood_b", seg=40, tube_seg=8)
        b.ring((0, -0.018, 0), r * 0.985, 0.032, "gold", seg=40, tube_seg=6)
        b.ring((0, -0.012, 0), r * 0.66, 0.015, "cyan", seg=36, tube_seg=6)
        b.cyl((0, 0, 0), 0.10, 0.10, "gold", axis="Y", seg=24, bevel=0.02)
        b.cyl((0, -0.052, 0), 0.066, 0.03, "cab_red", axis="Y", seg=20, bevel=0.01)
        b.ball((0, -0.064, 0), (0.09, 0.05, 0.09), "pink", seg=14)
        for i in range(8):
            a = math.radians(45 * i)
            c, s = math.cos(a), math.sin(a)
            spot = lambda q: (q * c, 0, q * s)
            b.tube([spot(0.08), spot(r)], 0.021, "cab_wood_b", seg=8)
            b.ball((r * c, -0.045, r * s), 0.034, "gold", seg=8)
            b.tube([spot(r + 0.03), spot(r + 0.055)], 0.021, "gold", seg=8)
            b.tube([spot(r + 0.05), spot(reach - 0.028)], 0.027, "cab_wood", seg=8)
            b.ball(spot(reach - 0.030), 0.060, "cab_wood", seg=8)
