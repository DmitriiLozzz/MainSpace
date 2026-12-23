"""Сборка кабины: части, точки, камеры, свет и космос за окном."""
import importlib
import math

import bpy

import dummies
import layout
from shiplib import stage
from shiplib.shapes import Builder

PREFIX = "SM_Cabin_"


class Context:
    def __init__(self, name):
        self.name, self.layout = name, layout
        self.b = Builder(name.capitalize(), PREFIX)


def build():
    """Части кабины: {имя: объект}. Колесо стоит на своей оси, остальное в нуле."""
    parts = {}
    for name in layout.PARTS:
        ctx = Context(name)
        importlib.import_module(f"parts.{name}").build(ctx)
        parts[name] = stage.place_in(ctx.b.finish(layout.ORIGINS.get(name, (0, 0, 0))), "Cabin")
    for name in layout.CAMERAS:
        cam = layout.CAMERAS[name]
        stage.add_camera("Cam_" + name, cam["location"], cam["target"], cam["fov_h"])
    bpy.context.scene.camera = bpy.data.objects["Cam_seat"]
    for i, point in enumerate(layout.pots(), 1):
        empty = bpy.data.objects.new(f"Pot_{i}", None)
        empty.empty_display_size, empty.location = 0.1, point
        bpy.context.scene.collection.objects.link(empty)
        stage.place_in(empty, "Points")
    bpy.context.view_layer.update()
    return parts


def add_lights():
    """Свет только для рендера: в игру не экспортируется."""
    warm, sky = (1.0, 0.86, 0.66), (0.55, 0.75, 1.0)
    stage.light("Ceiling", "AREA", (-0.7, 0, 3.3), (0.4, 0, 0), 30, warm, shape="RECTANGLE", size=2.2, size_y=2.4)
    stage.light("Key", "AREA", (-1.6, 0.4, 3.0), (2.2, 0, 1.0), 38, warm, size=1.6)
    stage.light("Front", "AREA", (-1.15, 0, 1.9), (2.2, 0, 0.8), 34, warm, size=1.0)
    stage.light("Window", "AREA", (2.55, 0, 2.6), (0.6, 0, 0.2), 30, sky, shape="RECTANGLE", size=2.6, size_y=1.2)
    for s, tint in ((1, (0.80, 1.0, 0.72)), (-1, (0.86, 0.74, 1.0))):
        stage.light(f"Side{s}", "AREA", (1.2, s * 0.6, 2.65), (2.3, s * 1.2, 1.4), 16, tint, size=0.8)
        stage.light(f"Lantern{s}", "POINT", (1.72, s * 1.02, 2.78), (0, 0, 0), 9, (1.0, 0.62, 0.22), shadow_soft_size=0.12)


def add_backdrop():
    """Яркая туманность, звёзды и планета с кольцом прямо за окном."""
    stage.space_world(((0.010, 0.022, 0.10), (0.035, 0.06, 0.26), (0.30, 0.06, 0.34)), scale=2.6, fill_strength=0.5)
    stage.stars(lambda rnd: (300 + rnd.uniform(-8, 8), rnd.uniform(-170, 170), rnd.uniform(-60, 190)), sizes=(0.22, 0.3, 0.3, 0.45, 0.7), seed=11)
    stage.planet("Planet", (270, -22, 62), 26, (0.78, 0.24, 0.72), (0.95, 0.50, 0.30), (-0.75, 0.55, 0.5))
    stage.planet("Moon", (280, 58, 92), 8, (0.25, 0.65, 0.85), (0.15, 0.4, 0.6), (-0.75, -0.3, 0.5))


def finish():
    """Всё, что нужно для картинки, но не для игры."""
    dummies.add(layout)
    add_lights()
    add_backdrop()


def use_aspect(name, aspect):
    """Угол камеры для экрана с другими сторонами."""
    bpy.data.objects["Cam_" + name].data.angle = math.radians(layout.fov_for(name, aspect))
