#!/usr/bin/env python3
"""Deny Everything: an editorial cartoon drawn with the standard library.

A golden retriever sits proudly in the middle of a sofa cushion that has
exploded, white fluff everywhere, wearing the calm of a dog who is certain
nothing happened. The burst seam, the drift of fluff, the piece of cushion
still airborne, and the side-eye do the storytelling; there is no caption.

The picture is rendered at twice its final size with flat shapes, bold
outlines and a small palette, then box-downsampled to 1024x1024 and written
as a PNG by a tiny encoder below. No third-party library, no network, no
randomness: every run produces byte-identical output.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor for clean edges
W = SIZE * SS

# A small, punchy palette: teal wall, burnt-orange sofa, golden dog, white
# fluff. One dark brown is the ink for every outline.
INK = (58, 36, 24)
WALL = (14, 77, 74)
WALL_DARK = (10, 60, 58)
FLOOR = (74, 44, 52)
RUG = (122, 62, 74)
SOFA = (205, 84, 48)
SOFA_DARK = (170, 60, 36)
SOFA_LIGHT = (228, 112, 64)
FLUFF = (250, 247, 240)
FLUFF_SHADE = (214, 222, 226)
GOLD = (232, 168, 74)
GOLD_DARK = (196, 128, 48)
GOLD_DEEP = (160, 98, 36)
CREAM = (250, 226, 178)
NOSE = (40, 28, 26)
COLLAR = (178, 34, 52)
TAG = (246, 196, 64)
FRAME = (246, 196, 64)


class Canvas:
    """An RGB raster at supersampled size, rows of bytearray."""

    def __init__(self, colour):
        row = bytes(colour) * W
        self.rows = [bytearray(row) for _ in range(W)]

    def span(self, y, x0, x1, colour):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 > x0:
            self.rows[y][x0 * 3:x1 * 3] = bytes(colour) * (x1 - x0)

    def fill_poly(self, points, colour):
        """Scanline polygon fill; points are in final-image coordinates."""
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(W - 1, int(math.ceil(max(ys))))
        edges = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if y1 != y2:
                edges.append((x1, y1, x2, y2))
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            hits = []
            for x1, y1, x2, y2 in edges:
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    hits.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(y, int(round(hits[i])), int(round(hits[i + 1])),
                          colour)

    def stamp(self, cx, cy, r, colour):
        """A filled circle, the brush for every stroke."""
        cx, cy, r = cx * SS, cy * SS, r * SS
        y_lo = max(0, int(math.floor(cy - r)))
        y_hi = min(W - 1, int(math.ceil(cy + r)))
        for y in range(y_lo, y_hi + 1):
            dy = y + 0.5 - cy
            if abs(dy) >= r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            self.span(y, int(round(cx - dx)), int(round(cx + dx)), colour)

    def stroke(self, points, width, colour, closed=False):
        """A round-capped polyline through the given points."""
        pts = list(points)
        if closed:
            pts.append(pts[0])
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / 2))
            for i in range(steps + 1):
                t = i / steps
                self.stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                           width / 2, colour)

    def shape(self, points, colour, outline=INK, width=8):
        self.fill_poly(points, colour)
        if outline is not None:
            self.stroke(points, width, outline, closed=True)


def ellipse(cx, cy, rx, ry, rot=0.0, n=72):
    pts = []
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + x * cos_r - y * sin_r, cy + x * sin_r + y * cos_r))
    return pts


def rounded_rect(x, y, w, h, r):
    pts = []
    for cx, cy, start in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                          (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for i in range(13):
            a = math.radians(start + 90 * i / 12)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((
            u ** 3 * p0[0] + 3 * u * u * t * p1[0]
            + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1]
            + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
        ))
    return pts


def arc(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def blob(cv, cx, cy, r, colour=FLUFF, shade=True):
    """One puff of stuffing: a cluster of circles with a soft shadow."""
    puffs = [(0, 0, 1.0), (-0.62, 0.22, 0.66), (0.62, 0.22, 0.66),
             (-0.34, -0.42, 0.62), (0.36, -0.4, 0.6), (0, 0.42, 0.72)]
    if shade:
        for dx, dy, s in puffs:
            cv.stamp(cx + dx * r, cy + dy * r + r * 0.14, r * s, FLUFF_SHADE)
    for dx, dy, s in puffs:
        cv.stamp(cx + dx * r, cy + dy * r, r * s, colour)


def draw_room(cv):
    # Wall, skirting, floor and a rug the fluff is about to ruin.
    cv.fill_poly([(0, 0), (SIZE, 0), (SIZE, 800), (0, 800)], WALL)
    cv.fill_poly([(0, 800), (SIZE, 800), (SIZE, SIZE), (0, SIZE)], FLOOR)
    cv.stroke([(0, 800), (SIZE, 800)], 8, INK)
    for x in range(90, SIZE, 180):          # quiet wall panelling
        cv.stroke([(x, 60), (x, 780)], 4, WALL_DARK)
    cv.shape(ellipse(512, 928, 430, 78), RUG, width=7)
    cv.stroke(ellipse(512, 928, 372, 56), 5, FLOOR, closed=True)

    # A picture knocked crooked by the blast, and one still hanging straight
    # enough to deny anything happened. The crooked one tells the story.
    for cx, cy, tilt in ((196, 196, 0.24), (836, 176, -0.05)):
        cos_t, sin_t = math.cos(tilt), math.sin(tilt)

        def place(dx, dy):
            return (cx + dx * cos_t - dy * sin_t,
                    cy + dx * sin_t + dy * cos_t)

        cv.shape([place(-86, -66), place(86, -66), place(86, 66),
                  place(-86, 66)], FRAME, width=7)
        cv.shape([place(-68, -48), place(68, -48), place(68, 48),
                  place(-68, 48)], (238, 232, 210), outline=None)
        hill = [place(-68, 48), place(-30, -6), place(6, 22),
                place(38, -22), place(68, 14), place(68, 48)]
        cv.fill_poly(hill, (96, 140, 96))
        sun = place(38, -26)
        cv.stamp(sun[0], sun[1], 13, TAG)


def draw_sofa(cv):
    # Backrest and its two surviving cushions.
    cv.shape(rounded_rect(104, 398, 816, 372, 64), SOFA, width=9)
    cv.shape(rounded_rect(140, 432, 330, 262, 44), SOFA_LIGHT, width=6)
    cv.shape(rounded_rect(554, 432, 330, 262, 44), SOFA_LIGHT, width=6)
    # The middle seat cushion is the casualty: a jagged dark hole with the
    # fabric flaps peeled outward, right behind the dog.
    hole = []
    for i in range(18):
        a = 2 * math.pi * i / 18
        r = 196 if i % 2 == 0 else 128
        hole.append((512 + r * 1.22 * math.cos(a), 618 + r * 0.82 * math.sin(a)))
    cv.shape(hole, (92, 34, 30), width=7)
    for angle in (205, 248, 292, 335, 18):
        a = math.radians(angle)
        base = (512 + 150 * math.cos(a), 618 + 104 * math.sin(a))
        tip = (512 + 292 * math.cos(a), 618 + 196 * math.sin(a))
        side = (base[0] + 52 * math.cos(a + 1.35),
                base[1] + 52 * math.sin(a + 1.35))
        cv.shape([base, tip, side], SOFA_DARK, width=6)
    # Arms, seat base and stubby legs.
    cv.shape(rounded_rect(64, 548, 150, 300, 58), SOFA_DARK, width=9)
    cv.shape(rounded_rect(810, 548, 150, 300, 58), SOFA_DARK, width=9)
    cv.shape(rounded_rect(96, 724, 832, 128, 40), SOFA, width=9)
    for x in (168, 812):
        cv.shape(rounded_rect(x, 844, 44, 62, 10), INK, outline=None)


def draw_fluff_field(cv):
    # The drift he is enthroned on, spilling over the seat and the rug.
    mound = [(512, 742, 150), (356, 776, 118), (668, 776, 118),
             (238, 816, 92), (786, 816, 92), (452, 828, 118),
             (580, 828, 118), (512, 862, 132), (318, 866, 84),
             (706, 866, 84), (150, 884, 58), (876, 884, 58),
             (512, 906, 96), (392, 910, 72), (640, 910, 72)]
    for cx, cy, r in mound:
        blob(cv, cx, cy, r)
    # Stuffing bursting out of the seat on both sides of the dog, and
    # spilling over the armrests: this is the exploded cushion, at waist
    # height where nobody can miss it.
    for cx, cy, r in ((268, 640, 76), (756, 640, 76), (196, 716, 64),
                      (828, 716, 64), (312, 556, 52), (712, 556, 52),
                      (140, 560, 44), (884, 560, 44)):
        blob(cv, cx, cy, r)
    # Two cushion springs have popped free and are still boinging.
    for cx, flip in ((252, -1), (772, 1)):
        coil = [(cx + flip * 26 * math.sin(i * 1.9), 668 - i * 13)
                for i in range(9)]
        cv.stroke(coil, 9, INK)
        cv.stroke(coil, 5, (196, 204, 210))
    # Puffs still in the air, and one chunk of cushion making its escape
    # over the right armrest, fluff trailing behind it.
    for cx, cy, r in ((168, 420, 34), (262, 300, 26), (908, 452, 38),
                      (116, 620, 30), (330, 190, 22), (700, 150, 24),
                      (884, 300, 26)):
        blob(cv, cx, cy, r)
    chunk = [(796, 356), (892, 322), (924, 398), (850, 446), (792, 416)]
    cv.shape(chunk, SOFA, width=7)
    cv.stroke([(814, 378), (868, 360), (892, 394)], 5, SOFA_DARK)
    cv.stroke([(812, 362), (884, 338), (906, 392), (848, 428), (808, 402)],
              4, SOFA_LIGHT, closed=True)   # cushion piping
    cv.stamp(856, 384, 8, SOFA_DARK)        # and its button
    blob(cv, 856, 410, 36)
    for cx, cy in ((772, 452), (736, 500), (706, 548)):   # its fluff trail
        blob(cv, cx, cy, 18)
    # A few loose curls of stuffing on the rug.
    for cx, cy in ((208, 946), (830, 952), (512, 968)):
        cv.stroke(arc(cx, cy, 26, 13, 180, 520), 6, FLUFF)


def draw_dog(cv):
    # Tail first, curled round his right side, cream tip up like a flag.
    tail = bezier((668, 800), (820, 820), (872, 716), (812, 640))
    cv.stroke(tail, 64, INK)
    cv.stroke(tail, 48, GOLD)
    cv.stroke(tail[-14:], 40, CREAM)

    # Splayed hind legs and paws, planted wide for maximum innocence.
    for cx, flip in ((322, -1), (702, 1)):
        cv.shape(ellipse(cx, 792, 96, 118, rot=flip * 0.5), GOLD, width=8)
        cv.shape(ellipse(cx + flip * 30, 880, 64, 38), CREAM, width=8)
        for dx in (-34, 0, 34):             # toe beans, not bread scores
            cv.shape(ellipse(cx + flip * 30 + dx, 888, 13, 10), GOLD_DARK,
                     outline=None)

    # The proud pear of a body, chest out.
    cv.shape(ellipse(512, 656, 196, 238), GOLD, width=9)
    cv.shape(ellipse(512, 700, 118, 178), CREAM, outline=None)
    for side in (-1, 1):                    # a hint of shoulder shading
        cv.stroke(arc(512 + side * 138, 640, 52, 150, -70, 80), 7, GOLD_DARK)

    # Front legs ramrod straight, paws side by side in the fluff. A dog who
    # had done something would not sit this correctly. Allegedly.
    for cx in (446, 578):
        cv.shape(rounded_rect(cx - 34, 646, 68, 214, 30), GOLD, width=8)
        cv.shape(ellipse(cx, 868, 52, 36), CREAM, width=8)
        for dx in (-24, 0, 24):
            cv.shape(ellipse(cx + dx, 876, 10, 8), GOLD_DARK, outline=None)

    # Ears: long, darker, and carrying evidence.
    for cx, flip in ((352, -1), (672, 1)):
        cv.shape(ellipse(cx, 402, 68, 148, rot=flip * 0.22), GOLD_DARK,
                 width=8)
        cv.shape(ellipse(cx + flip * 8, 428, 38, 104, rot=flip * 0.22),
                 GOLD_DEEP, outline=None)

    # Head held high. Chin up is half the denial.
    cv.shape(ellipse(512, 366, 178, 160), GOLD, width=9)
    cv.shape(ellipse(512, 452, 112, 78), CREAM, outline=None)
    cv.stroke(arc(512, 452, 112, 78, 15, 165), 6, GOLD_DARK)

    # Collar and tag, because he is a good boy with paperwork.
    cv.stroke(arc(512, 470, 128, 92, 18, 162), 26, COLLAR)
    cv.shape(ellipse(512, 566, 24, 24), TAG, width=6)
    cv.stamp(512, 566, 7, COLLAR)

    # Muzzle, nose, and the smallest possible smirk.
    cv.shape(ellipse(512, 420, 46, 34), NOSE, outline=None)
    cv.stamp(496, 408, 11, (120, 104, 100))
    cv.stroke([(512, 452), (512, 476)], 7, INK)
    smirk = bezier((512, 476), (540, 494), (576, 490), (596, 466))
    cv.stroke(smirk, 8, INK)
    cv.stroke(bezier((512, 476), (492, 490), (468, 488), (456, 474)), 8, INK)
    for cx in (428, 596):                   # whisker dots
        for dx, dy in ((0, 0), (18, 10), (-14, 14)):
            cv.stamp(cx + dx, 448 + dy, 3.4, GOLD_DEEP)

    # The face that sells it: half-lidded side-eye, aimed firmly away from
    # the airborne cushion chunk, one brow raised in wounded dignity.
    for cx in (442, 582):
        cv.shape(ellipse(cx, 344, 40, 30), FLUFF, width=7)
        cv.stamp(cx - 16, 348, 15, INK)     # pupils parked at the far corner
        cv.stamp(cx - 21, 342, 5, FLUFF)
        lid = [(cx - 42, 330)] + arc(cx, 344, 42, 32, 180, 360) + [(cx + 42, 330)]
        cv.fill_poly(lid, GOLD)
        cv.stroke(arc(cx, 340, 42, 30, 185, 355), 8, INK)
    cv.stroke(arc(442, 300, 44, 20, 195, 340), 9, GOLD_DEEP)   # brow: up
    cv.stroke(arc(582, 312, 44, 18, 200, 335), 9, GOLD_DEEP)   # brow: flat
    cv.stroke(arc(512, 268, 40, 16, 200, 340), 6, GOLD_DARK)   # forehead

    # Evidence he has not noticed: fluff on his crown, his ear, his nose.
    blob(cv, 470, 208, 34)
    blob(cv, 338, 316, 24)
    blob(cv, 556, 402, 15)


def downsample(cv):
    """Box-average the supersampled raster down to the final size."""
    out = []
    for y in range(SIZE):
        top, bottom = cv.rows[2 * y], cv.rows[2 * y + 1]
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = 6 * x
            j = 3 * x
            row[j] = (top[i] + top[i + 3] + bottom[i] + bottom[i + 3] + 2) >> 2
            row[j + 1] = (top[i + 1] + top[i + 4] + bottom[i + 1]
                          + bottom[i + 4] + 2) >> 2
            row[j + 2] = (top[i + 2] + top[i + 5] + bottom[i + 2]
                          + bottom[i + 5] + 2) >> 2
        out.append(bytes(row))
    return out


def write_png(path, rows):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    cv = Canvas(WALL)
    draw_room(cv)
    draw_sofa(cv)
    draw_fluff_field(cv)
    draw_dog(cv)
    # A last drift in front of the paws, so he is sitting IN it, not on it.
    for cx, cy, r in ((392, 912, 54), (636, 912, 54), (512, 934, 62)):
        blob(cv, cx, cy, r)

    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample(cv))
    print(f"wrote {path}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main()
