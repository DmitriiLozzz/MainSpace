"""Boxing cactus: a sturdy bully in a red headband, gloves up."""
from lib.face import Surface, eye, eyelid
from lib.plant import Plant
from lib.shapes import *

DEEP, SKIN, LIGHT = "#0f5a40", "#2f9a48", "#9fd84f"
RED, RED_DARK, RED_LIGHT = "#d81f2b", "#7d0a24", "#ff6a4d"
CLOTH, CLOTH_DARK = "#fff3dc", "#d8b98f"
THORN = "#fff6d8"

RIBS = 10
TOP = 92.0
girth = profile((0, 19), (0.1, 22.5), (0.28, 25), (0.48, 23), (0.62, 24.5), (0.8, 23.5), (1, 19))
closing = round_ends(0.12, 0.3)


def ribs(angle, t):
    """Deep folds between the ribs, almost flat on the face."""
    face = smooth(0.85, 0.45, np.abs(np.arctan2(np.sin(angle), np.cos(angle)))) * smooth(0.4, 0.52, t)
    wave = np.abs(np.cos(angle * RIBS / 2)) ** 0.8
    return 1 + (wave - 0.6) * 0.17 * (1 - 0.92 * face) * smooth(0, 0.1, t) * smooth(1, 0.9, t)


def body_color(part):
    wave = np.abs(np.cos(part.u * RIBS / 2))
    face = smooth(0.9, 0.5, np.abs(np.arctan2(np.sin(part.u), np.cos(part.u)))) * smooth(0.4, 0.52, part.t)
    wave = wave * (1 - face) + 0.62 * face
    base = ramp(part.t, (0, DEEP), (0.28, "#1f7d42"), (0.65, "#3cab49"), (1, "#8ad04e"))
    c = mix(base, DEEP, 0.75 * smooth(0.55, 0.0, wave))
    return mix(c, LIGHT, 0.6 * smooth(0.7, 1.0, wave))


def glove(side_bone):
    """A boxing glove, fist forward: modelled at the origin along +X, thumb towards -Y."""
    def fist(p):
        x = p[:, 0]
        q = p.copy()
        q[:, 2] *= 1 + 0.12 * smooth(-10, 10, x)
        q[:, 2] -= 0.018 * np.clip(x, 0, None) ** 2
        # A crease under the bent fingers.
        q[:, 0] -= 2.2 * np.exp(-((p[:, 2] + 5) / 2.6) ** 2) * smooth(4, 13, x)
        return q
    red = lambda k: lambda part: mix(ramp(part.p[:, 2], (-14, RED_DARK), (-3, RED), (5, "#e52a2e"), (14, "#f4503f")), RED, k)
    main = ball((0, 0, 0), (15.5, 13.5, 14), 18, 12, pole=LEFT).warp(fist).paint(red(0.0))
    thumb = tube([(-7, -7, 7), (-1, -10.5, 9.5), (6, -9.5, 9.5), (11, -5, 7.5)], lambda t: 5.6 * round_ends(0.25, 0.3)(t), 8, 7).paint(red(0.15))
    cuff = tube([(-24, 0, 0), (-17, 0, 0), (-9, 0, 0)], profile((0, 0), (0.02, 8.6), (0.12, 10.4), (0.5, 9.6), (0.88, 10.6), (1, 9)), 12, up=UP, t=(0, 0.02, 0.12, 0.5, 0.88, 1))
    cuff.paint(lambda part: ramp(part.t, (0, CLOTH_DARK), (0.2, CLOTH), (0.75, CLOTH), (1, CLOTH_DARK)))
    band = tube([(-18.6, 0, 0), (-16.5, 0, 0), (-14.4, 0, 0)], profile((0, 9.2), (0.25, 10.7), (0.75, 10.7), (1, 9.2)), 12, 4, up=UP).paint(RED)
    return [p.bind(side_bone) for p in (main, thumb, cuff, band)]


