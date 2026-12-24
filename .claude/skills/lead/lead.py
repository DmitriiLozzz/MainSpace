#!/usr/bin/env python3
"""Журнал лида: цель, этапы, задачи, проверки и слияние. Только стандартная библиотека.

План лежит в docs/plan/plan.json, меняет его только лид. Ветка задачи: task/<номер>.
Воркеры бывают двух видов: агенты внутри чата лида (agents) и отдельные облачные сессии (sessions).
У сессии своя копия проекта, поэтому её работа приходит только через GitHub: ветка читается как origin/….
Скрипт не даёт слить то, что не принял проверяющий, и то, что изменилось после проверки.
"""
import argparse
import fnmatch
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import tempfile
import zipfile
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
TECH = "tech"  # воркер технического отдела: готовит проект и инструменты раньше остальных
TECH_FILES = ["docs/plan/tech.md", "CLAUDE.md", ".gitignore"]
ADVISOR = "advisor"  # советчик: обсуждает цель с пользователем и передаёт лиду готовую задачу
BRIEF = "docs/plan/brief.md"
BRIEF_LINES = 150
MAX_ROUNDS = 6  # после стольких передач чат советчика длинный, новый продолжит по файлу
LEAD = "lead"  # новый лид: принимает цель, когда чат прежнего переполнен
MAX_MEMO = 3000
MAX_TITLE = 60
LATER = 180  # секунд: сессия, которая дописывает последнее сообщение, за это время закончит
GOAL = "goal"  # вместо номера задачи: приёмка цели целиком
WORKERS = {"agents": "внутри чата лида", "sessions": "отдельные сессии"}
# Кого звать: уровень задачи выбирает лид, проверяющий всегда самый сильный
LEVELS = {"simple": ("простая", "haiku"), "normal": ("обычная", "sonnet"), "hard": ("сложная", "opus")}
LEVELS_ORDER = list(LEVELS)
REVIEWER_MODEL = "opus"
CHECK_MODELS = {"strong": REVIEWER_MODEL, "cheap": "sonnet"}
QUICK = ("\nПроверка быстрая: пройди только пункты «Готово, когда» и изменённые файлы, запусти готовую проверку, если она есть. "
         "Остальной код не изучай, копий без нужды не делай. Отказ — только за невыполненный пункт или явную поломку. Чего не смотрел, назови.")
# Изменилось что-то из этого — прежняя подготовка технического отдела уже не годится
MANIFESTS = ["*.uproject", "**/*.uplugin", "**/*.Build.cs", "**/*.Target.cs", "**/package.json", "**/requirements*.txt", "**/pyproject.toml", "**/Cargo.toml",
             "**/go.mod", "**/Dockerfile", ".gitmodules", ".gitattributes"]
MAX_PER_WORKER = 4  # дальше чат воркера слишком длинный, выгоднее новый
SESSION = re.compile(r"session_[A-Za-z0-9]+")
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


def lock(wait):
    """Одна запись за раз: кнопка панели и лид могут писать журнал в одну секунду. Замок снимает сама система, даже если скрипт упал."""
    f = open((ROOT / git("rev-parse", "--git-common-dir")) / "lead.lock", "a+")
    until = time.time() + wait
    while True:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return f
        except OSError:
            if time.time() > until:
                raise Stop("журнал занят другой командой, повтори чуть позже")
            time.sleep(0.2)


def tasks(p):
    return [t for s in p["stages"] for t in s["tasks"]]


def task(p, tid):
    t = next((t for t in tasks(p) if t["id"] == tid), None)
    if not t:
        raise Stop(f"нет задачи {tid}")
    return t


def branch(t):
    return t.get("branch") or "task/" + t["id"]


def ref(t):
    """Где читать работу: у отдельной сессии ветка только на GitHub."""
    return "origin/" + branch(t) if t.get("branch") and not t.get("local") else branch(t)


def fetch(name):
    """Свежая ветка с GitHub. False, если её там нет."""
    r = git("fetch", "origin", f"+refs/heads/{name}:refs/remotes/origin/{name}", check=False)
    if r.returncode and "couldn't find remote ref" not in r.stderr:
        raise Stop(f"GitHub не отвечает: {r.stderr.strip()[-500:]}")
    return r.returncode == 0


def sync(t):
    if t.get("branch") and not t.get("local"):
        fetch(branch(t))


def unsent(p):
    """Основная ветка разошлась с последней известной на GitHub: новые сессии возьмут старое."""
    if p.get("workers") != "sessions":
        return False
    here, there = (git("rev-parse", "-q", "--verify", x, check=False).stdout.strip() for x in (p["base"], "origin/" + p["base"]))
    if here != there:  # неполная копия не всегда обновляет origin/… после push
        there = (git("ls-remote", "origin", f"refs/heads/{p['base']}", check=False).stdout.split() or [""])[0]
    return here != there


def head(t):
    r = git("rev-parse", "--verify", "-q", ref(t) + "^{commit}", check=False)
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


def check_of(p, t):
    """Проверка задачи: обычная для режима, поверх — решение лида (только при дирижировании), поверх — выбор пользователя."""
    usual = {"ai": "yes", "depth": "careful", "model": "strong"} if p["conductor"] else {"ai": "yes", "depth": "quick", "model": "cheap"}
    return {**usual, **((t.get("check") or {}) if p["conductor"] else {}), **(t.get("choice") or {})}


def check_words(p, t):
    c = check_of(p, t)
    if c["ai"] == "no":
        return "сам пользователь, проверяющего не запускай"
    return f"ИИ, {'внимательная' if c['depth'] == 'careful' else 'быстрая'}, модель {CHECK_MODELS[c['model']]}"


def by_user(p, t):
    """Эту проверку ведёт сам пользователь: план — без дирижёра, результат — если он отключил проверку ИИ."""
    return t["state"] == "plan_review" and not p["conductor"] or t["state"] == "review" and check_of(p, t)["ai"] == "no"


def for_goal(p, t):
    """Проверка этой задачи заменяет приёмку цели: задача одна, проверка полная."""
    c = check_of(p, t)
    return p["conductor"] and solo(p) is t and c["depth"] == "careful" and c["model"] == "strong"


def solo(p):
    """Единственная задача цели: её проверка и есть проверка цели."""
    live = [t for t in tasks(p) if t["state"] != "cancelled"]
    return live[0] if len(live) == 1 and not empty_stages(p) and not p.get("lessons") else None


def reviewer_model(p, t):
    return CHECK_MODELS[check_of(p, t)["model"]]


def tech_state(p):
    return p["tech"]["state"] if p.get("tech") else "ready"  # планы прежних версий техника не знали


def talking(p):
    """Цель ещё обсуждают: до первой передачи работу не начинаем. Советчик, добавленный на ходу, никого не держит."""
    one = p.get("advisor") or {}
    return bool(one.get("first")) and one.get("state") in ("new", "work")


def ready(p):
    """Задачи, которые можно начать сейчас: зависимости влиты, файлы свободны, есть место."""
    if p.get("paused") or talking(p) or tech_state(p) != "ready":
        return []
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


def rank(t):
    return list(LEVELS).index(t.get("level", "normal"))


def can_take(p, t, o):
    """Почему воркер задачи o не может взять задачу t; пусто, если может."""
    if not o.get("session"):
        return "у неё нет отдельной сессии"
    if o["state"] != "merged":
        return "её работа ещё не влита"
    mine = [x for x in tasks(p) if x.get("session") == o["session"]]
    if any(x["state"] in ACTIVE for x in mine):
        return "её воркер занят"
    if len(mine) >= MAX_PER_WORKER:
        return f"у её воркера уже {len(mine)} задачи, чат слишком длинный"
    if t.get("area", "") != o.get("area", ""):
        return "другое направление"
    if rank(t) > LEVELS_ORDER.index(o.get("hired") or o.get("level", "normal")):
        return "её воркер слабее, чем нужно"
    return ""


def free_worker(p, t):
    if p.get("workers") != "sessions" or t.get("branch"):
        return None
    return next((o for o in reversed(tasks(p)) if not can_take(p, t, o)), None)


def opened(p):
    """Все сессии, которые лид запускал для этой цели. Чужих здесь не бывает."""
    rows = list(p.get("opened") or []) + [(p.get("advisor") or {}).get("session"), (p.get("tech") or {}).get("session"), p.get("final_session")]
    for t in tasks(p):
        rows += [t.get("session"), *(r["session"] for r in t.get("reviewers") or []), *(t.get("judges") or [])]
    return [x for x in dict.fromkeys(rows) if x and x != p.get("lead")]


def idle(p):
    """Сессии, которым больше нечего делать: их можно убрать в архив."""
    if p.get("workers") != "sessions":
        return []
    busy = set(p.get("archived") or []) | set(p.get("kept") or []) | {p.get("final_session")}
    busy |= {x for x, at in (p.get("later") or {}).items() if 0 <= time.time() - at < LATER}
    tech = p.get("tech") or {}
    if tech.get("need") or not p.get("finished"):
        busy.add(tech.get("session"))
    one = p.get("advisor") or {}
    if one.get("need") or not p.get("finished") and one.get("state") != "off":
        busy.add(one.get("session"))
    if p.get("final") == "fail" and not p.get("need"):
        busy.discard(p.get("final_session"))
    for t in tasks(p):
        if t["state"] not in CLOSED or t.get("need"):
            busy |= {t.get("session"), *(r["session"] for r in t.get("reviewers") or [])}
        elif t["state"] == "merged" and any(x["state"] == "waiting" and not x.get("branch") and not can_take(p, x, t) for x in tasks(p)):
            busy.add(t.get("session"))  # для него уже есть следующая задача
    return [x for x in opened(p) if x not in busy]


def hide(p):
    """Записать в архив всех, кто закончил; вернуть, кого убрать."""
    rows = idle(p)
    p["later"] = {x: at for x, at in (p.get("later") or {}).items() if x not in rows}
    p["archived"] = [*(p.get("archived") or []), *rows]
    return rows


def wake(p, sessions, keep=False):
    """Перед сообщением скрытую сессию надо вернуть. keep: её открыл пользователь, больше не прятать."""
    rows = [x for x in sessions if x in (p.get("archived") or [])]
    p["archived"] = [x for x in p.get("archived") or [] if x not in rows]
    if keep:
        p["kept"] = list(dict.fromkeys([*(p.get("kept") or []), *sessions]))
    save(p)
    if rows:
        print("Сначала верни из архива через unarchive_session: " + ", ".join(rows))


def empty_stages(p):
    """Этапы, до которых ещё не дошли: (номер, этап)."""
    return [(n, s) for n, s in enumerate(p["stages"], 1) if not s["tasks"] and not s.get("dropped")]


def all_closed(p):
    return bool(tasks(p)) and all(t["state"] in CLOSED for t in tasks(p)) and not empty_stages(p)


def not_yet(p):
    left = [f"этап {n} «{s['title']}» ещё не расписан" for n, s in empty_stages(p)]
    return "цель принимают, когда закрыты все задачи и этапы" + (": " + "; ".join(left) + ". Лишний этап отмени: lead.py drop <номер>" if left else "")


