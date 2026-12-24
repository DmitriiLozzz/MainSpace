# Техника: установка UE 5.9

## Кратко для лида
- Проект: пустой C++ модуль на UE 5.7, `Content/` пуст. Итог цели — один документ в `docs/` (например `docs/UE59-USTANOVKA.md`).
- Инструменты: git, python3, WebSearch. Пакеты, ключи и новые доступы не нужны.
- Нельзя: поставить или запустить UE из облака, открыть сайты Epic и Microsoft напрямую, дойти до компьютера Rocket (папка не отдаётся облачным сессиям).
- Проверка: `git grep -q "EngineAssociation.*5\.7" -- PlantsCollectGame.uproject` (сейчас проходит).
- Сверх неё: `git diff --exit-code origin/claude/laughing-dijkstra-y82mty...HEAD -- PlantsCollectGame.uproject Source Config Content`.
- Вливать другую ветку не нужно: вся нужная работа уже в `claude/laughing-dijkstra-y82mty`.
- Достаточно одной задачи. Закрывает цель только подтверждение заказчика, что редактор 5.9 запустился.

## Что проверено (2026-12-24)
- Основная ветка верная: в ней `brief.md`. Остальные ветки `claude/*` и `task/*` с коммитами впереди основной датированы 23 декабря и по темам относятся к прежним целям.
- `WebSearch` работает и отдаёт выдержки из страниц Epic (`"mode": "extended"`, при нужде `allowed_domains`).
- Прямой доступ: `www.unrealengine.com`, `dev.epicgames.com`, `store.epicgames.com`, `learn.microsoft.com` — отказ прокси 403. Обходить не пытаться.
- `list_computer_folders`: у Rocket папка `claude-remote` со статусом `not_available`. Для инструкции компьютер не нужен.

## Факты из поиска (страницы не открывались, это пересказ поисковика)
По заметкам к выпуску 5.9:
- Visual Studio: минимум 2022 17.14, рекомендуется 2026.
- MSVC: минимум 14.38, рекомендуется 14.50.
- Windows SDK: минимум 10.0.22621.0, по умолчанию 10.0.26100.0.
- .NET 10.0 указан для VS 2026; относится ли это к Windows, по выдержке неясно.

Источники:
- https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-release-notes
- https://dev.epicgames.com/documentation/unreal-engine/setting-up-visual-studio-development-environment-for-cplusplus-projects-in-unreal-engine
- https://dev.epicgames.com/documentation/unreal-engine/hardware-and-software-specifications-for-unreal-engine
- https://forums.unrealengine.com/t/unreal-engine-5-9-released/2880274

Не найдено: размер загрузки и место на диске именно для 5.9. Цифры по старым версиям расходятся (примерно 30–115 ГБ). В инструкции пометить «не проверено» и отправить заказчика смотреть размер в окне установки Launcher.

## Указания воркеру
- Писать по-русски, коротко, по шагам; все пункты «Входит» и «Готово, когда» — в `docs/plan/brief.md`.
- Версии и размеры, не подтверждённые открытой страницей, помечать «не проверено» и давать ссылку на источник.
- Названия кнопок Launcher по памяти тоже помечать непроверенными, если поиск их не подтвердил.
- Обязательно: не открывать проект в 5.9 и не соглашаться на конвертацию; UE 5.7 не удалять.
- Не трогать `PlantsCollectGame.uproject`, `Source/`, `Config/`, `Content/`.
- Бинарные файлы не нужны (картинки ушли бы в Git LFS).
- Ветка задачи: `git fetch origin && git switch -c task/<номер> origin/claude/laughing-dijkstra-y82mty`.
