"""Экспорт для Unreal из cabin.blend после ручных правок, без пересборки скриптами:

blender -b Art/Cabin/cabin.blend -P Art/Cabin/export_blend.py
python3 Art/Cabin/export_blend.py [файл.blend]        # то же через pip-модуль bpy
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent / "Ship")]

import bpy  # noqa: E402

import publish  # noqa: E402


def main():
    publish.need_real_files()
    if not bpy.data.filepath:
        path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and sys.argv[1].endswith(".blend") else publish.BLEND
        bpy.ops.wm.open_mainfile(filepath=str(path))
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    publish.write_export()


if __name__ == "__main__":
    try:
        main()
    except (publish.PublishError, OSError) as error:
        print("ОШИБКА:", str(error).replace("\n", "\nОШИБКА: "))
        sys.exit(1)
