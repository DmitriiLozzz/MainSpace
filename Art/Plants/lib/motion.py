"""Animation: six clips every plant has, and the tools to give a plant its own.

A clip is a function of time that turns bones. Directions are those of the plant standing at rest, in degrees and
centimetres: `pitch` nods forward, `yaw` turns to its left, `roll` tips to its right. Bones are only turned and
moved, never scaled: the engine and Blender disagree about scaled bones.
"""
import math

import numpy as np

from .rules import FPS, LOOPS
from .shapes import FORWARD, LEFT, UP, rotate, smooth, unit, vec

TAU = 2 * math.pi


def track(*keys):
    """Smooth value through (time, value) keys, at rest in the first, the last and every extreme key."""
    x = [k[0] for k in keys]
    y = [k[1] for k in keys]
    slope = [0.0] * len(x)
    for i in range(1, len(x) - 1):
        a, b = (y[i] - y[i - 1]) / (x[i] - x[i - 1]), (y[i + 1] - y[i]) / (x[i + 1] - x[i])
        if a * b > 0:
            slope[i] = 2 * a * b / (a + b)

    def at(t):
        if t <= x[0]:
            return y[0]
        for i in range(len(x) - 1):
            if t <= x[i + 1]:
                h = x[i + 1] - x[i]
                s = (t - x[i]) / h
                return ((1 + 2 * s) * (1 - s) ** 2 * y[i] + s * (1 - s) ** 2 * h * slope[i]
                        + s * s * (3 - 2 * s) * y[i + 1] + s * s * (s - 1) * h * slope[i + 1])
        return y[-1]
    return at


def pulse(t, start, end, edge=0.35):
    """0 outside of start..end, 1 inside, with soft edges."""
    soft = (end - start) * edge
    return float(smooth(start, start + soft, t) * smooth(end, end - soft, t))


class Pose:
    """Turns and shifts of bones at one moment. Bones the plant does not have are skipped."""

    def __init__(self, plant):
        self.plant = plant
        self.turns, self.shifts = {}, {}

    def _spin(self, bone, axis, degrees):
        if bone in self.plant.bones and degrees:
            m = np.column_stack([rotate(e, axis, degrees) for e in np.eye(3)])
            self.turns[bone] = m @ self.turns.get(bone, np.eye(3))

    def turn(self, bone, pitch=0.0, yaw=0.0, roll=0.0):
        self._spin(bone, FORWARD, roll)
        self._spin(bone, LEFT, pitch)
        self._spin(bone, UP, yaw)
        return self

    def move(self, bone, x=0.0, y=0.0, z=0.0):
        if bone in self.plant.bones:
            self.shifts[bone] = self.shifts.get(bone, np.zeros(3)) + vec(x, y, z)
        return self

    def arms(self, lift=0.0, forward=0.0, joint="01", side="lr"):
        """Both arms or leaves alike: lift them, bring them forward."""
        for name, sign in (("l", 1), ("r", -1)):
            if name in side:
                self.turn(f"arm_{name}_{joint}", roll=lift * sign, yaw=-forward * sign)
        return self

    def fold(self, bone, degrees):
        """Brings a petal or a leaf forward, wherever it grows."""
        if bone in self.plant.bones:
            head, tail, _ = self.plant.bones[bone]
            axis = np.cross(tail - head, FORWARD)
            if np.linalg.norm(axis) > 1e-3:
                self._spin(bone, unit(axis), degrees)
        return self

    def lids(self, shut, side="lr"):
        """0 is the usual look, 1 is shut."""
        for name in side:
            level = -self.plant.lid_tilt * (1 if name == "l" else -1) * min(1.0, max(0.0, shut))
            self.turn(f"lid_{name}", roll=level, pitch=self.plant.lid_close * shut)
        return self

    def look(self, yaw=0.0, pitch=0.0):
        for name in "lr":
            self.turn(f"eye_{name}", yaw=yaw, pitch=pitch)
        return self

    def loose(self, wave, petals=4.0, arms=4.0, tails=8.0):
        """Everything light follows the body late. `wave(delay)` gives the swing from -1 to 1 with that delay."""
        self.arms(lift=arms * wave(0.10))
        self.arms(lift=arms * 0.8 * wave(0.22), joint="02")
        for bone in self.plant.bones:
            kind, _, number = bone.partition("_")
            if kind in ("petal", "leaf"):
                self.fold(bone, petals * wave(0.12 + 0.03 * (int(number) % 4)))
            elif kind == "tail":
                self.turn(bone, pitch=tails * wave(0.18 + 0.08 * int(number)), yaw=tails * 0.6 * wave(0.3 + 0.05 * int(number)))
        return self


