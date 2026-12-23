"""Moon poppy: a calm dreamer with a pale moon face in two rows of violet petals."""
from lib.face import Surface, eye, eyelid
from lib.motion import TAU, Clip, common, pulse, track
from lib.plant import Plant
from lib.shapes import *

NIGHT, VIOLET, LILAC, MIST = "#2a0b52", "#7a35c9", "#b07cf0", "#e9d8ff"
MOON, MOON_SHADE = "#fbeec2", "#cfa3b0"
STEM, STEM_DARK, STEM_LIGHT = "#2f7d4f", "#12463f", "#8fce74"

FACE = vec(7, 0, 66)
PIVOT = (0, 0, 62)
TILT = 14  # The flower looks a little up, into the battle camera.


def leaf_color(part):
    vein = np.exp(-(part.u / 0.13) ** 2)
    c = ramp(part.t, (0, STEM_DARK), (0.35, STEM), (0.85, "#5cae5c"), (1, STEM_LIGHT))
    c = mix(c, STEM_LIGHT, 0.45 * vein + 0.3 * smooth(0.75, 1, np.abs(part.u)))
    return mix(c, STEM_DARK, 0.45 * (part.side < 0))


def petal_color(deep, main, light, rim):
    def color(part):
        c = ramp(part.t, (0, NIGHT), (0.22, deep), (0.6, main), (0.9, light), (1, rim))
        c = mix(c, rim, 0.55 * smooth(0.7, 1.0, np.abs(part.u)) * smooth(0.25, 0.6, part.t))
        # Fine darker veins run from the middle, as on a real poppy.
        c = mix(c, deep, 0.35 * smooth(0.75, 0.1, part.t) * (0.5 + 0.5 * np.cos(part.u * 9)))
        return mix(c, deep, 0.4 * (part.side < 0))
    return color


