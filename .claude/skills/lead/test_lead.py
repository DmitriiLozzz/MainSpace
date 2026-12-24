#!/usr/bin/env python3
"""Проверка lead.py на настоящем git во временной папке: python3 .claude/skills/lead/test_lead.py"""
import json
import shutil
import subprocess
import sys
import os
import tempfile
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import lead  # noqa: E402

R = Path(tempfile.mkdtemp()) / "проект"
SCRIPT = lead.__file__
os.environ["HOME"] = os.environ["USERPROFILE"] = str(R.parent)  # бэкапы — во временную папку
bad = 0


def ok(name, cond, info=""):
    global bad
    bad += not cond
    print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"  → {str(info)[-600:]}"))


def g(*a):
    r = subprocess.run(["git", *a], cwd=R, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def L(*a, stdin=None):
    r = subprocess.run([sys.executable, str(SCRIPT), *a], cwd=R, input=stdin, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def yes(name, *a):
    c, out = L(*a)
    ok(name, c == 0, out)
    return out


def no(name, word, *a):
    c, out = L(*a)
    ok(name, c != 0 and word in out and "Traceback" not in out, out)


def work(tid, files, base="main"):
    """Что делает воркер: коммит в своей ветке."""
    if subprocess.run(["git", "rev-parse", "-q", "--verify", "task/" + tid], cwd=R, capture_output=True).returncode:
        g("branch", "task/" + tid, base)
    d = R.parent / ("w" + tid)
    g("worktree", "add", str(d), "task/" + tid)
    for f, text in files.items():
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_text(text, "utf-8")
    subprocess.run(["git", "add", "-A"], cwd=d, check=True)
    subprocess.run(["git", "commit", "-qm", "работа " + tid], cwd=d, check=True)
    g("worktree", "remove", str(d))
    return g("rev-parse", "task/" + tid)


def to_review(tid, files):
    L("set", tid, "planning"), L("set", tid, "plan_review"), L("verdict", tid, "plan", "pass")
    sha = work(tid, files)
    yes(f"{tid} сдана", "set", tid, "review")
    return sha


R.mkdir()
g("init", "-qb", "main")
g("config", "user.name", "t")
g("config", "user.email", "t@localhost")
(R / "a.txt").write_text("1\n2\n3\n", "utf-8")
(R / "check.py").write_text("import pathlib,sys; sys.exit(any('СЛОМАНО' in p.read_text('utf-8') for p in pathlib.Path('.').rglob('*.txt')))", "utf-8")
g("add", "-A")
g("commit", "-qm", "начало")

no("без плана отказ", "плана нет", "status")
yes("цель", "init", "Игра", "--conductor", "on", "--parallel", "2", "--check", f'"{sys.executable}" check.py')
no("вторая цель запрещена", "незаконченная", "init", "Ещё")
yes("этап", "stage", "Механика")
ok("сначала технический отдел", "start tech" in L("status")[1], L("status")[1])
yes("без технического отдела", "tech", "skip")
ok("просит расписать этап", "расписать этап 1 «Механика»" in L("status")[1], L("status")[1])
yes("пауза", "pause", "Пока другие ассеты делать не надо")
out = L("status")[1]
ok("на паузе не торопит", "расписать этап" not in out and "ПАУЗА: Пока другие" in out and "Ждём пользователя" in out, out)
ok("хук уважает паузу", L("hook", stdin="{}")[1] == "", L("hook", stdin="{}")[1])
no("пауза без слов", "словами пользователя", "pause", " ")
yes("пауза снята", "resume")
T = lambda title, files, *more: ("task", "1", title, "--goal", "готово", "--area", "Код", "--level", "normal", "--done", "работает", "--files", *files, *more)
yes("1-1", *T("Урон", ["a.txt", "Код/Урон/**"]))
out = yes("1-2 с общим файлом", *T("Щит", ["a.txt"]))
ok("предупредил о пересечении", "пересекаются с 1-1" in out, out)
yes("1-3", *T("Звук", ["Звук/**"]))
yes("1-4 после 1-1", *T("Баланс", ["Баланс/*.txt"], "--after", "1-1"))
no("нет такой зависимости", "нет задачи 9-9", *T("X", ["x"], "--after", "9-9"))

out = yes("статус", "status")
ok("к запуску 1-1 и 1-3, но не 1-2 и не 1-4", "1-1: запустить" in out and "1-3: запустить" in out and "1-2: запустить" not in out and "1-4: запустить" not in out, out)
no("зависимая рано", "начинать рано", "set", "1-4", "planning")
yes("1-1 начата", "set", "1-1", "planning")
no("занятые файлы", "начинать рано", "set", "1-2", "planning")
no("нельзя перескочить план", "нельзя перейти", "set", "1-1", "work")
no("нельзя принять командой set", "нельзя перейти", "set", "1-1", "approved")
yes("план сдан", "set", "1-1", "plan_review")
yes("режим выключен", "mode", "off")
ok("что спросить о плане", "verdict 1-1 plan pass --by user" in yes("проверка плана", "check", "1-1"))
no("без дирижирования план решает пользователь", "проверяет сам пользователь", "verdict", "1-1", "plan", "pass")
yes("пользователь согласен", "verdict", "1-1", "plan", "pass", "--by", "user")
yes("режим включён", "mode", "on")
no("сдавать нечего", "нет ветки", "set", "1-1", "review")

sha = work("1-1", {"a.txt": "1\nурон\n3\n", "Код/Урон/урон.txt": "ок", "docs/plan/1-1.md": "план"})
yes("сдана", "set", "1-1", "review")
out = yes("diff", "diff", "1-1")
ok("diff точный", sha in out and "+урон" in out and "ВНЕ ЗАДАЧИ" not in out, out)
no("слить непроверенное нельзя", "только принятое", "merge", "1-1")
no("принять без коммита нельзя", "нужна новая проверка", "verdict", "1-1", "result", "pass")
yes("принята", "verdict", "1-1", "result", "pass", "--sha", sha)
sha = work("1-1", {"Код/Урон/ещё.txt": "после проверки"})
no("правка после проверки", "изменилась после проверки", "merge", "1-1")
yes("принята снова", "verdict", "1-1", "result", "pass", "--sha", sha)

# 1-3 сделана раньше и конфликтует с тем, что пользователь сам записал в основную ветку
sha3 = to_review("1-3", {"Звук/звук.txt": "СЛОМАНО"})
yes("1-1 влита", "merge", "1-1")
ok("в основной ветке", (R / "a.txt").read_text("utf-8") == "1\nурон\n3\n")
yes("1-3 принята", "verdict", "1-3", "result", "pass", "--sha", sha3)
before = g("rev-parse", "main")
no("проверка после слияния не прошла", "не проходит", "merge", "1-3")
ok("основная ветка не тронута", g("rev-parse", "main") == before and not (R / "Звук").exists())
ok("лишних копий нет", len(g("worktree", "list").splitlines()) == 1, g("worktree", "list"))

(R / "a.txt").write_text("своё незаписанное\n", "utf-8")
sha3 = work("1-3", {"Звук/звук.txt": "хорошо", "чужой.txt": "лишний"})
L("set", "1-3", "review")
no("чужой файл не проходит", "не из задачи", "verdict", "1-3", "result", "pass", "--sha", sha3)
no("занятый файл не добавить", "", "files", "9-9", "a.txt")
yes("файл добавлен задаче", "files", "1-3", "чужой.txt")
yes("1-3 принята", "verdict", "1-3", "result", "pass", "--sha", sha3)
yes("1-3 влита рядом с незаписанной правкой", "merge", "1-3")
ok("правка пользователя цела", (R / "a.txt").read_text("utf-8") == "своё незаписанное\n")
g("checkout", "a.txt")

sha2 = to_review("1-2", {"a.txt": "1\nщит\n3\n"})
(R / "a.txt").write_text("1\nпользователь\n3\n", "utf-8")
g("commit", "-qam", "пользователь")
yes("1-2 принята", "verdict", "1-2", "result", "pass", "--sha", sha2)
no("конфликт", "конфликт", "merge", "1-2")
ok("основная чистая после конфликта", not g("status", "--porcelain", "--untracked-files=no").replace("M docs/plan/plan.json", "").strip(), g("status", "--porcelain"))

for i in range(3):
    L("set", "1-2", "review")
    L("verdict", "1-2", "result", "fail", "--note", "плохо")
out = yes("статус", "status")
ok("после трёх возвратов зовёт пользователя", "Ждём пользователя:\n- 1-2: плохо" in out, out)

hook = lambda **d: L("hook", stdin=json.dumps(d))[1]
ok("хук держит лида", '"block"' in hook(background_tasks=[]) and "1-4: запустить" in hook(), hook())
ok("хук молчит, пока воркер работает", hook(background_tasks=[{"type": "subagent", "status": "running"}]) == "")
yes("выключен", "mode", "off")
ok("без дирижирования хук молчит", hook() == "")
yes("включён", "mode", "on")
no("рано закрывать", "не всё закрыто", "finish", "итог")
yes("1-2 отменена", "set", "1-2", "cancelled")
yes("1-4 отменена", "set", "1-4", "cancelled")
no("без главного проверяющего не закрыть", "главный проверяющий", "finish", "итог")
no("отказ без причины", "--note", "verdict", "goal", "result", "fail")
yes("цель не достигнута", "verdict", "goal", "result", "fail", "--note", "нет баланса")
ok("новый цикл", "начни цикл 2" in hook() and "сверь список" in hook() and "нет баланса" in hook(), hook())
yes("лид возразил", "recheck", "баланс есть")
ok("снова приёмка", "главному проверяющему" in hook(), hook())
yes("снова не достигнута", "verdict", "goal", "result", "fail", "--note", "нет баланса")
yes("задача нового цикла", *T("Итоги", ["Итоги/**"]))
ok("замечания цели в задании", "нет баланса" in L("brief", "1-5")[1], L("brief", "1-5")[1])
no("цель рано", "закрыты все задачи", "verdict", "goal", "result", "pass")
sha5 = to_review("1-5", {"Итоги/итог.txt": "ок"})
no("с дирижёром пользователя не спрашивают", "дирижирование включено", "check", "1-5")
out = yes("теперь проверяю сам", "mode", "off")
ok("результат проверит ИИ подешевле", "sonnet" in out and "модель sonnet" in L("status")[1], out)
no("проверка ИИ, не ваша", "lead.py verify", "check", "1-5")
ok("забрал проверку себе", "сам пользователь" in (out := yes("проверю сам", "verify", "1-5", "--ai", "no", "--by", "user")) and "спроси" in out, out)
ok("ждём пользователя, а не ИИ", "1-5: проверить результат" in L("status")[1] and "task-reviewer" not in L("status")[1], L("status")[1])
no("ИИ результат не примет", "проверяет сам пользователь", "verdict", "1-5", "result", "pass", "--sha", sha5)
for _ in range(3):
    yes("вернул", "verdict", "1-5", "result", "fail", "--by", "user", "--note", "криво")
    out = yes("снова сдана", "set", "1-5", "review")
ok("сразу печатает, что спросить", sha5 in out and "спроси" in out, out)
no("без слов пользователя", "его слова", "verdict", "1-5", "result", "pass", "--by", "user")
yes("1-5 принята мной", "verdict", "1-5", "result", "pass", "--by", "user", "--note", "принимаю")
yes("1-5 влита", "merge", "1-5")
ok("цель проверяет пользователь", "проверить цель целиком" in L("status")[1] and "главному" not in L("status")[1], L("status")[1])
ok("что спросить о цели", "принимаю" in yes("проверка цели", "check", "goal"))
no("ИИ цель не примет", "проверяет сам пользователь", "verdict", "goal", "result", "pass", "--sha", g("rev-parse", "main"))
yes("дирижёр вернулся", "mode", "on")
no("цель с чужим коммитом", "нужна новая проверка", "verdict", "goal", "result", "pass", "--sha", g("rev-list", "--max-parents=0", "main"))
no("цель без коммита", "нужна новая проверка", "verdict", "goal", "result", "pass")
yes("цель принята", "verdict", "goal", "result", "pass", "--sha", g("rev-parse", "main"))
(R / "a.txt").write_text("позже\n", "utf-8")
g("commit", "-qam", "позже")
no("правка после приёмки", "нужна новая", "finish", "итог")
yes("цель принята снова", "verdict", "goal", "result", "pass", "--sha", g("rev-parse", "main"))
out = yes("цель закрыта", "finish", "итог")
z = zipfile.ZipFile(out.split("Бэкап: ")[1].split(" (")[0])
ok("в бэкапе решение", "Итоги/итог.txt" in z.namelist() and z.read("a.txt").decode() == "позже\n" and "check.py" not in z.namelist(), z.namelist())
ok("хук молчит в конце", hook() == "")
yes("новая цель, прежняя в архиве", "init", "Вторая")
ok("архив", (R / "docs/plan/archive-1.json").exists())

# Воркеры в отдельных сессиях: работа приходит только через GitHub
hub, far = R.parent / "hub" / "игра.git", R.parent / "сессия"
hub.parent.mkdir()
subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(hub)], check=True)
g("remote", "add", "origin", str(hub))
shutil.copytree(Path(lead.__file__).parents[1] / "task-work", R / ".claude/skills/task-work")
(R / ".claude/agents").mkdir(parents=True)
shutil.copy(Path(lead.__file__).parents[2] / "agents/task-reviewer.md", R / ".claude/agents")
no("смена без номера лида", "добавь --lead", "workers", "sessions")
no("номер лида проверяется", "добавь --lead", "workers", "sessions", "--lead", "x; rm")
yes("отдельные сессии", "workers", "sessions", "--lead", "session_Lead")
yes("чат назван", "title", "Вторая", "--now", "Чат")
yes("дирижёр", "mode", "on")
yes("этап сессий", "stage", "Сессии")
yes("задача сессии", *T("Дождь", ["Дождь/**"]))
g("add", "-A"), g("commit", "-qm", "план")
no("раньше технического отдела нельзя", "технический отдел", "set", "1-1", "planning")
g("push", "-q", "origin", "main")
new = json.loads(yes("поля технического отдела", "launch", "tech", "worker"))
tb = new["outcome_branch"]
ok("технику дана цель и правила", "Вторая" in new["prompt"] and "НУЖЕН ПОЛЬЗОВАТЕЛЬ" in new["prompt"] and new["model"] == "sonnet", new)
yes("техник записан", "session", "tech", "worker", "session_T")
ok("хук ждёт техника", hook() == "", hook())
out = yes("технику нужен пользователь", "need", "tech")
ok("стандартная строка", "**Нужно от вас:** воркер технического отдела написал сообщение" in out and "code/session_T" in out and len(out.splitlines()) == 2, out)
ok("ждём пользователя", "технический отдел ждёт" in L("status")[1], L("status")[1])
yes("ответил", "need", "tech", "--done")