class Clip:
    """`play(pose, t)` sets the pose at t seconds. `hit` is the moment an attack lands.
    `settle` keeps the lowest point exactly on the floor, for falls."""

    def __init__(self, length, play, loop=False, hit=None, settle=False):
        self.length, self.play, self.loop, self.hit, self.settle = length, play, loop, hit, settle

    @property
    def frames(self):
        return round(self.length * FPS)

    def plus(self, more):
        """The same clip with more movement on top."""
        first = self.play

        def both(pose, t):
            first(pose, t)
            more(pose, t)
        return Clip(self.length, both, self.loop, self.hit, self.settle)


def idle(pose, t, length=2.0):
    def wave(delay=0.0):
        return math.sin(TAU * (t / length - delay))
    pose.move("body_02", z=0.9 * wave())
    pose.turn("body_02", pitch=1.5 * wave(0.05), roll=1.2 * wave(0.25))
    pose.move("head", z=0.6 * wave(0.08))
    pose.turn("head", pitch=2.2 * wave(0.15), roll=1.8 * wave(0.35))
    pose.lids(pulse(t / length, 0.56, 0.68))
    pose.loose(wave)


def walk(pose, t, length=0.6):
    """Two steps on the spot: the game itself moves the plant."""
    def wave(delay=0.0):
        return math.sin(TAU * (t / length - delay))
    hop = (1 - math.cos(2 * TAU * t / length)) / 2
    pose.move("body_01", z=5.5 * hop)
    pose.turn("body_01", pitch=4, roll=8 * wave(), yaw=7 * wave(0.25))
    pose.move("body_02", z=2.2 * hop - 1.2)
    pose.turn("body_02", pitch=3 * math.cos(2 * TAU * t / length), roll=-4 * wave(0.08))
    pose.turn("head", pitch=-4 + 3 * math.cos(2 * TAU * t / length - 0.7), roll=-5 * wave(0.12))
    for side, sign in (("l", 1), ("r", -1)):
        swing = sign * math.cos(TAU * t / length)
        pose.move(f"foot_{side}", x=6 * swing, z=4 * max(0.0, -sign * wave()) ** 2)
        pose.turn(f"foot_{side}", pitch=-14 * swing)
        pose.arms(forward=9 * -swing, side=side)
    pose.loose(lambda d: math.sin(2 * TAU * (t / length - d)), petals=5, arms=7, tails=14)


def attack(pose, t):
    """A plain lunge for plants without an attack of their own."""
    lean = track((0, 0), (0.17, -13), (0.30, 20), (0.42, 17), (0.9, 0))(t)
    pose.turn("body_01", pitch=lean * 0.5)
    pose.turn("body_02", pitch=lean * 0.7)
    pose.turn("head", pitch=lean * 0.5)
    pose.move("body_01", x=track((0, 0), (0.17, -4), (0.30, 9), (0.42, 8), (0.9, 0))(t))
    pose.arms(forward=track((0, 0), (0.2, -25), (0.33, 35), (0.9, 0))(t), lift=track((0, 0), (0.2, 14), (0.33, 4), (0.9, 0))(t))
    pose.lids(track((0, 0), (0.17, 0.35), (0.30, -0.12), (0.9, 0))(t))
    for bone in pose.plant.bones:
        if bone.startswith(("petal", "leaf")):
            pose.fold(bone, track((0, 0), (0.18, 18), (0.33, -14), (0.55, 4), (0.9, 0))(t))
        elif bone.startswith("tail"):
            pose.turn(bone, pitch=track((0, 0), (0.2, -20), (0.36, 30), (0.6, -8), (0.9, 0))(t))
    pose.turn("jaw_upper", pitch=track((0, 0), (0.18, -10), (0.3, 18), (0.45, 16), (0.9, 0))(t))
    pose.turn("jaw_lower", pitch=track((0, 0), (0.18, 6), (0.3, -10), (0.45, -9), (0.9, 0))(t))


