"""Builds plants. Run by Python with the bpy module:

    python Art/Plants/build.py s01_moon_poppy        one plant: model, clips, info.json, pictures
    python Art/Plants/build.py --all                 every file of species/
    python Art/Plants/build.py --overview            common pictures of the reference plants

Options: --draft quick rough pictures, --no-render only the FBX files, --only close,attack some pictures, --gif films, --blend also a .blend to look at, --out another folder.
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
from lib.rules import (CLIPS, FPS, PICTURES, clip_file, expected_files, library_sum, model_file, text_sum,
                       triangle_limit)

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
    species = importlib.import_module(f"species.{name}")
    plant = species.make()
    rig, body = plant.build()
    return plant, rig, body


def make_actor(name):
    from lib import motion
    plant, rig, body = make(name)
    return plant, motion.Actor(plant, rig, body), motion.clips_of(sys.modules[f"species.{name}"])


def build(name, out, args):
    from lib import export, render
    new_scene()
    plant, actor, clips = make_actor(name)
    rig, body = actor.rig, actor.body
    if plant.triangles() > triangle_limit(name):
        sys.exit(f"{name}: {plant.triangles()} triangles, the limit is {triangle_limit(name)}")
    folder = out / name
    (folder / "anim").mkdir(parents=True, exist_ok=True)
    export.write_fbx(rig, body, folder / model_file(plant.name))
    info = export.describe(plant, rig, body)
    info["clips"] = {}
    for key, clip in clips.items():
        export.write_clip(actor, clip, folder / clip_file(plant.name, key))
        info["clips"][key] = {"seconds": round(clip.frames / FPS, 3), "loop": clip.loop}
        if clip.hit is not None:
            info["clips"][key]["hit_time"] = clip.hit
    if args.blend:
        import bpy
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / f"{plant.name}.blend"))
    pictures = [] if args.no_render else (args.only.split(",") if args.only else [*PICTURES, *CLIPS])
    for picture in pictures:
        if picture in clips:
            render.storyboard(actor, clips[picture], folder / "anim" / f"{picture}.png", args.draft)
        elif picture == "battle":
            render.battle([body], folder / "battle.png", args.draft)
        else:
            getattr(render, picture)(body, folder / f"{picture}.png", args.draft)
    record = folder / "info.json"
    old = json.loads(record.read_text(encoding="utf-8")).get("draft", []) if record.exists() else []
    info["draft"] = sorted((set(old) - set(pictures)) | (set(pictures) if args.draft else set()))
    info["library"] = library_sum(HERE)
    info["source"] = text_sum(HERE / "species" / f"{name}.py")
    info["files"] = {f: file_sum(folder / f) for f in expected_files(plant.name) if (folder / f).exists()}
    record.write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{name}: {info['triangles']} triangles, {len(info['bones'])} bones, height {info['height']}, {len(clips)} clips")


def gifs(name, out, args):
    """Moving pictures of the calm and the attack, to show the plant to people."""
    import tempfile
    from PIL import Image
    from lib import render
    new_scene()
    _, actor, clips = make_actor(name)
    out.mkdir(parents=True, exist_ok=True)
    for key in ("idle", "attack"):
        with tempfile.TemporaryDirectory() as folder:
            frames = [Image.open(p).convert("RGB") for p in render.film(actor, clips[key], Path(folder))]
            if key == "attack":
                # A breath between two blows.
                frames += [frames[0]] * 6
            # One palette for the whole film, or the background flickers. It is chosen by the plant: the large
            # background would leave no room for rare colours such as the eyes.
            w, h = frames[0].size
            box = (int(w * 0.12), int(h * 0.12), int(w * 0.88), int(h * 0.8))
            strip = Image.new("RGB", (box[2] - box[0], (box[3] - box[1]) * len(frames)))
            for i, frame in enumerate(frames):
                strip.paste(frame.crop(box), (0, i * (box[3] - box[1])))
            palette = strip.quantize(256, method=Image.Quantize.MAXCOVERAGE)
            frames = [f.quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG) for f in frames]
            frames[0].save(out / f"{name}_{key}.gif", save_all=True, append_images=frames[1:], duration=70, loop=0, optimize=False)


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
    parser.add_argument("--only", help="pictures to make: close, sheet, battle or clips, with commas: close,attack")
    parser.add_argument("--gif", action="store_true", help="only the moving pictures for overview/, needs pip install pillow")
    parser.add_argument("--blend", action="store_true")
    parser.add_argument("--out", type=Path, default=HERE / "out")
    args = parser.parse_args()
    names = species_names() if args.all else args.names
    wrong = set(names) - set(species_names())
    if wrong or not (names or args.overview):
        parser.error(f"unknown {sorted(wrong)}" if wrong else "name a plant, or use --all or --overview")
    shown = HERE / "overview" if args.out == HERE / "out" else args.out
    if len(names) == 1:
        (gifs if args.gif else build)(names[0], shown if args.gif else args.out, args)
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
        overview(shown, args)


if __name__ == "__main__":
    main()
