import math
import os
import random
import struct
import zlib

W, H = 1024, 1024
OUT_PATH = "/output/entry.png"
BUF = bytearray(W * H * 3)

P = {
    "wall_t": (251, 242, 224), "wall_b": (241, 226, 200),
    "sky_t": (156, 209, 236), "sky_b": (222, 241, 248),
    "cloud": (253, 251, 246), "cloud_s": (224, 235, 243),
    "win": (248, 241, 229), "win_s": (205, 186, 162),
    "pot": (204, 112, 76), "pot_d": (166, 86, 54),
    "leaf": (104, 158, 96), "leaf_l": (138, 188, 116),
    "grout": (220, 209, 192), "trim": (214, 188, 156),
    "wood_t": (212, 158, 104), "wood_b": (184, 126, 74),
    "wood_d": (148, 94, 50), "wood_l": (228, 182, 130),
    "cab": (182, 194, 174), "cab_d": (152, 164, 144),
    "mint": (132, 202, 176), "mint_l": (170, 228, 204),
    "mint_d": (92, 162, 138), "mint_o": (62, 110, 96),
    "metal": (118, 148, 142), "metal_d": (74, 98, 94),
    "visor": (40, 62, 66), "amber": (255, 188, 66),
    "amber_l": (255, 240, 186), "blush": (244, 138, 138),
    "apron": (250, 247, 239), "apron_s": (224, 217, 204),
    "coral": (218, 112, 92), "coral_d": (178, 82, 66),
    "crust": (198, 122, 52), "crust_d": (140, 72, 28),
    "crust_l": (232, 168, 86), "crumb": (246, 218, 152),
    "bag": (224, 192, 146), "bag_d": (186, 148, 102),
    "bag_in": (136, 102, 68), "ink": (104, 62, 42),
    "flour": (252, 250, 245), "flour_s": (228, 221, 208),
    "bowl": (232, 168, 88), "bowl_d": (190, 126, 56),
    "bowl_l": (248, 208, 136), "shd": (86, 56, 36),
}


def blend(x, y, c, a):
    if 0 <= x < W and 0 <= y < H and a > 0.004:
        i = (y * W + x) * 3
        if a >= 0.996:
            BUF[i], BUF[i + 1], BUF[i + 2] = c
        else:
            ia = int(a * 256)
            iv = 256 - ia
            BUF[i] = (BUF[i] * iv + c[0] * ia) >> 8
            BUF[i + 1] = (BUF[i + 1] * iv + c[1] * ia) >> 8
            BUF[i + 2] = (BUF[i + 2] * iv + c[2] * ia) >> 8


def span(y, x0, x1, c, a=1.0):
    if y < 0 or y >= H or a <= 0.004:
        return
    x0 = max(0, int(x0))
    x1 = min(W, int(x1))
    if x1 <= x0:
        return
    i0 = (y * W + x0) * 3
    if a >= 0.996:
        BUF[i0:(y * W + x1) * 3] = bytes(c) * (x1 - x0)
    else:
        ia, cr, cg, cb = int(a * 256), c[0], c[1], c[2]
        iv = 256 - ia
        for i in range(i0, (y * W + x1) * 3, 3):
            BUF[i] = (BUF[i] * iv + cr * ia) >> 8
            BUF[i + 1] = (BUF[i + 1] * iv + cg * ia) >> 8
            BUF[i + 2] = (BUF[i + 2] * iv + cb * ia) >> 8


def rect(x, y, w, h, c, a=1.0):
    for row in range(max(0, int(y)), min(H, int(y + h))):
        span(row, x, x + w, c, a)


def gradient(x, y, w, h, c0, c1, a=1.0):
    y0, y1 = max(0, int(y)), min(H, int(y + h))
    denom = max(1, h - 1)
    for row in range(y0, y1):
        t = (row - y) / denom
        c = (
            int(c0[0] + (c1[0] - c0[0]) * t),
            int(c0[1] + (c1[1] - c0[1]) * t),
            int(c0[2] + (c1[2] - c0[2]) * t),
        )
        span(row, x, x + w, c, a)


