# PlantsCollectGame

## Цель
Игра на Unreal Engine 5.7 (C++), судя по названию — про сбор растений. Геймплея пока нет, есть только пустой проект. Текущая цель: проверить, что плагин лида (навык `lead` и панель `lead-panel`) работает в этом проекте.

## Где что
- `PlantsCollectGame.uproject`, `Source/`, `Config/` — проект Unreal: один модуль `PlantsCollectGame`, ввод через Enhanced Input.
- `Content/` — ассеты, хранятся в Git LFS.
- `.claude/skills/lead`, `.claude/skills/task-work`, `.claude/agents` — лид, воркер, проверяющий; `.claude/skills/lead-panel` — панель лида.
- `docs/plan/` — план лида: цель, этапы, задачи; меняет только `lead.py`.

## Проверка работы
- Перед слиянием: `python3 .claude/skills/lead/test_lead.py && python3 -m json.tool PlantsCollectGame.uproject` (на Windows `python`).
- Панель: `claude plugin test .claude/skills/lead-panel`.
- Код игры проверяется только сборкой на ПК с Unreal Engine 5.7. В облаке движка нет: пиши прямо «сборка не проверена».

## Большие цели: лид и воркеры
- Цель на несколько задач веди навыком `lead` (`/lead`): главный диалог планирует и раздаёт, воркеры работают в ветках `task/<номер>`, результат проверяет `task-reviewer`. Мелкую правку делай сразу.
- Дали задачу с номером и веткой `task/…` — ты воркер, работай по навыку `task-work`.
- Бинарные файлы в один момент меняет только одна задача: git их не сливает.
