#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A prim, haloed cat sits beside a spilled flour bag.  A trail of huge
white pawprints leads straight from the flour to the cat's flour-dusted
paws.  Pure-stdlib rasterizer: shapes are drawn at 2x supersampling and
box-downsampled to a 1024x1024 PNG (zlib + struct, no dependencies).
Deterministic: no randomness, no time, no network.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def _put(x, y, rgb):
    i = (y * SW + x) * 3
    buf[i], buf[i + 1], buf[i + 2] = rgb


def _bbox(x0, y0, x1, y1):
    return (max(0, int(math.floor(x0 * SS))), max(0, int(math.floor(y0 * SS))),
            min(SW - 1, int(math.ceil(x1 * SS))), min(SH - 1, int(math.ceil(y1 * SS))))


def rect(x0, y0, x1, y1, rgb):
    ax, ay, bx, by = _bbox(x0, y0, x1, y1)
    row = bytes(rgb) * (bx - ax + 1)
    for y in range(ay, by + 1):
        i = (y * SW + ax) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, rgb, rot=0.0):
    r = max(rx, ry)
    ax, ay, bx, by = _bbox(cx - r, cy - r, cx + r, cy + r)
    c, s = math.cos(rot), math.sin(rot)
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS - cy
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS - cx
            u = (px * c + py * s) / rx
            v = (-px * s + py * c) / ry
            if u * u + v * v <= 1.0:
                _put(x, y, rgb)


def circle(cx, cy, r, rgb):
    ellipse(cx, cy, r, r, rgb)


def ring(cx, cy, rx, ry, thick, rgb):
    """Ellipse outline (halo)."""
    ax, ay, bx, by = _bbox(cx - rx - thick, cy - ry - thick,
                           cx + rx + thick, cy + ry + thick)
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS - cy
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS - cx
            # true distance to the ellipse curve (approx. via polar radius)
            r_pt = math.hypot(px, py)
            if r_pt == 0:
                continue
            cos_t, sin_t = px / r_pt, py / r_pt
            r_curve = rx * ry / math.hypot(ry * cos_t, rx * sin_t)
            if abs(r_pt - r_curve) <= thick / 2:
                _put(x, y, rgb)


def polygon(pts, rgb):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax, ay, bx, by = _bbox(min(xs), min(ys), max(xs), max(ys))
    n = len(pts)
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS
            inside = False
            j = n - 1
            for i in range(n):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                _put(x, y, rgb)


def line(x0, y0, x1, y1, thick, rgb):
    """Capsule (thick segment with round caps)."""
    pad = thick / 2 + 1
    ax, ay, bx, by = _bbox(min(x0, x1) - pad, min(y0, y1) - pad,
                           max(x0, x1) + pad, max(y0, y1) + pad)
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy or 1.0
    r2 = (thick / 2) ** 2
    for y in range(ay, by + 1):
        py = (y + 0.5) / SS
        for x in range(ax, bx + 1):
            px = (x + 0.5) / SS
            t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
            ex, ey = px - (x0 + t * dx), py - (y0 + t * dy)
            if ex * ex + ey * ey <= r2:
                _put(x, y, rgb)


def polyline(pts, thick, rgb):
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], thick, rgb)


# ---------------- palette ----------------
WALL   = (246, 231, 199)
WALL2  = (238, 216, 176)
FLOOR  = (70, 92, 102)      # dark slate so white flour pops
FLOOR2 = (60, 80, 90)
RUG    = (172, 74, 62)
RUG2   = (146, 58, 50)
ORANGE = (238, 140, 52)
ORANGE_D = (203, 105, 34)
CREAM  = (255, 240, 214)
PINK   = (244, 150, 150)
DARK   = (44, 36, 34)
WHITE  = (255, 255, 255)
FLOUR  = (252, 250, 244)
FLOUR_SH = (214, 208, 194)
BAG    = (196, 154, 92)
BAG_D  = (164, 122, 66)
GOLD   = (250, 196, 60)
GOLD_D = (226, 164, 32)


