# Кабина капитана

Хаб игры от первого лица: штурвал и окно по центру, мини-сад слева, рация справа. Собирается скриптами на библиотеке `Art/Ship/shiplib` (`pip install bpy pillow`, проверено на 5.3.1). Готовый файл для просмотра: `out/cabin.blend`; папка `out/` в git не хранится.

```
python3 Art/Cabin/build.py                                  # out/cabin.blend и CabinLayout.h
python3 Art/Cabin/build.py --render all                     # картинки 1080x1920 -> out/render_*.png
python3 Art/Cabin/build.py --render seat --scale 0.5 --samples 24   # быстрая проба
python3 Art/Cabin/build.py --render all --wide              # то же для 16:9
python3 Art/Cabin/build.py --export                         # out/fbx/SM_Cabin_*.fbx
python3 Art/Cabin/check.py                                  # проверка, код 0
python3 Art/Cabin/check.py --break garden                   # портит кабину: проверка должна упасть
```

## Где что
- `layout.py`: размеры, четыре камеры, горшки, коробки нажатия. Другие файлы координат предметов не хранят.
- `header.py`: пересчитывает `layout.py` в `Source/PlantsCollectGame/CabinLayout.h`. Руками заголовок не править.
- `parts/<имя>.py`: одна функция `build(ctx)` на часть. `dummies.py`: растения-заглушки для рендеров, в FBX их нет.
- Цвета и материалы: `Art/Ship/shiplib/palette.py`.

## Правила
- Здесь метры, X вперёд, Y влево, Z вверх. В Unreal: сантиметры, Y вправо, поэтому Y и повороты вокруг Z меняют знак.
- Пять FBX. Все ставятся в одну точку, кроме `SM_Cabin_Wheel`: его ноль на оси, место в `CabinLayout::WheelAxis`, вращение вокруг X.
- `FovH` дан для экрана 9:16. На более широком экране сохраняется высота кадра, пока угол не дойдёт до `MaxFovH`.
- С кресла коробки трёх предметов не перекрываются и целиком видны и в 9:16, и в 16:9.
- Свет и космос за окном есть только в `.blend` и рендерах, в FBX их нет. В проёме окна стекла нет.
- Не проверено: загрузка FBX в Unreal, его масштаб и оси.
