"""Общее для любой сцены: очистка, камера, лампа, космос. О корабле и кабине ничего не знает."""
import math
import random

import bpy
from mathutils import Vector

SPACE_LAYER = "Backdrop"


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _collection(name):
    found = bpy.data.collections.get(name)
    if not found:
        found = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(found)
    return found


def place_in(obj, collection):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    _collection(collection).objects.link(obj)
    return obj


def add_camera(name, location, target, fov_h, aspect=1080 / 1920):
    data = bpy.data.cameras.new(name)
    data.sensor_fit, data.angle = "HORIZONTAL", math.radians(fov_h)
    data.clip_end = 2000
    camera = bpy.data.objects.new(name, data)
    camera.location = location
    camera.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(camera)
    return place_in(camera, "Cameras")


def light(name, kind, location, target, energy, color, **settings):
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
    return place_in(lamp, "Lights")


def flat(name, color, strength):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    glow, out = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial")
    glow.inputs["Color"].default_value, glow.inputs["Strength"].default_value = (*color, 1), strength
    links.new(glow.outputs[0], out.inputs[0])
    return material


def planet(name, location, radius, color, ring_color, light_from):
    import bmesh
    from .shapes import stable_mesh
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
        stable_mesh(bm, mesh)
        bm.free()
        obj = bpy.data.objects.new(mesh.name, mesh)
        obj.location, obj.rotation_euler = location, (math.radians(20), math.radians(24), 0)
        bpy.context.scene.collection.objects.link(obj)
        place_in(obj, SPACE_LAYER)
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


def space_world(colors=((0.006, 0.010, 0.036), (0.016, 0.026, 0.085), (0.085, 0.025, 0.13)), scale=5.5, fill_strength=0.42):
    """Небо с туманностью: видит только камера; предметы освещает ровная заливка. colors: от тёмного к светлому."""
    world = bpy.data.worlds.new("Space")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    coords, noise, ramp = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, 5
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.36, (*colors[0], 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.72, (*colors[2], 1)
    middle = ramp.color_ramp.elements.new(0.54)
    middle.color = (*colors[1], 1)
    sky, fill = nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeBackground")
    fill.inputs["Color"].default_value, fill.inputs["Strength"].default_value = (0.42, 0.46, 0.75, 1), fill_strength
    path, mix, out = nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader"), nodes.new("ShaderNodeOutputWorld")
    links.new(coords.outputs["Generated"], noise.inputs["Vector"])
    links.new(noise.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], sky.inputs["Color"])
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(fill.outputs[0], mix.inputs[1])
    links.new(sky.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs[0])


def stars(place, groups=(("white", (0.75, 0.86, 1.0), 800), ("warm", (1.0, 0.62, 0.35), 160), ("pink", (1.0, 0.3, 0.65), 90)), sizes=(0.07, 0.07, 0.1, 0.1, 0.14, 0.24), seed=7):
    """Звёзды: place(rnd) возвращает место очередной звезды."""
    import bmesh
    rnd = random.Random(seed)
    for tint, color, count in groups:
        bm = bmesh.new()
        for _ in range(count):
            where = Vector(place(rnd))
            made = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rnd.choice(sizes))
            bmesh.ops.translate(bm, vec=where, verts=made["verts"])
        mesh = bpy.data.meshes.new("Stars_" + tint)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(flat("Stars_" + tint, color, 1.3))
        cloud = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(cloud)
        place_in(cloud, SPACE_LAYER)
