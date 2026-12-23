#!/usr/bin/env python3
"""Журнал лида: цель, этапы, задачи, проверки и слияние. Только стандартная библиотека.

План лежит в docs/plan/plan.json, меняет его только лид. Ветка задачи: task/<номер>.
Скрипт не даёт слить то, что не принял проверяющий, и то, что изменилось после проверки.
"""
import argparse
import fnmatch
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8", errors="replace")

STATES = {
    "waiting": "ждёт очереди", "planning": "воркер готовит план", "plan_review": "план на согласовании",
    "work": "в работе", "review": "результат на проверке", "approved": "принято, ждёт слияния",
    "merged": "готово, влито", "blocked": "нужен пользователь", "cancelled": "отменено"}
ACTIVE = ("planning", "plan_review", "work", "review", "approved", "blocked")
CLOSED = ("merged", "cancelled")
# принять, сдать на проверку и закрыть задачу можно только командами verdict и merge
MANUAL = {"waiting": ("planning",), "planning": ("plan_review",), "work": ("review",), "review": ("work",),
          "approved": ("work",), "blocked": ("planning", "work"), "plan_review": ("planning",)}
MAX_RETURNS = 3
SECTION = "## Большие цели: лид и воркеры"


class Stop(Exception):
    pass


def git(*args, cwd=None, check=True):
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1") if args[0] == "worktree" else None
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=cwd or ROOT, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise Stop(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()[-1500:]}")
    return r.stdout.strip() if check else r


