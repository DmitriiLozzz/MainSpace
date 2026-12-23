"""Колесо штурвала. Ноль на оси, ось вращения вдоль X: игра крутит его сама."""
import math


def build(ctx):
    b, lay = ctx.b, ctx.layout
    r, reach = lay.WHEEL["radius"], lay.WHEEL["reach"]
    with b.at((0, 0, 0), (0, 0, -90)):
        b.ring((0, 0, 0), r, 0.050, "cab_wood_b", seg=40, tube_seg=8)
        b.ring((0, -0.024, 0), r * 0.985, 0.038, "cab_gold", seg=40, tube_seg=6)
        b.ring((0, -0.030, 0), r * 0.62, 0.017, "cyan", seg=36, tube_seg=6)
        b.cyl((0, 0, 0), 0.115, 0.11, "cab_gold", axis="Y", seg=24, bevel=0.02)
        b.cyl((0, -0.055, 0), 0.080, 0.03, "cab_red", axis="Y", seg=20, bevel=0.01)
        b.ball((0, -0.066, 0), (0.115, 0.05, 0.115), "pink", seg=14)
        for i in range(8):
            a = math.radians(45 * i)
            c, s = math.cos(a), math.sin(a)
            spot = lambda q: (q * c, 0, q * s)
            b.tube([spot(0.08), spot(r)], 0.028, "cab_wood_b", seg=8)
            b.ball((r * c, -0.056, r * s), 0.040, "cab_gold", seg=8)
            b.tube([spot(r + 0.03), spot(r + 0.062)], 0.028, "cab_gold", seg=8)
            b.tube([spot(r + 0.05), spot(reach - 0.028)], 0.031, "cab_beam", seg=8)
            b.ball(spot(reach - 0.037), 0.074, "cab_beam", seg=8)
