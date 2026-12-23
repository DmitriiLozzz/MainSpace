"""A plant in the making: parts, skeleton, baked shading and the final Blender objects."""
import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from .rules import CORE_BONES, EXTRA_BONES, HEIGHT, MAX_INFLUENCES
from .shapes import Part, unit


class Plant:
    """`name` is the English asset name: SK_<name>."""

    def __init__(self, name, title, species, height=HEIGHT):
        self.name, self.title, self.species = name, title, species
        self.height = height
        self.parts = []
        self.bones = {}
        self.lid_close, self.lid_tilt = 92, 0

    def add(self, *parts):
        """Takes parts and lists of parts, returns the first one."""
        first = None
        for part in parts:
            if not isinstance(part, Part):
                part = self.add(*part)
            else:
                self.parts.append(part)
            first = first or part
        return first

    def add_pair(self, part):
        """The left part and its mirrored right copy."""
        return self.add(part, part.mirrored())

    def bone(self, name, head, tail, parent=None):
        """`parent` is needed for extra bones; for the core ones it replaces the usual parent."""
        if name not in CORE_BONES and not EXTRA_BONES.match(name):
            raise ValueError(f"Bone name {name} is not in the rules, see README")
        self.bones[name] = (np.asarray(head, dtype=float), np.asarray(tail, dtype=float), parent or CORE_BONES.get(name))

    def bone_pair(self, name, head, tail, parent=None):
        """`name` is the left bone."""
        self.bone(name, head, tail, parent)
        flip = np.array([1, -1, 1])
        right = "_".join("r" if w == "l" else w for w in name.split("_"))
        self.bone(right, np.asarray(head) * flip, np.asarray(tail) * flip,
                  parent and "_".join("r" if w == "l" else w for w in parent.split("_")))

    def eye_bones(self, center, radius, parent=None, close=92, tilt=0):
        """Eyes and lids for a face with the left eye at `center`. The lids shut when turned by `close` degrees,
        `tilt` is the `roll` given to eyelid(): shutting makes the rim level."""
        self.lid_close, self.lid_tilt = close, tilt
        c = np.asarray(center, dtype=float)
        self.bone_pair("eye_l", c, c + [radius, 0, 0], parent)
        self.bone_pair("lid_l", c, c + [0, 0, radius], parent)

    def triangles(self):
        return sum(p.triangles() for p in self.parts)

    def bake_shading(self, strength=0.6, distance=26.0, rays=40):
        """Soft shadows in the folds, burnt into the colours: the game has no such lighting on a phone."""
        points, faces = [], []
        for part in self.parts:
            faces += [tuple(i + len(points) for i in f) for f in part.faces]
            points += [tuple(p) for p in part.p]
        tree = BVHTree.FromPolygons(points, faces)
        k = np.arange(rays) + 0.5
        golden = np.pi * (1 + 5 ** 0.5) * k
        z = 1 - 2 * k / rays
        sphere = np.stack([np.cos(golden) * np.sqrt(1 - z * z), np.sin(golden) * np.sqrt(1 - z * z), z], axis=-1)
        for part in self.parts:
            if part.occlusion <= 0:
                continue
            normals = part_normals(part)
            dark = np.zeros(len(part.p))
            for i, (p, n) in enumerate(zip(part.p, normals)):
                facing = sphere @ n
                total = hit = 0.0
                start = p + n * 0.4
                for way, c in zip(sphere, facing):
                    if c <= 0.05:
                        continue
                    total += c
                    _, _, _, d = tree.ray_cast(tuple(start + way * 0.1), tuple(way), distance)
                    if d is not None:
                        hit += c * (1 - d / distance)
                dark[i] = hit / total if total else 0.5
            # Neighbours share the shade, so single buried vertices leave no spots.
            for _ in range(2):
                add, count = dark.copy(), np.ones(len(dark))
                for f in part.faces:
                    for a, b in zip(f, f[1:] + f[:1]):
                        add[a] += dark[b]
                        count[a] += 1
                dark = add / count
            dark = np.clip(dark, 0, 0.9) * strength * part.occlusion

            def shade(c, d):
                c = np.asarray(c, dtype=float).copy()
                d = d * (1 - c[..., 3:4])
                # A power keeps the shade juicy, a factor darkens white too.
                c[..., :3] = np.clip(c[..., :3], 0, 1) ** (1 + 0.9 * d) * (1 - 0.55 * d)
                return c
            part.color = shade(part.color, dark[:, None])
            if part.corner is not None:
                part.corner = [shade(c, dark[list(f)][:, None]) for c, f in zip(part.corner, part.faces)]

    def build(self):
        """Creates the armature and the single skinned mesh in the current scene."""
        missing = [b for b in CORE_BONES if b not in self.bones and b != "root"]
        if missing:
            raise ValueError(f"{self.name}: no bones {missing}")
        low = min(p.p[:, 2].min() for p in self.parts)
        if abs(low) > 0.6:
            raise ValueError(f"{self.name}: the lowest point is at {low:.2f}, must be 0")
        for part in self.parts:
            part.p = part.p - [0, 0, low]
        # Every plant ends up exactly as tall as it should be.
        scale = self.height / max(p.p[:, 2].max() for p in self.parts)
        if abs(scale - 1) > 0.15:
            raise ValueError(f"{self.name}: modelled {self.height / scale:.0f} tall, bring it closer to {self.height:.0f}")
        for part in self.parts:
            part.p = part.p * scale
        self.bones = {n: ((h - [0, 0, low]) * scale, (t - [0, 0, low]) * scale, p) for n, (h, t, p) in self.bones.items()}
        self.bake_shading()

        bones = {"root": (np.zeros(3), np.array([0.0, 10.0, 0.0]), None), **self.bones}
        data = bpy.data.armatures.new("Armature")
        # Unreal drops a node with exactly this name and keeps `root` as the first bone.
        rig = bpy.data.objects.new("Armature", data)
        bpy.context.scene.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for name, (head, tail, _) in bones.items():
            b = data.edit_bones.new(name)
            b.head, b.tail = head, tail
        for name, (_, _, parent) in bones.items():
            if parent:
                data.edit_bones[name].parent = data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")

        points = np.vstack([p.p for p in self.parts])
        faces, corners, offset = [], [], 0
        weights = {}
        for part in self.parts:
            if not part.weights:
                raise ValueError(f"{self.name}: a part has no bones")
            for q, f in enumerate(part.faces):
                faces.append([i + offset for i in f])
                corners.extend(part.color[list(f)] if part.corner is None else part.corner[q])
            for name, w in part.weights.items():
                weights.setdefault(name, []).extend((i + offset, float(x)) for i, x in enumerate(w) if x > 0.01)
            offset += len(part.p)
        mesh = bpy.data.meshes.new(f"SK_{self.name}")
        mesh.from_pydata([tuple(p) for p in points], [], faces)
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        layer = mesh.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
        layer.data.foreach_set("color_srgb", np.clip(np.array(corners), 0, 1).ravel())
        mesh.color_attributes.active_color = layer
        mesh.validate()
        body = bpy.data.objects.new(f"SK_{self.name}", mesh)
        bpy.context.scene.collection.objects.link(body)
        unknown = set(weights) - set(bones)
        if unknown:
            raise ValueError(f"{self.name}: weights for missing bones {unknown}")
        for name in bones:
            group = body.vertex_groups.new(name=name)
            for i, w in weights.get(name, []):
                group.add([i], w, "REPLACE")
        bpy.context.view_layer.objects.active = body
        body.select_set(True)
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=MAX_INFLUENCES)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
        clean = bmesh.new()
        clean.from_mesh(mesh)
        bmesh.ops.dissolve_degenerate(clean, dist=0.02, edges=clean.edges)
        clean.to_mesh(mesh)
        clean.free()
        body.parent = rig
        body.modifiers.new("Armature", "ARMATURE").object = rig
        mesh.materials.append(material())
        return rig, body


