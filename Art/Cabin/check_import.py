"""Проверка Content/Python на заглушке модуля unreal: python3 Art/Cabin/check_import.py. Код 0: всё в порядке.

Заглушка знает только имена, сверенные с документацией (docs/plan/2-1.md): любое другое имя роняет проверку.
Настоящий импорт она не заменяет: оси, масштаб и вид материалов подтверждает только редактор.
"""
import json
import shutil
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
sys.path.insert(0, str(PROJECT / "Content" / "Python"))
sys.dont_write_bytecode = True

FOLDER = "/Game/Cabin/"
CVAR = "Interchange.FeatureFlags.Import.FBX"
FBX_UI = {"automated_import_should_detect_type", "mesh_type_to_import", "import_as_skeletal", "import_mesh", "import_materials", "import_textures", "import_animations"}
FBX_MESH = {"combine_meshes", "convert_scene", "convert_scene_unit", "transform_vertex_to_absolute", "coordinate_system_policy", "force_front_x_axis",
            "auto_generate_collision", "build_nanite", "generate_lightmap_u_vs", "normal_import_method", "import_uniform_scale", "import_rotation"}
TASK = {"filename", "destination_path", "destination_name", "factory", "options", "automated", "replace_existing", "save"}
ENUMS = {
    "FBXImportType": "FBXIT_STATIC_MESH", "FBXNormalImportMethod": "FBXNIM_IMPORT_NORMALS", "CoordinateSystemPolicy": "MATCH_UP_FORWARD_AXES",
    "TextureFilter": "TF_NEAREST", "TextureMipGenSettings": "TMGS_NO_MIPMAPS", "TextureCompressionSettings": "TC_EDITOR_ICON",
    "MaterialShadingModel": "MSM_DEFAULT_LIT MSM_UNLIT", "MaterialProperty": "MP_BASE_COLOR MP_METALLIC MP_ROUGHNESS MP_EMISSIVE_COLOR", "AppMsgType": "OK",
}


class Thing:
    """Объект Unreal: принимает только перечисленные свойства."""
    PROPS = set()

    def __init__(self):
        self.values, self.tags = {}, {}

    def set_editor_property(self, name, value):
        if name not in self.PROPS:
            raise Exception(f"нет свойства {type(self).__name__}.{name}")
        self.values[name] = value

    def get_editor_property(self, name):
        if name not in self.PROPS:
            raise Exception(f"нет свойства {type(self).__name__}.{name}")
        return self.values[name]


def kind(name, props=()):
    return type(name, (Thing,), {"PROPS": set(props)})


