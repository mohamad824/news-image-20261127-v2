#!/usr/bin/env python3
# news-image-20261127-v2 — "The World in One Day", FULL-DAY edition.
# One 1024x1024 PNG summing up Friday 27 November 2026 world news,
# cut-off ~09:00 UTC. Copper & Ink theme: warm ivory paper, deep
# ink-blue masthead and footer, terracotta/copper accents, ochre stats.
# Python 3.13 stdlib only. No network, no eval. Text is rendered from
# a real-TTF glyph atlas (Liberation Sans Bold + Regular) shipped
# beside this file as atlas.png + metrics.json. Deterministic output.
import json
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024

# ---- palette: Copper & Ink -------------------------------------------
PAPER = (247, 240, 225)      # warm ivory paper
PAPER2 = (242, 232, 211)     # slightly deeper ivory panels
INK = (27, 46, 74)           # deep ink-blue masthead / footer
INK2 = (38, 60, 92)          # lighter ink-blue
COPPER = (178, 84, 42)       # terracotta / copper accent
COPPER_D = (146, 62, 28)     # dark terracotta (grid headlines)
OCHRE = (176, 124, 22)       # ochre stat numbers
GOLD = (201, 148, 52)        # brass-gold rules
DARK = (32, 30, 28)          # body text
MUTED = (96, 88, 76)         # small grey-brown text
LINE = (190, 172, 140)       # hairlines
CREAM = (250, 244, 230)      # ivory text on ink
RULE_COPPER = (198, 110, 58)
MAP_LAND = (214, 196, 158)   # map land dots
MAP_SEA = (226, 232, 228)    # map sea
RED = (164, 44, 34)          # alert red
GREEN = (46, 110, 70)        # market green
TEAL = (36, 96, 104)

HERE = os.path.dirname(os.path.abspath(__file__))


# ---- PNG decode (atlas) and encode (output) --------------------------
def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    pos = 8
    idat = b""
    width = height = bitdepth = ctype = None
    palette = None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            width, height, bitdepth, ctype = struct.unpack(">IIBB", chunk[:10])
        elif typ == b"PLTE":
            palette = chunk
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
        pos += 12 + ln
    assert bitdepth == 8, "atlas must be 8-bit"
    raw = zlib.decompress(idat)
    if ctype == 6:
        ch = 4
    elif ctype == 2:
        ch = 3
    elif ctype == 3:
        ch = 1
    else:
        raise ValueError("unsupported atlas colour type %d" % ctype)
    stride = width * ch
    out = bytearray(width * height * ch)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        ftype = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ftype == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 255
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ftype == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ftype == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 255
        elif ftype != 0:
            raise ValueError("bad filter %d" % ftype)
        out[y * stride:(y + 1) * stride] = line
        prev = line
    if ctype == 3:
        rgba = bytearray(width * height * 4)
        for i in range(width * height):
            idx = out[i] * 3
            rgba[i * 4:i * 4 + 4] = bytes(
                (palette[idx], palette[idx + 1], palette[idx + 2], 255))
        return width, height, bytes(rgba)
    if ctype == 2:
        rgba = bytearray(width * height * 4)
        for i in range(width * height):
            rgba[i * 4:i * 4 + 4] = bytes(
                (out[i * 3], out[i * 3 + 1], out[i * 3 + 2], 255))
        return width, height, bytes(rgba)
    return width, height, bytes(out)


