#!/usr/bin/env python3
"""SCOOP DREAMS No. 7 - an ice-cream-cone shopfront, drawn from scratch.

Pure stdlib. Renders a 600x800 portrait PNG (2x supersampled, then
downsampled for smooth edges) to /output/entry.png by default, falling
back to ./entry.png. An explicit output path may be given as argv[1].
Deterministic: every sprinkle and sparkle comes from a fixed seed.
"""
import math
import os
import random
import struct
import sys
import zlib

W, H = 600, 800
SS = 2  # supersampling factor
DW, DH = W * SS, H * SS

INK = (58, 32, 54)          # deep plum-brown outline
CREAM = (255, 243, 214)
GOLD = (255, 199, 84)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


class Canvas:
    def __init__(self):
        self.px = bytearray(DW * DH * 3)

    def blend(self, x, y, color, alpha=1.0):
        if 0 <= x < DW and 0 <= y < DH:
            i = (y * DW + x) * 3
            if alpha >= 1.0:
                self.px[i:i + 3] = bytes(color)
            else:
                for k in range(3):
                    self.px[i + k] = int(self.px[i + k] * (1 - alpha)
                                          + color[k] * alpha)

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        xa, xb = int(x0 * SS), int(x1 * SS)
        ya, yb = int(y0 * SS), int(y1 * SS)
        row = bytes(color) * max(0, xb - xa)
        for y in range(max(0, ya), min(DH, yb)):
            if alpha >= 1.0:
                i = (y * DW + max(0, xa)) * 3
                self.px[i:i + len(row)] = row
            else:
                for x in range(max(0, xa), min(DW, xb)):
                    self.blend(x, y, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, fn=None):
        xa, xb = int((cx - rx) * SS), int((cx + rx) * SS) + 1
        ya, yb = int((cy - ry) * SS), int((cy + ry) * SS) + 1
        for y in range(max(0, ya), min(DH, yb)):
            dy = (y / SS - cy) / ry
            if abs(dy) > 1:
                continue
            span = rx * math.sqrt(1 - dy * dy)
            xs, xe = int((cx - span) * SS), int((cx + span) * SS)
            if fn is None and alpha >= 1.0:
                i = (y * DW + max(0, xs)) * 3
                self.px[i:i + (xe - xs) * 3] = bytes(color) * (xe - xs)
            else:
                for x in range(max(0, xs), min(DW, xe)):
                    c = fn(x / SS, y / SS) if fn else color
                    self.blend(x, y, c, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0, fn=None):
        self.ellipse(cx, cy, r, r, color, alpha, fn)

    def ring(self, cx, cy, r, width, color, alpha=1.0):
        ro, ri = r + width / 2, max(0.0, r - width / 2)
        ya, yb = int((cy - ro) * SS), int((cy + ro) * SS) + 1
        for y in range(max(0, ya), min(DH, yb)):
            dy = y / SS - cy
            if abs(dy) > ro:
                continue
            outer = math.sqrt(ro * ro - dy * dy)
            if abs(dy) < ri:
                inner = math.sqrt(ri * ri - dy * dy)
                spans = ((cx - outer, cx - inner), (cx + inner, cx + outer))
            else:
                spans = ((cx - outer, cx + outer),)
            for xa, xb in spans:
                xs, xe = max(0, int(xa * SS)), min(DW, int(xb * SS))
                if alpha >= 1.0:
                    i = (y * DW + xs) * 3
                    self.px[i:i + (xe - xs) * 3] = bytes(color) * (xe - xs)
                else:
                    for x in range(xs, xe):
                        self.blend(x, y, color, alpha)

    def polygon(self, pts, color, alpha=1.0, fn=None):
        ys = [p[1] for p in pts]
        ya, yb = int(min(ys) * SS), int(max(ys) * SS) + 1
        n = len(pts)
        for y in range(max(0, ya), min(DH, yb)):
            yy = y / SS
            nodes = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for j in range(0, len(nodes) - 1, 2):
                xs, xe = int(nodes[j] * SS), int(nodes[j + 1] * SS)
                if fn is None and alpha >= 1.0:
                    i = (y * DW + max(0, xs)) * 3
                    self.px[i:i + (xe - xs) * 3] = bytes(color) * (xe - xs)
                else:
                    for x in range(max(0, xs), min(DW, xe)):
                        c = fn(x / SS, yy) if fn else color
                        self.blend(x, y, c, alpha)

    def line(self, p1, p2, width, color, alpha=1.0):
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(2, int(dist * SS))
        for s in range(steps + 1):
            t = s / steps
            self.circle(p1[0] + (p2[0] - p1[0]) * t,
                        p1[1] + (p2[1] - p1[1]) * t,
                        width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=1.0, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, width, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=1.0, fn=None):
        if fn is None:
            self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
            self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
            for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                           (x0 + r, y1 - r), (x1 - r, y1 - r)):
                self.circle(cx, cy, r, color, alpha)
        else:
            # repaint interior with the shading function
            for y in range(int(y0 * SS), int(y1 * SS)):
                yy = y / SS
                for x in range(int(x0 * SS), int(x1 * SS)):
                    xx = x / SS
                    qx = max(x0 + r - xx, 0, xx - (x1 - r))
                    qy = max(y0 + r - yy, 0, yy - (y1 - r))
                    if math.hypot(qx, qy) <= r:
                        self.blend(x, y, fn(xx, yy), alpha)

    def rounded_outline(self, x0, y0, x1, y1, r, width, color):
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for k in range(13):
                a = math.radians(a0 + k * 7.5)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.polyline(pts, width, color, closed=True)

    def downsample(self):
        out = bytearray(W * H * 3)
        stride = DW * 3
        for y in range(H):
            r0 = bytes(self.px[(2 * y) * stride:(2 * y + 1) * stride])
            r1 = bytes(self.px[(2 * y + 1) * stride:(2 * y + 2) * stride])
            row = bytearray(W * 3)
            for k in range(3):
                p0, p1 = r0[k::3], r1[k::3]
                row[k::3] = bytes((a + b + c + d) >> 2 for a, b, c, d
                                  in zip(p0[0::2], p0[1::2],
                                         p1[0::2], p1[1::2]))
            out[y * W * 3:(y + 1) * W * 3] = row
        return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- text