def main_root():
    """Основная папка проекта, даже если команду запустили из копии воркера."""
    r = subprocess.run(["git", "worktree", "list", "--porcelain"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise Stop("здесь нет git-репозитория")
    return Path(r.stdout.splitlines()[0][len("worktree "):])


def plan_path():
    return ROOT / "docs" / "plan" / "plan.json"


def load():
    if not plan_path().exists():
        raise Stop("плана нет. Начни с: lead.py init \"цель\"")
    p = json.loads(plan_path().read_text("utf-8"))
    problems = validate(p)
    if problems:
        raise Stop("план с ошибками:\n- " + "\n- ".join(problems))
    return p


def save(p):
    problems = validate(p)
    if problems:
        raise Stop("не записано:\n- " + "\n- ".join(problems))
    plan_path().parent.mkdir(parents=True, exist_ok=True)
    tmp = plan_path().with_suffix(".tmp")
    tmp.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf-8")
    os.replace(tmp, plan_path())


def tasks(p):
    return [t for s in p["stages"] for t in s["tasks"]]


def task(p, tid):
    t = next((t for t in tasks(p) if t["id"] == tid), None)
    if not t:
        raise Stop(f"нет задачи {tid}")
    return t


def branch(t):
    return "task/" + t["id"]


def head(t):
    r = git("rev-parse", "--verify", "-q", branch(t) + "^{commit}", check=False)
    return r.stdout.strip() if r.returncode == 0 else None


# ─── файлы ───

def norm(g):
    return g.replace("\\", "/").strip().lstrip("/")


def matches(path, globs):
    path = norm(path)
    for g in map(norm, globs):
        if fnmatch.fnmatchcase(path, g) or path.startswith(g.rstrip("/") + "/") or \
                "**/" in g and fnmatch.fnmatchcase(path, g.replace("**/", "")):
            return True
    return False


def overlap(a, b):
    """Могут ли две маски задеть один файл. При сомнении отвечает «да»."""
    def fixed(g):
        for i, c in enumerate(g):
            if c in "*?[":
                return g[:i], True
        return g.rstrip("/"), False
    for x in map(norm, a):
        for y in map(norm, b):
            (px, wx), (py, wy) = fixed(x), fixed(y)
            if px == py or matches(px, [y]) or matches(py, [x]):
                return x, y
            if wx and py.startswith(px) or wy and px.startswith(py):
                if wx and wy or matches(py if wx else px, [x if wx else y]):
                    return x, y
    return None


def after_all(p, t):
    """Все задачи, которые должны закончиться раньше этой."""
    by, seen, todo = {x["id"]: x for x in tasks(p)}, set(), list(t["after"])
    while todo:
        i = todo.pop()
        if i not in seen and i in by:
            seen.add(i)
            todo += by[i]["after"]
    return seen


def validate(p):
    out, ids = [], [t["id"] for t in tasks(p)]
    out += [f"номер {i} повторяется" for i in {i for i in ids if ids.count(i) > 1}]
    for t in tasks(p):
        out += [f"{t['id']}: нет задачи {a}, от которой она зависит" for a in t["after"] if a not in ids]
        if t["state"] not in STATES:
            out.append(f"{t['id']}: неизвестное состояние {t['state']}")
        if t["id"] in after_all(p, t):
            out.append(f"{t['id']}: зависит сама от себя")
        if not t["files"]:
            out.append(f"{t['id']}: не указаны файлы (files)")
        if not t["done_when"]:
            out.append(f"{t['id']}: не указано, что считать готовым (done_when)")
    return out


# ─── что делать лиду ───

def clash(p, t):
    for o in tasks(p):
        if o is not t and o["state"] in ACTIVE:
            c = overlap(t["files"], o["files"])
            if c:
                return o, c
    return None


def ready(p):
    """Задачи, которые можно начать сейчас: зависимости влиты, файлы свободны, есть место."""
    by = {t["id"]: t for t in tasks(p)}
    free = p["parallel"] - sum(t["state"] in ACTIVE and t["state"] != "blocked" for t in tasks(p))
    out = []
    for t in tasks(p):
        if len(out) >= free:
            break
        if t["state"] == "waiting" and all(by[a]["state"] in CLOSED for a in t["after"]) and not clash(p, t) and \
                not any(overlap(t["files"], o["files"]) for o in out):
            out.append(t)
    return out


def actions(p):
    """(срочные дела лида, чего ждём от пользователя, кто сейчас работает)."""
    do, user, busy = [], [], []
    for t in tasks(p):
        i, s = t["id"], t["state"]
        if s == "approved":
            do.append(f"{i}: влить (lead.py merge {i})")
        elif s == "review":
            do.append(f"{i}: отдать результат агенту task-reviewer и записать вердикт")
        elif s == "plan_review":
            if p["conductor"]:
                do.append(f"{i}: отдать план агенту task-reviewer и записать вердикт")
            else:
                user.append(f"{i}: согласовать план docs/plan/{i}.md")
        elif s in ("planning", "work"):
            busy.append(f"{i}: {STATES[s]}")
        elif s == "blocked":
            user.append(f"{i}: {t.get('note') or 'нужно решение'}")
    do += [f"{t['id']}: запустить воркера (lead.py brief {t['id']})" for t in ready(p)]
    if tasks(p) and all(t["state"] in CLOSED for t in tasks(p)) and not p.get("finished"):
        do.append("все задачи закрыты: проверь цель целиком и выполни lead.py finish \"итог\"")
    return do, user, busy


def cmd_status(p, a):
    print(f"Цель: {p['goal']}\nДирижирование: {'включено' if p['conductor'] else 'выключено'} · основная ветка: {p['base']} · "
          f"одновременно до {p['parallel']}" + (f"\nЗавершено: {p['finished']}" if p.get("finished") else ""))
    for s in p["stages"]:
        live = [t for t in s["tasks"] if t["state"] != "cancelled"]
        n = sum(t["state"] == "merged" for t in live)
        print(f"\n{'✔' if live and n == len(live) else '·'} {s['title']}: {n} из {len(live)}")
        for t in s["tasks"]:
            c = clash(p, t) if t["state"] == "waiting" else None
            print(f"    {t['id']}  {t['title']} — {STATES[t['state']]}"
                  + (f" · после {', '.join(t['after'])}" if t["after"] and t["state"] == "waiting" else "")
                  + (f" · файлы заняты задачей {c[0]['id']}" if c else "")
                  + (f" · возвратов {t['returns']}" if t["returns"] else ""))
    for name, rows in zip(("Сделать лиду", "Ждём пользователя", "Работают"), actions(p)):
        if rows:
            print(f"\n{name}:\n- " + "\n- ".join(rows))


# ─── команды ───

def cmd_init(_, a):
    if plan_path().exists():
        old = json.loads(plan_path().read_text("utf-8"))
        if not old.get("finished"):
            raise Stop("уже есть незаконченная цель: " + old["goal"])
        n = 1
        while (plan_path().parent / f"archive-{n}.json").exists():
            n += 1
        os.replace(plan_path(), plan_path().parent / f"archive-{n}.json")
    base = a.base or git("branch", "--show-current")
    if not base:
        raise Stop("не понятно, какая ветка основная: укажи --base")
    save({"goal": a.goal, "base": base, "conductor": a.conductor == "on", "parallel": a.parallel, "check": a.check,
          "stages": [], "finished": ""})
    print(f"Цель записана, основная ветка {base}")


def cmd_stage(p, a):
    p["stages"].append({"title": a.title, "tasks": []})
    save(p)
    print(f"Этап {len(p['stages'])}: {a.title}")


def cmd_task(p, a):
    if not 1 <= a.stage <= len(p["stages"]):
        raise Stop(f"этапа {a.stage} нет")
    used = {t["id"] for t in tasks(p)}
    n = len(p["stages"][a.stage - 1]["tasks"]) + 1
    while f"{a.stage}-{n}" in used:
        n += 1
    t = {"id": f"{a.stage}-{n}", "title": a.title, "goal": a.goal, "files": a.files, "after": a.after,
         "done_when": a.done, "state": "waiting", "returns": 0, "note": "", "checked": ""}
    p["stages"][a.stage - 1]["tasks"].append(t)
    save(p)
    before = after_all(p, t)
    near = [o["id"] for o in tasks(p) if o is not t and o["id"] not in before and o["state"] not in CLOSED and overlap(t["files"], o["files"])]
    print(f"Задача {t['id']}: {a.title}" + (f"\nФайлы пересекаются с {', '.join(near)}: одновременно их не запущу" if near else ""))


def cmd_set(p, a):
    t = task(p, a.id)
    if a.state not in ("blocked", "cancelled") and a.state not in MANUAL.get(t["state"], ()):
        raise Stop(f"{t['id']}: из «{STATES[t['state']]}» нельзя перейти в «{STATES[a.state]}»")
    if t["state"] in CLOSED:
        raise Stop(f"{t['id']} уже закрыта")
    if t["state"] == "waiting" and a.state == "planning" and t not in ready(p):
        raise Stop(f"{t['id']} начинать рано: зависимости, занятые файлы или предел одновременных задач")
    if t["state"] == "blocked" and a.state == "work" and not t.get("plan_ok"):
        raise Stop(f"{t['id']}: план ещё не согласован, вернуть можно только в planning")
    if a.state == "review" and not head(t):
        raise Stop(f"нет ветки {branch(t)}: воркер ничего не записал")
    if t["state"] == "blocked":
        t["returns"] = 0  # пользователь решил, счёт возвратов заново
    t.update(state=a.state, note=a.note or "", checked="")
    save(p)
    print(f"{t['id']}: {STATES[a.state]}")


def cmd_verdict(p, a):
    t = task(p, a.id)
    want = "plan_review" if a.what == "plan" else "review"
    if t["state"] != want:
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}», такой вердикт не ожидается")
    if a.what == "plan" and not p["conductor"] and a.by != "user":
        raise Stop("дирижирование выключено: план согласует пользователь. Спроси его и запиши с --by user")
    if a.what == "result" and a.by == "user" and a.result == "pass" and not a.note:
        raise Stop("результат проверяет task-reviewer. Если пользователь принял его сам, напиши его слова в --note")
    if a.result == "pass":
        if a.what == "plan":
            t.update(state="work", plan_ok=True)
        else:
            sha = git("rev-parse", a.sha + "^{commit}") if a.sha else ""
            if sha != head(t):
                raise Stop(f"проверяли {a.sha or '(не указано)'}, а в ветке уже {head(t)}: нужна новая проверка (--sha из lead.py diff)")
            outside = extra_files(p, t)
            if outside:
                raise Stop("ветка трогает файлы не из задачи: " + ", ".join(outside[:10]) +
                           ". Расширь задачу (lead.py files) или верни на доработку")
            t.update(state="approved", checked=sha)
    else:
        t["returns"] += 1
        t["state"] = "planning" if a.what == "plan" else "work"
        if t["returns"] >= MAX_RETURNS:
            t["state"] = "blocked"
    t["note"] = a.note or ""
    save(p)
    print(f"{t['id']}: {STATES[t['state']]}" + (f" (возвратов: {t['returns']})" if a.result == "fail" else ""))


def cmd_files(p, a):
    t = task(p, a.id)
    old, t["files"] = t["files"], t["files"] + a.files
    c = clash(p, t) if t["state"] in ACTIVE else None
    if c:
        t["files"] = old
        raise Stop(f"{c[1][0]} занят задачей {c[0]['id']}: дождись её слияния")
    save(p)
    print(f"{t['id']}: " + ", ".join(t["files"]))


def changed(p, t):
    if not head(t):
        raise Stop(f"нет ветки {branch(t)}")
    return [x for x in git("diff", "--name-only", "--no-renames", f"{p['base']}...{branch(t)}").splitlines() if x]


def extra_files(p, t):
    return [f for f in changed(p, t) if not matches(f, t["files"] + [f"docs/plan/{t['id']}.md"])]


def cmd_diff(p, a):
    """Ровно то, что изменила задача: от точки, где она отошла от основной ветки."""
    t = task(p, a.id)
    files, outside = changed(p, t), extra_files(p, t)
    print(f"Задача {t['id']}, ветка {branch(t)}, коммит {head(t)}\nИзменено файлов: {len(files)}"
          + (f"\nВНЕ ЗАДАЧИ: {', '.join(outside)}" if outside else ""))
    print(git("diff", "--stat", f"{p['base']}...{branch(t)}"))
    print(git("diff", f"{p['base']}...{branch(t)}"))


def cmd_brief(p, a):
    """Задание воркеру целиком: журнал он сам не читает."""
    t = task(p, a.id)
    done = [f"- {x['id']} {x['title']}" for x in tasks(p) if x["state"] == "merged"]
    others = [f"- {x['id']} {x['title']}: {', '.join(x['files'])}" for x in tasks(p) if x is not t and x["state"] in ACTIVE]
    print(f"Задача {t['id']}: {t['title']}\nОбщая цель проекта: {p['goal']}\nЧто нужно получить: {t['goal']}\n"
          f"Основная ветка: {p['base']}\nТвоя ветка: {branch(t)}\nФайл плана: docs/plan/{t['id']}.md\n"
          f"Твои файлы (другие не менять): {', '.join(t['files'])}\nГотово, когда:\n- " + "\n- ".join(t["done_when"])
          + (f"\nПроверка: {p['check']}" if p["check"] else "")
          + ("\nУже влито:\n" + "\n".join(done) if done else "")
          + ("\nРядом работают другие, их файлы заняты:\n" + "\n".join(others) if others else "")
          + (f"\nЗамечания: {t['note']}" if t["note"] else ""))


def cmd_merge(p, a):
    t = task(p, a.id)
    if t["state"] != "approved":
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}»: сливаем только принятое")
    if t["checked"] != head(t):
        t.update(state="review", checked="")
        save(p)
        raise Stop("ветка изменилась после проверки: вернул на проверку")
    if git("branch", "--show-current") != p["base"]:
        raise Stop(f"в основной папке открыта не {p['base']}")
    msg = f"{t['id']}: {t['title']}"
    tmp = Path(tempfile.mkdtemp(prefix="lead-"))
    try:  # сначала пробуем слияние и проверку в стороне, основная ветка пока не меняется
        git("worktree", "add", "--detach", str(tmp / "w"), p["base"])
        r = git("merge", "--no-ff", "-m", msg, branch(t), cwd=tmp / "w", check=False)
        why = "конфликт с основной веткой:\n" + (r.stdout + r.stderr)[-1500:] if r.returncode else ""
        if not why and p["check"]:
            c = subprocess.run(p["check"], shell=True, cwd=tmp / "w", capture_output=True, text=True, encoding="utf-8", errors="replace")
            why = f"после слияния не проходит «{p['check']}»:\n{(c.stdout + c.stderr)[-1500:]}" if c.returncode else ""
    finally:
        git("worktree", "remove", "--force", str(tmp / "w"), check=False)
        shutil.rmtree(tmp, ignore_errors=True)
    if why:
        t.update(state="work", checked="", note=f"Влей {p['base']} в свою ветку и исправь там. {why.splitlines()[0]}")
        save(p)
        raise Stop(f"{t['id']} не влита, основная ветка не тронута. Верни воркеру: {why}")
    git("merge", "--no-ff", "-m", msg, branch(t))
    t.update(state="merged", note="")
    save(p)
    git("add", "--", str(plan_path()))
    git("commit", "-m", f"План: {t['id']} готова", "--", str(plan_path()))
    print(f"{t['id']} влита в {p['base']}")
    cmd_status(p, a)