def tech_work(files):
    d = R.parent / "техник"
    if not d.exists():
        subprocess.run(["git", "clone", "-q", str(hub), str(d)], check=True)
        for k in ("name", "email"):
            subprocess.run(["git", "config", "user." + k, "t@localhost"], cwd=d, check=True)
        subprocess.run(["git", "switch", "-qc", tb], cwd=d, check=True)
    for f, text in files.items():
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_text(text, "utf-8")
    for c in (["add", "-A"], ["commit", "-qm", "подготовка"], ["push", "-q", "origin", tb]):
        subprocess.run(["git", *c], cwd=d, check=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=d, capture_output=True, text=True).stdout.strip()


sha = tech_work({"docs/plan/tech.md": "# Техника\n\n## Кратко для лида\nBlender есть\n\n## Подробно\nдлинно\n", "чужое.txt": "x"})
no("техник трогает лишнее", "лишние файлы", "tech", "ready", "--sha", sha)
(R.parent / "техник/чужое.txt").unlink()
sha = tech_work({"docs/plan/tech.md": "# Техника\n\n## Кратко для лида\nBlender есть\n\n## Подробно\nочень длинно\n"})
no("коммит не тот", "уточни номер", "tech", "ready", "--sha", "HEAD")
out = yes("подготовка влита", "tech", "ready", "--sha", sha)
ok("лиду только краткое", "Blender есть" in out and "длинно" not in out, out)
ok("просит отправить основную", "отправить основную ветку" in L("status")[1], L("status")[1])
yes("начата", "set", "1-1", "planning")
no("старое основное не годится", "на GitHub не та", "launch", "1-1", "worker")
g("push", "-q", "origin", "main")
no("проверяющему рано", "запускать рано", "launch", "1-1", "reviewer")
new = json.loads(yes("поля воркера", "launch", "1-1", "worker"))
br = new["outcome_branch"]
ok("модель по уровню", new["model"] == "sonnet", new)
ok("поля полные", new["title"] == "Код · Воркер · Дождь" and new["source_revision"] == "main" and br.startswith("task/") and br != "task/1-1"
   and "session_Lead" in new["prompt"] and br in new["prompt"] and new["source_url"].endswith("/игра"), new)
