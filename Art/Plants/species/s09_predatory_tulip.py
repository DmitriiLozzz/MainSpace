"""Predatory tulip: a hungry schemer, a bud that opens into a toothy maw on a snake-like stem."""
from lib.face import Surface, eye, eyelid
from lib.motion import TAU, Clip, common, pulse, track
from lib.plant import Plant
from lib.shapes import *

WINE, CRIMSON, SCARLET, FLAME = "#5a0424", "#c20d35", "#f03a4a", "#ffb25e"
MAW, MAW_DEEP, TONGUE = "#8a0f35", "#1c0312", "#ff6f91"
STEM, STEM_DARK, STEM_LIGHT = "#3d8f3c", "#134a34", "#b6dc58"

HINGE = vec(-15, 0, 64)
LENGTH = 47.0
half_width = profile((0, 9), (0.18, 19), (0.42, 22.5), (0.7, 18), (0.9, 8.5), (1, 0.8))
depth = profile((0, 10), (0.2, 18), (0.45, 19.5), (0.72, 14), (0.92, 6), (1, 0.8))


def jaw(up, lift, curl):
    """Half of the bud as a thick bowl. Modelled along +X from the hinge, then opened by `lift` degrees."""
    t = 1 - (1 - np.linspace(0, 1, 13)) ** 1.15
    across = 14
    a = np.linspace(-1, 1, across + 1) * np.pi / 2
    rows = []
    for k in t:
        w, d = half_width(k), depth(k) * (1 if up > 0 else 0.72)
        shell = 2.6 * (1 - 0.6 * k)
        outer = np.stack([np.full(across + 1, k * LENGTH), w * np.sin(a), d * np.cos(a) ** 0.85], axis=-1)
        inner = np.stack([np.full(across + 1, k * LENGTH), max(w - shell, 0.1) * np.sin(a), max(d - shell * 1.2, 0.1) * np.cos(a) ** 0.85 + 0.4], axis=-1)
        # A petal midrib gives the bud its tulip edges.
        outer[:, 2] += 1.6 * np.exp(-(a / 0.3) ** 2) * smooth(0, 0.3, k)
        row = np.vstack([outer, inner[::-1]])
        row[:, 2] += curl * smooth(0.55, 1, k) ** 1.5
        rows.append(row)
    rows[-1][:] = rows[-1].mean(axis=0)
    rows = np.array(rows) * [1, 1, up]
    side = np.concatenate([np.ones(across + 1), -np.ones(across + 1)])
    u = np.concatenate([np.sin(a), np.sin(a[::-1])])
    part = loft(rows, t, u, side)
    part.paint(lambda p: np.where(p.side[:, None] >= 0, jaw_out(p), jaw_in(p)))
    return part.turn(LEFT, -lift).move(HINGE)


def jaw_out(p):
    c = ramp(p.t, (0, "#7c0a2e"), (0.3, CRIMSON), (0.72, SCARLET), (0.92, "#ff7a4e"), (1, FLAME))
    c = mix(c, WINE, 0.45 * np.exp(-((np.abs(p.u) - 0.45) / 0.16) ** 2) * smooth(1, 0.5, p.t))
    return mix(c, FLAME, 0.7 * smooth(0.88, 1, np.abs(p.u)) * smooth(0.1, 0.4, p.t))


def jaw_in(p):
    c = ramp(p.t, (0, MAW_DEEP), (0.35, "#3d0620"), (0.8, MAW), (1, "#d8405a"))
    return mix(c, "#e8566a", 0.6 * smooth(0.9, 1, np.abs(p.u)))


def leaf_color(part):
    vein = np.exp(-(part.u / 0.14) ** 2)
    c = ramp(part.t, (0, STEM_DARK), (0.35, STEM), (0.85, "#78bb45"), (1, STEM_LIGHT))
    c = mix(c, STEM_LIGHT, 0.4 * vein + 0.35 * smooth(0.75, 1, np.abs(part.u)))
    return mix(c, STEM_DARK, 0.45 * (part.side < 0))


