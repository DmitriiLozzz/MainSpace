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


def read_fbx(data):
    """What the model file really holds."""
    model = {"bones": [], "triangles": 0, "colors": False, "materials": 0, "meshes": 0}
    weights, points = {}, 0
    for name, _, first, last in fbx_nodes(data, 27, len(data)):
        if name != "Objects":
            continue
        for kind, place, inside, stop in fbx_nodes(data, first, last):
            values = fbx_values(data, place)
            children = {n: (p, f, s) for n, p, f, s in fbx_nodes(data, inside, stop)}
            if kind == "Model" and values[2] == b"LimbNode":
                model["bones"].append(values[1].split(b"\0")[0].decode())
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
    model["unweighted"] = sum(1 for i in range(points) if weights.get(i, (0, 0))[0] < 0.99)
    model["influences"] = max((c for _, c in weights.values()), default=0)
    return model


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
        model = f"SK_{asset}.fbx"
        expected = {model} | {f"{p}.png" for p in rules.PICTURES}
        if set(sums) != expected:
            fail(name, f"info.json lists {sorted(sums)}, expected {sorted(expected)}")
        for extra in sorted({p.name for p in folder.iterdir()} - expected - {"info.json"}):
            if not extra.endswith((".blend", ".blend1")):
                fail(name, f"unexpected file {extra}")
        for file in sorted(expected):
            where = f"{name}/{file}"
            if not (folder / file).is_file():
                fail(where, "is missing")
                continue
            data, total = read(folder / file)
            if total != sums.get(file):
                fail(where, "differs from the one described in info.json: build the plant again")
            if data is None:
                continue
            if file != model:
                check_png(where, data)
                continue
            try:
                facts = read_fbx(data)
            except (struct.error, zlib.error, IndexError, KeyError, ValueError) as error:
                fail(where, f"cannot be read as binary FBX: {error!r}")
                continue
            if facts["meshes"] != 1 or not facts["colors"]:
                fail(where, "must hold one mesh with vertex colours")
                continue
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
            print(f"{name}: {info.get('triangles')} triangles, {len(info.get('bones', []))} bones")
    if errors:
        print(f"\nProblems: {len(errors)}", *errors, sep="\n  ")
        return 1
    print(f"Plants: {len(infos)}, all good")
    return 0


if __name__ == "__main__":
    sys.exit(main())