ok("воркер знает техника", "session_T" in new["prompt"] and "docs/plan/tech.md" in new["prompt"], new)
ok("хук торопит, пока сессии нет", "1-1" in hook(), hook())
no("чужой номер сессии", "session_…", "session", "1-1", "worker", "abc")
yes("сессия записана", "session", "1-1", "worker", "session_W")
ok("хук ждёт сессию", hook() == "", hook())
out = yes("отчёт у воркера", "report")
yes("воркеру нужен пользователь", "need", "1-1")
ok("ждём ответа в чате воркера", "1-1: ответить в чате" in L("status")[1], L("status")[1])
yes("воркер продолжил", "need", "1-1", "--done")
ok("ссылка на воркера и просьба", "claude.ai/code/session_W" in out and '"session_id": "session_W"' in out, out)
yes("план готов", "set", "1-1", "plan_review")
no("воркер ничего не отправил", "ничего не отправил", "launch", "1-1", "reviewer")


def far_work(name, body):
    if not far.exists():
        subprocess.run(["git", "clone", "-q", str(hub), str(far)], check=True)
        for k in ("name", "email"):
            subprocess.run(["git", "config", "user." + k, "t@localhost"], cwd=far, check=True)
        subprocess.run(["git", "switch", "-qc", br], cwd=far, check=True)
    (far / name).parent.mkdir(parents=True, exist_ok=True)
    (far / name).write_text(body, "utf-8")
    for c in (["add", "-A"], ["commit", "-qm", "работа"], ["push", "-q", "origin", br]):
        subprocess.run(["git", *c], cwd=far, check=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=far, capture_output=True, text=True).stdout.strip()


