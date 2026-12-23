#!/usr/bin/env python3
"""Проверка готовой анимации: python3 art/horse/check.py [папка]. Нужен только Pillow."""
import sys
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

COUNT = 4
FLIGHT = 4            # номер кадра с фазой полёта
FLIGHT_GAP = 20       # на сколько px копыта в полёте выше, чем в остальных кадрах
MARGIN = 4            # пустая рамка по краям кадра
MIN_DIFF = 0.02       # доля пикселей силуэта, меняющихся между любыми двумя кадрами
GIF_TOLERANCE = 6     # средняя ошибка цвета GIF из-за палитры, 0..255


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def load(path, magic):
    need(path.is_file(), f"нет файла {path.name}")
    data = path.read_bytes()[:64]
    need(not data.startswith(b"version https://git-lfs"), f"{path.name} — ссылка LFS, а не картинка")
    need(data.startswith(magic), f"{path.name}: неверный формат")
    return Image.open(path)


def one_piece(mask):
    """Весь силуэт — одна связная область: ничего не оторвано."""
    work = mask.copy()
    seed = next((x, y) for y in range(work.height) for x in range(work.width)
                if work.getpixel((x, y)))
    ImageDraw.floodfill(work, seed, 128)
    return work.histogram()[255] == 0


def check(folder):
    png = b"\x89PNG\r\n\x1a\n"
    names = sorted(p.name for p in folder.glob("frame*.png"))
    need(names == [f"frame{i}.png" for i in range(1, COUNT + 1)],
         f"нужны ровно frame1..{COUNT}.png, есть: {names}")
    frames, masks = [], []
    for name in names:
        im = load(folder / name, png)
        need(im.mode == "RGBA", f"{name}: нет прозрачности ({im.mode})")
        im.load()
        frames.append(im)
    w, h = frames[0].size
    for name, im in zip(names, frames):
        need(im.size == (w, h), f"{name}: размер {im.size}, а у первого {(w, h)}")
        alpha = im.getchannel("A")
        box = alpha.getbbox()
        need(box, f"{name}: пустой")
        need(box[0] >= MARGIN and box[1] >= MARGIN and box[2] <= w - MARGIN and box[3] <= h - MARGIN,
             f"{name}: рисунок у самого края или фон непрозрачный {box}")
        mask = alpha.point(lambda v: 255 if v > 127 else 0)
        need(mask.getbbox(), f"{name}: нет непрозрачного рисунка")
        need(one_piece(mask), f"{name}: часть рисунка оторвана от тела")
        masks.append(mask)

    for a, b in combinations(range(COUNT), 2):
        diff = ImageChops.difference(masks[a], masks[b]).histogram()[255]
        need(diff > MIN_DIFF * masks[a].histogram()[255], f"кадры {a + 1} и {b + 1} почти одинаковы")
    bottoms = [m.getbbox()[3] for m in masks]
    ground = min(b for i, b in enumerate(bottoms, 1) if i != FLIGHT)
    need(bottoms[FLIGHT - 1] <= ground - FLIGHT_GAP, f"в кадре {FLIGHT} нет полёта: низ {bottoms}")

    sheet = load(folder / "run_sheet.png", png)
    need(sheet.mode == "RGBA" and sheet.size == (w * COUNT, h),
         f"спрайт-лист {sheet.mode} {sheet.size}, нужен RGBA {(w * COUNT, h)}")
    for i, im in enumerate(frames):
        need(sheet.crop((w * i, 0, w * (i + 1), h)).tobytes() == im.tobytes(),
             f"спрайт-лист: ячейка {i + 1} не совпадает с кадром")

    gif = load(folder / "run.gif", b"GIF89a")
    need(gif.size == (w, h), f"GIF: размер {gif.size}")
    need(gif.n_frames == COUNT, f"GIF: кадров {gif.n_frames}")
    need(gif.info.get("loop") == 0, "GIF: цикл не бесконечный")
    for i, im in enumerate(frames):
        gif.seek(i)
        need(gif.info.get("duration", 0) > 0, f"GIF: у кадра {i + 1} нет длительности")
        shown = gif.convert("RGB")
        flat = Image.new("RGBA", (w, h), shown.getpixel((0, 0)) + (255,))
        flat.alpha_composite(im)
        # сравниваем только внутри силуэта, чтобы фон не разбавлял ошибку
        error = max(ImageStat.Stat(ImageChops.difference(shown, flat.convert("RGB")), masks[i]).mean)
        need(error < GIF_TOLERANCE, f"GIF: кадр {i + 1} не совпадает с PNG (ошибка {error:.1f})")
    return f"{COUNT} кадра {w}x{h}, спрайт-лист и GIF в порядке"


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    try:
        print("OK:", check(target))
    except (AssertionError, OSError) as e:
        sys.exit(f"ОШИБКА: {e}")