def part_normals(part):
    n = np.zeros_like(part.p)
    for f in part.faces:
        for k in range(1, len(f) - 1):
            c = np.cross(part.p[f[k]] - part.p[f[0]], part.p[f[k + 1]] - part.p[f[0]])
            n[[f[0], f[k], f[k + 1]]] += c
    return unit(n)


def material():
    """The one material of the pack: vertex colour, alpha is the share of its own light."""
    m = bpy.data.materials.get("M_Plant")
    if m:
        return m
    m = bpy.data.materials.new("M_Plant")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.55
    shader.inputs["Specular IOR Level"].default_value = 0.35
    color = nodes.new("ShaderNodeVertexColor")
    color.layer_name = "Color"
    links.new(color.outputs["Color"], shader.inputs["Base Color"])
    links.new(color.outputs["Color"], shader.inputs["Emission Color"])
    links.new(color.outputs["Alpha"], shader.inputs["Emission Strength"])
    # Unreal does not draw the back of a face, so holes must show in our pictures too.
    side, clear, either = (nodes.new(f"ShaderNode{n}") for n in ("NewGeometry", "BsdfTransparent", "MixShader"))
    links.new(side.outputs["Backfacing"], either.inputs[0])
    links.new(shader.outputs[0], either.inputs[1])
    links.new(clear.outputs[0], either.inputs[2])
    links.new(either.outputs[0], nodes["Material Output"].inputs["Surface"])
    return m