def make():
    plant = Plant("PredatoryTulip", "Хищный тюльпан", 9)
    line = [(4, 0, 0), (-3, 0, 12), (-13, 0, 25), (-13, 0, 37), (-10, 0, 45), (-14, 0, 51), (-16, 0, 59)]
    plant.bone("body_01", (0, 0, 4), (-13, 0, 26))
    plant.bone("body_02", (-13, 0, 26), (-8, 0, 46))
    plant.bone("head", (-8, 0, 46), (-6, 0, 72))
    spine = ((0.1, "body_01"), (0.45, "body_02"), (0.8, "head"))
    stem = tube(line, profile((0, 8), (0.12, 6.4), (0.4, 5.4), (0.75, 5), (0.9, 6), (1, 5.5)), 12, 16, ends=0.3)
    stem.paint(lambda p: mix(ramp(p.t, (0, STEM_DARK), (0.3, STEM), (0.7, "#62ab41"), (1, "#3b7a36")), STEM_LIGHT, 0.6 * smooth(0.4, 1, np.cos(p.u)) * smooth(0.1, 0.4, p.t)))
    plant.add(stem.ground().bind(*spine))
    for i, yaw in enumerate(fan(5, 36)):
        way, base = polar(yaw, 0), vec(2, 0, 0)
        root = tube([base + [0, 0, 8.5], base + way * 7 + [0, 0, 6.8], base + way * 13 + [0, 0, 2.6], base + way * (18.5 - i % 2) + [0, 0, 2.1]],
                    lambda t: profile((0, 4.4), (0.4, 3.7), (1, 1.9))(t) * round_ends(0, 0.18)(t), 8, 8, up=UP)
        plant.add(root.ground().paint(lambda p: ramp(p.t, (0, STEM), (0.5, STEM_DARK), (1, "#0f3a34"))).bind("body_01"))

    # Long leaves raised like claws ready to grab.
    shape = profile((0, 0.4), (0.2, 0.7), (0.45, 1.0), (0.75, 0.6), (1, 0))
    leaf = blade((-9, 3, 16), polar(80, 22), polar(80, 112), 50, 17, shape, 1.8, bend=lambda t: 50 * smooth(0, 0.6, t) - 190 * np.clip(t - 0.5, 0, 1) ** 1.2, cup=0.42, twist=-15, sway=30, across=6, rings=12)
    middle = leaf.p[np.abs(leaf.t - 0.45) < 0.08].mean(axis=0)
    plant.bone_pair("arm_l_01", (-9, 3, 16), middle, "body_02")
    plant.bone_pair("arm_l_02", middle, leaf.p[leaf.t.argmax()], "arm_l_01")
    plant.add_pair(leaf.paint(leaf_color).bind((0, "body_01"), (0.15, "arm_l_01"), (0.35, "arm_l_01"), (0.62, "arm_l_02")))

    # The maw.
    upper, lower = jaw(1, 25, 4), jaw(-1, -17, 3)
    plant.bone("jaw_upper", HINGE, rotate(HINGE + [LENGTH, 0, 0], LEFT, -25, HINGE), "head")
    plant.bone("jaw_lower", HINGE, rotate(HINGE + [LENGTH, 0, 0], LEFT, 17, HINGE), "head")
    palate = Surface(upper)
    plant.add(upper.bind("jaw_upper"), lower.bind("jaw_lower"))
    throat = ball(HINGE + [3, 0, 0], (12, 17.5, 15), 14, 9, pole=LEFT).paint(lambda p: mix(WINE, MAW_DEEP, smooth(-14, -8, p.p[:, 0])))
    plant.add(throat.bind("head"))
    tongue = blade(HINGE + [8, 0, -5], polar(0, -8), UP, 34, 15, profile((0, 0.7), (0.5, 0.95), (0.8, 0.85), (0.95, 0.5), (1, 0.25)), 5, bend=lambda t: -20 * t + 75 * t ** 3, cup=0.12, across=6, rings=9)
    tongue.paint(lambda p: mix(ramp(p.t, (0, "#7a1238"), (0.5, "#e0476f"), (1, TONGUE)), "#a81f4b", 0.6 * np.exp(-(p.u / 0.15) ** 2)))
    plant.add(tongue.bind("jaw_lower"))

    # Teeth stand on the rims: large fangs in front, small ones behind.
    for up, lift, curl, places in ((1, 25, 4, (0.34, 0.5, 0.65, 0.79, 0.91)), (-1, -17, 3, (0.42, 0.575, 0.72, 0.855))):
        for i, k in enumerate(places):
            for flip in (1, -1):
                size = (7.5, 8.5, 10, 13, 8)[i] if up > 0 else (7, 8.5, 11, 8)[i]
                base = vec(k * LENGTH, flip * (half_width(k) - 0.9 - 2.2 * smooth(0.6, 0.92, k)), up * (curl * smooth(0.55, 1, k) ** 1.5 + 1.0))
                way = vec(0.12 if up > 0 else -0.12, -flip * 0.16, -up)
                tooth = cone(base, way, size, size * 0.24, 6, bend=(-1.2, -flip * 0.8, 0)).turn(LEFT, -lift).move(HINGE)
                tooth.paint(lambda p: ramp(p.t, (0, "#e8c48a"), (0.4, "#fff4d8"), (1, "#ffffff")))
                tooth.occlusion = 0.4
                plant.add(tooth.bind("jaw_upper" if up > 0 else "jaw_lower"))

    # Loose petals behind the jaws keep the tulip in the silhouette.
    outer = profile((0, 0.4), (0.35, 0.95), (0.6, 1.0), (0.85, 0.6), (1, 0))
    for i, (yaw, pitch, length, width, bend) in enumerate(((180, 66, 38, 31, 0), (112, 30, 40, 29, 42), (-112, 30, 40, 29, 42), (118, -30, 31, 24, 42), (-118, -30, 31, 24, 42))):
        way = polar(yaw, pitch)
        petal = blade(HINGE + [2, 0, 0] + way * 7, way, polar(yaw, pitch - 90) if i == 0 else FORWARD, length, width, outer, 1.6, bend=bend if i else 25, cup=0.3, ripple=1.0, waves=1.3, phase=i, across=6, rings=8)
        petal.paint(lambda p: mix(mix(ramp(p.t, (0, WINE), (0.4, "#a00a30"), (0.8, "#e02c44"), (1, FLAME)), FLAME, 0.5 * smooth(0.8, 1, np.abs(p.u)) * smooth(0.2, 0.6, p.t)), WINE, 0.35 * (p.side < 0)))
        name = f"petal_0{i + 1}"
        plant.bone(name, HINGE + way * 7, petal.p[petal.t.argmax()], "head")
        plant.add(petal.bind((0, "head"), (0.3, name)))

    # Eyes sit on the upper jaw and move with it.
    spot, size = vec(4.5, 10.4, 94), vec(7.9, 7.7, 7.9)
    plant.eye_bones(spot, 8, "jaw_upper", close=90, tilt=22)
    for side, flip in (("l", 1), ("r", -1)):
        c = spot * [1, flip, 1]
        plant.add(palate.tuck(p) for p in eye(c, size, side, iris="#7fae12", iris_low="#f6f05a", look=(-flip * 4, -4), iris_angle=50, pupil_angle=36, slit=0.42, glow=0.15))
        plant.add(eyelid(c, size, side, lambda p: ramp(p.t, (0, SCARLET), (1, "#8d0a30")), edge=32, roll=22, rim=WINE, back=235, rings=8))
        plant.add(palate.tuck(eyelid(c, size, side, "#a80c32", edge=48, roll=4, lower=True, rim=WINE, bone="jaw_upper", grow=1.07, back=222)))
    return plant


