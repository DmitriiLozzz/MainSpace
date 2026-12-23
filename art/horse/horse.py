"""Мультяшная лошадь: части тела и таблица поз.

Форма, размеры и цвета частей заданы один раз и одинаковы во всех кадрах.
Кадры различаются только строками POSES. Ось x вправо, y вниз, углы в градусах
по часовой стрелке: 0 вправо, 90 вниз, 180 назад.
"""
from math import acos, atan2, cos, degrees, hypot, pi, radians, sin

W, H = 512, 384
GROUND = 352          # нижняя точка копыта, стоящего на земле
BODY_X = 250

COAT, COAT_FAR = "#d9823b", "#a85d28"
LIGHT = "#f6d3a4"
HAIR, HAIR_FAR = "#5b2f1c", "#45220f"
WHITE, WHITE_FAR = "#fff6e6", "#d8c5ad"
HOOF, HOOF_FAR = "#4a3430", "#38262a"
LINE = "#2e1a14"
STROKE = 5

HIP, SHOULDER = (-56, 14), (52, 20)       # в координатах туловища
UPPER, LOWER, HOOF_H = 60, 58, 17
NECK_BASE = (56, -16)
NECK_LEN = 72

# Стопа: (x, y, наклон копыта). x — от центра туловища, y — высота над землёй,
# наклон 0 — копыто стоит ровно, + носок вниз (копыто повёрнуто назад).
# body: (высота центра над землёй, наклон; + голова вниз).
POSES = [
    dict(name="приземление на задние", body=(136, -7), neck=36, head=22,
         hind=((-26, 0, 0), (4, 0, 0)), fore=((132, 48, -28), (110, 32, -18)),
         tail=(168, -42), mane=(168, -30)),
    dict(name="толчок задними", body=(138, -4), neck=50, head=20,
         hind=((-114, 4, 38), (-92, 2, 28)), fore=((154, 66, -42), (142, 40, -32)),
         tail=(176, 8), mane=(184, 4)),
    dict(name="опора на передние", body=(149, 7), neck=54, head=32,
         hind=((-108, 34, 48), (-80, 24, 34)), fore=((42, 0, 0), (74, 0, 0)),
         tail=(158, -30), mane=(158, -28)),
    dict(name="полёт", body=(178, 0), neck=42, head=24,
         hind=((-30, 60, 24), (0, 50, 12)), fore=((26, 62, 62), (58, 68, 50)),
         tail=(200, 18), mane=(204, 14)),
]


def rot(p, a):
    a = radians(a)
    return p[0] * cos(a) - p[1] * sin(a), p[0] * sin(a) + p[1] * cos(a)


def place(p, origin, a):
    x, y = rot(p, a)
    return origin[0] + x, origin[1] + y


def body_origin(pose):
    return BODY_X, GROUND - pose["body"][0]


def foot(pose, target):
    """Копыто в координатах картинки: (щиколотка, наклон, стоит ли на земле)."""
    x, up, tilt = target
    return (BODY_X + x, GROUND - up - HOOF_H), tilt, up == 0


def knee(root, ankle, side):
    """Сгиб ноги с постоянной длиной костей; side: +1 вперёд, -1 назад."""
    dx, dy = ankle[0] - root[0], ankle[1] - root[1]
    d = hypot(dx, dy)
    if not abs(UPPER - LOWER) < d <= UPPER + LOWER:
        raise ValueError(f"нога не дотягивается: нужно {d:.1f}, есть {UPPER + LOWER}")
    bend = degrees(acos((UPPER**2 + d * d - LOWER**2) / (2 * UPPER * d)))
    return place((UPPER, 0), root, degrees(atan2(dy, dx)) - side * bend)


# --- фигуры: ("path", d) или ("circle", x, y, r) ---

def poly(points):
    return "path", "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + "Z"


