"""Pictures for people: close-up, turnaround sheet, battle-size shot."""
import math
import os

import bpy
from mathutils import Matrix, Vector

# How the battle camera sees a plant, from ArenaActor.cpp: SetTargetView looks 50 degrees off the floor normal,
# and the arena with its margin fits across the narrow side of the phone.
BATTLE_PITCH = 40.0
BATTLE_SCREEN = 1080
BATTLE_RADIUS = 424.0  # The 7x7 pit: from its middle to the middle of a corner cell.


def battle_pixels():
    """Pixels in 100 units across the view."""
    return 100.0 / (2 * (BATTLE_RADIUS * 1.25 + 60.0)) * BATTLE_SCREEN


def look(yaw, pitch, target, distance, lens=None, ortho=None):
    scene = bpy.context.scene
    data = bpy.data.cameras.new("Camera")
    data.clip_end = 100000
    if ortho:
        data.type, data.ortho_scale = "ORTHO", ortho
    else:
        data.lens = lens
    camera = bpy.data.objects.new("Camera", data)
    scene.collection.objects.link(camera)
    y, p = math.radians(yaw), math.radians(pitch)
    way = Vector((math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)))
    camera.location = Vector(target) + way * distance
    camera.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    return camera


def light(yaw, pitch, energy, color, size, target=(0, 0, 50), distance=300):
    data = bpy.data.lights.new("Light", "AREA")
    data.energy, data.color, data.size = energy, color, size
    lamp = bpy.data.objects.new("Light", data)
    bpy.context.scene.collection.objects.link(lamp)
    y, p = math.radians(yaw), math.radians(pitch)
    way = Vector((math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)))
    lamp.location = Vector(target) + way * distance
    lamp.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()


def plain(name, color, emission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = m.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = 0.8
    shader.inputs["Emission Color"].default_value = (*color, 1)
    shader.inputs["Emission Strength"].default_value = emission
    return m


def disc(place, radius, depth, m):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius, depth=depth, location=place)
    bpy.context.object.data.materials.append(m)
    return bpy.context.object


def copy(body, place, yaw=0.0, wire=False):
    """Another view of the same finished mesh."""
    twin = bpy.data.objects.new("Copy", body.data.copy() if wire else body.data)
    bpy.context.scene.collection.objects.link(twin)
    twin.matrix_world = Matrix.Translation(place) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    if wire:
        m = bpy.data.materials.new("Wire")
        m.use_nodes = True
        nodes, links = m.node_tree.nodes, m.node_tree.links
        line = nodes.new("ShaderNodeWireframe")
        line.inputs["Size"].default_value = 0.22
        paint = nodes.new("ShaderNodeMix")
        paint.data_type = "RGBA"
        paint.inputs["A"].default_value = (0.55, 0.57, 0.62, 1)
        paint.inputs["B"].default_value = (0.02, 0.02, 0.05, 1)
        links.new(line.outputs[0], paint.inputs["Factor"])
        links.new(paint.outputs["Result"], nodes["Principled BSDF"].inputs["Base Color"])
        twin.data.materials.clear()
        twin.data.materials.append(m)
    return twin


def world(color, strength=1.0):
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*color, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = strength
    bpy.context.scene.world = w


def shoot(path, width, height, draft=False, samples=28):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16 if draft else samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
    scene.cycles.use_denoising = True
    scene.cycles.denoising_quality = "FAST"
    scene.cycles.denoising_prefilter = "NONE"
    # Glowing vertices only look bright; as real lamps they would slow the render down a lot.
    scene.cycles.use_light_tree = False
    for m in bpy.data.materials:
        m.cycles.emission_sampling = "NONE"
    scene.cycles.max_bounces = 4
    threads = int(os.environ.get("PLANT_THREADS", "0"))
    if threads:
        scene.render.threads_mode, scene.render.threads = "FIXED", threads
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 60 if draft and width > 600 else 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)


def clear_stage(keep):
    for thing in list(bpy.context.scene.objects):
        if thing not in keep:
            bpy.data.objects.remove(thing)


