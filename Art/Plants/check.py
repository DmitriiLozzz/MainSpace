"""Checks the plant pack: files of every species, their agreement and the phone budget.

    python3 Art/Plants/check.py

Plain Python 3, no Blender. Files that Git LFS has not downloaded are compared by the sums in their pointers.
"""
import hashlib
import json
import re
import struct
import sys
import zlib
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from lib import rules  # noqa: E402

POINTER = b"version https://git-lfs.github.com/spec/"
errors = []


def fail(where, text):
    errors.append(f"{where}: {text}")


def read(path):
    """Contents and SHA-256 of a file; contents are None for an LFS pointer."""
    data = path.read_bytes()
    if data.startswith(POINTER):
        found = re.search(rb"oid sha256:([0-9a-f]{64})", data)
        return None, found.group(1).decode() if found else ""
    return data, hashlib.sha256(data).hexdigest()


def fbx_nodes(data, start, end):
    """Children of a binary FBX node as (name, values, first byte, last byte)."""
    wide = struct.unpack_from("<I", data, 23)[0] >= 7500
    head, size = ("<QQQB", 25) if wide else ("<IIIB", 13)
    while start < end:
        stop, count, length, letters = struct.unpack_from(head, data, start)
        if stop == 0:
            return
        at = start + size + letters
        yield data[start + size:at].decode("ascii"), (at, count), at + length, stop
        start = stop


def fbx_values(data, place):
    at, count = place
    values = []
    simple = {"Y": "<h", "C": "<?", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}
    for _ in range(count):
        kind = chr(data[at])
        at += 1
        if kind in simple:
            values.append(struct.unpack_from(simple[kind], data, at)[0])
            at += struct.calcsize(simple[kind])
        elif kind in "SR":
            length = struct.unpack_from("<I", data, at)[0]
            values.append(data[at + 4:at + 4 + length])
            at += 4 + length
        else:
            _, packed, length = struct.unpack_from("<III", data, at)
            raw = data[at + 12:at + 12 + length]
            numbers = array({"f": "f", "d": "d", "l": "q", "i": "i", "b": "b"}[kind])
            numbers.frombytes(zlib.decompress(raw) if packed else raw)
            values.append(numbers)
            at += 12 + length
    return values


TICKS = 46186158000  # FBX time in one second.


def read_fbx(data):
    """What the file really holds: the model, its bones as they stand, and the curves of a clip."""
    if data[:18] != b"Kaydara FBX Binary":
        raise ValueError("not a binary FBX")
    model = {"bones": [], "triangles": 0, "colors": False, "materials": 0, "meshes": 0, "rest": {}, "curves": {}}
    weights, points = {}, 0
    bones, nodes, curves, links = {}, set(), {}, []
    for name, _, first, last in fbx_nodes(data, 27, len(data)):
        if name == "Connections":
            for _, place, _, _ in fbx_nodes(data, first, last):
                links.append(fbx_values(data, place))
        if name != "Objects":
            continue
        for kind, place, inside, stop in fbx_nodes(data, first, last):
            values = fbx_values(data, place)
            children = {n: (p, f, s) for n, p, f, s in fbx_nodes(data, inside, stop)}
            if kind == "Model" and values[2] == b"LimbNode":
                bone = values[1].split(b"\0")[0].decode()
                model["bones"].append(bone)
                bones[values[0]] = bone
                stand = {}
                for _, line, _, _ in fbx_nodes(data, *children["Properties70"][1:]):
                    line = fbx_values(data, line)
                    if line[0] in (b"Lcl Translation", b"Lcl Rotation", b"Lcl Scaling"):
                        stand[line[0].decode()] = line[4:7]
                model["rest"][bone] = stand
            elif kind == "AnimationCurveNode":
                nodes.add(values[0])
            elif kind == "AnimationCurve":
                curves[values[0]] = (fbx_values(data, children["KeyTime"][0])[0], fbx_values(data, children["KeyValueFloat"][0])[0])
            elif kind == "Material":
                model["materials"] += 1
            elif kind == "Geometry":
                model["meshes"] += 1
                corners = fbx_values(data, children["PolygonVertexIndex"][0])[0]
                model["triangles"] += len(corners) - 2 * sum(1 for i in corners if i < 0)
                place_z = fbx_values(data, children["Vertices"][0])[0][2::3]
                points = len(place_z)
                model["bottom"], model["height"] = min(place_z), max(place_z)
                model["colors"] = "LayerElementColor" in children
            elif kind == "Deformer" and values[2] == b"Cluster" and "Indexes" in children:
                for i, w in zip(fbx_values(data, children["Indexes"][0])[0], fbx_values(data, children["Weights"][0])[0]):
                    total, count = weights.get(i, (0.0, 0))
                    weights[i] = (total + w, count + 1)
    owner = {}
    for link in links:
        if link[1] in nodes and link[2] in bones:
            owner[link[1]] = (bones[link[2]], link[3].decode())
    model["parents"] = {bones[link[1]]: bones[link[2]] for link in links if link[1] in bones and link[2] in bones}
    for link in links:
        if link[1] in curves and link[2] in owner:
            model["curves"][(*owner[link[2]], link[3].decode())] = curves[link[1]]
    model["unweighted"] = sum(1 for i in range(points) if weights.get(i, (0, 0))[0] < 0.99)
    model["influences"] = max((c for _, c in weights.values()), default=0)
    return model