def smooth(points):
    """Гладкий замкнутый контур через точки (Catmull-Rom)."""
    n, d = len(points), f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for i in range(n):
        a, b, c, e = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        c1 = b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6
        c2 = c[0] - (e[0] - b[0]) / 6, c[1] - (e[1] - b[1]) / 6
        d += "C" + " ".join(f"{v:.1f}" for v in (*c1, *c2, *c))
    return "path", d + "Z"


def bone(a, b, ra, rb):
    t = atan2(b[1] - a[1], b[0] - a[0])
    nx, ny = -sin(t), cos(t)
    quad = poly([(a[0] + nx * ra, a[1] + ny * ra), (b[0] + nx * rb, b[1] + ny * rb),
                 (b[0] - nx * rb, b[1] - ny * rb), (a[0] - nx * ra, a[1] - ny * ra)])
    return [("circle", *a, ra), ("circle", *b, rb), quad]


def lock(origin, angle, bend, length, width):
    """Прядь постоянной длины и толщины, отличается только направлением и изгибом."""
    n, (x, y), left, right = 14, origin, [], []
    for i in range(n + 1):
        t = i / n
        a = radians(angle + bend * t)
        w = width / 2 * (.62 + .38 * sin(pi / 2 * t / .28) if t < .28 else 1 - ((t - .28) / .72) ** 2)
        left.append((x - sin(a) * w, y + cos(a) * w))
        right.append((x + sin(a) * w, y - cos(a) * w))
        x, y = x + cos(a) * length / n, y + sin(a) * length / n
    return poly(left + right[::-1])


def svg(shape, style):
    if shape[0] == "circle":
        _, x, y, r = shape
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" {style}/>'
    return f'<path d="{shape[1]}" {style}/>'


def fill(shapes, color):
    return [svg(s, f'fill="{color}"') for s in shapes]


def outlined(groups):
    """Общий контур вокруг всех фигур: стыки частей внутри не видны."""
    out = [svg(s, f'fill="{LINE}" stroke="{LINE}" stroke-width="{STROKE * 2}" '
                  'stroke-linejoin="round"') for shapes, _ in groups for s in shapes]
    for shapes, color in groups:
        out += fill(shapes, color)
    return out


def leg(pose, kind, far):
    origin, tilt = body_origin(pose), pose["body"][1]
    base = HIP if kind == "hind" else SHOULDER
    root = place((base[0] + (12 if far else 0), base[1]), origin, tilt)
    ankle, hoof_tilt, _ = foot(pose, pose[kind][1 if far else 0])
    mid = knee(root, ankle, -1 if kind == "hind" else 1)
    coat, white, hoof = (COAT_FAR, WHITE_FAR, HOOF_FAR) if far else (COAT, WHITE, HOOF)
    top = 30 if kind == "hind" else 24
    sock = tuple(m + (a - m) * .5 for m, a in zip(mid, ankle))
    hoof_shape = poly([place(p, ankle, hoof_tilt) for p in
                       ((-9, 2), (10, 2), (17, HOOF_H), (-12, HOOF_H))])
    return [([hoof_shape], hoof), (bone(root, mid, top, 13), coat),
            (bone(mid, ankle, 13, 10), coat), (bone(sock, ankle, 11.4, 10), white)]


def tail(pose):
    origin, tilt = body_origin(pose), pose["body"][1]
    root = place((-80, -18), origin, tilt)
    a, bend = pose["tail"]
    return outlined([([lock(root, a - 12, bend * .8, 92, 26), lock(root, a + 12, bend * 1.1, 84, 26),
                       lock(root, a, bend, 108, 32)], HAIR)])


def neck_point(pose, along, across):
    """Точка на шее: along вверх от основания, across к морде."""
    origin, tilt = body_origin(pose), pose["body"][1]
    return place((across, -along), place(NECK_BASE, origin, tilt), pose["neck"])


def torso(pose):
    origin, tilt = body_origin(pose), pose["body"][1]
    pts = [(-88, -6), (-68, -36), (-30, -43), (16, -38), (56, -46), (84, -20),
           (84, 16), (58, 42), (8, 43), (-40, 38), (-78, 26)]
    return [smooth([place(p, origin, tilt) for p in pts])]