def cmd_mode(p, a):
    p["conductor"] = a.conductor == "on"
    save(p)
    print("Дирижирование " + ("включено" if p["conductor"] else "выключено"))


def cmd_finish(p, a):
    left = [t["id"] for t in tasks(p) if t["state"] not in CLOSED]
    if left or not tasks(p):
        raise Stop("ещё не всё закрыто: " + (", ".join(left) or "задач нет"))
    p["finished"] = a.summary
    save(p)
    git("add", "--", str(plan_path()))
    git("commit", "-m", "План: цель достигнута", "--", str(plan_path()))
    print("Цель закрыта")


def cmd_hook():
    """Stop-хук: при дирижировании не даёт лиду остановиться, пока у него есть дела."""
    try:
        data = json.loads(sys.stdin.read() or "{}")
        p = load()
    except (Stop, ValueError):
        return
    if not p["conductor"] or p.get("finished"):
        return
    if any(b.get("type") not in ("shell", "monitor") and b.get("status") in (None, "running", "pending")
           for b in data.get("background_tasks") or []):
        return  # кто-то работает, его ответ сам разбудит лида
    do, _, busy = actions(p)
    todo = do + [f"{b}, но агент не запущен: продолжи его или запусти заново" for b in busy]
    if todo:
        print(json.dumps({"decision": "block", "reason": "Дирижирование включено, есть дела:\n- " + "\n- ".join(todo) +
                          "\nЕсли без пользователя нельзя, переведи задачу в blocked с пояснением."}, ensure_ascii=False))


