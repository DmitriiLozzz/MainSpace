# Проверка журнала lead.py и Stop-хука

Проверены случаи, которых нет в `test_lead.py`. Код плагина не менялся. Linux, git 2.43, Python 3.13.

**Итог:** 16 случаев, 8 дефектов: высоких нет, средних 3, низких 5. Потери работы и слияния непринятого коммита не найдено. Незаписанные правки пользователя `merge` не трогает.

## Подготовка
Запускать из корня проекта одним сеансом bash. Все репозитории временные, `new` создаёт чистый.

```bash
SRC=$PWD; export PYTHONDONTWRITEBYTECODE=1
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; export TMPDIR=$T
L() { case "$(git worktree list --porcelain | head -1)" in "worktree $T/"*) ;; *) echo "не временный репозиторий"; return 9;; esac
      python3 .claude/skills/lead/lead.py "$@"; }
new() { P=$(mktemp -d)/p; mkdir "$P"; cd "$P"; git init -qb main; git config user.name t; git config user.email t@localhost
        mkdir -p .claude/skills; cp -r "$SRC/.claude/skills/lead" .claude/skills/; printf '1\n2\n3\n' > a.txt; echo b > b.txt
        git add -A; git commit -qm start; L init Цель --conductor on "$@"; L stage Э; }
add() { L task 1 "$1" --goal г --done д --files "${@:2}"; }             # add название файлы…
accept_plan() { L set $1 planning; L set $1 plan_review; L verdict $1 plan pass; }
work() { git worktree add -q -b task/$1 "$T/w$1" main; printf "$3" > "$T/w$1/$2"; git -C "$T/w$1" add -A   # коммит воркера
         git -C "$T/w$1" commit -qm w; git worktree remove "$T/w$1"; }
approved() { accept_plan $1; work "$@"; L set $1 review; L verdict $1 result pass --sha task/$1; }
reject() { mkdir -p .git/hooks; printf '#!/bin/sh\necho нельзя >&2; exit 1\n' > .git/hooks/$1; chmod +x .git/hooks/$1; }
```

## Случаи

`hook` ниже — `printf '%s' '<ввод>' | python3 .claude/skills/lead/lead.py hook`. «Обёртка» — команда Stop-хука из `SKILL.md` через `sh -c` с `CLAUDE_PROJECT_DIR`.