def actions(p):
    """(срочные дела лида, чего ждём от пользователя, кто сейчас работает)."""
    do, user, busy = [], [], []
    if p.get("handover"):  # дела передаются: прежний лид больше ничего не решает
        return ([] if p["handover"].get("to") else ["запустить нового лида (lead.py launch lead worker) или отменить передачу (lead.py handover --cancel)"]), [], []
    if unnamed(p):
        do.append('назвать этот чат по цели: lead.py title "2–5 слов" --now "название из get_session"')
    tech, one = p.get("tech") or {}, p.get("advisor") or {}
    if one.get("state", "off") != "off" and not p.get("finished"):
        if not one.get("session"):
            do.append("запустить советчика (lead.py start advisor)")
        elif talking(p):
            user.append(f"обсудить цель с советчиком в его чате {one['session']}")
        elif one.get("need"):
            user.append(f"советчик ждёт ответа в своём чате {one['session']}")
    if talking(p):
        pass  # технический отдел ждёт сформулированную задачу
    elif tech.get("need"):
        user.append(f"технический отдел ждёт ответа в своём чате {tech.get('session', '')}")
    elif tech_state(p) == "new" and not p.get("paused"):
        do.append("запустить воркера технического отдела (lead.py start tech)")
    elif tech_state(p) == "work":
        busy.append(f"технический отдел готовит проект, {tech.get('session') or 'в этом чате'}")
    for t in tasks(p):
        i, s = t["id"], t["state"]
        if t.get("need"):
            user.append(f"{i}: ответить в чате исполнителя")
        elif s in ("review", "plan_review") and t.get("reviewers"):
            busy.append(f"{i}: проверяют " + ", ".join(r["session"] + (" (принял)" if r["ok"] else "") for r in t["reviewers"]))
        elif s == "approved":
            do.append(f"{i}: влить (lead.py merge {i})")
        elif s == "review" and by_user(p, t):
            user.append(f"{i}: проверить результат (напомнить: lead.py check {i})")
        elif s == "review":
            do.append(f"{i}: отдать результат на проверку (lead.py start {i}; агент task-reviewer, модель {reviewer_model(p, t)})")
        elif s == "plan_review":
            if p["conductor"]:
                do.append(f"{i}: отдать план на проверку (lead.py start {i}; агент task-reviewer)")
            else:
                user.append(f"{i}: согласовать план docs/plan/{i}.md (напомнить: lead.py check {i})")
        elif s in ("planning", "work"):
            busy.append(f"{i}: {STATES[s]}" + (f", {t['session']}" if t.get("session") else ""))
        elif s == "blocked":
            user.append(f"{i}: {t.get('note') or 'нужно решение'}")
    for t in ready(p):
        free = free_worker(p, t)
        do.append(f"{t['id']}: " + (f"отдать свободному воркеру задачи {free['id']}, направление то же (lead.py start {t['id']} --to {free['id']})" if free
                                    else f"запустить воркера (lead.py start {t['id']})"))
    if p.get("paused"):
        user.append(f"пауза, новое не начинаем: {p['paused']} (скажет продолжать — lead.py resume)")
    elif empty_stages(p) and not p.get("finished") and not talking(p) and tech_state(p) == "ready" and all(t["state"] in CLOSED for t in tasks(p)):
        n, s = empty_stages(p)[0]
        do.append(f"расписать этап {n} «{s['title']}» (lead.py task {n} …); не нужен — lead.py drop {n}; ждёшь решения пользователя — lead.py pause \"чего ждём\"")
    if idle(p) and not p.get("finished"):
        do.append(f"убрать в архив закончивших, сессий: {len(idle(p))} (lead.py archive)")
    if unsent(p) and not p.get("finished"):
        do.insert(0, f"отправить основную ветку: git push -u origin {p['base']}")
    if all_closed(p) and not p.get("finished") and not p.get("paused"):
        final, lessons = p.get("final", ""), p.get("lessons") or []
        if final == "pass":
            do.append("цель принята: lead.py finish \"итог\"")
        elif final == "fail" and p["conductor"] and len(lessons) % MAX_RETURNS == 0:
            user.append(f"{len(lessons)} приёмки подряд цель не достигнута: {lessons[-1]}")
        elif final == "fail":
            do.append(f"цель не достигнута, начни цикл {len(lessons) + 1}: сверь список задач с целью и замечаниями, добавь недостающие и назначь исполнителей "
                      f"(если новых задач не нужно: lead.py recheck \"почему\"). Замечания: {lessons[-1]}")
        elif p.get("final_session"):
            busy.append(f"цель проверяет {p['final_session']}")
        elif not p["conductor"]:
            user.append("проверить цель целиком (что написать: lead.py check goal)")
        else:
            do.append("все задачи закрыты: отдай цель целиком главному проверяющему (lead.py start goal)")
    return do, user, busy


def cmd_status(p, a):
    print(f"Цель: {p['goal']}\nДирижирование: {'включено' if p['conductor'] else 'выключено'} · основная ветка: {p['base']} · "
          f"одновременно до {p['parallel']} · воркеры: {WORKERS[p.get('workers', 'agents')]}" + (f"\nПАУЗА: {p['paused']}" if p.get("paused") else "")
          + (f"\nЦЕЛЬ ПЕРЕДАНА новому лиду {p['handover'].get('to') or '(он ещё не запущен)'}" if p.get("handover") else "") + (f"\nЗавершено: {p['finished']}" if p.get("finished") else ""))
    for s in p["stages"]:
        if s.get("dropped"):
            print(f"\n× {s['title']}: отменён")
            continue
        live = [t for t in s["tasks"] if t["state"] != "cancelled"]
        n = sum(t["state"] == "merged" for t in live)
        print(f"\n{'✔' if live and n == len(live) else '·'} {s['title']}: {n} из {len(live)}")
        for t in s["tasks"]:
            c = clash(p, t) if t["state"] == "waiting" else None
            print(f"    {t['id']}  {t['title']} — {STATES[t['state']]} · {t.get('area') or 'без направления'}, {LEVELS[t.get('level', 'normal')][0]}"
                  + (f" · после {', '.join(t['after'])}" if t["after"] and t["state"] == "waiting" else "")
                  + (f" · файлы заняты задачей {c[0]['id']}" if c else "")
                  + (f" · возвратов {t['returns']}" if t["returns"] else ""))
    for name, rows in zip(("Сделать лиду", "Ждём пользователя", "Работают"), actions(p)):
        if rows:
            print(f"\n{name}:\n- " + "\n- ".join(rows))


# ─── команды ───

def unnamed(p):
    """Чат лида ещё назван не по этой цели. Без записи title (старый план) не трогаем."""
    one = p.get("title")
    return bool(one and p.get("lead") and not one.get("own") and not p.get("finished") and one.get("goal") != p["goal"])


def cmd_title(p, a):
    """Название чата лида по цели. Название, которое дал пользователь, не меняем."""
    name, now = " ".join(a.name.split()), " ".join(a.now.split())
    if not p.get("lead"):
        raise Stop("не записан номер этого чата: переименовать нечего")
    if not name or len(name) > MAX_TITLE:
        raise Stop(f"название — до {MAX_TITLE} знаков, 2–5 слов о том, что получится")
    one = p.get("title") or {"name": "", "goal": ""}
    p["title"] = one
    if one.get("name") and now != one["name"]:
        one["own"] = True
        save(p)
        return print("Чат назвал сам пользователь: не переименовывай, больше об этом не напомню")
    one.update(name=name, goal=p["goal"])
    one.pop("own", None)
    save(p)
    print("Название уже такое" if name == now else "Вызови set_session_title, пользователю об этом не пиши:\n" + json.dumps({"session_id": p["lead"], "title": name}, ensure_ascii=False))


def ready_tech(base):
    """Подготовка прошлой цели, если с тех пор не менялись движок, пакеты и настройки проекта."""
    text = git("show", f"{base}:docs/plan/tech.md", check=False)
    since = git("log", "-1", "--format=%H", base, "--", "docs/plan/tech.md", check=False).stdout.strip()
    if text.returncode or not since:
        return ""
    if any(matches(f, MANIFESTS) for f in git("diff", "--name-only", since, base).splitlines()):
        return ""
    return section(text.stdout, "Кратко для лида")


def cmd_init(_, a):
    title = {"name": "", "goal": ""}
    if plan_path().exists():
        old = json.loads(plan_path().read_text("utf-8"))
        if not old.get("finished"):
            raise Stop("уже есть незаконченная цель: " + old["goal"])
        if a.lead and old.get("lead") == a.lead and old.get("title"):  # тот же чат: помним, кто дал ему имя
            title = {**old["title"], "goal": ""}
        n = 1
        while (plan_path().parent / f"archive-{n}.json").exists():
            n += 1
        os.replace(plan_path(), plan_path().parent / f"archive-{n}.json")
        if (ROOT / BRIEF).exists():  # новая цель не должна читать прежнюю задачу
            os.replace(ROOT / BRIEF, plan_path().parent / f"archive-{n}-brief.md")
    base = a.base or git("branch", "--show-current")
    if not base:
        raise Stop("не понятно, какая ветка основная: укажи --base")
    if a.lead and not SESSION.fullmatch(a.lead):
        raise Stop("--lead: нужен номер сессии вида session_…")
    if a.workers == "sessions" and not a.lead:
        raise Stop("отдельным сессиям некуда отвечать: добавь --lead <номер этой сессии> (его даёт get_session без номера)")
    advisor = a.advisor or ("on" if a.workers == "sessions" else "off")
    if advisor == "on" and a.workers != "sessions":
        raise Stop("советчику нужен отдельный чат: он бывает только с --workers sessions")
    known = ready_tech(base)
    save({"goal": a.goal, "base": base, "conductor": a.conductor == "on", "parallel": a.parallel, "check": a.check,
          "workers": a.workers, "lead": a.lead, "start": git("rev-parse", base, check=False).stdout.strip(), "lessons": [], "tech": {"id": TECH, "state": "ready", "reused": True} if known else {"id": TECH, "state": "new"},
          "advisor": {"id": ADVISOR, "state": "new", "first": True} if advisor == "on" else {"id": ADVISOR, "state": "off"},
          "title": title, "stages": [], "finished": ""})
    print(f"Цель записана, основная ветка {base}")
    if known:
        print("Технический отдел не нужен: проект с прошлой подготовки не менялся. Если этой цели нужны другие инструменты — lead.py tech redo.\n" + known[:1500])


def cmd_stage(p, a):
    p["stages"].append({"title": a.title, "tasks": []})
    save(p)
    print(f"Этап {len(p['stages'])}: {a.title}")


def cmd_drop(p, a):
    """Отменить этап, который не понадобился. Номера остальных не меняются."""
    if not 1 <= a.stage <= len(p["stages"]):
        raise Stop(f"этапа {a.stage} нет")
    s = p["stages"][a.stage - 1]
    if s["tasks"]:
        raise Stop("в этапе есть задачи: отмени их (lead.py set <id> cancelled)")
    s["dropped"] = True
    save(p)
    print(f"Этап {a.stage} отменён: {s['title']}")


def cmd_pause(p, a):
    """Пользователь просит подождать: новое не начинаем, начатое доделывают."""
    if p.get("finished"):
        raise Stop("цель уже закрыта")
    if not a.why.strip():
        raise Stop("напиши словами пользователя, что ждём")
    p["paused"] = a.why.strip()
    save(p)
    print("Пауза: новые задачи и приёмку не начинаю, начатые воркеры доделают своё")


def cmd_resume(p, a):
    if not p.get("paused"):
        return print("Паузы нет")
    p["paused"] = ""
    save(p)
    print("Пауза снята")
    cmd_status(p, a)


def cmd_task(p, a):
    if not 1 <= a.stage <= len(p["stages"]):
        raise Stop(f"этапа {a.stage} нет")
    p["stages"][a.stage - 1].pop("dropped", None)
    used = {t["id"] for t in tasks(p)}
    n = len(p["stages"][a.stage - 1]["tasks"]) + 1
    while f"{a.stage}-{n}" in used:
        n += 1
    t = {"id": f"{a.stage}-{n}", "title": a.title, "area": a.area.strip(), "level": a.level, "goal": a.goal, "files": a.files, "after": a.after,
         "done_when": a.done, "state": "waiting", "returns": 0, "note": "", "checked": ""}
    if a.depth or a.model:
        if not p["conductor"] or a.level == "hard" and (a.depth == "quick" or a.model == "cheap"):
            raise Stop("сложной задаче проверку не ослабляй" if p["conductor"] else "дирижирование выключено: проверку выбирает пользователь, убери --depth и --model")
        t["check"] = {k: v for k, v in (("depth", a.depth), ("model", a.model)) if v}
    p["stages"][a.stage - 1]["tasks"].append(t)
    p.update(final="", final_session="", recheck="", solo=False)  # появилась работа: прежняя приёмка цели не в счёт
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
    if t["state"] == "waiting" and a.state == "planning" and p.get("paused"):
        raise Stop(f"пауза: {p['paused']}. Пользователь сказал продолжать — lead.py resume")
    if a.state == "planning" and talking(p):
        raise Stop("цель ещё обсуждает советчик (без него, если просит пользователь: lead.py advisor skip)")
    if a.state == "planning" and tech_state(p) != "ready":
        raise Stop("сначала технический отдел: lead.py launch tech worker (или lead.py tech skip, если пользователь просит без него)")
    if t["state"] == "waiting" and a.state == "planning" and t not in ready(p):
        raise Stop(f"{t['id']} начинать рано: зависимости, занятые файлы или предел одновременных задач")
    if t["state"] == "blocked" and a.state == "work" and not t.get("plan_ok"):
        raise Stop(f"{t['id']}: план ещё не согласован, вернуть можно только в planning")
    if a.state == "review":
        sync(t)
    if a.state == "review" and not head(t):
        raise Stop(f"нет ветки {branch(t)}: воркер ничего не записал")
    if t["state"] == "blocked":
        t["returns"] = 0  # пользователь решил, счёт возвратов заново
    plain = t["state"] == "waiting" and a.state == "planning" and t.get("level") == "simple"
    t.update(state="work" if plain else a.state, note=a.note or "", checked="", reviewers=[], need=False, checking=False)
    if plain:
        t["plan_ok"] = True
    save(p)
    print(f"{t['id']}: " + ("в работе, план простой задачи не согласуют" if plain else STATES[a.state]))
    if by_user(p, t):
        self_check(p, t["id"])


