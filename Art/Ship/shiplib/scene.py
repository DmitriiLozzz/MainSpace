"""Сборка сцены: части корабля, точки, камеры, свет и фон."""
import importlib
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import layout  # noqa: E402
from .shapes import Builder  # noqa: E402

SPACE_LAYER = "Backdrop"
LIGHT_TINT = {"amber": (1, 0.80, 0.55), "red": (1, 0.72, 0.66), "green": (0.92, 1, 0.82), "blue": (0.75, 0.88, 1),
              "violet": (0.90, 0.80, 1), "teal": (0.95, 1, 0.92)}


class Context:
    """Передаётся в build(ctx) каждой части."""

    def __init__(self, name):
        self.name = name
        self.room = layout.ROOMS.get(name)
        self.size = self.room["size"] if self.room else None
        self.layout = layout
        self.b = Builder(name.capitalize())


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _collection(name):
    found = bpy.data.collections.get(name)
    if not found:
        found = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(found)
    return found


def _place(obj, collection):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    _collection(collection).objects.link(obj)
    return obj


def build_part(name):
    ctx = Context(name)
    importlib.import_module(f"parts.{name}").build(ctx)
    origin = ctx.room["origin"] if ctx.room else (0, 0, 0)
    return _place(ctx.b.finish(origin), "Ship")


def build(names=None):
    """Собирает части и точки. Возвращает {имя: объект}."""
    parts = {}
    for name in names or layout.PARTS:
        parts[name] = build_part(name)
        if name in layout.ROOMS:
            _points(name)
    _cameras()
    return parts


def _points(name):
    room = layout.ROOMS[name]
    points = {"Entry": room["entry"]}
    if "trader" in room:
        points["Trader"] = room["trader"]
    for key, label in (("pots", "Pot"), ("goods", "Good")):
        for i, point in enumerate(room.get(key, ()), 1):
            points[f"{label}_{i}"] = point
    for label, point in points.items():
        empty = bpy.data.objects.new(f"{label}_{name}" if label in ("Entry", "Trader") else label, None)
        empty.empty_display_size, empty.location = 0.25, layout.world(name, point)
        bpy.context.scene.collection.objects.link(empty)
        _place(empty, "Points")


def add_camera(name, location, target, fov_h, aspect=1080 / 1920):
    data = bpy.data.cameras.new(name)
    data.sensor_fit, data.angle = "HORIZONTAL", math.radians(fov_h)
    data.clip_end = 2000
    camera = bpy.data.objects.new(name, data)
    camera.location = location
    camera.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(camera)
    return _place(camera, "Cameras")


def _cameras():
    for name in layout.ROOMS:
        add_camera("Cam_" + name, **layout.camera(name))
    # Корабль по ширине с запасом.
    lo, hi = layout.SHIP_MIN, layout.SHIP_MAX
    x, z = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    fov = 17.0
    distance = (hi[0] - lo[0]) / 2 * 1.04 / math.tan(math.radians(fov / 2))
    bpy.context.scene.camera = add_camera("Cam_cutaway", (x, -distance - 2, z + 2), (x, 0, z), fov)
    add_camera("Cam_side", (x - 14, distance + 2, z + 3), (x, 0, z), fov)


def _light(name, kind, location, target, energy, color, **settings):
    data = bpy.data.lights.new(name, kind)
    data.energy, data.color = energy, color
    for key, value in settings.items():
        setattr(data, key, value)
    lamp = bpy.data.objects.new(name, data)
    lamp.location = location
    lamp.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    lamp.visible_camera = False
    lamp.visible_glossy = False
    bpy.context.scene.collection.objects.link(lamp)
    return _place(lamp, "Lights")


def add_lights(names=None):
    """Свет только для рендера: в игру не экспортируется."""
    for name in names or layout.ROOMS:
        if name not in layout.ROOMS:
            continue
        room = layout.ROOMS[name]
        (x, y, z), (w, _, h) = room["origin"], room["size"]
        tint = LIGHT_TINT[room["theme"]]
        _light("L_top_" + name, "AREA", (x, -0.9, z + h - 0.34), (x, -0.2, z), 20 * w, tint, shape="RECTANGLE", size=w * 0.8, size_y=1.2)
        _light("L_back_" + name, "AREA", (x, 0.7, z + h - 0.34), (x, 1.1, z), 14 * w, tint, shape="RECTANGLE", size=w * 0.8, size_y=0.8)
        _light("L_front_" + name, "AREA", (x, -4.2, z + h * 0.8), (x, 1.0, z + h * 0.45), 22 * w, tint, shape="RECTANGLE", size=w * 0.8, size_y=h * 0.5)
    _light("Key", "SUN", (-20, -40, 45), (0, 0, 10), 1.5, (0.86, 0.90, 1.0), angle=0.15)
    _light("KeyBack", "SUN", (16, 40, 45), (0, 0, 10), 1.9, (0.86, 0.90, 1.0), angle=0.15)
    _light("RimCyan", "AREA", (-24, 6, 14), (0, 0, 12), 9000, (0.15, 0.65, 1.0), size=14)
    _light("RimPink", "AREA", (24, 6, 18), (0, 0, 14), 8000, (1.0, 0.18, 0.6), size=14)


