#!/usr/bin/env python3
"""Проверка lead.py на настоящем git во временной папке: python3 .claude/skills/lead/test_lead.py"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import lead  # noqa: E402

R = Path(tempfile.mkdtemp()) / "проект"
SCRIPT = lead.__file__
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
T = lambda title, files, *more: ("task", "1", title, "--goal", "готово", "--done", "работает", "--files", *files, *more)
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
no("без дирижирования план решает пользователь", "согласует пользователь", "verdict", "1-1", "plan", "pass")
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
yes("цель закрыта", "finish", "итог")
ok("хук молчит в конце", hook() == "")
yes("новая цель, прежняя в архиве", "init", "Вторая")
ok("архив", (R / "docs/plan/archive-1.json").exists())
# Источник копии свой, с заготовкой CLAUDE.md: в настроенном проекте она уже заполнена.
template = R.parent / "шаблон"
shutil.copytree(Path(lead.__file__).parents[2], template / ".claude", ignore=shutil.ignore_patterns("worktrees", "__pycache__"))
(template / "CLAUDE.md").write_text("# Название проекта\n\n## Большие цели: лид и воркеры\nПравила.\n", "utf-8")
SCRIPT = template / ".claude/skills/lead/lead.py"
other = R.parent / "другой"
other.mkdir()
(other / "CLAUDE.md").write_text("# Моя игра\n", "utf-8")
yes("копия шаблона", "copy", str(other))
ok("шаблон на месте", all((other / ".claude" / x).exists() for x in ("skills/lead/lead.py", "skills/task-work/SKILL.md", "agents/task-worker.md", "agents/task-reviewer.md",
                                                                             "skills/lead-panel/hooks/register.tsx", "settings.json")))
yes("повторная копия", "copy", str(other))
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