sha = far_work("docs/plan/1-1.md", "план дождя")
new = json.loads(yes("поля проверяющего", "launch", "1-1", "reviewer"))
ok("проверяющему дан коммит, ветка не дана", sha in new["prompt"] and "outcome_branch" not in new and "«План»" in new["prompt"], new)
yes("проверяющий записан", "session", "1-1", "reviewer", "session_R")
ok("хук ждёт проверяющего", hook() == "", hook())
out = L("report", "1-1")[1]
ok("на проверке отвечает проверяющий", "code/session_R" in out and "session_W" not in out, out)
yes("план принят", "verdict", "1-1", "plan", "pass")
ok("проверяющий снят после вердикта", not json.loads((R / "docs/plan/plan.json").read_text("utf-8"))["stages"][0]["tasks"][0]["reviewers"])
ok("но его пора скрыть", "сессий: 1 (lead.py archive)" in L("status")[1], L("status")[1])
ok("пропавшую сессию продолжает новая", json.loads(L("launch", "1-1", "worker")[1])["source_revision"] == br)
no("сменить вид на ходу нельзя", "сначала закончи", "workers", "agents")
sha = far_work("Дождь/дождь.txt", "капли")
yes("без дирижёра", "mode", "off")
yes("проверю сам", "verify", "1-1", "--ai", "no", "--by", "user")
out = yes("результат сдан", "set", "1-1", "review")
ok("ссылка на воркера и просьба показать", "**Нужно от вас:** проверьте результат" in out and "code/session_W" in out and '"session_id": "session_W"' in out and sha in out, out)
no("проверяющего не запустить", "проверяющих не запускай", "launch", "1-1", "reviewer")
no("и не записать", "проверяющих не запускай", "session", "1-1", "reviewer", "session_Judge")
no("и для цели", "проверяющих не запускай", "launch", "goal", "reviewer")
yes("снова дирижёр", "mode", "on")
no("выбор пользователя пережил смену режима", "проверяющих не запускай", "launch", "1-1", "reviewer")
yes("вернул проверку ИИ", "verify", "1-1", "--ai", "yes", "--by", "user")
ok("проверяет сильная модель", json.loads(L("launch", "1-1", "reviewer", "--focus", "код")[1])["model"] == "opus")
yes("проверяющий результата", "session", "1-1", "reviewer", "session_Judge")
yes("второй проверяющий", "session", "1-1", "reviewer", "session_Second")
out = L("report")[1]
ok("ссылки на всех проверяющих", all(f"code/{x}" in out and f'"session_id": "{x}"' in out for x in ("session_Judge", "session_Second")), out)
ok("diff с GitHub", "+капли" in L("diff", "1-1")[1], L("diff", "1-1")[1])
no("вердикт без имени", "чей это вердикт", "verdict", "1-1", "result", "pass", "--sha", sha)
no("вердикт от чужого", "чей это вердикт", "verdict", "1-1", "result", "pass", "--sha", sha, "--from", "session_X")
ok("одного мало", "ждём ещё: session_Second" in yes("первый принял", "verdict", "1-1", "result", "pass", "--sha", sha, "--from", "session_Judge"))
no("рано вливать", "только принятое", "merge", "1-1")
yes("результат принят", "verdict", "1-1", "result", "pass", "--sha", sha, "--from", "session_Second")
far_work("Дождь/ещё.txt", "позже")
no("отправленное после проверки", "изменилась после проверки", "merge", "1-1")
sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=far, capture_output=True, text=True).stdout.strip()
yes("принят снова", "verdict", "1-1", "result", "pass", "--sha", sha)
yes("влита с GitHub", "merge", "1-1")
out = yes("архив", "archive")
ok("скрыты закончившие, не технический отдел", all(x in out for x in ("session_R", "session_Judge", "session_Second", "session_W")) and "session_T" not in out, out)
ok("второй раз некого", "Убирать некого" in L("archive")[1])
out = L("report", "1-1")[1]
ok("для отчёта вернуть из архива", "unarchive_session: session_Judge, session_Second" in out, out)
ok("открытое пользователем не прячем", "Убирать некого" in L("archive")[1])
ok("готовую показывает принявший", "выполнена и принята" in out and "code/session_Judge" in out, out)
ok("файл на месте", (R / "Дождь/ещё.txt").exists())
yes("вторая задача направления", *T("Снег", ["Снег/**"]))
g("push", "-q", "origin", "main")
ok("предлагает свободного воркера", "start 1-2 --to 1-1" in L("status")[1], L("status")[1])
yes("сложная", "level", "1-2", "hard")
ok("слабому сложную не предлагает", "--to 1-1" not in L("status")[1], L("status")[1])
yes("обычная", "level", "1-2", "normal")
yes("вторая начата", "set", "1-2", "planning")
out = yes("тому же воркеру", "launch", "1-2", "worker", "--to", "1-1")
ok("сообщение, а не новая сессия", '"session_id": "session_W"' in out and "source_url" not in out and "Снег" in out, out)
yes("третья", *T("Град", ["Град/**"]))
yes("третья начата", "set", "1-3", "planning")
no("занятому не отдать", "воркер занят", "launch", "1-3", "worker", "--to", "1-1")
yes("третья отменена", "set", "1-3", "cancelled")
subprocess.run(["git", "pull", "-q", "--no-rebase", "--no-edit", "origin", "main"], cwd=far, check=True)
yes("план снега", "set", "1-2", "plan_review")
yes("план снега принят", "verdict", "1-2", "plan", "pass")
sha = far_work("Снег/снег.txt", "хлопья")
yes("снег сдан", "set", "1-2", "review")
out = L("diff", "1-2")[1]
ok("в diff только новая работа", "+хлопья" in out and "капли" not in out, out)
yes("снег принят", "verdict", "1-2", "result", "pass", "--sha", sha)
yes("снег влит", "merge", "1-2")
out = L("report", "--stage", "1")[1]
ok("этап показывает все задачи", "1-1 «Дождь»" in out and "1-2 «Снег»" in out and "Град" not in out, out)
ok("свободный воркер уходит в архив", "session_W" in yes("архив воркера", "archive"))
no("чужую не трогаем", "нет среди запущенных", "archive", "--keep", "session_Foreign")
no("чужую не откладываем", "нет среди запущенных", "archive", "--later", "session_Foreign")
yes("ещё дописывает", "archive", "--later", "session_W")
ok("сразу не напоминает", "убрать в архив" not in L("status")[1] and "Убирать некого" in L("archive")[1], L("status")[1])
q = json.loads((R / "docs/plan/plan.json").read_text("utf-8"))
q["later"]["session_W"] -= 1000
(R / "docs/plan/plan.json").write_text(json.dumps(q, ensure_ascii=False, indent=2) + "\n", "utf-8")
ok("потом напоминает и убирает", "убрать в архив" in L("status")[1] and "session_W" in yes("архив после ожидания", "archive"), L("status")[1])
out = yes("показать готовое", "show", "1-2", "видео снега")
ok("просит воркера, а не лида", '"session_id": "session_W"' in out and "видео снега" in out and "[открыть чат](https://claude.ai/code/session_W)" in out, out)
ok("скрытого сначала вернуть", "unarchive_session: session_W" in out, out)
no("показать некому", "отдельного чата", "show", "1-3", "видео")
plan_file = R / "docs/plan/plan.json"
q = json.loads(plan_file.read_text("utf-8"))
q["kept"], q["archived"] = [x for x in q["kept"] if x != "session_W"], [*q["archived"], "session_W"]
plan_file.write_text(json.dumps(q, ensure_ascii=False, indent=2) + "\n", "utf-8")
yes("задача для скрытого", *T("Туман", ["Туман/**"]))
yes("туман начат", "set", "1-4", "planning")
g("push", "-q", "origin", "main")
out = yes("скрытому воркеру", "launch", "1-4", "worker", "--to", "1-2")
ok("сначала вернуть воркера", "unarchive_session: session_W" in out, out)
ok("занятого не прячем", "Убирать некого" in L("archive")[1])
yes("туман отменён", "set", "1-4", "cancelled")
ok("отменённая освобождает", "session_W" in yes("архив снова", "archive"))
g("commit", "-qam", "план")
ok("просит отправить слитое", "git push -u origin main" in hook(), hook())
g("push", "-q", "origin", "main")
new = json.loads(yes("поля главного проверяющего", "launch", "goal", "reviewer"))
ok("главному дана цель и коммит", "Вторая" in new["prompt"] and g("rev-parse", "main") in new["prompt"] and "outcome_branch" not in new, new)
yes("главный записан", "session", "goal", "reviewer", "session_G")
ok("хук ждёт главного", hook() == "", hook())
ok("про цель отвечает главный", "code/session_G" in L("report")[1], L("report")[1])
ok("отправлено", "отправить основную" not in L("status")[1], L("status")[1])