def hit(pose, t):
    back = track((0, 0), (0.09, -17), (0.24, 6), (0.37, -2), (0.5, 0))(t)
    pose.turn("body_01", pitch=back * 0.5, yaw=track((0, 0), (0.09, 7), (0.26, -3), (0.5, 0))(t))
    pose.move("body_01", x=track((0, 0), (0.09, -6), (0.3, 0.5), (0.5, 0))(t))
    pose.move("body_02", z=track((0, 0), (0.07, -4), (0.2, 1.5), (0.5, 0))(t))
    pose.turn("body_02", pitch=back * 0.6)
    pose.turn("head", pitch=track((0, 0), (0.05, 6), (0.13, -20), (0.29, 7), (0.5, 0))(t), roll=track((0, 0), (0.12, 9), (0.3, -4), (0.5, 0))(t))
    pose.lids(track((0, 0), (0.06, 1), (0.24, 1), (0.42, 0), (0.5, 0))(t))
    pose.arms(lift=track((0, 0), (0.1, 24), (0.27, -8), (0.5, 0))(t), forward=track((0, 0), (0.1, 18), (0.3, -5), (0.5, 0))(t))
    for bone in pose.plant.bones:
        if bone.startswith(("petal", "leaf")):
            pose.fold(bone, track((0, 0), (0.1, 22), (0.26, -9), (0.5, 0))(t))
        elif bone.startswith("tail"):
            pose.turn(bone, pitch=track((0, 0), (0.12, 35), (0.3, -12), (0.5, 0))(t))
    pose.turn("jaw_upper", pitch=track((0, 0), (0.1, -7), (0.5, 0))(t))


def sleep(pose, t, length=3.0):
    def wave(delay=0.0):
        return math.sin(TAU * (t / length - delay))
    pose.move("body_02", z=-2.5 + 1.3 * wave())
    pose.turn("body_02", pitch=7 + 1.2 * wave(0.05), roll=3)
    pose.turn("head", pitch=17 + 2.5 * wave(0.1), roll=5 + 1.0 * wave(0.2))
    pose.lids(1)
    pose.arms(lift=-14)
    for bone in pose.plant.bones:
        if bone.startswith(("petal", "leaf")):
            pose.fold(bone, 14)
    pose.turn("jaw_upper", pitch=17 - 3 * wave(0.05))
    pose.turn("jaw_lower", pitch=-11 + 2 * wave(0.05))
    pose.loose(wave, petals=2.5, arms=2.5, tails=4)