def studio(target=(0, 0, 50), scale=1.0):
    world((0.10, 0.09, 0.17), 1.0)
    s = scale * scale
    light(55, 45, 2.1e6 * s, (1.0, 0.93, 0.82), 160 * scale, target, 300 * scale)
    light(-60, 15, 0.7e6 * s, (0.62, 0.72, 1.0), 220 * scale, target, 300 * scale)
    light(200, 35, 2.0e6 * s, (0.75, 0.6, 1.0), 120 * scale, target, 300 * scale)


def backdrop(m):
    bpy.ops.mesh.primitive_plane_add(size=60000, location=(0, 0, -6))
    bpy.context.object.data.materials.append(m)


def close(body, path, draft=False):
    clear_stage([body, body.parent])
    body.hide_render = False
    studio()
    backdrop(plain("Floor", (0.045, 0.035, 0.09)))
    disc((0, 0, -3), 46, 6, plain("Stand", (0.13, 0.10, 0.22)))
    look(28, 13, (0, 0, 49), 420, lens=98)
    shoot(path, 1024, 1024, draft)


VIEWS = (0, 35, 90, 145, 180)


def sheet(body, path, draft=False):
    """Upper row: front, three-quarter, side, back three-quarter, back, the mesh. Lower row: all around from above, as in a battle."""
    clear_stage([body, body.parent])
    body.hide_render = True
    gap, drop, count = 122, 138, len(VIEWS) + 1
    middle = (0, 0, 50 - drop / 2)
    studio(middle, 2.1)
    stand = plain("Stand", (0.13, 0.10, 0.22))
    for i in range(count):
        place = Vector((0, (i - (count - 1) / 2) * gap, 0))
        disc(place - Vector((0, 0, 3)), 44, 6, stand)
        last = i == count - 1
        copy(body, place, 35 if last else VIEWS[i], wire=last)
        above = copy(body, place, 0)
        lean = Matrix.Rotation(math.radians(BATTLE_PITCH - 8), 4, "Y")
        above.matrix_world = Matrix.Translation(place - Vector((0, 0, drop - 45))) @ lean @ Matrix.Translation((0, 0, -50)) @ Matrix.Rotation(math.radians(i * 60), 4, "Z")
    look(0, 8, middle, 3000, ortho=gap * count + 24)
    shoot(path, 2400, 900, draft)
    body.hide_render = False


def battle(bodies, path, draft=False, zoom=1):
    """Plants on arena tiles exactly as large as in a battle on a 1080 pixel wide phone."""
    clear_stage([b for b in bodies] + [b.parent for b in bodies])
    world((0.5, 0.5, 0.55), 0.55)
    data = bpy.data.lights.new("Sun", "SUN")
    data.energy = 2.6
    data.use_shadow = False
    sun = bpy.data.objects.new("Sun", data)
    bpy.context.scene.collection.objects.link(sun)
    tiles = [plain("Tile", (0.3, 0.25, 0.2)), plain("Tile2", (0.24, 0.2, 0.16))]
    count = len(bodies)
    for x in range(-2, 3):
        for y in range(-1, count * 2):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x * 100, y * 100, -5))
            bpy.context.object.scale = (97, 97, 10)
            bpy.context.object.data.materials.append(tiles[(x + y) % 2])
    team = [plain("Ours", (0.05, 1.0, 0.15)), plain("Foe", (1.0, 0.04, 0.04))]
    for i, body in enumerate(bodies):
        body.hide_render = True
        for j in range(2):
            place = Vector((0, (i * 2 + j) * 100, 0))
            disc(place + Vector((0, 0, 4)), 38, 6, team[j])
            copy(body, place + Vector((0, 0, 5)), 40 if j == 0 else -150)
    middle = (0, (count * 2 - 1) * 50, 45)
    width = count * 200 + 40
    camera = look(0, BATTLE_PITCH, middle, 6000, ortho=width)
    # The game light hangs on the camera: 25 degrees down, 20 to the right.
    bpy.context.view_layer.update()
    sun.matrix_world = camera.matrix_world @ Matrix.Rotation(math.radians(-20), 4, "Y") @ Matrix.Rotation(math.radians(-25), 4, "X")
    pixels = battle_pixels() / 100 * zoom
    shoot(path, round(width * pixels), round(190 * pixels), draft)
    for body in bodies:
        body.hide_render = False