# Советчик: сначала обсуждение цели, потом технический отдел
main_repo, R = R, R.parent / "советы"
R.mkdir()
hub2 = R.parent / "hub" / "совет.git"
subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(hub2)], check=True)
g("init", "-qb", "main"), g("config", "user.name", "т"), g("config", "user.email", "t@t"), g("remote", "add", "origin", str(hub2))
for x in ("skills/advise", "skills/task-work"):
    shutil.copytree(Path(lead.__file__).parents[2] / x, R / ".claude" / x)
shutil.copytree(Path(lead.__file__).parents[2] / "agents", R / ".claude/agents")
no("советчику нужен чат", "отдельный чат", "init", "Сайт обо всём", "--advisor", "on")
yes("цель с советчиком", "init", "Сайт обо всём", "--conductor", "on", "--workers", "sessions", "--lead", "session_Lead")
yes("чат обсуждения назван", "title", "Сайт", "--now", "Чат")
g("add", "-A"), g("commit", "-qm", "план"), g("push", "-qu", "origin", "main")
ok("первым советчик", "start advisor" in L("status")[1] and "launch tech" not in L("status")[1], L("status")[1])
no("техник ждёт советчика", "советчик передал", "launch", "tech", "worker")
new = json.loads(yes("поля советчика", "launch", "advisor", "worker"))
ok("советчику даны цель, лид и сильная модель", "Сайт обо всём" in new["prompt"] and "session_Lead" in new["prompt"] and new["model"] == "opus" and "Первый разговор" in new["prompt"], new)
out = yes("советчик записан", "session", "advisor", "worker", "session_A1")
ok("ссылка на советчика", "**Нужно от вас:** обсудите цель" in out and "code/session_A1" in out, out)
ok("хук ждёт обсуждения", hook() == "", hook())
out = yes("отчёт во время обсуждения", "report")
ok("советчика не дёргаем", "code/session_A1" in out and "send_message" not in out, out)
yes("задача заранее", "stage", "Основа"), yes("задача", *T("Дождь", ["Дождь/**"]))
no("до обсуждения не начинаем", "обсуждает советчик", "set", "1-1", "planning")