def rrect(x, y, w, h, r, c, a=1.0):
    r = min(r, w * 0.5, h * 0.5)
    for row in range(max(0, int(y)), min(H, int(y + h) + 1)):
        cy = row + 0.5
        if cy < y or cy > y + h:
            continue
        dy = (y + r - cy) if cy < y + r else (cy - (y + h - r) if cy > y + h - r else 0.0)
        dx = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy > 0 else 0.0
        lx, rx = x + dx, x + w - dx
        il, ir = int(math.ceil(lx)), int(math.floor(rx))
        if ir > il:
            span(row, il, ir, c, a)
        if il - lx > 0.01:
            blend(il - 1, row, c, a * (il - lx))
        if rx - ir > 0.01:
            blend(ir, row, c, a * (rx - ir))


def circle(cx, cy, r, c, a=1.0, soft=1.0):
    if r <= 0 or a <= 0.004:
        return
    if soft <= 1.2:
        for row in range(max(0, int(cy - r - 1)), min(H, int(cy + r + 2))):
            dy = row + 0.5 - cy
            if abs(dy) >= r + 0.5:
                continue
            dx = math.sqrt(max(0.0, r * r - dy * dy))
            lx, rx = cx - dx, cx + dx
            il, ir = int(math.ceil(lx)), int(math.floor(rx))
            if ir > il:
                span(row, il, ir, c, a)
            if il - lx > 0.01:
                blend(il - 1, row, c, a * (il - lx))
            if rx - ir > 0.01:
                blend(ir, row, c, a * (rx - ir))
        return
    r2, outer = (r - soft), r + 1.0
    for row in range(max(0, int(cy - outer)), min(H, int(cy + outer) + 1)):
        dy = row + 0.5 - cy
        for col in range(max(0, int(cx - outer)), min(W, int(cx + outer) + 1)):
            d = math.hypot(col + 0.5 - cx, dy)
            if d < r:
                t = 1.0 if d <= r2 else (r - d) / soft
                blend(col, row, c, a * t * t * (3 - 2 * t))


