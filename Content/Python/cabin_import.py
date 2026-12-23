"""Импорт кабины из Art/Cabin/export в /Game/Cabin. При старте редактора вызывает init_unreal.py.

Вручную, в консоли Python редактора: import cabin_import; cabin_import.run(force=True)
Обновляется то, чего нет или у чего метка на ассете не совпала с content_sha256 из manifest.json.
"""
import contextlib
import hashlib
import itertools
import json
import os
import traceback

import unreal

FOLDER = "/Game/Cabin"
SOURCE = "Art/Cabin/export"
VERSION = "1"              # увеличить, если меняются настройки импорта или материалы: всё импортируется заново
STAMP, FIX = "CabinSource", "CabinFix"
TOLERANCE = 0.5            # см
INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
NO_FIX = (1.0, 0, 0, 0)    # масштаб, roll, pitch, yaw
LFS_HELP = "Закрой редактор, выполни в папке проекта: git lfs install, затем git lfs pull, и открой проект снова"

# Без этих имён импорт невозможен. Проверяются до первого изменения в проекте.
NEEDED = {
    "AssetImportTask": (), "FbxFactory": (), "FbxImportUI": (), "TextureFactory": (), "MaterialFactoryNew": (), "Rotator": (),
    "Material": (), "Texture2D": (), "StaticMesh": ("get_bounding_box", "get_material_index", "get_material", "set_material"),
    "MaterialExpressionTextureSample": (), "MaterialExpressionConstant": (), "MaterialExpressionMultiply": (),
    "FBXImportType": ("FBXIT_STATIC_MESH",), "FBXNormalImportMethod": ("FBXNIM_IMPORT_NORMALS",), "CoordinateSystemPolicy": ("MATCH_UP_FORWARD_AXES",),
    "TextureFilter": ("TF_NEAREST",), "TextureMipGenSettings": ("TMGS_NO_MIPMAPS",), "TextureCompressionSettings": ("TC_EDITOR_ICON",),
    "MaterialShadingModel": ("MSM_DEFAULT_LIT", "MSM_UNLIT"),
    "MaterialProperty": ("MP_BASE_COLOR", "MP_METALLIC", "MP_ROUGHNESS", "MP_EMISSIVE_COLOR"),
    "MaterialEditingLibrary": ("create_material_expression", "connect_material_expressions", "connect_material_property", "delete_all_material_expressions", "recompile_material"),
    "AssetToolsHelpers": ("get_asset_tools",), "Paths": ("project_dir", "convert_relative_path_to_full"),
    "EditorAssetSubsystem": ("does_asset_exist", "load_asset", "delete_asset", "set_metadata_tag", "get_metadata_tag", "save_loaded_asset", "does_directory_exist", "make_directory"),
    "StaticMeshEditorSubsystem": ("get_simple_collision_count", "remove_collisions"),
}
_busy = False


class CabinError(Exception):
    """Ожидаемая ошибка: в журнал идёт только текст."""


def run(force=False):
    """True, если в /Game/Cabin всё готово."""
    global _busy
    if _busy:
        unreal.log_warning("Кабина: импорт уже идёт")
        return False
    _busy = True
    errors = []
    try:
        summary = _run(force, errors)
    except CabinError as error:
        errors.insert(0, str(error))
    except Exception:
        errors.insert(0, "неожиданная ошибка\n" + traceback.format_exc())
    finally:
        _busy = False
    if not errors:
        unreal.log("Кабина: " + summary)
        return True
    text = "\n".join(errors)
    unreal.log_error("Кабина: импорт не удался: " + text)
    _show(text)
    return False


def _show(text):
    """Окно есть, только если включён EditorScriptingUtilities. Без него хватает журнала."""
    try:
        if hasattr(unreal, "EditorDialog"):
            unreal.EditorDialog.show_message("Кабина не импортирована", text, unreal.AppMsgType.OK)
    except Exception as error:
        unreal.log_warning(f"Кабина: окно с ошибкой не показано: {error}")


