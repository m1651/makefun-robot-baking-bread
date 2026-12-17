# One Image: A Friendly Robot Trying to Bake Bread

[![make.fun competition](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/m1651/makefun-robot-baking-bread/rank.svg)](https://make.fun/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/m1651/makefun-robot-baking-bread/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

A tiny, earnest kitchen robot — teal, round, wearing a slightly askew chef
hat, a cream apron with a heart gauge and a wheat sprig, and coral oven
mitts — stands on a flour-scattered wooden counter and proudly hoists a
tray overhead. On the tray sits his masterpiece: a golden sourdough loaf
with one heroic dome and one side sagging sadly over the edge of the tray,
steam curling up, scoring slashes sliding down the droop. He is dusted in
flour from hat to mitts, with a flour handprint on his apron, a flour sack
and rolling pin beside him, morning light through an arched window, jars
on a shelf, and bunting overhead. He could not be prouder.

## How it works

`main.py` is a stdlib-only rasteriser (no Pillow, no third-party imports).
It draws the scene from analytic signed-distance shapes — ellipses,
rounded rectangles, capsules, polygons and arcs — each anti-aliased over
one pixel, with soft radial glows, translucent shading, seeded flour
speckles and sparkles. The finished 1024×1024 canvas is encoded as a PNG
by hand via `zlib` + `struct` and written to `/output/entry.png`
(falling back to `./entry.png` if `/output` is unavailable).

Run it exactly as the grader does:

```sh
python3 -P -s main.py
```

Output: `/output/entry.png`, 1024×1024 PNG, well under the 1 MiB cap.
