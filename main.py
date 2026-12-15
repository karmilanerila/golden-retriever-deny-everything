#!/usr/bin/env python3
"""Deny Everything: a golden retriever, a burst sofa cushion, total innocence.

Draws one editorial cartoon to /output/entry.png using only the standard
library: a small supersampling rasterizer (shapes, thick strokes, fluff
clouds, a stroke font) plus a hand-rolled PNG encoder.
"""
import math
import os
import struct
import zlib

SS = 2            # supersample factor; scene is authored in 1024 space
W = 1024 * SS
H = 1024 * SS

INK = (51, 36, 26)
WALL = (247, 233, 210)
FLOOR = (201, 139, 90)
FLOOR_LINE = (172, 112, 68)
RUG = (232, 180, 160)
TEAL = (30, 122, 115)
TEAL_DARK = (23, 99, 93)
TEAL_LIGHT = (42, 157, 143)
CORAL = (231, 111, 81)
CORAL_DARK = (196, 82, 58)
FLUFF = (255, 252, 245)
GOLD = (242, 185, 92)
GOLD_DEEP = (233, 161, 59)
GOLD_DARK = (201, 123, 45)
CREAM = (251, 227, 185)
PINK = (244, 162, 97)
TONGUE = (240, 128, 150)
RED = (214, 69, 69)
GRAY = (140, 140, 148)
WHITE = (255, 255, 255)


class Img:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        row = y * W * 3
        self.buf[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, int(x * SS), int((x + w) * SS) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, int(cx - dx), int(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ell_o(self, cx, cy, rx, ry, color, ow=5):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK)
        self.ellipse(cx, cy, rx, ry, color)

    def rrect(self, x, y, w, h, r, color):
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color)

    def rrect_o(self, x, y, w, h, r, color, ow=5):
        self.rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
        self.rrect(x, y, w, h, r, color)

    def poly(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def line(self, p, q, width, color):
        dist = math.hypot(q[0] - p[0], q[1] - p[1])
        steps = max(2, int(dist / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(p[0] + (q[0] - p[0]) * t,
                        p[1] + (q[1] - p[1]) * t, width / 2, color)

    def polyline(self, pts, width, color, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, width, color)

    def poly_o(self, pts, color, ow=9):
        self.poly(pts, color)
        self.polyline(pts, ow, INK, close=True)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) / 6))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color)

    def cloud(self, cx, cy, puffs, color=FLUFF, ow=5):
        for dx, dy, r in puffs:
            self.circle(cx + dx, cy + dy, r + ow, INK)
        for dx, dy, r in puffs:
            self.circle(cx + dx, cy + dy, r, color)

    def tuft(self, cx, cy, s=1.0):
        puffs = [(-26, 6, 20), (0, -10, 26), (27, 5, 21), (2, 12, 22)]
        self.cloud(cx, cy, [(dx * s, dy * s, r * s) for dx, dy, r in puffs])


