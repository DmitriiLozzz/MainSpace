"""Numbers and names every plant obeys. Plain Python: both the build and check.py read them."""
import hashlib
import re

HEIGHT = 100.0
HEIGHT_RANGE = (95.0, 105.0)
MAX_TRIANGLES = 6000
MAX_TRIANGLES_BOSS = 9000  # Only for files named boss_*.
MAX_MATERIALS = 1
MAX_BONES = 24
MAX_INFLUENCES = 4
PICTURES = ("close", "sheet", "battle")

# Every plant has these, so shared animations fit all of them. Value: the usual parent.
CORE_BONES = {
    "root": None, "body_01": "root", "body_02": "body_01", "head": "body_02",
    "eye_l": "head", "eye_r": "head", "lid_l": "head", "lid_r": "head",
    "arm_l_01": "body_02", "arm_l_02": "arm_l_01", "arm_r_01": "body_02", "arm_r_02": "arm_r_01",
}
EXTRA_BONES = re.compile(r"^(jaw_upper|jaw_lower|(petal|leaf|tail)_\d\d|foot_[lr])$")
SPECIES_FILE = re.compile(r"^(s\d\d|weed|boss)(_[a-z0-9]+)*$")
ASSET_NAME = re.compile(r"^[A-Z][A-Za-z0-9]+$")


def text_sum(*paths):
    """SHA-256 of texts. Git may change line endings on Windows, so they do not count."""
    total = hashlib.sha256()
    for path in paths:
        total.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return total.hexdigest()


def library_sum(folder):
    """Sum of the library files that shape a model."""
    return text_sum(*(folder / "lib" / f"{n}.py" for n in ("shapes", "face", "plant", "export")))


def triangle_limit(file_name):
    return MAX_TRIANGLES_BOSS if file_name.startswith("boss_") else MAX_TRIANGLES