def trio(bodies, path, draft=False):
    """Several plants side by side on the same stage."""
    clear_stage([b for b in bodies] + [b.parent for b in bodies])
    gap, count = 108, len(bodies)
    studio((0, 0, 50), 1.5)
    backdrop(plain("Floor", (0.045, 0.035, 0.09)))
    stand = plain("Stand", (0.13, 0.10, 0.22))
    for i, body in enumerate(bodies):
        body.hide_render = True
        place = Vector((0, (i - (count - 1) / 2) * gap, 0))
        disc(place - Vector((0, 0, 3)), 46, 6, stand)
        copy(body, place, 22)
    look(0, 10, (0, 0, 50), 1500, ortho=gap * count + 12)
    shoot(path, 1680, 620, draft)
    for body in bodies:
        body.hide_render = False


def posed(body, points, place, yaw):
    """A copy of the plant frozen in a moment of a clip."""
    mesh = body.data.copy()
    mesh.vertices.foreach_set("co", points.ravel())
    mesh.update()
    twin = bpy.data.objects.new("Moment", mesh)
    bpy.context.scene.collection.objects.link(twin)
    twin.matrix_world = Matrix.Translation(place) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    return twin


def moments(clip, count=8):
    """Evenly spread times, one of them exactly at the hit. A loop does not show its first moment twice."""
    times = [clip.length * i / (count if clip.loop else count - 1) for i in range(count)]
    if clip.hit is not None:
        # An attack is over in a blink: more moments around the hit.
        times = [0.0, clip.hit * 0.3, clip.hit * 0.6, clip.hit * 0.8, clip.hit, clip.hit * 1.3, clip.hit * 2, clip.length * 0.8]
    return times


def storyboard(actor, clip, path, draft=False):
    """Moments of a clip from left to right: from three quarters above, from the side below. The line is the floor."""
    clear_stage([actor.body, actor.rig])
    actor.body.hide_render = True
    times = moments(clip)
    gap, drop, count = 132, 132, len(times)
    middle = (0, 0, 50 - drop / 2)
    studio(middle, 2.4)
    floor = plain("Stand", (0.13, 0.10, 0.22))
    for row, yaw in enumerate((35, 90)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -row * drop - 1))
        bpy.context.object.scale = (90, gap * count + 200, 2)
        bpy.context.object.data.materials.append(floor)
        for i, t in enumerate(times):
            posed(actor.body, actor.frame(clip, t), Vector((0, (i - (count - 1) / 2) * gap, -row * drop)), yaw)
    look(0, 5, middle, 3000, ortho=gap * count + 24)
    shoot(path, 1920, 500, draft, samples=16)
    actor.body.hide_render = False


def film(actor, clip, folder, size=360, step=2):
    """Frames of a clip in the battle light for a moving picture. Returns their paths."""
    clear_stage([actor.body, actor.rig])
    actor.body.hide_render = True
    studio()
    backdrop(plain("Floor", (0.045, 0.035, 0.09)))
    disc((0, 0, -3), 46, 6, plain("Stand", (0.13, 0.10, 0.22)))
    look(38, 14, (0, 0, 47), 420, lens=88)
    paths, twin = [], None
    for frame in range(0, clip.frames, step):
        if twin:
            bpy.data.objects.remove(twin)
        twin = posed(actor.body, actor.frame(clip, frame / 30), Vector((0, 0, 0)), 0)
        paths.append(folder / f"{frame:03d}.png")
        shoot(paths[-1], size, size, samples=12)
    actor.body.hide_render = False
    return paths