def make():
    plant = Plant("MoonPoppy", "Лунный мак", 1)
    line = [(0, 0, 0), (-3, 0, 14), (-5, 0, 30), (-6, 0, 46), (-3, 0, 60), (3, 0, 66)]
    plant.bone("body_01", (0, 0, 4), (-5, 0, 28))
    plant.bone("body_02", (-5, 0, 28), (-5.5, 0, 50))
    plant.bone("head", (-5.5, 0, 50), (-3, 0, 76))
    spine = ((0.1, "body_01"), (0.5, "body_02"), (0.85, "head"))

    stem = tube(line, profile((0, 7.5), (0.1, 6), (0.3, 4.4), (0.7, 3.9), (0.9, 5.5), (1, 8)), 12, 13, section=lambda a, t: 1 + 0.06 * np.cos(a * 6))
    stem.paint(lambda p: mix(ramp(p.t, (0, STEM_DARK), (0.3, STEM), (0.75, "#58aa5a"), (1, STEM)), STEM_LIGHT, 0.25 * (0.5 + 0.5 * np.cos(p.u * 6))))
    plant.add(stem.ground().bind(*spine))
    # Roots to stand and to step on.
    for i, yaw in enumerate(fan(5, 36)):
        way = polar(yaw, 0)
        tip = 17 if i != 2 else 14
        root = tube([(0, 0, 8.5), way * 6.5 + [0, 0, 6.2], way * 12 + [0, 0, 2.6], way * tip + [0, 0, 2.2]], lambda t: profile((0, 4), (0.4, 3.4), (1, 2.2))(t) * round_ends(0, 0.18)(t), 8, 8, up=UP)
        root.paint(lambda p: ramp(p.t, (0, STEM), (0.5, STEM_DARK), (1, "#0e3038")))
        plant.add(root.ground().bind("body_01"))

    # Leaves hang like wide sleeves and lift at the ends.
    shape = profile((0, 0.28), (0.15, 0.45), (0.55, 1.0), (0.8, 0.72), (1, 0))
    toothed = lambda x, t: 1.3 * np.sin(t * 34) * np.abs(x) ** 3 * smooth(1, 0.8, t)
    leaf = blade((-5, 2, 27), polar(74, 40), unit(polar(74, 130) + vec(0.9, 0, 0)), 46, 23, shape, 1.6, bend=lambda t: -105 * t + 95 * t ** 3, cup=0.2, twist=12, across=6, rings=11, edge=toothed, ripple=0.8, waves=2)
    plant.bone_pair("arm_l_01", (-5, 2, 27), leaf.p[np.abs(leaf.t - 0.4) < 0.08].mean(axis=0), "body_02")
    plant.bone_pair("arm_l_02", leaf.p[np.abs(leaf.t - 0.4) < 0.08].mean(axis=0), leaf.p[leaf.t.argmax()], "arm_l_01")
    plant.add_pair(leaf.paint(leaf_color).bind((0, "body_02"), (0.15, "arm_l_01"), (0.3, "arm_l_01"), (0.6, "arm_l_02")))

    # The flower, modelled straight and then tilted up.
    head = []
    calyx = tube([(-7, 0, 66), (-2, 0, 66), (3, 0, 66)], lambda t: profile((0, 9), (0.4, 12), (1, 13))(t) * round_ends(0.4)(t), 14, 7, up=UP)
    head.append(calyx.paint(lambda p: ramp(p.t, (0, STEM), (1, STEM_DARK))))
    big = petal_tip(profile((0, 0.32), (0.3, 0.72), (0.65, 1.0), (1, 1.0)), 0.62)
    for ring, (count, x, start, lean, length, width, bend, colors) in enumerate((
            (6, -1, 0, 14, 31, 34, -14, ("#43128a", "#6a2bbd", "#9558e0", "#cda6ff")),
            (6, 5, 30, 34, 23, 24, -16, ("#5c1fa8", "#9550e6", LILAC, MIST)))):
        for i, a in enumerate(fan(count, start)):
            r = np.radians(a)
            out = vec(0, np.sin(r), np.cos(r))
            way = out * np.cos(np.radians(lean)) + FORWARD * np.sin(np.radians(lean))
            size = 1 + 0.05 * np.cos(i * 2.4)
            petal = blade(vec(x, 0, 66) + out * 7, way, FORWARD, length * size, width, big, 1.5, bend=lambda t, b=bend: b * t - 70 * np.clip(t - 0.55, 0, 1) ** 1.5,
                          cup=0.22, twist=13, ripple=0.9, waves=1.6, phase=i * 1.9, across=6, rings=9, crowd=1.7)
            petal.paint(petal_color(*colors), glow=lambda p: 0.12 * smooth(0.7, 1, p.t) * (p.side >= 0))
            head.append(petal)
            # Each petal has a bone: the flower breathes, shuts and bursts open.
            name = f"petal_{ring * 6 + i + 1:02d}"
            root, tip = (rotate(q, LEFT, -TILT, PIVOT) for q in (vec(x, 0, 66) + out * 7, petal.p[petal.t.argmax()]))
            plant.bone(name, root, tip, "head")
            petal.bind((0.05, "head"), (0.3, name))
    face = ball(FACE, (11, 16.5, 16), 20, 12, pole=UP)
    # Only the front is a face: the back shows when the petals shut and must look like a part of the flower.
    front = lambda p: smooth(4.5, 8, p.p[:, 0])
    head.append(face.paint(lambda p: mix("#4a1a8c", mix(mix("#f3d9b4", "#fff8dc", smooth(52, 74, p.p[:, 2])), MOON_SHADE, 0.75 * smooth(13, 7, p.p[:, 0])), front(p)),
                           glow=lambda p: 0.14 * front(p)))
    skin = Surface(face)
    # Glowing stamens frame the face like a halo.
    for i, a in enumerate(np.radians(fan(14))):
        out = vec(0, np.sin(a), np.cos(a))
        root, tip = vec(6, 0, 66) + out * 14, vec(15 + (i % 2) * 1.5, 0, 66) + out * (20 + (i % 2) * 1.6)
        head.append(tube([root, (root + tip) / 2 + out * 1.2, tip], 0.45, 3, 3, ends=0).paint("#c79bff", 0.2))
        head.append(ball(tip, (1.5, 1.5, 1.5), 6, 5).paint("#ffe58a", 0.6))

    spot, size = FACE + vec(5.2, 7.3, 0.3), vec(6.5, 5.8, 6.7)
    for side, flip in (("l", 1), ("r", -1)):
        c = spot * [1, flip, 1]
        head += eye(c, size, side, iris="#5a2bb8", iris_low="#c9a2ff", look=(-flip * 3, -3), iris_angle=52, pupil_angle=30)
        head.append(eyelid(c, size, side, lambda p: ramp(p.t, (0, "#a77fd6"), (0.5, "#d3b6e6"), (1, MOON)), edge=20, roll=-9, rim="#3a1766"))
        head.append(skin.spot((flip * 11.2, 58.6), (3.0, 1.8), lift=0.35).paint(lambda p: ramp(p.t, (0, "#ff9fb8"), (1, "#fbe3cd"))))
        # A long lash at the outer corner.
        lash = c + vec(2.4, flip * 5.4, 1.6)
        head.append(cone(lash, vec(0.1, flip, 0.35), 4.2, 0.75, 4, bend=(0, 0, 1.3)).paint("#3a1766"))
    smile = skin.patch(lambda k: (-3.2 + 6.4 * k, 55.8 + 1.7 * (2 * k - 1) ** 2), lambda k: 0.1 + 0.55 * float(np.sin(np.pi * k) ** 0.5), rings=9, lift=0.35)
    head.append(smile.paint("#7a2f5e"))
    # Crescent on the forehead.
    moon = skin.patch(lambda k: (4.2 * np.cos(np.pi * (1.12 + 0.76 * k)), 79.4 + 4.2 * np.sin(np.pi * (1.12 + 0.76 * k))), lambda k: 0.05 + 1.25 * float(np.sin(np.pi * k)), rings=10, lift=0.45)
    head.append(moon.paint("#8d4fe0", 0.35))
    for part in head:
        part.turn(LEFT, -TILT, PIVOT)
        plant.add(part if part.weights else part.bind("head"))
    plant.eye_bones(rotate(spot, LEFT, -TILT, PIVOT), 5, close=84, tilt=-9)
    return plant


