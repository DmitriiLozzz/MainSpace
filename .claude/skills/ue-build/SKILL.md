---
name: ue-build
description: Сборка, запуск тестов и открытие редактора Unreal для PlantsCollectGame. Используй, когда нужно скомпилировать, прогнать тесты или исправить ошибки сборки.
---
Нужны Windows, UE 5.7 и Visual Studio с C++. В облачном контейнере движка нет: выполни только `python3 Scripts/check_project.py` и скажи, что сборка не проверена.

```bash
powershell -ExecutionPolicy Bypass -File Scripts/ue.ps1 build
powershell -ExecutionPolicy Bypass -File Scripts/ue.ps1 test
powershell -ExecutionPolicy Bypass -File Scripts/ue.ps1 editor
```

- `test -Filter PlantsCollectGame.Inventory` запускает часть тестов.
- Движок не найден: задай `UE_ROOT` (папка, внутри которой лежит `Engine`).
- Сборка с открытым редактором может упасть из-за Live Coding. Попроси пользователя закрыть редактор, сам процесс не завершай.
- Исправляй первую ошибку в логе и собирай снова. Длинный лог отдай агенту `ue-log-analyst`.