def encode_png(rgb, width, height):
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, payload):
        c = struct.pack(">I", len(payload)) + typ + payload
        return c + struct.pack(">I", zlib.crc32(typ + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ---- canvas -----------------------------------------------------------
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def fill_rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def rect(self, x, y, w, h, c, t=1):
        self.fill_rect(x, y, w, t, c)
        self.fill_rect(x, y + h - t, w, t, c)
        self.fill_rect(x, y, t, h, c)
        self.fill_rect(x + w - t, y, t, h, c)

    def hline(self, x, y, w, c, t=1):
        self.fill_rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.fill_rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            if t <= 1:
                self.set(x0, y0, c)
            else:
                self.fill_circle(x0, y0, t // 2, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def fill_circle(self, cx, cy, r, c):
        for yy in range(cy - r, cy + r + 1):
            dx = int(math.sqrt(max(0, r * r - (yy - cy) ** 2)))
            self.fill_rect(cx - dx, yy, 2 * dx + 1, 1, c)

    def circle(self, cx, cy, r, c, t=1):
        for a in range(0, 360, 2):
            rad = math.radians(a)
            self.fill_circle(int(cx + r * math.cos(rad)),
                             int(cy + r * math.sin(rad)), max(1, t // 2), c)

    def fill_poly(self, pts, c):
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.fill_rect(int(math.ceil(xs[i])), y,
                               int(math.floor(xs[i + 1])) - int(math.ceil(xs[i])) + 1,
                               1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            t = (yy - cy) / ry if ry else 0
            dx = int(rx * math.sqrt(max(0.0, 1 - t * t)))
            self.fill_rect(cx - dx, yy, 2 * dx + 1, 1, c)


# ---- glyph atlas text -------------------------------------------------
class Font:
    def __init__(self):
        with open(os.path.join(HERE, "metrics.json"), encoding="utf-8") as f:
            self.metrics = json.load(f)
        self.aw, self.ah, self.data = decode_png(os.path.join(HERE, "atlas.png"))
        self.g = self.metrics["glyphs"]

    def glyph(self, font, size, ch):
        return self.g.get("%s:%d:%d" % (font, size, ord(ch)))

    def width(self, font, size, text):
        w = 0
        for ch in text:
            gl = self.glyph(font, size, ch)
            if gl:
                w += gl[4]
        return w

    def draw(self, cv, x, y, font, size, text, color):
        # (x, y) = top-left of the text's cap area; baseline offset by size.
        cx = x
        base = y + size
        for ch in text:
            gl = self.glyph(font, size, ch)
            if gl is None:
                continue
            gx, gy, gw, gh, adv, ox, oy = gl
            if gw > 1 and gh > 1:
                for yy in range(gh):
                    sy = base + oy + yy
                    if sy < 0 or sy >= cv.h:
                        continue
                    for xx in range(gw):
                        sx = cx + ox + xx
                        if sx < 0 or sx >= cv.w:
                            continue
                        ai = ((gy + yy) * self.aw + (gx + xx)) * 4 + 3
                        a = self.data[ai]
                        if a == 0:
                            continue
                        i = (sy * cv.w + sx) * 3
                        if a == 255:
                            cv.px[i], cv.px[i + 1], cv.px[i + 2] = color
                        else:
                            cv.px[i] = (color[0] * a + cv.px[i] * (255 - a)) // 255
                            cv.px[i + 1] = (color[1] * a + cv.px[i + 1] * (255 - a)) // 255
                            cv.px[i + 2] = (color[2] * a + cv.px[i + 2] * (255 - a)) // 255
            cx += adv
        return cx


def wrap(font, size, text, maxw):
    words = text.split(" ")
    lines = []
    cur = ""
    for wd in words:
        trial = wd if not cur else cur + " " + wd
        if font.width("R", size, trial) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def draw_lines(cv, font, x, y, size, lines, color, lh=None, fname="R"):
    if lh is None:
        lh = size + 3
    for ln in lines:
        font.draw(cv, x, y, fname, size, ln, color)
        y += lh
    return y


# ---- world map: rough continent polygons (lon, lat) -------------------
CONTINENTS = [
    # North America
    [(-168, 66), (-140, 70), (-125, 72), (-110, 73), (-95, 80), (-85, 80),
     (-75, 72), (-65, 60), (-55, 52), (-60, 47), (-70, 42), (-75, 35),
     (-80, 32), (-85, 29), (-90, 21), (-95, 18), (-97, 16), (-92, 15),
     (-86, 13), (-83, 9), (-79, 9), (-85, 12), (-90, 14), (-97, 16),
     (-105, 20), (-110, 23), (-114, 28), (-120, 34), (-124, 40),
     (-124, 48), (-130, 55), (-145, 60), (-155, 58), (-162, 55), (-168, 66)],
    # Greenland
    [(-58, 64), (-45, 60), (-40, 65), (-30, 68), (-22, 70), (-25, 76),
     (-35, 80), (-55, 80), (-60, 75), (-58, 64)],
    # South America
    [(-79, 9), (-77, 4), (-80, -3), (-81, -6), (-77, -12), (-72, -18),
     (-70, -23), (-70, -30), (-73, -37), (-73, -44), (-70, -50),
     (-68, -55), (-65, -55), (-68, -50), (-62, -41), (-57, -38),
     (-52, -32), (-48, -27), (-41, -22), (-39, -17), (-35, -9),
     (-35, -6), (-40, -3), (-44, -2), (-50, 0), (-53, 4), (-58, 6),
     (-62, 9), (-68, 11), (-75, 11), (-79, 9)],
    # Africa
    [(-17, 15), (-17, 21), (-10, 31), (-5, 35), (0, 36), (10, 37),
     (11, 34), (20, 32), (30, 31), (32, 31), (35, 28), (37, 22),
     (39, 18), (43, 12), (48, 11), (51, 12), (46, 5), (41, 0),
     (40, -5), (40, -10), (36, -18), (33, -26), (28, -33), (20, -35),
     (17, -32), (15, -27), (12, -18), (13, -12), (12, -6), (9, -1),
     (9, 4), (-8, 5), (-13, 8), (-17, 15)],
    # Madagascar
    [(44, -16), (47, -15), (50, -16), (49, -20), (46, -25), (44, -22),
     (43, -18), (44, -16)],
    # Eurasia
    [(-10, 36), (-9, 43), (-2, 44), (-1, 46), (-4, 48), (0, 50),
     (3, 53), (8, 57), (8, 55), (12, 54), (18, 56), (21, 55),
     (24, 58), (28, 60), (30, 62), (32, 66), (40, 68), (55, 68),
     (68, 73), (75, 73), (85, 75), (100, 76), (110, 74), (120, 73),
     (130, 72), (140, 72), (150, 70), (158, 70), (162, 66), (170, 66),
     (178, 65), (178, 62), (170, 60), (162, 60), (158, 58), (156, 52),
     (150, 60), (142, 55), (140, 50), (135, 45), (130, 42), (127, 40),
     (122, 38), (120, 32), (122, 28), (120, 23), (115, 22), (110, 20),
     (108, 18), (105, 10), (104, 8), (100, 8), (98, 10), (94, 16),
     (92, 21), (89, 22), (86, 20), (82, 17), (80, 13), (77, 8),
     (75, 12), (72, 20), (68, 23), (66, 25), (62, 25), (58, 26),
     (56, 27), (54, 26), (52, 26), (50, 29), (50, 30), (48, 30),
     (44, 29), (42, 27), (39, 24), (39, 21), (35, 28), (34, 31),
     (33, 31), (30, 36), (27, 36), (26, 38), (23, 36), (22, 37),
     (19, 40), (16, 38), (14, 38), (12, 44), (8, 44), (3, 43),
     (0, 40), (-2, 37), (-6, 36), (-9, 37), (-10, 36)],
    # Japan
    [(130, 31), (133, 34), (137, 35), (140, 38), (142, 42), (144, 44),
     (141, 45), (139, 41), (136, 37), (132, 33), (130, 31)],
    # Indonesia
    [(95, 5), (98, 3), (100, 0), (103, -2), (106, -6), (110, -7),
     (114, -8), (118, -9), (122, -10), (125, -9), (128, -8), (131, -3),
     (135, -2), (138, -4), (140, -8), (137, -6), (132, -1), (128, 0),
     (124, 1), (120, 0), (116, 1), (112, -1), (108, -3), (105, -5),
     (101, -2), (97, 3), (95, 5)],
    # Philippines
    [(117, 7), (120, 10), (122, 14), (122, 18), (121, 18), (120, 16),
     (118, 12), (117, 7)],
    # Australia
    [(114, -22), (114, -30), (115, -35), (118, -35), (124, -33),
     (129, -32), (132, -32), (135, -35), (138, -35), (140, -38),
     (145, -38), (150, -37), (153, -32), (153, -27), (150, -23),
     (146, -19), (142, -15), (142, -11), (139, -15), (136, -15),
     (135, -12), (132, -12), (130, -13), (126, -14), (122, -17),
     (118, -20), (114, -22)],
    # New Zealand
    [(167, -45), (170, -42), (174, -39), (177, -38), (175, -40),
     (172, -43), (168, -46), (167, -45)],
    # United Kingdom
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (1, 53),
     (1, 51), (-2, 50), (-5, 50)],
]


def on_land(lon, lat):
    inside = False
    for poly in CONTINENTS:
        j = len(poly) - 1
        c = False
        for i in range(len(poly)):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if ((yi > lat) != (yj > lat)):
                xint = (xj - xi) * (lat - yi) / (yj - yi) + xi
                if lon < xint:
                    c = not c
            j = i
        if c:
            inside = True
    return inside


PINS = [
    (1, "Brussels", 50.85, 4.35), (2, "Ras Tanura", 26.64, 50.16),
    (3, "Riyadh", 24.71, 46.68), (4, "Khasab", 26.18, 56.25),
    (5, "Taipei", 25.03, 121.57), (6, "Seoul", 37.57, 126.98),
    (7, "Tokyo", 35.68, 139.69), (8, "New Delhi", 28.61, 77.21),
    (9, "Kyiv", 50.45, 30.52), (10, "Gaza", 31.50, 34.47),
    (11, "Mayon (Philippines)", 13.26, 123.69),
    (12, "Baghdad", 33.31, 44.36), (13, "Bangkok", 13.76, 100.50),
]


def draw_map(cv, font, mx, my, mw, mh):
    cv.fill_rect(mx, my, mw, mh, MAP_SEA)
    cv.rect(mx, my, mw, mh, INK, 1)
    step = 4
    for gy in range(my + 2, my + mh - 1, step):
        lat = 90.0 - (gy - my) / mh * 180.0
        for gx in range(mx + 2, mx + mw - 1, step):
            lon = (gx - mx) / mw * 360.0 - 180.0
            if on_land(lon, lat):
                cv.fill_circle(gx, gy, 1, MAP_LAND)
    # pass 1: all pin fills
    pts = []
    for num, _name, lat, lon in PINS:
        px = mx + int((lon + 180.0) / 360.0 * mw)
        py = my + int((90.0 - lat) / 180.0 * mh)
        pts.append((num, px, py))
        cv.fill_circle(px, py, 7, COPPER)
        cv.circle(px, py, 7, CREAM, 1)
    # pass 2: all numerals, so no numeral hides under a later pin.
    # Gulf cluster pins 2/3/12 sit ~4-9 px apart, so their numerals sit
    # just outside the circles in dark copper (readable on the pale map);
    # every pin stays at its true position.
    outside = {2: (0, -13), 3: (6, 12), 4: (6, -13), 12: (0, 12)}
    for num, px, py in pts:
        s = str(num)
        tw = font.width("B", 9, s)
        if num in outside:
            dx, dy = outside[num]
            font.draw(cv, px - tw // 2 + dx, py - 7 + dy, "B", 9, s, COPPER_D)
        else:
            font.draw(cv, px - tw // 2, py - 7, "B", 9, s, CREAM)
    return pts


# ---- small illustrations (drawn with canvas primitives) --------------
def ill_summit(cv, x, y, w, h):
    cv.fill_rect(x, y, w, h, (233, 222, 198))
    cv.fill_rect(x, y + h - 12, w, 12, (122, 84, 52))
    cv.fill_rect(x + 8, y + h - 20, w - 16, 8, (150, 104, 62))
    cols = [(27, 46, 74), (178, 84, 42), (36, 96, 104), (176, 124, 22),
            (46, 110, 70), (164, 44, 34)]
    for i, c in enumerate(cols):
        fx = x + 10 + i * 40
        cv.fill_rect(fx, y + 4, 24, 11, c)
        cv.vline(fx + 12, y + 15, 7, (90, 70, 45), 1)
    cv.fill_rect(x + w - 62, y + 3, 56, 17, CREAM)
    cv.rect(x + w - 62, y + 3, 56, 17, RED, 1)
    FONT_G[0].draw(cv, x + w - 57, y + 5, "B", 9, "DAY 2", RED)
    cv.line(x + w - 60, y + 5, x + w - 8, y + 18, RED, 2)
    cv.line(x + w - 8, y + 5, x + w - 60, y + 18, RED, 2)


def ill_oil(cv, x, y, w, h):
    cv.fill_rect(x, y, w, h, (38, 60, 92))
    cv.fill_rect(x + 18, y + h - 8, 70, 5, (20, 32, 52))
    cv.line(x + 30, y + h - 8, x + 52, y + 10, (20, 32, 52), 3)
    cv.line(x + 52, y + 10, x + 96, y + 16, (20, 32, 52), 3)
    cv.fill_circle(x + 96, y + 16, 4, (20, 32, 52))
    cv.line(x + 96, y + 16, x + 96, y + h - 8, (20, 32, 52), 2)
    cv.fill_rect(x + 108, y + h - 18, 10, 18, (20, 32, 52))
    pts = [(x + 130, y + h - 10), (x + 165, y + h - 18), (x + 195, y + h - 14),
           (x + 230, y + h - 24), (x + 265, y + h - 32), (x + 300, y + h - 38)]
    for i in range(len(pts) - 1):
        cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], GOLD, 3)
    cv.fill_poly([(pts[-1][0], pts[-1][1]), (pts[-1][0] + 13, pts[-1][1] - 1),
                  (pts[-1][0] + 2, pts[-1][1] + 11)], GOLD)
    cv.fill_circle(x + 150, y + 12, 6, (230, 150, 60))
    cv.fill_circle(x + 150, y + 14, 3, (230, 90, 40))


def ill_tariff(cv, x, y, w, h):
    cv.fill_rect(x, y, w, h, (233, 222, 198))
    cols = [COPPER, INK, TEAL, OCHRE]
    for i, c in enumerate(cols):
        cv.fill_rect(x + 12 + i * 46, y + h - 15, 40, 13, c)
        cv.rect(x + 12 + i * 46, y + h - 15, 40, 13, (90, 70, 45), 1)
    for i, c in enumerate([TEAL, COPPER, INK]):
        cv.fill_rect(x + 30 + i * 46, y + h - 30, 40, 13, c)
        cv.rect(x + 30 + i * 46, y + h - 30, 40, 13, (90, 70, 45), 1)
    bars = [("20%", 16), ("35%", 26), ("25%", 20), ("15%", 12)]
    for i, (lab, bh) in enumerate(bars):
        bx = x + 216 + i * 26
        cv.fill_rect(bx, y + h - 4 - bh, 18, bh, COPPER_D if i % 2 else COPPER)
        FONT_G[0].draw(cv, bx - 1, y + h - 4 - bh - 10, "B", 8, lab, COPPER_D)


def ill_mini(cv, kind, x, y, w, h):
    cv.fill_rect(x, y, w, h, (233, 222, 198))
    if kind == "gaza":
        for i, bh in enumerate([7, 11, 5, 9]):
            cv.fill_rect(x + 10 + i * 26, y + h - 2 - bh, 20, bh, (120, 104, 82))
        cv.fill_poly([(x + 10, y + h - 9), (x + 30, y + h - 9),
                      (x + 20, y + h - 14)], (90, 76, 58))
        cv.fill_circle(x + w - 20, y + 5, 3, (230, 150, 60))
    elif kind == "ecb":
        for i in range(4):
            cv.fill_rect(x + 14 + i * 22, y + 3, 12, h - 6, INK)
        cv.fill_rect(x + 8, y + 1, w - 16, 2, INK)
        cv.fill_rect(x + 8, y + h - 3, w - 16, 2, INK)
        FONT_G[0].draw(cv, x + w - 26, y + 3, "B", 8, "E", INK)
    elif kind == "migration":
        pts = [(x + 8, y + 3), (x + 40, y + 5), (x + 70, y + 9),
               (x + w - 10, y + h - 3)]
        for i in range(len(pts) - 1):
            cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], COPPER, 2)
        cv.fill_poly([(pts[-1][0], pts[-1][1]), (pts[-1][0] - 10, pts[-1][1] - 1),
                      (pts[-1][0] - 1, pts[-1][1] - 9)], COPPER)
    elif kind == "veterans":
        cv.fill_rect(x + w // 2 - 34, y + 2, 68, h - 4, CREAM)
        cv.rect(x + w // 2 - 34, y + 2, 68, h - 4, INK, 1)
        cv.line(x + w // 2 - 34, y + 2, x + w // 2, y + h // 2 + 1, INK, 1)
        cv.line(x + w // 2 + 34, y + 2, x + w // 2, y + h // 2 + 1, INK, 1)
        cv.fill_rect(x + w // 2 - 22, y + h - 6, 44, 2, COPPER_D)
    elif kind == "markets":
        bars = [5, 8, 6, 11, 9, 13]
        for i, bh in enumerate(bars):
            cv.fill_rect(x + 10 + i * 16, y + h - 2 - bh, 11, bh,
                         GREEN if i % 2 == 0 else TEAL)
    elif kind == "tokyo":
        cv.fill_rect(x + w // 2 - 2, y + 2, 4, h - 7, COPPER)
        cv.fill_circle(x + w // 2, y + h - 4, 3, COPPER_D)
        cv.fill_rect(x + 12, y + 3, 26, 2, INK)
        cv.fill_rect(x + 12, y + 7, 18, 2, INK)
        cv.fill_rect(x + 12, y + 11, 11, 2, INK)
    elif kind == "kyiv":
        cv.line(x + 10, y + h - 3, x + w - 18, y + 3, INK, 2)
        cv.fill_poly([(x + w - 18, y + 3), (x + w - 28, y + 3),
                      (x + w - 18, y + 11)], INK)
        cv.fill_circle(x + 20, y + 4, 3, (230, 150, 60))
        cv.fill_circle(x + 30, y + 8, 2, (230, 90, 40))
    elif kind == "blackfriday":
        cv.fill_rect(x + w // 2 - 15, y + 4, 30, h - 6, COPPER)
        cv.rect(x + w // 2 - 15, y + 4, 30, h - 6, COPPER_D, 1)
        cv.line(x + w // 2 - 8, y + 4, x + w // 2 - 8, y + 1, INK, 1)
        cv.line(x + w // 2 + 8, y + 4, x + w // 2 + 8, y + 1, INK, 1)
        cv.line(x + w // 2 - 8, y + 1, x + w // 2 + 8, y + 1, INK, 1)
        FONT_G[0].draw(cv, x + w // 2 - 3, y + 4, "B", 9, "$", CREAM)
    elif kind == "gold":
        for i in range(3):
            cv.fill_rect(x + 12 + i * 30, y + h - 4 - i * 3, 26, 3, OCHRE)
            cv.rect(x + 12 + i * 30, y + h - 4 - i * 3, 26, 3, (120, 84, 20), 1)
        cv.fill_circle(x + w - 22, y + 6, 5, GOLD)
        cv.circle(x + w - 22, y + 6, 5, (120, 84, 20), 1)
    elif kind == "mayon":
        cv.fill_poly([(x + 8, y + h - 2), (x + w // 2, y + 1),
                      (x + w - 8, y + h - 2)], (150, 110, 80))
        cv.fill_poly([(x + w // 2 - 6, y + 6), (x + w // 2, y + 1),
                      (x + w // 2 + 6, y + 6)], (230, 150, 60))
        cv.fill_circle(x + w // 2, y + 2, 2, (230, 90, 40))
        cv.fill_rect(x + 8, y + h - 2, w - 16, 2, GREEN)


FONT_G = [None]


# ---- content: every figure from the v2 research file -------------------
SUBDECK = [
    "EU summit ends early with no deal — day two cancelled",
    "Brent $96.61, first weekly gain in a month",
    "Trading partners hit back at Trump's new tariffs",
]

STATS = [
    ("$96.61", "BRENT CRUDE", "FRI 0450 GMT · +4c; THU SETTLE $96.57"),
    ("77,000", "UK NET MIGRATION", "YEAR TO JUNE 2026 · LOWEST SINCE 1997"),
    ("100,000", "UK VETERANS", "CONTACTED · FIRST SINCE COLD WAR"),
    ("2.9%", "TOKYO CORE CPI", "NOV · HIGHEST SINCE JULY 2025"),
    ("57,747", "NIKKEI 225", "FRI CLOSE · +0.43%"),
    ("€45bn", "UKRAINE LOAN", "BACKED BY 24 · NOT APPROVED"),
]

TIMELINE = [
    ("22:00 UTC 26 NOV", "Brent settles $96.57 (+$1.96), strongest close since 6 Nov."),
    ("~23:00 UTC 26 NOV", "EU leaders end the summit early after 12 hours; no deal; day two off."),
    ("23:30 UTC 26 NOV", "Tokyo core CPI 2.9% for Nov, highest since July 2025."),
    ("00:06 UTC 27 NOV", "Europe's Thu close: STOXX 600 637.50 (+1.83%), DAX 25,231.42 (+2.14%)."),
    ("00:17 UTC 27 NOV", "Israeli drone strike kills 3 Palestinians in Gaza City."),
    ("01:40 UTC 27 NOV", "Brent $96.19 in Friday trading, near the month's high."),
    ("04:50 UTC 27 NOV", "Brent $96.61; WTI $85.78 (+2.5% vs Wed close)."),
    ("08:12 UTC 27 NOV", "STOXX 600 +0.9% to 642.65 in Friday trading; tech +2.3%."),
]

LEADS = [
    ("BRUSSELS · EU SUMMIT", "CONFIRMED", "summit",
     "EU summit ends early with no deal",
     "Special European Council, Thu 26 Nov: after a 12-hour session leaders "
     "broke off late Thursday with NO deal on the €1.582tn 2028–2034 budget "
     "or the €45bn Ukraine loan for 2027; the planned second day of talks "
     "on Friday was CANCELLED. 24 states backed the loan; Bulgaria backs "
     "only the non-military part. Meloni: \"We're light-years away.\" "
     "Next try: 17–18 Dec.",
     "Sources: Euronews, Reuters"),
    ("GULF · OIL", "REPORTED", "oil",
     "Brent $96.61, first weekly gain in a month",
     "Brent $96.61 a barrel by 0450 GMT Fri (+4c), after Thursday's "
     "$96.57 settle, strongest since 6 Nov; up ~4.5% on the week — first "
     "weekly gain in four weeks. Drivers: Houthi strikes on Saudi energy "
     "sites and an IRGC claim of 2 tankers hit by mines near Khasab port "
     "(CLAIM, NOT CONFIRMED). OPEC+ meets Sun 29 Nov.",
     "Sources: Reuters, TradingView"),
    ("WASHINGTON · TARIFFS", "CONFIRMED", "tariff",
     "Trading partners hit back at Trump's new tariffs",
     "China, Japan, the EU, Singapore and others protested tariff hikes "
     "Thu 26 Nov, rejecting the \"excess capacity\" case. Greer announced "
     "duties on 14 economies: China 20% (could double to "
     "40%), Vietnam up to 35%, India 25%, Singapore up to 20%, Thailand "
     "18%, EU, Japan, South Korea and Taiwan up to 15%.",
     "Sources: AP, tbsnews"),
]

GRID = [
    ("GAZA · WAR", "REPORTED", "gaza",
     "Strikes kill 7; Katz warns of 1M displacement",
     "Israeli strikes killed 7 including the deputy minister of "
     "education; a drone strike killed 3. Katz warned of an operation "
     "that may displace 1,000,000 Palestinians.",
     "Wire summaries, 27 Nov"),
    ("BRUSSELS · ECB", "CONFIRMED", "ecb",
     "De Cos chosen as next ECB president",
     "Spain's Pablo Hernández de Cos will succeed Christine Lagarde as "
     "ECB president (she steps down 7 Feb 2027). He beat Dutch rival "
     "Klaas Knot, who withdrew Thu.",
     "Sources: WSJ, Reuters, Le Monde"),
    ("LONDON · MIGRATION", "CONFIRMED", "migration",
     "UK net migration 77,000, lowest since 1997",
     "ONS, Thu 26 Nov: net migration 77,000 in the year to June 2026, "
     "down from 204,000 — lowest since 1997 excluding Covid, down ~92% "
     "from the 944,000 peak in 2023.",
     "Sources: Reuters, The Times, ONS"),
    ("LONDON · DEFENCE", "CONFIRMED", "veterans",
     "UK contacts 100,000 veterans in readiness check",
     "The MoD wrote to ~100,000 former service members asking them to "
     "update contact details and skills — the first such approach since "
     "the Cold War.",
     "Sources: The Times, DefenseNews"),
    ("MARKETS", "CONFIRMED", "markets",
     "Europe extends rebound; Asia's second day",
     "Fri: STOXX 600 +0.9% to 642.65 by 0812 GMT (tech +2.3%); DAX "
     "+0.8%, FTSE 100 +0.7%. Thu close: STOXX 600 637.50 (+1.83%), DAX "
     "25,231.42 (+2.14%).",
     "Sources: Reuters, WSJ, Morningstar"),
    ("TOKYO · ECONOMY", "CONFIRMED", "tokyo",
     "Tokyo core CPI 2.9%, highest since July 2025",
     "Tokyo prices ex fresh food rose 2.9% y/y in November (released "
     "08:30 JST Fri), up from 2.6% in October, below the 3.0% expected; "
     "core-core +2.5%; headline +2.8%.",
     "Ministry of Internal Affairs"),
    ("KYIV · WAR", "REPORTED", "kyiv",
     "Ukraine's deep strikes and Russia's answer",
     "Ukraine's Neptune missiles hit a Russian Su-34 base in the "
     "Volgograd region; Kyiv says it damaged five warplanes at "
     "Savasleyka air base (claim NOT verified).",
     "Sources: Al Jazeera, General Staff"),
    ("NEW YORK · MARKETS", "CONFIRMED", "blackfriday",
     "Black Friday as Wall Street reopens",
     "US markets reopen Fri for a shortened session (14:30–18:00 GMT); "
     "S&P futures +1.7%, Nasdaq 100 futures +2.9%. Shoppers are buying "
     "everyday essentials as well as gifts.",
     "Sources: Reuters"),
    ("GOLD · MARKETS", "CONFIRMED", "gold",
     "Gold steadies near $3,561 after plunge",
     "Gold ~$3,561 Fri morning, steadying after Wed's crash below "
     "$3,500 (intraday low $3,426.53, a ~14-month low); miners rallied "
     "as gold rebounded from a one-year low.",
     "Sources: FXStreet, Reuters"),
    ("MANILA · VOLCANO", "CONFIRMED", "mayon",
     "Mayon stays at Alert Level 3; 1,400+ in shelters",
     "Mayon (Albay) stays at Alert Level 3. 1,400+ residents evacuated "
     "on 1–2 Nov remain in shelters; NO new eruption on 27 Nov.",
     "Sources: NDRRMC, 27 Nov"),
]

ALSO_IN = [
    ("Washington", "Trump calls on Putin to end \"military aggression\" in Europe; US approves a fresh $621.9m military aid package for Ukraine."),
    ("Brussels", "Parliament already rejected Costa's budget size (0.97% of EU GNI); France and Germany seek a year-end deal."),
    ("Moscow", "Ukrainian intelligence: Kim Jong Un suspends military aid for the Kremlin. Putin pushes broad AI use in Russia."),
    ("Kyiv", "Latvia's Rinkēvičs: a pivotal change in the war could occur in 2027 if Ukraine endures through the winter."),
    ("Gaza", "Kushner urges Israel to abandon a \"permanent war mindset\"; calls Russia's war Europe's \"indirect war\"."),
    ("Gulf", "IRGC claim: two oil tankers caught fire after hitting mines near Oman's Khasab port (unverified)."),
    ("Kuwait", "Four injured in an Iranian attack targeting a critical site; two Italians killed in Kuwait as Iran ramps up attacks."),
    ("Paris", "France seeks greater independence in critical minerals; students prepare nationwide protests this weekend."),
    ("Berlin", "Audi reports a significant profit decline amid a weak China market."),
    ("Warsaw", "Poland to enforce an eastern-region flight ban by end of January; Poland adds two more F-35s (fleet now 12)."),
    ("Brasília", "Bradesco chairman Trabuco is set to become Brazil's finance minister."),
    ("Wellington", "Final New Zealand election results: the governing coalition misses a majority by one seat."),
    ("Yerevan", "Armenia plans a full exit of Russian military personnel from the border over coming years, the PM stated."),
    ("Vilnius", "Lithuania detained five people on suspicion of working with Russian state broadcaster VGTRK."),
    ("Geneva", "UN trade agency unanimously passes a measure to boost Palestinian financial recovery and aid."),
    ("Damascus", "US congratulates Syria on Captagon confiscations and the capture of Iranian arms."),
    ("Conakry", "Guinea urges Conakry residents to clean up rubbish before the end of December."),
    ("Khartoum", "Sudan dismisses Addis Ababa's initiative to resolve its war."),
    ("Nairobi", "A Kenyan court stops construction of a US-backed Ebola isolation facility; DR Congo Ebola cases pass 12,000."),
    ("Singapore", "Singapore and French group CMA CGM explore a cleaner-fuel trial to test emissions savings."),
    ("Hong Kong", "Hong Kong marks the first anniversary of the devastating high-rise fire."),
    ("London", "UK to get \"Swiss-like\" consultative rights under recent EU deals; UK to offer over £9m for a wind-farm project in Ukraine."),
    ("Jakarta", "At least 13 dead after an unauthorised gold mine flooded in Indonesia."),
]

DATE_CHECK = (
    "Cut-off ~09:00 UTC, Friday 27 November 2026. FULL-DAY (so far): the EU "
    "summit ending early with no deal and day two cancelled, Brent at $96.61 "
    "for its first weekly gain in a month, trading partners hitting back at "
    "Trump's new tariffs, de Cos chosen as the next ECB president, UK net "
    "migration at 77,000 and 100,000 veterans contacted, Europe's rebound "
    "extending, and the overnight Gaza strikes. LEFT OUT (covered in the "
    "26 Nov editions): the Bank of Korea's hike to 3.25%, the nor'easter "
    "knocking out power for 250,000+ and moving the Macy's parade to "
    "Saturday, the Kyiv strike toll of 7, gold near $3,580, the Egypt tanker "
    "fire (31 killed), the Netanyahu charges, Japan services PPI +4.2%, "
    "Australia CPI 3.8%, and Kim's tactical nuclear order. LEFT OUT "
    "(reported 25 Nov, not carried): Ukraine's Savasleyka air-base claim "
    "(five jets damaged — unverified), the Shenzhou-24 docking, the "
    "Cartagena hostage rescue, Dell's $132.3bn backlog, US Q3 GDP 4.3% and "
    "Oct core PCE 3.3%. NOT 27 NOV NEWS: the ICJ's Rohingya genocide ruling "
    "was 19 Nov (Myanmar found responsible, 9–6); Friday's coverage is "
    "follow-up on what happens next. STILL TO COME (after press time): US "
    "markets reopening Friday (shortened session, 14:30–18:00 GMT), the "
    "Macy's parade (Sat 28 Nov), the OPEC+ meeting (Sun 29 Nov), the EU's "
    "next summit (17–18 Dec), the ECB's final approval (December), "
    "Eurozone CPI and China PMI, and the USTR tariff comments (due "
    "5 Jan 2027)."
)

SOURCES_LINE = ("Sources: Reuters, AP, WSJ, Le Monde, The Times, ONS, Euronews, "
                "Al Jazeera, RTTNews, TradingView, Morningstar. "
                "Cut-off ~09:00 UTC, Friday 27 November 2026.")


# ---- page build --------------------------------------------------------
MX = 14
RX = 1010
PW = RX - MX


def section_head(cv, font, x, y, w, text):
    font.draw(cv, x, y, "B", 11, text, INK)
    tw = font.width("B", 11, text)
    cv.fill_rect(x + tw + 8, y + 5, w - tw - 8, 2, COPPER)


def build():
    font = Font()
    FONT_G[0] = font
    cv = Canvas(W, H, PAPER)
    # top strip
    cv.fill_rect(0, 0, W, 20, INK)
    font.draw(cv, MX, 5, "B", 9, "THE WORLD IN ONE DAY — FULL-DAY EDITION", CREAM)
    rt = "36 STORIES · 7 REGIONS · FRIDAY 27 NOVEMBER 2026"
    font.draw(cv, RX - font.width("B", 9, rt), 5, "B", 9, rt, GOLD)
    # masthead
    cv.fill_rect(0, 20, W, 48, INK)
    font.draw(cv, MX, 28, "B", 40, "Friday 27 November 2026", CREAM)
    mt = "FULL-DAY EDITION · CUT-OFF ~09:00 UTC"
    font.draw(cv, RX - font.width("B", 11, mt), 31, "B", 11, mt, GOLD)
    font.draw(cv, RX - font.width("R", 9, "The day so far — US markets and the evening still to come"),
              48, "R", 9, "The day so far — US markets and the evening still to come", (200, 210, 225))
    cv.fill_rect(0, 68, W, 3, COPPER)
    # sub-deck: 3 top headlines
    for i, s in enumerate(SUBDECK):
        y = 73 + i * 11
        cv.fill_rect(MX, y + 2, 7, 7, COPPER if i != 1 else OCHRE)
        font.draw(cv, MX + 13, y, "B", 11, s, INK)
    # stats strip
    cv.fill_rect(MX, 104, PW, 38, PAPER2)
    cv.rect(MX, 104, PW, 38, LINE, 1)
    cw = PW // 6
    for i, (num, lab, sub) in enumerate(STATS):
        x = MX + i * cw
        if i:
            cv.vline(x, 109, 30, LINE, 1)
        font.draw(cv, x + 10, 107, "B", 20, num, OCHRE if i % 2 == 0 else COPPER)
        font.draw(cv, x + 10, 128, "B", 8, lab, INK)
        font.draw(cv, x + 10, 137, "R", 8, sub, MUTED)
    # UTC timeline: 4 cols x 2 rows
    section_head(cv, font, MX, 146, PW, "THE DAY IN UTC — OVERNIGHT TO 08:12 UTC")
    tcw = PW // 4
    for i, (t, txt) in enumerate(TIMELINE):
        col, row = i % 4, i // 4
        x = MX + col * tcw
        y = 160 + row * 30
        font.draw(cv, x, y, "B", 10, t, COPPER)
        lines = wrap(font, 9, txt, tcw - 10)
        draw_lines(cv, font, x, y + 10, 9, lines[:2], DARK, 10)
    # leads
    section_head(cv, font, MX, 222, PW, "TOP STORIES")
    lw = (PW - 24) // 3
    illf = {"summit": ill_summit, "oil": ill_oil, "tariff": ill_tariff}
    for i, (kick, status, kind, head, body, src) in enumerate(LEADS):
        x = MX + i * (lw + 12)
        y = 234
        cv.fill_rect(x, y, lw, 184, PAPER2)
        cv.rect(x, y, lw, 184, LINE, 1)
        illf[kind](cv, x + 1, y + 1, lw - 2, 46)
        ky = y + 51
        font.draw(cv, x + 8, ky, "B", 9, kick, COPPER)
        sw = font.width("B", 8, status)
        cv.fill_rect(x + lw - sw - 14, ky - 1, sw + 8, 11,
                     GREEN if status == "CONFIRMED" else RED)
        font.draw(cv, x + lw - sw - 10, ky, "B", 8, status, CREAM)
        hy = ky + 12
        hlines = wrap(font, 16, head, lw - 16)
        draw_lines(cv, font, x + 8, hy, 16, hlines[:2], INK, 17, "B")
        by = hy + len(hlines[:2]) * 17 + 3
        blines = wrap(font, 10, body, lw - 16)
        broom = (y + 184 - 14 - by) // 11
        draw_lines(cv, font, x + 8, by, 10, blines[:max(1, broom)], DARK, 11)
        font.draw(cv, x + 8, y + 184 - 11, "R", 8, src, MUTED)
    # grid of 10 cards
    section_head(cv, font, MX, 421, PW, "MORE TOP STORIES")
    gw = (PW - 40) // 5
    for i, (kick, status, kind, head, body, src) in enumerate(GRID):
        col, row = i % 5, i // 5
        x = MX + col * (gw + 10)
        y = 436 + row * 99
        cv.fill_rect(x, y, gw, 99, PAPER2)
        cv.rect(x, y, gw, 99, LINE, 1)
        ill_mini(cv, kind, x + 1, y + 1, gw - 2, 16)
        ky = y + 19
        font.draw(cv, x + 6, ky, "B", 8, kick, COPPER)
        sw = font.width("B", 8, status)
        cv.fill_rect(x + gw - sw - 10, ky - 1, sw + 6, 10,
                     GREEN if status == "CONFIRMED" else RED)
        font.draw(cv, x + gw - sw - 7, ky, "B", 8, status, CREAM)
        hlines = wrap(font, 11, head, gw - 12)
        draw_lines(cv, font, x + 6, ky + 10, 11, hlines[:2], COPPER_D, 11, "B")
        by = ky + 10 + len(hlines[:2]) * 11 + 2
        blines = wrap(font, 9, body, gw - 12)
        room = (y + 99 - 4 - by) // 10
        draw_lines(cv, font, x + 6, by, 9, blines[:max(1, room)], DARK, 10)
    # also-in + map
    section_head(cv, font, MX, 637, 616, "ALSO IN — 23 MORE STORIES")
    section_head(cv, font, 650, 637, 360, "WHERE IT HAPPENED")
    acw = 302
    for i, (place, txt) in enumerate(ALSO_IN):
        col, row = i // 12, i % 12
        x = MX + col * (acw + 12)
        y = 653 + row * 18
        num = "%d." % (i + 14)
        font.draw(cv, x, y, "B", 9, num, COPPER)
        font.draw(cv, x + 20, y, "B", 8, place + " —", INK)
        pw2 = font.width("B", 8, place + " — ")
        lines = wrap(font, 8, txt, acw - 20 - pw2)
        draw_lines(cv, font, x + 20 + pw2, y, 8, lines[:1], DARK, 10)
        draw_lines(cv, font, x + 20, y + 10, 8, lines[1:2], DARK, 10)
    draw_map(cv, font, 650, 653, 360, 170)
    font.draw(cv, 650, 827, "B", 9, "PINS — NUMBERED ON THE MAP", INK)
    for i, (_n, name, _la, _lo) in enumerate(PINS):
        col, row = i % 3, i // 3
        x = 650 + col * 122
        y = 839 + row * 10
        font.draw(cv, x, y, "B", 8, "%d." % (i + 1), COPPER)
        font.draw(cv, x + 16, y, "R", 8, name, DARK)
    # date check
    cv.fill_rect(MX, 893, PW, 88, INK)
    font.draw(cv, MX + 10, 898, "B", 11,
              "DATE CHECK — WHAT THIS PAGE IS, AND IS NOT", GOLD)
    dlines = wrap(font, 9, DATE_CHECK, PW - 20)
    draw_lines(cv, font, MX + 10, 914, 9, dlines, CREAM, 11)
    # sources + footer
    font.draw(cv, MX, 985, "R", 8, SOURCES_LINE, MUTED)
    cv.fill_rect(0, 999, W, 25, INK)
    ft = "FRIDAY 27 NOVEMBER 2026 · ONE PAGE · CUT-OFF ~09:00 UTC"
    font.draw(cv, MX, 1007, "B", 9, "THE WORLD IN ONE DAY", GOLD)
    font.draw(cv, RX - font.width("R", 9, ft), 1007, "R", 9, ft, CREAM)
    return cv


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    cv = build()
    data = encode_png(bytes(cv.px), W, H)
    with open(os.path.join(outdir, "entry.png"), "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (os.path.join(outdir, "entry.png"), len(data)))


if __name__ == "__main__":
    main()
