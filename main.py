#!/usr/bin/env python3
"""SCOOP DREAMS - a giant ice-cream-cone shopfront, drawn with stdlib only."""
import math
import os
import random
import struct
import zlib

W, H, SS = 600, 800, 2
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)

INK = (43, 30, 52)
CREAM = (255, 243, 214)
GOLD = (255, 199, 84)


def span(y, x0, x1, c):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x, y, w, h, c):
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, int(x * SS), int((x + w) * SS) - 1, c)


def circle(cx, cy, r, c):
    for yy in range(int((cy - r) * SS), int((cy + r) * SS) + 1):
        dy = (yy + 0.5) / SS - cy
        if abs(dy) > r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        span(yy, int((cx - dx) * SS), int((cx + dx) * SS), c)


def ellipse(cx, cy, rx, ry, c):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        dy = (yy + 0.5) / SS - cy
        if abs(dy) > ry:
            continue
        dx = rx * math.sqrt(max(0.0, 1 - (dy / ry) ** 2))
        span(yy, int((cx - dx) * SS), int((cx + dx) * SS), c)


def polygon(pts, c):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = (yy + 0.5) / SS
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), c)


def in_convex(x, y, pts):
    sign = 0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        cr = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if cr:
            s = 1 if cr > 0 else -1
            if sign and s != sign:
                return False
            sign = s
    return True


def line(p1, p2, w, c, clip=None):
    r = w / 2
    x0, x1 = min(p1[0], p2[0]) - r, max(p1[0], p2[0]) + r
    y0, y1 = min(p1[1], p2[1]) - r, max(p1[1], p2[1]) + r
    if clip is not None:  # only scan where the clip shape can be
        x0 = max(x0, min(p[0] for p in clip))
        x1 = min(x1, max(p[0] for p in clip))
        y0 = max(y0, min(p[1] for p in clip))
        y1 = min(y1, max(p[1] for p in clip))
    vx, vy = p2[0] - p1[0], p2[1] - p1[1]
    vv = vx * vx + vy * vy or 1.0
    for yy in range(int(y0 * SS), int(y1 * SS) + 1):
        y = (yy + 0.5) / SS
        run = None
        for xx in range(int(x0 * SS), int(x1 * SS) + 1):
            x = (xx + 0.5) / SS
            t = max(0.0, min(1.0, ((x - p1[0]) * vx + (y - p1[1]) * vy) / vv))
            ok = math.hypot(x - p1[0] - t * vx, y - p1[1] - t * vy) <= r
            if ok and clip is not None:
                ok = in_convex(x, y, clip)
            if ok and run is None:
                run = xx
            if not ok and run is not None:
                span(yy, run, xx - 1, c)
                run = None
        if run is not None:
            span(yy, run, int(x1 * SS), c)


def polyline(pts, w, c, clip=None):
    for i in range(len(pts) - 1):
        line(pts[i], pts[i + 1], w, c, clip)


def rrect(x, y, w, h, rad, c):
    for yy in range(int(y * SS), int((y + h) * SS) + 1):
        py = (yy + 0.5) / SS
        dy = max(y + rad - py, 0, py - (y + h - rad))
        if dy > rad:
            continue
        inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy))
        span(yy, int((x + inset) * SS), int((x + w - inset) * SS), c)


def arch(cx, top, half_w, bottom, c):
    """Rectangle with a semicircular top; top is the crown y."""
    cy = top + half_w
    for yy in range(int(top * SS), int(bottom * SS) + 1):
        y = (yy + 0.5) / SS
        if y < cy:
            dx = math.sqrt(max(0.0, half_w ** 2 - (y - cy) ** 2))
        else:
            dx = half_w
        span(yy, int((cx - dx) * SS), int((cx + dx) * SS), c)