def cmd_copy(a):
    """Поставить шаблон в другой проект. Готовое не перезаписывает, CLAUDE.md и .gitignore только дополняет."""
    src, dst = Path(__file__).resolve().parents[2], Path(a.path).resolve() / ".claude"
    if not dst.parent.is_dir():
        raise Stop(f"нет папки {dst.parent}")
    for rel in ("skills/lead", "skills/task-work", "skills/lead-panel", "agents/task-worker.md", "agents/task-reviewer.md",
                "settings.json", "../docs/PROEKT-INSTRUKCIYA.md"):
        shown = os.path.normpath(".claude/" + rel).replace("\\", "/")
        if not (src / rel).exists():
            continue
        if (dst / rel).exists():
            print(f"уже есть, пропущено: {shown}")
            continue
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        if (src / rel).is_dir():
            shutil.copytree(src / rel, dst / rel, ignore=shutil.ignore_patterns("__pycache__", "tsconfig.json", ".gitignore"))
        else:
            shutil.copy2(src / rel, dst / rel)
        print(f"поставлено: {shown}")
    guide, target = (src.parent / "CLAUDE.md"), dst.parent / "CLAUDE.md"
    text = guide.read_text("utf-8") if guide.exists() else ""
    if not target.exists() and "# Название проекта" in text:
        target.write_text(text, "utf-8")
        print("поставлено: CLAUDE.md, заполни его")
    elif SECTION in text and (not target.exists() or SECTION not in target.read_text("utf-8")):
        old = target.read_text("utf-8").rstrip() + "\n\n" if target.exists() else ""
        target.write_text(old + SECTION + text.split(SECTION, 1)[1].split("\n## ", 1)[0].rstrip() + "\n", "utf-8")
        print("дополнено: CLAUDE.md, раздел про лида и воркеров")
    ignore = dst.parent / ".gitignore"
    old = ignore.read_text("utf-8") if ignore.exists() else ""
    add = [x for x in (".claude/worktrees/", "__pycache__/") if x not in old.splitlines()]
    if add:
        ignore.write_text(old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(add) + "\n", "utf-8")
        print("дополнено: .gitignore")


