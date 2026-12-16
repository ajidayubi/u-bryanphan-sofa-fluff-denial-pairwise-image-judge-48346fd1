#!/usr/bin/env python3
"""Sofa Fluff Denial -- an editorial cartoon drawn entirely by code.

A golden retriever sits enthroned in the crater of an exploded teal
sofa cushion, one paw raised as if swearing an oath, a crooked halo
over one ear and fluff on its nose, insisting it has never seen this
sofa.  A crooked BEFORE photograph on the wall shows the sofa intact.

Pure Python standard library: shapes are scanline-filled at twice the
final size, box-downsampled to 1024x1024 and written as a PNG with
zlib.  No Pillow, no fonts, no assets; the lettering is a small
hand-drawn stroke alphabet.  Deterministic: same bytes every run.

Output: $MAKEFUN_OUTPUT_DIR/entry.png, else /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
SIZE = 1024            # final image is SIZE x SIZE
W = SIZE * SS          # canvas edge in device pixels


def rgb(hexstr):
    h = hexstr.lstrip("#")
    return bytes((int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)))


INK = rgb("#33302b")
WALL_TOP = (246, 217, 184)
WALL_BOT = (238, 190, 143)
WAINSCOT = rgb("#d99a68")
FLOOR = rgb("#9c5a38")
FLOOR_DARK = rgb("#7e4629")
RUG = rgb("#b5462f")
RUG_DARK = rgb("#8f3520")
RUG_LINE = rgb("#e8b07d")
TEAL = rgb("#17616b")
TEAL_LIGHT = rgb("#21808c")
TEAL_DARK = rgb("#0d3f47")
TEAL_HOLE = rgb("#072c33")
GOLD = rgb("#e8a83e")
GOLD_DARK = rgb("#c47a24")
GOLD_DEEP = rgb("#a35f18")
CREAM = rgb("#fff1d6")
FLUFF = rgb("#fffaf0")
FLUFF_SHADE = rgb("#e3d5bd")
PINK = rgb("#e58a8a")
HALO = rgb("#f2c230")
HALO_GLOW = rgb("#f7dc8a")
GREY = rgb("#8b8f94")
WHITE = rgb("#ffffff")


class Canvas:
    """RGB canvas filled by horizontal spans (fast slice writes)."""

    def __init__(self):
        self.px = bytearray(W * W * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(W - 1, int(round(x1)))
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        self.px[base:base + (x1 - x0 + 1) * 3] = color * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, x0 * SS, x1 * SS, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = (yy / SS - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            self.span(yy, (cx - half) * SS, (cx + half) * SS, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            y = yy / SS
            if y < y0 + r:
                dy = (y0 + r - y) / r
                inset = r - r * math.sqrt(max(0.0, 1.0 - dy * dy))
            elif y > y1 - r:
                dy = (y - (y1 - r)) / r
                inset = r - r * math.sqrt(max(0.0, 1.0 - dy * dy))
            else:
                inset = 0.0
            self.span(yy, (x0 + inset) * SS, (x1 - inset) * SS, color)

    def poly(self, pts, color):
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            hits = []
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay <= y < by) or (by <= y < ay):
                    hits.append(ax + (y - ay) * (bx - ax) / (by - ay))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(yy, hits[i] * SS, hits[i + 1] * SS, color)

    def disc(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def line(self, p, q, width, color):
        dist = math.hypot(q[0] - p[0], q[1] - p[1])
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.disc(p[0] + (q[0] - p[0]) * t,
                      p[1] + (q[1] - p[1]) * t, width / 2.0, color)

    def path(self, pts, width, color, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 6))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.path(pts, width, color)

    def blob(self, cx, cy, r, color=FLUFF, shade=True):
        """A scalloped puff of cushion stuffing."""
        lobes = 7
        for i in range(lobes):
            a = 2 * math.pi * i / lobes + (cx % 7) * 0.11
            self.disc(cx + r * 0.55 * math.cos(a),
                      cy + r * 0.42 * math.sin(a), r * 0.52, color)
        self.ellipse(cx, cy, r * 0.85, r * 0.68, color)
        if shade:
            self.arc(cx, cy + r * 0.08, r * 0.55, r * 0.38,
                     0.25 * math.pi, 0.8 * math.pi, max(2.5, r * 0.07),
                     FLUFF_SHADE)


# --- stroke lettering ---------------------------------------------------
# Each glyph: polylines in a 0.72 x 1.0 box, y down.
GLYPHS = {
    "A": [[(0, 1), (0.36, 0), (0.72, 1)], [(0.17, 0.64), (0.55, 0.64)]],
    "B": [[(0, 0), (0, 1)], [(0, 0), (0.42, 0), (0.58, 0.14),
                             (0.58, 0.34), (0.42, 0.48), (0, 0.48)],
          [(0, 0.48), (0.48, 0.48), (0.64, 0.64), (0.64, 0.85),
           (0.46, 1), (0, 1)]],
    "E": [[(0.62, 0), (0, 0), (0, 1), (0.62, 1)],
          [(0, 0.5), (0.5, 0.5)]],
    "F": [[(0.62, 0), (0, 0), (0, 1)], [(0, 0.5), (0.48, 0.5)]],
    "H": [[(0, 0), (0, 1)], [(0.72, 0), (0.72, 1)],
          [(0, 0.5), (0.72, 0.5)]],
    "I": [[(0.36, 0), (0.36, 1)], [(0.1, 0), (0.62, 0)],
          [(0.1, 1), (0.62, 1)]],
    "N": [[(0, 1), (0, 0), (0.72, 1), (0.72, 0)]],
    "O": [[(0.36, 0), (0.62, 0.1), (0.72, 0.36), (0.72, 0.64),
           (0.62, 0.9), (0.36, 1), (0.1, 0.9), (0, 0.64),
           (0, 0.36), (0.1, 0.1), (0.36, 0)]],
    "R": [[(0, 1), (0, 0), (0.44, 0), (0.62, 0.16), (0.62, 0.36),
           (0.44, 0.5), (0, 0.5)], [(0.4, 0.5), (0.72, 1)]],
    "S": [[(0.64, 0.16), (0.44, 0.02), (0.18, 0.06), (0.06, 0.24),
           (0.14, 0.42), (0.56, 0.58), (0.66, 0.76), (0.52, 0.96),
           (0.24, 1), (0.06, 0.86)]],
    "T": [[(0, 0), (0.72, 0)], [(0.36, 0), (0.36, 1)]],
    "V": [[(0, 0), (0.36, 1), (0.72, 0)]],
    ".": [[(0.3, 0.94), (0.38, 0.94)]],
    " ": [],
}


def text(cv, s, cx, top, height, color=INK, width=None):
    advance = height * 0.80
    total = advance * len(s) - height * 0.2
    x = cx - total / 2.0
    w = width or max(3.0, height * 0.16)
    for ch in s:
        for stroke in GLYPHS[ch]:
            pts = [(x + px * height, top + py * height)
                   for px, py in stroke]
            cv.path(pts, w, color)
        x += advance


# --- scene ---------------------------------------------------------------
def room(cv):
    for y in range(0, 800, 4):
        t = y / 800.0
        col = bytes(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        cv.rect(0, y, SIZE, y + 4, col)
    cv.rect(0, 742, SIZE, 800, WAINSCOT)
    cv.rect(0, 742, SIZE, 752, rgb("#c07f4e"))
    cv.rect(0, 800, SIZE, SIZE, FLOOR)
    for i, y in enumerate(range(838, SIZE, 46)):
        cv.rect(0, y, SIZE, y + 4, FLOOR_DARK)
        for x in range((i * 173) % 340, SIZE, 340):
            cv.rect(x, y - 42, x + 4, y, FLOOR_DARK)
    # rug
    cv.ellipse(512, 898, 452, 108, RUG_DARK)
    cv.ellipse(512, 892, 452, 108, RUG)
    cv.arc(512, 892, 404, 84, 0, 2 * math.pi, 5, RUG_LINE)
    cv.arc(512, 892, 340, 62, 0, 2 * math.pi, 4, RUG_LINE)


def before_photo(cv):
    """Crooked framed photo: the sofa, intact, labelled BEFORE."""
    frame = [(36, 84), (252, 58), (266, 232), (50, 258)]
    cv.poly([(x + 7, y + 9) for x, y in frame], rgb("#c98d5a"))
    cv.poly(frame, rgb("#6e4526"))
    inner = [(56, 98), (236, 76), (246, 214), (66, 236)]
    cv.poly(inner, rgb("#f9ecd2"))
    # mini intact sofa
    cv.rrect(92, 116, 212, 166, 14, TEAL)
    cv.rrect(84, 138, 112, 180, 10, TEAL_DARK)
    cv.rrect(192, 138, 220, 180, 10, TEAL_DARK)
    cv.rrect(108, 154, 196, 180, 8, TEAL_LIGHT)
    cv.line((152, 120), (152, 176), 4, TEAL_DARK)
    text(cv, "BEFORE", 152, 188, 22, INK, 4.5)


def sofa(cv):
    # shadow, legs
    cv.ellipse(512, 848, 440, 52, RUG_DARK)
    for x in (150, 838):
        cv.rrect(x, 792, x + 34, 842, 8, rgb("#5d3a22"))
    # backrest
    cv.rrect(100, 350, 924, 700, 58, TEAL_DARK)
    cv.rrect(114, 362, 910, 688, 50, TEAL)
    # intact side back cushions
    cv.rrect(148, 392, 438, 618, 34, TEAL_LIGHT)
    cv.rrect(586, 392, 876, 618, 34, TEAL_LIGHT)
    for x0 in (148, 586):
        cv.arc(x0 + 145, 505, 118, 86, 0, 2 * math.pi, 4, TEAL)
    # exploded centre: crater
    cv.ellipse(512, 572, 196, 158, TEAL_HOLE)
    cv.ellipse(512, 586, 168, 132, rgb("#0a3942"))
    # torn fabric flaps around the crater rim
    flaps = [
        [(352, 520), (300, 452), (356, 470), (330, 408), (404, 462),
         (392, 540)],
        [(672, 520), (724, 452), (668, 470), (694, 408), (620, 462),
         (632, 540)],
        [(420, 438), (462, 372), (500, 430), (540, 366), (584, 438),
         (512, 470)],
    ]
    for f in flaps:
        cv.poly(f, TEAL_LIGHT)
        cv.path(f, 5, TEAL_DARK, close=True)
    # dashed stitching along the tear
    for i in range(15):
        a = math.pi * (0.08 + 0.84 * i / 14)
        x = 512 + 188 * math.cos(a)
        y = 566 - 150 * math.sin(a)
        cv.line((x - 9, y), (x + 9, y - 3), 5, CREAM)
    # seat base and arms
    cv.rrect(126, 614, 898, 800, 36, TEAL_DARK)
    cv.rrect(140, 626, 884, 786, 30, TEAL)
    cv.rrect(72, 498, 228, 806, 52, TEAL_DARK)
    cv.rrect(796, 498, 952, 806, 52, TEAL_DARK)
    cv.rrect(86, 510, 214, 792, 46, TEAL)
    cv.rrect(810, 510, 938, 792, 46, TEAL)
    cv.ellipse(150, 522, 64, 30, TEAL_LIGHT)
    cv.ellipse(874, 522, 64, 30, TEAL_LIGHT)
    # escaped spring, right cushion
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((748 + 66 * t + 20 * math.sin(t * 9 * math.pi),
                    660 - 130 * t))
    cv.path(pts, 7, GREY)
    cv.disc(814, 522, 11, GREY)


def fluff_field(cv):
    # drifts on the arms and seat
    for cx, cy, r in [(150, 512, 44), (874, 512, 44), (238, 648, 40),
                      (790, 648, 40), (300, 742, 52), (724, 742, 52)]:
        cv.blob(cx, cy, r)
    # the great mound spilling over the seat front
    for cx, cy, r in [(268, 818, 50), (378, 842, 56), (512, 854, 60),
                      (646, 842, 56), (756, 818, 50), (322, 782, 42),
                      (702, 782, 42)]:
        cv.blob(cx, cy, r)
    # floor drifts and a trail of paw prints in the fluff
    for cx, cy, r in [(150, 930, 56), (330, 962, 48), (700, 962, 50),
                      (884, 928, 58), (512, 972, 44)]:
        cv.blob(cx, cy, r)
    for cx, cy in [(238, 898), (300, 922), (726, 922), (788, 898)]:
        cv.ellipse(cx, cy, 17, 12, FLUFF_SHADE)
        for dx in (-16, 0, 16):
            cv.disc(cx + dx, cy - 16, 6, FLUFF_SHADE)
    # airborne puffs with little motion arcs
    for cx, cy, r in [(268, 330, 34), (756, 300, 30), (824, 420, 26),
                      (196, 452, 26), (660, 196, 22), (330, 168, 20)]:
        cv.blob(cx, cy, r)
        cv.arc(cx, cy + r + 12, r * 0.8, r * 0.34,
               0.15 * math.pi, 0.85 * math.pi, 4, FLUFF_SHADE)


def dog(cv):
    # tail curling out to the left, fluff on the tip
    cv.path([(392, 742), (300, 776), (238, 748), (226, 690)], 46,
            GOLD_DARK)
    cv.path([(392, 742), (300, 776), (238, 748), (226, 690)], 30, GOLD)
    cv.blob(224, 676, 30)
    # haunches and hind paws
    cv.ellipse(362, 736, 112, 98, GOLD_DARK)
    cv.ellipse(662, 736, 112, 98, GOLD_DARK)
    cv.ellipse(362, 726, 100, 88, GOLD)
    cv.ellipse(662, 726, 100, 88, GOLD)
    for cx in (344, 680):
        cv.ellipse(cx, 830, 88, 40, GOLD_DARK)
        cv.ellipse(cx, 824, 84, 36, GOLD)
        for dx in (-38, 0, 38):
            cv.line((cx + dx, 806), (cx + dx, 838), 5, GOLD_DEEP)
    # body; legs first so the chest ruff overlaps their tops
    cv.ellipse(512, 612, 188, 208, GOLD_DARK)
    cv.ellipse(512, 602, 176, 198, GOLD)
    # front leg planted in the fluff (viewer left)
    cv.line((438, 600), (420, 800), 78, GOLD_DARK)
    cv.line((438, 600), (420, 800), 62, GOLD)
    cv.ellipse(420, 820, 56, 34, GOLD)
    for dx in (-26, 0, 26):
        cv.line((420 + dx, 802), (420 + dx, 832), 5, GOLD_DEEP)
    # raised paw, swearing innocence (viewer right, clear of the ear)
    cv.line((600, 600), (762, 452), 74, GOLD_DARK)
    cv.line((600, 600), (762, 452), 58, GOLD)
    cv.ellipse(788, 414, 58, 68, GOLD_DARK)
    cv.ellipse(788, 412, 52, 62, GOLD)
    cv.ellipse(788, 434, 27, 31, PINK)          # main pad
    for dx, dy in [(-35, -36), (-12, -49), (12, -49), (35, -36)]:
        cv.ellipse(788 + dx, 412 + dy, 11, 14, PINK)
    # planted front leg, top tucked under the chest ruff
    cv.line((462, 536), (384, 788), 66, GOLD_DARK)
    cv.line((462, 536), (384, 788), 52, GOLD)
    cv.ellipse(380, 810, 54, 32, GOLD)
    for dx in (-24, 0, 24):
        cv.line((380 + dx, 792), (380 + dx, 822), 5, GOLD_DEEP)
    # proud cream chest and ruff over the leg tops
    cv.ellipse(512, 606, 92, 124, CREAM)
    ruff = []
    for i in range(13):
        a = math.pi * (0.06 + 0.88 * i / 12)
        r = 128 if i % 2 == 0 else 102
        ruff.append((512 + r * math.cos(a), 520 - 62 * math.sin(a)))
    cv.poly(ruff + [(420, 560), (604, 560)], CREAM)
    # fur strokes on the flanks
    for i in range(5):
        y = 566 + i * 44
        cv.line((366, y), (398, y + 18), 5, GOLD_DARK)
        cv.line((658, y), (626, y + 18), 5, GOLD_DARK)
    # ears: narrower, wavy lower edge
    for cx in (356, 668):
        cv.ellipse(cx, 388, 54, 122, GOLD_DEEP)
        cv.ellipse(cx, 396, 38, 102, GOLD_DARK)
        for i in range(5):
            cv.arc(cx, 322 + i * 38, 26, 15, 0.1 * math.pi,
                   0.9 * math.pi, 5, GOLD_DEEP)
    # head
    cv.ellipse(512, 368, 172, 156, GOLD_DARK)
    cv.ellipse(512, 360, 162, 148, GOLD)
    cv.ellipse(420, 438, 66, 52, rgb("#f3bc5e"))
    cv.ellipse(604, 438, 66, 52, rgb("#f3bc5e"))
    # muzzle, nose, flat denial mouth
    cv.ellipse(512, 440, 108, 74, CREAM)
    cv.ellipse(512, 408, 44, 30, INK)
    cv.ellipse(496, 398, 14, 8, rgb("#6b665e"))
    cv.line((512, 436), (512, 462), 6, INK)
    cv.path([(458, 474), (512, 466), (566, 458)], 7, INK)
    cv.arc(512, 486, 34, 12, 0.15 * math.pi, 0.85 * math.pi, 4,
           GOLD_DARK)
    # side-eye: pupils slid hard to viewer-left
    for cx in (446, 578):
        cv.ellipse(cx, 352, 29, 33, WHITE)
        cv.disc(cx - 13, 359, 12, INK)
        cv.disc(cx - 17, 353, 4, WHITE)
        cv.arc(cx, 346, 31, 35, 1.08 * math.pi, 1.92 * math.pi, 7,
               GOLD_DEEP)
    # one brow raised, one dead flat
    cv.arc(444, 300, 42, 20, 1.1 * math.pi, 1.9 * math.pi, 9, GOLD_DEEP)
    cv.line((540, 306), (622, 300), 9, GOLD_DEEP)
    # evidence: fluff wig, nose tuft, ear tuft
    cv.blob(512, 222, 42)
    cv.blob(574, 398, 20)
    cv.blob(664, 500, 24)
    # crooked halo over the left ear
    pts = []
    for i in range(49):
        a = 2 * math.pi * i / 48
        x, y = 98 * math.cos(a), 27 * math.sin(a)
        tilt = -0.21
        pts.append((452 + x * math.cos(tilt) - y * math.sin(tilt),
                    188 + x * math.sin(tilt) + y * math.cos(tilt)))
    cv.path(pts, 17, HALO_GLOW, close=True)
    cv.path(pts, 10, HALO, close=True)


def bubble(cv):
    cv.poly([(636, 196), (700, 196), (618, 306)], WHITE)
    cv.path([(636, 196), (618, 306)], 6, INK)
    cv.path([(700, 196), (618, 306)], 6, INK)
    cv.rrect(584, 34, 990, 210, 42, INK)
    cv.rrect(592, 42, 982, 202, 36, WHITE)
    text(cv, "I HAVE NEVER", 787, 62, 38)
    text(cv, "SEEN THIS", 787, 110, 38)
    text(cv, "SOFA.", 787, 158, 38)


def wreckage(cv):
    """Torn cushion flaps framing the dog, drawn over the sofa sides
    so the explosion reads even though the dog fills the crater."""
    left = [(356, 612), (262, 540), (330, 528), (272, 452),
            (372, 500), (392, 640)]
    right = [(668, 612), (762, 540), (694, 528), (752, 452),
             (652, 500), (632, 640)]
    for flap in (left, right):
        cv.poly(flap, TEAL_LIGHT)
        cv.path(flap, 6, TEAL_DARK, close=True)
    # torn holes ripped in both side cushions
    cv.poly([(214, 452), (286, 424), (306, 486), (262, 516),
             (300, 556), (222, 548), (196, 500)], TEAL_HOLE)
    cv.poly([(716, 574), (792, 552), (806, 614), (758, 642),
             (788, 676), (714, 664), (696, 616)], TEAL_HOLE)
    cv.blob(252, 492, 34)
    cv.blob(752, 614, 32)
    # stuffing bursting out behind both shoulders
    cv.blob(330, 512, 40)
    cv.blob(694, 512, 40)
    cv.blob(292, 596, 34)
    cv.blob(732, 596, 34)
    # a ripped seam across the seat front, fluff leaking out
    cv.path([(196, 700), (300, 724), (408, 706)], 7, TEAL_HOLE)
    cv.path([(616, 706), (724, 724), (828, 700)], 7, TEAL_HOLE)
    for x in range(216, 400, 36):
        cv.line((x, 692), (x + 14, 716), 5, CREAM)
    for x in range(636, 820, 36):
        cv.line((x, 692), (x + 14, 716), 5, CREAM)


def render():
    cv = Canvas()
    room(cv)
    before_photo(cv)
    sofa(cv)
    wreckage(cv)
    dog(cv)
    fluff_field(cv)
    # a last puff resting on the planted paw, and one on the rug
    cv.blob(408, 812, 26)
    cv.blob(612, 918, 30)
    bubble(cv)
    return cv


def downsample(cv):
    """Box-downsample the supersampled canvas to SIZE x SIZE rows."""
    rows = []
    px = cv.px
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        top = (2 * y) * W * 3
        bot = (2 * y + 1) * W * 3
        for x in range(SIZE):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2
            row[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1]
                          + px[j + 4]) >> 2
            row[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2]
                          + px[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(downsample(render()))
    assert len(data) <= 1048576, len(data)
    with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