def _flat(name, color, strength):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    glow, out = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial")
    glow.inputs["Color"].default_value, glow.inputs["Strength"].default_value = (*color, 1), strength
    links.new(glow.outputs[0], out.inputs[0])
    return material


def _planet(name, location, radius, color, ring_color, light_from):
    import bmesh
    for part in ("body", "ring"):
        bm = bmesh.new()
        if part == "body":
            bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=radius)
        else:
            rows = [[bm.verts.new((r * math.cos(a), r * math.sin(a), 0)) for a in (2 * math.pi * i / 96 for i in range(96))] for r in (radius * 1.4, radius * 1.95)]
            for i in range(96):
                bm.faces.new((rows[0][i], rows[0][(i + 1) % 96], rows[1][(i + 1) % 96], rows[1][i]))
        for face in bm.faces:
            face.smooth = True
        mesh = bpy.data.meshes.new(f"{name}_{part}")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(mesh.name, mesh)
        obj.location, obj.rotation_euler = location, (math.radians(20), math.radians(24), 0)
        bpy.context.scene.collection.objects.link(obj)
        _place(obj, SPACE_LAYER)
        # Свет на планете рисуем сами: лампы корабля до неё не достают.
        material = bpy.data.materials.new(f"{name}_{part}")
        material.use_nodes = True
        nodes, links = material.node_tree.nodes, material.node_tree.links
        nodes.clear()
        geometry, dot = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeVectorMath")
        ramp, glow, out = nodes.new("ShaderNodeValToRGB"), nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial")
        dot.operation = "DOT_PRODUCT"
        dot.inputs[1].default_value = Vector(light_from).normalized()
        links.new(geometry.outputs["Normal"], dot.inputs[0])
        links.new(dot.outputs["Value"], ramp.inputs[0])
        base = color if part == "body" else ring_color
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.0, (*(c * 0.10 for c in base), 1)
        ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.95, (*base, 1)
        links.new(ramp.outputs[0], glow.inputs["Color"])
        if part == "ring":
            glow.inputs["Color"].default_value = (*base, 1)
            links.remove(glow.inputs["Color"].links[0])
        links.new(glow.outputs[0], out.inputs[0])
        mesh.materials.append(material)


def add_backdrop():
    """Туманность, звёзды и планета с кольцом, как в порту."""
    import bmesh
    world = bpy.data.worlds.new("Space")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    coords, noise, ramp = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 5.5, 5
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.36, (0.006, 0.010, 0.036, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.72, (0.085, 0.025, 0.13, 1)
    middle = ramp.color_ramp.elements.new(0.54)
    middle.color = (0.016, 0.026, 0.085, 1)
    sky, fill = nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeBackground")
    fill.inputs["Color"].default_value, fill.inputs["Strength"].default_value = (0.42, 0.46, 0.75, 1), 0.42
    path, mix, out = nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader"), nodes.new("ShaderNodeOutputWorld")
    links.new(coords.outputs["Generated"], noise.inputs["Vector"])
    links.new(noise.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], sky.inputs["Color"])
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(fill.outputs[0], mix.inputs[1])
    links.new(sky.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs[0])

    rnd = random.Random(7)
    for tint, color, count in (("white", (0.75, 0.86, 1.0), 800), ("warm", (1.0, 0.62, 0.35), 160), ("pink", (1.0, 0.3, 0.65), 90)):
        bm = bmesh.new()
        for i in range(count):
            place = Vector((rnd.uniform(-95, 95), rnd.choice((-300, 300)) + rnd.uniform(-8, 8), rnd.uniform(-90, 120)))
            size = rnd.choice((0.07, 0.07, 0.1, 0.1, 0.14, 0.24))
            made = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=size)
            bmesh.ops.translate(bm, vec=place, verts=made["verts"])
        mesh = bpy.data.meshes.new("Stars_" + tint)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(_flat("Stars_" + tint, color, 1.3))
        stars = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(stars)
        _place(stars, SPACE_LAYER)
    _planet("Planet", (32, 260, 57), 13, (0.50, 0.13, 0.52), (0.20, 0.10, 0.12), (-0.7, -0.6, 0.6))
    _planet("Moon", (-38, 270, -11), 4.5, (0.22, 0.36, 0.50), (0.1, 0.2, 0.3), (-0.7, -0.6, 0.6))
    _planet("PlanetBack", (44, -250, 50), 13, (0.50, 0.13, 0.52), (0.20, 0.10, 0.12), (0.7, 0.6, 0.6))
