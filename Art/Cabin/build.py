"""Сборка кабины: python3 Art/Cabin/build.py [--render вид ...] [--wide] [--export]

Без ключей собирает кабину, сохраняет out/cabin.blend и обновляет CabinLayout.h.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent / "Ship")]   # layout и parts свои, shiplib корабля

import bpy  # noqa: E402

import header  # noqa: E402
import layout  # noqa: E402
import scene  # noqa: E402
from shiplib import export, render, stage  # noqa: E402

OUT = ROOT / "out"
VIEWS = tuple(layout.CAMERAS)


def main():
    parser = argparse.ArgumentParser(description="Сборка кабины капитана")
    parser.add_argument("--render", nargs="+", choices=(*VIEWS, "all"), default=[], metavar="ВИД", help="снять виды: all, " + ", ".join(VIEWS))
    parser.add_argument("--wide", action="store_true", help="снимать кадр 16:9 вместо 9:16")
    parser.add_argument("--export", action="store_true", help="записать FBX в out/fbx")
    parser.add_argument("--scale", type=float, default=1.0, help="доля от 1080x1920, для пробных рендеров")
    parser.add_argument("--samples", type=int, default=64)
    args = parser.parse_args()

    OUT.mkdir(exist_ok=True)
    header.write()
    stage.reset()
    parts = scene.build()
    if args.export:
        for name, obj in parts.items():
            export.write_fbx(obj, OUT / "fbx" / f"{scene.PREFIX}{name.capitalize()}.fbx")
    scene.finish()
    render.setup(args.samples)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "cabin.blend"), compress=True)
    print("Сохранено:", OUT / "cabin.blend")
    size = (1920, 1080) if args.wide else (1080, 1920)
    for view in VIEWS if "all" in args.render else args.render:
        scene.use_aspect(view, size[0] / size[1])
        render.shoot("Cam_" + view, OUT / f"render_{view}{'_wide' if args.wide else ''}.png", size, args.samples, args.scale)


if __name__ == "__main__":
    main()
