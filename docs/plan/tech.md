# Техника: «Мороженое»

## Кратко для лида
- Проект: пустой C++ проект UE 5.7 (`PlantsCollectGame.uproject`, один модуль); `Content/` пуст.
- Как делать: C++ актор `AIceCream` в `Source/`, фигуры `/Engine/BasicShapes`, цвет через динамический материал. Без `.uasset`, пакетов, ключей, сети.
- Нельзя в облаке: собрать проект, открыть редактор, увидеть объект. Компьютер пользователя не подключён; кто проверит, спрошено в чате техотдела.
- Проверка перед слиянием: команда из раздела «Проверка работы» в CLAUDE.md (не сборка; запускает `Tools/checks/*.py`).
- Вливать другие ветки не нужно: в них другие цели.

## Что проверено (2026-12-23)
- Ветка `task/a11a-tech` начата от `origin/claude/gallant-planck-elxlsz` (fbf2baa): там пустой проект, шаблон лида и задача. `master` старее.
- В облаке есть Python 3.13, git-lfs, cmake, clang-format. Unreal Editor и UnrealBuildTool нет.
- Сайты Epic сетью закрыты, репозиторий `EpicGames/UnrealEngine` сессии не открыт. Документацию движка с его сайта не прочитать.
- Компьютер «Rocket» виден, но папка `claude-remote` облаку недоступна (`not_available`).
- Команда проверки выполнена в облаке и проходит.

## Команды
Проверка (из корня проекта):

```
python3 -c "import json,pathlib,subprocess,sys; assert json.load(open('PlantsCollectGame.uproject',encoding='utf-8-sig'))['EngineAssociation']=='5.7'; [subprocess.run([sys.executable,str(f)],check=True) for f in sorted(pathlib.Path('Tools/checks').glob('*.py'))]"
```

Сборка, только на компьютере с UE 5.7 (Windows нужен Visual Studio с набором «Разработка игр на C++»). Здесь не запускалась:

```
"<UE_5.7>\Engine\Build\BatchFiles\Build.bat" PlantsCollectGameEditor Win64 Development -Project="<проект>\PlantsCollectGame.uproject" -WaitMutex
```

Без командной строки: открыть `.uproject` и согласиться на пересборку модулей.

## Приёмы
В движке ни один из них здесь не проверен.
- Актор: `USceneComponent` корнем, под ним четыре `UStaticMeshComponent`. Меши и материал берутся в конструкторе через `ConstructorHelpers::FObjectFinder`: `/Engine/BasicShapes/Cone.Cone`, `Sphere.Sphere`, `BasicShapeMaterial.BasicShapeMaterial`.
- Фигуры по 100 единиц (см), начало координат в центре. Конус стоит остриём вверх: для рожка перевернуть на 180°.
- Ноль актора лучше в нижней точке рожка.
- Цвет: `UMaterialInstanceDynamic` в `OnConstruction`, параметр `Color`. Тот же приём есть в `ArenaActor.cpp` ветки `origin/claude/focused-dirac-9er2yb` (только образец, не вливать).
- Поставить на сцену: панель Place Actors (поиск по имени класса) или Content Browser с включённым показом C++ Classes.
- Размеры и «без щелей» проверить скриптом в `Tools/checks/`: соседние фигуры перекрываются, общая высота около 30. У конуса ширина сверху нулевая, поэтому учитывать, что после переворота сверху широкое основание.

## Правила кода
- `.cpp` с кириллицей — UTF-8 с BOM, отступы табами (стиль Unreal).
- Затенение переменных считай ошибкой сборки.
- `Config/` не менять без нужды: редактор правит его сам.
- `*.uasset`, `*.png` и другие бинарные идут через Git LFS (`.gitattributes`); для этой цели они не нужны.
- `unreal-mcp` требует открытого редактора и `.mcp.json`; здесь этого нет, для цели не нужно.