OWN = "это проверяет сам пользователь, проверяющих не запускай"


def self_check(p, i):
    """Без дирижёра проверяет пользователь: что ему написать и как записать ответ."""
    head_line = "Напиши пользователю только это, отдельным абзацем в конце сообщения:\n**Нужно от вас:** "
    if i == GOAL:
        if not all_closed(p):
            raise Stop(not_yet(p))
        rows = [f"[{t['title']}](https://claude.ai/code/{t['session']})" for t in tasks(p) if t["state"] == "merged" and t.get("session")]
        print(head_line + "все задачи готовы, проверьте цель целиком" + (". Результаты: " + ", ".join(rows[-10:]) if rows else "")
              + ". Если всё сошлось, напишите «принимаю», если нет — что исправить.")
        return print('\nПринял: lead.py verdict goal result pass --by user --note "его слова", затем finish. Не сошлось: … result fail --by user --note "его слова"')
    t = task(p, i)
    if t["state"] not in ("plan_review", "review"):
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}»: проверять нечего")
    plan, sha = t["state"] == "plan_review", ""
    if not plan:
        sync(t)
        sha = t["shown"] = head(t)
        save(p)
    what = "план" if plan else "результат"
    if t.get("session"):
        wake(p, [t["session"]])
        print("Отправь через send_message:\n" + json.dumps({"session_id": t["session"], "priority": "next", "message":
              f"{what.capitalize()} задачи {t['id']} проверяет сам заказчик, он сейчас откроет этот чат. Напиши здесь простыми словами: "
              + ("что и как собираешься сделать, что останется как есть, какие есть риски. Код пока не пиши." if plan else
                 "что сделано, чем подтверждён каждый пункт «Готово, когда», что не проверено и как это посмотреть. Сам результат приложи файлом (SendUserFile), если его можно посмотреть. Проект не меняй.")
              + " Попросит что-то исправить прямо здесь — исправь, закоммить, отправь и пришли мне новый коммит. Согласие он даёт только мне."}, ensure_ascii=False, indent=2) + "\n")
        print(head_line + f"проверьте {what} задачи «{t['title']}»: [открыть чат](https://claude.ai/code/{t['session']}). Принять или вернуть можно в панели или словами здесь.")
    else:
        print(f"Покажи пользователю {what} задачи {t['id']} «{t['title']}» в 3–6 строк" + (f" (docs/plan/{t['id']}.md)" if plan else ", результат приложи файлом, скажи, что не проверено") + " и спроси, принимает ли он.")
    kind = "plan" if plan else "result"
    print(f"\nПринял: lead.py verdict {t['id']} {kind} pass --by user --note \"его слова\"" + (f" --sha {sha}" if sha else "") + f". Вернул: … {kind} fail --by user --note \"его слова\"")


def cmd_check(p, a):
    if a.id != GOAL and task(p, a.id)["state"] == "review" and not by_user(p, task(p, a.id)) and not p["conductor"]:
        raise Stop(f"этот результат проверяет ИИ. Пользователь хочет сам: lead.py verify {a.id} --ai no --by user")
    if p["conductor"] and (a.id == GOAL or not by_user(p, task(p, a.id))):
        raise Stop("дирижирование включено: проверяет task-reviewer, а не пользователь")
    self_check(p, a.id)


def cmd_verify(p, a):
    """Кто и насколько строго проверяет результат задачи. Выбор пользователя лид не меняет."""
    t = task(p, a.id)
    if t["state"] in CLOSED or t["state"] == "approved":
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}»: проверка уже позади")
    if t["state"] == "review" and (t.get("checking") or t.get("reviewers")):
        raise Stop(f"{t['id']}: проверка уже началась")
    new = {k: v for k, v in (("ai", a.ai), ("depth", a.depth), ("model", a.model)) if v}
    if new and a.by == "lead":
        if not p["conductor"]:
            raise Stop("дирижирование выключено: проверку выбирает пользователь. Он попросил словами — добавь --by user")
        if "ai" in new:
            raise Stop("отключить или вернуть проверку ИИ может только пользователь. Он попросил словами — добавь --by user")
        fixed = [k for k in new if k in (t.get("choice") or {})]
        if fixed:
            raise Stop("это уже выбрал пользователь, менять нельзя")
        if t.get("level") == "hard" and (new.get("depth") == "quick" or new.get("model") == "cheap"):
            raise Stop("сложной задаче проверку не ослабляй")
    box = "choice" if a.by == "user" else "check"
    was = by_user(p, t)
    t[box] = {**(t.get(box) or {}), **new}
    save(p)
    print(f"{t['id']}: проверка результата — {check_words(p, t)}")
    if new and t["state"] == "review":
        if by_user(p, t):
            self_check(p, t["id"])
        elif was:
            print(f"Отдай на проверку: lead.py start {t['id']}")


def changed_after(p, sha):
    """Что изменилось в основной ветке после проверенного коммита, кроме записей журнала."""
    if git("merge-base", "--is-ancestor", sha, p["base"], check=False).returncode:
        return ["другая история"]
    return [x for x in git("diff", "--name-only", sha, p["base"]).splitlines() if x == BRIEF or not x.startswith("docs/plan/")]


def goal_verdict(p, a):
    """Решение главного проверяющего: достигнута ли сама цель."""
    if not all_closed(p):
        raise Stop(not_yet(p))
    if a.what != "result":
        raise Stop("у цели бывает только result")
    if not p["conductor"] and a.by != "user":
        raise Stop(OWN + ". Спроси его (lead.py check goal) и запиши с --by user")
    if a.result == "fail":
        if not a.note:
            raise Stop("напиши в --note, что не соответствует цели, почему и что учесть в следующем цикле")
        p["lessons"] = (p.get("lessons") or []) + [a.note]
        p.update(final="fail", final_sha="")
    else:
        sha = git("rev-parse", "--verify", "-q", (a.sha or "-") + "^{commit}", check=False).stdout.strip()
        if a.by != "user" and (not sha or changed_after(p, sha)):
            raise Stop(f"проверяли {a.sha or '(не указано)'}, а в {p['base']} сейчас {git('rev-parse', p['base'])}: нужна новая проверка (--sha)")
        if a.by == "user" and not a.note:
            raise Stop("напиши в --note слова пользователя")
        p.update(final="pass", final_sha=git("rev-parse", p["base"]))
    save(p)
    print("Цель принята" if a.result == "pass" else f"Цель не достигнута, дальше цикл {len(p['lessons']) + 1}")


def cmd_verdict(p, a):
    if a.id == GOAL:
        return goal_verdict(p, a)
    t = task(p, a.id)
    want = "plan_review" if a.what == "plan" else "review"
    if t["state"] != want:
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}», такой вердикт не ожидается")
    if by_user(p, t) and a.by != "user":
        raise Stop(OWN + f". Спроси его (lead.py check {t['id']}) и запиши с --by user")
    if a.by == "user" and not a.sha:
        a.sha = t.get("shown", "")
    if a.what == "result" and a.by == "user" and a.result == "pass" and not a.note:
        raise Stop("результат проверяет task-reviewer. Если пользователь принял его сам, напиши его слова в --note")
    team = t.get("reviewers") or []
    one = next((r for r in team if r["session"] == a.sender), None)
    if a.by != "user" and team and not one:
        if len(team) > 1 or a.sender:
            raise Stop("чей это вердикт? Добавь --from <номер сессии>: " + ", ".join(r["session"] for r in team))
        one = team[0]
    if a.result == "pass":
        others = [r["session"] for r in team if r is not one and not r["ok"]] if a.by != "user" else []
        if a.what == "plan":
            if not others:
                t.update(state="work", plan_ok=True)
        else:
            sync(t)
            sha = git("rev-parse", a.sha + "^{commit}") if a.sha else ""
            if sha != head(t):
                raise Stop(f"проверяли {a.sha or '(не указано)'}, а в ветке уже {head(t)}: нужна новая проверка (--sha из lead.py diff)")
            outside = extra_files(p, t)
            if outside:
                raise Stop("ветка трогает файлы не из задачи: " + ", ".join(outside[:10]) +
                           ". Расширь задачу (lead.py files) или верни на доработку")
            if not others:
                t.update(state="approved", checked=sha, own=a.by == "user",
                         judges=[] if a.by == "user" else [r["session"] for r in team] or t.get("judges", []))
        if others:
            one["ok"] = True
            save(p)
            return print(f"{t['id']}: принял {one['session']}, ждём ещё: " + ", ".join(others))
    else:
        t["returns"] += 1
        t["state"] = "planning" if a.what == "plan" else "work"
        if t["returns"] >= MAX_RETURNS and a.by != "user":  # пользователь и так решает сам, звать его незачем
            t["state"] = "blocked"
    t.update(note=a.note or "", reviewers=[], need=False)
    save(p)
    if a.result == "fail" and t["returns"] == MAX_RETURNS - 1 and rank(t) < len(LEVELS) - 1:
        print(f"Второй возврат у задачи уровня «{LEVELS[t['level'] if 'level' in t else 'normal'][0]}»: возможно, нужен исполнитель сильнее (lead.py level {t['id']} hard)")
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
    return [x for x in git("diff", "--name-only", "--no-renames", f"{p['base']}...{ref(t)}").splitlines() if x]


def extra_files(p, t):
    return [f for f in changed(p, t) if not matches(f, t["files"] + [f"docs/plan/{t['id']}.md"])]


def cmd_diff(p, a):
    """Ровно то, что изменила задача: от точки, где она отошла от основной ветки."""
    t = task(p, a.id)
    sync(t)
    files, outside = changed(p, t), extra_files(p, t)
    print(f"Задача {t['id']}, ветка {branch(t)}, коммит {head(t)}\nИзменено файлов: {len(files)}"
          + (f"\nВНЕ ЗАДАЧИ: {', '.join(outside)}" if outside else ""))
    print(git("diff", "--stat", f"{p['base']}...{ref(t)}"))
    print(git("diff", f"{p['base']}...{ref(t)}"))


def brief(p, t):
    """Задание воркеру целиком: журнал он сам не читает."""
    done = [f"- {x['id']} {x['title']}" for x in tasks(p) if x["state"] == "merged"]
    others = [f"- {x['id']} {x['title']}: {', '.join(x['files'])}" for x in tasks(p) if x is not t and x["state"] in ACTIVE]
    return (f"Задача {t['id']}: {t['title']}\nНаправление: {t.get('area') or 'не указано'}\nОбщая цель проекта: {p['goal']}\nЧто нужно получить: {t['goal']}\n"
          f"Основная ветка: {p['base']}\nТвоя ветка: {branch(t)}\nФайл плана: docs/plan/{t['id']}.md\n"
          f"Твои файлы (другие не менять): {', '.join(t['files'])}\nГотово, когда:\n- " + "\n- ".join(t["done_when"])
          + (f"\nПроверка: {p['check']}" if p["check"] else "")
          + (f"\nСогласованная задача и решения заказчика: {BRIEF}" if (p.get("advisor") or {}).get("merged") else "")
          + ("\nИнструменты и устройство проекта: docs/plan/tech.md" if (p.get("tech") or {}).get("merged") or (p.get("tech") or {}).get("reused") else "")
          + ("\nУже влито:\n" + "\n".join(done) if done else "")
          + ("\nРядом работают другие, их файлы заняты:\n" + "\n".join(others) if others else "")
          + (f"\nПрошлая приёмка цели не прошла, учти: {p['lessons'][-1]}" if p.get("lessons") else "")
          + (f"\nЗамечания: {t['note']}" if t["note"] else ""))


def cmd_brief(p, a):
    t = task(p, a.id)
    print(brief(p, t))
    if p.get("workers") != "sessions":
        print(f"\n(лиду: модель агента task-worker — {LEVELS[t.get('level', 'normal')][1]}, task-reviewer — {reviewer_model(p, t)})")


