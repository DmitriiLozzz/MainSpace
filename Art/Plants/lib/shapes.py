"""Geometry on plain numpy arrays. Units are centimetres, +X is forward, +Y is the plant's left, +Z is up."""
import math

import numpy as np

UP = np.array([0.0, 0.0, 1.0])
FORWARD = np.array([1.0, 0.0, 0.0])
LEFT = np.array([0.0, 1.0, 0.0])


def vec(*values):
    return np.array(values, dtype=float)


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def smooth(low, high, x):
    """Smoothstep. Works with low > high too."""
    t = np.clip((np.asarray(x, dtype=float) - low) / (high - low), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def rotate(points, axis, degrees, origin=(0, 0, 0)):
    """Right-handed rotation. Degrees may be an array, one angle per point."""
    axis = unit(axis)
    angle = np.radians(np.asarray(degrees, dtype=float))[..., None]
    p = np.asarray(points, dtype=float) - origin
    turned = p * np.cos(angle) + np.cross(axis, p) * np.sin(angle) + axis * (p @ axis)[..., None] * (1 - np.cos(angle))
    return turned + origin


def profile(*keys):
    """Smooth curve through (t, value) keys that never overshoots them (PCHIP)."""
    x = np.array([k[0] for k in keys], dtype=float)
    y = np.array([k[1] for k in keys], dtype=float)
    h = np.diff(x)
    d = np.diff(y) / h
    m = np.zeros_like(y)
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    m[0], m[-1] = d[0], d[-1]

    def at(t):
        t = np.clip(np.asarray(t, dtype=float), x[0], x[-1])
        i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(h) - 1)
        s = (t - x[i]) / h[i]
        return ((1 + 2 * s) * (1 - s) ** 2 * y[i] + s * (1 - s) ** 2 * h[i] * m[i]
                + s * s * (3 - 2 * s) * y[i + 1] + s * s * (s - 1) * h[i] * m[i + 1])
    return at


def curve(points, samples=200):
    """Catmull-Rom line through the points. Returns a function of the normalised length."""
    p = np.asarray(points, dtype=float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        s = np.linspace(0, 1, samples // (len(p) - 3) + 2)[:, None]
        a, b, c, d = p[i - 1:i + 3]
        out.append(0.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s ** 2 + (3 * b - a - 3 * c + d) * s ** 3)[:-1])
    line = np.vstack(out + [p[-2][None]])
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    length /= length[-1]
    return lambda t: np.stack([np.interp(t, length, line[:, k]) for k in range(3)], axis=-1)


def steps(count, ends=0.5):
    """Values from 0 to 1, denser near both ends as `ends` grows to 1."""
    x = np.linspace(0, 1, count)
    return x * (1 - ends) + (1 - np.cos(np.pi * x)) / 2 * ends


def round_ends(start=0.0, end=0.0):
    """Radius multiplier that closes a tube with domes covering these shares of its length."""
    def at(t):
        t = np.asarray(t, dtype=float)
        k = np.ones_like(t)
        if start > 0:
            k = k * np.sqrt(np.clip(1 - np.clip(1 - t / start, 0, 1) ** 2, 0, 1))
        if end > 0:
            k = k * np.sqrt(np.clip(1 - np.clip(1 - (1 - t) / end, 0, 1) ** 2, 0, 1))
        return k
    return at


class Part:
    """A piece of mesh. `u` and `t` are surface coordinates for colours and weights, `side` is +1 on the upper face of a blade."""

    def __init__(self, points, faces, u=None, t=None, side=None, origin=None, occlusion=1.0):
        self.p = np.asarray(points, dtype=float)
        self.faces = [tuple(int(i) for i in f) for f in faces]
        count = len(self.p)
        self.u = np.zeros(count) if u is None else np.asarray(u, dtype=float)
        self.t = np.zeros(count) if t is None else np.asarray(t, dtype=float)
        self.side = np.ones(count) if side is None else np.asarray(side, dtype=float)
        self.color = np.tile([0.8, 0.8, 0.8, 0.0], (count, 1))
        self.corner = None  # Optional colours per face corner, for hard colour edges.
        self.weights = {}
        self.occlusion = occlusion
        self._face_out(origin)

    def _face_out(self, origin):
        o = self.p.mean(axis=0) if origin is None else np.asarray(origin, dtype=float)
        volume = 0.0
        for f in self.faces:
            for k in range(1, len(f) - 1):
                volume += np.dot(self.p[f[0]] - o, np.cross(self.p[f[k]] - o, self.p[f[k + 1]] - o))
        if volume < 0:
            self.faces = [f[::-1] for f in self.faces]

    def move(self, offset):
        self.p = self.p + np.asarray(offset, dtype=float)
        return self

    def turn(self, axis, degrees, origin=(0, 0, 0)):
        self.p = rotate(self.p, axis, degrees, origin)
        return self

    def warp(self, function):
        self.p = function(self.p)
        return self

    def ground(self):
        """Flattens whatever went under the floor."""
        self.p[:, 2] = np.maximum(self.p[:, 2], 0.0)
        return self

    def paint(self, color, glow=0.0):
        """Colour is a hex string, an array, or a function of the part that gives an array."""
        value = color(self) if callable(color) else color
        self.color[:, :3] = rgb(value)
        self.color[:, 3] = glow(self) if callable(glow) else glow
        return self

    def bind(self, *bones):
        """One bone name, or (t, bone) keys blended smoothly along the part."""
        self.weights = blend(self.t, bones)
        return self

    def bind_height(self, *bones):
        """(z, bone) keys blended smoothly by height."""
        self.weights = blend(self.p[:, 2], bones)
        return self

    def mirrored(self):
        """The same part on the other side of the body, with _l and _r bones swapped."""
        copy = Part.__new__(Part)
        copy.__dict__.update(self.__dict__)
        copy.p = self.p * [1, -1, 1]
        copy.faces = [f[::-1] for f in self.faces]
        copy.color = self.color.copy()
        copy.corner = None if self.corner is None else [c[::-1] for c in self.corner]
        copy.weights = {other_side(b): w.copy() for b, w in self.weights.items()}
        return copy

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)


