"""Eyes, eyelids and flat face details laid on a surface."""
import numpy as np
from mathutils.bvhtree import BVHTree

from .shapes import FORWARD, LEFT, UP, Part, blend, loft, mix, rgb, rotate, smooth, unit, vec


def eye(center, size, side, iris="#8a4a12", iris_low=None, pupil="#0c0710", white="#fbf7ee", look=(0, 0),
        iris_angle=40, pupil_angle=23, slit=1.0, glow=0.0, around=20):
    """Eyeball of half-axes `size`, `side` is "l" or "r". `look` is (yaw, pitch) in degrees, `slit` narrows the pupil.
    Returns the eyeball and two highlights, all on the bone eye_<side>."""
    center, size = np.asarray(center, dtype=float), np.asarray(size, dtype=float)
    iris_low = mix(iris, "#ffffff", 0.45) if iris_low is None else iris_low
    dark = mix(iris, "#0c0710", 0.65)
    bands = [0, pupil_angle, iris_angle - 5, iris_angle, 62, 90, 125, 180]
    angle = 2 * np.pi * np.arange(around) / around
    polar = np.radians(bands)
    rings = np.empty((len(bands), around, 3))
    for i, a in enumerate(polar):
        narrow = slit if i == 1 else 1.0
        y, z = np.sin(a) * np.cos(angle) * narrow, np.sin(a) * np.sin(angle)
        rings[i] = np.stack([np.sign(np.cos(a)) * np.sqrt(np.clip(1 - y * y - z * z, 0, 1)), y, z], axis=-1)
    rings[0, :] = (1, 0, 0)
    rings[-1, :] = (-1, 0, 0)

    def aim(p):
        return rotate(rotate(p, LEFT, -look[1]), UP, look[0])
    ball = loft(aim(rings.reshape(-1, 3)).reshape(rings.shape), origin=(0, 0, 0), occlusion=0.45)
    # The colours live on face corners, so the pupil and the iris keep hard edges.
    local = unit(rotate(rotate(ball.p, UP, -look[0]), LEFT, look[1]))
    height = local[:, 2] / np.sin(np.radians(iris_angle))
    ball.corner = []
    for face in ball.faces:
        a = np.degrees(np.arccos(np.clip(local[list(face)][:, 0], -1, 1))) if slit == 1 else None
        rings_of = [int(round(ball.t[v] * (len(bands) - 1))) for v in face]
        band = min(rings_of)
        colors = []
        for v in face:
            if band == 0:
                c, g = rgb(pupil), 0.0
            elif band == 1:
                c, g = mix(iris_low, iris, np.clip(height[v] * 0.6 + 0.5, 0, 1)), glow
            elif band == 2:
                c, g = dark, glow * 0.3
            else:
                c, g = rgb(white), 0.0
            colors.append([*np.ravel(c), g])
        ball.corner.append(colors)
    ball.p = ball.p * size + center
    parts = [ball]
    for yaw, pitch, radius in ((-15, 20, 0.2), (17, -17, 0.1)):
        way = aim(unit(rotate(rotate(vec(1, 0, 0), LEFT, -pitch), UP, yaw))[None])[0]
        a = unit(np.cross(UP, way))
        b = np.cross(way, a)
        ring = np.arange(10) * 2 * np.pi / 10
        flat = way * 1.012 + radius * (np.cos(ring)[:, None] * a + np.sin(ring)[:, None] * b * 1.15)
        flat = unit(flat) * 1.015
        spot = loft([np.repeat((way * 1.03)[None], 10, axis=0), flat], origin=(0, 0, 0), occlusion=0.0)
        spot.p = spot.p * size + center
        parts.append(spot.paint("#ffffff", glow=0.5))
    for part in parts:
        part.weights = blend(part.t, (f"eye_{side}",))
    return parts


