#!/usr/bin/env python3
"""Средняя длина тела по породам кошек. Правила описаны в report.md.

calc.py                    напечатать расчёт
calc.py --check report.md  сверить блок чисел отчёта с расчётом
calc.py --write report.md  обновить этот блок
"""
import csv
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BODY, TAIL, UNCLEAR = "без хвоста", "с хвостом", "неясно"
CM = {"cm": 1.0, "in": 2.54}
BEGIN, END = "<!-- calc:begin -->", "<!-- calc:end -->"
THRESHOLD = 10
# Голова и тело, самцы и самки, см: Animals 2020, 10(4):707, PMC7222765 (из выдачи поиска).
STRAY = (55.1, 50.4)
LO, HI, MID = 0, 1, 2


def load(name):
    with open(HERE / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def validate(breeds, rows):
    errors, seen = [], set()
    names = [b["breed"] for b in breeds]
    if len(names) != len(set(names)):
        errors.append("breeds.csv: повтор породы")
    for b in breeds:
        if not b["sources"] or not b["organizations"]:
            errors.append(f"breeds.csv: {b['breed']}: нет организации или ссылки")
    for n, r in enumerate(rows, 2):
        where = f"lengths.csv:{n} {r['breed']}"
        if r["breed"] not in names:
            errors.append(f"{where}: породы нет в breeds.csv")
        if r["access"] not in ("страница", "выдача"):
            errors.append(f"{where}: не указан вид доступа")
        if r["use"] not in ("да", "нет"):
            errors.append(f"{where}: поле use")
        if not (r["min"] or r["max"]):
            if r["use"] == "да":
                errors.append(f"{where}: пустое значение помечено к расчёту")
            continue
        if not r["url"].startswith("https://"):
            errors.append(f"{where}: нет ссылки")
        if r["measure"] not in (BODY, TAIL, UNCLEAR):
            errors.append(f"{where}: нет пометки, что измерялось")
        if (r["measure"] == BODY) != (r["basis"] in ("прямо", "инструкция")):
            errors.append(f"{where}: поле basis")
        if r["unit"] not in CM or r["sex"] not in ("оба", "самцы", "самки"):
            errors.append(f"{where}: единица или пол")
        if r["use"] == "да":
            if not (r["min"] and r["max"]) or float(r["min"]) > float(r["max"]):
                errors.append(f"{where}: в расчёт нужен полный диапазон")
        elif not r["note"]:
            errors.append(f"{where}: не указано, почему не в расчёте")
        key = (r["breed"], r["min"], r["max"], r["sex"], r["measure"], r["url"])
        if key in seen:
            errors.append(f"{where}: повтор строки")
        seen.add(key)
    errors += [f"{n}: нет строки в lengths.csv" for n in names if n not in {r["breed"] for r in rows}]
    if errors:
        sys.exit("\n".join(errors))


def mean3(items):
    return tuple(st.mean(x[k] for x in items) for k in (LO, HI, MID))


def sources(rows, breed, measure, basis=None):
    """Для каждой группы источников: (мин, макс, середина) в см и набор полов."""
    groups = {}
    for r in rows:
        if (r["breed"], r["measure"], r["use"]) == (breed, measure, "да") and basis in (None, r["basis"]):
            lo, hi = (float(r[k]) * CM[r["unit"]] for k in ("min", "max"))
            groups.setdefault(r["source_group"], {}).setdefault(r["sex"], []).append((lo, hi, (lo + hi) / 2))
    result = {}
    for name, by_sex in groups.items():
        # Раздельные данные по полам точнее общего диапазона, поэтому он тогда не добавляется.
        picked = {s: v for s, v in by_sex.items() if s != "оба"} if {"самцы", "самки"} <= set(by_sex) else by_sex
        result[name] = (mean3([mean3(v) for v in picked.values()]), set(picked))
    return result


def collect(rows, names, measure, basis=None):
    found = {n: sources(rows, n, measure, basis) for n in names}
    return {n: s for n, s in found.items() if s}


def by_breed(found):
    return {n: mean3([v for v, _ in s.values()]) for n, s in found.items()}


def variant(rows, names, restore=None, drop=None):
    """Основной расчёт, ориентир и только «неясно», если вернуть или убрать группу источников."""
    changed = [{**r, "use": "да"} if r["source_group"] == restore else r
               for r in rows if r["source_group"] != drop]
    body = by_breed(collect(changed, names, BODY))
    unclear = {n: v for n, v in by_breed(collect(changed, names, UNCLEAR)).items() if n not in body}
    avg = lambda found: num(st.mean(v[MID] for v in found.values()))
    return body, avg(body), avg({**body, **unclear}), avg(unclear)


def num(x):
    return f"{x:.1f}".replace(".", ",")


def pct(a, b):
    return f"{100 * a / b:.0f}%"


def line(title, values, total):
    mids = [v[MID] for v in values.values()]
    return (f"| {title} | {len(mids)} из {total} ({pct(len(mids), total)}) | {num(st.mean(mids))} | "
            f"{num(st.median(mids))} | {num(st.stdev(mids))} | {num(min(mids))}–{num(max(mids))} | "
            f"{num(st.mean(v[LO] for v in values.values()))} | {num(st.mean(v[HI] for v in values.values()))} |")


def report(breeds, rows):
    names = [b["breed"] for b in breeds]
    ru = {b["breed"]: b["breed_ru"] for b in breeds}
    total = len(names)
    body_src = collect(rows, names, BODY)
    unclear_src = {n: s for n, s in collect(rows, names, UNCLEAR).items() if n not in body_src}
    body, unclear = by_breed(body_src), by_breed(unclear_src)
    mixed = {**body, **unclear}
    pick = lambda f: {n: f((v for v, _ in s.values()), key=lambda v: v[MID]) for n, s in body_src.items()}
    out = [
        "Все длины в сантиметрах. SD — разброс между породами, а не погрешность среднего.", "",
        "| Расчёт | Пород | Среднее | Медиана | SD | Мин–макс | Среднее по минимумам | Среднее по максимумам |",
        "|---|---|---|---|---|---|---|---|",
        line("**Основной: без хвоста**", body, total),
        line("Без хвоста, только прямое указание источника", by_breed(collect(rows, names, BODY, "прямо")), total),
        line("Без хвоста, один источник на породу: самый низкий", pick(min), total),
        line("Без хвоста, один источник на породу: самый высокий", pick(max), total),
        line("Ориентир: без хвоста + «неясно»", mixed, total),
        line("Только породы с «неясно»", unclear, total),
        line("С хвостом (отдельно)", by_breed(collect(rows, names, TAIL)), total), "",
        f"- Условная граница в {THRESHOLD} пород {'пройдена' if len(body) >= THRESHOLD else 'не пройдена'}: "
        f"без хвоста есть {len(body)}.",
        f"- В ориентире доля пород с «неясно» — {len(unclear)} из {len(mixed)} ({pct(len(unclear), len(mixed))}).",
    ]
    both = [n for n in body_src if n in by_breed(collect(rows, names, UNCLEAR))]
    other = by_breed(collect(rows, [n for n in both], UNCLEAR))
    out.append(f"- Породы, где есть обе пометки ({len(both)}): «без хвоста» в среднем "
               f"{num(st.mean(body[n][MID] for n in both))}, «неясно» — {num(st.mean(other[n][MID] for n in both))}.")
    single = [n for n, s in {**body_src, **unclear_src}.items() if len(set().union(*(x for _, x in s.values())) & {"самцы", "самки"}) == 1]
    out.append(f"- Породы, где дан только один пол: {', '.join(ru[n] for n in single) or 'нет'}.")
    split = [n for n, s in body_src.items() if any({"самцы", "самки"} <= x for _, x in s.values())]
    out.append(f"- Породы с отдельными данными по самцам и самкам (без хвоста): {', '.join(ru[n] for n in split) or 'нет'}.")
    one = [n for n, s in body_src.items() if len(s) == 1]
    out.append(f"- Без хвоста держится на одном источнике у {len(one)} из {len(body)} пород.")
    mids = {n: v[MID] for n, v in body.items()}
    drop = {n: st.mean(x for m, x in mids.items() if m != n) for n in mids}
    low, high = min(drop, key=drop.get), max(drop, key=drop.get)
    out.append(f"- Если убрать одну породу, основное среднее будет от {num(drop[low])} (без породы: {ru[low]}) "
               f"до {num(drop[high])} (без породы: {ru[high]}).")
    out.append(f"- Сверка: беспородные кошки PMC7222765, среднее самцов и самок — {num(st.mean(STRAY))}; "
               f"основное среднее ниже на {num(st.mean(STRAY) - st.mean(mids.values()))}.")
    _, _, guide, only = variant(rows, names, restore="a-z-facts")
    base_guide, base_only = (num(st.mean(v[MID] for v in f.values())) for f in (mixed, unclear))
    count = sum(r["source_group"] == "a-z-facts" for r in rows)
    out.append(f"- Если вернуть {count} исключённых значений a-z-facts, ориентир станет {guide} вместо {base_guide}, "
               f"«только неясно» — {only} вместо {base_only}; основной расчёт не меняется.")
    reduced, avg, _, _ = variant(rows, names, drop="petobesity")
    out.append(f"- Если убрать petobesity (тот же диапазон, что у самцов petful), мейн-кун станет "
               f"{num(reduced['Maine Coon'][MID])} вместо {num(body['Maine Coon'][MID])}, "
               f"основное среднее — {avg} вместо {num(st.mean(mids.values()))}.")
    missing = [n for n in names if n not in mixed]
    out.append(f"- Нет пригодного значения у {len(missing)} из {total} ({pct(len(missing), total)}): {', '.join(ru[n] for n in missing)}.")
    values = [r for r in rows if r["min"] or r["max"]]
    page = sum(r["access"] == "страница" for r in values)
    out.append(f"- Значений в таблице: {len(values)}; со страницы источника — {page}, из выдачи поиска — {len(values) - page}; "
               f"в расчёт не взято {sum(r['use'] == 'нет' for r in values)}.")
    out += ["", "| Порода | Среднее | По минимумам | По максимумам | Источников |", "|---|---|---|---|---|"]
    for n, v in sorted(body.items(), key=lambda x: -x[1][MID]):
        out.append(f"| {ru[n]} | {num(v[MID])} | {num(v[LO])} | {num(v[HI])} | {len(body_src[n])} |")
    return "\n".join(out)


def main(argv):
    breeds, rows = load("breeds.csv"), load("lengths.csv")
    validate(breeds, rows)
    text = report(breeds, rows)
    if not argv:
        print(text)
        return
    if len(argv) != 2 or argv[0] not in ("--check", "--write"):
        sys.exit(__doc__)
    path = Path(argv[1])
    path = path if path.exists() else HERE / argv[1]
    doc = path.read_text(encoding="utf-8")
    if doc.count(BEGIN) != 1 or doc.count(END) != 1:
        sys.exit("В отчёте нет блока чисел")
    head, rest = doc.split(BEGIN)
    old, tail = rest.split(END)
    if argv[0] == "--write":
        path.write_text(f"{head}{BEGIN}\n{text}\n{END}{tail}", encoding="utf-8")
    elif old.strip() != text:
        sys.exit("Числа в отчёте расходятся с расчётом")
    print("Числа отчёта совпадают с расчётом")


if __name__ == "__main__":
    main(sys.argv[1:])
