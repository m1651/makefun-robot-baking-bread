#!/usr/bin/env python3
"""A tiny, earnest kitchen robot, dusted in flour, proudly holding a
hilariously lopsided sourdough loaf.

Stdlib-only rasteriser: analytic signed-distance shapes with 1px
anti-aliased edges on a 1024x1024 canvas, written out as a PNG via
zlib + struct.  No third-party imports (the grader has no Pillow).
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
pix = bytearray(W * H * 3)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def blend(x, y, color, a):
    if a <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    pix[i] = int(pix[i] * ia + color[0] * a)
    pix[i + 1] = int(pix[i + 1] * ia + color[1] * a)
    pix[i + 2] = int(pix[i + 2] * ia + color[2] * a)


def paint(bbox, sdf, color, alpha=1.0, soft=1.0):
    """Fill where sdf(x, y) <= 0, anti-aliased over `soft` pixels."""
    x0, y0, x1, y1 = bbox
    x0 = max(0, int(math.floor(x0)))
    y0 = max(0, int(math.floor(y0)))
    x1 = min(W - 1, int(math.ceil(x1)))
    y1 = min(H - 1, int(math.ceil(y1)))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = sdf(x + 0.5, y + 0.5)
            cov = clamp(0.5 - d / soft)
            if cov > 0.0:
                blend(x, y, color, cov * alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0, soft=1.0):
    ca, sa = math.cos(rot), math.sin(rot)
    # Tight rotated extents, padded by the anti-alias falloff (coverage
    # reaches soft/2 px past the edge) so soft glows are not clipped
    # into a square and elongated shapes don't scan a huge square box.
    pad = soft / 2 + 2
    hx = math.hypot(rx * ca, ry * sa) + pad
    hy = math.hypot(rx * sa, ry * ca) + pad

    def sdf(x, y):
        dx, dy = x - cx, y - cy
        u = dx * ca + dy * sa
        v = -dx * sa + dy * ca
        q = math.sqrt((u / rx) ** 2 + (v / ry) ** 2)
        return (q - 1.0) * min(rx, ry)

    paint((cx - hx, cy - hy, cx + hx, cy + hy), sdf, color, alpha, soft)


def circle(cx, cy, r, color, alpha=1.0, soft=1.0):
    ellipse(cx, cy, r, r, color, alpha, 0.0, soft)


def rrect(cx, cy, hw, hh, rad, color, alpha=1.0, rot=0.0, soft=1.0):
    ca, sa = math.cos(rot), math.sin(rot)
    pad = soft / 2 + 2
    hx = hw * abs(ca) + hh * abs(sa) + pad
    hy = hw * abs(sa) + hh * abs(ca) + pad

    def sdf(x, y):
        dx, dy = x - cx, y - cy
        u = abs(dx * ca + dy * sa) - (hw - rad)
        v = abs(-dx * sa + dy * ca) - (hh - rad)
        ax, ay = max(u, 0.0), max(v, 0.0)
        return math.hypot(ax, ay) + min(max(u, v), 0.0) - rad

    paint((cx - hx, cy - hy, cx + hx, cy + hy), sdf, color, alpha, soft)


def capsule(xa, ya, xb, yb, r, color, alpha=1.0, soft=1.0):
    dx, dy = xb - xa, yb - ya
    length2 = dx * dx + dy * dy or 1.0

    def sdf(x, y):
        t = clamp(((x - xa) * dx + (y - ya) * dy) / length2)
        return math.hypot(x - (xa + t * dx), y - (ya + t * dy)) - r

    pad = r + soft / 2 + 2
    paint((min(xa, xb) - pad, min(ya, yb) - pad,
           max(xa, xb) + pad, max(ya, yb) + pad), sdf, color, alpha, soft)


def polyline(points, r, color, alpha=1.0, soft=1.0):
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        capsule(xa, ya, xb, yb, r, color, alpha, soft)


def polygon(points, color, alpha=1.0, soft=1.0):
    edges = list(zip(points, points[1:] + points[:1]))

    def sdf(x, y):
        inside = False
        best = 1e18
        for (xa, ya), (xb, yb) in edges:
            if (ya > y) != (yb > y):
                if x < (xb - xa) * (y - ya) / (yb - ya) + xa:
                    inside = not inside
            dx, dy = xb - xa, yb - ya
            t = clamp(((x - xa) * dx + (y - ya) * dy) / (dx * dx + dy * dy or 1.0))
            d = math.hypot(x - (xa + t * dx), y - (ya + t * dy))
            if d < best:
                best = d
        return -best if inside else best

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    pad = soft / 2 + 2
    paint((min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad),
          sdf, color, alpha, soft)


def arc(cx, cy, rx, ry, a0, a1, r, color, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * 24))
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps)) for i in range(steps + 1)]
    polyline(pts, r, color, alpha)


def star(cx, cy, r, color, alpha=1.0):
    """Four-point sparkle."""
    pts = []
    for i in range(8):
        ang = i * math.pi / 4 - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.22
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    polygon(pts, color, alpha)


# ---------------------------------------------------------------- palette
CREAM = (255, 243, 222)
WALL_TOP = (255, 224, 178)
WALL_BOT = (250, 196, 141)
GLOW = (255, 238, 196)
WOOD = (176, 113, 66)
WOOD_DARK = (140, 84, 46)
TEAL = (84, 178, 178)
TEAL_DARK = (47, 124, 133)
TEAL_LIGHT = (158, 222, 214)
FACE = (255, 250, 238)
INK = (52, 44, 58)
CHEEK = (255, 138, 138)
CORAL = (244, 110, 96)
CRUST = (214, 138, 62)
CRUST_DARK = (164, 94, 38)
CRUST_LIGHT = (243, 184, 102)
SCORE = (255, 230, 184)
WHITE = (255, 255, 255)


def background():
    for y in range(H):
        t = y / H
        r = int(WALL_TOP[0] + (WALL_BOT[0] - WALL_TOP[0]) * t)
        g = int(WALL_TOP[1] + (WALL_BOT[1] - WALL_TOP[1]) * t)
        b = int(WALL_TOP[2] + (WALL_BOT[2] - WALL_TOP[2]) * t)
        row = bytes((r, g, b)) * W
        pix[y * W * 3:(y + 1) * W * 3] = row
    # warm halo behind the hero
    ellipse(512, 470, 430, 430, GLOW, 0.55, soft=140)
    ellipse(512, 470, 300, 300, GLOW, 0.5, soft=110)
    # faint wall tiles
    for gx in range(64, W, 128):
        capsule(gx, 0, gx, 800, 2, (255, 255, 255), 0.16)
    for gy in range(64, 820, 128):
        capsule(0, gy, W, gy, 2, (255, 255, 255), 0.16)
    # arched window, left, soft morning light
    rrect(150, 300, 92, 190, 88, (255, 248, 220), 0.85)
    rrect(150, 300, 78, 176, 74, (255, 226, 160), 0.9)
    circle(112, 205, 34, (255, 205, 92), 0.95)
    capsule(150, 128, 150, 472, 6, (255, 248, 220), 0.9)
    capsule(74, 300, 226, 300, 6, (255, 248, 220), 0.9)
    # shelf with jars, right, kept muted
    rrect(866, 258, 128, 13, 6, WOOD, 0.9)
    for jx, jh, jc in ((792, 74, (232, 170, 120)), (862, 96, (196, 214, 190)),
                       (934, 64, (240, 196, 160))):
        rrect(jx, 245 - jh / 2, 30, jh / 2, 12, jc, 0.92)
        rrect(jx, 245 - jh - 6, 32, 9, 5, WOOD_DARK, 0.92)
    # bunting across the top
    cols = [CORAL, (250, 190, 90), TEAL, (244, 150, 170)]
    for i in range(9):
        x = 60 + i * 113
        y = 26 + 34 * math.sin(i / 8 * math.pi)
        polygon([(x, y), (x + 62, y + 6), (x + 31, y + 58)], cols[i % 4], 0.9)


def counter():
    # wooden worktop the robot stands on
    polygon([(0, 826), (W, 826), (W, H), (0, H)], WOOD)
    polygon([(0, 826), (W, 826), (W, 852), (0, 852)], (198, 134, 82))
    for gy in (884, 936, 988):
        capsule(0, gy, W, gy, 3, WOOD_DARK, 0.55)
    for gx in (180, 470, 760):
        capsule(gx, 856, gx - 26, H, 3, WOOD_DARK, 0.4)
    # soft contact shadow under robot
    ellipse(512, 908, 250, 34, (90, 50, 26), 0.35, soft=26)


def loaf():
    """The hilariously lopsided sourdough: one heroic dome, one side
    sagging sadly over the edge of the tray, tilted as a whole."""
    # tray first (tilted), loaf sits on it
    rrect(522, 348, 306, 22, 18, (110, 118, 132), 1.0, rot=0.055)
    rrect(522, 338, 306, 14, 12, (176, 186, 198), 1.0, rot=0.055)
    rrect(522, 330, 286, 8, 7, (206, 214, 224), 1.0, rot=0.055)
    # dark crust silhouette: union of blobs, drawn expanded
    blobs = [
        (398, 224, 192, 112, -0.10),   # heroic left dome
        (578, 254, 142, 84, 0.18),     # middle shoulder
        (712, 312, 78, 96, 0.42),      # sagging droop melting over the edge
        (742, 382, 46, 52, 0.3),       # droop tip, well past the tray
        (298, 276, 92, 66, -0.2),      # left cheek
    ]
    for cx, cy, rx, ry, rot in blobs:
        ellipse(cx, cy + 8, rx + 7, ry + 7, CRUST_DARK, 1.0, rot)
    for cx, cy, rx, ry, rot in blobs:
        ellipse(cx, cy, rx, ry, CRUST, 1.0, rot)
    # golden top light
    ellipse(390, 182, 146, 64, CRUST_LIGHT, 0.85, rot=-0.12, soft=30)
    ellipse(576, 224, 98, 44, CRUST_LIGHT, 0.7, rot=0.14, soft=26)
    # a slightly-too-dark patch on the droop (he tried his best)
    ellipse(726, 340, 34, 62, (150, 88, 36), 0.45, rot=0.42, soft=20)
    # flour dusting on top
    ellipse(428, 156, 92, 26, WHITE, 0.5, rot=-0.1, soft=22)
    ellipse(606, 200, 56, 18, WHITE, 0.4, rot=0.15, soft=18)
    # scoring slashes across the dome
    for sx, sy, ln in ((326, 200, 78), (426, 174, 92), (526, 198, 72)):
        pts = [(sx - ln / 2 + ln * i / 12,
                sy + 18 - 36 * i / 12 - 10 * math.sin(i / 12 * math.pi))
               for i in range(13)]
        # dark crust lip under the pale slit, so the score reads as a
        # cut in the crust rather than a squiggle of icing
        polyline([(x, y + 5) for x, y in pts], 12, CRUST_DARK, 0.55)
        polyline(pts, 9, SCORE, 0.95)
        polyline([(x, y - 3) for x, y in pts], 3.5, (255, 246, 216), 0.9)
    # one slash sliding sadly down the droop
    polyline([(676, 278), (706, 312), (728, 350)], 10, CRUST_DARK, 0.5)
    polyline([(676, 272), (706, 306), (728, 344)], 8, SCORE, 0.85)
    # steam curls
    for sx, phase in ((350, 0.0), (470, 1.6), (590, 3.1)):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((sx + 24 * math.sin(t * 5.2 + phase), 112 - t * 76))
        polyline(pts, 7, WHITE, 0.38, soft=10)


def robot():
    # legs and big earnest feet
    capsule(452, 828, 446, 884, 25, TEAL_DARK)
    capsule(572, 828, 580, 884, 25, TEAL_DARK)
    ellipse(438, 898, 62, 26, CORAL)
    ellipse(590, 898, 62, 26, CORAL)
    ellipse(438, 890, 62, 20, (255, 140, 120))
    ellipse(590, 890, 62, 20, (255, 140, 120))

    # arms stretched up, holding the tray high (drawn before body so
    # the shoulders tuck behind it, hands redrawn after the loaf)
    capsule(402, 644, 326, 502, 27, TEAL)
    capsule(326, 502, 272, 366, 24, TEAL)
    capsule(622, 644, 706, 516, 27, TEAL)
    capsule(706, 516, 772, 404, 24, TEAL)
    circle(326, 502, 30, TEAL_DARK)   # elbow joints
    circle(706, 516, 30, TEAL_DARK)
    circle(326, 502, 15, TEAL_LIGHT)
    circle(706, 516, 15, TEAL_LIGHT)
    circle(402, 644, 32, TEAL_DARK)   # shoulder joints
    circle(622, 644, 32, TEAL_DARK)

    # plump little body, chest puffed out with pride
    ellipse(512, 706, 152, 148, TEAL_DARK)
    ellipse(512, 698, 146, 142, TEAL)
    ellipse(462, 636, 74, 62, TEAL_LIGHT, 0.65, soft=34)
    # apron (slightly larger shadow shape behind gives it an edge
    # against the teal body instead of a flat cream trapezoid)
    polygon([(434, 620), (590, 620), (623, 828), (401, 828)], (226, 198, 158))
    polygon([(438, 624), (586, 624), (618, 824), (406, 824)], CREAM)
    capsule(438, 624, 586, 624, 7, CORAL)
    # apron pocket with a tiny wheat sprig
    rrect(512, 772, 55, 41, 13, (226, 198, 158))
    rrect(512, 772, 52, 38, 12, (250, 232, 200))
    capsule(512, 800, 512, 744, 4, (196, 150, 62))
    for k in range(4):
        yy = 790 - k * 13
        ellipse(501, yy, 12, 5, (232, 182, 84), 1.0, rot=-0.85)
        ellipse(523, yy, 12, 5, (232, 182, 84), 1.0, rot=0.85)
    # heart gauge on the chest, glowing
    circle(512, 662, 30, (255, 252, 240))
    # ring so the gauge disc doesn't vanish into the cream apron
    arc(512, 662, 30, 30, 0.0, math.tau, 3, TEAL_DARK, 0.4)
    hx, hy = 512, 666
    circle(hx - 10, hy - 6, 11, CORAL)
    circle(hx + 10, hy - 6, 11, CORAL)
    polygon([(hx - 19, hy - 2), (hx + 19, hy - 2), (hx, hy + 22)], CORAL)

    # neck + head, tilted up toward the loaf
    rrect(512, 566, 34, 26, 10, TEAL_DARK)
    ellipse(512, 486, 138, 118, TEAL_DARK)
    ellipse(512, 478, 132, 112, TEAL)
    ellipse(458, 420, 62, 40, TEAL_LIGHT, 0.7, soft=26)
    # ear dials
    circle(376, 492, 26, CORAL)
    circle(648, 492, 26, CORAL)
    circle(376, 492, 12, (255, 190, 120))
    circle(648, 492, 12, (255, 190, 120))
    arc(512, 478, 124, 104, math.pi * 1.08, math.pi * 1.92, 4, TEAL_DARK, 0.55)
    for rx, ry in ((404, 420), (620, 420), (388, 556), (636, 556)):
        circle(rx, ry, 7, TEAL_DARK, 0.8)
        circle(rx - 2, ry - 2, 3, TEAL_LIGHT, 0.9)
    # face screen
    ellipse(512, 490, 106, 88, FACE)
    # big earnest eyes looking up at the loaf
    for ex in (466, 558):
        ellipse(ex, 474, 26, 36, INK)
        circle(ex - 8, 458, 10, WHITE)
        circle(ex + 10, 488, 5, WHITE, 0.9)
    # raised hopeful brows
    arc(466, 446, 30, 16, math.pi * 1.15, math.pi * 1.85, 6, INK)
    arc(558, 446, 30, 16, math.pi * 1.15, math.pi * 1.85, 6, INK)
    # rosy cheeks
    ellipse(428, 522, 26, 15, CHEEK, 0.75, soft=10)
    ellipse(596, 522, 26, 15, CHEEK, 0.75, soft=10)
    # proud little open smile
    ellipse(512, 528, 30, 24, (122, 58, 58))
    ellipse(512, 540, 20, 12, (244, 130, 130))
    ellipse(512, 514, 34, 16, FACE)  # carve the top of the mouth oval

    # chef hat, slightly askew
    ellipse(448, 398, 60, 44, WHITE, 1.0, rot=-0.18)
    ellipse(528, 376, 72, 52, WHITE, 1.0, rot=-0.08)
    ellipse(598, 402, 52, 40, WHITE, 1.0, rot=0.1)
    ellipse(520, 404, 102, 42, WHITE)
    ellipse(470, 384, 44, 26, (244, 238, 226), 0.8, rot=-0.15, soft=14)
    rrect(516, 414, 104, 20, 12, (246, 240, 228), 1.0, rot=-0.045)
    capsule(428, 400, 604, 386, 4, (228, 218, 198), 0.8)
    # pleats + lower shadow on the band: the puff is hidden behind the
    # tray, so the band itself has to say "chef hat", not "headband"
    for px in range(452, 592, 28):
        top = 404 - (px - 516) * 0.045
        capsule(px, top, px - 3, top + 20, 3, (226, 212, 190), 0.45)


def hands_and_flour():
    # oven mitts gripping the tray edges
    for hx, hy, rot in ((266, 362, -0.5), (780, 402, 0.55)):
        ellipse(hx, hy, 42, 34, CORAL, 1.0, rot)
        ellipse(hx, hy - 8, 34, 24, (255, 140, 120), 0.9, rot)
        for k in (-1, 0, 1):
            capsule(hx + k * 18, hy - 20, hx + k * 20, hy + 16, 4,
                    (214, 82, 70), 0.8)
    rng = random.Random(7)
    # flour dusted all over the robot: head, cheek, apron, mitts
    spots = [(446, 392), (592, 398), (512, 700), (452, 780), (580, 760),
             (272, 350), (774, 390), (470, 590), (566, 610)]
    for cx, cy in spots:
        for _ in range(16):
            a = rng.uniform(0, math.tau)
            d = rng.uniform(0, 30)
            circle(cx + d * math.cos(a), cy + d * math.sin(a) * 0.7,
                   rng.uniform(2, 7), WHITE, rng.uniform(0.35, 0.85), soft=3)
    # flour handprint on the apron
    circle(452, 716, 15, WHITE, 0.85, soft=4)
    for k in range(4):
        capsule(440 + k * 9, 706, 436 + k * 10, 684, 5, WHITE, 0.85, soft=3)
    # scattered flour + puffs on the counter
    for _ in range(90):
        x = rng.uniform(40, 984)
        y = rng.uniform(838, 1006)
        circle(x, y, rng.uniform(2, 8), WHITE, rng.uniform(0.25, 0.7), soft=4)
    ellipse(330, 862, 90, 18, WHITE, 0.55, soft=16)
    ellipse(700, 868, 80, 16, WHITE, 0.5, soft=16)
    # flour sack, left of the robot
    polygon([(196, 852), (214, 742), (300, 742), (318, 852)], (238, 222, 196))
    ellipse(257, 744, 46, 16, WHITE)
    ellipse(257, 736, 30, 13, WHITE)
    capsule(214, 790, 302, 790, 5, CORAL, 0.9)
    capsule(257, 842, 257, 806, 4, (196, 150, 62))
    for k in range(3):
        yy = 838 - k * 11
        ellipse(246, yy, 12, 5, (232, 182, 84), 1.0, rot=-0.7)
        ellipse(268, yy, 12, 5, (232, 182, 84), 1.0, rot=0.7)
    # rolling pin, right
    capsule(742, 884, 912, 856, 22, (222, 176, 120))
    capsule(716, 888, 748, 882, 10, WOOD_DARK)
    capsule(906, 858, 938, 852, 10, WOOD_DARK)
    # proud sparkles around the loaf
    for sx, sy, sr in ((176, 210, 30), (856, 196, 36), (902, 330, 24),
                       (128, 380, 22), (790, 96, 24), (238, 104, 20)):
        star(sx, sy, sr, (255, 205, 92), 0.95)
    # drifting flour motes in the light
    for _ in range(70):
        circle(rng.uniform(30, 994), rng.uniform(60, 780),
               rng.uniform(1.5, 4), WHITE, rng.uniform(0.25, 0.6), soft=3)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pix[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    background()
    counter()
    robot()          # body/arms/head (arms reach up behind the tray)
    loaf()           # tray + lopsided loaf above his head
    hands_and_flour()
    try:
        os.makedirs("/output", exist_ok=True)
        out = "/output/entry.png"
        size = write_png(out)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        size = write_png(out)
    print("wrote %s (%d bytes, %dx%d)" % (out, size, W, H))


if __name__ == "__main__":
    main()
