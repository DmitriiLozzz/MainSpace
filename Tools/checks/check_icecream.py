"""Размеры и цвета мороженого берутся из IceCream.cpp. Это не сборка и не вид на сцене."""
import itertools
import math
import pathlib
import re
import sys

SOURCE = pathlib.Path(__file__).resolve().parents[2] / "Source/PlantsCollectGame/IceCream.cpp"
code = re.sub(r"//[^\n]*", "", SOURCE.read_text(encoding="utf-8-sig"))


def require(condition, message):
    if not condition:
        sys.exit(f"check_icecream: {message}")


sizes = {name: float(value) for name, value in
         re.findall(r"constexpr float (\w+) = ([\d.]+)f;", code)}
colors = {name: tuple(float(x) for x in values) for name, *values in
          re.findall(r"const FLinearColor (\w+)\(([\d.]+)f, ([\d.]+)f, ([\d.]+)f\);", code)}

# Части берутся из вызовов CreatePart: проверяется то, что действительно ставится.
parts = {}
for member, mesh, diameter, height, center in re.findall(
        r"(\w+) = CreatePart\(TEXT\(\"\w+\"\), (\w+)Finder\.Object, (\w+), (\w+), (\w+)\);", code):
    require({diameter, height, center} <= sizes.keys(), f"{member}: размер задан не константой")
    parts[member] = (mesh, sizes[diameter], sizes[height], sizes[center])

require(len(parts) == 4, f"ожидалось 4 части, найдено {len(parts)}")
cones = [name for name, part in parts.items() if part[0] == "Cone"]
scoops = sorted((part for part in parts.values() if part[0] == "Sphere"), key=lambda part: part[3])
require(len(cones) == 1 and len(scoops) == 3, "нужны один конус и три шара")
require(all(d == h for _, d, h, _ in scoops), "шарик не круглый")
require(sizes.get("BasicShape") == 100.0, "фигуры движка — 100 см")
require(f"{cones[0]}->SetRelativeRotation(FRotator(0.0f, 0.0f, 180.0f));" in code,
        "рожок не перевёрнут остриём вниз")

_, cone_d, cone_h, cone_z = parts[cones[0]]
bottom = min(cone_z - cone_h / 2, *(z - h / 2 for _, _, h, z in scoops))
top = max(cone_z + cone_h / 2, *(z + h / 2 for _, _, h, z in scoops))
require(abs(bottom) < 0.01, f"низ не в нуле актора: {bottom}")
require(29.0 <= top - bottom <= 31.0, f"высота {top - bottom} см, нужно около 30")

# Шарики: соседние центры ближе суммы радиусов, но шарик не спрятан в соседнем.
for (_, d1, _, z1), (_, d2, _, z2) in zip(scoops, scoops[1:]):
    overlap = (d1 + d2) / 2 - (z2 - z1)
    require(0.5 <= overlap <= min(d1, d2) / 2, f"перекрытие шариков {overlap} см")

# Рожок: после переворота широкое основание сверху, весь его край внутри нижнего шарика.
rim_distance = math.hypot(cone_d / 2, scoops[0][3] - (cone_z + cone_h / 2))
require(rim_distance < scoops[0][1] / 2, "между рожком и нижним шариком щель")

painted = dict(re.findall(r"Paint\((\w+), IceCreamColor::(\w+)\);", code))
require(painted.keys() == parts.keys(), "покрашены не все части")
require(set(painted.values()) <= colors.keys(), "цвет не объявлен")
for first, second in itertools.combinations(painted.values(), 2):
    require(math.dist(colors[first], colors[second]) > 0.2, f"цвета {first} и {second} слишком похожи")

print(f"check_icecream: высота {top - bottom:g} см, 4 части перекрываются, цвета различаются")