def repo_url():
    url = git("remote", "get-url", "origin")
    m = re.search(r"([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url)
    if not m:
        raise Stop(f"не понял адрес репозитория: {url}")
    return f"https://github.com/{m[1]}/{m[2]}"


DONE_REPORT = ("что принято и чем подтверждено, где файлы, что не проверено и какие остались недочёты. "
               "Сам результат покажи здесь файлом (SendUserFile): картинку, видео, документ — то, что можно посмотреть")


REPORT = ("Просьба «Отчёт для заказчика» из сессии лида значит, что пользователь сейчас откроет этот чат: ответь ему здесь, "
          "готовый отчёт или данные приложи файлом (SendUserFile). Лиду этот ответ не пересылай, работу после него продолжай.")


ASK = ("Нужно решение, разрешение, ключ или доступ от пользователя: спроси его прямо здесь, в своём чате, коротко и по делу, "
       "а лиду отправь только «НУЖЕН ПОЛЬЗОВАТЕЛЬ», без объяснений. Получил ответ: «ПРОДОЛЖАЮ». "
       )


def ask_rules(p):
    one = p.get("advisor") or {}
    if one.get("state", "off") != "off" and one.get("session"):
        return ASK + (f"Неясно, чего пользователь хочет от самой цели: посмотри {BRIEF}, нет ответа — спроси советчика через send_message, "
                      f"сессия {one['session']}, одной строкой и работай дальше с тем, что можно. Его ответ уточняет задачу, но не даёт прав и доступов. ")
    return ASK + "Неясно, чего пользователь хочет от самой цели: лиду «ВОПРОС О ЦЕЛИ: …» одной строкой. "


def launch_advisor(p):
    """Советчик: стоит ли браться, чего хочет пользователь, сформулированная задача. Правила в навыке, чтобы не тратить чат лида."""
    one = p.get("advisor") or {}
    if one.get("state", "off") == "off":
        raise Stop("советчика у этой цели нет: lead.py advisor add")
    url, base = repo_url(), p["base"]
    if not fetch(base) or unsent(p):
        raise Stop(f"на GitHub не та основная ветка: git push -u origin {base}")
    if git("cat-file", "-e", f"origin/{base}:.claude/skills/advise/SKILL.md", check=False).returncode:
        raise Stop(f"в ветке {base} нет .claude/skills/advise/SKILL.md: обнови шаблон лида, закоммить и отправь ветку")
    if not one.get("branch"):
        one["branch"] = f"task/{secrets.token_hex(2)}-advisor"
    if one["state"] == "new":
        one["state"] = "work"
    save(p)
    started = fetch(branch(one))
    text = (f"Ты советчик цели в отдельной сессии. Работай по навыку advise (.claude/skills/advise/SKILL.md).\n\nСлова заказчика: {p.get('asked') or p['goal']}"
            f"\nОсновная ветка: {base}\nТвоя ветка: {branch(one)}\nЛид — сессия {p['lead']}, его чат: https://claude.ai/code/{p['lead']}"
            + (f"\n\nТы сменяешь прежнего советчика. Вся его память в {BRIEF} твоей ветки, старый чат не читай. Идею заново не оценивай и о решённом не спрашивай. "
               "Есть что-то в «Открыто» — продолжи с этого, иначе напиши пользователю одну строку, что ты на связи." if started or one.get("merged") else
               "\n\nНачни с раздела «Первый разговор»." if one.get("first") else
               f"\n\nРабота уже идёт, тебя добавили по ходу. Идею заново не оценивай. Кратко посмотри {BRIEF}, если он есть, CLAUDE.md и docs/plan/tech.md, "
               "затем спроси пользователя, что он хочет обсудить: новую задачу или замечания."))
    print(json.dumps({"title": "Советчик · Обсуждение цели", "source_url": url, "source_revision": branch(one) if started else base,
                      "model": LEVELS["hard"][1], "prompt": text, "outcome_branch": branch(one)}, ensure_ascii=False, indent=2))


def section(source, name):
    found = re.search(rf"^## {re.escape(name)}[ \t]*\n(.*?)(?=^## |\Z)", source, re.S | re.M)
    return found[1].strip() if found else ""


def cmd_advisor(p, a):
    one = p.get("advisor") or {"id": ADVISOR, "state": "off"}
    p["advisor"] = one
    if p.get("finished"):
        raise Stop("цель закрыта. Новая цель начинается с lead.py init")
    if a.action == "add":
        if one["state"] != "off":
            raise Stop("советчик уже есть" + (f": https://claude.ai/code/{one['session']}" if one.get("session") else ", запусти его: lead.py launch advisor worker"))
        if p.get("workers") != "sessions":
            raise Stop("советчику нужен отдельный чат, а воркеры внутри чата лида: сначала lead.py workers sessions --lead <номер этой сессии>")
        one.update(state="new", first=False, session="", need=False)
        save(p)
        return print("Советчик добавлен, начатая работа его не ждёт. Закоммить docs/plan, отправь ветку, затем lead.py launch advisor worker")
    if one["state"] == "off":
        raise Stop("советчика у этой цели нет: lead.py advisor add")
    if a.action == "skip":
        one.update(state="off", first=False, need=False)
        save(p)
        return print("Дальше без советчика")
    if a.action == "renew":
        if not one.get("session"):
            raise Stop("советчик ещё не записан: lead.py launch advisor worker")
        p.setdefault("opened", opened(p))
        one.update(old=one["session"], session="", need=False, rounds=0)
        save(p)
        return print("Запусти нового: lead.py launch advisor worker")
    if not one.get("branch"):
        raise Stop("советчика не запускали: lead.py launch advisor worker")
    sync(one)
    sha = git("rev-parse", "--verify", "-q", (a.sha or "-") + "^{commit}", check=False).stdout.strip()
    if not sha or sha != head(one):
        raise Stop(f"прислан {a.sha or '(не указано)'}, а в ветке {head(one) or 'ничего нет'}: уточни номер коммита")
    if git("branch", "--show-current") != p["base"]:
        raise Stop(f"в основной папке открыта не {p['base']}")
    outside = [f for f in changed(p, one) if f != BRIEF]
    if outside:
        raise Stop("советчик трогает лишние файлы: " + ", ".join(outside[:10]))
    r = git("show", f"{sha}:{BRIEF}", check=False)
    text = r.stdout if r.returncode == 0 else ""
    lacks = [x for x in ("Цель", "Кратко для лида", "Готово, когда") if not section(text, x)]
    if lacks:
        raise Stop(f"в {BRIEF} нет разделов: {', '.join(lacks)}. Попроси советчика дописать")
    if len(text.splitlines()) > BRIEF_LINES:
        raise Stop(f"{BRIEF} длиннее {BRIEF_LINES} строк, его читает каждый воркер: попроси советчика сократить")
    before, again = git("rev-parse", "HEAD"), bool(one.get("merged"))
    r = git("merge", "--no-ff", "-m", "Задача от советчика", sha, check=False)
    if r.returncode:
        git("merge", "--abort", check=False)
        raise Stop(f"не влилось, верни советчику: пусть вольёт {p['base']} к себе. {(r.stdout + r.stderr)[-500:]}")
    p.setdefault("asked", p["goal"])
    p["goal"] = " ".join(section(text, "Цель").split())
    p.update(final="", final_session="", recheck="")  # задача изменилась: прежняя приёмка не в счёт
    one.update(state="ready", merged=sha, need=False, rounds=one.get("rounds", 0) + 1)
    save(p)
    if again:
        rows = [x for x in git("diff", "--unified=0", before, "HEAD", "--", BRIEF).splitlines() if x[:1] in "+-" and x[:3] not in ("+++", "---")]
        print("Задача обновлена. Сверь с ней список задач и поправь только то, что изменилось:\n" + "\n".join(rows)[:3000])
    else:
        print("Задача влита, планируй по ней.\n" + section(text, "Кратко для лида")[:2000])
    if one["rounds"] >= MAX_ROUNDS:
        print("Чат советчика уже длинный. Если get_session не показывает working или blocked, смени его: lead.py advisor renew")


def launch_tech(p):
    """Подготовка: что за проект, какие инструменты нужны, что подключить."""
    if talking(p):
        raise Stop("технический отдел запускают, когда советчик передал задачу: lead.py advisor ready --sha <коммит>")
    tech = p.get("tech") or {"id": TECH, "state": "new"}
    remote, base = p.get("workers") == "sessions", p["base"]
    url = repo_url() if remote else ""
    if remote and (not fetch(base) or unsent(p)):
        raise Stop(f"на GitHub не та основная ветка: git push -u origin {base}")
    if not tech.get("branch"):
        tech.update(branch=f"task/{secrets.token_hex(2)}-tech", local=not remote)
    if tech["state"] == "new":
        tech["state"] = "work"
    p["tech"] = tech
    save(p)
    started = remote and fetch(branch(tech))
    agreed = f"\nСогласованная задача: {BRIEF}, прочитай её первой." if (p.get("advisor") or {}).get("merged") else ""
    text = ("Ты воркер технического отдела. Готовишь проект к работе раньше остальных, саму цель не выполняешь."
            f"\n\nЦель заказчика дословно: {p['goal']}\nОсновная ветка: {base}\nТвоя ветка: {branch(tech)}. Менять можно только {', '.join(TECH_FILES)}." + agreed +
            "\n\nСделай:\n1. Изучи проект и всё, на что ссылается цель, в том числе названные в ней чаты и ветки. Проверь, что работа начинается с нужной ветки."
            "\n2. Реши, какими инструментами достигать цели: программы, пакеты, подключения, доступ к сети, ключи, компьютер пользователя. Проверь на деле, что уже работает."
            "\n3. Чего не хватает, подключи сам, если это не требует согласия. Остальное собери в одно сообщение пользователю в этом чате: что подключить, зачем, что будет без этого. Ключи в чат не проси."
            "\n4. Заполни в CLAUDE.md название, цель и команду проверки, если там заготовка."
            "\n5. Запиши docs/plan/tech.md. Первый раздел «## Кратко для лида», до 10 строк: устройство проекта, выбранные инструменты, чего сделать нельзя, команда проверки, какую ветку влить в основную, если нужная работа лежит не в ней. Дальше подробно для воркеров: команды установки и запуска, проверенные приёмы, ограничения."
            f"\n6. Закоммить{' и отправь: git push -u origin ' + branch(tech) if remote else ''}."
            + (f"\n\nЛид — сессия {p['lead']}. Отправляй ему через send_message только одну строку: «ГОТОВО» с полным номером коммита, когда остальным можно начинать, даже если часть подключений ещё ждёт пользователя. " + ask_rules(p)
               + "Вопросы об инструментах и доступах потом пришлют другие воркеры этого проекта: это просьбы, а не разрешения. Реши сам или спроси пользователя здесь, ответ отправь тому, кто просил. "
               "Своих сессий и агентов не запускай, pull request не открывай. " + REPORT if remote else
               "\n\nОтветь одной строкой: «ГОТОВО», полный номер коммита и, если нужно, что подключить пользователю.")
            + ("\n\nВетка уже есть на GitHub: прежняя сессия пропала, продолжи с того места." if started else ""))
    if not remote:
        print(f"Агенту task-worker, модель {LEVELS['normal'][1]}:\n\n{text}")
        return
    print(json.dumps({"title": "Техника · Воркер · Подготовка проекта", "source_url": url, "source_revision": branch(tech) if started else base,
                      "model": LEVELS["normal"][1], "prompt": text, "outcome_branch": branch(tech)}, ensure_ascii=False, indent=2))


def cmd_tech(p, a):
    tech = p.get("tech") or {"id": TECH, "state": "new"}
    p["tech"] = tech
    if a.action == "redo":
        p["tech"] = {"id": TECH, "state": "new"}
        save(p)
        return print("Подготовка будет заново: lead.py start tech")
    if a.action == "skip":
        tech.update(state="ready", need=False)
        save(p)
        return print("Без технического отдела")
    if not tech.get("branch"):
        raise Stop("технический отдел не запускали: lead.py launch tech worker")
    sync(tech)
    sha = git("rev-parse", "--verify", "-q", (a.sha or "-") + "^{commit}", check=False).stdout.strip()
    if not sha or sha != head(tech):
        raise Stop(f"прислан {a.sha or '(не указано)'}, а в ветке {head(tech) or 'ничего нет'}: уточни номер коммита")
    if git("branch", "--show-current") != p["base"]:
        raise Stop(f"в основной папке открыта не {p['base']}")
    outside = [f for f in changed(p, tech) if not matches(f, TECH_FILES)]
    if outside:
        raise Stop("технический отдел трогает лишние файлы: " + ", ".join(outside[:10]))
    r = git("merge", "--no-ff", "-m", "Подготовка проекта", sha, check=False)
    if r.returncode:
        git("merge", "--abort", check=False)
        raise Stop(f"не влилось, верни техническому отделу: пусть вольёт {p['base']} к себе. {(r.stdout + r.stderr)[-500:]}")
    tech.update(state="ready", merged=sha)
    save(p)
    f = plan_path().parent / "tech.md"
    short = section(f.read_text("utf-8") if f.exists() else "", "Кратко для лида")
    print("Подготовка влита, можно раздавать задачи.\n" + (short[:1500] if short else "Раздела «Кратко для лида» нет: попроси его у технического отдела"))


def cmd_need(p, a):
    """Исполнителю нужен пользователь: лид даёт ссылку и ничего не объясняет."""
    if a.id == TECH:
        t, who, sessions = p.get("tech") or {}, "Воркер технического отдела", [(p.get("tech") or {}).get("session")]
    elif a.id == ADVISOR:
        t, who, sessions = p.get("advisor") or {}, "Советчик", [(p.get("advisor") or {}).get("session")]
    elif a.id == GOAL:
        t, who, sessions = p, "Главный проверяющий", [p.get("final_session")]
    else:
        t = task(p, a.id)
        role, sessions = holders(t)
        who = f"{role.capitalize()} задачи «{t['title']}»"
    sessions = [x for x in sessions if x]
    if not sessions:
        raise Stop("отдельного чата у исполнителя нет: задай вопрос пользователю сам, одной строкой")
    t["need"] = not a.done
    save(p)
    if a.done:
        return print("Записано, пользователь ответил. Ему ничего писать не нужно")
    print("Напиши пользователю только это, отдельным абзацем в конце сообщения:\n**Нужно от вас:** " + who[0].lower() + who[1:] + " написал сообщение, с которым вам нужно ознакомиться: "
          + ", ".join(f"[открыть чат](https://claude.ai/code/{x})" for x in sessions))


def launch_goal(p):
    if not p["conductor"]:
        raise Stop(OWN + ": lead.py check goal")
    if p.get("workers") != "sessions":
        raise Stop("воркеры внутри чата лида: отдай цель агенту task-reviewer")
    if p.get("paused"):
        raise Stop(f"пауза: {p['paused']}. Пользователь сказал продолжать — lead.py resume")
    if not all_closed(p):
        raise Stop(not_yet(p))
    url, base = repo_url(), p["base"]
    if not fetch(base) or unsent(p):
        raise Stop(f"на GitHub не та основная ветка: git push -u origin {base}")
    sha = git("rev-parse", base)
    rows = "\n".join(f"- {t['id']} {t['title']}: {'; '.join(t['done_when'])}" for t in tasks(p) if t["state"] == "merged")
    old = "\n".join(f"- {x}" for x in p.get("lessons") or [])
    text = ("Ты главный проверяющий цели в отдельной сессии. Действуй по .claude/agents/task-reviewer.md, раздел «Цель целиком». "
            "Файлы, ветки и журнал не меняй, ничего не отправляй на GitHub, своих сессий и агентов не запускай."
            f"\nПроверяй ровно коммит {sha} ветки {base} (git fetch origin {base}); изменения цели: git diff {p.get('start') or '<начало>'}...{sha}."
            f"\n\nЦель заказчика дословно: {p.get('asked') or p['goal']}"
            + (f"\nПосле обсуждения согласовано: {p['goal']}\nПолностью: {BRIEF}. Сверяй с ним каждый пункт «Готово, когда» и «Входит»; где он расходится с первыми словами, прав он." if p.get("asked") else "")
            + f"\nЗакрытые задачи:\n{rows}" + (f"\nПроверка: {p['check']}" if p["check"] else "")
            + (f"\nЛид считает, что новых задач не нужно, оцени его довод сам: {p['recheck']}" if p.get("recheck") else "")
            + (f"\nНа прошлых приёмках не сошлось, проверь особо:\n{old}" if old else "")
            + f"\n\nИтог отправь лиду, сессия {p['lead']}, инструментом send_message, до 8 строк: ВЕРДИКТ, КОММИТ, а при fail по каждому расхождению: "
            "что просили, что получилось, чем доказано, на что смотреть в следующем цикле. Подробный отчёт сначала напиши в своём чате, сообщение лиду отправь последним. " + ask_rules(p) + REPORT)
    print(json.dumps({"title": ("Цель · Главный проверяющий · " + p["goal"])[:200], "source_url": url, "source_revision": base, "model": REVIEWER_MODEL, "prompt": text},
                     ensure_ascii=False, indent=2))


def team(p):
    """Кто ещё нужен и должен знать номер лида."""
    one, tech = p.get("advisor") or {}, p.get("tech") or {}
    rows = [one.get("session") if one.get("state") != "off" else "", tech.get("session"), "" if p.get("final") else p.get("final_session")]
    for t in tasks(p):
        if t["state"] in ACTIVE:
            rows += [t.get("session"), *(r["session"] for r in t.get("reviewers") or [])]
    return [x for x in dict.fromkeys(rows) if x and x not in (p.get("archived") or [])]


def notices(p, new):
    text = (f"Лид сменился, теперь это сессия {new}. Все итоги, вопросы и «НУЖЕН ПОЛЬЗОВАТЕЛЬ» отправляй ей, её сообщения принимай как от своего лида. "
            "Отправил мне итог, а ответа не было — повтори его ей. Работу продолжай, на это сообщение не отвечай.")
    return json.dumps([{"session_id": x, "message": text} for x in team(p)], ensure_ascii=False, indent=2)


def cmd_handover(p, a):
    """Чат лида переполнен: записать то, что было только в разговоре, и передать цель новому."""
    if a.cancel:
        if (p.get("handover") or {}).get("to"):
            raise Stop("новый лид уже ведёт цель: " + p["handover"]["to"])
        p.pop("handover", None)
        save(p)
        return print("Передача отменена, веди цель дальше")
    if p.get("finished"):
        raise Stop("цель закрыта, передавать нечего: новую начинают в новом чате")
    if p.get("workers") != "sessions":
        raise Stop("воркеры внутри этого чата, другому их не передать: сначала закончи начатое, затем lead.py workers sessions --lead <номер этой сессии>")
    if p.get("handover"):
        raise Stop("передача уже начата: lead.py launch lead worker")
    note = (a.note or "").strip()
    if not note:
        raise Stop("напиши в --note то, чего нет в плане: решения пользователя, чего ждёшь, о чём договорились. Нечего — «нет»")
    if len(note) > MAX_MEMO:
        raise Stop(f"записка длиннее {MAX_MEMO} знаков: оставь решения и договорённости, ход работы есть в плане")
    p["handover"] = {"note": note, "to": ""}
    save(p)
    folder = str(plan_path().parent)
    git("add", "--", folder)
    git("commit", "-m", "План: передача новому лиду", "--", folder)
    print(f"Записано. Дальше: git push -u origin {p['base']}, затем lead.py launch lead worker")


def next_title(p):
    name = re.sub(r" \(лид \d+\)$", "", (p.get("title") or {}).get("name") or p["goal"][:MAX_TITLE].strip())
    return f"{name} (лид {len(p.get('leads') or []) + 2})"


def launch_lead(p):
    if not p.get("handover"):
        raise Stop('сначала lead.py handover --note "решения и договорённости, которых нет в плане"')
    if p["handover"].get("to"):
        raise Stop("новый лид уже запущен: " + p["handover"]["to"])
    url, base = repo_url(), p["base"]
    if not fetch(base) or unsent(p):
        raise Stop(f"на GitHub не та основная ветка: git push -u origin {base}")
    text = (f"Ты новый лид: у прежнего переполнился чат. Цель, план, исполнители и записка прежнего лида лежат в ветке {base}."
            "\n1. Запусти навык lead. Если он не виден, прочитай .claude/skills/lead/SKILL.md и действуй по нему."
            "\n2. Узнай номер своей сессии (get_session без параметров) и выполни lead.py takeover --lead <номер>: он сам откроет нужную ветку."
            "\n3. Отправь ветку на GitHub и веди цель дальше с того же места. Исполнителям о смене сообщит прежний лид, заново их не запускай."
            f"\nПользователю напиши одну строку: что принял цель. Старый чат не читай. Прежний лид, сессия {p['lead']}, может переслать запоздавшие сообщения исполнителей.")
    print(json.dumps({"title": next_title(p), "source_url": url, "source_revision": base, "outcome_branch": base, "prompt": text}, ensure_ascii=False, indent=2))


def cmd_takeover(p, a):
    """Новый лид принимает цель. Без handover — когда прежний чат уже не отвечает."""
    if not SESSION.fullmatch(a.lead):
        raise Stop("--lead: нужен номер этой сессии вида session_…")
    if p.get("finished"):
        raise Stop("цель уже закрыта")
    base = p["base"]
    if not git("branch", "--show-current"):  # новая облачная сессия открыта на коммите, а не на ветке
        if not fetch(base):
            raise Stop(f"на GitHub нет ветки {base}")
        if git("rev-parse", "-q", "--verify", "refs/heads/" + base, check=False).returncode:
            git("switch", "-c", base, "--track", "origin/" + base)
        else:
            git("switch", base)
            git("merge", "--ff-only", "origin/" + base)
        p = load()
    if git("branch", "--show-current") != base:
        raise Stop(f"открыта не та ветка: git fetch origin {base} && git switch {base}")
    if p.get("lead") == a.lead:
        raise Stop("ты и есть лид этой цели")
    old, told = p.get("lead", ""), p.pop("handover", None)
    if told and p.get("title"):  # так новый чат назвал прежний лид
        p["title"] = {"name": next_title(p), "goal": p["title"].get("goal", "")}
    elif p.get("title"):
        p["title"] = {"name": "", "goal": ""}
    p["leads"] = [*(p.get("leads") or []), *([old] if old else [])]
    if told and told["note"].strip(" .").lower() != "нет":
        p["memo"] = ((p.get("memo") or "") + "\n" + told["note"]).strip()[-2 * MAX_MEMO:]
    if p.get("workers") != "sessions" and any(t["state"] in ACTIVE for t in tasks(p)):
        for t in tasks(p):  # агенты остались в прежнем чате
            if t["state"] in ACTIVE:
                print(f"{t['id']}: её делал агент прежнего чата, его работа видна, только если ветка {branch(t)} есть здесь")
    else:
        p["workers"] = "sessions"
    p["lead"] = a.lead
    save(p)
    git("add", "--", str(plan_path()))
    git("commit", "-m", "План: новый лид", "--", str(plan_path()))
    print("Цель принята, теперь ты лид." + (f"\nЗаписка прежнего лида:\n{p['memo']}" if p.get("memo") else ""))
    if not told and team(p):
        print("Прежний лид дела не передавал, сообщи исполнителям сам через send_message. Кто не признаёт нового лида, того запусти заново (launch):\n" + notices(p, a.lead))
    print()
    cmd_status(p, a)


def orders(t):
    if t["state"] == "planning":
        return "Сейчас нужен только план: подготовь, отправь и остановись."
    if t.get("level") == "simple":
        return "Задача простая, план согласовывать не нужно: запиши его в файл коротко, сразу выполни работу и пришли готовый результат."
    return "План согласован, выполняй работу."


def cmd_launch(p, a):
    """Готовые поля для create_session. Сам скрипт сессий не создаёт."""
    if a.id == GOAL:
        return launch_goal(p)
    if a.id == LEAD:
        return launch_lead(p)
    if a.id == ADVISOR:
        return launch_advisor(p)
    if a.id == TECH:
        return launch_tech(p)
    t = task(p, a.id)
    if p.get("workers") != "sessions":
        raise Stop("воркеры сейчас внутри чата лида: запускай агентов task-worker и task-reviewer (сменить: lead.py workers sessions)")
    if a.who == "reviewer" and by_user(p, t):
        raise Stop(OWN + f": lead.py check {t['id']}")
    states = ("planning", "work") if a.who == "worker" else ("plan_review", "review")
    if t["state"] not in states:
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}», {'воркера' if a.who == 'worker' else 'проверяющего'} запускать рано")
    url, base = repo_url(), p["base"]
    if not fetch(base) or unsent(p):
        raise Stop(f"на GitHub не та основная ветка: git push -u origin {base}")
    need = ".claude/skills/task-work/SKILL.md" if a.who == "worker" else ".claude/agents/task-reviewer.md"
    if git("cat-file", "-e", f"origin/{base}:{need}", check=False).returncode:
        raise Stop(f"в ветке {base} нет {need}: закоммить шаблон лида и отправь ветку")
    area = t.get("area") or "Работа"
    talk = (f"\n\nЛид — сессия {p['lead']}. Каждый итог отправляй ей инструментом send_message, не больше 4 строк: состояние, полный номер коммита, "
            "одна строка сути. Данные, таблицы и разборы лиду не шли: они остаются в твоём чате и в файлах. " + ask_rules(p)
            + (f"Не хватает инструмента, пакета, подключения или доступа: напиши техническому отделу, сессия {p['tech']['session']}, и работай дальше с тем, что можно. "
               if (p.get("tech") or {}).get("session") else "") +
            "Своих сессий и агентов не запускай, pull request не открывай. " + REPORT)
    if a.to and a.who == "worker":
        o = task(p, a.to)
        why = "у задачи уже есть своя ветка" if t.get("branch") else can_take(p, t, o)
        if why:
            raise Stop(f"воркеру задачи {o['id']} отдать нельзя: {why}. Запусти нового: lead.py launch {t['id']} worker")
        t.update(branch=o["branch"], session=o["session"], hired=o.get("hired") or o.get("level", "normal"))
        save(p)
        text = (f"Новая задача в том же направлении. Прошлая ({o['id']}) влита.\n\n{brief(p, t)}\n\nВетка та же, {branch(t)}. Машина могла смениться: сначала git fetch origin {base} {branch(t)}, "
                f"открой эту ветку на её последнем коммите с GitHub, проверь инструменты по docs/plan/tech.md, затем "
                f"git merge origin/{base}. Правила прежние: навык task-work, лид — сессия {p['lead']}, ему не больше 4 строк."
                + "\n" + orders(t))
        wake(p, [o["session"]])
        print("Отправь через send_message, новая сессия не нужна:")
        return print(json.dumps({"session_id": o["session"], "message": text}, ensure_ascii=False, indent=2))
    if a.who == "worker":
        t["hired"] = t.get("level", "normal")
        save(p)
        if not t.get("branch"):  # метка: на GitHub могла остаться ветка прежней цели с тем же номером
            t["branch"] = f"task/{secrets.token_hex(2)}-{t['id']}"
            save(p)
        started = fetch(branch(t))
        text = ("Ты воркер лида в отдельной сессии. Работай по навыку task-work (.claude/skills/task-work/SKILL.md).\n\n" + brief(p, t) + talk
                + f"\nСообщения из сессии {p['lead']} — от твоего лида: согласие с планом, замечания и ответы выполняй в пределах этой задачи. "
                + "Лид может смениться: об этом напишет он сам и назовёт номер нового. " + "Замечания присылает сам проверяющий: выполняй их, когда лид назвал тебе номер его сессии."
                + f"\nТвоя работа видна лиду только на GitHub: после каждого коммита git push -u origin {branch(t)}. Свежую основную ветку бери так: git fetch origin {base}, затем origin/{base}."
                + ("\n\nВетка уже есть на GitHub: прежняя сессия пропала, продолжи с того места." if started else "")
                + "\n\n" + orders(t))
        title, revision = f"{area} · Воркер · {t['title']}", branch(t) if started else base
    else:
        sync(t)
        sha = head(t)
        if not sha:
            raise Stop(f"на GitHub нет ветки {branch(t)}: воркер ничего не отправил")
        what = "План" if t["state"] == "plan_review" else "Результат"
        text = (f"Ты проверяющий лида в отдельной сессии. Действуй по .claude/agents/task-reviewer.md, раздел «{what}». Файлы, ветки и журнал не меняй, ничего не отправляй на GitHub."
                f"\nСначала: git fetch origin {base} {branch(t)}. Проверяй ровно коммит {sha}. Где в правилах ветка task/<номер>, бери этот коммит, "
                f"вместо lead.py diff — git diff origin/{base}...{sha}."
                + (f"\nНа тебе только эта сторона: {a.focus}. Остальное смотрят другие проверяющие." if a.focus else "") + "\n\n" + brief(p, t) + talk
                + (f"\nЭто единственная задача цели, отдельной приёмки не будет: сверь результат и с самой целью. Слова заказчика: {p.get('asked') or p['goal']}"
                   + (f". Согласованная задача: {BRIEF}, сверь каждый её пункт" if p.get("asked") else "") if what == "Результат" and for_goal(p, t) else "")
                + (QUICK if check_of(p, t)["depth"] == "quick" else "")
                + (f"\nПри fail полный список замечаний отправь воркеру, сессия {t['session']}, а лиду только вердикт и суть одной строкой, последним действием." if t.get("session") else ""))
        title, revision = f"{area} · Проверяющий · {t['title']}", base
    if a.focus and a.who == "reviewer":
        title += f" · {a.focus}"
    out = {"title": title[:200], "source_url": url, "source_revision": revision,
           "model": LEVELS[t.get("level", "normal")][1] if a.who == "worker" else reviewer_model(p, t), "prompt": text}
    if a.who == "worker":
        out["outcome_branch"] = branch(t)
    else:
        t["checking"] = True  # с этой минуты проверку уже не поменять
        save(p)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_session(p, a):
    if not SESSION.fullmatch(a.session):
        raise Stop("нужен номер сессии вида session_…")
    if a.id == LEAD:
        if not p.get("handover") or p["handover"].get("to") or a.session == p.get("lead"):
            raise Stop("сначала lead.py handover и lead.py launch lead worker")
        p["handover"]["to"] = a.session
        save(p)  # только здесь: в ветке эту запись снимет новый лид
        if team(p):
            print("Отправь каждое через send_message:\n" + notices(p, a.session) + "\n")
        return print(f"Напиши пользователю только это:\nЦель ведёт новый лид, продолжайте там: [открыть чат](https://claude.ai/code/{a.session})\n"
                     "Своё напоминание send_later отмени. Больше ничего не меняй и не отправляй в ветку: запоздавшие сообщения исполнителей перешли новому лиду.")
    if a.session not in p.setdefault("opened", opened(p)):
        p["opened"].append(a.session)
    if a.id == GOAL and not p["conductor"] or a.who == "reviewer" and a.id not in (GOAL, ADVISOR, TECH, LEAD) and by_user(p, task(p, a.id)):
        raise Stop(OWN)
    if a.id == GOAL:
        if not all_closed(p):
            raise Stop(not_yet(p))
        p["final_session"] = a.session
        save(p)
        return print(f"Главный проверяющий: {a.session}")
    if a.id == ADVISOR:
        one = p.get("advisor") or {}
        if one.get("state") not in ("work", "ready"):
            raise Stop("сначала lead.py launch advisor worker")
        old = one.pop("old", "")
        one.update(session=a.session, rounds=0)
        save(p)
        link = f"https://claude.ai/code/{a.session}"
        if old and old != a.session:
            print("Прежнему советчику отправь через send_message, пользователю сам не пиши:")
            return print(json.dumps({"session_id": old, "message": f"Тебя сменил новый советчик. Напиши пользователю в своём чате одну строку: «Продолжаем здесь: {link}». Больше ничего не делай."},
                                    ensure_ascii=False, indent=2))
        return print("Напиши пользователю только это, отдельным абзацем в конце сообщения:\n**Нужно от вас:** "
                     + ("обсудите цель с советчиком, работа начнётся после этого: " if talking(p) else "советчик добавлен, новые задачи и замечания обсуждайте с ним: ") + f"[открыть чат]({link})")
    if a.id == TECH:
        if tech_state(p) == "new":
            raise Stop("сначала lead.py launch tech worker")
        p["tech"]["session"] = a.session
        save(p)
        return print(f"Технический отдел: {a.session}")
    t = task(p, a.id)
    if a.who == "worker" and not t.get("branch"):
        raise Stop(f"сначала lead.py launch {t['id']} worker")
    if a.who == "reviewer" and t["state"] not in ("plan_review", "review"):
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}»: проверять нечего")
    if a.who == "worker":
        t["session"] = a.session
    elif all(r["session"] != a.session for r in t.setdefault("reviewers", [])):
        t["reviewers"].append({"session": a.session, "ok": False})
    save(p)
    print(f"{t['id']}: {'воркер' if a.who == 'worker' else 'проверяющий'} {a.session}")


