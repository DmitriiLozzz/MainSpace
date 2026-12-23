#!/usr/bin/env python3
"""Пересобирает всё: python3 art/horse/build.py (нужны Pillow, Node и Playwright)."""
import subprocess
from pathlib import Path

from PIL import Image

import horse

HERE = Path(__file__).resolve().parent
BACKGROUND = "#dff1f7"   # у GIF прозрачность однобитная, поэтому ровный фон
FRAME_MS = 100


def main():
    horse.check_feet()
    count, size = len(horse.POSES), (horse.W, horse.H)
    pairs = []
    for i in range(count):
        svg = HERE / f"frame{i + 1}.svg"
        svg.write_text(horse.frame_svg(i), encoding="utf-8", newline="\n")
        pairs += [str(svg), str(svg.with_suffix(".png"))]
    subprocess.run(["node", str(HERE / "render.js"), *map(str, size), *pairs], check=True)

    sheet = Image.new("RGBA", (size[0] * count, size[1]))
    for i in range(count):
        with Image.open(HERE / f"frame{i + 1}.png") as im:
            sheet.paste(im.convert("RGBA"), (size[0] * i, 0))
    sheet.save(HERE / "run_sheet.png", optimize=True)

    # одна палитра на все кадры, чтобы цвета не мерцали
    flat = Image.new("RGBA", sheet.size, BACKGROUND)
    flat.alpha_composite(sheet)
    flat = flat.convert("RGB").quantize(128, dither=Image.Dither.NONE)
    frames = [flat.crop((size[0] * i, 0, size[0] * (i + 1), size[1])) for i in range(count)]
    frames[0].save(HERE / "run.gif", save_all=True, append_images=frames[1:],
                   duration=FRAME_MS, loop=0, disposal=1, optimize=False)
    print(f"готово: {count} кадра {size[0]}x{size[1]}, run_sheet.png, run.gif")


if __name__ == "__main__":
    main()