def arc_pts(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# ---------------- stroke font (unit box, y down) ----------------
def _arc(cx, cy, rx, ry, a0, a1, n=14):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


GLYPHS = {
    'S': [[(0.82, 0.16), (0.62, 0.03), (0.34, 0.03), (0.16, 0.16),
           (0.18, 0.34), (0.38, 0.46), (0.66, 0.54), (0.84, 0.68),
           (0.82, 0.86), (0.62, 0.98), (0.34, 0.98), (0.15, 0.85)]],
    'C': [_arc(0.52, 0.5, 0.38, 0.47, -52, -308)],
    'O': [_arc(0.5, 0.5, 0.4, 0.48, 0, 360, 28)],
    'P': [[(0.18, 1.0), (0.18, 0.02), (0.58, 0.02)] +
          _arc(0.58, 0.26, 0.28, 0.24, -90, 90) + [(0.18, 0.5)]],
    'D': [[(0.18, 1.0), (0.18, 0.02), (0.42, 0.02)] +
          _arc(0.42, 0.5, 0.42, 0.48, -90, 90) + [(0.18, 0.98)]],
    'R': [[(0.18, 1.0), (0.18, 0.02), (0.56, 0.02)] +
          _arc(0.56, 0.25, 0.28, 0.23, -90, 90) + [(0.18, 0.48)],
          [(0.52, 0.5), (0.86, 1.0)]],
    'E': [[(0.84, 0.02), (0.18, 0.02), (0.18, 0.98), (0.86, 0.98)],
          [(0.18, 0.5), (0.72, 0.5)]],
    'A': [[(0.05, 1.0), (0.5, 0.0), (0.95, 1.0)], [(0.27, 0.66), (0.73, 0.66)]],
    'M': [[(0.08, 1.0), (0.08, 0.02), (0.5, 0.62), (0.92, 0.02), (0.92, 1.0)]],
    'I': [[(0.5, 0.02), (0.5, 0.98)], [(0.18, 0.02), (0.82, 0.02)],
          [(0.18, 0.98), (0.82, 0.98)]],
    'N': [[(0.12, 1.0), (0.12, 0.02), (0.88, 0.98), (0.88, 0.02)]],
    'U': [[(0.12, 0.02), (0.12, 0.62)] + _arc(0.5, 0.62, 0.38, 0.36, 180, 0) +
          [(0.88, 0.02)]],
    '7': [[(0.08, 0.04), (0.92, 0.04), (0.42, 1.0)]],
    ' ': [],
}


def text(s, cx, cy, height, stroke, c, tracking=0.16):
    cw = height * 0.62
    step = cw + height * tracking * 0.5
    total = step * len(s) - (step - cw)
    x = cx - total / 2
    for ch in s:
        for stroke_pts in GLYPHS[ch]:
            pts = [(x + px * cw, cy - height / 2 + py * height)
                   for px, py in stroke_pts]
            polyline(pts, stroke, c)
        x += step
    return total


def outlined_circle(cx, cy, r, c, ow=5):
    circle(cx, cy, r + ow, INK)
    circle(cx, cy, r, c)


# ---------------- sky ----------------
top_c, hor_c = (14, 94, 110), (255, 205, 158)
for yy in range(int(662 * SS)):
    t = yy / (662 * SS)
    c = tuple(int(top_c[i] + (hor_c[i] - top_c[i]) * t ** 1.35) for i in range(3))
    span(yy, 0, CW - 1, c)

# sun halo behind the scoops
circle(300, 228, 202, (255, 226, 146))
circle(300, 228, 202 - 0, (255, 226, 146))
polyline(arc_pts(300, 228, 202, 202, 0, 2 * math.pi, 72), 5, (240, 178, 92))

# clouds
for cx, cy, s in [(88, 104, 1.0), (512, 88, 0.9), (70, 262, 0.62), (532, 248, 0.66)]:
    for dx, dy, r in [(-34, 8, 24), (0, -6, 32), (36, 8, 25), (0, 12, 28)]:
        circle(cx + dx * s, cy + dy * s, r * s, (255, 240, 216))

# sparkles + distant birds
rng = random.Random(11)
for _ in range(26):
    x, y = rng.uniform(24, 576), rng.uniform(24, 330)
    if math.hypot(x - 300, y - 228) < 215:
        continue
    r = rng.uniform(4, 8)
    line((x - r, y), (x + r, y), 3, (255, 238, 190))
    line((x, y - r), (x, y + r), 3, (255, 238, 190))
for x, y, s in [(118, 168, 1.0), (474, 158, 0.85), (436, 196, 0.65)]:
    polyline([(x - 13 * s, y), (x - 2 * s, y - 7 * s), (x + 4 * s, y)], 3.4, (18, 70, 84))
    polyline([(x + 4 * s, y), (x + 12 * s, y - 7 * s), (x + 20 * s, y)], 3.4, (18, 70, 84))

# ---------------- pavement ----------------
rect(0, 662, 600, 138, (233, 213, 186))
rect(0, 662, 600, 7, (196, 168, 138))
for i in range(-4, 9):  # perspective slab joints
    line((300 + i * 52, 669), (300 + i * 96, 758), 3, (198, 172, 142))
line((0, 706), (600, 706), 3, (198, 172, 142))
line((0, 740), (600, 740), 3, (198, 172, 142))
rect(0, 758, 600, 12, (168, 140, 112))          # curb
rect(0, 770, 600, 30, (44, 62, 78))             # street strip
for x in range(28, 600, 92):
    rect(x, 782, 44, 6, (255, 226, 150))
ellipse(300, 728, 222, 30, (205, 178, 146))     # soft building shadow

# ---------------- cone body (the building) ----------------
cone = [(158, 378), (442, 378), (400, 708), (200, 708)]
polygon(cone, (226, 160, 84))
inset = [(170, 386), (430, 386), (392, 700), (208, 700)]
for k in range(-9, 10):
    line((300 + k * 44 - 190, 700), (300 + k * 44 + 190, 386), 7, (178, 112, 52), inset)
    line((300 + k * 44 + 190, 700), (300 + k * 44 - 190, 386), 7, (178, 112, 52), inset)
polygon([(392, 700), (430, 386), (442, 378), (400, 708)], (196, 126, 58))  # side shade
polyline(cone + [cone[0]], 6, INK)

# ---------------- scoops ----------------
scoops = [  # cx, cy, r, fill, shade, highlight tint
    (178, 298, 90, (116, 216, 176), (78, 178, 142), (190, 240, 216)),   # mint
    (422, 298, 90, (146, 90, 58), (112, 64, 40), (196, 140, 102)),      # chocolate
    (300, 212, 108, (255, 128, 166), (232, 92, 138), (255, 196, 216)),  # strawberry
]
for cx, cy, r, fill, shade, tint in scoops:
    # dripping lower edge
    for i in range(9):
        a = math.radians(28 + i * 15.5)
        dx, dy = cx + (r - 6) * math.cos(a), cy + (r - 6) * math.sin(a)
        drip = 13 + (10 if i % 2 else 0)
        circle(dx, dy + drip * 0.4, 15, INK)
    outlined_circle(cx, cy, r, fill, 5)
    for i in range(9):
        a = math.radians(28 + i * 15.5)
        dx, dy = cx + (r - 6) * math.cos(a), cy + (r - 6) * math.sin(a)
        drip = 13 + (10 if i % 2 else 0)
        circle(dx, dy + drip * 0.4, 11, fill)
    # right-side shade crescent + soft highlight
    polyline(arc_pts(cx, cy, r - 13, r - 13, -0.9, 0.95, 22), 17, shade)
    ellipse(cx - r * 0.46, cy - r * 0.52, r * 0.17, r * 0.09, tint)

# sprinkles (kept clear of the round windows)
sprinkle_cols = [(255, 214, 64), (64, 190, 220), (255, 255, 255),
                 (150, 90, 220), (255, 110, 90), (90, 220, 130)]
rng = random.Random(7)
for cx, cy, r, fill, shade, tint in scoops:
    placed = 0
    while placed < (30 if r > 100 else 15):
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(0, r - 26)
        x, y = cx + d * math.cos(a), cy + d * math.sin(a)
        if math.hypot(x - cx, y - (cy + 6)) < 58 and r == 90:
            continue
        ang = rng.uniform(0, math.pi)
        line((x - 7 * math.cos(ang), y - 7 * math.sin(ang)),
             (x + 7 * math.cos(ang), y + 7 * math.sin(ang)),
             6, sprinkle_cols[placed % len(sprinkle_cols)])
        placed += 1

# glowing round windows in the side scoops
for cx in (178, 422):
    outlined_circle(cx, 300, 39, CREAM, 5)
    circle(cx, 300, 32, (255, 205, 92))
    line((cx - 32, 300), (cx + 32, 300), 5, INK)
    line((cx, 268), (cx, 332), 5, INK)
    ellipse(cx - 13, 285, 11, 7, (255, 240, 190))

# cherry on top
polyline([(300, 96), (306, 74), (326, 58)], 6, (96, 58, 40))
polygon([(326, 58), (348, 42), (362, 52), (344, 68), (328, 66)], (74, 184, 96))
polyline([(326, 58), (348, 42), (362, 52), (344, 68), (328, 66), (326, 58)], 4, INK)
line((330, 60), (356, 50), 3, (46, 140, 72))
outlined_circle(300, 108, 35, (224, 38, 66), 5)
ellipse(286, 94, 12, 8, (255, 170, 185))

# ---------------- sign board ----------------
rrect(62, 346, 476, 112, 26, INK)
rrect(68, 352, 464, 100, 22, CREAM)
rrect(76, 360, 448, 84, 17, (84, 38, 86))
for x in range(96, 521, 34):  # marquee bulbs, top and bottom
    for y in (366, 438):
        circle(x, y, 7.5, INK)
        circle(x, y, 5.5, (255, 214, 92))
text("SCOOP DREAMS", 300, 403, 50, 8.5, CREAM)

# ICE CREAM ribbon under the sign
rrect(196, 462, 208, 34, 17, INK)
rrect(201, 467, 198, 24, 12, CREAM)
text("ICE CREAM", 300, 480, 19, 3.6, (84, 38, 86), tracking=0.22)

# ---------------- door with big 7 ----------------
arch(300, 512, 66, 710, INK)
arch(300, 518, 60, 710, CREAM)
arch(300, 526, 52, 710, (16, 128, 140))
polyline(arc_pts(300, 578, 52, 52, math.pi, 2 * math.pi, 28), 5, (10, 96, 106))
outlined_circle(300, 574, 21, (255, 205, 92), 4)
line((279, 574), (321, 574), 4.5, INK)
line((300, 553), (300, 595), 4.5, INK)
text("7", 300, 652, 72, 13, GOLD)
outlined_circle(340, 650, 8, GOLD, 3.5)
rrect(222, 706, 156, 18, 6, INK)
rrect(226, 709, 148, 13, 5, (176, 146, 114))
rrect(206, 722, 188, 18, 6, INK)
rrect(210, 725, 180, 13, 5, (192, 162, 128))

# ---------------- side dressing ----------------
# round tree, left, clear of the sign
rect(80, 584, 15, 124, (110, 70, 44))
polyline([(87, 588), (87, 708)], 5, INK)
for cx, cy, r in [(88, 524, 52), (56, 556, 34), (120, 556, 34)]:
    outlined_circle(cx, cy, r, (62, 172, 104), 5)
for x, y in [(66, 506), (104, 494), (118, 536), (72, 550), (94, 530)]:
    circle(x, y, 7, (255, 150, 180))
    circle(x, y, 3, GOLD)

# lamp post, right, head below the sign
line((556, 500), (556, 708), 8, INK)
outlined_circle(556, 482, 18, (255, 220, 120), 5)
polygon([(537, 470), (575, 470), (564, 452), (548, 452)], (84, 38, 86))
polyline([(537, 470), (575, 470), (564, 452), (548, 452), (537, 470)], 4, INK)

# bunting strung low across the cone shoulders, clear of all lettering
flag_cols = [(255, 128, 166), (255, 199, 84), (116, 216, 176), (96, 190, 230)]
for (x1, y1), (x2, y2) in [((170, 466), (122, 494)), ((432, 470), (540, 500))]:
    pts = [(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t + 14 * math.sin(math.pi * t))
           for t in [i / 20 for i in range(21)]]
    polyline(pts, 3, INK)
    for i in range(3):
        t = 0.2 + i * 0.3
        x = x1 + (x2 - x1) * t
        y = y1 + (y2 - y1) * t + 14 * math.sin(math.pi * t)
        polygon([(x - 10, y), (x + 10, y), (x, y + 22)], flag_cols[i % 4])

# planters flanking the steps
for cx in (158, 442):
    for dx, dy, r in [(-20, -16, 19), (0, -28, 23), (20, -16, 19)]:
        outlined_circle(cx + dx, 668 + dy, r, (62, 172, 104), 4)
    for dx, dy, c in [(-22, -26, (255, 128, 166)), (2, -40, (255, 199, 84)),
                      (24, -24, (255, 110, 90)), (-4, -18, (255, 255, 255))]:
        circle(cx + dx, 668 + dy, 7, c)
        circle(cx + dx, 668 + dy, 2.8, GOLD)
    polygon([(cx - 30, 668), (cx + 30, 668), (cx + 22, 712), (cx - 22, 712)],
            (214, 102, 64))
    polyline([(cx - 30, 668), (cx + 30, 668), (cx + 22, 712), (cx - 22, 712),
              (cx - 30, 668)], 5, INK)
    rect(cx - 33, 660, 66, 12, (190, 84, 52))
    polyline([(cx - 33, 660), (cx + 33, 660), (cx + 33, 672), (cx - 33, 672),
              (cx - 33, 660)], 4, INK)

# A-frame menu, right of the door
polygon([(478, 716), (500, 604), (540, 604), (556, 716)], INK)
polygon([(486, 710), (505, 612), (535, 612), (548, 710)], CREAM)
text("MENU", 520, 634, 16, 3.4, (84, 38, 86), tracking=0.1)
outlined_circle(520, 664, 13, (255, 128, 166), 3.5)
polygon([(509, 672), (531, 672), (520, 700)], (226, 160, 84))
polyline([(509, 672), (531, 672), (520, 700), (509, 672)], 3.5, INK)
line((513, 680), (527, 690), 3, (178, 112, 52))
line((527, 680), (513, 690), 3, (178, 112, 52))

# ---------------- downscale + write PNG ----------------
out = bytearray(W * H * 3)
for y in range(H):
    for x in range(W):
        i = ((2 * y) * CW + 2 * x) * 3
        j = i + CW * 3
        o = (y * W + x) * 3
        for k in range(3):
            out[o + k] = (buf[i + k] + buf[i + 3 + k] +
                          buf[j + k] + buf[j + 3 + k]) // 4

raw = b"".join(b"\x00" + bytes(out[y * W * 3:(y + 1) * W * 3]) for y in range(H))


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


png = (b"\x89PNG\r\n\x1a\n" +
       chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
       chunk(b"IDAT", zlib.compress(raw, 9)) +
       chunk(b"IEND", b""))

try:
    os.makedirs("/output", exist_ok=True)
    path = "/output/entry.png"
    with open(path, "wb") as f:
        f.write(png)
except OSError:
    path = "entry.png"
    with open(path, "wb") as f:
        f.write(png)
print("wrote", path, len(png), "bytes")