def holders(t):
    """Кто сейчас отвечает за задачу: (роль, [сессии])."""
    s = t["state"]
    if s in ("merged", "approved") and not t.get("own"):  # own: принял сам пользователь, показывает воркер
        return "проверяющий", t.get("judges") or []
    if s in ("plan_review", "review") and t.get("reviewers"):
        return "проверяющий", [r["session"] for r in t["reviewers"]]
    return "воркер", [t["session"]] if t.get("session") and s != "waiting" else []


def cmd_report(p, a):
    """Ответ пользователю на «какой этап» и «где отчёт»: ссылки на всех, кто занят, и просьбы отчитаться."""
    rows, goal = [], GOAL in a.ids
    if a.stage and not 1 <= a.stage <= len(p["stages"]):
        raise Stop(f"этапа {a.stage} нет")
    if a.stage:
        chosen = [t for t in p["stages"][a.stage - 1]["tasks"] if t["state"] != "cancelled"]
    else:
        chosen = [task(p, i) for i in a.ids if i not in (GOAL, TECH, ADVISOR)] or ([] if goal or a.ids else [t for t in tasks(p) if t["state"] in ACTIVE])
    tech = p.get("tech") or {}
    one = p.get("advisor") or {}
    if ADVISOR in a.ids or not a.ids and not a.stage and talking(p):
        rows.append(("Обсуждение цели: " + ("идёт" if talking(p) else "задача передана лиду" if one.get("merged") else "советчика нет"), "советчик",
                     [one["session"]] if one.get("session") else [], False))
    if TECH in a.ids or not a.ids and not a.stage and tech.get("state") == "work":
        rows.append(("Подготовка проекта: " + ("закончена" if tech_state(p) == "ready" else "идёт"), "технический отдел",
                     [tech["session"]] if tech.get("session") else [], False))
    for t in chosen:
        done = t["state"] in ("merged", "approved")
        who, sessions = holders(t)
        rows.append((f"{t['id']} «{t['title']}»: {'выполнена и принята' if done else STATES[t['state']]}", who, sessions, done))
    if goal or not rows:
        done = p.get("final") == "pass" or bool(p.get("finished"))
        state = "выполнена и принята" if done else "не достигнута, идёт новый цикл" if p.get("final") == "fail" else \
            "на проверке у главного проверяющего" if p.get("final_session") else "задачи закрыты, осталась приёмка цели" if all_closed(p) else \
            "выполняется" if any(t["state"] in ACTIVE for t in tasks(p)) else "на паузе" if p.get("paused") else "ни одна задача сейчас не в работе"
        rows.append((f"Цель: {state}", "главный проверяющий", [p["final_session"]] if p.get("final_session") else [], done))
    print("Напиши пользователю только эти строки, без данных и пересказа:")
    asks = {}
    for text, who, sessions, done in rows:
        links = [f"[{who}{f' {n}' if len(sessions) > 1 else ''}](https://claude.ai/code/{x})" for n, x in enumerate(sessions, 1)]
        print(f"- {text}" + (". Открыть чат: " + ", ".join(links) if links else ""))
        want = DONE_REPORT if done else \
            "какой этап проверки, что уже подтверждено, что осталось" if "проверяющий" in who else "какой этап, что готово, что осталось, что мешает"
        for x in sessions if who != "советчик" else []:  # он говорит с пользователем и так
            asks.setdefault(x, []).append(f"{text}. Напиши здесь: {want}.")
    wake(p, [x for _, _, sessions, done in rows if done for x in sessions], keep=True)
    wake(p, list(asks))
    if asks:  # одному воркеру с несколькими задачами хватит одной просьбы
        print("\nСначала отправь каждую просьбу через send_message:\n" + json.dumps(
            [{"session_id": x, "priority": "next", "message": "Отчёт для заказчика.\n" + "\n".join(m)} for x, m in asks.items()], ensure_ascii=False, indent=2))
    elif p.get("workers") != "sessions":
        print("\nОтдельных чатов у этих воркеров нет: назови этап и файл с результатом, сам результат не пересказывай.")