class Editor:
    """Один запуск проекта: ассеты, журнал, вызовы. Настройки поломок: scale, turn, fail."""

    def __init__(self, project):
        self.project, self.assets = project, {}
        self.scale, self.turn, self.fail = 1.0, (0, 0, 0), None
        self.cvar, self.command, self.unattended, self.is_editor = "true", "UnrealEditor.exe Game.uproject", False, True
        self.loading, self.tick_inside, self.dialogs = 2, False, []
        self.classes = vars(self._module())   # одни на все запуски: ассеты их переживают
        self.restart()

    def restart(self):
        self.calls, self.logs, self.ticks, self.next = [], [], {}, 0
        self.module = types.ModuleType("unreal")
        vars(self.module).update(self.classes)
        sys.modules["unreal"] = self.module
        for name in ("cabin_import", "init_unreal"):
            sys.modules.pop(name, None)

    def tick(self):
        for call in list(self.ticks.values()):
            call(0.016)

    def start(self):
        """Открытие редактора: init_unreal и несколько тиков. Возвращает тексты журнала."""
        self.restart()
        self.loading = 2
        import init_unreal  # noqa: F401
        for _ in range(5):
            self.tick()
        return "\n".join(text for _, text in self.logs)

    def errors(self):
        return [text for level, text in self.logs if level == "error"]

    def names(self, *kinds):
        return [call[1] for call in self.calls if call[0] in kinds]

    # --- что делает «движок»
    def _import(self, tasks):
        u = self.module
        for task in tasks:
            values = task.values
            assert set(values) >= TASK - {"options"}, f"у задачи импорта не всё: {sorted(values)}"
            assert values["automated"] and not values["save"]
            path, source = values["destination_path"] + "/" + values["destination_name"], Path(values["filename"])
            assert source.is_absolute() and source.exists()
            self.calls.append(("import", values["destination_name"]))
            if self.tick_inside:
                self.tick()
            if self.fail == values["destination_name"]:
                raise RuntimeError("движок отказал")
            if isinstance(values["factory"], u.TextureFactory):
                self.assets.setdefault(path, u.Texture2D())
                continue
            assert isinstance(values["factory"], u.FbxFactory) and isinstance(values["options"], u.FbxImportUI)
            assert path not in self.assets, "импорт поверх готового меша: настоящий редактор зависнет на окне"
            assert self.cvar in ("", "false"), "Interchange не выключен"
            options = values["options"].values
            assert set(options) == FBX_UI | {"static_mesh_import_data"} and options["import_mesh"] and not options["import_materials"]
            data = options["static_mesh_import_data"].values
            assert set(data) == FBX_MESH, f"параметры меша: {set(data) ^ FBX_MESH}"
            about = json.loads((source.parent / "manifest.json").read_text(encoding="utf-8"))["meshes"][source.stem]
            fix = data["import_rotation"]
            corners = [[v * self.scale * data["import_uniform_scale"] for v in about[end]] for end in ("min", "max")]
            corners = [rotate(rotate(c, *self.turn), fix.roll, fix.pitch, fix.yaw) for c in corners]
            mesh = u.StaticMesh()
            mesh.box = types.SimpleNamespace(**{end: types.SimpleNamespace(**{axis: f(c[k] for c in corners) for k, axis in enumerate("xyz")}) for end, f in (("min", min), ("max", max))})
            mesh.slots, mesh.materials = list(about["slots"]), [None] * len(about["slots"])
            mesh.values["static_materials"] = []
            for slot in mesh.slots:
                item = u.StaticMaterial()
                item.values["material_slot_name"] = slot
                mesh.values["static_materials"].append(item)
            self.assets[path] = mesh

    def _module(editor):
        u = types.ModuleType("unreal")
        for name, members in ENUMS.items():
            setattr(u, name, type(name, (), {m: f"{name}.{m}" for m in members.split()}))
        for name, props in {"FbxFactory": (), "TextureFactory": (), "MaterialFactoryNew": (), "AssetImportTask": TASK,
                            "Texture2D": ("filter", "mip_gen_settings", "compression_settings", "srgb", "never_stream"), "Material": ("shading_model",),
                            "StaticMaterial": ("material_slot_name", "material_interface"), "FbxStaticMeshImportData": FBX_MESH,
                            "MaterialExpressionTextureSample": ("texture",), "MaterialExpressionConstant": ("r",), "MaterialExpressionMultiply": ("const_a", "const_b")}.items():
            setattr(u, name, kind(name, props))

        class FbxImportUI(kind("FbxImportUI", FBX_UI | {"static_mesh_import_data"})):
            def __init__(self):
                super().__init__()
                self.values["static_mesh_import_data"] = u.FbxStaticMeshImportData()

        class StaticMesh(kind("StaticMesh", ("static_materials",))):
            def get_bounding_box(self):
                return self.box

            def get_material_index(self, slot):
                return self.slots.index(slot) if slot in self.slots else -1

            def get_material(self, index):
                found = self.materials[index]
                return found if found in editor.assets.values() else None

            def set_material(self, index, material):
                assert material is not None and index >= 0
                self.materials[index] = material

        class Rotator:
            def __init__(self, roll=0.0, pitch=0.0, yaw=0.0):
                self.roll, self.pitch, self.yaw = roll, pitch, yaw

        class EditorAssetSubsystem:
            does_asset_exist = staticmethod(lambda path: path in editor.assets)
            load_asset = staticmethod(lambda path: editor.assets[path])
            does_directory_exist = staticmethod(lambda path: False)
            make_directory = staticmethod(lambda path: True)
            get_metadata_tag = staticmethod(lambda asset, tag: asset.tags.get(tag, ""))

            @staticmethod
            def delete_asset(path):
                editor.calls.append(("delete", path.rsplit("/", 1)[1]))
                del editor.assets[path]
                return True

            @staticmethod
            def set_metadata_tag(asset, tag, value):
                assert isinstance(value, str)
                asset.tags[tag] = value
                editor.calls.append(("tag", tag))

            @staticmethod
            def save_loaded_asset(asset, only_if_is_dirty=True):
                editor.calls.append(("save", next(path for path, a in editor.assets.items() if a is asset).rsplit("/", 1)[1]))
                return True

        class StaticMeshEditorSubsystem:
            get_simple_collision_count = staticmethod(lambda mesh: 0)
            remove_collisions = staticmethod(lambda mesh: True)

        class UnrealEditorSubsystem:
            get_editor_world = staticmethod(lambda: "мир")

        class SystemLibrary:
            get_command_line = staticmethod(lambda: editor.command)
            is_unattended = staticmethod(lambda: editor.unattended)
            get_console_variable_string_value = staticmethod(lambda name: editor.cvar if name == CVAR else "")
            get_console_variable_bool_value = staticmethod(lambda name: name == CVAR and editor.cvar == "true")

            @staticmethod
            def execute_console_command(world, command, specific_player=None):
                assert world == "мир"
                name, value = command.split()
                assert name == CVAR
                editor.cvar = value

        class MaterialEditingLibrary:
            @staticmethod
            def delete_all_material_expressions(material):
                material.nodes = []

            @staticmethod
            def create_material_expression(material, kind, node_pos_x=0, node_pos_y=0):
                made = kind()
                material.nodes.append(made)
                made.material = material
                return made

            @staticmethod
            def connect_material_expressions(start, output, end, target):
                assert isinstance(end, u.MaterialExpressionMultiply) and target in ("A", "B")
                end.source = start
                return True

            @staticmethod
            def connect_material_property(node, output, target):
                node.material.__dict__.setdefault("links", {})[target] = node
                return True

            @staticmethod
            def recompile_material(material):
                return []

        class AssetTools:
            @staticmethod
            def create_asset(asset_name, package_path, asset_class, factory):
                assert isinstance(factory, u.MaterialFactoryNew)
                editor.calls.append(("create", asset_name))
                made = editor.assets[f"{package_path}/{asset_name}"] = asset_class()
                return made

            import_asset_tasks = staticmethod(editor._import)

        class Registry:
            @staticmethod
            def is_loading_assets():
                editor.loading -= 1
                return editor.loading >= 0

        class ScopedSlowTask:
            def __init__(self, work, desc="", enabled=True):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def make_dialog(self, can_cancel=False, allow_in_pie=False):
                pass

            def enter_progress_frame(self, work=1.0, desc=""):
                pass

        class EditorDialog:
            show_message = staticmethod(lambda title, message, message_type: editor.dialogs.append(message))

        def register(call):
            editor.next += 1
            editor.ticks[editor.next] = call
            return editor.next

        for thing in (FbxImportUI, StaticMesh, Rotator, EditorAssetSubsystem, StaticMeshEditorSubsystem, UnrealEditorSubsystem, SystemLibrary, MaterialEditingLibrary, ScopedSlowTask, EditorDialog):
            setattr(u, thing.__name__, thing)
        u.AssetToolsHelpers = type("AssetToolsHelpers", (), {"get_asset_tools": staticmethod(AssetTools)})
        u.AssetRegistryHelpers = type("AssetRegistryHelpers", (), {"get_asset_registry": staticmethod(Registry)})
        u.Paths = type("Paths", (), {"project_dir": staticmethod(lambda: "../../Game/"), "convert_relative_path_to_full": staticmethod(lambda path: str(editor.project) + "/")})
        u.get_editor_subsystem = lambda wanted: wanted()
        u.is_editor = lambda: editor.is_editor
        u.register_slate_post_tick_callback = register
        u.unregister_slate_post_tick_callback = lambda handle: editor.ticks.pop(handle)
        for level, name in (("log", "log"), ("warning", "log_warning"), ("error", "log_error")):
            setattr(u, name, lambda text, level=level: editor.logs.append((level, str(text))))
        return u


