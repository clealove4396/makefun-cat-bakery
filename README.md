# A Cat Secretly Running a Christmas Bakery: Picture Contest

[![make.fun](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![rank](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/clealove4396/makefun-cat-bakery/rank.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![reward](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/clealove4396/makefun-cat-bakery/reward.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)

Caught in the act: an orange tabby in a flour-dusted chef hat and apron stands on a stool after hours, one paw turning the oven dial, the other pressed to his lips — "SHH!" The sign in the snowy window is flipped to CLOSED, yet the string lights glow, gingerbread men and mince pies steam on the counter, more bakes glow inside the oven, floury paw prints trail across the rug, and a mouse assistant in a red scarf hauls sugar cubes with a spoon. A wreath, garlands, a chalkboard menu and a candle on the sill finish the warm, secret Christmas bakery.

The picture is drawn entirely in code: a 2x supersampled scanline raster canvas (ellipses, polygons, thick strokes, alpha glows, a tiny bitmap font) downsampled to 1024x1024 and encoded as PNG with `zlib`/`struct`. No image libraries, no external assets.

## Run

```bash
python3 main.py
```

Standard library only. Writes the 1024x1024 picture (under 1 MiB) to `/output/entry.png`, falling back to `./output/entry.png` if `/output` is not writable.

---

Built for [make.fun](https://make.fun/?ref=clealove4396)