def main():
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, text, *args):
        s = sub.add_parser(name, help=text)
        for names, kw in args:
            s.add_argument(*names, **kw)
    tid, note = (["id"], {}), (["--note"], {"default": ""})
    onoff = {"choices": ["on", "off"]}
    add("init", "начать цель", (["goal"], {}), (["--conductor"], {**onoff, "default": "off"}), (["--base"], {}),
        (["--parallel"], {"type": int, "default": 3}), (["--check"], {"default": "", "help": "команда, которая должна проходить после слияния"}))
    add("stage", "добавить этап", (["title"], {}))
    add("task", "добавить задачу", (["stage"], {"type": int}), (["title"], {}), (["--goal"], {"required": True}),
        (["--files"], {"nargs": "+", "required": True}), (["--done"], {"nargs": "+", "required": True}), (["--after"], {"nargs": "*", "default": []}))
    add("status", "что сделано и что дальше")
    add("brief", "задание воркеру", tid)
    add("set", "сменить состояние", tid, (["state"], {"choices": list(STATES)}), note)
    add("files", "добавить файлы задаче", tid, (["files"], {"nargs": "+"}))
    add("diff", "точные изменения задачи", tid)
    add("verdict", "записать решение проверяющего", tid, (["what"], {"choices": ["plan", "result"]}),
        (["result"], {"choices": ["pass", "fail"]}), (["--by"], {"choices": ["reviewer", "user"], "default": "reviewer"}),
        (["--sha"], {"default": ""}), note)
    add("merge", "влить принятую задачу", tid)
    add("mode", "включить или выключить дирижирование", (["conductor"], onoff))
    add("finish", "закрыть цель", (["summary"], {}))
    add("copy", "поставить шаблон в другой проект", (["path"], {}))
    add("hook", "для Stop-хука")
    a = ap.parse_args()
    try:
        if a.cmd == "copy":
            return cmd_copy(a)
        ROOT = main_root()
        if a.cmd == "hook":
            return cmd_hook()
        globals()["cmd_" + a.cmd](None if a.cmd == "init" else load(), a)
    except Stop as e:
        if a.cmd != "hook":
            sys.exit("ОТКАЗ: " + str(e))


if __name__ == "__main__":
    main()
