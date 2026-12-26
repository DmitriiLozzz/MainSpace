"""Сборка корабля: python3 Art/Ship/build.py [--only отсек ...] [--render вид ...] [--export]

Без ключей собирает весь корабль и сохраняет out/ship.blend.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402

import layout  # noqa: E402
from shiplib import export, render, scene  # noqa: E402

OUT = ROOT / "out"
VIEWS = ("cutaway", "side", *layout.ROOMS)


def main():
    parser = argparse.ArgumentParser(description="Сборка корабля-хаба")
    parser.add_argument("--only", nargs="+", choices=layout.PARTS, metavar="ЧАСТЬ", help="собрать только эти части: " + ", ".join(layout.PARTS))
    parser.add_argument("--render", nargs="+", choices=(*VIEWS, "all"), metavar="ВИД", help="снять виды: all, " + ", ".join(VIEWS))
    parser.add_argument("--export", action="store_true", help="записать FBX и layout.json в out/fbx")
    parser.add_argument("--scale", type=float, default=1.0, help="доля от 1080x1920, для пробных рендеров")
    parser.add_argument("--samples", type=int, default=48)
    args = parser.parse_args()

    OUT.mkdir(exist_ok=True)
    scene.reset()
    parts = scene.build(args.only)
    scene.add_lights(args.only)
    scene.add_backdrop()
    render.setup(args.samples)
    if not args.only:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "ship.blend"), compress=True)
        print("Сохранено:", OUT / "ship.blend")
    if args.export:
        export.export(parts, OUT / "fbx")
    views = VIEWS if "all" in (args.render or ()) else args.render or ()
    for view in views:
        render.shoot("Cam_" + view, OUT / f"render_{view}.png", samples=args.samples, scale=args.scale)


if __name__ == "__main__":
    main()
