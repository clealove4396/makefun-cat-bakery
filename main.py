#!/usr/bin/env python3
"""A Cat Secretly Running a Christmas Bakery — picture contest entry.

Pure standard library. Draws a 1024x1024 scene on a 2x supersampled
raster canvas (scanline shapes, no PIL) and encodes a PNG with
zlib/struct. Writes /output/entry.png, falling back to
./output/entry.png when /output is not writable.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
S = 2  # supersampling factor for anti-aliasing
CW, CH = W * S, H * S
random.seed(1225)


def C(hexstr, a=255):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


# palette
INK = C("#3a2118")
WALL_T, WALL_B = C("#4a2c3d"), C("#2e1a2b")
WOOD_D, WOOD, WOOD_L = C("#5b3520"), C("#7a4a28"), C("#9a6538")
CREAM, PAPER = C("#fff3d6"), C("#f7e3b8")
RED, RED_D = C("#c0392b"), C("#8e2418")
GREEN, GREEN_D, GREEN_L = C("#2e7d4f"), C("#1c5233"), C("#57a773")
GOLD, GOLD_L = C("#e8a93d"), C("#ffd97a")
TEAL, TEAL_D = C("#2a7f7f"), C("#1a5656")
CAT, CAT_D, CAT_L = C("#e8862e"), C("#b85c14"), C("#f7b267")
PINK = C("#f2a0a8")
NIGHT, NIGHT_L = C("#16283f"), C("#2c4a6b")
SNOW = C("#eef4fb")
GINGER, GINGER_D = C("#a05a2c"), C("#7a3f1a")
GREY, GREY_D = C("#9aa3ad"), C("#6b747e")
WHITE = C("#ffffff")
BLACK = C("#201410")


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    # ---- low level span fill (device coords) ----
    def _span(self, y, x0, x1, col):
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0); x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        r, g, b, a = col
        base = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if a >= 255:
            self.px[base:base + n * 3] = bytes((r, g, b)) * n
        else:
            ia = 255 - a
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = (r * a + px[i] * ia) // 255
                px[i + 1] = (g * a + px[i + 1] * ia) // 255
                px[i + 2] = (b * a + px[i + 2] * ia) // 255

    def _rows(self, y0, y1, span_fn, col):
        for y in range(max(0, int(y0)), min(CH - 1, int(y1)) + 1):
            s = span_fn(y)
            if s:
                self._span(y, int(s[0]), int(s[1]), col)

    # ---- shapes (logical 1024 coords) ----
    def rect(self, x, y, w, h, col):
        x0, x1 = int(x * S), int((x + w) * S) - 1
        for yy in range(int(y * S), int((y + h) * S)):
            self._span(yy, x0, x1, col)

    def rrect(self, x, y, w, h, rad, col):
        def span(yy):
            ly = yy / S
            dy = 0.0
            if ly < y + rad:
                dy = (y + rad) - ly
            elif ly > y + h - rad:
                dy = ly - (y + h - rad)
            if dy <= 0:
                return (x * S, (x + w) * S)
            if dy >= rad:
                return None
            dx = rad - math.sqrt(rad * rad - dy * dy)
            return ((x + dx) * S, (x + w - dx) * S)
        self._rows(y * S, (y + h) * S, span, col)

    def ellipse(self, cx, cy, rx, ry, col):
        def span(yy):
            t = (yy / S - cy) / ry
            if abs(t) >= 1:
                return None
            dx = rx * math.sqrt(1 - t * t)
            return ((cx - dx) * S, (cx + dx) * S)
        self._rows((cy - ry) * S, (cy + ry) * S, span, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def polygon(self, pts, col):
        ys = [p[1] for p in pts]
        n = len(pts)
        def span(yy):
            ly = yy / S
            xs = []
            for i in range(n):
                x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % n]
                if (y1 <= ly < y2) or (y2 <= ly < y1):
                    xs.append(x1 + (ly - y1) * (x2 - x1) / (y2 - y1))
            if len(xs) < 2:
                return None
            return (min(xs) * S, max(xs) * S)
        self._rows(min(ys) * S, max(ys) * S, span, col)

    def line(self, x1, y1, x2, y2, wdt, col):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.0, wdt * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, col)

    def polyline(self, pts, wdt, col):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], wdt, col)

    def arc(self, cx, cy, rx, ry, a0, a1, wdt, col):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / max(1.0, wdt * 0.4)))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], wdt, col)
            prev = p

    def ellipse_outline(self, cx, cy, rx, ry, wdt, col):
        self.arc(cx, cy, rx, ry, 0, math.tau, wdt, col)

    def rrect_outline(self, x, y, w, h, rad, wdt, col):
        self.line(x + rad, y, x + w - rad, y, wdt, col)
        self.line(x + rad, y + h, x + w - rad, y + h, wdt, col)
        self.line(x, y + rad, x, y + h - rad, wdt, col)
        self.line(x + w, y + rad, x + w, y + h - rad, wdt, col)
        self.arc(x + rad, y + rad, rad, rad, math.pi, 1.5 * math.pi, wdt, col)
        self.arc(x + w - rad, y + rad, rad, rad, 1.5 * math.pi, math.tau, wdt, col)
        self.arc(x + w - rad, y + h - rad, rad, rad, 0, 0.5 * math.pi, wdt, col)
        self.arc(x + rad, y + h - rad, rad, rad, 0.5 * math.pi, math.pi, wdt, col)

    def glow(self, cx, cy, r, col):
        for i in range(6, 0, -1):
            self.circle(cx, cy, r * i / 6, (col[0], col[1], col[2], 14))

    def gradient(self, y0, y1, top, bot):
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1.0, (y1 - y0))
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,)
            self._span(yy, 0, CW - 1, col)


# ---- tiny 5x7 bitmap font (only glyphs we need) ----
FONT = {
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    " ": ["00000"] * 7,
}


def text(cv, s, cx, cy, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    y = cy - 3.5 * scale
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    cv.rect(x + gx * scale, y + gy * scale, scale + 0.6, scale + 0.6, col)
        x += 6 * scale


# ================= scene pieces =================

def string_lights(cv, x0, x1, ytop, sag, n):
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((x0 + (x1 - x0) * t, ytop + sag * 4 * t * (1 - t)))
    cv.polyline(pts, 3, C("#241418"))
    cols = [C("#ffd97a"), C("#ff6b5e"), C("#7fd08c"), C("#6bb8ff"), C("#ffb3d9")]
    for i in range(n):
        t = (i + 0.5) / n
        x = x0 + (x1 - x0) * t
        y = ytop + sag * 4 * t * (1 - t)
        col = cols[i % len(cols)]
        cv.line(x, y, x, y + 12, 3, C("#241418"))
        cv.glow(x, y + 24, 30, col)
        cv.ellipse(x, y + 24, 8, 11, col)
        cv.circle(x - 3, y + 19, 3, C("#ffffff", 200))


def wreath(cv, cx, cy, r):
    cv.circle(cx, cy, r + 6, GREEN_D)
    for i in range(28):
        a = i / 28 * math.tau
        rr = r + random.uniform(-5, 5)
        cv.circle(cx + rr * math.cos(a), cy + rr * math.sin(a),
                  random.uniform(13, 20), GREEN if i % 2 else GREEN_L)
    for i in range(12):
        a = i / 12 * math.tau + 0.3
        cv.circle(cx + r * math.cos(a), cy + r * math.sin(a), 6, RED)
        cv.circle(cx + r * math.cos(a) - 2, cy + r * math.sin(a) - 2, 2, C("#ffb3ab"))
    # bow
    cv.polygon([(cx, cy + r + 4), (cx - 30, cy + r - 12), (cx - 26, cy + r + 26)], RED)
    cv.polygon([(cx, cy + r + 4), (cx + 30, cy + r - 12), (cx + 26, cy + r + 26)], RED_D)
    cv.circle(cx, cy + r + 4, 10, RED_D)


def gingerbread(cv, cx, cy, s, icing):
    # limbs (outlined, chunky)
    for (x2, y2) in [(cx - 34 * s, cy + 6 * s), (cx + 34 * s, cy + 6 * s),
                     (cx - 20 * s, cy + 52 * s), (cx + 20 * s, cy + 52 * s)]:
        cv.line(cx, cy + 14 * s, x2, y2, 21 * s, GINGER_D)
        cv.line(cx, cy + 14 * s, x2, y2, 15 * s, GINGER)
    cv.ellipse(cx, cy + 16 * s, 20 * s, 26 * s, GINGER_D)
    cv.ellipse(cx, cy + 14 * s, 17 * s, 23 * s, GINGER)
    cv.circle(cx, cy - 22 * s, 19 * s, GINGER_D)
    cv.circle(cx, cy - 23 * s, 16.5 * s, GINGER)
    # icing face + buttons
    cv.circle(cx - 6 * s, cy - 26 * s, 2.6 * s, icing)
    cv.circle(cx + 6 * s, cy - 26 * s, 2.6 * s, icing)
    cv.arc(cx, cy - 20 * s, 7 * s, 6 * s, 0.15 * math.pi, 0.85 * math.pi, 2.6 * s, icing)
    for i, bc in enumerate([RED, GREEN_L, GOLD]):
        cv.circle(cx, cy + (2 + i * 13) * s, 3.4 * s, bc)
    cv.arc(cx, cy - 4 * s, 13 * s, 7 * s, 0.1 * math.pi, 0.9 * math.pi, 2.6 * s, icing)


def mince_pie(cv, cx, cy, s):
    cv.ellipse(cx, cy + 4 * s, 34 * s, 15 * s, C("#8a4d16"))
    for i in range(9):  # crimped rim
        a = math.pi * i / 8
        cv.circle(cx - 30 * s + i * 7.5 * s, cy - 2 * s + 6 * s * math.sin(a), 6.5 * s, C("#d99a45"))
    cv.ellipse(cx, cy, 30 * s, 13 * s, C("#eab05c"))
    cv.ellipse(cx, cy - 2 * s, 22 * s, 9 * s, C("#f4c87e"))
    # pastry star
    for i in range(5):
        a = -math.pi / 2 + i * math.tau / 5
        cv.line(cx, cy - 3 * s, cx + 13 * s * math.cos(a), cy - 3 * s + 6 * s * math.sin(a),
                5 * s, C("#c97e2c"))
    cv.circle(cx, cy - 3 * s, 3.5 * s, C("#c97e2c"))
    cv.ellipse(cx - 12 * s, cy - 5 * s, 7 * s, 3 * s, C("#ffffff", 120))


def paw_print(cv, cx, cy, s, ang, col):
    ca, sa = math.cos(ang), math.sin(ang)
    def rot(dx, dy):
        return (cx + (dx * ca - dy * sa) * s, cy + (dx * sa + dy * ca) * s)
    p = rot(0, 4); cv.ellipse(p[0], p[1], 9 * s, 7.5 * s, col)
    for dx, dy in [(-10, -5), (-3.5, -9), (3.5, -9), (10, -5)]:
        p = rot(dx, dy); cv.ellipse(p[0], p[1], 3.6 * s, 4.6 * s, col)


def steam(cv, cx, cy, s=1.0):
    for dx in (-14, 0, 14):
        pts = [(cx + dx * s + 7 * s * math.sin(t * 2.4), cy - t * 34 * s)
               for t in [i / 12 for i in range(13)]]
        cv.polyline(pts, 4.5 * s, C("#ffffff", 110))


def draw():
    cv = Canvas()
    # ---- room ----
    cv.gradient(0, 850, WALL_T, WALL_B)
    # wallpaper dots
    for x in range(40, 1024, 86):
        for y in range(50, 830, 86):
            cv.circle(x + (43 if (y // 86) % 2 else 0), y, 4, C("#ffffff", 26))
    # floor
    cv.gradient(845, 1024, C("#6b4023"), C("#452712"))
    for i in range(9):
        y = 845 + i * 22
        cv.line(0, y, 1024, y, 3, C("#3a2010", 160))
    for x in range(0, 1100, 170):
        cv.line(x, 845, x - 90, 1024, 3, C("#3a2010", 120))
    cv.rect(0, 838, 1024, 10, WOOD_D)
    # rug
    cv.ellipse(540, 955, 330, 52, C("#7a2430"))
    cv.ellipse(540, 955, 300, 42, C("#93303e"))
    cv.ellipse(540, 955, 250, 32, C("#7a2430"))

    # ---- snowy window (left) ----
    cv.rrect(58, 96, 316, 356, 90, WOOD_D)
    cv.rrect(74, 112, 284, 324, 76, NIGHT)
    cv.rrect(74, 112, 284, 200, 76, NIGHT_L)
    cv.rect(74, 250, 284, 90, NIGHT)
    # moon + stars
    cv.glow(292, 168, 52, C("#ffe9a8"))
    cv.circle(292, 168, 27, C("#ffeebd"))
    cv.circle(282, 160, 6, C("#ecd28e")); cv.circle(301, 178, 4, C("#ecd28e"))
    for _ in range(46):
        cv.circle(random.uniform(88, 344), random.uniform(126, 330),
                  random.uniform(1.4, 3.2), C("#ffffff", random.randint(120, 235)))
    # snowy rooftops / hills
    cv.polygon([(74, 436), (74, 404), (140, 382), (214, 400), (286, 384),
                (358, 402), (358, 436)], SNOW)
    cv.polygon([(214, 436), (286, 384), (358, 402), (358, 436)], C("#dce9f7"))
    cv.polygon([(96, 402), (150, 362), (204, 402)], C("#22364f"))
    cv.rect(108, 402, 84, 44, C("#2c4258"))
    cv.rect(132, 414, 16, 16, GOLD_L); cv.rect(158, 414, 16, 16, GOLD_L)
    cv.polygon([(90, 404), (150, 358), (210, 404), (196, 404), (150, 370), (104, 404)], SNOW)
    for _ in range(70):  # falling snow
        cv.circle(random.uniform(84, 350), random.uniform(122, 428),
                  random.uniform(2, 4.6), C("#ffffff", random.randint(150, 240)))
    # frame cross + sill
    cv.rect(208, 112, 14, 324, WOOD_D)
    cv.rect(74, 262, 284, 14, WOOD_D)
    cv.rrect_outline(74, 112, 284, 324, 76, 6, C("#2c1a0e"))
    cv.rrect(44, 442, 344, 26, 10, WOOD)
    cv.rrect(44, 442, 344, 9, 5, WOOD_L)
    # candle on sill
    cv.glow(112, 408, 46, C("#ffb84d"))
    cv.rrect(98, 414, 28, 32, 5, RED)
    cv.rect(98, 414, 28, 8, C("#e8e0cc"))
    cv.ellipse(112, 404, 7, 12, GOLD_L)
    cv.ellipse(112, 407, 3.5, 7, C("#fff6d8"))
    # tiny plant
    cv.polygon([(316, 446), (352, 446), (344, 416), (324, 416)], C("#b4562f"))
    for a in (-0.9, -0.4, 0, 0.4, 0.9):
        cv.line(334, 418, 334 + 26 * math.sin(a), 418 - 30 * math.cos(a), 7, GREEN)
        cv.circle(334 + 26 * math.sin(a), 418 - 30 * math.cos(a), 8, GREEN_L)

    # CLOSED sign hanging on the window, flipped shut while he bakes
    cv.line(238, 452, 262, 486, 3, C("#241418"))
    cv.line(344, 452, 320, 486, 3, C("#241418"))
    cv.rrect(226, 486, 140, 62, 10, C("#2c1a0e"))
    cv.rrect(233, 493, 126, 48, 8, PAPER)
    text(cv, "CLOSED", 296, 518, 3.4, RED_D)
    cv.circle(296, 493, 5, GOLD)

    # ---- chalkboard menu (center wall) ----
    cv.rrect(404, 128, 196, 196, 12, WOOD_D)
    cv.rrect(416, 140, 172, 172, 8, C("#24382f"))
    text(cv, "MENU", 502, 168, 4, C("#f2ead2"))
    cv.line(448, 192, 556, 192, 3, C("#f2ead2", 160))
    for i, wdt in enumerate((96, 74, 106, 62)):
        y = 216 + i * 26
        cv.line(440, y, 440 + wdt, y, 5, C("#f2ead2", 200))
        cv.circle(560, y, 4, GOLD_L)
    # chalk pie doodle
    cv.arc(502, 300, 26, 12, 0, math.pi, 4, C("#f2ead2", 220))
    cv.line(476, 300, 528, 300, 4, C("#f2ead2", 220))

    # ---- shelf with jars (top right) ----
    cv.rrect(648, 252, 330, 16, 6, WOOD)
    cv.rrect(648, 252, 330, 6, 3, WOOD_L)
    jar_cols = [C("#d96c4a"), C("#e8b64c"), C("#7fb069"), C("#c95d8f"), C("#5d8fc9")]
    for i, jc in enumerate(jar_cols):
        x = 668 + i * 62
        cv.rrect(x, 196, 46, 58, 10, C("#e9e2d0", 235))
        cv.rrect(x + 5, 214, 36, 36, 8, jc)
        cv.rrect(x + 3, 188, 40, 13, 5, WOOD_D)
        cv.ellipse(x + 14, 224, 6, 12, C("#ffffff", 130))
    # garland under shelf
    pts = [(648 + i * 8, 272 + 16 * math.sin(i / 41 * math.pi * 3)) for i in range(42)]
    cv.polyline(pts, 9, GREEN_D)
    cv.polyline(pts, 5, GREEN)
    for i in range(0, 42, 4):
        cv.circle(pts[i][0], pts[i][1] + 5, 5, RED if i % 8 else GOLD)

    # wreath on wall between board and shelf
    wreath(cv, 642, 150, 44)

    # ---- oven (right) ----
    cv.ellipse(800, 858, 190, 26, C("#000000", 90))  # floor shadow
    cv.rrect(636, 356, 316, 492, 26, C("#37414a"))
    cv.rrect(636, 356, 316, 492, 26, C("#000000", 0))
    cv.rrect(650, 370, 288, 464, 20, C("#46525d"))
    cv.rect(650, 370, 288, 60, C("#525f6b"))  # control panel shading
    # hob rings + kettle + pan of pies
    for hx in (706, 794, 882):
        cv.ellipse(hx, 392, 34, 10, C("#232a30"))
        cv.ellipse(hx, 392, 22, 6.5, C("#39434b"))
    cv.ellipse(706, 376, 30, 20, C("#b03a2e"))
    cv.rrect(688, 348, 36, 22, 8, C("#93302a"))
    cv.arc(706, 352, 22, 16, math.pi, math.tau, 6, INK)
    cv.polygon([(730, 366), (756, 356), (732, 380)], C("#93302a"))
    steam(cv, 752, 350, 0.8)
    # dials — the cat's paw is on the middle one
    for i, dx in enumerate((700, 794, 888)):
        cv.circle(dx, 452, 34, C("#232a30"))
        cv.circle(dx, 452, 27, C("#d8dee3"))
        for k in range(7):
            a = math.pi * (0.75 + k * 0.25)
            cv.line(dx + 17 * math.cos(a), 452 + 17 * math.sin(a),
                    dx + 21 * math.cos(a), 452 + 21 * math.sin(a), 3, INK)
        ang = math.pi * (1.9 if i == 1 else 1.15 + 0.3 * i)
        cv.line(dx, 452, dx + 16 * math.cos(ang), 452 + 16 * math.sin(ang), 5, RED)
        cv.circle(dx, 452, 5, INK)
    # oven door with glowing window, pies baking inside
    cv.rrect(668, 512, 252, 268, 22, C("#2c343b"))
    cv.rrect(686, 536, 216, 196, 16, C("#5a2c10"))
    cv.rrect(686, 536, 216, 196, 16, C("#ff9a3c", 60))
    cv.glow(794, 634, 150, C("#ff9a3c"))
    cv.rect(696, 640, 196, 8, C("#3a1c08"))
    for px in (736, 794, 852):
        mince_pie(cv, px, 628, 0.85)
    cv.rect(696, 700, 196, 8, C("#3a1c08"))
    for px in (750, 826):
        gingerbread(cv, px, 668, 0.42, CREAM)
    cv.rrect_outline(686, 536, 216, 196, 16, 7, C("#171d21"))
    cv.line(700, 560, 760, 716, 16, C("#ffffff", 42))  # glass shine
    cv.line(770, 556, 812, 660, 9, C("#ffffff", 30))
    cv.rrect(676, 492, 236, 20, 10, C("#9aa7b1"))  # handle
    cv.rrect(676, 492, 236, 7, 4, C("#c7d2da"))
    # tea towel on handle
    cv.polygon([(860, 512), (908, 512), (902, 600), (866, 600)], C("#f2ead2"))
    for i in range(3):
        cv.line(864 + i * 14, 518, 868 + i * 13, 594, 6, RED)
    # temperature glow dots
    cv.circle(794, 806, 7, C("#ff6b3c")); cv.glow(794, 806, 26, C("#ff6b3c"))

    # ---- counter (left) ----
    cv.ellipse(250, 858, 240, 24, C("#000000", 90))
    cv.rrect(52, 648, 430, 196, 14, WOOD)
    cv.rrect(40, 624, 454, 36, 12, WOOD_L)
    cv.rrect(40, 624, 454, 12, 6, C("#b57f47"))
    for i in range(3):  # cabinet doors
        x = 76 + i * 138
        cv.rrect(x, 682, 114, 132, 10, C("#6b4023"))
        cv.rrect_outline(x, 682, 114, 132, 10, 4, WOOD_D)
        cv.circle(x + 96, 748, 7, GOLD)
    # garland on counter front
    pts = [(60 + i * 10, 672 + 13 * math.sin(i / 41 * math.pi * 4)) for i in range(42)]
    cv.polyline(pts, 8, GREEN_D); cv.polyline(pts, 4.5, GREEN)
    for i in range(0, 42, 5):
        cv.circle(pts[i][0], pts[i][1] + 4, 4.5, GOLD if i % 10 else RED)

    # tray of gingerbread men on counter
    cv.ellipse(168, 622, 118, 20, C("#8a939c"))
    cv.ellipse(168, 616, 118, 20, C("#c3ccd3"))
    gingerbread(cv, 104, 556, 0.92, CREAM)
    gingerbread(cv, 172, 548, 1.0, C("#ffd9e8"))
    gingerbread(cv, 240, 558, 0.9, CREAM)
    steam(cv, 172, 512, 0.9)
    # plate of mince pies
    cv.ellipse(338, 626, 80, 16, C("#e8e2d2"))
    cv.ellipse(338, 621, 80, 16, C("#fff8e8"))
    mince_pie(cv, 302, 606, 0.9)
    mince_pie(cv, 372, 608, 0.9)
    mince_pie(cv, 336, 590, 0.95)
    steam(cv, 336, 556, 0.85)
    # mixing bowl + rolling pin + flour dust
    cv.polygon([(238, 602), (310, 602), (296, 632), (252, 632)], TEAL)
    cv.ellipse(274, 602, 36, 10, TEAL_D)
    cv.ellipse(274, 600, 28, 7, C("#f7e3b8"))
    cv.line(290, 598, 322, 562, 9, WOOD_L)
    cv.circle(324, 560, 8, WOOD)
    cv.line(96, 640, 196, 640, 16, C("#d9a869"))
    cv.line(78, 640, 98, 640, 9, WOOD_D); cv.line(194, 640, 214, 640, 9, WOOD_D)
    for _ in range(26):
        cv.circle(random.uniform(70, 460), random.uniform(628, 652),
                  random.uniform(2, 5), C("#ffffff", random.randint(70, 150)))

    # ---- mouse assistant on the counter ----
    mx, my = 348, 764
    cv.arc(mx + 26, my + 22, 34, 16, -0.4, 2.4, 5, PINK)  # tail
    cv.ellipse(mx, my + 12, 24, 20, GREY_D)
    cv.ellipse(mx - 2, my + 10, 21, 18, GREY)
    cv.ellipse(mx - 8, my + 16, 12, 11, C("#e8e4da"))
    cv.circle(mx - 16, my - 16, 13, GREY_D); cv.circle(mx - 16, my - 16, 8, PINK)
    cv.circle(mx + 12, my - 20, 13, GREY_D); cv.circle(mx + 12, my - 20, 8, PINK)
    cv.circle(mx - 2, my - 8, 19, GREY)
    cv.ellipse(mx - 16, my - 2, 12, 8, C("#c8ced4"))
    cv.circle(mx - 27, my - 4, 4, PINK)
    cv.circle(mx - 8, my - 12, 4.2, BLACK); cv.circle(mx - 9.5, my - 13.5, 1.5, WHITE)
    for dy in (-4, 0, 4):
        cv.line(mx - 24, my - 2 + dy * 0.4, mx - 42, my - 4 + dy, 1.8, C("#e8e4da"))
    # tiny scarf + spoon held up
    cv.arc(mx - 2, my + 6, 16, 10, 0.1 * math.pi, 0.9 * math.pi, 9, RED)
    cv.line(mx + 14, my + 16, mx + 30, my - 18, 5, GREY)
    cv.line(mx + 30, my - 18, mx + 40, my - 44, 5, WOOD_L)
    cv.ellipse(mx + 43, my - 50, 8, 11, C("#c3ccd3"))
    cv.ellipse(mx - 14, my + 30, 10, 5, PINK); cv.ellipse(mx + 12, my + 30, 10, 5, PINK)
    # sugar cubes he was hauling
    cv.rrect(mx - 58, my + 14, 20, 20, 4, WHITE)
    cv.rrect(mx - 46, my - 4, 18, 18, 4, C("#f2f2f2"))
    cv.rrect_outline(mx - 58, my + 14, 20, 20, 4, 2.5, C("#c9d2da"))

    # ---- flour sack + paw-print trail on floor ----
    cv.polygon([(96, 958), (196, 958), (182, 862), (110, 862)], C("#d9c49a"))
    cv.polygon([(96, 958), (146, 958), (140, 862), (110, 862)], C("#c9b183"))
    cv.rrect(106, 848, 80, 24, 10, C("#e8d9b5"))
    cv.ellipse(146, 850, 34, 10, WHITE)
    paw_print(cv, 146, 918, 1.5, 0, RED_D)
    for i, (px, py, ang) in enumerate([(238, 946, -0.5), (300, 918, 0.4),
                                        (362, 944, -0.4), (424, 916, 0.4),
                                        (478, 940, -0.3)]):
        paw_print(cv, px, py, 1.15, ang, C("#ffffff", 190))
    paw_print(cv, 250, 640, 0.9, 0.7, C("#ffffff", 200))  # on the counter too
    paw_print(cv, 452, 646, 0.8, -0.6, C("#ffffff", 180))

    # ---- stool the cat stands on ----
    cv.ellipse(540, 902, 108, 20, C("#000000", 100))
    for lx in (466, 606):
        cv.line(lx, 820, lx - 14 if lx < 540 else lx + 14, 898, 17, WOOD_D)
        cv.line(lx, 820, lx - 14 if lx < 540 else lx + 14, 898, 11, WOOD)
    cv.line(462, 868, 618, 868, 9, WOOD_D)
    cv.ellipse(540, 820, 104, 24, WOOD_D)
    cv.ellipse(540, 814, 104, 24, WOOD_L)
    cv.ellipse(540, 812, 84, 17, C("#b57f47"))

    # ================= THE CAT =================
    # tail curling round the stool, striped
    tail_pts = [(470, 760), (408, 796), (392, 852), (436, 884), (492, 876)]
    cv.polyline(tail_pts, 40, CAT_D)
    cv.polyline(tail_pts, 31, CAT)
    for (tx, ty) in [(424, 812), (404, 850), (440, 878)]:
        cv.circle(tx, ty, 11, CAT_D)
    cv.circle(492, 876, 17, CREAM)
    # legs + feet on stool
    for fx in (500, 584):
        cv.line(fx, 742, fx, 800, 46, CAT_D)
        cv.line(fx, 742, fx, 800, 37, CAT)
        cv.ellipse(fx, 806, 30, 14, CAT_D)
        cv.ellipse(fx, 803, 27, 12, CAT)
        for toe in (-14, 0, 14):
            cv.line(fx + toe, 796, fx + toe, 806, 3.5, CAT_D)
    # body
    cv.ellipse(542, 660, 104, 138, CAT_D)
    cv.ellipse(538, 654, 99, 133, CAT)
    cv.ellipse(512, 612, 62, 96, CAT_L)  # lit side
    for i in range(4):  # flank stripes
        y = 596 + i * 42
        cv.arc(600, y, 34, 16, -0.5, 0.9, 9, CAT_D)
    # apron
    cv.polygon([(486, 566), (596, 566), (616, 770), (466, 770)], TEAL_D)
    cv.polygon([(492, 572), (590, 572), (608, 762), (474, 762)], TEAL)
    cv.polygon([(492, 572), (540, 572), (536, 762), (474, 762)], C("#35908f"))
    cv.line(486, 566, 596, 566, 10, TEAL_D)
    cv.rrect(512, 676, 58, 48, 8, TEAL_D)  # pocket
    paw_print(cv, 541, 700, 1.05, 0, CREAM)
    gingerbread(cv, 541, 624, 0.5, CREAM)  # apron motif
    # neckerchief
    cv.polygon([(492, 540), (592, 540), (542, 606)], RED_D)
    cv.polygon([(500, 542), (584, 542), (542, 596)], RED)
    cv.circle(542, 548, 13, RED_D)

    # right arm reaching to the oven dial (paw ON the dial)
    cv.line(606, 596, 700, 512, 52, CAT_D)
    cv.line(606, 596, 700, 512, 42, CAT)
    cv.line(700, 512, 792, 466, 48, CAT_D)
    cv.line(700, 512, 792, 466, 38, CAT)
    for t in (0.35, 0.65):  # subtle arm stripes
        sx, sy = 606 + 94 * t, 596 - 84 * t
        cv.line(sx - 8, sy - 14, sx + 12, sy + 10, 7, CAT_D)
    # paw gripping dial at (794,452)
    cv.circle(808, 466, 27, CAT_D)
    cv.circle(806, 464, 23, CAT)
    for a in (-2.7, -2.0, -1.3, -0.6):
        tx, ty = 794 + 30 * math.cos(a), 452 + 30 * math.sin(a)
        cv.circle(tx, ty, 10, CAT_D); cv.circle(tx, ty, 8, CAT)
    cv.ellipse(802, 470, 12, 9, PINK)  # paw pad
    # left arm raised to mouth: "shhh"
    cv.line(478, 600, 424, 548, 50, CAT_D)
    cv.line(478, 600, 424, 548, 40, CAT)
    cv.line(424, 548, 504, 490, 46, CAT_D)
    cv.line(424, 548, 504, 490, 36, CAT)
    cv.circle(514, 488, 24, CAT_D)
    cv.circle(512, 486, 20, CAT)
    cv.line(524, 482, 538, 494, 13, CAT_D)  # one toe pressed to lips
    cv.line(524, 482, 538, 494, 9, CAT)
    cv.ellipse(508, 492, 11, 8, PINK)

    # head — caught! wide eyes straight at the viewer
    hx, hy = 542, 432
    for ex, sgn in [(hx - 74, -1), (hx + 74, 1)]:  # ears
        cv.polygon([(ex - 34, hy - 62), (ex + sgn * 6, hy - 138), (ex + 40, hy - 52)], CAT_D)
        cv.polygon([(ex - 24, hy - 66), (ex + sgn * 4, hy - 120), (ex + 30, hy - 56)], CAT)
        cv.polygon([(ex - 12, hy - 70), (ex + sgn * 2, hy - 104), (ex + 18, hy - 60)], PINK)
    cv.circle(hx, hy, 102, CAT_D)
    cv.circle(hx - 3, hy - 4, 97, CAT)
    cv.ellipse(hx - 34, hy - 34, 58, 62, CAT_L)
    # forehead stripes
    for dx in (-34, 0, 34):
        cv.line(hx + dx, hy - 92, hx + dx * 0.8, hy - 58, 10, CAT_D)
    for sgn in (-1, 1):  # cheek stripes
        cv.line(hx + sgn * 88, hy + 6, hx + sgn * 62, hy + 14, 8, CAT_D)
        cv.line(hx + sgn * 84, hy + 34, hx + sgn * 60, hy + 36, 8, CAT_D)
    # muzzle
    cv.ellipse(hx - 26, hy + 46, 34, 26, CREAM)
    cv.ellipse(hx + 26, hy + 46, 34, 26, CREAM)
    cv.ellipse(hx, hy + 62, 30, 18, CREAM)
    # flour dusting on nose/cheek (evidence!)
    cv.circle(hx + 52, hy + 30, 13, C("#ffffff", 170))
    cv.circle(hx - 58, hy - 6, 9, C("#ffffff", 140))
    # nose + small caught "o" mouth
    cv.polygon([(hx - 13, hy + 34), (hx + 13, hy + 34), (hx, hy + 50)], C("#d95f6e"))
    cv.ellipse(hx, hy + 68, 10, 13, C("#7a2e2e"))
    cv.ellipse(hx, hy + 73, 6, 6, PINK)
    # wide guilty eyes
    for sgn in (-1, 1):
        ex = hx + sgn * 42
        cv.ellipse(ex, hy - 16, 25, 29, WHITE)
        cv.ellipse_outline(ex, hy - 16, 25, 29, 4, CAT_D)
        cv.ellipse(ex, hy - 14, 14, 19, C("#3f7d4e"))
        cv.ellipse(ex, hy - 14, 7, 13, BLACK)
        cv.circle(ex - 5, hy - 24, 5, WHITE)
        cv.circle(ex + 6, hy - 4, 2.6, WHITE)
        # raised brows
        cv.arc(ex, hy - 52, 24, 12, 1.15 * math.pi, 1.85 * math.pi, 7, CAT_D)
    # whiskers
    for sgn in (-1, 1):
        for i, dy in enumerate((-8, 4, 16)):
            cv.line(hx + sgn * 56, hy + 42 + dy * 0.5,
                    hx + sgn * 128, hy + 30 + dy, 3.2, C("#fff6e0", 220))
    # shush paw pressed to lips, over the muzzle
    cv.circle(508, 500, 23, CAT_D)
    cv.circle(506, 498, 19, CAT)
    cv.line(520, 492, 536, 500, 12, CAT_D)
    cv.line(520, 492, 536, 500, 8, CAT)
    cv.ellipse(502, 504, 10, 7, PINK)
    # chef hat, tilted, flour-dusted
    cv.ellipse(hx + 6, hy - 118, 86, 40, C("#d8d2c2"))
    for (px, py, pr) in [(hx - 62, hy - 142, 42), (hx - 6, hy - 168, 52),
                         (hx + 56, hy - 144, 44), (hx + 24, hy - 128, 40)]:
        cv.circle(px, py, pr, C("#e6e0cf"))
        cv.circle(px - 4, py - 5, pr - 6, WHITE)
    cv.rrect(hx - 72, hy - 126, 152, 40, 14, C("#e6e0cf"))
    cv.rrect(hx - 72, hy - 126, 152, 30, 14, WHITE)
    for i in range(6):
        cv.line(hx - 52 + i * 22, hy - 120, hx - 52 + i * 22, hy - 92, 4, C("#d8d2c2"))
    cv.circle(hx + 44, hy - 158, 12, C("#ffffff", 0))  # (keeps layer order honest)
    paw_print(cv, hx - 38, hy - 150, 0.85, 0.4, C("#e8dcc0"))
    # "SHH!" — he has been caught
    cv.ellipse(392, 356, 62, 40, WHITE)
    cv.polygon([(428, 384), (470, 414), (404, 392)], WHITE)
    cv.ellipse_outline(392, 356, 62, 40, 4, INK)
    text(cv, "SHH!", 392, 356, 5, INK)

    # ---- string lights + warm vignette ----
    string_lights(cv, -10, 520, 26, 74, 9)
    string_lights(cv, 500, 1034, 18, 84, 9)
    cv.glow(560, 520, 430, C("#ffb84d"))
    # corner shading
    for (cx, cy) in [(0, 0), (1024, 0), (0, 1024), (1024, 1024)]:
        for i in range(5, 0, -1):
            cv.circle(cx, cy, 190 * i / 5, C("#140a10", 16))
    # drifting flour motes in the warm light
    for _ in range(60):
        cv.circle(random.uniform(60, 970), random.uniform(120, 820),
                  random.uniform(1.6, 3.6), C("#ffe9c4", random.randint(50, 130)))
    return cv


def encode_png(cv):
    # downsample 2x2 -> 1024x1024
    raw = bytearray()
    px = cv.px
    row_bytes = CW * 3
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * row_bytes
        r1 = r0 + row_bytes
        line = bytearray(W * 3)
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = x * 3
            line[j] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            line[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            line[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
        raw += line

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    png = encode_png(draw())
    assert len(png) < 1024 * 1024, f"PNG too large: {len(png)} bytes"
    for path in ("/output/entry.png", "./output/entry.png"):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(png)
            print(f"wrote {path}: {W}x{H}, {len(png)} bytes")
            return
        except OSError:
            continue
    raise SystemExit("could not write entry.png to /output or ./output")


if __name__ == "__main__":
    main()