def advise(files, br):
    d = R.parent / "совет-копия"
    shutil.rmtree(d, ignore_errors=True)
    subprocess.run(["git", "clone", "-q", str(hub2), str(d)], check=True)
    run = lambda *a: subprocess.run(["git", "-c", "user.name=с", "-c", "user.email=s@s", *a], cwd=d, check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "switch", "-q", br], cwd=d, capture_output=True).returncode and run("switch", "-qc", br)
    for f, text in files.items():
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_text(text, "utf-8")
    run("add", "-A"), run("commit", "-qm", "задача"), run("push", "-q", "origin", br)
    return run("rev-parse", "HEAD")


BRIEF = "## Цель\nСправочник по садовым\nрастениям\n\n## Кратко для лида\nТолько растения\n\n## Готово, когда\n- 50 статей\n\n## Решения\nдлинно\n"
ab = new["outcome_branch"]
no("неполная задача", "нет разделов: Кратко для лида", "advisor", "ready", "--sha", advise({lead.BRIEF: "## Цель\nСад\n\n## Готово, когда\n- да\n"}, ab))
no("слишком длинная", "длиннее", "advisor", "ready", "--sha", advise({lead.BRIEF: BRIEF + "строка\n" * 200}, ab))
sha = advise({lead.BRIEF: BRIEF}, ab)
no("не тот коммит", "уточни номер", "advisor", "ready", "--sha", "HEAD")
out = yes("задача принята", "advisor", "ready", "--sha", sha)
ok("лиду только выжимка", "Только растения" in out and "длинно" not in out, out)
p = json.loads((R / "docs/plan/plan.json").read_text("utf-8"))
ok("цель уточнена, слова сохранены", p["goal"] == "Справочник по садовым растениям" and p["asked"] == "Сайт обо всём", p)
g("commit", "-qam", "план"), g("push", "-q", "origin", "main")
ok("теперь технический отдел", "start tech" in L("status")[1], L("status")[1])
ok("техник читает задачу", lead.BRIEF in json.loads(yes("техник после советчика", "launch", "tech", "worker"))["prompt"])
yes("дальше без техника", "tech", "skip"), yes("дождь начат", "set", "1-1", "planning")
g("commit", "-qam", "план"), g("push", "-q", "origin", "main")
ask = json.loads(yes("воркер после советчика", "launch", "1-1", "worker"))["prompt"]
ok("воркер спрашивает советчика", "спроси советчика" in ask and "session_A1" in ask and lead.BRIEF in ask and "ВОПРОС О ЦЕЛИ" not in ask, ask)
out = yes("обсудить новую задачу", "need", "advisor")
ok("строка со ссылкой", "**Нужно от вас:** советчик написал" in out and "session_A1" in out, out)
p = json.loads((R / "docs/plan/plan.json").read_text("utf-8"))
p["title"] = {"name": "", "goal": ""}
(R / "docs/plan/plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf-8")
ok("просит назвать чат", "назвать этот чат" in L("status")[1], L("status")[1])
no("длинное название", "до 60", "title", "я" * 61, "--now", "x")
out = yes("назван", "title", "Садовые растения", "--now", "Сайт")
ok("что вызвать", "set_session_title" in out and '"title": "Садовые растения"' in out and p["lead"] in out, out)
ok("второй раз не просит", "назвать этот чат" not in L("status")[1])
p = json.loads((R / "docs/plan/plan.json").read_text("utf-8"))
p["goal"] = "Справочник по садовым растениям и деревьям"
(R / "docs/plan/plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf-8")
ok("цель изменилась — просит снова", "назвать этот чат" in L("status")[1])
ok("имя пользователя не трогаем", "set_session_title" not in yes("назван вручную", "title", "Сад и деревья", "--now", "Мой сад") and "назвать этот чат" not in L("status")[1])
g("commit", "-qam", "план"), g("push", "-q", "origin", "main")
out = yes("задача обновлена", "advisor", "ready", "--sha", advise({lead.BRIEF: BRIEF.replace("50 статей", "80 статей")}, ab))
ok("видно только изменение", "+- 80 статей" in out and "-- 50 статей" in out and "длинно" not in out, out)
ok("ответ получен", "советчик ждёт" not in L("status")[1], L("status")[1])
ok("советчик не в архиве", "session_A1" not in L("archive")[1])
no("лишние файлы советчика", "лишние файлы", "advisor", "ready", "--sha", advise({"код.txt": "x"}, ab))
yes("смена советчика", "advisor", "renew")
g("commit", "-qam", "план"), g("push", "-q", "origin", "main")
new = json.loads(yes("новый советчик", "launch", "advisor", "worker"))
ok("продолжает по файлу", new["source_revision"] == ab and "сменяешь прежнего" in new["prompt"] and "Сайт обо всём" in new["prompt"], new)
out = yes("новый записан", "session", "advisor", "worker", "session_A2")
ok("прежний даёт ссылку", '"session_id": "session_A1"' in out and "code/session_A2" in out and "Нужно от вас" not in out, out)
ok("прежний в архив, новый нет", "session_A1" in (out := L("archive")[1]) and "session_A2" not in out, out)
no("второй советчик", "уже есть", "advisor", "add")
yes("убрать советчика", "advisor", "skip")
ok("убранный в архив", "session_A2" in L("archive")[1])
yes("добавить на ходу", "advisor", "add")
ok("работа не ждёт", "1-1: воркер готовит план" in L("status")[1] and "start advisor" in L("status")[1], L("status")[1])
# Смена лида: цель и исполнители переходят в новый чат
p = json.loads((R / "docs/plan/plan.json").read_text("utf-8"))
p["advisor"].update(state="ready", session="session_A2", need=False)
p["archived"] = [x for x in p["archived"] if x != "session_A2"]
(R / "docs/plan/plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf-8")
yes("воркер дождя", "session", "1-1", "worker", "session_W1")
no("без записки", "--note", "handover")
no("сначала передача", "lead.py handover", "launch", "lead", "worker")
yes("передача", "handover", "--note", "Пользователь любит синий")
no("передача не отправлена", "git push", "launch", "lead", "worker")
g("push", "-q", "origin", "main")
new = json.loads(yes("поля нового лида", "launch", "lead", "worker"))
ok("новый лид в той же ветке", new["source_revision"] == new["outcome_branch"] == "main" and "takeover" in new["prompt"] and new["title"] == "Садовые растения (лид 2)" and "model" not in new, new)
no("прежний больше не ведёт", "больше не ведёт", "stage", "Ещё")
fresh = R.parent / "новый-лид"
subprocess.run(["git", "clone", "-q", str(hub2), str(fresh)], check=True)
out = yes("новый записан у прежнего", "session", "lead", "worker", "session_L2")
ok("исполнителям сообщит прежний", all(f'"session_id": "{x}"' in out for x in ("session_A2", "session_W1")) and "session_A1" not in out and "code/session_L2" in out, out)
ok("прежний молчит", hook() == "", hook())
no("второго не запустить", "уже запущен", "launch", "lead", "worker")
no("не отменить", "уже ведёт", "handover", "--cancel")
old_copy, R = R, fresh
g("config", "user.name", "т"), g("config", "user.email", "t@t")
g("checkout", "-q", "--detach"), g("branch", "-qD", "main")  # так открывается облачная сессия
out = yes("новый принял", "takeover", "--lead", "session_L2")
p = json.loads((R / "docs/plan/plan.json").read_text("utf-8"))
ok("новый видит записку и дела", "любит синий" in out and "session_W1" in out and "send_message" not in out, out)
ok("ветка открыта", g("branch", "--show-current") == "main")
ok("лид записан", p["lead"] == "session_L2" and p["leads"] == ["session_Lead"] and "handover" not in p and p["title"]["name"] == "Садовые растения (лид 2)", p)
no("дважды не принять", "ты и есть лид", "takeover", "--lead", "session_L2")
g("push", "-q", "origin", "main")
ok("воркеру назван новый лид", "сессия session_L2" in json.loads(yes("воркер у нового", "launch", "1-1", "worker"))["prompt"])
out = yes("прежний пропал", "takeover", "--lead", "session_L3")
ok("сообщает сам", '"session_id": "session_W1"' in out and "session_L3" in out, out)
g("push", "-q", "origin", "main")
yes("дождь отменён", "set", "1-1", "cancelled")
yes("град", *T("Град", ["Град/**"]))
yes("пауза на ходу", "pause", "Подожди")
no("на паузе новое не начать", "пауза: Подожди", "set", "1-2", "planning")
yes("продолжаем", "resume")
yes("град начат", "set", "1-2", "planning")
yes("пауза не мешает начатому", "pause", "Подожди")
ok("начатое идёт", "1-2: воркер готовит план" in L("status")[1])
yes("град отменён", "set", "1-2", "cancelled")
no("на паузе не принимаем", "пауза: Подожди", "launch", "goal", "reviewer")
yes("снова", "resume"), yes("второй этап", "stage", "Дальше")
out = L("status")[1]
ok("первый этап закрыт, цель ещё нет", "главному проверяющему" not in out and "расписать этап 2 «Дальше»" in out, out)
no("рано звать главного", "этап 2 «Дальше» ещё не расписан", "launch", "goal", "reviewer")
no("рано закрывать", "ещё не расписан", "finish", "итог")
yes("этап не нужен", "drop", "2")
ok("теперь приёмка", "главному проверяющему" in L("status")[1] and "× Дальше: отменён" in L("status")[1], L("status")[1])
p = json.loads((R / "docs/plan/plan.json").read_text("utf-8"))
p.update(workers="sessions", final="pass", final_session="session_G9", final_sha=g("rev-parse", p["base"]), archived=["session_G9"])
(R / "docs/plan/plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf-8")
out = yes("закрыта при отдельных чатах", "finish", "итог")
ok("результат показывает проверяющий", '"session_id": "session_G9"' in out and "SendUserFile" in out and "верни из архива" in out and "code/session_G9" in out and "сюда не клади" in out, out)
p = json.loads((R / "docs/plan/plan.json").read_text("utf-8"))
ok("его чат открыт, журнал записан", "session_G9" in p["kept"] and "session_G9" not in p["archived"] and not g("status", "--porcelain", "docs/plan/plan.json"), p)
R = main_repo

