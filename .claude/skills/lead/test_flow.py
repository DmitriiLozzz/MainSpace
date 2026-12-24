"""Составные команды лида: одна на событие. Отдельные сессии, от запуска до закрытия цели. Запуск: python3 test_flow.py"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
bad = 0


def ok(name, cond, info=""):
    global bad
    bad += not cond
    print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"  → {str(info)[-1500:]}"))


def sh(cwd, *a):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"git {a}: {r.stderr}")
    return r.stdout.strip()


class Goal:
    """Свой проект с GitHub рядом: цели не мешают друг другу."""

    def __init__(self, name, conductor, *more, tech=False):
        self.top = Path(tempfile.mkdtemp())
        self.R, self.hub, self.n = self.top / "игра", self.top / "hub" / "игра.git", 0
        self.hub.parent.mkdir()
        self.R.mkdir()
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.hub)], check=True)
        sh(self.R, "init", "-qb", "main"), sh(self.R, "config", "user.name", "t"), sh(self.R, "config", "user.email", "t@t"), sh(self.R, "remote", "add", "origin", str(self.hub))
        for rel in ("skills/task-work/SKILL.md", "agents/task-reviewer.md"):
            to = self.R / ".claude" / rel
            to.parent.mkdir(parents=True)
            to.write_text((HERE.parents[1] / rel).read_text("utf-8"), "utf-8")
        (self.R / "a.txt").write_text("1\n", "utf-8")
        if tech:
            (self.R / "docs/plan").mkdir(parents=True)
            (self.R / "docs/plan/tech.md").write_text("# Техника\n\n## Кратко для лида\nBlender есть\n\n## Подробно\nдлинно\n", "utf-8")
        sh(self.R, "add", "-A"), sh(self.R, "commit", "-qm", "начало"), sh(self.R, "push", "-q", "origin", "main")
        self.init = self.yes("цель " + name, "init", name, "--conductor", conductor, "--workers", "sessions", "--lead", "session_Lead", "--advisor", "off", *more)
        self.yes("имя", "title", name, "--now", "Чат"), self.yes("этап", "stage", "Основа")

    def L(self, *a):
        r = subprocess.run([sys.executable, str(HERE / "lead.py"), *a], cwd=self.R, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "HOME": str(self.top)})
        return r.returncode, r.stdout + r.stderr

    def yes(self, name, *a):
        c, out = self.L(*a)
        ok(name, c == 0, out)
        return out

    def no(self, name, word, *a):
        c, out = self.L(*a)
        ok(name, c != 0 and word in out and "Traceback" not in out, out)

    def task(self, title, level="normal"):
        self.yes("задача " + title, "task", "1", title, "--goal", "готово", "--area", "Код", "--level", level, "--done", "работает", "--files", title + "/**")

    def plan(self):
        return json.loads((self.R / "docs/plan/plan.json").read_text("utf-8"))

    def one(self, i=0):
        return self.plan()["stages"][0]["tasks"][i]

    def work(self, i, name, body="ок"):
        """Воркер: коммит в своей ветке на GitHub."""
        self.n += 1
        d, br = self.top / f"w{self.n}", self.one(i)["branch"]
        subprocess.run(["git", "clone", "-q", str(self.hub), str(d)], check=True)
        sh(d, "config", "user.name", "t"), sh(d, "config", "user.email", "t@t")
        there = subprocess.run(["git", "switch", "-q", br], cwd=d, capture_output=True).returncode == 0
        there or sh(d, "switch", "-qc", br)
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(body, "utf-8")
        sh(d, "add", "-A"), sh(d, "commit", "-qm", "работа"), sh(d, "push", "-q", "origin", br)
        return sh(d, "rev-parse", "HEAD")

    def sent(self):
        return sh(self.R, "rev-parse", "main") == sh(self.hub, "rev-parse", "main") and not sh(self.R, "status", "--porcelain")


def fields(out):
    """Поля create_session или send_message из вывода."""
    return json.loads(re.search(r"^\{\n.*?^\}", out, re.S | re.M)[0])


# С дирижёром: единственная задача, главный проверяющий не нужен
G = Goal("Дождь", "on", tech=True)
ok("подготовка прошлой цели годится", "Технический отдел не нужен" in G.init and "Blender есть" in G.init and "длинно" not in G.init, G.init)
G.task("Дождь")
out = G.yes("запуск одной командой", "start", "1-1")
ok("поля воркера и tech.md", fields(out)["title"] == "Код · Воркер · Дождь" and "docs/plan/tech.md" in fields(out)["prompt"] and "только план" in fields(out)["prompt"], out)
G.yes("сессия", "session", "1-1", "worker", "session_W")
ok("журнал отправлен сам", G.sent())
G.work(0, "docs/plan/1-1.md", "план")
G.no("чужой коммит", "пусть воркер отправит", "got", "1-1", "--sha", "deadbeef")
out = G.yes("план сдан", "got", "1-1")
ok("сразу проверяющий", fields(out)["model"] == "opus" and "«План»" in fields(out)["prompt"] and "session 1-1 reviewer" in out, out)
G.yes("проверяющий", "session", "1-1", "reviewer", "session_R")
out = G.yes("план принят", "reply", "1-1", "pass")
ok("сообщение воркеру", fields(out)["session_id"] == "session_W" and "выполняй работу" in out, out)
ok("проверяющего рано прятать", "archive_session" not in out and G.sent(), out)
sha = G.work(0, "Дождь/к.txt")
out = G.yes("результат сдан", "got", "1-1", "--sha", sha)
ok("проверяющий сверит и цель", "единственная задача цели" in fields(out)["prompt"], out)
G.yes("второй проверяющий", "session", "1-1", "reviewer", "session_J")
out = G.yes("не принят", "reply", "1-1", "fail", "--note", "криво")
ok("замечания пришлёт проверяющий", "session_J" in fields(out)["message"] and G.one()["state"] == "work", out)
sha = G.work(0, "Дождь/к.txt", "лучше")
G.yes("сдан снова", "got", "1-1"), G.yes("третий", "session", "1-1", "reviewer", "session_J2")
p = G.plan()
p["later"] = {x: 1 for x in p["later"]}
(G.R / "docs/plan/plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf-8")
out = G.yes("принят и влит", "reply", "1-1", "pass", "--sha", sha)
ok("одна команда: влито, отправлено, прошлые в архив", "влита" in out and G.sent() and "session_R" in out and "session_J2" not in out, out)
ok("главный проверяющий не нужен", "главный проверяющий не нужен" in out and "lead.py finish" in out and "create_session" not in out, out)
out = G.yes("закрыта", "finish", "итог")
ok("результат покажет проверявший", "code/session_J2" in out and G.sent(), out)
ok("в той же ветке main вопроса нет", "влить результат" not in out, out)

# Две задачи: следующая и приёмка цели запускаются сами
G = Goal("Сад", "on")
ok("без подготовки техник нужен", "start tech" in G.L("status")[1])
G.yes("без техника", "tech", "skip")
G.task("Лейка", "simple"), G.task("Грядка")
G.yes("вторая после первой", "set", "1-2", "cancelled"), G.task("Забор")
out = G.yes("простая без плана", "start", "1-1")
ok("сразу работа", G.one()["state"] == "work" and "согласовывать не нужно" in fields(out)["prompt"] and fields(out)["model"] == "haiku", out)
G.yes("сессия", "session", "1-1", "worker", "session_W")
sha = G.work(0, "Лейка/к.txt")
out = G.yes("сдана", "got", "1-1")
ok("не единственная", "единственная задача" not in out, out)
G.yes("проверяющий", "session", "1-1", "reviewer", "session_J")
out = G.yes("влита", "reply", "1-1", "pass", "--sha", sha)
ok("следующая запущена той же командой", G.one(2)["state"] == "planning" and "Забор" in fields(out)["title"], out)
G.yes("сессия 2", "session", "1-3", "worker", "session_W2")
G.work(2, "docs/plan/1-3.md")
G.yes("план", "got", "1-3"), G.yes("п", "session", "1-3", "reviewer", "session_P"), G.yes("ок", "reply", "1-3", "pass")
sha = G.work(2, "Забор/к.txt")
G.yes("сдан", "got", "1-3"), G.yes("п2", "session", "1-3", "reviewer", "session_P2")
out = G.yes("влит", "reply", "1-3", "pass", "--sha", sha)
ok("сразу главный проверяющий", "Главный проверяющий" in fields(out)["title"] and "session goal reviewer" in out, out)
G.yes("главный", "session", "goal", "reviewer", "session_G")
out = G.yes("цель принята", "reply", "goal", "pass", "--sha", sh(G.R, "rev-parse", "main"))
ok("осталось закрыть", "lead.py finish" in out, out)

# Без дирижёра: план за пользователем, результат за ИИ подешевле, пока он не забрал проверку
G = Goal("Пруд", "off", tech=True)
G.task("Пруд")
G.yes("запуск", "start", "1-1"), G.yes("сессия", "session", "1-1", "worker", "session_W")
G.work(0, "docs/plan/1-1.md")
out = G.yes("план сдан", "got", "1-1")
ok("план смотрит пользователь", "**Нужно от вас:** проверьте план" in out and "Проверяющий" not in out and G.sent(), out)
G.no("ИИ план не примет", "сам пользователь", "reply", "1-1", "pass")
G.yes("план согласован", "reply", "1-1", "pass", "--by", "user")
hold = subprocess.Popen([sys.executable, "-c", f"import sys, time; sys.path.insert(0, {str(HERE)!r}); import lead; lead.ROOT = lead.Path({str(G.R)!r}); x = lead.lock(5); print(1, flush=True); time.sleep(2)"], stdout=subprocess.PIPE, cwd=G.R)
hold.stdout.readline()
G.yes("проверю сам", "verify", "1-1", "--ai", "no", "--by", "user")
ok("дождался чужой записи", hold.poll() is not None)
hold.wait()
G.yes("передумал", "verify", "1-1", "--ai", "yes", "--by", "user")
sha = G.work(0, "Пруд/к.txt")
out = G.yes("результат сдан", "got", "1-1")
ok("проверяет модель дешевле", fields(out)["model"] == "sonnet" and "Проверяющий" in fields(out)["title"], out)
ok("быстрая проверка", "Проверка быстрая" in fields(out)["prompt"], out)
G.no("забирать поздно", "уже началась", "verify", "1-1", "--ai", "no", "--by", "user")
G.yes("проверяющий", "session", "1-1", "reviewer", "session_J")
G.yes("не принят", "reply", "1-1", "fail", "--note", "криво")
G.yes("теперь снова можно", "verify", "1-1", "--ai", "no", "--by", "user")
sha = G.work(0, "Пруд/к.txt", "лучше")
out = G.yes("сдан", "got", "1-1")
ok("проверяющего нет", "**Нужно от вас:** проверьте результат" in out and "create_session" not in out and "Проверяющий" not in out, out)
out = G.yes("принял сам", "reply", "1-1", "pass", "--by", "user", "--note", "принимаю")
ok("вся цель принята им же", "lead.py finish" in out and "проверьте цель" not in out, out)

# Работа не в основной ветке GitHub: в конце вопрос о слиянии. Смена движка: подготовка заново
G = Goal("Мост", "off", tech=True)
sh(G.R, "checkout", "-qb", "claude/x")
p = G.plan()
p.update(base="claude/x")
(G.R / "docs/plan/plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", "utf-8")
G.task("Мост", "simple")
G.yes("запуск", "start", "1-1"), G.yes("сессия", "session", "1-1", "worker", "session_W")
sha = G.work(0, "Мост/к.txt")
G.yes("сдан", "got", "1-1"), G.yes("п", "session", "1-1", "reviewer", "session_J")
out = G.yes("влит", "reply", "1-1", "pass", "--sha", sha)
ok("цель проверяет пользователь", "проверьте цель целиком" in out, out)
G.yes("принята", "reply", "goal", "pass", "--by", "user", "--note", "принимаю")
out = G.yes("закрыта", "finish", "итог")
ok("спрашивает о слиянии", "влить результат в main?" in out, out)
(G.R / "Игра.uproject").write_text("{}", "utf-8")
sh(G.R, "add", "-A"), sh(G.R, "commit", "-qm", "движок")
out = G.yes("новая цель", "init", "Ещё", "--workers", "sessions", "--lead", "session_Lead", "--advisor", "off")
ok("проект изменился — техник нужен", "не нужен" not in out and G.plan()["tech"]["state"] == "new", out)

G = Goal("Смена", "on", tech=True)
G.yes("передача", "handover", "--note", "нет")
out = G.yes("новый лид одной командой", "start", "lead")
ok("поля нового лида", '"title"' in out, out)

# Лид может назвать строгость сразу при записи задачи
G = Goal("Сразу", "on", tech=True)
G.no("сложной сразу не ослабит", "не ослабляй", "task", "1", "а", "--goal", "г", "--area", "Код", "--level", "hard", "--done", "д", "--files", "x", "--depth", "quick")
G.yes("простой можно", "task", "1", "а", "--goal", "г", "--area", "Код", "--level", "simple", "--done", "д", "--files", "x", "--depth", "quick", "--model", "cheap")
ok("записано", G.one()["check"] == {"depth": "quick", "model": "cheap"})

# Настройка проверки: лид меняет строгость, выбор пользователя сильнее, отключить ИИ может только он
G = Goal("Выбор", "on", tech=True)
G.task("Клумба"), G.task("Ограда", "hard")
G.yes("лид ослабил", "verify", "1-1", "--depth", "quick", "--model", "cheap")
G.no("сложной не ослабит", "не ослабляй", "verify", "1-2", "--depth", "quick")
G.no("лид ИИ не отключит", "только пользователь", "verify", "1-1", "--ai", "no")
G.yes("вторая не нужна", "set", "1-2", "cancelled")
G.yes("до запуска выбрал пользователь", "verify", "1-1", "--depth", "careful", "--by", "user")
G.no("лид не перебьёт", "выбрал пользователь", "verify", "1-1", "--depth", "quick")
G.yes("запуск", "start", "1-1"), G.yes("сессия", "session", "1-1", "worker", "session_W")
G.work(0, "docs/plan/1-1.md")
out = G.yes("план", "got", "1-1")
ok("внимательно, но дёшево", fields(out)["model"] == "sonnet" and "Проверка быстрая" not in out, out)
G.yes("п", "session", "1-1", "reviewer", "session_P")
G.yes("пока смотрят план, результат ещё можно настроить", "verify", "1-1", "--depth", "quick", "--by", "user")
G.yes("ок", "reply", "1-1", "pass")
sha = G.work(0, "Клумба/к.txt")
out = G.yes("сдан", "got", "1-1")
ok("слабая проверка цель не заменяет", "единственная задача цели" not in out and "Проверка быстрая" in out, out)
G.yes("п2", "session", "1-1", "reviewer", "session_J")
out = G.yes("влит", "reply", "1-1", "pass", "--sha", sha)
ok("поэтому нужен главный", fields(out)["model"] == "opus" and "session goal reviewer" in out, out)
G = Goal("Своя", "on", tech=True)
G.task("Арка", "simple")
G.yes("смотрю сам и при дирижёре", "verify", "1-1", "--ai", "no", "--by", "user")
G.yes("запуск", "start", "1-1"), G.yes("сессия", "session", "1-1", "worker", "session_W")
G.work(0, "Арка/к.txt")
out = G.yes("сдан", "got", "1-1")
ok("ждём пользователя", "**Нужно от вас:** проверьте результат" in out and "Проверяющий" not in out, out)
G.no("ИИ не примет", "сам пользователь", "reply", "1-1", "pass")
out = G.yes("принял", "reply", "1-1", "pass", "--by", "user", "--note", "ок")
ok("и цель принята", "lead.py finish" in out, out)

print(f"\nИТОГ: {'всё прошло' if not bad else f'провалов {bad}'}")
sys.exit(bool(bad))