def ellipse(cx, cy, rx, ry, c, a=1.0, ang=0.0, soft=1.0):
    if rx <= 0 or ry <= 0 or a <= 0.004:
        return
    if abs(ang) < 1e-4 and soft <= 1.2:
        for row in range(max(0, int(cy - ry - 1)), min(H, int(cy + ry + 2))):
            dy = (row + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            lx, ex = cx - dx, cx + dx
            il, ir = int(math.ceil(lx)), int(math.floor(ex))
            if ir > il:
                span(row, il, ir, c, a)
            if il - lx > 0.01:
                blend(il - 1, row, c, a * (il - lx))
            if ex - ir > 0.01:
                blend(ir, row, c, a * (ex - ir))
        return
    ca, sa = math.cos(-ang), math.sin(-ang)
    bx = math.hypot(rx * ca, ry * sa) + 2
    by = math.hypot(rx * sa, ry * ca) + 2
    irx, iry = 1.0 / rx, 1.0 / ry
    fw = max(1.4, soft) / min(rx, ry)
    for row in range(max(0, int(cy - by)), min(H, int(cy + by) + 1)):
        dy = row + 0.5 - cy
        for col in range(max(0, int(cx - bx)), min(W, int(cx + bx) + 1)):
            dx = col + 0.5 - cx
            d = math.hypot((dx * ca - dy * sa) * irx, (dx * sa + dy * ca) * iry)
            if d < 1.0:
                t = 1.0 if d <= 1.0 - fw else (1.0 - d) / fw
                blend(col, row, c, a * t * t * (3 - 2 * t))


def poly(pts, c, a=1.0):
    n = len(pts)
    ys = [p[1] for p in pts]
    for row in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        cy = row + 0.5
        xs = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= cy < y1) or (y1 <= cy < y0):
                xs.append(x0 + (cy - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            lx, rx = xs[k], xs[k + 1]
            il, ir = int(math.ceil(lx)), int(math.floor(rx))
            if ir > il:
                span(row, il, ir, c, a)
            if il - lx > 0.01:
                blend(il - 1, row, c, a * (il - lx))
            if rx - ir > 0.01:
                blend(ir, row, c, a * (rx - ir))


def line(x0, y0, x1, y1, w, c, a=1.0):
    hw = w * 0.5
    vx, vy = x1 - x0, y1 - y0
    l2 = vx * vx + vy * vy or 1e-6
    pad = hw + 2
    for row in range(max(0, int(min(y0, y1) - pad)), min(H, int(max(y0, y1) + pad) + 1)):
        py = row + 0.5 - y0
        for col in range(max(0, int(min(x0, x1) - pad)), min(W, int(max(x0, x1) + pad) + 1)):
            px = col + 0.5 - x0
            t = max(0.0, min(1.0, (px * vx + py * vy) / l2))
            d = math.hypot(px - vx * t, py - vy * t) - hw
            if d < 1.0:
                blend(col, row, c, a if d <= -0.2 else a * (1.0 - d) / 1.2)


def curve(pts, w, c, a=1.0, steps=14, soft=1.2):
    sp = []
    for k in range(steps + 1):
        t = k / steps
        q = list(pts)
        while len(q) > 1:
            q = [(q[i][0] + (q[i + 1][0] - q[i][0]) * t, q[i][1] + (q[i + 1][1] - q[i][1]) * t) for i in range(len(q) - 1)]
        sp.append(q[0])
    segs = [(sp[i][0], sp[i][1], sp[i + 1][0] - sp[i][0], sp[i + 1][1] - sp[i][1]) for i in range(steps)]
    segs = [(x, y, vx, vy, vx * vx + vy * vy or 1e-6) for x, y, vx, vy in segs]
    hw, pad = w * 0.5, w * 0.5 + soft + 1
    xs, ys = [p[0] for p in sp], [p[1] for p in sp]
    for row in range(max(0, int(min(ys) - pad)), min(H, int(max(ys) + pad) + 1)):
        cy = row + 0.5
        for col in range(max(0, int(min(xs) - pad)), min(W, int(max(xs) + pad) + 1)):
            cx, md = col + 0.5, 1e9
            for x0, y0, vx, vy, l2 in segs:
                t = max(0.0, min(1.0, ((cx - x0) * vx + (cy - y0) * vy) / l2))
                d = (cx - x0 - vx * t) ** 2 + (cy - y0 - vy * t) ** 2
                if d < md:
                    md = d
            d = math.sqrt(md) - hw
            if d < soft:
                blend(col, row, c, a if d <= 0.0 else a * (soft - d) / soft)


def speckle(rng, cx, cy, rx, ry, n, r0, r1, c, a=0.88):
    for _ in range(n):
        ang = rng.random() * math.tau
        rad = rng.random() ** 0.65
        circle(cx + math.cos(ang) * rx * rad, cy + math.sin(ang) * ry * rad, rng.uniform(r0, r1), c, a * rng.uniform(0.55, 1.0))


def vignette(strength=0.26):
    r0, cx, cy = 0.56, W * 0.5, H * 0.5
    ir0 = 1.0 / (1.42 - r0)
    vc = (58, 38, 24)
    for row in range(H):
        dy = (row + 0.5 - cy) / cy
        dy2 = dy * dy
        if dy2 >= r0 * r0:
            xs = range(W)
        else:
            xc = int(cx * math.sqrt(r0 * r0 - dy2))
            xs = list(range(0, max(0, int(cx) - xc))) + list(range(min(W, int(cx) + xc), W))
        for col in xs:
            d = math.hypot((col + 0.5 - cx) / cx, dy)
            if d > r0:
                t = min(1.0, (d - r0) * ir0)
                blend(col, row, vc, strength * t * t)


FONT = {
    "F": ["11111", "10000", "11110", "10000", "10000", "10000", "10000"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
}


def draw_text(x, y, s, sc, c, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    for idx, ch in enumerate(s):
        for r, row in enumerate(FONT.get(ch, ())):
            for col, bit in enumerate(row):
                if bit == "1":
                    lx, ly = (idx * 6 + col) * sc, r * sc
                    circle(x + lx * ca - ly * sa, y + lx * sa + ly * ca, sc * 0.78, c)


def write_png(path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(BUF[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def draw_bg():
    gradient(0, 0, W, 492, P["wall_t"], P["wall_b"])
    poly([(324, 128), (640, 260), (640, 680), (140, 680), (64, 412)], (255, 249, 224), 0.14)
    # Window frame & sky
    rrect(58, 122, 268, 286, 12, P["win_s"], 0.45)
    rrect(52, 116, 268, 286, 12, P["win"])
    gradient(70, 134, 232, 250, P["sky_t"], P["sky_b"])
    for cx, cy, r in [(126, 212, 24), (154, 204, 30), (184, 214, 22), (242, 258, 20), (266, 252, 24), (288, 260, 18)]:
        circle(cx, cy + 4, r, P["cloud_s"], 0.6)
        circle(cx, cy, r, P["cloud"])
    rect(180, 132, 12, 254, P["win"])
    rect(68, 252, 236, 12, P["win"])
    rrect(40, 396, 294, 22, 7, P["win_s"])
    rrect(40, 392, 294, 18, 7, P["win"])
    # Potted plant on sill
    for dx, dy, rx, ry, ang, col in [(-24, -46, 13, 30, -0.55, P["leaf"]), (26, -44, 13, 28, 0.52, P["leaf"]),
                                     (-6, -58, 12, 32, -0.14, P["leaf_l"]), (12, -52, 11, 28, 0.25, P["leaf_l"])]:
        ellipse(122 + dx, 368 + dy, rx, ry, col, ang=ang)
    poly([(98, 344), (146, 344), (138, 394), (106, 394)], P["pot"])
    rrect(94, 336, 56, 13, 4, P["pot_d"])


def draw_bunting_and_utensils():
    # Bunting flags across top wall
    curve([(-10, 44), (512, 124), (1034, 44)], 4, (148, 120, 94), steps=20)
    cols = [(232, 122, 102), (244, 202, 106), (142, 190, 154), (140, 190, 212), (226, 152, 158)]
    for i in range(9):
        t0, t1 = (i + 0.35) / 9.7, (i + 1.15) / 9.7
        tm = 0.5 * (t0 + t1)
        fy = lambda t: 44 + 80 * 2 * t * (1 - t)
        x0, y0, x1, y1 = -10 + 1044 * t0, fy(t0), -10 + 1044 * t1, fy(t1)
        xm, ym = -10 + 1044 * tm, fy(tm) + 64
        poly([(x0 + 3, y0 + 5), (x1 + 3, y1 + 5), (xm + 3, ym + 5)], P["shd"], 0.14)
        poly([(x0, y0), (x1, y1), (xm, ym)], cols[i % len(cols)])
    # Hanging utensil rack (right wall)
    rrect(688, 192, 274, 18, 6, P["wood_d"])
    rrect(688, 188, 274, 14, 6, P["wood_b"])
    for px in (728, 796, 864, 926):
        circle(px, 198, 6, P["wood_l"])
        line(px, 204, px, 224, 3.5, P["metal_d"])
    # Whisk
    rrect(722, 222, 12, 54, 5, P["metal"])
    for dx in (-14, -7, 0, 7, 14):
        curve([(728, 276), (728 + dx * 1.9, 326), (728, 362)], 2.8, P["metal_d"], steps=10)
    # Wooden spoon
    rrect(791, 222, 10, 96, 4, P["wood_t"])
    ellipse(796, 344, 21, 32, P["wood_b"])
    ellipse(794, 342, 14, 22, P["wood_t"])
    # Spatula
    rrect(859, 222, 10, 88, 4, P["metal"])
    rrect(844, 308, 40, 56, 7, P["metal"])
    for sx in (854, 864, 874):
        rrect(sx - 2, 318, 4, 34, 2, P["wall_b"])
    # Copper ladle
    rrect(921, 222, 10, 104, 4, P["pot_d"])
    circle(926, 346, 26, P["pot"])
    ellipse(926, 336, 22, 10, P["pot_d"])


def draw_backsplash_and_counter(rng):
    rect(0, 484, W, 198, P["grout"])
    tcols = [(248, 244, 236), (244, 239, 228), (241, 244, 238)]
    tw, th = 96, 48
    for r in range(4):
        off = (r % 2) * (tw // 2)
        for c in range(-1, W // tw + 2):
            col = tcols[(r * 3 + c) % 3]
            rrect(c * tw + off + 3, 490 + r * th + 3, tw - 6, th - 6, 4, col)
    rect(0, 474, W, 14, P["trim"])
    rect(0, 486, W, 4, P["win_s"])
    # Wooden counter top & front lip
    gradient(0, 680, W, 214, P["wood_t"], P["wood_b"])
    rect(0, 680, W, 5, P["wood_d"], 0.45)
    for _ in range(28):
        gy = rng.randint(692, 882)
        gx = rng.randint(-40, W - 120)
        rect(gx, gy, rng.randint(140, 460), rng.randint(2, 4), P["wood_d"] if rng.random() < 0.6 else P["wood_l"], 0.16)
    rect(0, 892, W, 6, P["wood_l"], 0.65)
    gradient(0, 898, W, 28, P["wood_b"], P["wood_d"])
    rect(0, 926, W, 10, P["shd"], 0.35)
    rect(0, 926, W, 98, P["cab"])
    rrect(44, 954, 430, 56, 8, P["cab_d"], 0.45)
    rrect(550, 954, 430, 56, 8, P["cab_d"], 0.45)
    rrect(218, 976, 82, 12, 6, P["wood_d"])
    rrect(724, 976, 82, 12, 6, P["wood_d"])


def draw_flour_bag_and_spill():
    # Soft counter shadows for bag, spill, and robot
    ellipse(212, 828, 128, 26, P["shd"], 0.28, soft=16)
    ellipse(386, 844, 152, 30, P["shd"], 0.16, soft=18)
    ellipse(512, 826, 134, 28, P["shd"], 0.28, soft=16)
    # Tipped kraft paper flour bag (mouth on right)
    poly([(92, 704), (312, 734), (298, 826), (78, 796)], P["bag_d"])
    poly([(96, 698), (316, 728), (304, 814), (84, 784)], P["bag"])
    poly([(82, 700), (104, 702), (90, 792), (68, 788)], P["bag_d"])
    # Red decorative stripe & label FLOUR
    poly([(118, 706), (132, 708), (120, 790), (106, 788)], P["coral"])
    poly([(274, 728), (288, 730), (276, 812), (262, 810)], P["coral"])
    draw_text(138, 740, "FLOUR", 4.1, P["ink"], ang=0.135)
    # Open crumpled mouth
    ellipse(310, 774, 19, 44, P["bag_in"], ang=0.14)
    ellipse(316, 776, 14, 34, P["flour_s"], ang=0.14)
    # Spilled white flour mound pouring across counter
    for cx, cy, rx, ry, col in [
        (366, 826, 108, 34, P["flour_s"]), (336, 804, 62, 30, P["flour"]),
        (392, 812, 84, 34, P["flour"]), (466, 836, 68, 22, P["flour_s"]),
        (456, 832, 62, 18, P["flour"]), (314, 834, 54, 18, P["flour"]),
        (594, 840, 56, 16, P["flour_s"]), (590, 836, 52, 13, P["flour"]),
    ]:
        ellipse(cx, cy, rx, ry, col)
    ellipse(374, 796, 54, 24, P["flour"], 0.85, soft=12)


def draw_robot_body():
    # Soft grounded shadow under robot & boots (over counter and flour spill)
    ellipse(512, 824, 138, 28, P["shd"], 0.24, soft=18)
    for fx in (462, 562):
        ellipse(fx, 818, 42, 16, P["shd"], 0.26, soft=10)
    # Feet resting on counter
    for fx in (462, 562):
        ellipse(fx, 810, 34, 18, P["metal_d"])
        ellipse(fx, 804, 30, 15, P["metal"])
    # Raised arms cradling loaf overhead
    for pts in [[(424, 636), (336, 520), (374, 356)], [(600, 636), (688, 516), (652, 350)]]:
        curve(pts, 30, P["mint_o"], steps=18)
        curve(pts, 24, P["mint"], steps=18)
    for jx, jy in [(364, 520), (660, 516), (366, 430), (658, 424)]:
        circle(jx, jy, 15, P["metal_d"])
        circle(jx, jy, 11, P["metal"])
    # Mint round torso
    ellipse(512, 696, 108, 108, P["mint_o"])
    ellipse(512, 694, 103, 104, P["mint"])
    ellipse(478, 668, 44, 58, P["mint_l"], 0.45, ang=-0.25)
    # White kitchen apron + coral straps & pocket
    curve([(456, 608), (448, 634), (456, 658)], 9, P["coral"], steps=10)
    curve([(568, 608), (576, 634), (568, 658)], 9, P["coral"], steps=10)
    rrect(448, 640, 128, 52, 12, P["apron_s"])
    rrect(450, 638, 124, 48, 12, P["apron"])
    poly([(436, 686), (588, 686), (602, 790), (422, 790)], P["apron_s"])
    poly([(440, 686), (584, 686), (596, 784), (428, 784)], P["apron"])
    rrect(412, 680, 200, 16, 7, P["coral"])
    rrect(472, 712, 80, 48, 10, P["apron_s"])
    rrect(474, 710, 76, 44, 9, P["apron"])
    rect(474, 710, 76, 6, P["coral"])
    # Neck ring
    rrect(476, 586, 72, 26, 8, P["metal_d"])
    rrect(482, 590, 60, 18, 6, P["metal"])


def draw_robot_head():
    # Bent little antenna peeking out on left side of head
    curve([(454, 444), (438, 412), (420, 396)], 7, P["metal_d"], steps=10)
    circle(418, 394, 18, P["amber"], 0.32, soft=12)
    circle(418, 394, 12, P["coral"])
    circle(415, 391, 5, P["amber_l"])
    # Ear bolts
    for ex, sgn in ((392, -1), (632, 1)):
        rrect(ex - 12, 488, 24, 52, 9, P["metal_d"])
        rrect(ex - 8 + sgn * 2, 494, 16, 40, 6, P["metal"])
    # Round mint head & highlight
    rrect(392, 424, 240, 174, 78, P["mint_o"])
    rrect(397, 429, 230, 164, 74, P["mint"])
    ellipse(466, 456, 58, 22, P["mint_l"], 0.55, ang=-0.18)
    # Dark-teal visor screen
    rrect(418, 456, 188, 114, 46, P["mint_d"])
    rrect(424, 462, 176, 102, 42, P["visor"])
    # Left glowing amber eye
    circle(468, 506, 30, P["amber"], 0.30, soft=18)
    circle(468, 506, 19, P["amber"])
    circle(468, 506, 12, P["amber_l"], 0.65)
    circle(462, 500, 5, P["flour"])
    # Right happy arc eye (^)
    curve([(534, 514), (554, 486), (574, 514)], 7.5, P["amber"], steps=14)
    # Rosy cheeks & proud earnest smile
    ellipse(446, 534, 16, 10, P["blush"], 0.62, soft=6)
    ellipse(578, 534, 16, 10, P["blush"], 0.62, soft=6)
    curve([(492, 530), (512, 548), (532, 530)], 5.5, P["amber_l"], steps=12)


def draw_loaf_and_steam():
    # Wispy translucent steam curls rising from hot loaf
    for sx, sy, dx in [(442, 224, -14), (512, 210, 12), (582, 226, -12)]:
        curve([(sx, sy), (sx + dx, sy - 26), (sx - dx, sy - 54), (sx + dx * 0.5, sy - 78)], 14, P["flour"], 0.42, steps=16, soft=6.0)
        curve([(sx, sy - 3), (sx + dx, sy - 28), (sx - dx, sy - 56), (sx + dx * 0.5, sy - 76)], 6, P["flour"], 0.62, steps=16, soft=2.5)
    # Lopsided artisanal sourdough boule (taller/lumpier on upper-left)
    ellipse(512, 316, 152, 82, P["crust_d"], ang=-0.08)
    ellipse(474, 286, 98, 72, P["crust_d"], ang=-0.16)
    ellipse(558, 304, 96, 66, P["crust_d"], ang=0.06)
    ellipse(512, 308, 146, 76, P["crust"], ang=-0.08)
    ellipse(474, 282, 92, 66, P["crust"], ang=-0.16)
    ellipse(556, 298, 90, 60, P["crust"], ang=0.06)
    ellipse(486, 272, 96, 48, P["crust_l"], 0.72, ang=-0.14, soft=14)
    # Soft flour dusting over the golden crown
    ellipse(466, 254, 78, 36, P["flour"], 0.46, ang=-0.16, soft=18)
    ellipse(556, 274, 66, 30, P["flour"], 0.40, ang=0.08, soft=16)
    # Sourdough score slashes & crispy dark ear lip
    for p0, p1, p2, w in [
        ((410, 272), (470, 236), (528, 266), 16),
        ((520, 292), (568, 268), (618, 292), 14),
        ((426, 314), (466, 296), (506, 316), 11),
    ]:
        curve([p0, p1, p2], w + 5, P["crust_d"], steps=14)
        curve([p0, p1, p2], w, P["crumb"], steps=14)
        curve([(p0[0], p0[1] - 4), (p1[0], p1[1] - 5), (p2[0], p2[1] - 4)], 4.5, P["crust_d"], steps=14)
    # Robot claws gripping loaf sides in foreground
    for hx, hy, ang in [(378, 354, 0.35), (648, 348, -0.35)]:
        ellipse(hx, hy, 22, 18, P["metal_d"], ang=ang)
        ellipse(hx, hy - 2, 17, 13, P["metal"], ang=ang)


def draw_foreground_and_flour(rng):
    # Ceramic mixing bowl + wooden spoon (right counter)
    ellipse(836, 822, 74, 18, P["shd"], 0.28, soft=14)
    bowl_pts = [(836 + 78 * math.cos(t), 742 + 76 * math.sin(t)) for t in [i * math.pi / 20 for i in range(21)]]
    poly(bowl_pts, P["bowl_d"])
    poly([(834 + 73 * math.cos(t), 742 + 71 * math.sin(t)) for t in [i * math.pi / 20 for i in range(21)]], P["bowl"])
    ellipse(804, 774, 18, 26, P["bowl_l"], 0.45, ang=-0.25)
    ellipse(836, 742, 78, 18, P["bowl_l"])
    ellipse(836, 744, 67, 13, P["flour_s"])
    line(856, 744, 912, 654, 13, P["wood_b"])
    ellipse(914, 650, 14, 22, P["wood_t"], ang=0.58)
    ellipse(832, 743, 56, 10, P["flour"])
    # Rolling pin (foreground right)
    ellipse(754, 868, 106, 16, P["shd"], 0.25, ang=-0.16, soft=12)
    line(634, 878, 864, 838, 14, P["wood_d"])
    line(636, 876, 862, 836, 10, P["wood_b"])
    for kx, ky in ((634, 878), (864, 838)):
        circle(kx, ky, 9, P["wood_d"])
        circle(kx, ky - 1, 6, P["wood_t"])
    line(676, 870, 822, 844, 34, P["wood_b"])
    line(676, 866, 822, 840, 26, P["wood_t"])
    ellipse(748, 852, 48, 13, P["flour"], 0.65, ang=-0.17, soft=7)
    # Flour splodges on robot head, face/visor, arm, and apron
    for fx, fy, rx, ry, ang, al in [
        (566, 444, 34, 18, 0.25, 0.90), (596, 464, 18, 14, 0.4, 0.85),
        (434, 484, 20, 14, -0.3, 0.72), (562, 558, 22, 12, 0.15, 0.78),
        (484, 668, 28, 18, -0.2, 0.65), (536, 740, 32, 20, 0.22, 0.60),
        (360, 486, 20, 14, 0.3, 0.80), (664, 472, 18, 12, -0.25, 0.75),
    ]:
        ellipse(fx, fy, rx, ry, P["flour"], al, ang=ang, soft=7)
    # Flour speckles across counter, robot, bag, loaf, and air
    for cx, cy, rx, ry, n, r0, r1, al in [
        (420, 818, 220, 56, 150, 1.4, 4.4, 0.90), (260, 770, 130, 55, 85, 1.3, 3.8, 0.85),
        (512, 540, 135, 125, 95, 1.4, 4.2, 0.82), (512, 710, 105, 80, 75, 1.4, 3.8, 0.78),
        (780, 815, 130, 58, 70, 1.2, 3.4, 0.80), (512, 390, 390, 290, 110, 1.0, 2.8, 0.42),
    ]:
        speckle(rng, cx, cy, rx, ry, n, r0, r1, P["flour"], al)
    # Sunlit flour-dust sparkles floating in the air
    for sx, sy, sr, al in [
        (338, 266, 13, 0.85), (682, 246, 15, 0.88), (376, 194, 10, 0.78),
        (648, 186, 11, 0.80), (296, 444, 12, 0.75), (728, 422, 13, 0.78),
        (344, 608, 10, 0.72), (688, 594, 11, 0.74), (426, 158, 9, 0.70),
        (606, 164, 9, 0.72), (242, 622, 9, 0.68), (748, 668, 10, 0.70),
    ]:
        circle(sx, sy, sr * 1.45, P["amber_l"], al * 0.28, soft=sr)
        w = sr * 0.24
        poly([(sx, sy - sr), (sx + w, sy - w), (sx + sr, sy), (sx + w, sy + w),
              (sx, sy + sr), (sx - w, sy + w), (sx - sr, sy), (sx - w, sy - w)], P["flour"], al)
        circle(sx, sy, w * 1.1, (255, 255, 252), al)


def main():
    rng = random.Random(20260412)
    draw_bg()
    draw_bunting_and_utensils()
    draw_backsplash_and_counter(rng)
    draw_flour_bag_and_spill()
    draw_robot_body()
    draw_robot_head()
    draw_loaf_and_steam()
    draw_foreground_and_flour(rng)
    vignette(0.24)
    write_png(OUT_PATH)


if __name__ == "__main__":
    main()