| № | Команда и условия | Ожидалось | Фактически | Вывод |
|---|---|---|---|---|
| 1 | Обёртка, есть готовая задача, `{"background_tasks":[]}` | JSON `block`, код 0 | Так и есть; напрямую то же | норма |
| 2а | `hook`: пустой ввод; `xx` | Без traceback | Пустой: `block` по делам. `xx`: пусто. Код 0, stderr пуст, через обёртку так же | норма |
| 2б | `hook`: `[]`, `null`, `{"background_tasks":["x"]}` | Без traceback | `AttributeError`, вывода нет. Напрямую код 1, через обёртку 0, traceback в stderr | Д8 |
| 2в | `hook`: `plan.json` — `{`; неизвестное состояние; плана нет; cwd вне git; cwd в другом репозитории | Молчит | Молчит, код 0, stderr пуст (напрямую и через обёртку) | норма, З1 |
| 2г | `hook`: `plan.json` — `{"stages":[]}` | Молчит | `KeyError: 'conductor'`. Напрямую код 1, через обёртку 0 | Д8 |
| 3а | `hook`, задача в `planning`; в фоне только `shell` или `monitor`, либо `subagent` со статусом `completed` | `block` | `block`; при `subagent`/`running` молчит | норма |
| 3б | Два раза `hook` с `"stop_hook_active":true`, дела те же | Защита от повтора | Оба раза одинаковый `block` | З2 |
| 4 | `L copy <mktemp>/dst`, там свой `.claude/settings.json` | Файл цел, о пропуске сказано | sha256 прежний, «уже есть, пропущено: .claude/settings.json», код 0 | норма, З3 |
| 5 | Копия `git worktree add … .claude/worktrees/w`; `lead.py` **из самой копии**: `status`, `brief`, `set`, `verdict`, `hook`, `merge` | Меняется план основной папки | Весь цикл прошёл, слито в `main`; `plan.json` и ветка копии прежние | норма |
| 5а | Там же `verdict 1-1 result pass --sha HEAD` | Принять HEAD копии | Отказ «нужна новая проверка»: `HEAD` берётся из основной папки | З4 |
| 6 | `L merge 1-1`, в `a.txt` незаписанная правка, задача меняет его же | Отказ, правка цела | Код 1, «local changes… overwritten». Правка, HEAD и `approved` прежние, лишних копий нет. После отмены правки влита | норма |
| 7а | `L merge 1-1`, в индексе несвязанный `b.txt` или сам `plan.json` | Влить или отказ без потерь | Отказ, HEAD, индекс и `approved` прежние | норма |
| 7б | `L merge 1-1`, неотслеживаемый `n.txt`, такой же в ветке | Отказ, файл цел | Отказ, файл, HEAD и `approved` прежние | норма |
| 8 | `set … blocked`, затем `set … planning` у задачи, которую начинать рано | Отказ «начинать рано» | Начата | **Д1** |
| 9 | Задачи с масками `*.txt` и `Docs`; `./a.txt` и `a.txt` | Вместе не запускать | Обе запущены | **Д2**, Д4 |
| 10 | Новая цель, от прежней осталась ветка `task/1-1` | Отказ или предупреждение | Старая работа сдана как новая | **Д3** |
| 11 | `L merge 1-1`, `docs/plan/` в `.gitignore` | Отказ до слияния или успех | «ОТКАЗ», но задача влита | Д5 |
| 12а | `L merge 1-1`, открыта другая ветка | Отказ | «в основной папке открыта не main», состояние прежнее | норма |
| 12б | `L init Ц --base нетакой` | Отказ | «Цель записана» | Д6 |
| 13а | `L copy <mktemp>/dst`, там старый `lead.py` и нет `test_lead.py` | Не перезаписать | Папка `skills/lead` пропущена целиком, код 0 | норма, З3 |
| 13б | `L copy <mktemp>/нет/x` | Отказ | «нет папки …», код 1 | норма |
| 14 | `TMPDIR=<пустая папка> python3 …/test_lead.py` | Папка пуста после теста | Осталась `tmp…`, 1,3 МБ | Д7 |
| 15 | `L merge 1-1`, git-хук `pre-merge-commit` отклоняет слияние | Названа настоящая причина | «конфликт с основной веткой», возврат воркеру | З5 |
| 16 | `L merge 1-1`, git-хук `pre-commit` отклоняет коммит | Отказ до слияния или успех | «ОТКАЗ», но задача влита | Д5 |

В случаях 4 и 13 путь назначения перед запуском сверялся с временной папкой.

## Дефекты

Каждый блок запускается после «Подготовки».

### Средние

**Д1. Через `blocked` обходится очередь.** `lead.py:272`: `ready()` проверяется только при переходе из `waiting`, а `blocked → planning` разрешён без неё (`MANUAL`, строка 28). Не действуют зависимости, занятые файлы и предел `--parallel`. Последствие: две задачи правят один файл, или задача стартует без нужного ей результата.
```bash
new; add А a.txt; add Б c.txt --after 1-1; add В a.txt
L set 1-1 planning
L set 1-2 planning; L set 1-3 planning                  # два верных отказа «начинать рано»
L set 1-2 blocked; L set 1-2 planning                   # начата, хотя 1-1 не влита
L set 1-3 blocked; L set 1-3 planning                   # начата, хотя a.txt занят задачей 1-1
```

**Д2. Пропускается пересечение маски со звёздочкой и папки.** `lead.py:125–127`: сравнивается только имя папки, а не файлы в ней. `matches()` при этом считает `Docs/a.txt` файлом обеих задач. То же с `**/x.txt` и `A`, `A/*/x.txt` и `A/B`. Обещание «при сомнении отвечает „да“» (строка 114) не выполнено. Последствие: параллельная правка одного файла; для `.uasset` одну из работ придётся переделать, git их не сольёт.
```bash
new; add А '*.txt'; add Б Docs                          # предупреждения о пересечении нет
L set 1-1 planning; L set 1-2 planning                  # начаты обе
```

**Д3. Новая цель подхватывает ветки прежней.** Номера после `init` снова идут с `1-1` (`lead.py:253–257`), а `set review` проверяет только, что ветка есть (276). По `task-work` воркер переключится на существующую ветку. `SKILL.md` велит удалять ветки влитых задач, про отменённые не говорит. Последствие: отменённая работа попадает в новую задачу; остановить её может только проверяющий.
```bash
new; add А a.txt; accept_plan 1-1; work 1-1 a.txt 'старое\n'; L set 1-1 cancelled; L finish итог
L init Вторая --conductor on; L stage Э; add Новая a.txt; accept_plan 1-1
L set 1-1 review; L diff 1-1                            # сдана, в diff «+старое», хотя работы не было
```