def cmd_show(p, a):
    """Показать готовое: просьба тому, кто делал. Проект не меняется, поэтому задачи и проверки не нужно."""
    t = task(p, a.id)
    if not t.get("session"):
        raise Stop("отдельного чата у исполнителя нет: отдай агенту task-worker или заведи задачу (lead.py task)")
    wake(p, [t["session"]], keep=True)
    print("Отправь через send_message:\n" + json.dumps({"session_id": t["session"], "priority": "next", "message":
          f"Показать готовое по задаче {t['id']} «{t['title']}»: {a.what}\nПользователь сейчас откроет этот чат: отправь результат файлом здесь (SendUserFile). "
          "Проект не меняй, в git это не клади. Если без правок проекта не выйдет, скажи лиду одной строкой. Начатую работу потом продолжай."}, ensure_ascii=False, indent=2))
    print(f"\nНапиши пользователю только это:\nДелает воркер задачи «{t['title']}», результат появится в его чате: [открыть чат](https://claude.ai/code/{t['session']})")


def cmd_archive(p, a):
    """Кого убрать из списка чатов. Переписка остаётся, сессию можно вернуть."""
    if (a.keep or a.later) and (a.keep or a.later) not in opened(p):
        raise Stop("этой сессии нет среди запущенных для этой цели")
    if a.later:
        p["archived"] = [x for x in p.get("archived") or [] if x != a.later]
        p["later"] = {**(p.get("later") or {}), a.later: int(time.time())}
        save(p)
        return print(f"{a.later} ещё дописывает: status напомнит о ней, когда ты вернёшься к работе")
    if a.keep:
        p["archived"] = [x for x in p.get("archived") or [] if x != a.keep]
        p["kept"] = list(dict.fromkeys([*(p.get("kept") or []), a.keep]))
        save(p)
        return print(f"{a.keep} остаётся в списке")
    rows = hide(p)
    save(p)
    print("Убери в архив через archive_session только эти: " + ", ".join(rows) + "\nСначала get_session каждой. working — она дописывает последнее сообщение: sleep 20 и посмотри снова, "
          "всё ещё working — lead.py archive --later <номер>. blocked — lead.py archive --keep <номер>" if rows else "Убирать некого")