def make():
    plant = Plant("BoxingCactus", "Кактус-боксёр", 3)
    plant.bone("body_01", (0, 0, 6), (0, 0, 26))
    plant.bone("body_02", (0, 0, 26), (0, 0, 46))
    plant.bone("head", (0, 0, 46), (0, 0, TOP))
    spine = ((14, "body_01"), (32, "body_02"), (52, "head"))

    t = np.sort(np.concatenate([[0, 0.012, 0.04], np.linspace(0.08, 0.9, 15), [0.95, 0.985, 1]]))
    body = plant.add(tube([(0, 0, 3), (0, 0, 40), (0, 0, TOP)], lambda k: girth(k) * closing(k), RIBS * 4, t=t, section=ribs)
                     .paint(body_color).bind_height(*spine))
    skin = Surface(body)

    # Stubby feet.
    foot = ball((6, 11, 5), (12, 8.5, 6.5), 12, 7).warp(lambda p: np.column_stack([p[:, 0], p[:, 1], np.maximum(p[:, 2], 0)]))
    foot.paint(lambda part: ramp(part.p[:, 2], (0, DEEP), (6, "#24883f"), (11, "#4fae49")))
    plant.bone_pair("foot_l", (0, 11, 8), (14, 11, 4), "body_01")
    plant.add_pair(foot.bind("foot_l"))

    # Arms and gloves: the left one guards the chin, the right one is ready to punch.
    shoulder, elbow = vec(2, 21, 38), vec(8, 38, 28)
    plant.bone_pair("arm_l_01", shoulder, elbow, "body_02")
    for flip, wrist, aim in ((1, vec(20, 41, 36), (12, -10, 26)), (-1, vec(27, 38, 31), (4, -12, 6))):
        name = "l" if flip > 0 else "r"
        hand = wrist + polar(aim[1], aim[2]) * 20
        plant.bone(f"arm_{name}_02", elbow * [1, flip, 1], hand * [1, flip, 1], f"arm_{name}_01")
        arm = tube([(-2, 10, 40), shoulder + [0, 3, -1], elbow, wrist], profile((0, 12), (0.3, 9), (0.6, 7.8), (1, 7.4)), 12, 9, ends=0)
        arm.paint(lambda part: mix(ramp(part.t, (0, "#2a9043"), (1, "#4cb04a")), LIGHT, 0.4 * smooth(0.2, 1, unit(part.p - part.p.mean(axis=0))[:, 2])))
        arm.bind((0.1, "body_02"), (0.35, "arm_l_01"), (0.55, "arm_l_01"), (0.75, "arm_l_02"))
        pieces = [arm]
        for p in glove("arm_l_02"):
            p.turn(FORWARD, aim[0]).turn(LEFT, -aim[2]).turn(UP, aim[1]).move(hand)
            pieces.append(p)
        plant.add(pieces if flip > 0 else [p.mirrored() for p in pieces])

    # Headband with a knot and two tails behind.
    low, high = 0.80, 0.885
    around = RIBS * 4
    angle = 2 * np.pi * np.arange(around) / around
    rows = []
    for k, out in ((low, None), (low, 1.9), ((low + high) / 2, 2.5), (high, 1.9), (high, None)):
        z = 3 + (TOP - 3) * k
        r = girth(k) * closing(k) * (1 + 0.075 * smooth(0.5, 0.95, np.abs(np.arctan2(np.sin(angle), np.cos(angle)))))
        # The edges go deep into the head, so no gap opens over the folds.
        r = r * 0.8 if out is None else r + out
        tilt = 2.2 * np.cos(angle)
        rows.append(np.stack([r * np.cos(angle), r * np.sin(angle), z + tilt], axis=-1))
    band = loft(rows, origin=None).paint(lambda part: ramp(part.t, (0, RED_DARK), (0.3, RED), (0.6, "#ee3b36"), (1, RED_DARK)))
    plant.add(band.bind("head"))
    knot = vec(-23.5, 0, 75.5)
    plant.add(ball(knot, (4.5, 5, 4.5), 8, 6).paint(RED).bind("head"))
    for i, (yaw, droop, size) in enumerate(((158, -58, 25), (207, -46, 21))):
        tail = blade(knot, polar(yaw, 12), UP, size, 9, profile((0, 0.45), (0.5, 0.85), (0.9, 1.05), (1, 0.7)), 1.4, bend=droop, ripple=1.2, waves=1.2, across=4, rings=7)
        tail.paint(lambda part: ramp(part.t, (0, RED_DARK), (0.35, RED), (1, "#f04a3c")))
        plant.bone(f"tail_0{i + 1}", knot, tail.p[tail.t > 0.99].mean(axis=0), "head")
        plant.add(tail.bind((0, "head"), (0.4, f"tail_0{i + 1}")))

    # Face.
    spot = vec(17.5, 9.4, 58.5)
    size = vec(7.2, 8.6, 10)
    plant.eye_bones(spot, 9)
    lids = []
    for side, flip in (("l", 1), ("r", -1)):
        c = spot * [1, flip, 1]
        plant.add(eye(c, size, side, iris="#b8560f", iris_low="#ffc04a", look=(-flip * 5, 7), iris_angle=47, pupil_angle=27))
        lids.append(eyelid(c, size, side, "#2b8a41", edge=30, roll=20, rim="#0f4a36"))
        plant.add(lids[-1])
        plant.add(eyelid(c, size, side, "#379c46", edge=46, roll=5, lower=True, rim="#1c6b3c"))
    brow = Surface(body, *lids).patch(lambda k: (2.2 + 17 * k, 65.2 + 8.6 * k - 2.6 * k * k), lambda k: 2.7 * float(round_ends(0.2, 0.45)(k)) + 0.05, lift=0.6, rings=9, height=1.6, even=6)
    plant.add_pair(brow.paint("#0b3d30").bind("head"))
    # A lopsided grin: the left corner climbs, one tooth sticks out.
    smile = lambda k, up: (-8.5 + 18 * k, 41.5 + up + 7.5 * (k - 0.38) ** 2 * 2.2)
    mouth = skin.patch(lambda k: smile(k, -0.8), lambda k: 0.1 + 3.4 * float(np.sin(np.pi * k) ** 0.65), rings=14, lift=0.7, across=4, even=6)
    plant.add(mouth.paint(lambda part: ramp(part.u, (-1, "#c8324a"), (-0.3, "#5a0c20"), (1, "#36060f"))).bind("head"))
    teeth = skin.patch(lambda k: smile(0.08 + 0.84 * k, 1.0), lambda k: 0.1 + 1.3 * float(np.sin(np.pi * k) ** 0.45), rings=9, lift=1.3, even=6)
    plant.add(teeth.paint("#fffaf0").bind("head"))

    # Thorns sit on the ribs, the face stays clean.
    for rib in range(RIBS):
        a = 2 * np.pi * rib / RIBS
        front = abs(np.arctan2(np.sin(a), np.cos(a)))
        for k in np.arange(0.16, 0.95, 0.13) + (rib % 2) * 0.065:
            if (front < 0.9 and k > 0.4) or 0.76 < k < 0.92 or (0.8 < front < 2.2 and 0.34 < k < 0.52):
                continue
            r = girth(k) * closing(k) * ribs(np.array(a), np.array(k))
            way = vec(np.cos(a), np.sin(a), 0.25 if k < 0.87 else 1.2)
            place = vec(r * np.cos(a), r * np.sin(a), 3 + (TOP - 3) * k) - unit(way) * 0.6
            thorn = cone(place, way, 6.5, 1.35).paint(lambda part: ramp(part.t, (0, "#d9b45f"), (0.5, THORN), (1, "#ffffff")))
            thorn.occlusion = 0.4
            plant.add(thorn.bind_height(*spine))

    # A flower on the crown: even a bully has a soft side.
    crown = vec(-3, 5, TOP - 2)
    for ring, (count, pitch, length, tint) in enumerate(((6, 22, 12.5, "#ff5fa0"), (5, 55, 9.5, "#ff9cc4"))):
        for yaw in fan(count, ring * 30):
            petal = blade(crown, polar(yaw, pitch), -polar(yaw, pitch - 90), length, 8.5, profile((0, 0.4), (0.55, 1), (0.85, 0.75), (1, 0.0)), 1.0, bend=25, cup=0.25, across=2, rings=5)
            plant.add(petal.paint(lambda part: ramp(part.t, (0, "#b81664"), (0.45, tint), (1, "#ffe0ec"))).bind("head"))
    plant.add(ball(crown + [0, 0, 3.2], (3, 3, 2.8), 8, 6).paint("#ffd24a").bind("head"))
    return plant