# Stroke font on a 4x6 grid, only the letters the caption needs.
GLYPHS = {
    "I": [[(0, 0), (4, 0)], [(2, 0), (2, 6)], [(0, 6), (4, 6)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "P": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "D": [[(0, 6), (0, 0), (2, 0), (4, 2), (4, 4), (2, 6), (0, 6)]],
    "B": [[(0, 6), (0, 0), (3, 0), (4, 1), (3, 3), (0, 3)],
          [(3, 3), (4, 4), (3, 6), (0, 6)]],
    "Y": [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    "S": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3),
           (4, 4), (4, 5), (3, 6), (1, 6), (0, 5)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
}


def draw_text(img, text, cx, y, unit=7.0, width=10, color=INK):
    advance = 5.4 * unit
    x = cx - advance * len(text) / 2
    for ch in text:
        if ch == "O":
            img.arc(x + 2 * unit, y + 3 * unit, 2 * unit, 3 * unit,
                    0, 360, width, color)
        elif ch == ".":
            img.circle(x + 2 * unit, y + 6 * unit, width * 0.62, color)
        elif ch in GLYPHS:
            for stroke in GLYPHS[ch]:
                img.polyline([(x + gx * unit, y + gy * unit)
                              for gx, gy in stroke], width, color)
        x += advance


def spring(img, x, y, height=78):
    pts = []
    for i in range(9):
        pts.append((x + (16 if i % 2 else -16), y - height * i / 8))
    img.polyline(pts, 8, GRAY)
    img.ell_o(x, y - height - 8, 26, 12, CORAL, ow=4)


def scene(img):
    # Room
    img.rect(0, 0, 1024, 1024, WALL)
    img.rect(0, 812, 1024, 212, FLOOR)
    for yy in (862, 918, 974):
        img.rect(0, yy, 1024, 5, FLOOR_LINE)
    for xx in (140, 430, 720):
        img.rect(xx, 812, 5, 212, FLOOR_LINE)
    img.rect(0, 800, 1024, 14, WHITE)
    img.ellipse(512, 946, 440, 72, RUG)
    img.arc(512, 946, 440, 72, 0, 360, 6, CORAL_DARK)

    # Crooked picture frame: the explosion shook it.
    frame = [(128, 118), (318, 92), (340, 262), (150, 288)]
    img.poly_o(frame, (160, 104, 62), ow=8)
    img.poly([(152, 138), (300, 116), (318, 244), (170, 266)], WHITE)
    img.ellipse(238, 205, 34, 27, GOLD_DARK)
    for dx, dy in ((-42, -34), (-14, -48), (16, -48), (42, -32)):
        img.ellipse(238 + dx, 205 + dy, 13, 17, GOLD_DARK)

    # Sofa back and cushions
    img.rrect_o(96, 330, 832, 340, 72, TEAL)
    img.rrect_o(150, 362, 320, 238, 46, TEAL_LIGHT, ow=4)
    img.rrect_o(554, 362, 320, 238, 46, TEAL_LIGHT, ow=4)
    for bx in (310, 714):
        img.circle(bx, 481, 10, TEAL_DARK)

    # Fluff burst plastered on the backrest, behind the dog
    img.tuft(292, 414, 1.5)
    img.tuft(738, 402, 1.4)
    img.tuft(512, 348, 1.15)
    img.tuft(206, 548, 1.1)
    img.tuft(826, 556, 1.1)
    img.tuft(368, 330, 0.9)
    img.tuft(664, 324, 0.85)

    # Seat base, intact side cushions, burst centre cushion
    img.rrect_o(110, 648, 804, 168, 42, TEAL_DARK)
    img.rrect_o(206, 606, 252, 92, 34, TEAL_LIGHT, ow=4)
    img.rrect_o(566, 606, 252, 92, 34, TEAL_LIGHT, ow=4)
    img.ellipse(512, 706, 238, 84, INK)
    img.ellipse(512, 700, 230, 78, CORAL)
    flap_l = [(272, 652), (420, 722), (306, 788), (232, 714)]
    flap_r = [(752, 652), (606, 724), (720, 790), (794, 712)]
    img.poly_o(flap_l, CORAL_DARK, ow=8)
    img.poly_o(flap_r, CORAL_DARK, ow=8)
    spring(img, 292, 700, height=118)
    spring(img, 736, 692, height=104)

    # Arms over the seat ends
    img.rrect_o(72, 498, 154, 308, 62, TEAL)
    img.rrect_o(798, 498, 154, 308, 62, TEAL)
    img.ellipse(149, 528, 58, 26, TEAL_LIGHT)
    img.ellipse(875, 528, 58, 26, TEAL_LIGHT)
    img.tuft(150, 500, 0.9)
    img.tuft(878, 492, 0.85)
    for lx in (150, 840):
        img.rect(lx, 806, 34, 58, INK)

    # Fluff mound the dog is planted in
    mound = [(-216, 30, 66), (-140, -14, 80), (-48, -34, 88),
             (52, -32, 86), (148, -10, 80), (222, 34, 62), (0, 40, 92)]
    img.cloud(512, 696, mound)

    # Tail wagging out the side, with motion arcs
    img.line((664, 726), (756, 652), 52, INK)
    img.line((664, 726), (756, 652), 40, GOLD_DEEP)
    img.circle(762, 646, 27, CREAM)

    # Dog body, sitting proudly
    img.ell_o(500, 692, 218, 132, GOLD_DEEP)
    img.ell_o(500, 586, 152, 168, GOLD)
    img.ellipse(500, 632, 96, 118, CREAM)
    # Haunch paws peeking out of the fluff
    img.ell_o(322, 756, 62, 36, CREAM, ow=5)
    img.ell_o(682, 756, 62, 36, CREAM, ow=5)
    for px in (322, 682):
        for dx in (-24, 0, 24):
            img.line((px + dx, 736), (px + dx, 756), 6, INK)

    # Left front leg: paw gripping the torn seam (the evidence)
    img.line((432, 596), (414, 712), 76, INK)
    img.line((432, 596), (414, 712), 62, GOLD)
    seam = [(352, 724), (452, 706), (478, 756), (378, 780)]
    img.poly_o(seam, CORAL_DARK, ow=8)
    for i in range(5):
        sx = 372 + i * 22
        img.line((sx, 730 - i * 3), (sx + 10, 742 - i * 3), 5, WHITE)
    img.ell_o(414, 728, 50, 32, CREAM, ow=5)
    for dx in (-26, 0, 26):
        img.line((414 + dx, 706), (414 + dx, 728), 6, INK)
    # Loose threads trailing from the gripped seam
    img.arc(486, 736, 34, 20, -30, 190, 6, CORAL_DARK)
    img.arc(502, 760, 26, 15, -10, 200, 6, CORAL_DARK)

    # Collar
    img.arc(500, 500, 118, 74, 18, 162, 26, RED)
    img.circle(500, 578, 17, (245, 197, 66))
    img.arc(500, 578, 17, 17, 0, 360, 5, INK)

    # Ears, then the big head
    ear_l = [(392, 272), (322, 330), (316, 468), (368, 528),
             (428, 492), (436, 348)]
    ear_r = [(612, 264), (686, 322), (694, 458), (640, 520),
             (580, 484), (570, 340)]
    img.poly_o(ear_l, GOLD_DARK, ow=9)
    img.poly_o(ear_r, GOLD_DARK, ow=9)
    img.ell_o(500, 388, 168, 152, GOLD)
    img.tuft(500, 244, 1.05)          # fluff wig
    img.tuft(352, 300, 0.55)
    img.tuft(652, 292, 0.5)

    # Face: muzzle, nose, smug smile, tiny blep
    img.ell_o(500, 460, 98, 70, CREAM, ow=4)
    img.ell_o(500, 428, 36, 25, (46, 38, 34), ow=4)
    img.ellipse(488, 420, 11, 7, WHITE)
    img.line((500, 452), (500, 466), 7, INK)
    img.arc(472, 458, 30, 24, 15, 150, 8, INK)
    img.arc(528, 458, 30, 24, 30, 165, 8, INK)
    img.ell_o(540, 498, 19, 25, TONGUE, ow=4)
    img.line((540, 482), (540, 508), 5, CORAL_DARK)
    img.ellipse(384, 452, 31, 16, PINK)
    img.ellipse(616, 452, 31, 16, PINK)
    img.tuft(566, 436, 0.42)          # one tuft stuck by the nose

    # Eyes: big, bright, lids lowered just a touch, looking aside
    for ex, brow_y in ((434, 322), (566, 314)):
        img.ellipse(ex, 378, 29, 37, WHITE)
        img.ellipse(ex + 9, 382, 21, 29, (46, 38, 34))
        img.circle(ex + 2, 366, 9, WHITE)
        img.circle(ex + 16, 392, 4.5, WHITE)
        img.arc(ex, 378, 30, 38, 195, 345, 13, GOLD)
        img.arc(ex, 378, 30, 38, 205, 335, 7, INK)
        img.arc(ex, brow_y + 26, 36, 24, 205, 335, 9, INK)

    # Right front leg raised clear of the ear: the oath paw, pad out
    img.line((586, 580), (706, 470), 76, INK)
    img.line((586, 580), (706, 470), 62, GOLD)
    img.ell_o(728, 438, 50, 58, CREAM, ow=5)
    img.ellipse(728, 458, 24, 18, TONGUE)
    for dx, dy in ((-33, -28), (-11, -42), (13, -42), (34, -26)):
        img.ellipse(728 + dx, 438 + dy, 11, 14, TONGUE)

    # A front band of fluff the dog is sunk into, over the haunches
    front = [(-210, 16, 48), (-118, -6, 54), (118, -6, 54),
             (212, 18, 46)]
    img.cloud(506, 812, front)

    # Torn cushion flaps and springs, in front of the seat, beside the dog
    img.poly_o([(238, 686), (356, 748), (252, 806), (206, 744)],
               CORAL_DARK, ow=8)
    img.poly_o([(786, 686), (668, 748), (774, 806), (820, 744)],
               CORAL_DARK, ow=8)
    spring(img, 262, 712, height=126)
    spring(img, 764, 704, height=112)
    # The gripped seam, redrawn clear of the front fluff
    img.poly_o([(344, 744), (472, 724), (496, 768), (370, 790)],
               CORAL_DARK, ow=8)
    for i in range(5):
        sx = 372 + i * 24
        img.line((sx, 748 - i * 3), (sx + 11, 760 - i * 3), 5, WHITE)
    img.ell_o(414, 730, 50, 32, CREAM, ow=5)
    for dx in (-26, 0, 26):
        img.line((414 + dx, 708), (414 + dx, 730), 6, INK)
    img.arc(508, 744, 30, 18, -30, 190, 6, CORAL_DARK)

    # Front fluff drifts and floating tufts
    img.tuft(272, 824, 1.0)
    img.tuft(752, 828, 0.95)
    img.tuft(540, 846, 0.8)
    img.tuft(196, 884, 1.0)
    img.tuft(838, 890, 0.95)
    img.tuft(420, 918, 0.7)
    img.tuft(646, 926, 0.65)
    img.tuft(238, 300, 0.6)
    img.tuft(806, 300, 0.55)
    for fx, fy, fr in ((262, 452, 13), (768, 452, 12), (420, 168, 11),
                       (150, 640, 12), (884, 648, 11), (512, 120, 10)):
        img.tuft(fx, fy, fr / 26)

    # Speech bubble: the denial, spoken plainly
    img.poly_o([(646, 196), (596, 292), (714, 214)], WHITE, ow=8)
    img.rrect_o(540, 48, 456, 172, 44, WHITE, ow=6)
    draw_text(img, "IT EXPLODED", 768, 86, unit=6.6, width=10)
    draw_text(img, "BY ITSELF.", 768, 142, unit=6.6, width=10)


def encode_png(img):
    out_w = W // SS
    raw = bytearray()
    buf = img.buf
    for y in range(out_w):
        raw.append(0)
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        for x in range(out_w):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for c in range(3):
                raw.append((buf[i0 + c] + buf[i0 + 3 + c] +
                            buf[i1 + c] + buf[i1 + 3 + c]) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", out_w, out_w, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    img = Img()
    scene(img)
    png = encode_png(img)
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    print("wrote %s (%d bytes)" % (path, len(png)))


if __name__ == "__main__":
    main()