def _run(force, errors):
    _check_api()
    folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), SOURCE)
    manifest = _read(folder)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if not assets or not editor:
        raise CabinError("редактор ещё не готов, выполни позже: import cabin_import; cabin_import.run()")

    texture, meshes = manifest["texture"], manifest["meshes"]
    # Материалы зависят и от палитры, и от своих чисел.
    look = _sha(json.dumps([texture["content_sha256"], manifest["materials"]], sort_keys=True).encode())
    old_texture = force or not _fresh(assets, texture["name"], texture["content_sha256"])
    old_materials = [n for n in manifest["materials"] if force or old_texture or not _fresh(assets, n, look)]
    old_meshes = [n for n, about in meshes.items() if force or not _fresh(assets, n, about["content_sha256"])]

    if (old_texture or old_materials or old_meshes) and not assets.does_directory_exist(FOLDER):
        assets.make_directory(FOLDER)
    if old_texture:
        _import_texture(assets, os.path.join(folder, texture["file"]), texture)
    for name in old_materials:
        _build_material(assets, name, manifest["materials"][name], texture["name"], look)

    fix, done = _known_fix(assets, meshes), 0
    with _legacy_fbx() if old_meshes else contextlib.nullcontext():
        with _progress(len(old_meshes)) as step:
            for name in old_meshes:
                step(name)
                try:
                    fix = _import_mesh(assets, editor, os.path.join(folder, meshes[name]["file"]), name, meshes[name], fix)
                    done += 1
                except CabinError as error:
                    errors.append(f"{name}: {error}")
                except Exception:
                    errors.append(f"{name}: неожиданная ошибка\n{traceback.format_exc()}")
    for name in meshes:
        if name not in old_meshes:
            _restore_materials(assets, name, meshes[name])
    if not (old_texture or old_materials or old_meshes):
        return "всё уже на месте, обновлять нечего"
    return f"обновлено {done} из {len(meshes)}, материалы готовы ({FOLDER})"


# --- Проверки до изменений -----------------------------------------------------
def _check_api():
    missing = []
    for name, members in NEEDED.items():
        found = getattr(unreal, name, None)
        missing += [name] if found is None else [f"{name}.{m}" for m in members if not hasattr(found, m)]
    if missing:
        raise CabinError("в этой версии Unreal нет: " + ", ".join(missing) + ". Импортируй вручную по Art/Cabin/README.md")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read(folder):
    """Манифест, если все его файлы на месте и целы."""
    path = os.path.join(folder, "manifest.json")
    if not os.path.isfile(path):
        raise CabinError(f"нет файла {path}")
    with open(path, encoding="utf-8") as file:
        manifest = json.load(file)
    pointers, broken = [], []
    for about in (manifest["texture"], *manifest["meshes"].values()):
        path = os.path.join(folder, about["file"])
        if not os.path.isfile(path):
            broken.append(f"{about['file']} не найден")
            continue
        with open(path, "rb") as file:
            data = file.read()
        if data.startswith(b"version https://git-lfs"):
            pointers.append(about["file"])
        elif _sha(data) != about["file_sha256"]:
            broken.append(f"{about['file']} не совпал с manifest.json")
    problems = [f"не скачаны из Git LFS: {', '.join(pointers)}. {LFS_HELP}"] if pointers else []
    if broken:
        problems.append("; ".join(broken) + ". Заново: git checkout -- Art/Cabin/export или Art/Cabin/export_blend.py")
    if problems:
        raise CabinError("\n".join(problems))
    return manifest


# --- Общее --------------------------------------------------------------------
def _path(name):
    return f"{FOLDER}/{name}"


def _load(assets, name):
    return assets.load_asset(_path(name)) if assets.does_asset_exist(_path(name)) else None


def _fresh(assets, name, content):
    asset = _load(assets, name)
    return asset is not None and str(assets.get_metadata_tag(asset, STAMP)) == f"{content}:{VERSION}"


def _finish(assets, asset, name, content):
    """Метка последней: её наличие значит, что ассет собран и проверен."""
    assets.set_metadata_tag(asset, STAMP, f"{content}:{VERSION}")
    _save(assets, asset, name)


def _save(assets, asset, name):
    if not assets.save_loaded_asset(asset, False):
        raise CabinError(f"{name} не сохранился, проверь, что файлы в Content/Cabin не защищены от записи")


def _set(target, **values):
    for name, value in values.items():
        try:
            target.set_editor_property(name, value)
        except Exception as error:
            raise CabinError(f"в этой версии Unreal не ставится {type(target).__name__}.{name}: {error}") from error


def _import(path, name, factory, options=None):
    task = unreal.AssetImportTask()
    _set(task, filename=path, destination_path=FOLDER, destination_name=name, factory=factory, automated=True, replace_existing=True, save=False)
    if options:
        _set(task, options=options)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])


@contextlib.contextmanager
def _progress(count):
    if not count or not hasattr(unreal, "ScopedSlowTask"):
        yield lambda name: None
        return
    with unreal.ScopedSlowTask(count, "Импорт кабины") as task:
        task.make_dialog(False)
        yield lambda name: task.enter_progress_frame(1, name)