def pawprint(cx, cy, size, rot):
    """One huge flour pawprint: main pad + four toes, faint grey rim."""
    c, s = math.cos(rot), math.sin(rot)

    def place(dx, dy, rx, ry, rgb, grow=0.0):
        ellipse(cx + dx * c - dy * s, cy + dx * s + dy * c,
                rx + grow, ry + grow, rgb, rot)

    parts = [(0, 20, 37, 27), (-47, -12, 13, 17), (-17, -30, 14, 19),
             (17, -30, 14, 19), (47, -12, 13, 17)]
    for dx, dy, rx, ry in parts:      # rim
        place(dx * size, dy * size, rx * size, ry * size, FLOUR_SH, 3.5)
    for dx, dy, rx, ry in parts:      # flour
        place(dx * size, dy * size, rx * size, ry * size, FLOUR)


def draw():
    # ---- room: wall + floor ----
    for y in range(SH):
        t = y / SH
        if t < 0.62:
            rgb = tuple(int(WALL[i] + (WALL2[i] - WALL[i]) * t / 0.62) for i in range(3))
        else:
            rgb = FLOOR if (int(y / SS) // 64) % 2 == 0 else FLOOR2
        i = y * SW * 3
        buf[i:i + SW * 3] = bytes(rgb) * SW
    rect(0, 628, 1024, 644, (120, 92, 64))            # skirting board
    for x in range(0, 1024, 128):                     # floor plank seams
        line(x, 644, x - 90, 1024, 4, FLOOR2)
    # window light patch on wall (quiet background interest)
    rect(96, 84, 356, 372, (252, 242, 214))
    rect(96, 84, 356, 100, (150, 116, 76))
    rect(96, 356, 356, 372, (150, 116, 76))
    rect(96, 84, 112, 372, (150, 116, 76))
    rect(340, 84, 356, 372, (150, 116, 76))
    rect(218, 84, 234, 372, (150, 116, 76))
    rect(96, 220, 356, 236, (150, 116, 76))
    circle(292, 152, 34, (252, 214, 110))             # sun

    # rug under the cat
    ellipse(716, 884, 300, 108, RUG2)
    ellipse(716, 876, 292, 100, RUG)
    ring(716, 876, 238, 76, 7, (222, 160, 110))

    # ---- spilled flour bag (left, tipped over) ----
    ellipse(238, 884, 215, 62, (52, 70, 78))          # contact shadow
    # flour pile spilling out
    ellipse(330, 856, 190, 66, FLOUR_SH)
    ellipse(322, 846, 182, 60, FLOUR)
    ellipse(210, 866, 120, 44, FLOUR)
    ellipse(440, 872, 96, 36, FLOUR)
    circle(392, 812, 30, FLOUR)
    circle(300, 824, 36, FLOUR)
    # bag body, leaning right, mouth open toward the pile
    polygon([(96, 872), (128, 560), (300, 520), (392, 700), (356, 872)], BAG)
    polygon([(128, 560), (300, 520), (330, 600), (150, 644)], BAG_D)   # folded top
    polygon([(96, 872), (356, 872), (340, 806), (112, 806)], BAG_D)    # base band
    for cx, cy, r in [(368, 712, 34), (392, 756, 40), (414, 800, 46), (428, 838, 52)]:
        circle(cx, cy, r, FLOUR)                      # cascading spill
    ellipse(348, 642, 54, 80, BAG_D, rot=0.5)         # open mouth rim
    ellipse(354, 644, 40, 65, FLOUR, rot=0.5)         # flour inside mouth
    ellipse(364, 668, 26, 42, WHITE, rot=0.5)
    # wheat emblem on the bag
    circle(222, 716, 58, CREAM)
    line(222, 762, 222, 676, 7, BAG_D)
    for k in range(4):
        yy = 690 + k * 18
        line(222, yy + 16, 196, yy, 8, BAG_D)
        line(222, yy + 16, 248, yy, 8, BAG_D)
    # flour dust puffs drifting from the spill
    for cx, cy, r in [(470, 760, 16), (512, 712, 11), (438, 706, 9), (548, 764, 8)]:
        circle(cx, cy, r, FLOUR)

    # ---- THE CLUE: huge pawprint trail across the open foreground,
    #      toes pointing along the walk from the flour pile to the cat ----
    pawprint(452, 914, 1.05, -0.28)
    pawprint(566, 952, 1.10, 0.22)
    pawprint(650, 940, 0.95, -0.18)

    # ---- the cat: prim, upright, angelic (right) ----
    # tail curled neatly around the side, tip dusted white
    polyline([(852, 856), (918, 830), (936, 764), (906, 712)], 46, ORANGE)
    polyline([(906, 712), (884, 684)], 44, ORANGE_D)
    circle(878, 676, 24, FLOUR)                       # flour on tail tip
    # haunches + body
    ellipse(640, 828, 84, 96, ORANGE)
    ellipse(818, 828, 84, 96, ORANGE)
    ellipse(728, 724, 142, 188, ORANGE)
    ellipse(728, 766, 92, 138, CREAM)                 # chest/belly
    for yy in (612, 656, 700):                        # tabby stripes on sides
        line(606, yy, 648, yy + 14, 13, ORANGE_D)
        line(850, yy, 808, yy + 14, 13, ORANGE_D)
    # front legs, perfectly parallel, ending in FLOUR-WHITE paws
    rect(668, 756, 702, 892, ORANGE)
    rect(754, 756, 788, 892, ORANGE)
    ellipse(685, 760, 17, 22, ORANGE)
    ellipse(771, 760, 17, 22, ORANGE)
    ellipse(685, 892, 40, 30, FLOUR)                  # left paw: white!
    ellipse(771, 892, 40, 30, FLOUR)                  # right paw: white!
    for px in (685, 771):                             # toe separations
        line(px - 14, 874, px - 14, 900, 5, FLOUR_SH)
        line(px + 14, 874, px + 14, 900, 5, FLOUR_SH)
    ellipse(685, 852, 26, 20, FLOUR)                  # flour creeping up legs
    ellipse(771, 858, 22, 16, FLOUR)
    # head
    polygon([(626, 452), (612, 330), (706, 398)], ORANGE)   # left ear
    polygon([(830, 452), (844, 330), (750, 398)], ORANGE)   # right ear
    polygon([(640, 428), (634, 362), (688, 404)], PINK)
    polygon([(816, 428), (822, 362), (768, 404)], PINK)
    circle(728, 474, 126, ORANGE)
    ellipse(728, 532, 78, 58, CREAM)                  # muzzle
    for dx in (-46, 0, 46):                           # forehead stripes
        line(728 + dx, 356, 728 + dx, 396, 12, ORANGE_D)
    # wide innocent eyes, glancing up-left, away from the evidence
    for ex in (676, 780):
        ellipse(ex, 468, 30, 36, WHITE)
        circle(ex - 11, 454, 15, DARK)                # pupils up-left
        circle(ex - 16, 448, 5, WHITE)                # sparkle
    line(640, 416, 700, 406, 9, ORANGE_D)              # raised brows
    line(756, 406, 816, 416, 9, ORANGE_D)
    # tiny nose + small "who, me?" mouth
    polygon([(714, 516), (742, 516), (728, 532)], PINK)
    ring(728, 548, 13, 11, 6, DARK)
    # whiskers
    for sgn in (-1, 1):
        for k, dy in enumerate((-12, 4, 20)):
            line(728 + sgn * 52, 528 + dy, 728 + sgn * 148, 516 + dy * 2, 5, (120, 96, 80))
    # flour dusted on nose and cheek -- the final tell
    circle(742, 506, 13, FLOUR)
    circle(664, 540, 17, FLOUR)
    circle(646, 522, 10, FLOUR)
    # halo, floating serenely
    ring(728, 298, 88, 30, 11, GOLD_D)
    ring(728, 294, 88, 30, 8, GOLD)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i0 = ((2 * y) * SW + 2 * x) * 3
            i1 = i0 + SW * 3
            o = (y * W + x) * 3
            for c in range(3):
                out[o + c] = (buf[i0 + c] + buf[i0 + 3 + c] +
                              buf[i1 + c] + buf[i1 + 3 + c] + 2) // 4
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample())
    print(f"wrote {path} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