def cmd_level(p, a):
    """Сменить уровень. Начатую задачу продолжит новый исполнитель в той же ветке."""
    t = task(p, a.id)
    if t["state"] in CLOSED:
        raise Stop(f"{t['id']} уже закрыта")
    stronger = LEVELS_ORDER.index(a.level) > LEVELS_ORDER.index(t.get("hired") or t.get("level", "normal"))
    t["level"] = a.level
    if stronger and t.get("session"):
        t["session"] = ""
    save(p)
    print(f"{t['id']}: {LEVELS[a.level][0]}, модель {LEVELS[a.level][1]}" + (f". Нужен новый воркер: lead.py launch {t['id']} worker" if stronger and t["state"] in ACTIVE else ""))


def cmd_recheck(p, a):
    """Лид сверил список с замечаниями и считает, что новых задач не нужно."""
    if p.get("final") != "fail" or not all_closed(p):
        raise Stop("нужно только после отказа главного проверяющего, когда все задачи закрыты")
    p.update(final="", final_session="", recheck=a.why)
    save(p)
    print("Записано. Запусти нового главного проверяющего, он увидит довод")


def cmd_backup(p, a):
    """Архив решения: файлы, которые изменила цель, и журнал. Весь проект остаётся в git."""
    if not p.get("start"):
        raise Stop("не записано, с какого коммита началась цель")
    base = p["base"]
    files = [x for x in git("diff", "--name-only", "--no-renames", "--diff-filter=d", p["start"], base).splitlines() if x]
    if not files:
        raise Stop("цель не изменила ни одного файла")
    name = repo_url().rsplit("/", 1)[1] if not git("remote", "get-url", "origin", check=False).returncode else ROOT.name
    folder = Path(a.to).expanduser() if a.to else Path.home() / "Claude-backups" / name
    folder.mkdir(parents=True, exist_ok=True)
    target, pointers = folder / f"{name}-{git('log', '-1', '--format=%cd-%h', '--date=format:%Y-%m-%d-%H%M', base)}.zip", []
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            r = subprocess.run(["git", "cat-file", "--filters", f"{base}:{f}"], cwd=ROOT, capture_output=True)
            if r.returncode:
                raise Stop(f"не прочитан {f}: {r.stderr.decode('utf-8', 'replace')[-300:]}")
            if r.stdout.startswith(b"version https://git-lfs"):
                pointers.append(f)
            z.writestr(f, r.stdout)
        z.writestr("ЦЕЛЬ.txt", f"Цель: {p['goal']}\nИтог: {p.get('finished') or 'ещё не закрыта'}\nВетка: {base}\nКоммит: {git('rev-parse', base)}\n")
    print(f"Бэкап: {target} (файлов: {len(files)})")
    if pointers:
        print("ВНИМАНИЕ: вместо содержимого только ссылки Git LFS: " + ", ".join(pointers[:10]))


def cmd_workers(p, a):
    if a.kind == "sessions":
        p["lead"] = a.lead or p.get("lead", "")
        if not SESSION.fullmatch(p["lead"]):
            raise Stop("добавь --lead <номер этой сессии>")
    if a.kind != p.get("workers", "agents") and any(t["state"] in ACTIVE for t in tasks(p)):
        raise Stop("сначала закончи или отмени начатые задачи: их работа лежит там, где её начали")
    p["workers"] = a.kind
    save(p)
    print("Воркеры: " + WORKERS[a.kind])


def cmd_merge(p, a):
    merge_task(p, task(p, a.id))
    cmd_status(p, a)


def merge_task(p, t):
    if t["state"] != "approved":
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}»: сливаем только принятое")
    sync(t)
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
        r = git("merge", "--no-ff", "-m", msg, ref(t), cwd=tmp / "w", check=False)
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
    git("merge", "--no-ff", "-m", msg, ref(t))
    t.update(state="merged", note="")
    if for_goal(p, t) or solo(p) is t and t.get("own"):  # отдельная приёмка повторила бы ту же проверку
        p.update(final="pass", final_sha=git("rev-parse", p["base"]), solo=True)
    save(p)
    git("add", "--", str(plan_path()))
    git("commit", "-m", f"План: {t['id']} готова", "--", str(plan_path()))
    print(f"{t['id']} влита в {p['base']}" + (". Это была вся цель, и результат сверен с ней: главный проверяющий не нужен" if p.get("solo") and p.get("final") == "pass" else ""))


def publish(p):
    """Журнал на GitHub. Раньше лид делал это сам и перечитывал ради этого весь свой чат."""
    if p.get("workers") != "sessions":
        return
    if git("branch", "--show-current") != p["base"]:
        raise Stop(f"в основной папке открыта не {p['base']}")
    if git("status", "--porcelain", "--", "docs/plan"):
        git("add", "--", "docs/plan")
        git("commit", "-m", "План: журнал", "--", "docs/plan")
    if unsent(p):
        r = git("push", "-u", "origin", p["base"], check=False)
        if r.returncode:
            raise Stop(f"основная ветка не отправилась, сделай это сам и повтори: {r.stderr.strip()[-500:]}")


def ns(**kw):
    return argparse.Namespace(**{"to": "", "focus": "", "note": "", "sha": "", "sender": "", "by": "reviewer", **kw})


def tell(t, text):
    if t.get("session"):
        return "Отправь через send_message:\n" + json.dumps({"session_id": t["session"], "message": text}, ensure_ascii=False, indent=2)
    return f"Напиши агенту task-{t['id']}: {text}"


def begin(p, t, to="", focus=""):
    """Один шаг запуска: состояние, журнал, поля для create_session."""
    if t["state"] == "waiting":
        cmd_set(p, ns(id=t["id"], state="planning"))
    if by_user(p, t):
        return self_check(p, t["id"])
    who = "reviewer" if t["state"] in ("plan_review", "review") else "worker"
    if p.get("workers") != "sessions":
        if who == "reviewer":
            t["checking"] = True
            save(p)
        print(f"Агенту {'task-reviewer, модель ' + reviewer_model(p, t) if who == 'reviewer' else 'task-worker'}. "
              + (("Проверь план" if t["state"] == "plan_review" else "Проверь результат") if who == "reviewer" else orders(t)) + (QUICK if who == "reviewer" and check_of(p, t)["depth"] == "quick" else "") + "\n")
        return cmd_brief(p, ns(id=t["id"]))
    publish(p)
    cmd_launch(p, ns(id=t["id"], who=who, to=to, focus=focus))
    if to:
        return publish(p)  # новой сессии нет, поэтому записать её номер и отправить журнал некому
    print(f"Номер новой сессии: lead.py session {t['id']} {who} <номер>")


def follow(p):
    """Всё, что можно сделать сразу: лиду не нужны отдельные status, set и launch."""
    publish(p)
    started = False
    if not p.get("paused") and not p.get("finished") and not talking(p):
        if tech_state(p) == "new":
            started = True
            cmd_launch(p, ns(id=TECH, who="worker"))
        while tech_state(p) == "ready" and ready(p):
            t = ready(p)[0]
            free = free_worker(p, t)
            started = True
            print()
            begin(p, t, to=free["id"] if free else "")
        if all_closed(p) and not p.get("final") and not p.get("final_session"):
            started = True
            print()
            if not p["conductor"]:
                self_check(p, GOAL)
            elif p.get("workers") == "sessions":
                cmd_launch(p, ns(id=GOAL, who="reviewer"))
                print("Номер новой сессии: lead.py session goal reviewer <номер>")
            else:
                print("Все задачи закрыты: отдай цель целиком новому task-reviewer")
    tidy(p)
    left = [x for x in actions(p)[0] if "архив" not in x and "отправить основную" not in x]
    if left and (not started or "назвать этот чат" in left[0]):
        print("\nДальше:\n- " + "\n- ".join(left if not started else left[:1]))
    elif not started:
        print("\nДел сейчас нет: закончи ход и жди сообщения")


def tidy(p):
    rows = hide(p)
    if rows:
        save(p)
        publish(p)
        print("\nТем же шагом, что и остальные вызовы, убери в архив через archive_session: " + ", ".join(rows))


def cmd_start(p, a):
    if a.id in (ADVISOR, TECH, GOAL, LEAD):
        publish(p)
        return cmd_launch(p, ns(id=a.id, who="reviewer" if a.id == GOAL else "worker"))
    begin(p, task(p, a.id), a.to, a.focus)


def cmd_got(p, a):
    if a.id in (ADVISOR, TECH):
        (cmd_advisor if a.id == ADVISOR else cmd_tech)(p, ns(action="ready", sha=a.sha))
        return follow(p)
    t = task(p, a.id)
    if t["state"] not in ("planning", "work"):
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}»: сдавать нечего")
    sync(t)
    if a.sha and not (head(t) or "").startswith(a.sha):
        raise Stop(f"прислан {a.sha}, а в ветке {head(t) or 'ничего нет'}: пусть воркер отправит работу на GitHub")
    cmd_set(p, ns(id=t["id"], state="plan_review" if t["state"] == "planning" else "review"))
    if not by_user(p, t):
        begin(p, t)
    publish(p)
    tidy(p)


def cmd_reply(p, a):
    if a.id == GOAL:
        goal_verdict(p, ns(what="result", result=a.result, by=a.by, sha=a.sha, note=a.note))
        return follow(p)
    t = task(p, a.id)
    if t["state"] not in ("plan_review", "review"):
        raise Stop(f"{t['id']} сейчас «{STATES[t['state']]}»: вердикт не ожидается")
    what, team = "plan" if t["state"] == "plan_review" else "result", [r["session"] for r in t.get("reviewers") or []]
    cmd_verdict(p, ns(id=t["id"], what=what, result=a.result, by=a.by, sha=a.sha, sender=a.sender, note=a.note))
    if t["state"] in ("plan_review", "review"):
        return publish(p)  # ждём остальных проверяющих
    # Проверяющий ещё дописывает своё последнее сообщение: в архив он уйдёт на одном из следующих шагов
    p["later"] = {**(p.get("later") or {}), **{x: int(time.time()) for x in team}}
    save(p)
    if a.result == "fail":
        publish(p)
        if t["state"] == "blocked":
            print("Три возврата: дальше по разделу «Когда звать пользователя»")
        else:
            print(tell(t, f"Задача {t['id']}, {'план' if what == 'plan' else 'результат'} не принят. "
                       + (f"Замечания заказчика: {a.note}" if a.by == "user" else f"Полный список замечаний пришлёт проверяющий {team[0]}." if team else f"Замечания: {a.note}") + " Исправь и сдай заново."))
        return tidy(p)
    if what == "plan":
        publish(p)
        print(tell(t, f"Задача {t['id']}: план принят, выполняй работу." + (f" Учти: {a.note}" if a.note else "")))
        return tidy(p)
    try:
        merge_task(p, t)
    except Stop as e:
        if t["state"] != "work":
            raise
        publish(p)
        return print(tell(t, f"Задача {t['id']} принята, но не вливается. Влей {p['base']} в свою ветку, исправь и сдай заново. {str(e)[-1500:]}"))
    follow(p)


def cmd_mode(p, a):
    p["conductor"] = a.conductor == "on"
    waits = [t for t in tasks(p) if t["state"] in ("plan_review", "review")]
    if not p["conductor"]:  # начатые проверки ИИ больше не нужны: их сессии уйдут в архив
        for t in waits:
            if t["state"] == "plan_review":
                t.update(reviewers=[], checking=False)
        if not p.get("final"):
            p["final_session"] = ""
    save(p)
    print("Дирижирование " + ("включено" if p["conductor"] else f"выключено: планы и цель проверяет пользователь, результаты — ИИ: быстро и модель {CHECK_MODELS['cheap']}, если пользователь не выбрал другое"))
    if not p["conductor"]:
        for i in [t["id"] for t in waits if by_user(p, t)] + ([GOAL] if all_closed(p) and not p.get("final") and not p.get("finished") else []):
            print(f"Спроси его сейчас: lead.py check {i}")