### Низкие

**Д4. `./` в пути не убирается.** `lead.py:101`. Пересечение `./a.txt` с `a.txt` не видно, а собственный файл задачи считается чужим.
```bash
new; add А ./a.txt; add Б a.txt; L set 1-2 planning; approved 1-1 a.txt 'x\n'
# 1-1 начата вместе с 1-2; в конце «ветка трогает файлы не из задачи: a.txt»
```

**Д5. «ОТКАЗ» после состоявшегося слияния.** `lead.py:387–391`: слияние и запись `merged` идут раньше `git add` и `git commit` журнала. Их сбой даёт код 1, хотя задача влита; журнал остаётся незакоммиченным. Так же в `finish` (406–409): «ОТКАЗ», а цель закрыта.
```bash
new; echo docs/plan/ >> .gitignore; git add .gitignore; git commit -qm i; add А a.txt; approved 1-1 a.txt 'x\n'
L merge 1-1; echo "код $?"; git log --oneline -1; L status   # ОТКАЗ, код 1, но «1-1: А» в main и «готово, влито»
new; add А a.txt; approved 1-1 a.txt 'x\n'; reject pre-commit
L merge 1-1; echo "код $?"; git log --oneline -1; L status   # то же из-за git-хука
```

**Д6. `init --base` принимает несуществующую ветку.** `lead.py:236–240`. Ошибка появится лишь на `diff` или `verdict`, когда работа уже сделана. Команды сменить основную ветку нет.
```bash
new --base нетакой; add А a.txt; accept_plan 1-1; work 1-1 a.txt 'x\n'; L set 1-1 review
L diff 1-1                                              # fatal: ambiguous argument 'нетакой...task/1-1'
```

**Д7. `test_lead.py` не убирает за собой.** `test_lead.py:14`: `mkdtemp()` без удаления, около 1,3 МБ за запуск. В этом проекте тест стоит в `--check`, значит папка остаётся и после каждой `merge`.
```bash
X=$(mktemp -d); TMPDIR=$X python3 "$SRC/.claude/skills/lead/test_lead.py" | tail -1; ls "$X"   # «всё прошло» и папка tmp…
```

**Д8. Traceback вместо понятного отказа.** `lead.py:415–423`: хук ловит `Stop` и `ValueError`, но не `AttributeError` и `KeyError`. Обёртка скрывает код, поэтому лид просто сможет остановиться. Битый `plan.json` роняет и обычные команды (`lead.py:61`).
```bash
new; add А a.txt; echo '[]' | L hook; echo "код $?"     # AttributeError, код 1
echo '{"stages":[]}' > docs/plan/plan.json; echo '{}' | L hook; echo "код $?"   # KeyError, код 1
echo '{' > docs/plan/plan.json; L status; echo "код $?" # JSONDecodeError, код 1
```

## Замечания (возможно, так задумано)
- **З1.** При битом плане хук молчит: дирижирование прекращается без сообщения. Проект хук ищет по cwd (`lead.py:48`), а не по `CLAUDE_PROJECT_DIR`: если cwd в другом репозитории, он тоже молчит.
- **З2.** `stop_hook_active` не читается (`lead.py:413–429`): пока дела не меняются, хук блокирует каждый раз. Есть ли предел у самого Claude Code, не проверялось.
- **З3.** `copy` не сообщает, каких настроек не хватает в чужом `settings.json` (`permissions.allow`, `worktree.baseRef`), и не говорит, что пропущенная папка старая или неполная (`lead.py:442–444`).
- **З4.** `--sha HEAD` из копии воркера означает HEAD основной папки (`lead.py:298`). Полный номер коммита работает.
- **З5.** Любой сбой пробного слияния называется конфликтом (`lead.py:376`), и задача уходит воркеру, который исправить его не может. Настоящая причина видна только во второй строке, в `note` она не попадает.

## Не проверено
- Хук в живой сессии: в случаях 1–3 ввод подавался вручную. Отдельно лид проверил вживую: все задачи влиты, цель не закрыта, агентов в фоне нет, лид остановился, и хук вернул его к работе с текстом «все задачи закрыты: проверь цель целиком…». Фоновая shell-команда при этом хуку не помешала. Пока работали агенты, хук молчал. Другие живые условия не проверялись.
- Windows, Git LFS, настоящие бинарные ассеты.