def far(kind, a, b):
    """Difference of two values of a curve; a full turn is no difference."""
    d = abs(a - b)
    return min(d % 360, 360 - d % 360) if "Rotation" in kind else d


def check_clip(where, name, clip, facts, model):
    """The clip file against the skeleton of the model and the numbers of info.json."""
    if facts["meshes"]:
        fail(where, "a clip must hold only the skeleton")
    if model:
        if facts["parents"] != model["parents"]:
            fail(where, "its skeleton is not the one of the model")
        elif any(far(kind, x, y) > 0.05 for bone, stand in model["rest"].items() for kind, values in stand.items()
                 for x, y in zip(values, facts["rest"][bone].get(kind, values))):
            fail(where, "its bones stand differently than in the model")
    if not facts["curves"]:
        fail(where, "holds no movement")
        return
    seconds = max(t[-1] - t[0] for t, _ in facts["curves"].values()) / TICKS
    if abs(seconds - clip["seconds"]) > 0.02:
        fail(where, f"lasts {seconds:.2f} s, info.json says {clip['seconds']}")
    moving = {bone for (bone, kind, _), (_, v) in facts["curves"].items() if max(far(kind, v[0], x) for x in v) > 0.1}
    if "root" in moving:
        fail(where, "moves the bone root, which belongs to the game")
    if len(moving) < 3:
        fail(where, "almost nothing moves")
    if any("Scaling" in kind and max(abs(x - 1) for x in v) > 0.01 for (_, kind, _), (_, v) in facts["curves"].items()):
        fail(where, "scales bones, clips may only turn and move them")
    if name in rules.LOOPS:
        jump = max((far(kind, v[0], v[-1]), bone) for (bone, kind, _), (_, v) in facts["curves"].items())
        if jump[0] > 0.05:
            fail(where, f"the loop does not close: {jump[1]} jumps by {jump[0]:.2f}")


def check_clip_facts(where, clips):
    if sorted(clips) != sorted(rules.CLIPS):
        fail(where, f"clips {sorted(clips)}, expected {sorted(rules.CLIPS)}")
        return
    low, high = rules.CLIP_SECONDS
    for name, clip in clips.items():
        if not low <= clip["seconds"] <= high:
            fail(where, f"{name} lasts {clip['seconds']} s, must be from {low} to {high}")
        if clip["loop"] != (name in rules.LOOPS):
            fail(where, f"{name}: a wrong loop mark")
    hit = clips["attack"].get("hit_time")
    if not isinstance(hit, (int, float)) or not 0 < hit < clips["attack"]["seconds"]:
        fail(where, "attack has no hit_time inside the clip")


def check_png(where, data):
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[-8:-4] != b"IEND":
        fail(where, "is not a whole PNG")


def check_numbers(where, facts, limit):
    if facts["triangles"] > limit:
        fail(where, f"{facts['triangles']} triangles, the limit is {limit}")
    if facts["materials"] > rules.MAX_MATERIALS:
        fail(where, f"{facts['materials']} materials, the limit is {rules.MAX_MATERIALS}")
    low, high = rules.HEIGHT_RANGE
    if not low <= facts["height"] <= high:
        fail(where, f"height {facts['height']:.1f}, must be from {low:.0f} to {high:.0f}")
    if abs(facts["bottom"]) > 0.5:
        fail(where, f"stands at {facts['bottom']:.2f}, must stand at 0")
    if facts["unweighted"]:
        fail(where, f"{facts['unweighted']} vertices follow no bone")
    if facts["influences"] > rules.MAX_INFLUENCES:
        fail(where, f"{facts['influences']} bones on one vertex, the limit is {rules.MAX_INFLUENCES}")
    bones = facts["bones"]
    missing = [b for b in rules.CORE_BONES if b not in bones]
    if missing:
        fail(where, f"no bones {', '.join(missing)}")
    wrong = [b for b in bones if b not in rules.CORE_BONES and not rules.EXTRA_BONES.match(b)]
    if wrong:
        fail(where, f"bones with unknown names: {', '.join(wrong)}")
    if len(bones) > rules.MAX_BONES:
        fail(where, f"{len(bones)} bones, the limit is {rules.MAX_BONES}")