@contextlib.contextmanager
def _legacy_fbx():
    """На время импорта выключает Interchange для FBX и возвращает как было.

    Страховка: фабрика указана явно и должна обойти Interchange сама. Поэтому нет переключателя: только предупреждение.
    """
    before = None
    try:
        before = str(unreal.SystemLibrary.get_console_variable_string_value(INTERCHANGE)).strip()
        if not before:
            unreal.log_warning(f"Кабина: переключателя {INTERCHANGE} нет, импортирую без него")
        elif unreal.SystemLibrary.get_console_variable_bool_value(INTERCHANGE):
            _console(f"{INTERCHANGE} false")
        else:
            before = None   # уже выключен, возвращать нечего
    except Exception as error:
        unreal.log_warning(f"Кабина: {INTERCHANGE} не переключился, импортирую без него: {error}")
    try:
        yield
    finally:
        if before:
            try:
                _console(f"{INTERCHANGE} {before}")
            except Exception as error:
                unreal.log_warning(f"Кабина: верни вручную в консоли: {INTERCHANGE} {before} ({error})")


def _console(command):
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.SystemLibrary.execute_console_command(world, command)


# --- Палитра и материалы ---------------------------------------------------------
def _import_texture(assets, path, about):
    """Перезаписывается на месте: на неё ссылаются материалы."""
    name = about["name"]
    _import(path, name, unreal.TextureFactory())
    texture = _load(assets, name)
    if not isinstance(texture, unreal.Texture2D):
        raise CabinError(f"{name}: картинка не импортировалась, подробности выше в журнале")
    # Ячейки одного цвета: без сглаживания, сжатия и уменьшенных копий соседние цвета не смешиваются.
    _set(texture, filter=unreal.TextureFilter.TF_NEAREST, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
         compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON, srgb=True, never_stream=True)
    _finish(assets, texture, name, about["content_sha256"])


