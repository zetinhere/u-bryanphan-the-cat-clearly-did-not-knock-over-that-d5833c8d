#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Pure-stdlib vector-style illustration rendered with scanline shapes at 2x
and box-downsampled to a 1024x1024 PNG written to /output/entry.png.
A haloed orange tabby sits bolt upright beside a toppled teal mug; a trail
of coffee paw-prints leads from the spill straight to its (brown) paw,
while its huge round eyes insist on total innocence.
"""
import math, os, struct, zlib

S = 2            # supersample factor
W = H = 1024 * S

def C(hexs):
    return tuple(int(hexs[i:i+2], 16) for i in (0, 2, 4))

# palette
CREAM   = C("f9e8c9"); WALL_B = C("efc493"); TILE = C("bfe0d8"); TILE_D = C("9fcabe")
WOOD    = C("b5763f"); WOOD_D = C("8f5527"); WOOD_L = C("cf9257")
FUR     = C("f39c3c"); FUR_D  = C("d97a24"); FUR_DD = C("b95e14"); BELLY = C("fff1d6")
PINK    = C("f6a7a0"); NOSE   = C("e56b7a"); EYE    = C("5da85c"); PUPIL = C("2b2118")
TEAL    = C("1f8a8c"); TEAL_D = C("14686e"); TEAL_L = C("43b3b0")
COFFEE  = C("5b3420"); COFFEE_L = C("7d4b2a"); COFFEE_D = C("3f2415")
INK     = C("4a2c17"); WHITE  = C("ffffff"); HALO   = C("ffd94d"); HALO_D = C("f2b63c")
SHADOW  = C("9a6436"); LEAF   = C("5d9c59"); LEAF_D = C("40763d"); POT = C("c65d3d")

class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _span(self, y, x0, x1, col):
        if y < 0 or y >= H: return
        x0 = max(0, x0); x1 = min(W - 1, x1)
        if x1 < x0: return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def gradient(self, top, bot, y0=0, y1=1024):
        for yy in range(y0, y1):
            t = (yy - y0) / max(1, y1 - y0)
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            for k in range(S):
                self._span(yy * S + k, 0, W - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        if rot == 0.0:
            for y in range(int(cy - ry), int(cy + ry) + 1):
                d = (y - cy) / ry
                if abs(d) > 1: continue
                dx = rx * math.sqrt(1 - d * d)
                self._span(y, int(cx - dx), int(cx + dx), col)
        else:
            ca, sa = math.cos(rot), math.sin(rot)
            ext = math.hypot(rx, ry)
            for y in range(int(cy - ext), int(cy + ext) + 1):
                # solve span by sampling the row's quadratic
                xs = []
                for x in range(int(cx - ext), int(cx + ext) + 1, 4):
                    dx, dy = x - cx, y - cy
                    u = (dx * ca + dy * sa) / rx; v = (-dx * sa + dy * ca) / ry
                    if u * u + v * v <= 1: xs.append(x)
                if xs: self._span(y, min(xs), max(xs) + 3, col)

    def ring(self, cx, cy, rx, ry, thick, col, rot=0.0, a0=0.0, a1=2 * math.pi):
        steps = 220
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x = cx + rx * math.cos(a); y = cy + ry * math.sin(a)
            if rot:
                ca, sa = math.cos(rot), math.sin(rot)
                x, y = cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca
            self.ellipse(x, y, thick, thick, col)

    def poly(self, pts, col):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i]), int(nodes[i + 1]), col)

    def line(self, x1, y1, x2, y2, thick, col):
        n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
        for i in range(n + 1):
            t = i / n
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, thick, thick, col)

    def curve(self, pts, thick, col):
        # Catmull-Rom through pts
        p = [pts[0]] + pts + [pts[-1]]
        for i in range(len(p) - 3):
            for j in range(24):
                t = j / 24; t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p[i+1][0]) + (-p[i][0] + p[i+2][0]) * t +
                    (2*p[i][0] - 5*p[i+1][0] + 4*p[i+2][0] - p[i+3][0]) * t2 +
                    (-p[i][0] + 3*p[i+1][0] - 3*p[i+2][0] + p[i+3][0]) * t3)
                y = 0.5 * ((2 * p[i+1][1]) + (-p[i][1] + p[i+2][1]) * t +
                    (2*p[i][1] - 5*p[i+1][1] + 4*p[i+2][1] - p[i+3][1]) * t2 +
                    (-p[i][1] + 3*p[i+1][1] - 3*p[i+2][1] + p[i+3][1]) * t3)
                self.ellipse(x, y, thick, thick, col)

    def rrect(self, x, y, w, h, r, col):
        self.poly([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
                   (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], col)
        for cx, cy in [(x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)]:
            self.ellipse(cx, cy, r, r, col)

def draw(cv):
    # ---- room: warm wall, tiled splashback, window light ----
    cv.gradient(CREAM, WALL_B, 0, 720)
    # window, upper left
    cv.rrect(70, 60, 300, 400, 26, C("fff6df"))
    cv.rrect(92, 82, 256, 356, 18, C("bfe3ef"))
    cv.ellipse(275, 165, 52, 52, C("ffe9a3"))
    cv.ellipse(175, 305, 68, 30, C("e8f6fa")); cv.ellipse(262, 338, 58, 24, C("e8f6fa"))
    cv.poly([(212, 82), (228, 82), (228, 438), (212, 438)], C("fff6df"))
    cv.poly([(92, 252), (348, 252), (348, 268), (92, 268)], C("fff6df"))
    # sunbeam washing across the wall toward the cat
    cv.poly([(370, 120), (1024, 330), (1024, 560), (370, 430)], C("fbe3ae"))
    # hanging plant, upper right
    cv.line(905, 0, 905, 92, 3, INK)
    cv.poly([(845, 92), (965, 92), (940, 175), (870, 175)], POT)
    cv.poly([(845, 92), (965, 92), (958, 118), (852, 118)], C("a84a2e"))
    for dx, dy, r, col in [(-55, -18, 40, LEAF), (0, -42, 48, LEAF_D), (55, -16, 40, LEAF),
                            (-28, -52, 36, LEAF_D), (30, -55, 34, LEAF), (0, -8, 42, LEAF)]:
        cv.ellipse(905 + dx, 92 + dy, r, r * 0.72, col)
    cv.curve([(862, 130), (838, 210), (852, 285)], 7, LEAF_D)
    cv.curve([(950, 128), (972, 200), (958, 268)], 7, LEAF)
    for x, y in [(845, 200), (855, 262), (965, 192), (955, 252)]:
        cv.ellipse(x, y, 20, 13, LEAF, rot=0.6)
    # picture frame with a fish (the cat's alibi portrait)
    cv.rrect(420, 70, 138, 108, 10, WOOD_D); cv.rrect(433, 83, 112, 82, 6, C("fdf3da"))
    cv.ellipse(480, 124, 31, 16, TEAL); cv.poly([(507, 124), (532, 107), (532, 141)], TEAL_D)
    cv.ellipse(465, 119, 4.5, 4.5, WHITE)
    # tile splashback
    cv.poly([(0, 600), (1024, 600), (1024, 726), (0, 726)], TILE)
    for x in range(0, 1025, 128):
        cv.line(x, 600, x, 726, 3, TILE_D)
    cv.line(0, 663, 1024, 663, 3, TILE_D)

    # ---- table ----
    cv.poly([(0, 726), (1024, 726), (1024, 1024), (0, 1024)], WOOD)
    cv.poly([(0, 726), (1024, 726), (1024, 748), (0, 748)], WOOD_L)
    for y, col in [(812, WOOD_D), (900, WOOD_D), (982, WOOD_D)]:
        cv.line(0, y, 1024, y, 3, col)
    for x, y, ln in [(120, 782, 180), (700, 862, 230), (180, 945, 260), (760, 955, 170), (60, 868, 120)]:
        cv.line(x, y, x + ln, y, 3, WOOD_L)

    # soft shadows
    cv.ellipse(655, 888, 265, 42, SHADOW)
    cv.ellipse(255, 862, 215, 36, SHADOW)

    # ---- coffee spill (under mug, reaching toward the cat) ----
    cv.ellipse(330, 880, 235, 52, COFFEE)
    cv.ellipse(505, 905, 150, 38, COFFEE)
    cv.ellipse(180, 918, 130, 34, COFFEE)
    cv.ellipse(330, 868, 180, 34, COFFEE_L)
    cv.ellipse(500, 896, 105, 24, COFFEE_L)
    for x, y, r in [(95, 852, 13), (128, 838, 8), (585, 872, 11), (620, 905, 8),
                    (440, 945, 12), (250, 962, 9), (660, 940, 7), (70, 905, 8)]:
        cv.ellipse(x, y, r, r * 0.55, COFFEE)
    # glossy highlights on the puddle
    cv.ellipse(150, 848, 70, 26, COFFEE); cv.ellipse(430, 845, 80, 24, COFFEE); cv.ellipse(265, 862, 62, 10, C("a06a3e")); cv.ellipse(478, 890, 40, 7, C("a06a3e"))

    # ---- the cat: sitting bolt upright, halo and all ----
    # tail curling round the front, striped tip
    # tail wraps the right haunch only, tip resting by the hind paw
    cv.curve([(838, 742), (918, 812), (912, 892), (848, 922)], 36, FUR_DD)
    cv.curve([(838, 742), (918, 812), (912, 892), (848, 922)], 30, FUR)
    for x, y in [(892, 800), (912, 862), (884, 908)]:
        cv.ellipse(x, y, 12, 24, FUR_D, rot=0.5)
    cv.ellipse(845, 922, 32, 23, BELLY)
    # haunches + body
    cv.ellipse(520, 770, 105, 125, FUR); cv.ellipse(800, 770, 105, 125, FUR)
    cv.ellipse(660, 690, 205, 235, FUR)
    cv.ellipse(660, 720, 128, 185, BELLY)
    # body side stripes
    for x, y, rot in [(488, 640, 0.5), (480, 710, 0.35), (832, 640, -0.5), (840, 710, -0.35)]:
        cv.ellipse(x, y, 14, 42, FUR_D, rot=rot)
    # front legs, paws neatly together (one suspiciously coffee-brown)
    cv.rrect(572, 700, 62, 185, 30, FUR); cv.rrect(688, 700, 62, 185, 30, FUR)
    cv.line(574, 730, 574, 868, 5, FUR_D); cv.line(632, 730, 632, 868, 5, FUR_D)
    cv.line(690, 730, 690, 868, 5, FUR_D); cv.line(748, 730, 748, 868, 5, FUR_D)
    cv.ellipse(603, 892, 52, 30, BELLY); cv.ellipse(719, 892, 52, 30, BELLY)
    cv.ring(603, 892, 52, 30, 4, FUR_D, a0=0.15, a1=math.pi - 0.15)
    cv.ring(719, 892, 52, 30, 4, FUR_D, a0=0.15, a1=math.pi - 0.15)
    cv.ellipse(719, 900, 40, 20, COFFEE_L)          # the guilty paw
    for x in (585, 603, 621, 701, 719, 737):
        cv.line(x, 884, x, 902, 3, FUR_DD)
    # hind paws peeking out
    cv.ellipse(492, 895, 58, 28, BELLY); cv.ellipse(830, 895, 58, 28, BELLY)

    # ears
    cv.poly([(520, 300), (492, 128), (640, 205)], FUR)
    cv.poly([(800, 300), (828, 128), (680, 205)], FUR)
    cv.poly([(532, 272), (518, 168), (606, 218)], PINK)
    cv.poly([(788, 272), (802, 168), (714, 218)], PINK)
    # head
    cv.ellipse(660, 385, 205, 182, FUR)
    cv.ellipse(660, 420, 205, 150, FUR)               # cheek fullness
    # forehead + cheek stripes
    for x, ln in [(600, 52), (660, 62), (720, 52)]:
        cv.line(x, 222, x, 222 + ln, 11, FUR_D)
    for x, y, rot in [(478, 400, 1.2), (484, 452, 1.35), (842, 400, -1.2), (836, 452, -1.35)]:
        cv.ellipse(x, y, 11, 38, FUR_D, rot=rot)
    # muzzle
    cv.ellipse(660, 492, 112, 74, BELLY)
    cv.ellipse(612, 478, 52, 42, BELLY); cv.ellipse(708, 478, 52, 42, BELLY)
    # nose + tiny innocent mouth
    cv.poly([(632, 462), (688, 462), (660, 492)], NOSE)
    cv.curve([(660, 492), (660, 508), (640, 520), (622, 510)], 5, INK)
    cv.curve([(660, 492), (660, 508), (680, 520), (698, 510)], 5, INK)
    # blush
    cv.ellipse(522, 478, 34, 18, C("f7b267")); cv.ellipse(798, 478, 34, 18, C("f7b267"))
    # HUGE wide innocent eyes, glancing sideways at the mug
    for cx in (572, 748):
        cv.ellipse(cx, 385, 56, 66, WHITE)
        cv.ellipse(cx - 14, 392, 38, 48, EYE)
        cv.ellipse(cx - 16, 396, 20, 30, PUPIL)
        cv.ellipse(cx - 26, 368, 13, 13, WHITE)
        cv.ellipse(cx - 2, 414, 6, 6, WHITE)
        cv.ring(cx, 385, 56, 66, 5, INK, a0=math.pi * 1.05, a1=math.pi * 1.95)  # upper lid
    # raised brows: who, me?
    cv.curve([(522, 300), (566, 282), (618, 296)], 7, FUR_DD)
    cv.curve([(702, 296), (754, 282), (798, 300)], 7, FUR_DD)
    # whiskers
    for x1, y1, x2, y2 in [(560, 478, 415, 452), (562, 498, 420, 500), (566, 516, 438, 548),
                            (760, 478, 905, 452), (758, 498, 900, 500), (754, 516, 882, 548)]:
        cv.line(x1, y1, x2, y2, 3.5, C("fff6e6"))
    # one coffee droplet on the cheek — evidence!
    cv.ellipse(782, 512, 10, 15, COFFEE); cv.ellipse(779, 506, 3.5, 5, COFFEE_L)
    # halo, tilted with effort
    cv.ring(660, 148, 108, 30, 13, HALO_D, rot=-0.07)
    cv.ring(660, 144, 108, 30, 10, HALO, rot=-0.07)
    for x, y, r in [(520, 150, 7), (800, 128, 6), (660, 92, 5)]:
        cv.poly([(x, y - r * 2.2), (x + r * 0.55, y - r * 0.55), (x + r * 2.2, y),
                 (x + r * 0.55, y + r * 0.55), (x, y + r * 2.2), (x - r * 0.55, y + r * 0.55),
                 (x - r * 2.2, y), (x - r * 0.55, y - r * 0.55)], HALO)

    # ---- toppled mug, foreground left, mouth toward the spill ----
    # handle (behind body, sticking up-left)
    cv.ring(142, 720, 52, 66, 20, TEAL_D, rot=0.42, a0=math.pi * 0.62, a1=math.pi * 1.68)
    cv.ring(142, 720, 52, 66, 14, TEAL, rot=0.42, a0=math.pi * 0.62, a1=math.pi * 1.68)
    # body: a lying cylinder from base (left) to mouth (right)
    cv.poly([(150, 648), (368, 700), (368, 852), (150, 806)], TEAL)
    cv.poly([(150, 648), (368, 700), (368, 742), (150, 692)], TEAL_L)   # lit top band
    cv.poly([(150, 762), (368, 808), (368, 852), (150, 806)], TEAL_D)   # shaded underside
    cv.ellipse(152, 727, 34, 80, TEAL_D)                                # base
    cv.ellipse(156, 727, 24, 64, TEAL_L)
    # cream stripe + paw motif on the mug
    cv.poly([(212, 662), (246, 670), (246, 820), (212, 812)], BELLY)
    cv.ellipse(300, 768, 30, 24, BELLY)
    for dx, dy in [(-32, -26), (-11, -36), (11, -36), (32, -26)]:
        cv.ellipse(300 + dx, 768 + dy, 10, 13, BELLY)
    # mouth rim + dark coffee inside, tilted toward viewer
    cv.ellipse(372, 776, 46, 80, C("e8f4f2"))
    cv.ellipse(374, 776, 36, 68, COFFEE_D)
    cv.ellipse(380, 800, 24, 40, COFFEE)
    cv.ellipse(366, 736, 10, 20, C("8a5a34"))
    # last dribble from lip to puddle
    cv.curve([(392, 838), (404, 862), (398, 884)], 9, COFFEE)
    cv.ellipse(398, 890, 13, 7, COFFEE)
    # saucer, flipped nearby; spoon; sugar cubes
    cv.ellipse(120, 948, 88, 24, C("e8f4f2")); cv.ellipse(120, 940, 66, 18, TEAL_L)
    cv.line(238, 986, 348, 962, 8, C("c9ced6")); cv.ellipse(366, 959, 30, 16, C("dde3ea"), rot=-0.2)
    cv.ellipse(366, 959, 19, 9, C("b9c1cc"), rot=-0.2)
    for x, y in [(84, 862), (118, 878)]:
        cv.rrect(x, y, 34, 30, 7, WHITE); cv.rrect(x, y, 34, 11, 6, C("f3e2c8"))

    # ---- paw-print trail: spill -> guilty paw (drawn last, on the table) ----
    for x, y, s, rot in [(438, 922, 1.0, 0.4), (512, 958, 0.95, -0.3),
                         (592, 928, 0.9, 0.35), (666, 960, 0.85, -0.25)]:
        cv.ellipse(x, y, 17 * s, 13 * s, COFFEE_D, rot=rot)
        for dx, dy in [(-19, -15), (-7, -21), (6, -21), (18, -14)]:
            cv.ellipse(x + dx * s, y + dy * s, 6.5 * s, 8 * s, COFFEE_D, rot=rot)

def downsample(cv):
    out = bytearray(1024 * 1024 * 3)
    src = cv.px; n = S * S
    for y in range(1024):
        for x in range(1024):
            r = g = b = 0
            for dy in range(S):
                i = ((y * S + dy) * W + x * S) * 3
                for dx in range(S):
                    j = i + dx * 3
                    r += src[j]; g += src[j + 1]; b += src[j + 2]
            o = (y * 1024 + x) * 3
            out[o] = r // n; out[o + 1] = g // n; out[o + 2] = b // n
    return bytes(out)

def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * 3072:(y + 1) * 3072] for y in range(1024))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

if __name__ == "__main__":
    cv = Canvas()
    draw(cv)
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png", downsample(cv))
    print(f"wrote /output/entry.png 1024x1024 {size} bytes")