def snake(pose, t):
    """Sways like a cobra, licks its lips: the maw slowly closes and opens again."""
    beat = TAU * t / 2.0
    pose.turn("body_01", roll=3 * np.sin(beat))
    pose.turn("body_02", roll=-5 * np.sin(beat - 0.5), yaw=6 * np.sin(beat - 0.9))
    pose.turn("head", roll=4 * np.sin(beat - 1.2), yaw=-7 * np.sin(beat - 1.4))
    chew = (1 - np.cos(beat)) / 2
    pose.turn("jaw_upper", pitch=13 * chew)
    pose.turn("jaw_lower", pitch=-7 * chew)


def bite(pose, t):
    """Draws the head back with the maw wide open, darts forward and snaps it shut."""
    dart = track((0, 0), (0.18, -1), (0.30, 1), (0.44, 0.92), (0.72, -0.12), (0.9, 0))(t)
    back, ahead = max(-dart, 0), max(dart, 0)
    pose.turn("body_01", pitch=17 * ahead - 7 * back)
    pose.turn("body_02", pitch=40 * ahead - 26 * back)
    pose.move("body_02", x=5 * ahead - 2 * back, z=-3 * back)
    pose.turn("head", pitch=-44 * ahead + 20 * back)
    pose.move("head", x=7 * ahead)
    # Shuts exactly at the moment of the hit, then tugs.
    shut = track((0, 0), (0.18, -0.55), (0.25, -0.5), (0.30, 1), (0.50, 1), (0.70, 0.1), (0.9, 0))(t)
    pose.turn("jaw_upper", pitch=22 * shut)
    pose.turn("jaw_lower", pitch=-15 * shut)
    pose.turn("head", yaw=track((0, 0), (0.31, 0), (0.37, 9), (0.43, -9), (0.49, 5), (0.6, 0), (0.9, 0))(t))
    pose.arms(forward=42 * ahead - 22 * back, lift=16 * back - 6 * ahead)
    pose.arms(forward=22 * ahead, joint="02")
    pose.lids(0.3 * back + 0.22 * ahead)
    for i in range(1, 6):
        pose.fold(f"petal_0{i}", track((0, 0), (0.18, 14), (0.31, -24), (0.55, 6), (0.9, 0))(t))


def clips():
    usual = common()
    return {"idle": usual["idle"].plus(snake), "attack": Clip(0.9, bite, hit=0.3)}
