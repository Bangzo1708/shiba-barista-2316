#!/usr/bin/env python3
"""Shiba Barista Latte Art Sprint - one original picture, stdlib only.

Draws a focused Shiba Inu barista pouring latte art into a ceramic cup
with a tiny scanline rasterizer (supersampled 2x, box-downsampled),
then writes a PNG by hand with struct + zlib. Deterministic.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
IW, IH = W * SS, H * SS
buf = bytearray(IW * IH * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


# palette
CREAM = C("#fff3df")
WALL_TOP = C("#f9e7c8")
WALL_BOT = C("#eebd8d")
WOOD = C("#9a5a33")
WOOD_D = C("#75401f")
WOOD_L = C("#bd7c47")
TEAL = C("#176b63")
TEAL_D = C("#0f4f49")
TEAL_L = C("#2a8a7f")
FUR = C("#e08a3c")
FUR_D = C("#c46a24")
FUR_L = C("#f2a65a")
URAJIRO = C("#fff1dc")
PINK = C("#f49ab0")
PINK_D = C("#e56b8c")
DARK = C("#3a2418")
COFFEE = C("#6b3a1e")
COFFEE_L = C("#8a5228")
MILK = C("#fff8ec")
SILVER = C("#cfd6da")
SILVER_D = C("#8e9aa1")
SILVER_L = C("#f2f6f7")
RED = C("#c93b3b")
GREEN_BD = C("#2e4a3e")
GOLD = C("#f4b942")


def span(x0, x1, y, color, alpha=255):
    """Fill one internal-resolution scanline span."""
    if y < 0 or y >= IH:
        return
    x0 = max(0, int(round(x0)))
    x1 = min(IW - 1, int(round(x1)))
    if x1 < x0:
        return
    i = (y * IW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        buf[i:i + n * 3] = bytes(color) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = color
        for k in range(i, i + n * 3, 3):
            buf[k] = int(buf[k] * ia + r * a)
            buf[k + 1] = int(buf[k + 1] * ia + g * a)
            buf[k + 2] = int(buf[k + 2] * ia + b * a)


def rect(x, y, w, h, color, alpha=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(x * SS, (x + w) * SS - 1, yy, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    y0 = int((cy - ry) * SS)
    y1 = int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        t = ((yy / SS) - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
        span((cx - dx) * SS, (cx + dx) * SS, yy, color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def polygon(points, color, alpha=255):
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(points)
    for yy in range(y0, y1 + 1):
        y = yy / SS
        xs = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(xs[i] * SS, xs[i + 1] * SS, yy, color, alpha)


def rrect(x, y, w, h, r, color, alpha=255):
    rect(x + r, y, w - 2 * r, h, color, alpha)
    rect(x, y + r, w, h - 2 * r, color, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, color, alpha)


def line(x1, y1, x2, y2, w, color, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist * 1.6))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, color, alpha)


def polyline(points, w, color, alpha=255):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], w, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, w, color, alpha=255):
    steps = max(8, int(abs(a1 - a0) * 40))
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, w, color, alpha)


def heart(cx, cy, s, color, alpha=255):
    pts = []
    for i in range(64):
        t = 2 * math.pi * i / 64
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s / 16, cy - y * s / 16))
    polygon(pts, color, alpha)


FONT = {
    "S": ("111", "100", "111", "001", "111"),
    "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"),
    "B": ("110", "101", "110", "101", "110"),
    "A": ("010", "101", "111", "101", "101"),
    "M": ("101", "111", "111", "101", "101"),
    "E": ("111", "100", "110", "100", "111"),
    "N": ("101", "111", "111", "111", "101"),
    "U": ("101", "101", "101", "101", "111"),
    "L": ("100", "100", "100", "100", "111"),
    "T": ("111", "010", "010", "010", "010"),
    "P": ("110", "101", "110", "100", "100"),
    "W": ("101", "101", "111", "111", "101"),
}


def text(s, x, y, px, color, alpha=255):
    cx = x
    for ch in s:
        glyph = FONT.get(ch)
        if glyph:
            for row, bits in enumerate(glyph):
                for col, bit in enumerate(bits):
                    if bit == "1":
                        rect(cx + col * px, y + row * px, px * 0.86,
                             px * 0.86, color, alpha)
        cx += px * 4


def sparkle(cx, cy, s, color=GOLD):
    polygon([(cx, cy - s), (cx + s * 0.28, cy - s * 0.28),
             (cx + s, cy), (cx + s * 0.28, cy + s * 0.28),
             (cx, cy + s), (cx - s * 0.28, cy + s * 0.28),
             (cx - s, cy), (cx - s * 0.28, cy - s * 0.28)], color)


def bean(cx, cy, ang):
    # coffee bean: rotated ellipse approximated by sampled polygon
    pts = []
    for i in range(28):
        t = 2 * math.pi * i / 28
        ex, ey = 17 * math.cos(t), 11 * math.sin(t)
        pts.append((cx + ex * math.cos(ang) - ey * math.sin(ang),
                    cy + ex * math.sin(ang) + ey * math.cos(ang)))
    polygon(pts, C("#5a3418"))
    dx, dy = math.cos(ang), math.sin(ang)
    polyline([(cx - 13 * dx, cy - 13 * dy), (cx, cy),
              (cx + 13 * dx, cy + 13 * dy)], 4, C("#2f1a0c"))


def draw():
    # ---- warm cafe wall, vertical gradient
    for yy in range(IH):
        t = yy / IH
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        span(0, IW - 1, yy, col)
    # wall panel stripes
    for x in range(0, 1024, 128):
        rect(x, 0, 5, 760, C("#ffffff"), 36)

    # ---- arched window, left, daylight + awning hint
    rrect(48, 92, 212, 330, 96, C("#8a5a36"))
    rrect(64, 108, 180, 298, 82, C("#bfe3ee"))
    ellipse(154, 300, 95, 130, C("#dff3f8"))
    circle(112, 176, 34, GOLD)
    ellipse(196, 196, 52, 20, C("#ffffff"), 210)
    ellipse(116, 252, 62, 22, C("#ffffff"), 190)
    rect(148, 108, 10, 298, C("#8a5a36"))
    rect(64, 252, 180, 10, C("#8a5a36"))
    for i in range(6):  # awning scallops
        circle(72 + i * 34, 96, 20, RED if i % 2 == 0 else CREAM)
    rect(52, 66, 204, 26, RED)
    for i in range(3):
        rect(86 + i * 68, 66, 34, 26, CREAM)

    # ---- menu board, right
    rrect(742, 74, 238, 252, 14, C("#6b4423"))
    rrect(756, 88, 210, 224, 8, GREEN_BD)
    text("MENU", 806, 104, 9, CREAM)
    line(782, 162, 940, 162, 4, GOLD)
    text("LATTE", 782, 182, 6, C("#ffe9bd"))
    text("PAW", 782, 226, 6, C("#ffe9bd"))
    for yy in (196, 240):
        for i in range(4):
            circle(912 + i * 14, yy, 3, CREAM)
    heart(862, 292, 22, PINK)
    arc(896, 292, 18, 13, -1.2, 1.2, 5, CREAM)

    # ---- shelf with jars and cups, mid-right background
    rect(700, 392, 282, 14, WOOD_D)
    for i, col in enumerate((TEAL_L, RED, GOLD)):
        x = 724 + i * 62
        rrect(x, 344, 42, 50, 8, C("#f7e8cf"))
        rect(x, 344, 42, 12, col)
        ellipse(x + 21, 376, 13, 9, COFFEE_L)
    rrect(916, 330, 48, 64, 8, C("#e9f2f0"))
    ellipse(940, 366, 15, 20, COFFEE)

    # ---- pendant lamps + string lights
    for cx in (352, 640):
        line(cx, 0, cx, 74, 5, DARK)
        polygon([(cx - 52, 122), (cx + 52, 122), (cx + 24, 70),
                 (cx - 24, 70)], TEAL_D)
        circle(cx, 128, 17, C("#ffd98a"))
        ellipse(cx, 150, 66, 30, C("#ffdf9e"), 70)
    pts = [(x, 36 + 26 * math.sin(x / 150.0)) for x in range(250, 760, 18)]
    polyline(pts, 3, C("#7a4a26"))
    for i, (x, y) in enumerate(pts[::2]):
        circle(x, y + 10, 7, GOLD if i % 2 else PINK)

    # ---- counter
    rect(0, 748, 1024, 276, WOOD)
    rect(0, 748, 1024, 30, WOOD_L)
    rect(0, 774, 1024, 8, WOOD_D)
    for x in range(40, 1024, 150):
        rect(x, 790, 6, 234, WOOD_D, 120)
    for yy in (856, 940):
        rect(0, yy, 1024, 5, WOOD_D, 90)
    ellipse(470, 792, 330, 34, C("#000000"), 42)   # soft shadow under Shiba
    ellipse(742, 918, 225, 40, C("#000000"), 55)   # shadow under cup

    # ================= SHIBA =================
    # tail curling up behind, right of body
    arc(648, 640, 66, 96, -2.4, 1.5, 52, FUR)
    arc(648, 640, 66, 96, -2.4, 1.5, 30, FUR_L)
    circle(612, 556, 30, URAJIRO)

    # torso: cream shirt, then teal apron
    polygon([(300, 800), (322, 560), (420, 512), (540, 512),
             (622, 566), (640, 800)], CREAM)
    polygon([(348, 800), (366, 586), (470, 548), (574, 586),
             (592, 800)], TEAL)
    polygon([(348, 800), (366, 586), (400, 574), (392, 800)], TEAL_L)
    line(392, 560, 366, 640, 16, TEAL_D)   # apron straps
    line(548, 560, 574, 640, 16, TEAL_D)
    rect(348, 700, 244, 14, TEAL_D)        # waist tie band
    rrect(428, 722, 92, 62, 10, TEAL_D)    # pocket
    rrect(436, 730, 76, 46, 8, TEAL)
    heart(474, 754, 17, PINK)
    # name tag with paw
    rrect(516, 606, 66, 40, 7, C("#ffffff"))
    text("PAW", 524, 613, 4.4, TEAL_D)
    circle(568, 636, 5, FUR_D)
    for dx, dy in ((-9, -6), (0, -9), (9, -6)):
        circle(568 + dx, 636 + dy, 3.4, FUR_D)
    # red neckerchief
    polygon([(408, 520), (532, 520), (470, 592)], RED)
    circle(470, 528, 17, C("#a82c2c"))

    # left arm resting on counter, paw steadying the saucer side
    line(350, 610, 268, 724, 74, CREAM)
    line(300, 672, 252, 742, 62, FUR)
    ellipse(240, 756, 52, 34, FUR)
    ellipse(240, 764, 40, 24, URAJIRO)
    for dx in (-26, 0, 26):
        line(240 + dx, 736, 240 + dx, 756, 5, FUR_D)

    # ears (behind head)
    polygon([(268, 300), (252, 118), (392, 196)], FUR_D)
    polygon([(292, 272), (282, 160), (362, 206)], PINK)
    polygon([(592, 300), (614, 118), (472, 196)], FUR_D)
    polygon([(570, 272), (582, 160), (500, 206)], PINK)

    # head
    ellipse(432, 356, 212, 192, FUR)
    ellipse(432, 300, 196, 150, FUR_L)          # lit crown
    ellipse(432, 452, 168, 112, URAJIRO)        # cream cheeks / urajiro
    ellipse(330, 430, 84, 76, URAJIRO)
    ellipse(534, 430, 84, 76, URAJIRO)
    ellipse(432, 478, 92, 62, C("#fff8ec"))     # muzzle
    # brow dots (classic Shiba markings)
    ellipse(352, 318, 30, 17, URAJIRO)
    ellipse(512, 318, 30, 17, URAJIRO)

    # barista flat cap, teal with gold button, tilted with effort
    polygon([(268, 252), (300, 168), (470, 128), (596, 196),
             (600, 252), (470, 214), (330, 228)], TEAL)
    polygon([(268, 252), (330, 228), (470, 214), (600, 252),
             (596, 282), (432, 248), (276, 282)], TEAL_D)
    ellipse(432, 170, 120, 34, TEAL_L)
    circle(432, 146, 15, GOLD)
    heart(432, 196, 15, CREAM)

    # focused face: eyes locked down-right on the cup
    for ex in (356, 508):
        ellipse(ex, 382, 27, 33, C("#ffffff"))
        circle(ex + 11, 394, 17, DARK)
        circle(ex + 16, 387, 6, C("#ffffff"))
        arc(ex, 368, 30, 24, math.pi * 1.08, math.pi * 1.92, 9, DARK)
    # concentrated brows slanting in
    line(318, 338, 388, 356, 13, FUR_D)
    line(546, 338, 476, 356, 13, FUR_D)
    # nose + determined little mouth + tongue tip of concentration
    ellipse(432, 452, 30, 21, DARK)
    ellipse(421, 445, 10, 6, C("#7a5a48"))
    line(432, 472, 432, 490, 6, DARK)
    arc(414, 488, 20, 15, 0.15, math.pi * 0.92, 6, DARK)
    arc(452, 488, 20, 15, 0.08, math.pi * 0.85, 6, DARK)
    polygon([(458, 502), (492, 506), (486, 540), (462, 536)], PINK)
    line(476, 510, 476, 532, 4, PINK_D)
    # blush + one sweat drop of effort (the gentle joke)
    ellipse(300, 452, 34, 19, PINK, 150)
    ellipse(564, 452, 34, 19, PINK, 150)
    polygon([(628, 300), (606, 344), (650, 344)], C("#8fd4ee"))
    circle(628, 344, 22, C("#8fd4ee"))
    ellipse(620, 338, 7, 11, C("#ffffff"), 200)

    # right arm reaching out low (clear of the name tag), forearm
    # disappearing behind the pitcher, paw reappearing on its handle
    line(596, 648, 668, 634, 70, CREAM)
    line(648, 638, 806, 606, 54, FUR)

    # ---- milk pitcher, tilted, spout over the cup
    # handle first (behind body), paw wraps it on the far side
    arc(800, 584, 48, 64, -1.35, 1.35, 19, SILVER_D)
    arc(800, 584, 48, 64, -1.35, 1.35, 10, SILVER)
    polygon([(668, 504), (802, 488), (826, 640), (694, 670),
             (654, 584)], SILVER_D)               # outline shell
    polygon([(676, 512), (796, 497), (818, 634), (700, 661),
             (664, 584)], SILVER)
    polygon([(676, 512), (728, 507), (720, 656), (700, 661),
             (664, 584)], SILVER_L)
    polygon([(796, 497), (818, 634), (780, 646), (766, 503)], SILVER_D)
    ellipse(738, 503, 66, 19, SILVER_D)          # rim
    ellipse(738, 501, 54, 14, MILK)              # milk surface
    polygon([(680, 508), (600, 562), (612, 580), (680, 584)],
            SILVER_D)                            # spout, outlined
    polygon([(678, 516), (610, 564), (678, 576)], SILVER_L)
    line(700, 556, 714, 636, 10, C("#ffffff"), 170)          # shine
    heart(748, 584, 16, TEAL)
    # paw gripping the handle, fingers curled over it
    ellipse(824, 600, 40, 44, FUR)
    ellipse(830, 612, 28, 32, URAJIRO)
    for dy in (-26, -4, 18):
        line(800, 600 + dy, 824, 600 + dy, 6, FUR_D)

    # ---- the pour: one curved milk stream, spout tip to cup heart,
    # with a soft warm shadow so the white reads on the cream wall
    stream = [(606, 570), (622, 630), (660, 688), (706, 728), (738, 746)]
    polyline([(x + 5, y + 4) for x, y in stream], 17, C("#d9a05f"), 110)
    polyline(stream, 13, MILK)
    polyline(stream, 6, C("#ffffff"))
    circle(740, 750, 12, MILK)
    for x, y, r in ((692, 706, 6), (650, 656, 5), (720, 734, 5)):
        circle(x, y, r, MILK)

    # ---- big ceramic cup in the foreground
    ellipse(742, 922, 208, 42, C("#e8ded0"))     # saucer
    ellipse(742, 912, 208, 42, C("#fffaf2"))
    ellipse(742, 910, 150, 29, C("#ead9c4"))
    arc(918, 828, 62, 66, -1.25, 1.25, 26, TEAL_D)   # handle
    arc(918, 828, 62, 66, -1.25, 1.25, 15, TEAL)
    polygon([(574, 764), (910, 764), (872, 902), (612, 902)], TEAL)
    polygon([(574, 764), (648, 764), (646, 902), (612, 902)], TEAL_L)
    polygon([(910, 764), (872, 902), (820, 902), (842, 764)], TEAL_D)
    ellipse(742, 902, 130, 24, TEAL_D)
    heart(742, 848, 30, CREAM)
    circle(664, 852, 7, GOLD)
    circle(820, 852, 7, GOLD)
    # rim + coffee surface with latte art
    ellipse(742, 762, 172, 56, C("#fffaf2"))
    ellipse(742, 762, 156, 47, COFFEE)
    ellipse(742, 758, 138, 39, COFFEE_L)
    # rosetta leaves fanning under the heart
    for i, dx in enumerate((-72, -48, -24, 24, 48, 72)):
        ellipse(742 + dx, 776 - abs(dx) // 6, 17, 8, MILK)
    heart(742, 750, 46, MILK)
    heart(742, 752, 30, C("#ffe9c9"))
    circle(742, 724, 8, MILK)
    # steam curls, kept clear of the pitcher so they never cross it
    for sx in (628, 868):
        pts = [(sx + 14 * math.sin(t / 24.0), 706 - t)
               for t in range(0, 76, 8)]
        polyline(pts, 9, C("#ffffff"), 130)

    # ---- counter props: croissant plate, beans, plant, spoon
    ellipse(150, 884, 104, 30, C("#fffaf2"))
    ellipse(150, 878, 104, 30, C("#ead9c4"))
    for i, dx in enumerate((-52, -18, 18, 52)):
        ellipse(150 + dx, 856 - (14 if i in (1, 2) else 0),
                34, 26, C("#d98e3f"))
        ellipse(150 + dx - 8, 848 - (14 if i in (1, 2) else 0),
                16, 10, C("#f0b264"))
    bean(392, 884, 0.5)
    bean(448, 916, -0.4)
    bean(520, 888, 1.1)
    bean(958, 962, 0.3)
    rrect(52, 700, 64, 58, 8, RED)               # little plant pot
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        ex = 84 + 52 * math.sin(ang)
        ey = 700 - 58 * math.cos(ang)
        line(84, 706, ex, ey, 9, C("#3e8e4f"))
        ellipse(ex, ey, 17, 11, C("#57b368"))
    line(560, 946, 668, 924, 11, SILVER_D)       # spoon
    ellipse(690, 920, 30, 15, SILVER)

    # sparkles of a pour going perfectly
    sparkle(612, 700, 20)
    sparkle(896, 700, 16)
    sparkle(856, 452, 18)
    sparkle(196, 560, 15)


def write_png(path):
    # box downsample SSxSS -> final pixels, filter byte 0 per row
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                i = ((y * SS + dy) * IW + x * SS) * 3
                for dx in range(SS):
                    j = i + dx * 3
                    r += buf[j]
                    g += buf[j + 1]
                    b += buf[j + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    out_dir = "/output"
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