def rotate(point, roll, pitch, yaw):
    """Как FRotator: сначала roll вокруг X, затем pitch вокруг Y, затем yaw вокруг Z."""
    x, y, z = point
    for _ in range(roll // 90 % 4):
        y, z = z, -y
    for _ in range(pitch // 90 % 4):
        x, z = -z, x
    for _ in range(yaw // 90 % 4):
        x, y = -y, x
    return [x, y, z]


# --- Случаи: каждый начинает с пустого проекта -------------------------------------
MESHES = ["SM_Cabin_Shell", "SM_Cabin_Helm", "SM_Cabin_Wheel", "SM_Cabin_Garden", "SM_Cabin_Comms"]
MATERIALS = ["M_Ship_Matte", "M_Ship_Metal", "M_Ship_Glow"]
POINTER = "version https://git-lfs.github.com/spec/v1\noid sha256:0\nsize 1\n"


def export(editor):
    return editor.project / "Art" / "Cabin" / "export"


def edit_manifest(editor, change):
    path = export(editor) / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def ready(editor):
    """Всё на месте: пять мешей с материалами и метками."""
    assert set(editor.assets) == {FOLDER + n for n in (*MESHES, *MATERIALS, "T_Ship_Palette")}, sorted(editor.assets)
    assert all("CabinSource" in a.tags for a in editor.assets.values())
    for name in MESHES:
        mesh = editor.assets[FOLDER + name]
        assert [editor.assets[FOLDER + s] for s in mesh.slots] == mesh.materials, name
        about = json.loads((export(editor) / "manifest.json").read_text(encoding="utf-8"))["meshes"][name]
        for end in ("min", "max"):
            assert all(abs(getattr(getattr(mesh.box, end), axis) - about[end][k]) < 0.5 for k, axis in enumerate("xyz")), name
    assert editor.cvar == "true" and not editor.ticks and not editor.errors()


def case_first_and_second(e):
    log = e.start()
    ready(e)
    assert "обновлено 5 из 5" in log
    assert e.names("import", "create") == ["T_Ship_Palette", *MATERIALS, *MESHES], "порядок"
    assert e.calls[-1] == ("save", MESHES[-1]) and e.calls[-2] == ("tag", "CabinSource"), "метка не последняя"
    matte, metal, glow = (e.assets[FOLDER + n] for n in MATERIALS)
    assert glow.values["shading_model"].endswith("MSM_UNLIT") and list(glow.links) == ["MaterialProperty.MP_EMISSIVE_COLOR"]
    assert metal.links["MaterialProperty.MP_METALLIC"].values["r"] == 0.55 and matte.links["MaterialProperty.MP_ROUGHNESS"].values["r"] == 0.62
    assert matte.links["MaterialProperty.MP_BASE_COLOR"].values["texture"] is e.assets[FOLDER + "T_Ship_Palette"]
    log = e.start()
    assert not e.calls and len(e.logs) == 1 and "уже на месте" in log


def case_missing_mesh(e):
    e.start()
    del e.assets[FOLDER + "SM_Cabin_Helm"]
    assert "обновлено 1 из 5" in e.start()
    ready(e)
    assert e.names("import", "delete", "create") == ["SM_Cabin_Helm"]


def case_new_fbx(e):
    e.start()
    edit_manifest(e, lambda m: m["meshes"]["SM_Cabin_Garden"].update(content_sha256="другой"))
    e.start()
    ready(e)
    assert [c for c in e.calls if c[0] in ("import", "delete")] == [("delete", "SM_Cabin_Garden"), ("import", "SM_Cabin_Garden")]


def case_new_palette(e):
    e.start()
    before = dict(e.assets)
    edit_manifest(e, lambda m: m["texture"].update(content_sha256="другой"))
    e.start()
    ready(e)
    assert e.assets == before and not e.names("delete") and e.names("import") == ["T_Ship_Palette"]


def case_lost_material(e):
    e.start()
    del e.assets[FOLDER + "M_Ship_Glow"]
    e.start()
    ready(e)
    assert e.names("import", "delete") == []


def case_force(e):
    e.start()
    e.restart()
    import cabin_import
    assert cabin_import.run(force=True)
    ready(e)
    assert len(e.names("import")) == 6 and e.names("delete") == MESHES


def _pointer(e, name):
    e.start()
    before = dict(e.assets)
    edit_manifest(e, lambda m: [about.update(content_sha256="другой") for about in (m["texture"], *m["meshes"].values())])
    (export(e) / name).write_text(POINTER)
    log = e.start()
    assert name in log and "git lfs install" in log and "git lfs pull" in log and len(e.errors()) == 1 and e.dialogs
    assert not e.calls and e.assets == before, "при указателе LFS что-то изменилось"


def case_pointer_fbx(e):
    _pointer(e, "SM_Cabin_Wheel.fbx")


def case_pointer_png(e):
    _pointer(e, "T_Ship_Palette.png")


def case_broken_files(e):
    with open(export(e) / "SM_Cabin_Shell.fbx", "ab") as file:
        file.write(b"0")
    (export(e) / "SM_Cabin_Helm.fbx").unlink()
    log = e.start()
    assert "SM_Cabin_Shell.fbx не совпал" in log and "SM_Cabin_Helm.fbx не найден" in log and not e.calls
    (export(e) / "manifest.json").unlink()
    assert "manifest.json" in e.start() and not e.calls


def case_tick_inside(e):
    e.tick_inside = True
    e.start()
    ready(e)
    assert len(e.names("import")) == 6


def case_busy(e):
    e.restart()
    import cabin_import
    e.module.ScopedSlowTask.make_dialog = lambda *_: results.append(cabin_import.run())
    results = []
    assert cabin_import.run() and results == [False]


def case_headless(e):
    for command, unattended, is_editor in (("UnrealEditor-Cmd Game.uproject -run=Cook -TargetPlatform=Android", False, True), ("x -Unattended", True, True), ("x -game", False, False)):
        e.command, e.unattended, e.is_editor = command, unattended, is_editor
        assert e.start() == "" and not e.ticks and not e.calls, command


def case_scale(e):
    e.scale = 100.0
    e.start()
    ready(e)
    assert e.names("import").count("SM_Cabin_Shell") == 2 and e.names("import").count("SM_Cabin_Wheel") == 1, "поправка не перешла к остальным"
    edit_manifest(e, lambda m: m["meshes"]["SM_Cabin_Wheel"].update(content_sha256="другой"))
    e.start()
    ready(e)
    assert e.names("import") == ["SM_Cabin_Wheel"], "поправка забыта"


def case_axes(e):
    for turn in ((0, 0, 90), (0, 0, 180), (0, 0, 270), (90, 0, 0), (270, 0, 90)):
        e.assets, e.turn = {}, turn
        e.start()
        ready(e)


def case_fix_outdated(e):
    e.turn = (0, 0, 90)
    e.start()
    e.turn = (0, 0, 0)
    edit_manifest(e, lambda m: [about.update(content_sha256="другой") for about in m["meshes"].values()])
    e.start()
    ready(e)


def case_wrong_size(e):
    e.restart()
    e.module.StaticMesh.get_bounding_box = lambda self: types.SimpleNamespace(min=self.box.min, max=types.SimpleNamespace(x=self.box.max.x + 50, y=self.box.max.y, z=self.box.max.z))
    import cabin_import
    assert not cabin_import.run()
    assert "Нужно" in e.errors()[0] and "получено" in e.errors()[0]
    assert not any("CabinSource" in e.assets[FOLDER + n].tags for n in MESHES if FOLDER + n in e.assets)


def case_exception(e):
    e.fail = "SM_Cabin_Helm"
    log = e.start()
    assert "движок отказал" in log and len(e.errors()) == 1 and e.cvar == "true"
    assert FOLDER + "SM_Cabin_Comms" in e.assets, "остальные части не импортированы"
    e.fail = None
    assert "обновлено 1 из 5" in e.start()
    ready(e)


def case_missing_names(e):
    e.restart()
    del e.module.FbxFactory, e.module.StaticMesh.get_bounding_box
    import cabin_import
    assert not cabin_import.run() and not e.calls
    assert "FbxFactory" in e.errors()[0] and "StaticMesh.get_bounding_box" in e.errors()[0] and "Traceback" not in e.errors()[0]


def case_missing_setting(e):
    e.start()
    before = e.assets[FOLDER + "SM_Cabin_Helm"]
    edit_manifest(e, lambda m: m["meshes"]["SM_Cabin_Helm"].update(content_sha256="другой"))
    e.restart()
    e.module.FbxStaticMeshImportData.PROPS = FBX_MESH - {"build_nanite"}
    import cabin_import
    assert not cabin_import.run() and "build_nanite" in e.errors()[0] and e.assets[FOLDER + "SM_Cabin_Helm"] is before


def case_no_optional_names(e):
    """Без переключателя Interchange, окна, командной строки и прогресса импорт всё равно идёт."""
    e.restart()
    e.cvar = ""
    del e.module.EditorDialog, e.module.ScopedSlowTask, e.module.SystemLibrary.get_command_line, e.module.SystemLibrary.is_unattended
    import init_unreal  # noqa: F401
    for _ in range(5):
        e.tick()
    assert len(e.assets) == 9 and not e.errors() and any(level == "warning" and CVAR in text for level, text in e.logs)
    e.restart()
    del e.module.SystemLibrary.get_console_variable_string_value
    import cabin_import
    assert cabin_import.run(force=True) and any(CVAR in text for level, text in e.logs if level == "warning")


def case_interchange_off(e):
    e.cvar = "false"
    e.start()
    assert e.cvar == "false" and len(e.assets) == 9 and not e.errors()


def main():
    failed = 0
    for name, case in [(n, f) for n, f in globals().items() if n.startswith("case_")]:
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(ROOT / "export", Path(folder) / "Art" / "Cabin" / "export")
            editor = Editor(Path(folder))
            try:
                case(editor)
                print("  есть ", name[5:])
            except Exception as error:
                failed += 1
                print("ОШИБКА:", name[5:], type(error).__name__, error, "| журнал:", editor.logs[-3:])
    print("Проверка импорта не пройдена" if failed else "Проверка импорта пройдена")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
