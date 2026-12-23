"""Палитра и три материала корабля. Цвета линейные, как FLinearColor в PortModel.cpp."""
import bpy

MATTE, METAL, GLOW = 0, 1, 2
MATERIAL_NAMES = ("M_Ship_Matte", "M_Ship_Metal", "M_Ship_Glow")
GRID = 10          # ячеек по стороне
CELL = 12          # пикселей в ячейке
GLOW_STRENGTH = 1.0
ROUGHNESS, METALLIC = (0.62, 0.36, 0.5), (0.0, 0.55, 0.0)
TEXTURE_NAME = "T_Ship_Palette"

# имя: (цвет, материал)
COLORS = {
    # из PortModel.cpp
    "metal": ((0.035, 0.04, 0.07), METAL),
    "light_metal": ((0.08, 0.09, 0.14), METAL),
    "dark": ((0.008, 0.008, 0.012), MATTE),
    "bone": ((0.75, 0.75, 0.7), MATTE),
    "sail": ((0.30, 0.03, 0.08), MATTE),
    "sail_light": ((0.42, 0.06, 0.11), MATTE),
    "pink": ((1.0, 0.05, 0.45), GLOW),
    "cyan": ((0.02, 0.7, 1.0), GLOW),
    "amber": ((1.0, 0.45, 0.03), GLOW),
    # корпус
    "hull": ((0.105, 0.085, 0.165), MATTE),
    "hull_b": ((0.135, 0.105, 0.205), MATTE),
    "hull_dark": ((0.045, 0.04, 0.08), MATTE),
    "cut": ((0.16, 0.16, 0.26), MATTE),
    "steel": ((0.30, 0.33, 0.44), METAL),
    "brass": ((0.62, 0.34, 0.09), METAL),
    "gold": ((0.95, 0.55, 0.08), METAL),
    "wood": ((0.26, 0.12, 0.05), MATTE),
    "wood_light": ((0.42, 0.22, 0.09), MATTE),
    "wood_dark": ((0.12, 0.055, 0.028), MATTE),
    "rope": ((0.50, 0.36, 0.18), MATTE),
    # свечение
    "flame": ((1.0, 0.72, 0.2), GLOW),
    "red_glow": ((1.0, 0.08, 0.05), GLOW),
    "green_glow": ((0.15, 1.0, 0.2), GLOW),
    "violet_glow": ((0.45, 0.12, 1.0), GLOW),
    "teal_glow": ((0.05, 0.9, 0.6), GLOW),
    "blue_glow": ((0.06, 0.28, 1.0), GLOW),
    "warm_white": ((1.0, 0.82, 0.55), GLOW),
    "cool_white": ((0.72, 0.9, 1.0), GLOW),
    "space": ((0.018, 0.035, 0.14), GLOW),
    "space_violet": ((0.12, 0.04, 0.25), GLOW),
    "screen": ((0.01, 0.09, 0.16), GLOW),
    "screen_violet": ((0.06, 0.02, 0.17), GLOW),
    # трюм
    "hold_wall": ((0.46, 0.27, 0.13), MATTE),
    "hold_back": ((0.56, 0.35, 0.17), MATTE),
    "hold_floor": ((0.25, 0.13, 0.065), MATTE),
    # шлюз
    "airlock_wall": ((0.42, 0.11, 0.10), MATTE),
    "airlock_back": ((0.50, 0.16, 0.13), MATTE),
    "airlock_floor": ((0.17, 0.10, 0.12), MATTE),
    "hazard": ((0.85, 0.50, 0.04), MATTE),
    # плантация
    "plant_wall": ((0.24, 0.44, 0.22), MATTE),
    "plant_back": ((0.33, 0.55, 0.29), MATTE),
    "plant_floor": ((0.13, 0.24, 0.13), MATTE),
    "leaf": ((0.08, 0.36, 0.07), MATTE),
    "leaf_light": ((0.22, 0.58, 0.10), MATTE),
    "soil": ((0.075, 0.035, 0.02), MATTE),
    "clay": ((0.62, 0.22, 0.09), MATTE),
    "clay_light": ((0.76, 0.33, 0.15), MATTE),
    # мостик
    "bridge_wall": ((0.12, 0.23, 0.46), MATTE),
    "bridge_back": ((0.16, 0.30, 0.56), MATTE),
    "bridge_floor": ((0.075, 0.13, 0.27), MATTE),
    # связь
    "comms_wall": ((0.27, 0.15, 0.46), MATTE),
    "comms_back": ((0.36, 0.21, 0.58), MATTE),
    "comms_floor": ((0.14, 0.08, 0.27), MATTE),
    # гербарий
    "herb_wall": ((0.20, 0.45, 0.42), MATTE),
    "herb_back": ((0.36, 0.62, 0.54), MATTE),
    "herb_floor": ((0.30, 0.16, 0.08), MATTE),
    # мелочи
    "red": ((0.62, 0.05, 0.05), MATTE),
    "blue": ((0.06, 0.20, 0.60), MATTE),
    "yellow": ((0.80, 0.50, 0.06), MATTE),
    "cream": ((0.80, 0.68, 0.46), MATTE),
    "magenta": ((0.60, 0.06, 0.32), MATTE),
    "teal": ((0.05, 0.40, 0.38), MATTE),
    "leather": ((0.34, 0.09, 0.05), MATTE),
    "grey": ((0.22, 0.23, 0.30), MATTE),
    # кабина капитана
    "cab_wall": ((0.13, 0.36, 0.62), MATTE),
    "cab_wall_b": ((0.16, 0.42, 0.70), MATTE),
    "cab_wood": ((0.60, 0.31, 0.12), MATTE),
    "cab_wood_b": ((0.68, 0.37, 0.15), MATTE),
    "cab_beam": ((0.40, 0.18, 0.07), MATTE),
    "cab_floor": ((0.46, 0.23, 0.10), MATTE),
    "cab_floor_b": ((0.54, 0.28, 0.12), MATTE),
    "cab_red": ((0.50, 0.03, 0.10), MATTE),
    "cab_gold": ((0.95, 0.52, 0.07), MATTE),
    "cab_brass": ((0.74, 0.36, 0.07), MATTE),
    "cab_mint": ((0.30, 0.68, 0.42), MATTE),
    "cab_violet": ((0.40, 0.22, 0.72), MATTE),
}
_INDEX = {name: i for i, name in enumerate(COLORS)}