def dream(pose, t):
    """Slow and dreamy: the flower turns after something unseen, the petals breathe."""
    beat = TAU * t / 2.0
    pose.turn("body_01", roll=2 * np.sin(beat))
    pose.turn("head", yaw=5 * np.sin(beat - 0.8), roll=3 * np.sin(beat - 0.4))
    pose.arms(lift=5 * np.sin(beat - 0.9))


def radiance(pose, t):
    """Shuts like a bud, gathers the light and bursts open towards the enemy."""
    gather = track((0, 0), (0.19, 1), (0.23, 1), (0.30, 0), (0.9, 0))(t)
    burst = track((0, 0), (0.22, 0), (0.30, 1), (0.42, 0.85), (0.9, 0))(t)
    for i in range(1, 13):
        inner = i > 6
        late = 0.012 * (i % 3) * pulse(t, 0.4, 0.9)
        pose.fold(f"petal_{i:02d}", (34 if inner else 44) * gather - (22 if inner else 30) * burst + 40 * late * burst)
    pose.turn("body_01", pitch=-5 * gather + 7 * burst)
    pose.turn("body_02", pitch=-13 * gather + 17 * burst)
    pose.move("body_02", z=-4 * gather + 3 * burst)
    pose.turn("head", pitch=16 * gather - 20 * burst)
    pose.move("head", x=6 * burst)
    pose.lids(0.95 * gather - 0.16 * burst)
    pose.arms(lift=-20 * gather + 30 * burst, forward=24 * gather - 16 * burst)
    pose.arms(lift=-14 * gather + 22 * burst, joint="02")


def clips():
    usual = common()
    return {"idle": usual["idle"].plus(dream), "attack": Clip(0.9, radiance, hit=0.3)}