def death(pose, t):
    """Staggers, wilts and stays down. The last frame is held."""
    pose.turn("body_01", pitch=track((0, 0), (0.22, -8), (0.45, 7), (0.75, 24), (0.95, 20), (1.2, 21))(t), roll=track((0, 0), (0.3, -6), (0.8, 9), (1.2, 8))(t))
    pose.move("body_02", z=track((0, 0), (0.3, 2), (0.8, -7), (0.95, -5.5), (1.2, -6))(t))
    pose.turn("body_02", pitch=track((0, 0), (0.25, -8), (0.85, 34), (1.0, 30), (1.2, 32))(t), roll=track((0, 0), (0.8, 7), (1.2, 7))(t))
    pose.turn("head", pitch=track((0, 0), (0.3, -12), (0.9, 38), (1.05, 33), (1.2, 35))(t), roll=track((0, 0), (0.9, 12), (1.2, 10))(t))
    pose.lids(track((0, 0), (0.12, 0.7), (0.3, 0.3), (0.65, 1), (1.2, 1))(t))
    pose.arms(lift=track((0, 0), (0.3, 18), (0.9, -34), (1.2, -30))(t))
    pose.arms(lift=track((0, 0), (0.35, 10), (1.0, -26), (1.2, -22))(t), joint="02")
    for bone in pose.plant.bones:
        if bone.startswith(("petal", "leaf")):
            late = 0.04 * (int(bone[-2:]) % 5)
            pose.fold(bone, track((0, 0), (0.3, -8), (0.9, 26), (1.2, 24))(t - late * (1 - t / 1.2)))
        elif bone.startswith("tail"):
            pose.turn(bone, pitch=track((0, 0), (0.4, -20), (0.9, 25), (1.2, 18))(t))
    pose.turn("jaw_upper", pitch=track((0, 0), (0.3, -8), (0.85, 14), (1.2, 12))(t))
    pose.turn("jaw_lower", pitch=track((0, 0), (0.3, 6), (0.85, 9), (1.2, 8))(t))


def common():
    return {
        "idle": Clip(2.0, idle, loop=True), "walk": Clip(0.6, walk, loop=True), "attack": Clip(0.9, attack, hit=0.3),
        "hit": Clip(0.5, hit), "sleep": Clip(3.0, sleep, loop=True), "death": Clip(1.2, death, settle=True),
    }


def clips_of(species):
    """Clips of a species module: the common ones, with its own from clips() in their place."""
    result = common()
    own = species.clips() if hasattr(species, "clips") else {}
    if set(own) - set(result):
        raise ValueError(f"Unknown clips {sorted(set(own) - set(result))}")
    result.update(own)
    for name, clip in result.items():
        if clip.loop != (name in LOOPS) or (clip.hit is None) == (name == "attack"):
            raise ValueError(f"{name}: a wrong loop or no moment of the hit")
    return result


class Actor:
    """The finished plant in motion: skins the mesh by itself, the same way the engine does."""

    def __init__(self, plant, rig, body):
        self.plant, self.rig, self.body = plant, rig, body
        self.names = [b.name for b in rig.data.bones]
        self.parents = [self.names.index(b.parent.name) if b.parent else -1 for b in rig.data.bones]
        self.rest = [np.array(b.matrix_local) for b in rig.data.bones]
        self.points = np.array([v.co for v in body.data.vertices])
        self.weights = np.zeros((len(self.points), len(self.names)))
        groups = {g.index: self.names.index(g.name) for g in body.vertex_groups}
        for v in body.data.vertices:
            for g in v.groups:
                self.weights[v.index, groups[g.group]] = g.weight

    def local(self, clip, t):
        """What every bone does by itself, as matrices around the standing plant."""
        pose = Pose(self.plant)
        clip.play(pose, t)
        result = []
        for name, rest in zip(self.names, self.rest):
            m = np.eye(4)
            m[:3, :3] = pose.turns.get(name, np.eye(3))
            m[:3, 3] = rest[:3, 3] - m[:3, :3] @ rest[:3, 3] + pose.shifts.get(name, np.zeros(3))
            result.append(m)
        if "root" in pose.turns or "root" in pose.shifts:
            raise ValueError("The bone root belongs to the game, clips must not touch it")
        low = self.skin(result)[:, 2].min()
        if low < 0 or clip.settle:
            # The plant never sinks into the floor.
            lift = np.eye(4)
            lift[2, 3] = -low
            k = self.names.index("body_01")
            result[k] = lift @ result[k]
        return result

    def skin(self, local):
        world = []
        for i, m in enumerate(local):
            world.append(m if self.parents[i] < 0 else world[self.parents[i]] @ m)
        moved = np.einsum("nij,vj->vni", np.array(world), np.hstack([self.points, np.ones((len(self.points), 1))]))
        return np.einsum("vn,vni->vi", self.weights, moved)[:, :3]

    def frame(self, clip, t):
        return self.skin(self.local(clip, t))