def uv(name):
    """Середина ячейки цвета на текстуре."""
    i = _INDEX[name]
    return (i % GRID + 0.5) / GRID, (i // GRID + 0.5) / GRID


def material_index(name):
    return COLORS[name][1]


def _encode(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _image():
    size = GRID * CELL
    image = bpy.data.images.new(TEXTURE_NAME, size, size)
    colors = [c for c, _ in COLORS.values()]
    pixels = []
    for y in range(size):
        for x in range(size):
            i = (y // CELL) * GRID + x // CELL
            pixels.extend([*(map(_encode, colors[i])), 1.0] if i < len(colors) else [0, 0, 0, 1])
    image.pixels = pixels
    image.pack()
    return image


def for_game():
    """Те же материалы для Unreal: {имя: параметры}. Основа у всех одна, палитра."""
    lit = {MATERIAL_NAMES[k]: {"metallic": METALLIC[k], "roughness": ROUGHNESS[k]} for k in (MATTE, METAL)}
    return {**lit, MATERIAL_NAMES[GLOW]: {"glow": GLOW_STRENGTH}}


def materials():
    """Три материала корабля; создаются один раз на файл."""
    if MATERIAL_NAMES[0] in bpy.data.materials:
        return [bpy.data.materials[n] for n in MATERIAL_NAMES]
    assert len(COLORS) <= GRID * GRID
    image, result = _image(), []
    for kind, name in enumerate(MATERIAL_NAMES):
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        nodes, links = material.node_tree.nodes, material.node_tree.links
        shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        texture = nodes.new("ShaderNodeTexImage")
        texture.image, texture.interpolation = image, "Closest"
        shader.inputs["Roughness"].default_value = ROUGHNESS[kind]
        shader.inputs["Metallic"].default_value = METALLIC[kind]
        if kind == GLOW:
            # Чёрная основа: внешний свет не выбеливает неон.
            shader.inputs["Base Color"].default_value = (0, 0, 0, 1)
            shader.inputs["Specular IOR Level"].default_value = 0.0
            links.new(texture.outputs["Color"], shader.inputs["Emission Color"])
            shader.inputs["Emission Strength"].default_value = GLOW_STRENGTH
        else:
            links.new(texture.outputs["Color"], shader.inputs["Base Color"])
        result.append(material)
    return result
