# PlantsCollectGame

## Цель
Игра на Unreal Engine 5.7 (пока пустой C++ проект). Текущая цель: своя 3D-модель милой мультяшной зелёной жабы, неподвижная фигурка, готовая к импорту в Unreal.

## Где что
- `docs/plan/` — план лида: цель, этапы, задачи; меняет только `lead.py`.

## Проверка работы
- Перед слиянием из корня проекта должна проходить команда (её же лид передаёт в `lead.py init --check`); она запускает `Tools/checks/*.py`. Подробности в `docs/plan/tech.md`.

```
uv run --no-project --python 3.13 --with bpy==5.3.1 python -c "import json,pathlib,subprocess,sys; assert json.load(open('PlantsCollectGame.uproject',encoding='utf-8-sig'))['EngineAssociation']=='5.7'; [subprocess.run([sys.executable,str(f)],check=True) for f in sorted(pathlib.Path('Tools/checks').glob('*.py'))]"
```

## Большие цели: лид и воркеры
- Цель на несколько задач веди навыком `lead` (`/lead`): главный диалог планирует и раздаёт, воркеры работают в ветках `task/<номер>`, результат проверяет `task-reviewer`. Мелкую правку делай сразу.
- Дали задачу с номером и веткой `task/…` — ты воркер, работай по навыку `task-work`.
- Бинарные файлы в один момент меняет только одна задача: git их не сливает.