def neck(pose):
    pts = [(-18, -34), (30, -31), (74, -24), (88, 0), (70, 24), (30, 29), (-18, 36)]
    return [smooth([neck_point(pose, *p) for p in pts])]


def mane(pose):
    a, bend = pose["mane"]
    roots = [(10, -28, 46), (28, -27, 50), (46, -25, 52), (64, -22, 50), (82, -15, 46)]
    return outlined([([lock(neck_point(pose, u, v), a + 4 * i, bend, size, 27)
                       for i, (u, v, size) in enumerate(roots)], HAIR)])


def head(pose):
    top = neck_point(pose, NECK_LEN, 6)

    def at(x, y):
        return place((x, y), top, pose["head"])

    def shape(*pts):
        return smooth([at(*p) for p in pts])

    skull = shape((-30, 0), (-20, -28), (8, -35), (36, -24), (66, -12), (84, 2),
                  (84, 24), (64, 34), (38, 30), (10, 33), (-18, 26))
    muzzle = shape((60, -14), (78, -6), (87, 8), (82, 27), (64, 34), (50, 24), (50, 2))
    blaze = shape((14, -34), (36, -24), (62, -13), (56, -7), (34, -13), (16, -23))
    ear = [at(-16, -22), at(-14, -58), at(8, -30)]
    ear_in = [at(-10, -29), at(-11, -47), at(1, -32)]
    far_ear = [at(0, -26), at(8, -56), at(22, -26)]
    line = f'fill="none" stroke="{LINE}" stroke-linecap="round"'
    m = [at(*p) for p in ((54, 21), (62, 27), (74, 20))]
    parts = outlined([([poly(far_ear)], COAT_FAR)])
    body = [([poly(ear)], COAT), ([skull], COAT)]
    return parts, body, (
        fill([muzzle], LIGHT) + fill([blaze], WHITE) + fill([poly(ear_in)], LIGHT)
        + [f'<path d="M{m[0][0]:.1f} {m[0][1]:.1f}Q{m[1][0]:.1f} {m[1][1]:.1f} '
           f'{m[2][0]:.1f} {m[2][1]:.1f}" {line} stroke-width="3.5"/>']
        + fill([("circle", *at(76, 5), 3.6)], LINE)
        + fill([("circle", *at(26, -4), 12.5)], LINE)
        + fill([("circle", *at(26, -4), 10)], "#ffffff")
        + fill([("circle", *at(28.5, -3), 6.6)], LINE)
        + fill([("circle", *at(31, -6), 2.4)], "#ffffff"))


def forelock(pose):
    top = neck_point(pose, NECK_LEN, 6)
    a, bend = pose["mane"]
    return outlined([([lock(place((12, -34), top, pose["head"]), a - 8, bend, 34, 20)], HAIR)])


def frame_svg(i):
    pose = POSES[i]
    far_ear, head_shapes, face = head(pose)
    parts = outlined(leg(pose, "hind", True)) + outlined(leg(pose, "fore", True)) + tail(pose) + far_ear
    # ближние ноги в одной группе с туловищем: контур общий, ноги не отрываются
    parts += outlined([*leg(pose, "hind", False), *leg(pose, "fore", False),
                       (torso(pose), COAT), (neck(pose), COAT), *head_shapes])
    parts += face + mane(pose) + forelock(pose)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}">\n' + "\n".join(parts) + "\n</svg>\n")


def check_feet():
    """Стопа, стоящая на земле в двух соседних кадрах (и 4→1), едет только назад."""
    for i, pose in enumerate(POSES):
        nxt = POSES[(i + 1) % len(POSES)]
        for kind in ("hind", "fore"):
            for a, b in zip(pose[kind], nxt[kind]):
                # до 6 px — носок ещё касается земли при толчке
                if a[1] <= 6 and b[1] <= 6 and b[0] >= a[0]:
                    raise ValueError(f"кадр {i + 1}: стопа {kind} скользит вперёд")