def _build_material(assets, name, look, texture_name, stamp):
    library, kinds = unreal.MaterialEditingLibrary, unreal.MaterialProperty
    material = _load(assets, name)
    if material is None:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(material, unreal.Material):
        raise CabinError(f"{name}: материал не создался")
    library.delete_all_material_expressions(material)

    def node(kind, x, y, **values):
        made = library.create_material_expression(material, kind, x, y)
        _set(made, **values)
        return made

    def connect(made, target):
        if not library.connect_material_property(made, "", target):
            raise CabinError(f"{name}: узел не подключился к {target}")

    palette = node(unreal.MaterialExpressionTextureSample, -600, 0, texture=_load(assets, texture_name))
    if "glow" in look:
        _set(material, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
        glow = node(unreal.MaterialExpressionMultiply, -300, 0, const_b=look["glow"])
        if not library.connect_material_expressions(palette, "", glow, "A"):
            raise CabinError(f"{name}: палитра не подключилась к свечению")
        connect(glow, kinds.MP_EMISSIVE_COLOR)
    else:
        _set(material, shading_model=unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
        connect(palette, kinds.MP_BASE_COLOR)
        connect(node(unreal.MaterialExpressionConstant, -300, 200, r=look["metallic"]), kinds.MP_METALLIC)
        connect(node(unreal.MaterialExpressionConstant, -300, 300, r=look["roughness"]), kinds.MP_ROUGHNESS)
    problems = library.recompile_material(material)
    if problems:
        raise CabinError(f"{name}: материал не собрался: " + "; ".join(str(p) for p in problems))
    _finish(assets, material, name, stamp)


# --- Меши ---------------------------------------------------------------------
def _options(fix):
    scale, roll, pitch, yaw = fix
    options = unreal.FbxImportUI()
    _set(options, automated_import_should_detect_type=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, import_as_skeletal=False,
         import_mesh=True, import_materials=False, import_textures=False, import_animations=False)
    _set(options.get_editor_property("static_mesh_import_data"),
         combine_meshes=True, convert_scene=True, convert_scene_unit=True, transform_vertex_to_absolute=True,
         coordinate_system_policy=unreal.CoordinateSystemPolicy.MATCH_UP_FORWARD_AXES, force_front_x_axis=False,
         auto_generate_collision=False, build_nanite=False, generate_lightmap_u_vs=False,
         normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
         import_uniform_scale=scale, import_rotation=unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw))
    return options


def _replace_mesh(assets, path, name, fix):
    """Удаляет старый меш и импортирует новый. Поверх старого нельзя: фабрика откроет окно выбора файла."""
    options, factory = _options(fix), unreal.FbxFactory()   # до удаления: здесь могут найтись чужие имена настроек
    if assets.does_asset_exist(_path(name)) and not assets.delete_asset(_path(name)):
        raise CabinError("старый меш не удалился. Закрой окна, где он открыт, и повтори: import cabin_import; cabin_import.run()")
    _import(path, name, factory, options)
    mesh = _load(assets, name)
    if not isinstance(mesh, unreal.StaticMesh):
        raise CabinError("FBX не импортировался, подробности выше в журнале")
    return mesh


def _import_mesh(assets, editor, path, name, about, fix):
    """Импорт, сверка с манифестом, материалы. Возвращает подошедшую поправку масштаба и осей для следующих частей."""
    want = (about["min"], about["max"])
    mesh = _replace_mesh(assets, path, name, fix)
    if fix != NO_FIX and not _close(_box(mesh), want):
        fix = NO_FIX
        mesh = _replace_mesh(assets, path, name, fix)
    if not _close(_box(mesh), want):
        first = _box(mesh)
        fix = _find_fix(first, want)
        if fix is None:
            raise CabinError(f"габариты не те. {_boxes_text(want, first)}")
        mesh = _replace_mesh(assets, path, name, fix)
        if not _close(_box(mesh), want):
            raise CabinError(f"габариты не те и после поправки {fix}. {_boxes_text(want, _box(mesh))}")
        unreal.log_warning(f"Кабина: {name}: поправлены масштаб и поворот {fix} (масштаб, roll, pitch, yaw)")

    slots = [str(slot.get_editor_property("material_slot_name")) for slot in mesh.get_editor_property("static_materials")]
    if sorted(slots) != sorted(about["slots"]):
        raise CabinError(f"слоты материалов {slots}, ожидались {about['slots']}")
    _assign(assets, mesh, about["slots"])
    if editor.get_simple_collision_count(mesh) > 0:
        editor.remove_collisions(mesh)
        if editor.get_simple_collision_count(mesh) > 0:
            raise CabinError("не удалилась лишняя коллизия")
    assets.set_metadata_tag(mesh, FIX, json.dumps(fix))
    _finish(assets, mesh, name, about["content_sha256"])
    return fix


def _assign(assets, mesh, slots):
    for slot in slots:
        mesh.set_material(mesh.get_material_index(slot), _load(assets, slot))


def _restore_materials(assets, name, about):
    """Материал удалили и он создан заново: у готовых мешей слот опустел."""
    mesh = _load(assets, name)
    lost = [slot for slot in about["slots"] if mesh.get_material(mesh.get_material_index(slot)) is None]
    if lost:
        _assign(assets, mesh, lost)
        _save(assets, mesh, name)


def _known_fix(assets, meshes):
    """Поправка с прошлого раза. Берётся у оболочки (первая в манифесте): она несимметрична, ошибиться нельзя."""
    shell = _load(assets, next(iter(meshes)))
    try:
        return tuple(json.loads(str(assets.get_metadata_tag(shell, FIX)))) if shell else NO_FIX
    except ValueError:
        return NO_FIX


# --- Габариты -------------------------------------------------------------------
def _box(mesh):
    box = mesh.get_bounding_box()
    return tuple([getattr(corner, axis) for axis in "xyz"] for corner in (box.min, box.max))


def _close(a, b):
    return all(abs(p - q) <= TOLERANCE for one, two in zip(a, b) for p, q in zip(one, two))


def _boxes_text(want, got):
    def text(box):
        return " .. ".join("(" + ", ".join(f"{v:.1f}" for v in corner) + ")" for corner in box)
    return f"Нужно {text(want)}, получено {text(got)} см"


def _turn(point, roll, pitch, yaw):
    """Поворот FRotator на углы, кратные 90."""
    (sr, cr), (sp, cp), (sy, cy) = (((0, 1), (1, 0), (0, -1), (-1, 0))[angle // 90 % 4] for angle in (roll, pitch, yaw))
    rows = ((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp), (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))
    return [sum(point[i] * rows[i][k] for i in range(3)) for k in range(3)]


def _find_fix(got, want):
    """Масштаб и поворот, которые переводят полученную оболочку в нужную, или None."""
    have, need = (sorted(box[1][k] - box[0][k] for k in range(3)) for box in (got, want))
    if min(have) <= 0:
        return None
    scale = need[2] / have[2]
    scale = 1.0 if abs(scale - 1) < 0.01 else scale
    turns = sorted(itertools.product((0, 90, 180, -90), repeat=3), key=lambda t: sum(map(bool, t)))
    for turn in turns:
        a, b = (_turn([v * scale for v in corner], *turn) for corner in got)
        if _close(([min(p, q) for p, q in zip(a, b)], [max(p, q) for p, q in zip(a, b)]), want):
            return (scale, *turn)
    return None