def other_side(bone):
    words = bone.split("_")
    return "_".join({"l": "r", "r": "l"}.get(w, w) for w in words)


def blend(x, bones):
    count = len(x)
    if len(bones) == 1 and isinstance(bones[0], str):
        return {bones[0]: np.ones(count)}
    keys = [k for k, _ in bones]
    names = [b for _, b in bones]
    result = {}

    def add(name, w):
        result[name] = result.get(name, 0) + w
    for i, name in enumerate(names):
        w = np.ones(count)
        if i > 0:
            w = np.minimum(w, smooth(keys[i - 1], keys[i], x))
        if i < len(names) - 1:
            w = np.minimum(w, 1 - smooth(keys[i], keys[i + 1], x))
        add(name, w)
    return result


def rgb(value):
    """Hex string or array to sRGB floats."""
    if isinstance(value, str):
        value = value.lstrip("#")
        return np.array([int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.asarray(value, dtype=float)[..., :3]


def mix(a, b, f):
    f = np.asarray(f, dtype=float)[..., None]
    return rgb(a) * (1 - f) + rgb(b) * f


def ramp(x, *stops):
    """Colour at x through (position, colour) stops."""
    x = np.asarray(x, dtype=float)
    keys = [s[0] for s in stops]
    colors = np.array([rgb(s[1]) for s in stops])
    return np.stack([np.interp(x, keys, colors[:, k]) for k in range(3)], axis=-1)


def frames(points, up):
    """Two directions across a line, turning as little as possible along it."""
    tangent = unit(np.gradient(points, axis=0))
    a = np.asarray(up, dtype=float)
    first = np.empty_like(points)
    for i, way in enumerate(tangent):
        a = unit(a - way * np.dot(a, way))
        first[i] = a
    return first, np.cross(tangent, first)


def loft(rings, t=None, u=None, side=None, origin=None, closed=True, **more):
    """Skin over rings of points, shape (rings, around, 3). A ring shrunk to a point becomes a neat pole."""
    rings = np.asarray(rings, dtype=float)
    m, n = rings.shape[:2]
    t = np.linspace(0, 1, m) if t is None else np.asarray(t, dtype=float)
    u = np.linspace(0, 1, n, endpoint=not closed) if u is None else np.asarray(u, dtype=float)
    side = np.ones(n) if side is None else np.asarray(side, dtype=float)
    points, us, ts, sides, index = [], [], [], [], []
    for i in range(m):
        center = rings[i].mean(axis=0)
        if np.abs(rings[i] - center).max() < 1e-4:
            index.append([len(points)] * n)
            points.append(center), us.append(0.0), ts.append(t[i]), sides.append(0.0)
        else:
            index.append(list(range(len(points), len(points) + n)))
            points.extend(rings[i]), us.extend(u), ts.extend([t[i]] * n), sides.extend(side)
    faces = []
    for i in range(m - 1):
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            face = [index[i][j], index[i][k], index[i + 1][k], index[i + 1][j]]
            face = [v for q, v in enumerate(face) if v != face[q - 1]]
            if len(face) > 2:
                faces.append(face)
    return Part(points, faces, us, ts, sides, origin, **more)


def tube(points, radius, around=12, rings=10, squash=(1.0, 1.0), section=None, up=FORWARD, ends=0.5, t=None, **more):
    """Body, stem or arm. `radius` is a number or a function of t, `section(angle, t)` multiplies it around.
    Angle 0 points along `up`, squash scales the section along `up` and across."""
    t = steps(rings, ends) if t is None else np.asarray(t, dtype=float)
    fine = np.linspace(0, 1, 401)
    line = curve(points) if not callable(points) else points
    a, b = frames(line(fine), up)
    a = unit(np.stack([np.interp(t, fine, a[:, k]) for k in range(3)], axis=-1))
    b = unit(np.stack([np.interp(t, fine, b[:, k]) for k in range(3)], axis=-1))
    r = radius(t) if callable(radius) else np.full(len(t), float(radius))
    angle = 2 * np.pi * np.arange(around) / around
    grid = np.repeat(r[:, None], around, axis=1)
    if section is not None:
        grid = grid * section(angle[None, :], t[:, None])
    out = (line(t)[:, None, :]
           + a[:, None, :] * (grid * np.cos(angle) * squash[0])[..., None]
           + b[:, None, :] * (grid * np.sin(angle) * squash[1])[..., None])
    return loft(out, t, angle, **more)


def ball(center, size, around=16, rings=10, pole=UP, **more):
    """Ellipsoid with half-axes `size`; the mesh poles lie on the axis `pole` (a unit axis)."""
    t = np.linspace(0, 1, rings)
    pole = unit(pole)
    a = unit(np.cross(pole, LEFT if abs(pole[1]) < 0.9 else FORWARD))
    b = np.cross(pole, a)
    angle = 2 * np.pi * np.arange(around) / around
    s, c = np.sin(np.pi * t), -np.cos(np.pi * t)
    s[0] = s[-1] = 0.0
    out = (c[:, None, None] * pole + s[:, None, None] * (np.cos(angle)[None, :, None] * a + np.sin(angle)[None, :, None] * b))
    return loft(out * np.asarray(size, dtype=float) + center, t, angle, **more)


def blade(base, direction, normal, length, width, shape, thickness=1.2, bend=0.0, cup=0.0, twist=0.0,
          ripple=0.0, waves=3.0, phase=0.0, across=6, rings=9, sway=0.0, edge=None, crowd=1.25, **more):
    """Petal or leaf with a real thickness.

    shape(t)   half-width share along the length, 0 at the tip
    bend       degrees the blade turns towards its normal by the tip, a number or a function of t
    cup        how much the edges rise towards the normal, in half-widths, a number or a function of t
    ripple     height of the wavy edge, in units
    sway       sideways bend in degrees
    crowd      how much the mesh rings gather at the tip
    edge(x,t)  extra shift along the length, for notched or toothed tips
    """
    fine = np.linspace(0, 1, 201)
    d, n = unit(direction), np.asarray(normal, dtype=float)
    n = unit(n - d * np.dot(n, d))
    s = np.cross(n, d)
    bending = bend(fine) if callable(bend) else bend * fine
    turn = np.radians(bending)
    drift = np.radians(sway * fine)
    way = np.cos(turn)[:, None] * d + np.sin(turn)[:, None] * n
    way = unit(way * np.cos(drift)[:, None] + s * np.sin(drift)[:, None])
    line = np.vstack([[0, 0, 0], np.cumsum((way[1:] + way[:-1]) / 2, axis=0) * length / 200])
    t = 1 - (1 - np.linspace(0, 1, rings)) ** crowd
    center = np.stack([np.interp(t, fine, line[:, k]) for k in range(3)], axis=-1) + base
    along = unit(np.stack([np.interp(t, fine, way[:, k]) for k in range(3)], axis=-1))
    lift = unit(np.stack([np.interp(t, fine, (-np.sin(turn)[:, None] * d + np.cos(turn)[:, None] * n)[:, k]) for k in range(3)], axis=-1))
    lift = unit(lift - along * np.sum(lift * along, axis=1)[:, None])
    cross = np.cross(lift, along)
    roll = np.radians(twist * t)[:, None]
    cross, lift = cross * np.cos(roll) + lift * np.sin(roll), lift * np.cos(roll) - cross * np.sin(roll)

    x = np.sin(np.linspace(-1, 1, across + 1) * np.pi / 2) * 0.35 + np.linspace(-1, 1, across + 1) * 0.65
    xs = np.concatenate([x, x[-2:0:-1]])
    sides = np.concatenate([[0], np.ones(across - 1), [0], -np.ones(across - 1)])
    half = width / 2 * np.clip(shape(t), 0, None)
    cups = cup(t) if callable(cup) else np.full(len(t), float(cup))
    thick = thickness / 2 * np.minimum(1, half / (width * 0.2 + 1e-9))
    rise = (half[:, None] * cups[:, None] * xs ** 2
            + sides * thick[:, None] * np.sqrt(np.clip(1 - xs ** 2, 0, 1))
            + ripple * np.sin(2 * np.pi * waves * t[:, None] + phase + (xs > 0) * 1.7) * np.abs(xs) ** 2 * smooth(0, 0.5, t)[:, None])
    out = center[:, None, :] + cross[:, None, :] * (half[:, None] * xs)[..., None] + lift[:, None, :] * rise[..., None]
    if edge is not None:
        out = out + along[:, None, :] * edge(xs[None, :], t[:, None])[..., None]
    part = loft(out, t, xs, sides, **more)
    if half[-1] > 1e-3:
        # A blunt tip gets a rim between its upper and lower side.
        ring = list(range(len(part.p) - 2 * across, len(part.p)))
        other = ring[across + 1:][::-1]
        rim = [[ring[0], ring[1], other[0]]] + [[ring[i], ring[i + 1], other[i], other[i - 1]] for i in range(1, across - 1)]
        rim.append([ring[across - 1], ring[across], other[-1]])
        part.faces += [tuple(f[::-1] if _flipped(part, ring) else f) for f in rim]
    return part


def _flipped(part, ring):
    """Whether a cap going around `ring` in its own order would look inside."""
    return any(f[i - 1] == ring[0] and f[i] == ring[1] for f in part.faces for i in range(len(f)))


def petal_tip(shape, start=0.7):
    """The same outline with a round end instead of a point."""
    return lambda t: shape(t) * np.sqrt(np.clip(1 - np.clip((np.asarray(t, dtype=float) - start) / (1 - start), 0, 1) ** 2, 0, 1))


def cone(base, direction, length, radius, around=4, bend=(0, 0, 0)):
    """Thorn or tooth without a bottom: its base hides in the body."""
    d = unit(direction)
    a = unit(np.cross(d, LEFT if abs(d[1]) < 0.9 else FORWARD))
    b = np.cross(d, a)
    angle = 2 * np.pi * np.arange(around) / around
    ring = np.asarray(base) + radius * (np.cos(angle)[:, None] * a + np.sin(angle)[:, None] * b)
    tip = np.asarray(base) + d * length + np.asarray(bend, dtype=float)
    if not np.any(bend):
        return loft([ring, np.repeat(tip[None], around, axis=0)])
    middle = np.asarray(base) + d * length * 0.55 + np.asarray(bend, dtype=float) * 0.2
    rings = [ring, middle + (ring - base) * 0.6, np.repeat(tip[None], around, axis=0)]
    return loft(rings, [0, 0.55, 1])


def fan(count, start=0.0, sweep=360.0):
    """Evenly spread angles in degrees; a full circle does not repeat the first one."""
    if sweep >= 360:
        return [start + 360.0 * i / count for i in range(count)]
    return [start + sweep * i / (count - 1) for i in range(count)]


def polar(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return vec(math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p))
