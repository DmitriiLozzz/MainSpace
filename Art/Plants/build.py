"""Builds plants. Run by Python with the bpy module:

    python Art/Plants/build.py s01_moon_poppy        one plant: FBX, info.json, pictures
    python Art/Plants/build.py --all                 every file of species/
    python Art/Plants/build.py --overview            common pictures of the reference plants

Options: --draft quick rough pictures, --no-render only the FBX, --blend also a .blend to look at, --out another folder.
"""
import argparse
import hashlib
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lib.rules import PICTURES, library_sum, text_sum, triangle_limit

REFERENCE = ("s01_moon_poppy", "s03_boxing_cactus", "s09_predatory_tulip")


def species_names():
    return sorted(p.stem for p in (HERE / "species").glob("[a-z]*.py"))


def file_sum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def new_scene():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # One Blender unit is one centimetre, as in Unreal: nothing gets scaled on the way.
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01


def make(name):
    plant = importlib.import_module(f"species.{name}").make()
    rig, body = plant.build()
    return plant, rig, body


def build(name, out, args):
    from lib import export, render
    new_scene()
    plant, rig, body = make(name)
    if plant.triangles() > triangle_limit(name):
        sys.exit(f"{name}: {plant.triangles()} triangles, the limit is {triangle_limit(name)}")
    folder = out / name
    folder.mkdir(parents=True, exist_ok=True)
    fbx = folder / f"SK_{plant.name}.fbx"
    export.write_fbx(rig, body, fbx)
    info = export.describe(plant, rig, body)
    if args.blend:
        import bpy
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / f"{plant.name}.blend"))
    if not args.no_render:
        for picture in (args.only or ",".join(PICTURES)).split(","):
            path = folder / f"{picture}.png"
            if picture == "battle":
                render.battle([body], path, args.draft)
            else:
                getattr(render, picture)(body, path, args.draft)
    files = [fbx] + [folder / f"{p}.png" for p in PICTURES]
    info["library"] = library_sum(HERE)
    record = folder / "info.json"
    old = json.loads(record.read_text(encoding="utf-8")).get("draft", []) if record.exists() else []
    made = [] if args.no_render else (args.only or ",".join(PICTURES)).split(",")
    info["draft"] = sorted((set(old) - set(made)) | (set(made) if args.draft else set()))
    info["source"] = text_sum(HERE / "species" / f"{name}.py")
    info["files"] = {f.name: file_sum(f) for f in files if f.exists()}
    record.write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{name}: {info['triangles']} triangles, {len(info['bones'])} bones, height {info['height']}")


def overview(out, args):
    from lib import render
    new_scene()
    bodies = [make(name)[2] for name in REFERENCE]
    out.mkdir(parents=True, exist_ok=True)
    render.trio(bodies, out / "trio.png", args.draft)
    render.battle(bodies, out / "trio_battle.png", args.draft)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="files of species/ without .py")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--overview", action="store_true")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--only", help="pictures to make: close,sheet,battle")
    parser.add_argument("--blend", action="store_true")
    parser.add_argument("--out", type=Path, default=HERE / "out")
    args = parser.parse_args()
    names = species_names() if args.all else args.names
    wrong = set(names) - set(species_names())
    if wrong or not (names or args.overview):
        parser.error(f"unknown {sorted(wrong)}" if wrong else "name a plant, or use --all or --overview")
    if len(names) == 1:
        build(names[0], args.out, args)
    elif names:
        # Blender keeps one scene for a process, so plants go to processes of their own and share the cores.
        cores = os.cpu_count() or 1
        jobs = min(len(names), 3, cores)
        env = dict(os.environ, PLANT_THREADS=str(max(1, cores // jobs)))
        options = [a for a in sys.argv[1:] if a not in names and a not in ("--all", "--overview")]
        waiting, running, failed = list(names), [], []
        while waiting or running:
            while waiting and len(running) < jobs:
                name = waiting.pop(0)
                running.append((name, subprocess.Popen([sys.executable, str(HERE / "build.py"), name, *options], env=env)))
            name, job = running.pop(0)
            if job.wait():
                failed.append(name)
        if failed:
            sys.exit(f"Failed: {', '.join(failed)}")
    if args.overview:
        overview(HERE / "overview" if args.out == HERE / "out" else args.out, args)


if __name__ == "__main__":
    main()