def eyelid(center, size, side, color, edge=30, roll=0, lower=False, grow=1.1, around=14, rings=6, rim=None, bone=None, back=200):
    """Shell over the eyeball. `edge` is the height of its rim over the horizon in degrees, `roll` tilts the rim:
    positive lowers the inner corner (angry), negative the outer one (gentle). The upper lid closes by turning
    the bone lid_<side> about its side axis, so `size` must be equal along X and Z. `back` is where the shell ends behind:
    more than 180 for bulging eyes that are seen from behind while closed."""
    if abs(size[0] - size[2]) > 0.05 * size[2]:
        raise ValueError("An eye must be round seen from its side (size X = size Z), or its lid will not close")
    sign = 1 if side == "l" else -1
    phi = np.radians(np.concatenate([[edge, edge], np.linspace(edge, back, rings)[1:]]))
    radius = np.concatenate([[0.97, grow], np.full(rings - 1, grow)])
    theta = np.linspace(0, np.pi, around + 1)
    out = np.stack([np.cos(phi)[:, None] * np.sin(theta), np.repeat(np.cos(theta)[None], len(phi), axis=0),
                    np.sin(phi)[:, None] * np.sin(theta)], axis=-1)
    # The corners of the lid lie on the eyeball.
    out = out * (1.005 + (radius[:, None] - 1.005) * np.sin(theta) ** 0.6)[..., None]
    if lower:
        out = out * [1, 1, -1]
    part = loft(out, t=np.concatenate([[0, 0.08], np.linspace(0.08, 1, rings)[1:]]), closed=False, origin=(0, 0, 0))
    # Only the rim tilts: behind, the upper and the lower lid meet evenly.
    part.p = rotate(part.p, FORWARD, roll * sign * (-1 if lower else 1) * smooth(-1, 0, part.p[:, 0])) * size + center
    part.paint(color)
    if rim is not None:
        part.color[part.t <= 0.081, :3] = rgb(rim)
    return part.bind(bone or ("head" if lower else f"lid_{side}"))


class Surface:
    """Finds the skin of finished parts, to lay flat details on it."""

    def __init__(self, *parts):
        points, faces = [], []
        for part in parts:
            faces += [tuple(i + len(points) for i in f) for f in part.faces]
            points += [tuple(p) for p in part.p]
        self.tree = BVHTree.FromPolygons(points, faces)

    def hit(self, origin, way):
        place, normal, _, _ = self.tree.ray_cast(tuple(origin), tuple(way))
        return (None, None) if place is None else (np.array(place), np.array(normal))

    def tuck(self, part, way=UP, margin=1.0):
        """Pulls out the points of a part that went through this surface against `way`, as eyes through the palate."""
        for i, p in enumerate(part.p):
            place, _ = self.hit(p - np.asarray(way) * 200, way)
            if place is not None:
                part.p[i] = p + np.asarray(way) * max(0.0, float((place - p) @ way) + margin)
        return part

    def patch(self, path, width, lift=0.35, across=2, rings=10, way=FORWARD, height=0.0, even=0, **more):
        """Strip laid on the surface as seen from `way`. `path(t)` gives (side, up) in the picture plane,
        `width(t)` its half-width. `height` puffs up the middle,
        `even` smooths the steps of the surface under the strip."""
        way = unit(way)
        a = unit(np.cross(UP, way))
        b = np.cross(way, a)
        t = np.linspace(0, 1, rings)
        flat = np.array([path(k) for k in t], dtype=float)
        slope = unit(np.gradient(flat, axis=0))
        cross = np.stack([-slope[:, 1], slope[:, 0]], axis=-1)
        xs = np.linspace(-1, 1, across + 1)
        seen = flat[:, None, :] + cross[:, None, :] * (xs[None, :] * np.array([width(k) for k in t])[:, None])[..., None]
        depth, last = np.zeros((rings, across + 1)), 0.0
        for i in range(rings):
            for j in range(across + 1):
                place, _ = self.hit(a * seen[i, j, 0] + b * seen[i, j, 1] + way * 200, -way)
                last = depth[i, j] = last if place is None else float(place @ way)
        for _ in range(even):
            wide = np.pad(depth, 1, mode="edge")
            depth = np.maximum(depth, (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]) / 4)
        full = np.array([min(1.0, width(k) / max(width(0.5), 1e-6)) for k in t])[:, None]
        depth = depth + lift + height * (1 - xs ** 2) * full
        out = a * seen[..., :1] + b * seen[..., 1:] + way * depth[..., None]
        part = loft(out, t, xs, closed=False, origin=out.reshape(-1, 3).mean(axis=0) - way * 100, **more)
        return part

    def spot(self, center, size, lift=0.3, around=12, way=FORWARD, height=0.0, rings=2, **more):
        """Oval laid on the surface: cheeks, freckles, marks. t is 0 in the middle and 1 on the rim."""
        way = unit(way)
        a = unit(np.cross(UP, way))
        b = np.cross(way, a)
        angle = np.arange(around) * 2 * np.pi / around
        t = np.linspace(0, 1, rings + 1)
        out = np.empty((rings + 1, around, 3))
        for i, k in enumerate(t):
            for j, q in enumerate(angle):
                flat = np.asarray(center) + k * np.array([np.cos(q) * size[0], np.sin(q) * size[1]])
                start = a * flat[0] + b * flat[1] + way * 200
                place, _ = self.hit(start, -way)
                depth = 0.0 if place is None else float(place @ way)
                out[i, j] = start + way * (depth - 200 + lift * (1 - 0.9 * k) + height * np.sqrt(max(0, 1 - k * k)))
        return loft(out, t, angle, origin=out[0, 0] - way * 100, **more)
