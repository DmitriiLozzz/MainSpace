# PlantsCollectGame

## Цель
Проект Unreal Engine 5.7 на C++. Нынешняя цель: объект «Мороженое» (рожок и три шарика из стандартных фигур движка), который можно поставить на сцену. Задача подробно — `docs/plan/brief.md`.

## Где что
- `Source/PlantsCollectGame/` — C++-код игрового модуля.
- `Tools/checks/` — проверки без движка (`*.py`); каждую запускает команда проверки.
- `docs/plan/` — план лида: цель, этапы, задачи; меняет только `lead.py`.

## Проверка работы
- Перед слиянием должна проходить: `python3 -c "import json,pathlib,subprocess,sys; assert json.load(open('PlantsCollectGame.uproject',encoding='utf-8-sig'))['EngineAssociation']=='5.7'; [subprocess.run([sys.executable,str(f)],check=True) for f in sorted(pathlib.Path('Tools/checks').glob('*.py'))]"`
- Это не сборка: Unreal в облаке нет. Сборку и вид на сцене без компьютера с Unreal 5.7 подтверждёнными не называть.

## Большие цели: лид и воркеры
- Цель на несколько задач веди навыком `lead` (`/lead`): главный диалог планирует и раздаёт, воркеры работают в ветках `task/<номер>`, результат проверяет `task-reviewer`. Мелкую правку делай сразу.
- Дали задачу с номером и веткой `task/…` — ты воркер, работай по навыку `task-work`.
- Бинарные файлы в один момент меняет только одна задача: git их не сливает.