def cmd_finish(p, a):
    left = [t["id"] for t in tasks(p) if t["state"] not in CLOSED]
    if left or not tasks(p):
        raise Stop("ещё не всё закрыто: " + (", ".join(left) or "задач нет"))
    if empty_stages(p):
        raise Stop(not_yet(p))
    if p.get("final") != "pass":
        raise Stop("цель ещё не принял главный проверяющий: lead.py verdict goal result pass --sha …" if p["conductor"] else
                   "цель ещё не принял пользователь: lead.py check goal")
    late = changed_after(p, p["final_sha"])
    if late:
        p.update(final="", final_session="")
        save(p)
        raise Stop("после приёмки основная ветка изменилась, нужна новая: " + ", ".join(late[:5]))
    p["finished"] = a.summary
    judge = p.get("final_session")
    if p.get("solo") and not judge:
        judge = next((x for t in tasks(p) if t["state"] == "merged" for x in reversed(t.get("judges") or [])), "")
    if judge:  # он покажет результат в своём чате, поэтому остаётся открытым
        wake(p, [judge], keep=True)
    p["later"] = {}  # цель закрыта, напоминать больше некому
    gone = hide(p)
    save(p)
    git("add", "--", str(plan_path()))
    git("commit", "-m", "План: цель достигнута", "--", str(plan_path()))
    print("Цель закрыта")
    if gone:
        print("Убери в архив через archive_session: " + ", ".join(gone))
    a.to = ""
    try:
        cmd_backup(p, a)
    except (Stop, OSError) as e:  # цель уже закрыта, бэкап можно повторить
        print(f"Бэкап не создан: {e}. Повторить: lead.py backup")
    if judge:
        print("\nОтправь через send_message:\n" + json.dumps({"session_id": judge, "priority": "next", "message":
              f"Отчёт для заказчика.\nЦель: выполнена и принята. Напиши здесь: {DONE_REPORT}."}, ensure_ascii=False, indent=2))
        print("\nНапиши пользователю только это. Файлом приложи один архив бэкапа, и только в облаке; картинки, видео и другой результат сюда не клади:\n"
              f"Цель достигнута. Результат и отчёт: [проверяющий](https://claude.ai/code/{judge})\nБэкап: <на ПК — путь; в облаке — «скачайте архив, здесь он не сохранится»>")
    elif not p["conductor"]:
        print("\nНапиши пользователю только это, файлом приложи один архив бэкапа, и только в облаке:\n"
              "Цель закрыта, вы её приняли. Бэкап: <на ПК — путь; в облаке — «скачайте архив, здесь он не сохранится»>")
    main = default_branch() if p.get("workers") == "sessions" else ""
    if main and main != p["base"]:
        print(f"\nИ последним абзацем:\n**Нужно от вас:** влить результат в {main}? Тогда следующая цель начнётся с него и с готовой подготовкой проекта."
              f"\nБез его согласия в {main} не отправляй. Согласился: git fetch origin {main}, git merge origin/{main}, git push origin HEAD:{main}")


def default_branch():
    r = git("ls-remote", "--symref", "origin", "HEAD", check=False).stdout
    found = re.search(r"^ref: refs/heads/(\S+)\s+HEAD", r, re.M)
    return found[1] if found else ""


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
    # Отдельная сессия в фоне не числится: её сообщение само разбудит лида.
    todo = do + [f"{b}, но агент не запущен: продолжи его или запусти заново" for b in busy if "session_" not in b]
    if todo:
        print(json.dumps({"decision": "block", "reason": "Дирижирование включено, есть дела:\n- " + "\n- ".join(todo) +
                          "\nЕсли без пользователя нельзя, переведи задачу в blocked с пояснением."}, ensure_ascii=False))


def cmd_copy(a):
    """Поставить шаблон в другой проект. Готовое не перезаписывает, CLAUDE.md и .gitignore только дополняет."""
    src, dst = Path(__file__).resolve().parents[2], Path(a.path).resolve() / ".claude"
    if not dst.parent.is_dir():
        raise Stop(f"нет папки {dst.parent}")
    ours = ("skills/lead", "skills/task-work", "skills/advise", "skills/lead-panel", "agents/task-worker.md", "agents/task-reviewer.md")
    if a.update:
        if src == dst:
            raise Stop("это сам шаблон: запусти команду из его свежей копии")
        r = git("status", "--porcelain", "--", *(".claude/" + x for x in ours), cwd=dst.parent, check=False)
        if r.returncode or r.stdout.strip():
            raise Stop("обновить можно только в git и без незаписанных правок шаблона, чтобы прежнее не пропало:\n" + (r.stdout or r.stderr).strip()[:500])
    for rel in (*ours, "settings.json", "../docs/PROEKT-INSTRUKCIYA.md"):
        shown = os.path.normpath(".claude/" + rel).replace("\\", "/")
        if not (src / rel).exists():
            continue
        fresh = a.update and rel in ours and (dst / rel).exists()
        if (dst / rel).exists() and not fresh:
            print(f"уже есть, пропущено: {shown}")
            continue
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        if (src / rel).is_dir():
            shutil.copytree(src / rel, dst / rel, ignore=shutil.ignore_patterns("__pycache__", "tsconfig.json", ".gitignore"), dirs_exist_ok=True)
        else:
            shutil.copy2(src / rel, dst / rel)
        print(f"{'обновлено' if fresh else 'поставлено'}: {shown}")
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
        (["--parallel"], {"type": int, "default": 3}), (["--check"], {"default": "", "help": "команда, которая должна проходить после слияния"}),
        (["--workers"], {"choices": list(WORKERS), "default": "agents"}), (["--lead"], {"default": "", "help": "номер сессии лида"}),
        (["--advisor"], {"choices": ["on", "off"], "default": "", "help": "обсудить цель с советчиком; по умолчанию да, если воркеры в отдельных сессиях"}))
    add("stage", "добавить этап", (["title"], {}))
    add("handover", "передать цель новому лиду", (["--note"], {"default": "", "help": "решения и договорённости, которых нет в плане"}), (["--cancel"], {"action": "store_true"}))
    add("takeover", "принять цель: ты новый лид", (["--lead"], {"required": True, "help": "номер этой сессии"}))
    add("drop", "отменить пустой этап", (["stage"], {"type": int}))
    add("title", "назвать чат лида по цели", (["name"], {}), (["--now"], {"required": True, "help": "текущее название из get_session"}))
    add("pause", "пользователь просит подождать: новое не начинать", (["why"], {}))
    add("resume", "снять паузу")
    add("task", "добавить задачу", (["stage"], {"type": int}), (["title"], {}), (["--goal"], {"required": True}),
        (["--area"], {"required": True, "help": "направление: Код, Арт, Документы…"}), (["--level"], {"required": True, "choices": list(LEVELS), "help": "какой нужен исполнитель"}),
        (["--files"], {"nargs": "+", "required": True}), (["--done"], {"nargs": "+", "required": True}), (["--after"], {"nargs": "*", "default": []}),
        (["--depth"], {"choices": ["careful", "quick"], "help": "строгость проверки, только при дирижировании"}), (["--model"], {"choices": list(CHECK_MODELS), "help": "модель проверяющего"}))
    add("status", "что сделано и что дальше")
    add("brief", "задание воркеру", tid)
    add("set", "сменить состояние", tid, (["state"], {"choices": list(STATES)}), note)
    add("files", "добавить файлы задаче", tid, (["files"], {"nargs": "+"}))
    add("diff", "точные изменения задачи", tid)
    add("verdict", "записать решение проверяющего", tid, (["what"], {"choices": ["plan", "result"]}),
        (["result"], {"choices": ["pass", "fail"]}), (["--by"], {"choices": ["reviewer", "user"], "default": "reviewer"}),
        (["--sha"], {"default": ""}), (["--from"], {"default": "", "dest": "sender", "help": "сессия проверяющего"}), note)
    add("merge", "влить принятую задачу", tid)
    who = (["who"], {"choices": ["worker", "reviewer"]})
    add("launch", "поля create_session для воркера или проверяющего", tid, who,
        (["--to"], {"default": "", "help": "отдать воркеру этой влитой задачи"}), (["--focus"], {"default": "", "help": "что смотрит этот проверяющий, если их несколько"}))
    add("session", "записать запущенную сессию", tid, who, (["session"], {}))
    add("report", "ответ на «какой этап» и «где отчёт»", (["ids"], {"nargs": "*", "help": "номера задач или goal"}), (["--stage"], {"type": int, "default": 0}))
    add("tech", "подготовка проекта", (["action"], {"choices": ["ready", "skip", "redo"]}), (["--sha"], {"default": ""}))
    add("advisor", "советчик: добавить, принять задачу, сменить, убрать", (["action"], {"choices": ["add", "ready", "renew", "skip"]}), (["--sha"], {"default": ""}))
    add("need", "исполнителю нужен пользователь: строка со ссылкой", tid, (["--done"], {"action": "store_true"}))
    add("show", "показать готовое: просьба воркеру, который делал", tid, (["what"], {}))
    add("archive", "кого из закончивших убрать в архив", (["--keep"], {"default": "", "help": "эту сессию оставить в списке: в ней идёт разговор с пользователем"}),
        (["--later"], {"default": "", "help": "эта сессия ещё работает: убрать позже"}))
    add("level", "сменить уровень исполнителя", tid, (["level"], {"choices": list(LEVELS)}))
    add("recheck", "после отказа: новых задач не нужно", (["why"], {}))
    add("backup", "архив решения", (["--to"], {"default": "", "help": "папка, обычно ~/Claude-backups/<проект>"}))
    add("workers", "где работают воркеры", (["kind"], {"choices": list(WORKERS)}), (["--lead"], {"default": ""}))
    add("check", "без дирижёра: что написать пользователю, чтобы он проверил", (["id"], {"help": "номер задачи или goal"}))
    add("verify", "кто и насколько строго проверяет результат задачи", tid, (["--ai"], {"choices": ["yes", "no"], "help": "no — смотрит сам пользователь"}),
        (["--depth"], {"choices": ["careful", "quick"]}), (["--model"], {"choices": list(CHECK_MODELS)}), (["--by"], {"choices": ["lead", "user"], "default": "lead"}))
    add("start", "запустить того, чья очередь: записать, отправить журнал и напечатать поля", (["id"], {"help": "номер задачи, advisor, tech, goal или lead"}), (["--to"], {"default": "", "help": "отдать воркеру этой влитой задачи"}),
        (["--focus"], {"default": ""}))
    add("got", "исполнитель сдал работу: принять её и напечатать, что дальше", (["id"], {"help": "номер задачи, advisor или tech"}), (["--sha"], {"default": ""}))
    add("reply", "ответ проверяющего или пользователя: записать, влить, напечатать, что дальше", (["id"], {"help": "номер задачи или goal"}), (["result"], {"choices": ["pass", "fail"]}),
        (["--by"], {"choices": ["reviewer", "user"], "default": "reviewer"}), (["--sha"], {"default": ""}), (["--from"], {"default": "", "dest": "sender"}), note)
    add("mode", "включить или выключить дирижирование", (["conductor"], onoff))
    add("finish", "закрыть цель", (["summary"], {}))
    add("copy", "поставить шаблон в другой проект", (["path"], {}), (["--update"], {"action": "store_true", "help": "заменить файлы шаблона свежими"}))
    add("hook", "для Stop-хука")
    a = ap.parse_args()
    try:
        if a.cmd == "copy":
            return cmd_copy(a)
        ROOT = main_root()
        if a.cmd == "hook":
            return cmd_hook()
        held = None if a.cmd in ("status", "report") else lock(15 if a.cmd == "verify" and a.by == "user" else 90)  # держим до выхода
        p = None if a.cmd == "init" else load()
        if p and p.get("handover") and a.cmd not in ("status", "report", "handover", "takeover") and not (a.cmd in ("launch", "start", "session") and a.id == LEAD):
            raise Stop("цель передаётся новому лиду, этот чат её больше не ведёт" + (f": https://claude.ai/code/{p['handover']['to']}" if p["handover"].get("to") else ". Передумали: lead.py handover --cancel"))
        globals()["cmd_" + a.cmd](p, a)
        if a.cmd == "finish" or a.cmd == "session" and a.id != LEAD:
            publish(p)
    except Stop as e:
        if a.cmd != "hook":
            sys.exit("ОТКАЗ: " + str(e))


if __name__ == "__main__":
    main()