def check_species(source):
    """Returns info.json of the species, or None."""
    name = source.stem
    folder = HERE / "out" / name
    if not rules.SPECIES_FILE.match(name):
        fail(f"species/{source.name}", "the file must be called sNN_name, weed or boss_name")
    path = folder / "info.json"
    if not path.is_file():
        fail(name, "is not built, there is no out/{0}/info.json: run build.py {0}".format(name))
        return None
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
        asset, sums = info["name"], info["files"]
        if rules.text_sum(source) != info["source"]:
            fail(name, f"the script has changed after the build: run build.py {name}")
        if rules.library_sum(HERE) != info["library"]:
            fail(name, "lib/ has changed after the build: run build.py --all")
        if info["draft"]:
            fail(name, f"rough pictures {', '.join(info['draft'])}: build again without --draft")
        if not rules.ASSET_NAME.match(asset):
            fail(name, f"asset name {asset} must be CamelCase in Latin letters")
        number = re.match(r"s(\d\d)", name)
        if number and info["species"] != int(number.group(1)):
            fail(name, f"species {info['species']} does not match the number in the file name")
        check_numbers(name, info, rules.triangle_limit(name))
        check_clip_facts(name, info["clips"])
        files = rules.expected_files(asset)
        if sorted(sums) != sorted(files):
            fail(name, f"info.json lists other files than expected: {sorted(set(sums) ^ set(files))}")
        for path in sorted(folder.rglob("*")):
            extra = path.relative_to(folder).as_posix()
            if path.is_file() and extra not in files and extra != "info.json" and not extra.endswith((".blend", ".blend1")):
                fail(name, f"unexpected file {extra}")
        clip_names = {rules.clip_file(asset, c): c for c in rules.CLIPS}
        model = None
        for file in files:
            where = f"{name}/{file}"
            if not (folder / file).is_file():
                fail(where, "is missing")
                continue
            data, total = read(folder / file)
            if total != sums.get(file):
                fail(where, "differs from the one described in info.json: build the plant again")
            if data is None:
                continue
            if file.endswith(".png"):
                check_png(where, data)
                continue
            try:
                facts = read_fbx(data)
            except (struct.error, zlib.error, IndexError, KeyError, ValueError) as error:
                fail(where, f"cannot be read as binary FBX: {error!r}")
                continue
            if file in clip_names:
                if clip_names[file] in info["clips"]:
                    check_clip(where, clip_names[file], info["clips"][clip_names[file]], facts, model)
                continue
            if facts["meshes"] != 1 or not facts["colors"]:
                fail(where, "must hold one mesh with vertex colours")
                continue
            model = facts
            check_numbers(where, facts, rules.triangle_limit(name))
            if facts["triangles"] != info["triangles"] or sorted(facts["bones"]) != sorted(info["bones"]):
                fail(where, "triangles or bones differ from info.json")
        return info
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as error:
        fail(name, f"broken info.json: {error!r}")
    return None


def main():
    sources = sorted((HERE / "species").glob("[a-z]*.py"))
    if not sources:
        fail("species", "no plants")
    infos = {s.stem: check_species(s) for s in sources}
    seen = {}
    for name, info in infos.items():
        for key in ("name", "species"):
            value = info.get(key) if info else None
            if value is not None and (key, value) in seen:
                fail(name, f"the same {key} {value} as in {seen[key, value]}")
            seen[key, value] = name
    if (HERE / "out").is_dir():
        for folder in sorted((HERE / "out").iterdir()):
            if folder.name not in infos:
                fail(f"out/{folder.name}", "has no script in species/")
    for picture in ("trio.png", "trio_battle.png"):
        path = HERE / "overview" / picture
        if not path.is_file():
            fail(f"overview/{picture}", "is missing: run build.py --overview")
        else:
            data, _ = read(path)
            if data is not None:
                check_png(f"overview/{picture}", data)
    for name, info in infos.items():
        if info:
            print(f"{name}: {info.get('triangles')} triangles, {len(info.get('bones', []))} bones, {len(info.get('clips', {}))} clips")
    if errors:
        print(f"\nProblems: {len(errors)}", *errors, sep="\n  ")
        return 1
    print(f"Plants: {len(infos)}, all good")
    return 0


if __name__ == "__main__":
    sys.exit(main())