# Источник копии свой, с заготовкой CLAUDE.md: в настроенном проекте она уже заполнена.
template = R.parent / "шаблон"
shutil.copytree(Path(lead.__file__).parents[2], template / ".claude", ignore=shutil.ignore_patterns("worktrees", "__pycache__"))
(template / "CLAUDE.md").write_text("# Название проекта\n\n## Большие цели: лид и воркеры\nПравила.\n", "utf-8")
SCRIPT = template / ".claude/skills/lead/lead.py"
other = R.parent / "другой"
other.mkdir()
(other / "CLAUDE.md").write_text("# Моя игра\n", "utf-8")
yes("копия шаблона", "copy", str(other))
ok("шаблон на месте", all((other / ".claude" / x).exists() for x in ("skills/lead/lead.py", "skills/task-work/SKILL.md", "skills/advise/SKILL.md", "agents/task-worker.md", "agents/task-reviewer.md",
                                                                             "skills/lead-panel/hooks/register.tsx", "settings.json")))
yes("повторная копия", "copy", str(other))
no("обновление только в git", "только в git", "copy", str(other), "--update")
o = lambda *a: subprocess.run(["git", "-c", "user.name=т", "-c", "user.email=t@t", *a], cwd=other, check=True, capture_output=True)
o("init", "-q"), o("add", "-A"), o("commit", "-qm", "x")
rule = other / ".claude/skills/task-work/SKILL.md"
rule.write_text("старое", "utf-8")
no("правки не затираем", "незаписанных правок", "copy", str(other), "--update")
(other / ".claude/settings.json").write_text("{}", "utf-8")
o("commit", "-qam", "старое")
yes("обновление шаблона", "copy", str(other), "--update")
ok("обновлены правила, не настройки", "старое" not in rule.read_text("utf-8") and (other / ".claude/settings.json").read_text("utf-8") == "{}")
guide = (other / "CLAUDE.md").read_text("utf-8")
ok("CLAUDE.md дополнен один раз", guide.startswith("# Моя игра") and guide.count("## Большие цели") == 1)
ok(".gitignore дополнен один раз", (other / ".gitignore").read_text("utf-8").count(".claude/worktrees/") == 1)
empty = R.parent / "пустой"
empty.mkdir()
yes("копия в пустой проект", "copy", str(empty))
ok("заготовка CLAUDE.md", "# Название проекта" in (empty / "CLAUDE.md").read_text("utf-8"))

ok("маски", bool(lead.overlap(["Source/**"], ["Source/A/x.cpp"]) and lead.overlap(["*.md"], ["docs/*"]) and lead.overlap(["Config"], ["Config/a.ini"])
                 and not lead.overlap(["Source/A/**"], ["Source/B/**"]) and not lead.overlap(["a.txt"], ["b.txt"])))
print("\nИТОГ: " + ("всё прошло" if not bad else f"провалов {bad}"))
sys.exit(bool(bad))