def arc_pts(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


GLYPHS = {
    "S": [[(.80, .16), (.64, .05), (.40, .04), (.23, .14), (.19, .30),
           (.30, .43), (.54, .51), (.73, .59), (.81, .73), (.70, .89),
           (.44, .96), (.21, .89)]],
    "C": [arc_pts(.53, .50, .35, .45, -52, -308)],
    "O": [arc_pts(.50, .50, .36, .46, 0, 360, 36)],
    "P": [[(.24, .96), (.24, .05), (.56, .05)]
          + arc_pts(.56, .27, .26, .22, -90, 90) + [(.24, .49)]],
    "D": [[(.24, .96), (.24, .05), (.46, .05)]
          + arc_pts(.46, .50, .32, .45, -90, 90) + [(.24, .96)]],
    "R": [[(.24, .96), (.24, .05), (.56, .05)]
          + arc_pts(.56, .27, .26, .22, -90, 90) + [(.24, .49)],
          [(.50, .49), (.84, .96)]],
    "E": [[(.80, .06), (.27, .06), (.27, .94), (.80, .94)],
          [(.27, .50), (.68, .50)]],
    "A": [[(.06, .96), (.50, .04), (.94, .96)],
          [(.26, .63), (.74, .63)]],
    "M": [[(.07, .96), (.07, .05), (.50, .56), (.93, .05), (.93, .96)]],
    "I": [[(.50, .06), (.50, .94)],
          [(.20, .06), (.80, .06)], [(.20, .94), (.80, .94)]],
    "7": [[(.10, .06), (.90, .06), (.36, .96)]],
}
CHAR_W = {"I": 0.52, " ": 0.48}


def draw_text(cv, text, cx, cy, height, max_width, color, weight=0.20):
    widths = [CHAR_W.get(ch, 0.74) for ch in text]
    gap = 0.16
    total = (sum(widths) + gap * (len(text) - 1)) * height
    if total > max_width:
        height *= max_width / total
        total = max_width
    x = cx - total / 2
    for ch, wunit in zip(text, widths):
        cw = wunit * height
        if ch != " ":
            for stroke in GLYPHS[ch]:
                pts = [(x + px * cw, cy - height / 2 + py * height)
                       for px, py in stroke]
                cv.polyline(pts, height * weight, color)
        x += cw + gap * height
    return height


# ---------------------------------------------------------------- scene
def scoop(cv, cx, cy, r, light, base, dark, rng, sprinkle_n):
    def shade(x, y):
        dx, dy = (x - cx) / r, (y - cy) / r
        t = clamp(0.62 - 0.55 * dx - 0.65 * dy)   # light from upper left
        return mix(dark, light, t) if t > 0.45 else mix(dark, base, t / 0.45)
    # scalloped melting rim along the lower edge
    for k in range(9):
        a = math.radians(18 + k * 18)
        cv.circle(cx + (r - 6) * math.cos(a), cy + (r - 6) * math.sin(a),
                  r * 0.16, base, fn=shade)
    cv.circle(cx, cy, r, base, fn=shade)
    # glossy highlight
    cv.ellipse(cx - r * 0.38, cy - r * 0.45, r * 0.20, r * 0.11,
               (255, 255, 255), alpha=0.18)
    # sprinkles
    cols = [(255, 255, 255), (64, 200, 220), (255, 214, 64),
            (255, 92, 140), (120, 230, 150), (150, 110, 255)]
    for _ in range(sprinkle_n):
        a = rng.uniform(0, 2 * math.pi)
        d = r * math.sqrt(rng.uniform(0.05, 0.72))
        sx, sy = cx + d * math.cos(a), cy + d * math.sin(a) - r * 0.08
        ang = rng.uniform(0, math.pi)
        dx, dy = 7 * math.cos(ang), 7 * math.sin(ang)
        cv.line((sx - dx, sy - dy), (sx + dx, sy + dy), 5,
                rng.choice(cols))
    cv.ring(cx, cy, r, 5, INK)


def round_window(cv, cx, cy, r):
    cv.ring(cx, cy, r * 1.28, r * 0.55, (255, 214, 120), alpha=0.16)
    cv.circle(cx, cy, r, (255, 205, 92),
              fn=lambda x, y: mix((255, 168, 60), (255, 232, 160),
                                  clamp(0.7 - (y - cy) / (2 * r))))
    cv.line((cx - r, cy), (cx + r, cy), 6, INK)
    cv.line((cx, cy - r), (cx, cy + r), 6, INK)
    cv.ring(cx, cy, r, 6, INK)
    cv.ellipse(cx - r * 0.35, cy - r * 0.45, r * 0.22, r * 0.12,
               (255, 255, 255), alpha=0.5)


def cloud(cv, cx, cy, s):
    for dx, dy, r in ((-36, 10, 24), (-12, -4, 32), (18, -8, 30),
                      (42, 10, 23), (2, 12, 30)):
        cv.circle(cx + dx * s, cy + dy * s, r * s,
                  (255, 240, 218), alpha=0.95)
    cv.ellipse(cx + 2 * s, cy + 20 * s, 46 * s, 11 * s,
               (244, 196, 168), alpha=0.45)


def draw():
    cv = Canvas()
    rng = random.Random(7)

    # --- sky: dusk gradient, teal to peach
    stops = [(0.0, (18, 84, 96)), (0.45, (52, 140, 140)),
             (0.75, (240, 178, 128)), (1.0, (252, 205, 150))]
    for y in range(H):
        t = y / H
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                cv.rect(0, y, W, y + 1, mix(c0, c1, (t - t0) / (t1 - t0)))
                break

    # --- low sun disc behind the scoops
    cv.ring(300, 250, 238, 30, (255, 220, 150), alpha=0.35)
    cv.circle(300, 250, 228, (255, 226, 158),
              fn=lambda x, y: mix((255, 196, 118), (255, 240, 190),
                                  clamp(1 - (y - 22) / 456)))
    cv.ring(300, 250, 228, 4, (255, 240, 200), alpha=0.6)

    # --- sparkles + clouds
    for _ in range(26):
        sx, sy = rng.uniform(14, 586), rng.uniform(14, 330)
        if math.hypot(sx - 300, sy - 250) < 240:
            continue
        s = rng.uniform(4, 8)
        cv.line((sx - s, sy), (sx + s, sy), 3, (255, 240, 190), alpha=0.85)
        cv.line((sx, sy - s), (sx, sy + s), 3, (255, 240, 190), alpha=0.85)
    cloud(cv, 84, 108, 0.95)
    cloud(cv, 522, 92, 0.85)
    cloud(cv, 60, 300, 0.6)
    cloud(cv, 548, 286, 0.62)
    # two distant birds in the open sky at the sides
    for bx, by, bs in ((142, 152, 10), (488, 150, 9)):
        cv.polyline(arc_pts(bx - bs, by, bs, bs * 0.55, 200, 340, 10),
                    3.5, (30, 80, 88))
        cv.polyline(arc_pts(bx + bs, by, bs, bs * 0.55, 200, 340, 10),
                    3.5, (30, 80, 88))

    # --- ground: sidewalk, tiles, road
    cv.rect(0, 700, W, 768, (238, 206, 170))
    cv.rect(0, 700, W, 708, (214, 172, 132))
    for gx in range(-2, 9):
        cv.line((gx * 86, 768), (300 + (gx * 86 - 300) * 0.82, 708),
                3, (205, 164, 126), alpha=0.55)
    cv.line((0, 736), (W, 736), 3, (205, 164, 126))
    cv.rect(0, 768, W, 800, (44, 52, 74))
    for dx in range(18, W, 92):
        cv.rect(dx, 781, dx + 46, 787, (255, 224, 150))
    # soft building shadow
    cv.ellipse(300, 722, 232, 30, (120, 74, 60), alpha=0.28)
    cv.ellipse(300, 720, 180, 22, (120, 74, 60), alpha=0.22)

    # --- tree (left)
    cv.rect(52, 606, 66, 712, (96, 58, 44))
    cv.polyline([(52, 712), (52, 606), (66, 606), (66, 712)], 4, INK)
    for cx, cy, r in ((59, 540, 54), (24, 580, 36), (94, 580, 38),
                      (59, 590, 42)):
        cv.circle(cx, cy, r, (46, 160, 92),
                  fn=lambda x, y, cx=cx, cy=cy, r=r: mix(
                      (26, 110, 66), (96, 205, 120),
                      clamp(0.65 - 0.5 * (x - cx) / r - 0.6 * (y - cy) / r)))
        cv.ring(cx, cy, r, 5, INK)
    for _ in range(13):
        a, d = rng.uniform(0, 6.28), rng.uniform(22, 56)
        cv.circle(59 + d * math.cos(a), 562 + d * math.sin(a) * 0.9, 6,
                  rng.choice([(255, 150, 180), (255, 190, 205),
                              (255, 240, 220)]))

    # --- lamp (right)
    cv.ring(548, 552, 38, 18, (255, 220, 140), alpha=0.10)
    cv.ring(548, 552, 26, 14, (255, 220, 140), alpha=0.13)
    cv.rect(544, 576, 552, 714, INK)
    cv.polygon([(528, 540), (568, 540), (558, 518), (538, 518)], INK)
    cv.circle(548, 554, 19, (255, 216, 120))
    cv.ring(548, 554, 19, 5, INK)
    cv.rect(534, 706, 562, 714, INK)

    # --- scoops: mint, chocolate, then big pink in front
    scoop(cv, 148, 300, 104, (168, 240, 205), (92, 214, 168),
          (44, 158, 122), rng, 16)
    scoop(cv, 452, 300, 104, (196, 132, 92), (146, 90, 58),
          (102, 58, 38), rng, 16)
    scoop(cv, 300, 232, 148, (255, 190, 214), (255, 128, 172),
          (232, 82, 132), rng, 34)

    # --- cherry on top
    cv.polyline([(300, 96), (314, 64), (336, 48)], 7, (70, 110, 52))
    leaf = [(336, 48), (352, 30), (380, 30), (384, 44), (364, 56),
            (344, 56)]
    cv.polygon(leaf, (64, 178, 96))
    cv.polyline(leaf, 4, INK, closed=True)
    cv.polyline([(340, 50), (378, 38)], 3.5, (36, 120, 64))
    cv.circle(300, 104, 44, (226, 44, 72),
              fn=lambda x, y: mix((168, 22, 52), (255, 110, 130),
                                  clamp(0.7 - 0.5 * (x - 300) / 44
                                        - 0.6 * (y - 104) / 44)))
    cv.ellipse(284, 86, 13, 8, (255, 255, 255), alpha=0.65)
    cv.ring(300, 104, 44, 5, INK)

    # --- glowing windows in the side scoops
    round_window(cv, 148, 316, 40)
    round_window(cv, 452, 316, 40)

    # --- cone body (waffle trapezoid)
    cone = [(104, 462), (496, 462), (424, 710), (176, 710)]

    def waffle(x, y):
        t = (y - 462) / 248
        base = mix((244, 178, 96), (214, 132, 66), t)
        side = clamp(abs(x - 300) / 200)
        base = mix(base, (176, 102, 52), side * side * 0.55)
        if (x + y) % 34 < 6 or (x - y) % 34 < 6:
            base = mix(base, (158, 92, 46), 0.55)
        return base
    cv.polygon(cone, (230, 155, 80), fn=waffle)
    cv.polyline(cone, 6, INK, closed=True)
    # rim where cone meets scoops
    cv.rounded_rect(96, 448, 504, 482, 16, (255, 232, 190))
    cv.rounded_outline(96, 448, 504, 482, 16, 5, INK)

    # --- main sign board
    cv.rounded_rect(34, 384, 566, 482, 26, (74, 36, 84),
                    fn=lambda x, y: mix((58, 26, 70), (104, 52, 112),
                                        clamp(1 - (y - 384) / 98)))
    cv.rounded_outline(34, 384, 566, 482, 26, 6, INK)
    cv.rounded_outline(46, 396, 554, 470, 18, 3, (255, 214, 130))
    for bx in range(66, 545, 42):
        for by in (404, 462):
            cv.circle(bx, by, 13, (255, 214, 120), alpha=0.18)
            cv.circle(bx, by, 6, GOLD)
    draw_text(cv, "SCOOP DREAMS", 303, 436, 62, 478, (58, 26, 70), 0.24)
    draw_text(cv, "SCOOP DREAMS", 300, 433, 62, 478, CREAM, 0.24)

    # --- sub sign
    cv.rounded_rect(188, 490, 412, 530, 20, CREAM)
    cv.rounded_outline(188, 490, 412, 530, 20, 5, INK)
    draw_text(cv, "ICE CREAM", 300, 510, 27, 196, (122, 52, 96), 0.22)

    # --- arched side windows on the cone
    for wx in (196, 404):
        cv.rounded_rect(wx - 27, 560, wx + 27, 648, 26, (255, 205, 92),
                        fn=lambda x, y: mix((255, 168, 60), (255, 232, 160),
                                            clamp(0.75 - (y - 560) / 120)))
        cv.line((wx, 560), (wx, 648), 5, INK)
        cv.line((wx - 27, 606), (wx + 27, 606), 5, INK)
        cv.rounded_outline(wx - 27, 560, wx + 27, 648, 26, 5, INK)
        # flower box under each side window
        cv.rounded_rect(wx - 32, 648, wx + 32, 664, 6, (146, 90, 58))
        cv.rounded_outline(wx - 32, 648, wx + 32, 664, 6, 4, INK)
        for fx in range(wx - 22, wx + 24, 15):
            cv.circle(fx, 646, 7, (64, 178, 96))
            cv.circle(fx + 4, 642, 5, (255, 120, 160))

    # --- door with the big 7
    door = [(238, 710), (238, 592)]
    door += [(300 + 62 * math.cos(math.radians(a)),
              592 - 62 * math.sin(math.radians(a)))
             for a in range(180, -1, -10)]
    door += [(362, 710)]
    cv.polygon(door, (16, 128, 140),
               fn=lambda x, y: mix((10, 96, 112), (32, 168, 176),
                                   clamp(1 - (y - 530) / 180)))
    cv.polyline(door, 6, INK, closed=True)
    inner = [(250, 710), (250, 594)]
    inner += [(300 + 50 * math.cos(math.radians(a)),
               594 - 50 * math.sin(math.radians(a)))
              for a in range(180, -1, -10)]
    inner += [(350, 710)]
    cv.polyline(inner, 3, (150, 230, 225))
    round_window(cv, 300, 584, 25)
    draw_text(cv, "7", 295, 668, 60, 58, (10, 80, 92), 0.27)
    draw_text(cv, "7", 292, 665, 60, 58, GOLD, 0.27)
    cv.circle(342, 660, 8, GOLD)
    cv.ring(342, 660, 8, 4, INK)

    # --- steps
    cv.rounded_rect(226, 710, 374, 726, 7, (206, 164, 128))
    cv.rounded_outline(226, 710, 374, 726, 7, 4, INK)
    cv.rounded_rect(212, 726, 388, 742, 7, (188, 144, 108))
    cv.rounded_outline(212, 726, 388, 742, 7, 4, INK)

    # --- planters flanking the door
    for px in (128, 472):
        for cx, cy, r in ((px, 664, 30), (px - 26, 680, 22),
                          (px + 26, 680, 22)):
            cv.circle(cx, cy, r, (52, 168, 96),
                      fn=lambda x, y, cx=cx, cy=cy, r=r: mix(
                          (30, 116, 68), (104, 212, 128),
                          clamp(0.65 - 0.5 * (x - cx) / r
                                - 0.6 * (y - cy) / r)))
            cv.ring(cx, cy, r, 5, INK)
        for _ in range(7):
            cv.circle(px + rng.uniform(-34, 34), rng.uniform(646, 686), 6,
                      rng.choice([(255, 120, 160), (255, 210, 90),
                                  (255, 245, 230)]))
        cv.polygon([(px - 38, 692), (px + 38, 692), (px + 30, 736),
                    (px - 30, 736)], (206, 104, 64),
                   fn=lambda x, y: mix((178, 82, 50), (228, 130, 84),
                                       clamp(1 - (y - 692) / 44)))
        cv.polyline([(px - 38, 692), (px + 38, 692), (px + 30, 736),
                     (px - 30, 736)], 5, INK, closed=True)
        cv.rect(px - 42, 686, px + 42, 698, (222, 120, 76))
        cv.polyline([(px - 42, 686), (px + 42, 686), (px + 42, 698),
                     (px - 42, 698)], 4, INK, closed=True)

    return cv


def main():
    cv = draw()
    rgb = cv.downsample()
    if len(sys.argv) > 1:
        out = sys.argv[1]
    else:
        out = "/output/entry.png"
        try:
            os.makedirs("/output", exist_ok=True)
        except OSError:
            out = "entry.png"
    try:
        size = write_png(out, rgb)
    except OSError:
        out = "entry.png"
        size = write_png(out, rgb)
    print(f"wrote {out} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
