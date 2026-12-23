# Кабина капитана

Хаб игры от первого лица: штурвал и окно по центру, мини-сад слева, рация справа. Собирается скриптами на библиотеке `Art/Ship/shiplib` (`pip install bpy pillow`, проверено на 5.3.1). Готовый файл: `cabin.blend`, для Unreal: `export/`. Пробные сборки идут в `out/`, её в git нет.

## Как получить кабину в Unreal
1. Закрой редактор. В папке проекта: `git pull`, затем `git lfs install` и `git lfs pull` (без них вместо моделей скачаются текстовые указатели).
2. Открой проект. Мини-плагин `Plugins/CabinTools` включает Python, импорт в `/Game/Cabin` начнётся сам: пять мешей, палитра, три материала.
3. Открой Window > Output Log и найди `Кабина:`. Должно быть `обновлено 5 из 5, материалы готовы`, при следующих запусках `всё уже на месте, обновлять нечего`. Предупреждение про поправку масштаба и поворота не страшно. Ошибка называет причину и что сделать.

- **Строки `Кабина:` нет вообще**, значит Python не включился: Edit > Plugins, найди `Python Editor Script Plugin`, поставь галочку, Restart Now.
- **Обновил файлы при открытом редакторе** или хочешь импортировать всё заново. В Output Log переключи `Cmd` на `Python`: `import cabin_import; cabin_import.run()`, заново всё: `cabin_import.run(force=True)`.
- При обновлении меш удаляется и создаётся заново: ссылки на него из уровней пропадут, игра берёт его по пути.
- Файлы `Content/Cabin/*.uasset` в git не добавляй: они получаются из `export/`. Сборку для телефона делай там, где проект уже открывали в редакторе.

**Совсем без Python.** Перетащи в `/Game/Cabin` файлы из `export/`. Для FBX: Static Mesh, Combine Meshes, Convert Scene и Convert Scene Unit включены, Force Front XAxis, Generate Collision, Build Nanite, Import Materials и Import Textures выключены, Normal Import Method: Import Normals. Для `T_Ship_Palette`: Filter Nearest, Mip Gen Settings NoMipmaps, Compression UserInterface2D, sRGB включён. Создай материалы и назначь по именам слотов:

| Материал | Палитра (Texture Sample) | Числа |
|---|---|---|
| `M_Ship_Matte` | Base Color | Metallic 0, Roughness 0.62 |
| `M_Ship_Metal` | Base Color | Metallic 0.55, Roughness 0.36 |
| `M_Ship_Glow` | Emissive Color | Shading Model: Unlit |

## Как править в Blender
1. Открой `Art/Cabin/cabin.blend` (Blender 5.3 или новее). Правь части `SM_Cabin_*` в режиме правки: не переименовывай, не двигай сам предмет, новое присоединяй к части (Ctrl+J). Цвет: UV в нужную клетку палитры, материалы только `M_Ship_*`.
2. Сохрани и экспортируй из папки проекта. Если что-то не так, экспорт откажется и скажет почему:
```
"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b Art/Cabin/cabin.blend -P Art/Cabin/export_blend.py
```
3. Открой проект в Unreal: обновятся только изменённые части. Закоммить `cabin.blend` и `export/`.

Коробки нажатия и камеры от правок в Blender не меняются, они в `layout.py`. `--publish` собирает кабину скриптами заново и ручные правки не затрёт: откажется, пока не добавишь `--force`.

## Команды для сборки скриптами

```
python3 Art/Cabin/build.py                                  # out/cabin.blend и CabinLayout.h
python3 Art/Cabin/build.py --render all                     # картинки 1080x1920 -> out/render_*.png
python3 Art/Cabin/build.py --render seat --scale 0.5 --samples 24   # быстрая проба
python3 Art/Cabin/build.py --render all --wide              # то же для 16:9
python3 Art/Cabin/build.py --export                         # out/fbx/SM_Cabin_*.fbx
python3 Art/Cabin/build.py --publish                        # cabin.blend и export/ для Unreal
python3 Art/Cabin/export_blend.py                           # export/ из cabin.blend, нужен pip-модуль bpy
python3 Art/Cabin/check.py                                  # проверка, код 0
python3 Art/Cabin/check.py --break garden                   # портит кабину: проверка должна упасть
python3 Art/Cabin/check_import.py                           # импорт в Unreal на заглушке
```

## Где что
- `layout.py`: размеры, четыре камеры, горшки, коробки нажатия. Другие файлы координат предметов не хранят.
- `header.py`: пересчитывает `layout.py` в `Source/PlantsCollectGame/CabinLayout.h`. Руками заголовок не править.
- `publish.py`: что и как попадает в `export/`, хеши в `manifest.json`. `Content/Python/cabin_import.py`: импорт в Unreal.
- `parts/<имя>.py`: одна функция `build(ctx)` на часть. `dummies.py`: растения-заглушки для рендеров, в FBX их нет.
- Цвета и материалы: `Art/Ship/shiplib/palette.py`.

## Правила
- Здесь метры, X вперёд, Y влево, Z вверх. В Unreal: сантиметры, Y вправо, поэтому Y и повороты вокруг Z меняют знак.
- Пять FBX. Все ставятся в одну точку, кроме `SM_Cabin_Wheel`: его ноль на оси, место в `CabinLayout::WheelAxis`, вращение вокруг X.
- `FovH` дан для экрана 9:16. На более широком экране сохраняется высота кадра, пока угол не дойдёт до `MaxFovH`.
- С кресла коробки трёх предметов не перекрываются и целиком видны и в 9:16, и в 16:9.
- Свет и космос за окном есть только в `.blend` и рендерах, в FBX их нет. В проёме окна стекла нет.
- Не проверено в настоящем Unreal: импорт, оси, вид материалов, включение Python мини-плагином. Импорт сам сверяет габариты с манифестом.
