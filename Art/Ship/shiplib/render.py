"""Рендер Cycles на процессоре."""
from pathlib import Path

import bpy


def setup(samples):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.sample_clamp_indirect = 4
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.use_persistent_data = True


def _bloom(path, strength=0.5):
    """Мягкое свечение неона поверх готовой картинки."""
    from PIL import Image, ImageChops, ImageFilter
    image = Image.open(path).convert("RGB")
    size = image.width / 1080
    # Светятся только насыщенные яркие точки: белые стены ореола не дают.
    hsv = image.convert("HSV")
    _, s, v = hsv.split()
    mask = ImageChops.multiply(s.point(lambda x: max(0, min(255, (x - 150) * 3))), v.point(lambda x: max(0, min(255, (x - 215) * 7))))
    bright = Image.composite(image, Image.new("RGB", image.size), mask)
    glowing = image
    for radius, k in ((5, 0.6), (18, 0.55), (48, 0.4)):
        halo = bright.filter(ImageFilter.GaussianBlur(radius * size)).point(lambda x, k=k: int(min(255, x * k * strength * 2)))
        glowing = ImageChops.screen(glowing, halo)
    # Сам неон сохраняет цвет палитры, ореол ложится только вокруг.
    Image.composite(image, glowing, mask).save(path)


def shoot(camera, path, size=(1080, 1920), samples=48, scale=1.0):
    setup(samples)
    scene = bpy.context.scene
    scene.camera = bpy.data.objects[camera]
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = round(100 * scale)
    scene.render.image_settings.file_format = "PNG"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    _bloom(path)
    print("Рендер:", path)
