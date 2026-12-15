#!/usr/bin/env python3
"""Loaf Achieved: A Flour-Dusted Robot's First Sourdough.

Generates a 1024x1024 RGB PNG storybook illustration in pure Python (standard
library only) using a 2x supersampled planar pixel canvas and custom PNG
encoding via struct and zlib.
"""

import math
import os
import random
import struct
import zlib

OUTPUT_PATH = "/output/entry.png"
OUT_W = 1024
OUT_H = 1024
SS = 2


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_col(c0, c1, t):
    return (
        int(c0[0] + (c1[0] - c0[0]) * t + 0.5),
        int(c0[1] + (c1[1] - c0[1]) * t + 0.5),
        int(c0[2] + (c1[2] - c0[2]) * t + 0.5),
    )


class Canvas:
    """Planar RGB pixel buffer with 2x supersampling and C-speed span blends."""

    def __init__(self, width=OUT_W, height=OUT_H, ss=SS):
        self.out_w = width
        self.out_h = height
        self.s = ss
        self.w = width * ss
        self.h = height * ss
        n = self.w * self.h
        self.r = bytearray(n)
        self.g = bytearray(n)
        self.b = bytearray(n)
        self._solid = {}
        self._lut = {}

    def _get_solid(self, c):
        row = self._solid.get(c)
        if row is None:
            row = bytes([c]) * self.w
            self._solid[c] = row
        return row

    def _get_lut(self, c, a_int):
        key = (c, a_int)
        lut = self._lut.get(key)
        if lut is None:
            inv = 256 - a_int
            add = c * a_int + 128
            lut = bytes((v * inv + add) >> 8 for v in range(256))
            self._lut[key] = lut
        return lut

    def _span(self, y, x0, x1, r, g, b, alpha=1.0):
        if y < 0 or y >= self.h:
            return
        if x0 < 0:
            x0 = 0
        if x1 > self.w:
            x1 = self.w
        if x1 <= x0:
            return
        i0 = y * self.w + x0
        i1 = y * self.w + x1
        if alpha >= 0.996:
            n = x1 - x0
            self.r[i0:i1] = self._get_solid(r)[:n]
            self.g[i0:i1] = self._get_solid(g)[:n]
            self.b[i0:i1] = self._get_solid(b)[:n]
        elif alpha > 0.003:
            a_int = int(alpha * 256.0 + 0.5)
            if a_int <= 0:
                return
            if a_int >= 256:
                n = x1 - x0
                self.r[i0:i1] = self._get_solid(r)[:n]
                self.g[i0:i1] = self._get_solid(g)[:n]
                self.b[i0:i1] = self._get_solid(b)[:n]
                return
            lr = self._get_lut(r, a_int)
            lg = self._get_lut(g, a_int)
            lb = self._get_lut(b, a_int)
            self.r[i0:i1] = self.r[i0:i1].translate(lr)
            self.g[i0:i1] = self.g[i0:i1].translate(lg)
            self.b[i0:i1] = self.b[i0:i1].translate(lb)

    def rect(self, x, y, w, h, col, alpha=1.0):
        s = self.s
        x0 = int(round(x * s))
        x1 = int(round((x + w) * s))
        y0 = max(0, int(round(y * s)))
        y1 = min(self.h, int(round((y + h) * s)))
        r, g, b = col
        for py in range(y0, y1):
            self._span(py, x0, x1, r, g, b, alpha)

    def vgrad(self, x, y, w, h, col0, col1, alpha=1.0):
        s = self.s
        x0 = int(round(x * s))
        x1 = int(round((x + w) * s))
        y0 = int(round(y * s))
        y1 = int(round((y + h) * s))
        span_h = max(1, y1 - y0 - 1)
        cy0 = max(0, y0)
        cy1 = min(self.h, y1)
        for py in range(cy0, cy1):
            t = (py - y0) / span_h
            r, g, b = lerp_col(col0, col1, t)
            self._span(py, x0, x1, r, g, b, alpha)

    def hgrad(self, x, y, w, h, col0, col1, steps=48, alpha=1.0):
        sw = w / steps
        for i in range(steps):
            t = i / max(1, steps - 1)
            self.rect(x + i * sw, y, sw + 0.6, h, lerp_col(col0, col1, t), alpha)

    def circle(self, cx, cy, rad, col, alpha=1.0):
        self.ellipse(cx, cy, rad, rad, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0):
        if rx <= 0 or ry <= 0 or alpha <= 0.003:
            return
        s = self.s
        scx = cx * s
        scy = cy * s
        srx = rx * s
        sry = ry * s
        y0 = max(0, int(math.floor(scy - sry)))
        y1 = min(self.h - 1, int(math.ceil(scy + sry)))
        r, g, b = col
        inv_ry2 = 1.0 / (sry * sry)
        for py in range(y0, y1 + 1):
            dy = py + 0.5 - scy
            u = 1.0 - dy * dy * inv_ry2
            if u > 0.0:
                dx = srx * math.sqrt(u)
                x0 = int(math.ceil(scx - dx - 0.5))
                x1 = int(math.floor(scx + dx + 0.5)) + 1
                self._span(py, x0, x1, r, g, b, alpha)

    def ellipse_vgrad(self, cx, cy, rx, ry, col0, col1, alpha=1.0):
        if rx <= 0 or ry <= 0 or alpha <= 0.003:
            return
        s = self.s
        scx = cx * s
        scy = cy * s
        srx = rx * s
        sry = ry * s
        y0 = max(0, int(math.floor(scy - sry)))
        y1 = min(self.h - 1, int(math.ceil(scy + sry)))
        inv_ry2 = 1.0 / (sry * sry)
        inv_2ry = 0.5 / sry
        for py in range(y0, y1 + 1):
            dy = py + 0.5 - scy
            u = 1.0 - dy * dy * inv_ry2
            if u > 0.0:
                t = clamp((dy + sry) * inv_2ry, 0.0, 1.0)
                r, g, b = lerp_col(col0, col1, t)
                dx = srx * math.sqrt(u)
                x0 = int(math.ceil(scx - dx - 0.5))
                x1 = int(math.floor(scx + dx + 0.5)) + 1
                self._span(py, x0, x1, r, g, b, alpha)

    def rot_ellipse(self, cx, cy, rx, ry, angle_deg, col, alpha=1.0):
        if rx <= 0 or ry <= 0 or alpha <= 0.003:
            return
        s = self.s
        scx = cx * s
        scy = cy * s
        srx = rx * s
        sry = ry * s
        ang = math.radians(angle_deg)
        ca = math.cos(ang)
        sa = math.sin(ang)
        inv_rx2 = 1.0 / (srx * srx)
        inv_ry2 = 1.0 / (sry * sry)
        # Quadratic form: A*dx^2 + B*dx*dy + C*dy^2 <= 1
        A = ca * ca * inv_rx2 + sa * sa * inv_ry2
        B = 2.0 * ca * sa * (inv_rx2 - inv_ry2)
        C = sa * sa * inv_rx2 + ca * ca * inv_ry2
        max_dy = math.sqrt((srx * sa) ** 2 + (sry * ca) ** 2)
        y0 = max(0, int(math.floor(scy - max_dy)))
        y1 = min(self.h - 1, int(math.ceil(scy + max_dy)))
        r, g, b = col
        inv_2A = 0.5 / A
        B2_4AC = B * B - 4.0 * A * C
        for py in range(y0, y1 + 1):
            dy = py + 0.5 - scy
            disc = B2_4AC * dy * dy + 4.0 * A
            if disc > 0.0:
                sd = math.sqrt(disc)
                dx0 = (-B * dy - sd) * inv_2A
                dx1 = (-B * dy + sd) * inv_2A
                x0 = int(math.ceil(scx + dx0 - 0.5))
                x1 = int(math.floor(scx + dx1 + 0.5)) + 1
                self._span(py, x0, x1, r, g, b, alpha)

    def rot_ellipse_vgrad(self, cx, cy, rx, ry, angle_deg, col0, col1, alpha=1.0):
        if rx <= 0 or ry <= 0 or alpha <= 0.003:
            return
        s = self.s
        scx = cx * s
        scy = cy * s
        srx = rx * s
        sry = ry * s
        ang = math.radians(angle_deg)
        ca = math.cos(ang)
        sa = math.sin(ang)
        inv_rx2 = 1.0 / (srx * srx)
        inv_ry2 = 1.0 / (sry * sry)
        A = ca * ca * inv_rx2 + sa * sa * inv_ry2
        B = 2.0 * ca * sa * (inv_rx2 - inv_ry2)
        C = sa * sa * inv_rx2 + ca * ca * inv_ry2
        max_dy = math.sqrt((srx * sa) ** 2 + (sry * ca) ** 2)
        y0 = max(0, int(math.floor(scy - max_dy)))
        y1 = min(self.h - 1, int(math.ceil(scy + max_dy)))
        inv_2A = 0.5 / A
        B2_4AC = B * B - 4.0 * A * C
        span_y = max(1.0, 2.0 * max_dy)
        for py in range(y0, y1 + 1):
            dy = py + 0.5 - scy
            disc = B2_4AC * dy * dy + 4.0 * A
            if disc > 0.0:
                t = clamp((dy + max_dy) / span_y, 0.0, 1.0)
                r, g, b = lerp_col(col0, col1, t)
                sd = math.sqrt(disc)
                dx0 = (-B * dy - sd) * inv_2A
                dx1 = (-B * dy + sd) * inv_2A
                x0 = int(math.ceil(scx + dx0 - 0.5))
                x1 = int(math.floor(scx + dx1 + 0.5)) + 1
                self._span(py, x0, x1, r, g, b, alpha)

    def rounded_rect(self, x, y, w, h, rad, col, alpha=1.0):
        self.rounded_rect_vgrad(x, y, w, h, rad, col, col, alpha)

    def rounded_rect_vgrad(self, x, y, w, h, rad, col0, col1, alpha=1.0):
        if w <= 0 or h <= 0 or alpha <= 0.003:
            return
        rad = min(rad, w * 0.5, h * 0.5)
        s = self.s
        sx0 = x * s
        sy0 = y * s
        sx1 = (x + w) * s
        sy1 = (y + h) * s
        sr = rad * s
        y0 = max(0, int(math.floor(sy0)))
        y1 = min(self.h - 1, int(math.ceil(sy1)))
        span_h = max(1.0, sy1 - sy0)
        for py in range(y0, y1 + 1):
            fy = py + 0.5
            if fy < sy0 or fy > sy1:
                continue
            if fy < sy0 + sr:
                dy = (sy0 + sr) - fy
                dx = math.sqrt(max(0.0, sr * sr - dy * dy))
                lx = sx0 + sr - dx
                rx = sx1 - sr + dx
            elif fy > sy1 - sr:
                dy = fy - (sy1 - sr)
                dx = math.sqrt(max(0.0, sr * sr - dy * dy))
                lx = sx0 + sr - dx
                rx = sx1 - sr + dx
            else:
                lx = sx0
                rx = sx1
            t = clamp((fy - sy0) / span_h, 0.0, 1.0)
            r, g, b = lerp_col(col0, col1, t)
            ix0 = int(math.ceil(lx - 0.5))
            ix1 = int(math.floor(rx + 0.5)) + 1
            self._span(py, ix0, ix1, r, g, b, alpha)

    def polygon(self, pts, col, alpha=1.0):
        n = len(pts)
        if n < 3 or alpha <= 0.003:
            return
        s = self.s
        spts = [(px * s, py * s) for px, py in pts]
        ys = [p[1] for p in spts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        r, g, b = col
        edges = []
        for i in range(n):
            x1, y_1 = spts[i]
            x2, y_2 = spts[(i + 1) % n]
            if y_1 == y_2:
                continue
            if y_1 > y_2:
                x1, y_1, x2, y_2 = x2, y_2, x1, y_1
            edges.append((y_1, y_2, x1, (x2 - x1) / (y_2 - y_1)))
        for py in range(y0, y1 + 1):
            fy = py + 0.5
            xs = []
            for ey0, ey1, ex0, inv_m in edges:
                if ey0 <= fy < ey1:
                    xs.append(ex0 + (fy - ey0) * inv_m)
            if len(xs) >= 2:
                xs.sort()
                for k in range(0, len(xs) - 1, 2):
                    ix0 = int(math.ceil(xs[k] - 0.5))
                    ix1 = int(math.floor(xs[k + 1] + 0.5)) + 1
                    self._span(py, ix0, ix1, r, g, b, alpha)

    def segment(self, x0, y0, x1, y1, width, col, alpha=1.0, cap=True):
        dx = x1 - x0
        dy = y1 - y0
        dist = math.hypot(dx, dy)
        hw = width * 0.5
        if dist < 1e-4:
            if cap:
                self.circle(x0, y0, hw, col, alpha)
            return
        nx = -dy / dist * hw
        ny = dx / dist * hw
        self.polygon(
            [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)],
            col,
            alpha,
        )
        if cap:
            self.circle(x0, y0, hw, col, alpha)
            self.circle(x1, y1, hw, col, alpha)

    def polyline(self, pts, width, col, alpha=1.0, cap=True):
        if len(pts) < 2:
            return
        hw = width * 0.5
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            self.segment(x0, y0, x1, y1, width, col, alpha, cap=False)
            if cap or i > 0:
                self.circle(x0, y0, hw, col, alpha)
        if cap:
            self.circle(pts[-1][0], pts[-1][1], hw, col, alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, col, alpha=1.0, steps=28):
        pts = []
        for i in range(steps + 1):
            ang = math.radians(lerp(start_deg, end_deg, i / steps))
            pts.append((cx + rx * math.cos(ang), cy + ry * math.sin(ang)))
        self.polyline(pts, width, col, alpha, cap=True)

    def bezier(self, p0, p1, p2, p3, width, col, alpha=1.0, steps=28):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = (
                mt * mt * mt * p0[0]
                + 3 * mt * mt * t * p1[0]
                + 3 * mt * t * t * p2[0]
                + t * t * t * p3[0]
            )
            y = (
                mt * mt * mt * p0[1]
                + 3 * mt * mt * t * p1[1]
                + 3 * mt * t * t * p2[1]
                + t * t * t * p3[1]
            )
            pts.append((x, y))
        self.polyline(pts, width, col, alpha, cap=True)

    def radial_glow(self, cx, cy, rx, ry, col, max_alpha, rings=16, power=1.7):
        # Layered concentric ellipses approximate a smooth radial Gaussian falloff.
        for i in range(rings, 0, -1):
            frac = i / rings
            a = max_alpha * ((1.0 - (i - 1) / rings) ** power) * (2.2 / rings)
            self.ellipse(cx, cy, rx * frac, ry * frac, col, clamp(a, 0.0, 0.9))

    def soft_shadow(self, cx, cy, rx, ry, col=(72, 44, 24), max_alpha=0.32, rings=12):
        self.radial_glow(cx, cy, rx, ry, col, max_alpha, rings=rings, power=1.45)

    def speckle(
        self,
        rng,
        cx,
        cy,
        rx,
        ry,
        count,
        r_min,
        r_max,
        col,
        a_min=0.35,
        a_max=0.92,
        angle_deg=0.0,
    ):
        ang = math.radians(angle_deg)
        ca = math.cos(ang)
        sa = math.sin(ang)
        for _ in range(count):
            t = rng.uniform(0.0, math.tau)
            dist = math.sqrt(rng.random())
            lx = math.cos(t) * rx * dist
            ly = math.sin(t) * ry * dist
            px = cx + lx * ca - ly * sa
            py = cy + lx * sa + ly * ca
            rad = rng.uniform(r_min, r_max)
            alp = rng.uniform(a_min, a_max)
            self.circle(px, py, rad, col, alp)

    def vignette(self, col=(48, 28, 16), strength=0.42, rings=26):
        # Smooth warm corner darkening by darkening outside progressively smaller ellipses.
        cx = self.w * 0.5
        cy = self.h * 0.48
        r, g, b = col
        for k in range(rings):
            t = (k + 1) / rings
            rx = self.w * lerp(0.76, 0.46, t)
            ry = self.h * lerp(0.76, 0.46, t)
            a_step = strength * (1.0 - t * 0.45) / (rings * 0.46)
            a_int = int(clamp(a_step, 0.0, 0.25) * 256.0 + 0.5)
            if a_int <= 0:
                continue
            lr = self._get_lut(r, a_int)
            lg = self._get_lut(g, a_int)
            lb = self._get_lut(b, a_int)
            inv_ry2 = 1.0 / (ry * ry)
            for py in range(self.h):
                dy = py + 0.5 - cy
                u = 1.0 - dy * dy * inv_ry2
                row_off = py * self.w
                if u <= 0.0:
                    i0 = row_off
                    i1 = row_off + self.w
                    self.r[i0:i1] = self.r[i0:i1].translate(lr)
                    self.g[i0:i1] = self.g[i0:i1].translate(lg)
                    self.b[i0:i1] = self.b[i0:i1].translate(lb)
                else:
                    dx = rx * math.sqrt(u)
                    lx = int(cx - dx)
                    rx_i = int(cx + dx)
                    if lx > 0:
                        i0 = row_off
                        i1 = row_off + min(self.w, lx)
                        self.r[i0:i1] = self.r[i0:i1].translate(lr)
                        self.g[i0:i1] = self.g[i0:i1].translate(lg)
                        self.b[i0:i1] = self.b[i0:i1].translate(lb)
                    if rx_i < self.w:
                        i0 = row_off + max(0, rx_i)
                        i1 = row_off + self.w
                        self.r[i0:i1] = self.r[i0:i1].translate(lr)
                        self.g[i0:i1] = self.g[i0:i1].translate(lg)
                        self.b[i0:i1] = self.b[i0:i1].translate(lb)

    def to_png_bytes(self):
        # Downscale 2x via 2x2 box filter and write standard RGB PNG.
        ow, oh = self.out_w, self.out_h
        w2 = self.w
        rb, gb, bb = self.r, self.g, self.b
        raw = bytearray((ow * 3 + 1) * oh)
        out_stride = ow * 3 + 1
        for y in range(oh):
            r0 = (y * 2) * w2
            r1 = r0 + w2
            rr0, rr1 = rb[r0:r0 + w2], rb[r1:r1 + w2]
            gg0, gg1 = gb[r0:r0 + w2], gb[r1:r1 + w2]
            bb0, bb1 = bb[r0:r0 + w2], bb[r1:r1 + w2]
            dr = bytes((a + b + c + d + 2) >> 2 for a, b, c, d in zip(rr0[0::2], rr0[1::2], rr1[0::2], rr1[1::2]))
            dg = bytes((a + b + c + d + 2) >> 2 for a, b, c, d in zip(gg0[0::2], gg0[1::2], gg1[0::2], gg1[1::2]))
            db = bytes((a + b + c + d + 2) >> 2 for a, b, c, d in zip(bb0[0::2], bb0[1::2], bb1[0::2], bb1[1::2]))
            dst = y * out_stride
            raw[dst] = 0  # Filter type 0 (None)
            row_start = dst + 1
            row_end = dst + out_stride
            raw[row_start:row_end:3] = dr
            raw[row_start + 1:row_end:3] = dg
            raw[row_start + 2:row_end:3] = db

        def chunk(tag, data):
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

        ihdr = struct.pack(">IIBBBBB", ow, oh, 8, 2, 0, 0, 0)
        idat = zlib.compress(bytes(raw), 6)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


# ---------------------------------------------------------------------------
# Scene Drawing Functions
# ---------------------------------------------------------------------------

def draw_kitchen_background(cv):
    # Warm sunlit cream kitchen wall
    cv.vgrad(0, 0, 1024, 535, (244, 224, 189), (251, 239, 214))
    # Gentle sunlit warmth pool on left-center wall
    cv.radial_glow(295, 310, 420, 340, (255, 245, 214), 0.35, rings=14)
    # Subtle wallpaper vertical stripes in warm parchment
    for sx in range(24, 1024, 48):
        cv.rect(sx, 0, 14, 530, (236, 213, 177), 0.16)

    # Cozy tiled backsplash behind the counter (y = 530..706)
    cv.vgrad(0, 530, 1024, 176, (246, 237, 220), (235, 221, 198))
    tile_h = 34
    tile_w = 72
    grout = (206, 188, 162)
    for row_i, ty in enumerate(range(534, 704, tile_h)):
        cv.rect(0, ty, 1024, 2.2, grout, 0.42)
        off = (tile_w // 2) if (row_i % 2 == 1) else 0
        for tx in range(off, 1024, tile_w):
            cv.rect(tx, ty, 2.2, tile_h, grout, 0.36)
            # Subtle warm highlight along upper edge of each tile
            cv.rect(tx + 5, ty + 4, tile_w - 12, 3, (255, 250, 240), 0.28)

    # Wooden wainscot trim molding between wall and backsplash
    cv.rect(0, 520, 1024, 14, (204, 159, 111))
    cv.rect(0, 520, 1024, 3.5, (235, 198, 152))
    cv.rect(0, 532, 1024, 4, (148, 102, 62), 0.55)


def draw_window(cv):
    # Kitchen window on the upper-left wall with morning sky & garden view
    wx, wy, ww, wh = 62, 108, 256, 336

    # Soft shadow cast by window frame onto wall
    cv.rounded_rect(wx - 8, wy + 8, ww + 20, wh + 18, 12, (165, 132, 95), 0.24)

    # Morning sky outside window
    cv.vgrad(wx, wy, ww, wh, (176, 214, 229), (255, 231, 182))
    # Bright golden morning sun glow near lower-left of sky
    cv.radial_glow(wx + 78, wy + 228, 125, 110, (255, 246, 206), 0.72, rings=14)

    # Soft fluffy morning clouds
    cloud_col = (255, 249, 235)
    for cx, cy, rx, ry in [
        (wx + 165, wy + 86, 48, 22),
        (wx + 195, wy + 92, 38, 18),
        (wx + 132, wy + 94, 30, 16),
        (wx + 74, wy + 135, 42, 16),
        (wx + 104, wy + 138, 30, 13),
    ]:
        cv.ellipse(cx, cy, rx, ry, cloud_col, 0.85)

    # Distant garden greenery / rolling soft bushes
    cv.ellipse(wx + 65, wy + 322, 105, 62, (150, 184, 142), 0.92)
    cv.ellipse(wx + 205, wy + 332, 115, 72, (132, 170, 128), 0.95)
    cv.ellipse(wx + 145, wy + 345, 95, 52, (162, 194, 146), 0.85)

    # Subtle diagonal glass sheen streaks
    for sx in (wx + 24, wx + 136):
        cv.polygon(
            [(sx, wy + wh), (sx + 28, wy + wh), (sx + 88, wy), (sx + 60, wy)],
            (255, 252, 242),
            0.16,
        )

    # Inner shadow inside window recess
    cv.rect(wx, wy, ww, 8, (148, 118, 86), 0.25)
    cv.rect(wx, wy, 8, wh, (148, 118, 86), 0.22)

    # Window muntins (wooden crossbars dividing 2x2 panes)
    frame_dark = (176, 132, 86)
    frame_mid = (212, 168, 118)
    frame_hi = (238, 204, 158)
    mx = wx + ww * 0.5
    my = wy + wh * 0.48
    cv.rect(mx - 6, wy, 12, wh, frame_mid)
    cv.rect(mx - 6, wy, 3, wh, frame_hi)
    cv.rect(mx + 4, wy, 2.5, wh, frame_dark, 0.7)

    cv.rect(wx, my - 6, ww, 12, frame_mid)
    cv.rect(wx, my - 6, ww, 3, frame_hi)
    cv.rect(wx, my + 4, ww, 2.5, frame_dark, 0.7)

    # Outer wooden window casing
    bw = 16
    cv.rounded_rect(wx - bw, wy - bw, ww + bw * 2, bw + 2, 5, frame_mid)
    cv.rounded_rect(wx - bw, wy - bw, ww + bw * 2, 4, 3, frame_hi)
    cv.rect(wx - bw, wy - 4, bw, wh + 8, frame_mid)
    cv.rect(wx - bw, wy - 4, 4, wh + 8, frame_hi)
    cv.rect(wx + ww, wy - 4, bw, wh + 8, frame_mid)
    cv.rect(wx + ww + bw - 4, wy - 4, 4, wh + 8, frame_dark, 0.7)

    # Cozy window sill
    cv.rounded_rect(wx - 28, wy + wh, ww + 56, 24, 6, frame_mid)
    cv.rounded_rect(wx - 28, wy + wh, ww + 56, 6, 4, frame_hi)
    cv.rect(wx - 24, wy + wh + 21, ww + 48, 6, (148, 108, 70), 0.45)

    # Tiny potted herb on the windowsill
    px, py = wx + 56, wy + wh - 2
    cv.soft_shadow(px, py + 2, 26, 6, (105, 72, 44), 0.30, rings=6)
    # Leaves
    for ang, lx, ly, rx, ry, col in [
        (-40, px - 14, py - 46, 15, 7, (106, 154, 102)),
        (35, px + 15, py - 45, 15, 7, (118, 168, 110)),
        (-12, px - 6, py - 56, 13, 7, (128, 178, 118)),
        (16, px + 8, py - 58, 14, 7, (112, 162, 106)),
        (0, px, py - 66, 9, 12, (138, 188, 124)),
    ]:
        cv.rot_ellipse(lx, ly, rx, ry, ang, col)
    # Terracotta pot
    cv.polygon(
        [(px - 19, py - 34), (px + 19, py - 34), (px + 14, py), (px - 14, py)],
        (196, 112, 76),
    )
    cv.polygon(
        [(px - 19, py - 34), (px - 6, py - 34), (px - 4, py), (px - 14, py)],
        (218, 136, 98),
        0.55,
    )
    cv.rounded_rect(px - 22, py - 40, 44, 9, 3, (208, 122, 84))
    cv.rounded_rect(px - 22, py - 40, 44, 3, 2, (230, 154, 114), 0.7)


def draw_bunting(cv):
    # Festive fabric bunting draped across the upper kitchen wall
    colors = [
        (214, 116, 86),   # terracotta
        (132, 182, 158),  # sage mint
        (232, 182, 86),   # warm mustard
        (132, 166, 186),  # dusty blue
        (246, 232, 206),  # warm cream
    ]
    # Two graceful sagging garlands: left-to-center and center-to-right
    garlands = [
        ((-10, 26), (256, 118), (528, 36), 9),
        ((508, 36), (768, 116), (1034, 24), 9),
    ]
    for p0, pm, p2, count in garlands:
        # Compute quadratic Bezier points along twine
        pts = []
        steps = 40
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = mt * mt * p0[0] + 2 * mt * t * pm[0] + t * t * p2[0]
            y = mt * mt * p0[1] + 2 * mt * t * pm[1] + t * t * p2[1]
            pts.append((x, y))

        # Draw pennants hanging from the curve
        for k in range(count):
            t0 = (k + 0.14) / count
            t1 = (k + 0.86) / count
            tm = 0.5 * (t0 + t1)

            def qpt(t):
                mt = 1.0 - t
                return (
                    mt * mt * p0[0] + 2 * mt * t * pm[0] + t * t * p2[0],
                    mt * mt * p0[1] + 2 * mt * t * pm[1] + t * t * p2[1],
                )

            ax, ay = qpt(t0)
            bx, by = qpt(t1)
            mx, my = qpt(tm)
            # Perpendicular downward tip
            dx, dy = bx - ax, by - ay
            dist = max(1.0, math.hypot(dx, dy))
            nx, ny = -dy / dist, dx / dist
            if ny < 0:
                nx, ny = -nx, -ny
            plen = 44
            tx, ty = mx + nx * plen, my + ny * plen

            # Soft shadow on wall
            cv.polygon([(ax + 3, ay + 5), (bx + 3, by + 5), (tx + 4, ty + 6)], (162, 130, 96), 0.22)
            col = colors[k % len(colors)]
            cv.polygon([(ax, ay), (bx, by), (tx, ty)], col)
            # Subtle lighter left facet for folded cloth charm
            hi = lerp_col(col, (255, 250, 240), 0.22)
            cv.polygon([(ax, ay), (mx, my), (tx, ty)], hi, 0.45)

        # Twine string on top
        cv.polyline(pts, 3.2, (132, 98, 68))
        cv.polyline([(x, y - 0.8) for x, y in pts], 1.2, (186, 150, 112), 0.7)


def draw_hanging_utensils(cv):
    # Cozy wooden utensil rail on the right background wall
    rx, ry, rw = 716, 212, 248
    # Rail shadow
    cv.rounded_rect(rx + 4, ry + 6, rw, 22, 6, (158, 124, 88), 0.24)
    # Wooden rail bar
    cv.rounded_rect_vgrad(rx, ry, rw, 22, 6, (194, 144, 94), (156, 108, 66))
    cv.rounded_rect(rx + 4, ry + 2, rw - 8, 4, 2, (226, 184, 134), 0.6)

    pegs = [748, 816, 886, 940]
    # 1. Hanging wooden spoon at x = 748
    ux = pegs[0]
    cv.segment(ux + 3, ry + 24, ux + 3, ry + 152, 8, (158, 126, 92), 0.22)
    cv.ellipse(ux + 4, ry + 178, 22, 30, (158, 126, 92), 0.22)
    cv.segment(ux, ry + 22, ux, ry + 150, 9, (196, 142, 88))
    cv.segment(ux - 2, ry + 24, ux - 2, ry + 148, 3, (226, 178, 124), 0.65)
    cv.ellipse(ux, ry + 175, 22, 31, (190, 134, 82))
    cv.ellipse(ux - 3, ry + 172, 14, 22, (166, 110, 62), 0.55)
    cv.circle(ux, ry + 28, 3, (246, 234, 210))

    # 2. Hanging wire balloon whisk at x = 816
    ux = pegs[1]
    # Shadow
    cv.segment(ux + 3, ry + 24, ux + 3, ry + 104, 11, (158, 126, 92), 0.20)
    # Whisk wire loops
    wire_col = (128, 138, 142)
    wire_hi = (182, 192, 196)
    for dx_w in (-18, -10, 0, 10, 18):
        pts = [
            (ux, ry + 100),
            (ux + dx_w * 0.7, ry + 132),
            (ux + dx_w, ry + 162),
            (ux + dx_w * 0.5, ry + 188),
            (ux, ry + 194),
        ]
        cv.polyline(pts, 2.4, wire_col)
        cv.polyline([(px - 0.8, py) for px, py in pts], 1.0, wire_hi, 0.55)
    # Handle
    cv.rounded_rect_vgrad(ux - 7, ry + 26, 14, 78, 6, (132, 174, 158), (94, 134, 120))
    cv.rect(ux - 4, ry + 32, 3, 66, (172, 212, 196), 0.55)
    cv.arc(ux, ry + 22, 5, 6, 180, 360, 2.5, wire_col)

    # 3. Hanging small copper saucepan / skillet at x = 886
    ux = pegs[2]
    cv.circle(ux + 5, ry + 148, 38, (158, 126, 92), 0.22)
    cv.segment(ux, ry + 22, ux, ry + 114, 10, (124, 96, 74))
    cv.segment(ux - 2, ry + 26, ux - 2, ry + 110, 3, (176, 142, 112), 0.6)
    cv.circle(ux, ry + 144, 38, (186, 110, 68))
    cv.circle(ux, ry + 144, 33, (206, 128, 82))
    cv.circle(ux - 4, ry + 140, 26, (224, 152, 104), 0.55)
    cv.arc(ux - 6, ry + 138, 22, 22, 200, 275, 4.0, (248, 206, 166), 0.55)
    cv.circle(ux, ry + 28, 3, (246, 234, 210))

    # 4. Hanging cream spatula at x = 940
    ux = pegs[3]
    cv.segment(ux + 3, ry + 24, ux + 3, ry + 140, 8, (158, 126, 92), 0.20)
    cv.segment(ux, ry + 24, ux, ry + 132, 8, (194, 146, 96))
    cv.rounded_rect(ux - 14, ry + 128, 28, 42, 6, (244, 234, 216))
    cv.rounded_rect(ux - 12, ry + 130, 10, 38, 4, (255, 250, 242), 0.6)
    cv.rect(ux - 14, ry + 126, 28, 5, (150, 162, 166))

    # Brass/wooden pegs on top of rail
    for px in pegs:
        cv.circle(px, ry + 11, 5.5, (118, 78, 46))
        cv.circle(px - 1, ry + 10, 4.2, (222, 182, 116))
        cv.circle(px - 2, ry + 9, 1.8, (252, 234, 188))


def draw_sunbeams(cv):
    # Soft golden morning light shafts streaming from the window across the kitchen
    beams = [
        ([(80, 120), (318, 120), (745, 760), (385, 760)], (255, 245, 205), 0.13),
        ([(110, 180), (296, 180), (650, 740), (430, 740)], (255, 248, 216), 0.09),
        ([(70, 260), (225, 260), (500, 745), (275, 745)], (255, 242, 198), 0.08),
    ]
    for pts, col, alp in beams:
        cv.polygon(pts, col, alp)


def draw_wooden_counter(cv, rng):
    # Top honey-oak counter surface (y = 702..866)
    cv.vgrad(0, 702, 1024, 164, (194, 134, 78), (218, 158, 100))

    # Subtle sunlit warmth on counter from left window
    cv.radial_glow(390, 775, 340, 90, (248, 206, 148), 0.25, rings=10)

    # Subtle wood grain streaks & plank seams
    for gy in range(708, 864, 9):
        col = (168, 110, 62) if (gy % 18 == 0) else (232, 178, 122)
        alp = 0.16 if (gy % 18 == 0) else 0.12
        cv.rect(0, gy, 1024, 2.2, col, alp)
    # Gentle horizontal grain waves
    for _ in range(28):
        gx = rng.uniform(0, 880)
        gy = rng.uniform(708, 858)
        gw = rng.uniform(80, 240)
        cv.ellipse(gx + gw * 0.5, gy, gw * 0.5, rng.uniform(1.2, 2.8), (156, 98, 52), 0.15)

    # Back wall contact shadow along countertop edge
    cv.vgrad(0, 702, 1024, 14, (124, 78, 42), (194, 134, 78), 0.45)

    # Counter front bullnose edge (y = 864..898)
    cv.vgrad(0, 864, 1024, 34, (186, 124, 70), (144, 88, 46))
    cv.rect(0, 864, 1024, 4, (238, 188, 132), 0.72)
    cv.rect(0, 896, 1024, 8, (88, 52, 28), 0.48)

    # Lower cozy sage-cream kitchen cabinetry (y = 900..1024)
    cv.vgrad(0, 900, 1024, 124, (214, 200, 176), (194, 178, 152))
    # Shaker cabinet door frames
    for dx in (24, 358, 692):
        cv.rounded_rect(dx, 918, 308, 106, 6, (182, 166, 142), 0.55)
        cv.rounded_rect(dx + 14, 932, 280, 92, 4, (206, 192, 168))
        cv.rect(dx + 14, 932, 280, 3, (162, 146, 124), 0.45)
    # Brass cabinet knobs
    for kx in (306, 384, 718):
        cv.circle(kx + 2, 962, 10, (126, 108, 86), 0.35)
        cv.circle(kx, 959, 9.5, (198, 156, 86))
        cv.circle(kx - 2, 956, 4.5, (242, 214, 148), 0.8)


def draw_flour_cloud_back(cv, rng):
    # Billowy translucent white flour dust cloud poofing up behind the torn bag
    puffs = [
        (256, 646, 84, 62, 0.28),
        (312, 608, 76, 56, 0.24),
        (218, 594, 64, 52, 0.20),
        (358, 566, 62, 48, 0.18),
        (285, 548, 56, 44, 0.16),
        (195, 648, 62, 48, 0.22),
        (372, 642, 72, 54, 0.22),
        (418, 604, 54, 42, 0.13),
    ]
    for cx, cy, rx, ry, a in puffs:
        cv.radial_glow(cx, cy, rx, ry, (254, 251, 245), a, rings=10, power=1.35)
    # Soft drifting flour puffs
    cv.speckle(rng, 295, 590, 115, 78, 32, 3.0, 12.0, (255, 252, 246), 0.12, 0.34)


def draw_flour_bag_and_spill(cv, rng):
    # Soft contact shadows on counter for flour bag and spilled pile
    cv.soft_shadow(205, 768, 126, 36, (92, 56, 30), 0.34, rings=10)
    cv.soft_shadow(335, 788, 138, 34, (96, 60, 32), 0.24, rings=10)

    # Background portion of spilled flour pile
    cv.ellipse(326, 774, 126, 34, (238, 231, 218))
    cv.ellipse(314, 764, 102, 32, (250, 246, 238))
    cv.ellipse(294, 756, 72, 28, (255, 253, 248))

    # Tipped-over torn flour sack (centered around x=196, y=714, tilted ~36 deg)
    # Build sack using rotated ellipses + folded corner ears
    bx, by = 194, 712
    ang = -24.0  # tilted down-right toward the spill

    # Rear corner ear of kraft paper sack
    cv.polygon(
        [(98, 690), (132, 650), (156, 678), (118, 722)],
        (216, 198, 168),
    )
    cv.polygon(
        [(106, 742), (144, 764), (170, 738), (122, 718)],
        (194, 174, 144),
    )

    # Main plump sack body
    cv.rot_ellipse_vgrad(bx, by, 86, 56, ang, (242, 231, 208), (206, 188, 158))
    # Soft sunlit upper highlight along bag belly
    cv.rot_ellipse(bx - 12, by - 18, 64, 24, ang, (252, 245, 230), 0.62)
    # Lower crease shadow
    cv.rot_ellipse(bx + 6, by + 26, 72, 20, ang, (178, 156, 126), 0.42)

    # Vintage red & slate-blue bakery stripes wrapped across the sack
    ca = math.cos(math.radians(ang))
    sa = math.sin(math.radians(ang))

    def bag_pt(lx, ly):
        return (bx + lx * ca - ly * sa, by + lx * sa + ly * ca)

    # Helper to draw a stripe along local x = lx0..lx1
    def bag_stripe(lx0, lx1, col, alpha=0.88):
        pts = [
            bag_pt(lx0, -45),
            bag_pt(lx1, -45),
            bag_pt(lx1, 44),
            bag_pt(lx0, 44),
        ]
        cv.polygon(pts, col, alpha)

    bag_stripe(-54, -44, (198, 88, 72), 0.85)
    bag_stripe(-40, -35, (76, 114, 128), 0.80)
    bag_stripe(26, 31, (76, 114, 128), 0.80)
    bag_stripe(35, 45, (198, 88, 72), 0.85)

    # Tiny wheat emblem & clean vector "FLOUR" text tilted along bag
    label_col = (156, 66, 54)
    # Small wheat grains above letters
    for wx_l in (-14, -6, 2, 10):
        px, py = bag_pt(wx_l, -22)
        cv.rot_ellipse(px, py, 4.5, 2.2, ang - 32, (196, 146, 68))
        px2, py2 = bag_pt(wx_l + 2, -16)
        cv.rot_ellipse(px2, py2, 4.5, 2.2, ang + 28, (196, 146, 68))
    cv.segment(*bag_pt(-22, -19), *bag_pt(18, -19), 2.0, (186, 134, 58))

    # Crisp geometric vector letters "FLOUR" in local bag coordinates
    glyphs = {
        "F": [((-3, -8), (-3, 8)), ((-3, -8), (3, -8)), ((-3, 0), (2, 0))],
        "L": [((-3, -8), (-3, 8)), ((-3, 8), (3, 8))],
        "O": [
            ((-3, -8), (3, -8)),
            ((3, -8), (3, 8)),
            ((3, 8), (-3, 8)),
            ((-3, 8), (-3, -8)),
        ],
        "U": [((-3, -8), (-3, 8)), ((-3, 8), (3, 8)), ((3, 8), (3, -8))],
        "R": [
            ((-3, -8), (-3, 8)),
            ((-3, -8), (3, -8)),
            ((3, -8), (3, 0)),
            ((3, 0), (-3, 0)),
            ((0, 0), (3, 8)),
        ],
    }
    word = "FLOUR"
    for idx, ch in enumerate(word):
        cx_l = -26 + idx * 11.5
        for p_a, p_b in glyphs[ch]:
            cv.segment(
                *bag_pt(cx_l + p_a[0], 6 + p_a[1]),
                *bag_pt(cx_l + p_b[0], 6 + p_b[1]),
                2.5,
                label_col,
            )

    # Dark torn open mouth on right end of sack
    mouth_cx, mouth_cy = bag_pt(72, 2)
    cv.rot_ellipse(mouth_cx, mouth_cy, 18, 44, ang + 6, (124, 104, 84))
    # Jagged ripped kraft paper flaps around the tear
    flaps = [
        [bag_pt(56, -42), bag_pt(84, -34), bag_pt(68, -14), bag_pt(50, -22)],
        [bag_pt(58, -16), bag_pt(88, -6), bag_pt(74, 12), bag_pt(56, 2)],
        [bag_pt(54, 16), bag_pt(82, 28), bag_pt(64, 44), bag_pt(46, 30)],
    ]
    for flap in flaps:
        cv.polygon(flap, (232, 218, 194))
        cv.polyline(flap + [flap[0]], 1.6, (186, 168, 140), 0.7)

    # White flour bursting out of the torn opening into the foreground mound
    for fx, fy, rx, ry, col in [
        (266, 738, 36, 28, (254, 251, 246)),
        (292, 756, 54, 30, (252, 249, 242)),
        (332, 772, 66, 26, (250, 246, 238)),
        (378, 784, 58, 20, (246, 241, 232)),
        (252, 766, 44, 20, (244, 238, 228)),
        (308, 746, 34, 18, (255, 254, 250)),
    ]:
        cv.ellipse(fx, fy, rx, ry, col)

    # Subtle shading creases in the flour pile
    cv.arc(312, 774, 46, 14, 15, 165, 3.0, (224, 215, 200), 0.55)
    cv.arc(366, 788, 34, 10, 10, 150, 2.5, (224, 215, 200), 0.45)

    # Flour dust smudges directly on the torn sack
    cv.radial_glow(244, 718, 36, 28, (255, 253, 248), 0.48, rings=8)
    cv.speckle(rng, 326, 786, 155, 42, 75, 1.5, 5.5, (255, 253, 248), 0.55, 0.95)


def draw_bowl_and_rolling_pin(cv, rng):
    # Cozy ceramic mixing bowl on the right side of the counter
    bx, by = 852, 732
    cv.soft_shadow(bx, by + 48, 78, 22, (88, 52, 28), 0.34, rings=10)

    # Small wooden mixing spoon resting inside the bowl, handle poking up-right
    cv.segment(bx + 18, by - 14, bx + 78, by - 96, 11, (194, 140, 86))
    cv.segment(bx + 16, by - 16, bx + 75, by - 98, 3.5, (228, 182, 128), 0.65)
    cv.circle(bx + 78, by - 96, 6, (194, 140, 86))

    # Bowl exterior (dusty stoneware blue with warm shading)
    cv.ellipse(bx, by + 10, 74, 46, (88, 124, 140))
    cv.ellipse(bx - 6, by + 6, 66, 40, (108, 146, 162))
    # Ceramic foot ring at base
    cv.rounded_rect(bx - 34, by + 44, 68, 12, 5, (78, 110, 124))
    # Decorative cream horizontal stripe band around bowl
    cv.arc(bx, by + 12, 68, 28, 18, 162, 9.0, (242, 232, 212), 0.92)
    cv.arc(bx, by + 22, 62, 24, 24, 156, 3.2, (206, 118, 86), 0.82)

    # Cut top cleanly with bowl rim & creamy interior
    cv.ellipse(bx, by - 14, 74, 23, (238, 228, 210))
    cv.ellipse(bx, by - 12, 66, 18, (220, 206, 184))
    cv.ellipse(bx, by - 10, 56, 14, (248, 242, 230))
    # Flour smudge & tiny dough puff inside bowl
    cv.ellipse(bx - 12, by - 10, 34, 9, (255, 253, 248), 0.85)
    cv.radial_glow(bx - 42, by - 4, 24, 14, (255, 253, 248), 0.45, rings=6)

    # Gloss highlight on ceramic bowl
    cv.rot_ellipse(bx - 40, by + 14, 10, 22, -20, (226, 240, 246), 0.32)

    # Wooden rolling pin resting diagonally in front-right counter
    px, py = 768, 816
    ang = -11.0
    ca = math.cos(math.radians(ang))
    sa = math.sin(math.radians(ang))

    def pin_pt(lx, ly):
        return (px + lx * ca - ly * sa, py + lx * sa + ly * ca)

    # Shadow under rolling pin
    cv.rot_ellipse(px + 4, py + 14, 108, 18, ang, (88, 52, 26), 0.30)
    cv.rot_ellipse(px + 4, py + 15, 96, 13, ang, (74, 42, 20), 0.24)

    # Left and right handles (turned darker beechwood)
    cv.segment(*pin_pt(-114, 0), *pin_pt(-74, 0), 15, (176, 118, 66))
    cv.segment(*pin_pt(-114, -3), *pin_pt(-76, -3), 4, (218, 166, 112), 0.65)
    cv.circle(*pin_pt(-115, 0), 8.5, (164, 108, 58))

    cv.segment(*pin_pt(74, 0), *pin_pt(114, 0), 15, (176, 118, 66))
    cv.segment(*pin_pt(76, -3), *pin_pt(114, -3), 4, (218, 166, 112), 0.65)
    cv.circle(*pin_pt(115, 0), 8.5, (164, 108, 58))

    # Main beechwood barrel
    cv.segment(*pin_pt(-74, 0), *pin_pt(74, 0), 34, (214, 158, 98), cap=False)
    cv.rot_ellipse(*pin_pt(-74, 0), 7, 17, ang, (182, 126, 72))
    cv.rot_ellipse(*pin_pt(74, 0), 7, 17, ang, (226, 174, 116))
    # Top highlight and bottom shading on barrel
    cv.segment(*pin_pt(-72, -8), *pin_pt(72, -8), 9, (242, 198, 142), 0.72, cap=False)
    cv.segment(*pin_pt(-72, 10), *pin_pt(72, 10), 8, (162, 106, 56), 0.52, cap=False)

    # Powdery white flour dusting across the middle of the rolling pin
    cv.radial_glow(px - 8, py - 3, 46, 15, (255, 253, 248), 0.62, rings=8)
    cv.speckle(rng, px, py + 4, 86, 22, 34, 1.2, 3.8, (255, 253, 248), 0.45, 0.88, ang)


def draw_robot(cv, rng):
    cx = 512

    # Grounded soft shadow on counter under the robot
    cv.soft_shadow(cx, 804, 116, 28, (76, 46, 24), 0.36, rings=12)

    # --- Stubby rounded robot feet / boots ---
    for side in (-1, 1):
        fx = cx + side * 46
        fy = 776
        # Ankle joint
        cv.rounded_rect(fx - 13, fy - 24, 26, 24, 6, (88, 104, 108))
        cv.rect(fx - 8, fy - 22, 6, 20, (132, 150, 154), 0.5)
        # Boot foot
        cv.ellipse(fx + side * 4, fy + 8, 32, 20, (74, 90, 94))
        cv.ellipse(fx + side * 2, fy + 3, 28, 15, (104, 124, 126))
        cv.ellipse(fx - 4 + side * 2, fy - 2, 16, 6, (162, 184, 184), 0.55)
        # Mint ankle collar
        cv.rounded_rect(fx - 18, fy - 12, 36, 10, 4, (114, 186, 162))
    # Flour dusted on the robot's left foot (standing right beside the spill!)
    cv.radial_glow(cx - 52, 782, 24, 13, (255, 253, 248), 0.65, rings=7)

    # --- Raised small articulated arms holding up the sourdough loaf ---
    arm_base = (116, 190, 166)
    arm_hi = (164, 224, 202)
    arm_sh = (76, 138, 118)
    joint_dark = (84, 102, 106)
    joint_mid = (122, 142, 144)

    for side in (-1, 1):
        sh_x, sh_y = cx + side * 86, 622
        el_x, el_y = cx + side * 124, 526
        wr_x, wr_y = cx + side * 98, 412

        # Shoulder socket
        cv.circle(sh_x, sh_y, 22, joint_dark)
        cv.circle(sh_x - 3, sh_y - 3, 16, joint_mid)
        cv.circle(sh_x - 6, sh_y - 6, 6, (176, 198, 198), 0.6)

        # Upper arm
        cv.segment(sh_x, sh_y, el_x, el_y, 32, arm_sh)
        cv.segment(sh_x - 2, sh_y - 2, el_x - 2, el_y - 2, 26, arm_base)
        cv.segment(sh_x - 6, sh_y - 5, el_x - 6, el_y - 5, 10, arm_hi, 0.55)

        # Elbow joint
        cv.circle(el_x, el_y, 17, joint_dark)
        cv.circle(el_x - 2, el_y - 2, 12, joint_mid)

        # Forearm reaching proudly upward to cradle the loaf
        cv.segment(el_x, el_y, wr_x, wr_y, 28, arm_sh)
        cv.segment(el_x - 2, el_y - 2, wr_x - 2, wr_y - 2, 23, arm_base)
        cv.segment(el_x - 5, el_y - 4, wr_x - 5, wr_y - 4, 8, arm_hi, 0.55)

        # Wrist cuff
        cv.rot_ellipse(wr_x, wr_y + 10, 17, 9, side * 18, joint_dark)
        cv.rot_ellipse(wr_x - 1, wr_y + 9, 14, 6, side * 18, joint_mid)

        # Cute rounded mitten / robot clamp hands cradling the bottom of the loaf
        cv.circle(wr_x - side * 8, wr_y - 6, 18, joint_dark)
        cv.circle(wr_x - side * 10, wr_y - 8, 14, joint_mid)
        cv.circle(wr_x + side * 10, wr_y - 2, 13, joint_dark)
        cv.circle(wr_x + side * 9, wr_y - 4, 9, joint_mid)
        # Flour dusted onto little hands
        cv.radial_glow(wr_x - side * 4, wr_y - 8, 16, 12, (255, 253, 248), 0.55, rings=5)

    # --- Round Mint-Green Torso ---
    # Subtle warm outline/shadow rim
    cv.rounded_rect(cx - 94, 594, 188, 174, 76, (66, 122, 104))
    # Main torso gradient
    cv.rounded_rect_vgrad(cx - 90, 597, 180, 168, 72, (134, 204, 180), (88, 156, 134))
    # Soft sunlit upper-left sheen on mint body
    cv.rot_ellipse(cx - 42, 646, 36, 56, -12, (176, 230, 210), 0.45)
    # Warm bounce-light on lower-right side
    cv.rot_ellipse(cx + 52, 704, 24, 44, 14, (148, 206, 184), 0.22)

    # --- White Kitchen Apron dusted with flour ---
    # Apron tie bows peeking out on left and right waist
    for side in (-1, 1):
        bx = cx + side * 90
        by = 668
        cv.rot_ellipse(bx + side * 12, by - 4, 16, 9, side * -22, (238, 232, 222))
        cv.rot_ellipse(bx + side * 11, by - 6, 12, 6, side * -22, (252, 249, 242))
        cv.segment(bx + side * 4, by, bx + side * 18, by + 24, 7, (234, 228, 218))
        cv.segment(bx + side * 3, by, bx + side * 17, by + 23, 4, (252, 249, 242))

    # Apron neck strap looping over shoulders
    cv.arc(cx, 608, 42, 24, 188, 352, 8.5, (236, 230, 220))
    cv.arc(cx, 608, 42, 24, 192, 348, 5.0, (252, 249, 242))

    # Apron shadow on mint body
    cv.polygon(
        [
            (cx - 52, 616),
            (cx + 52, 616),
            (cx + 88, 742),
            (cx + 70, 766),
            (cx - 70, 766),
            (cx - 88, 742),
        ],
        (64, 114, 98),
        0.35,
    )
    # Apron main white cloth (bib + gently flared skirt)
    apron_pts = [
        (cx - 48, 614),
        (cx + 48, 614),
        (cx + 54, 658),
        (cx + 82, 672),
        (cx + 86, 738),
        (cx + 66, 760),
        (cx - 66, 760),
        (cx - 86, 738),
        (cx - 82, 672),
        (cx - 54, 658),
    ]
    cv.polygon(apron_pts, (248, 244, 236))
    # Subtle soft shading on right half of apron & bottom hem fold
    cv.polygon(
        [
            (cx + 12, 614),
            (cx + 48, 614),
            (cx + 54, 658),
            (cx + 82, 672),
            (cx + 86, 738),
            (cx + 66, 760),
            (cx + 18, 760),
        ],
        (228, 221, 210),
        0.55,
    )
    # Apron waist seam ribbon
    cv.rounded_rect(cx - 82, 662, 164, 11, 5, (238, 232, 222))
    cv.rounded_rect(cx - 80, 664, 160, 4, 2, (255, 253, 248), 0.75)

    # Cute front pocket on apron
    cv.rounded_rect(cx - 38, 688, 76, 48, 12, (224, 217, 206))
    cv.rounded_rect(cx - 36, 686, 72, 46, 11, (246, 241, 232))
    cv.rect(cx - 34, 688, 68, 3, (218, 210, 198))
    # Cute little stitched detail / heart or wheat button on apron bib
    cv.circle(cx, 638, 8, (226, 134, 112), 0.72)
    cv.circle(cx - 2, 636, 3, (248, 186, 168), 0.65)

    # Generous flour smudges & dust speckles across the apron
    for fx, fy, rx, ry, a in [
        (cx - 36, 718, 34, 24, 0.75),
        (cx + 28, 730, 30, 20, 0.65),
        (cx - 18, 652, 26, 18, 0.58),
        (cx + 42, 688, 24, 18, 0.52),
    ]:
        cv.radial_glow(fx, fy, rx, ry, (255, 254, 250), a, rings=7)
    cv.speckle(rng, cx, 702, 74, 52, 55, 1.5, 4.8, (255, 254, 250), 0.45, 0.92)

    # --- Ribbed metallic neck ---
    cv.rounded_rect(cx - 28, 574, 56, 36, 8, (76, 94, 98))
    for ny in (582, 591, 600):
        cv.rounded_rect(cx - 31, ny, 62, 6, 3, (112, 132, 136))
        cv.rect(cx - 22, ny + 1, 24, 2, (164, 184, 186), 0.6)

    # --- Cute little tilted antenna on top-left of head (visible beside loaf) ---
    ant_base = (cx - 72, 424)
    ant_tip = (cx - 102, 376)
    cv.circle(ant_base[0], ant_base[1], 13, (88, 108, 110))
    cv.segment(ant_base[0], ant_base[1], ant_tip[0], ant_tip[1], 6.5, (92, 112, 114))
    cv.segment(ant_base[0] - 1, ant_base[1], ant_tip[0] - 1, ant_tip[1], 2.2, (158, 180, 180), 0.7)
    # Warm glowing amber antenna bobble
    cv.radial_glow(ant_tip[0], ant_tip[1], 24, 24, (255, 198, 78), 0.45, rings=8)
    cv.circle(ant_tip[0], ant_tip[1], 11.5, (238, 152, 42))
    cv.circle(ant_tip[0] - 2, ant_tip[1] - 2, 7.5, (255, 214, 106))
    cv.circle(ant_tip[0] - 4, ant_tip[1] - 4, 3.2, (255, 248, 220))

    # --- Cute round ear-bolts on sides of head ---
    for side in (-1, 1):
        ex = cx + side * 116
        ey = 508
        cv.rounded_rect(ex - 14, ey - 24, 28, 48, 12, (74, 104, 100))
        cv.rounded_rect(ex - 11, ey - 20, 22, 40, 10, (116, 154, 146))
        cv.circle(ex + side * 4, ey, 9, (214, 168, 92))
        cv.circle(ex + side * 4 - 2, ey - 2, 4, (246, 218, 154), 0.8)

    # --- Big Round Mint-Green Robot Head ---
    hx, hy, hw, hh = cx - 114, 412, 228, 184
    # Outer rim / subtle shadow
    cv.rounded_rect(hx - 4, hy - 3, hw + 8, hh + 7, 74, (64, 118, 100))
    # Main head gradient
    cv.rounded_rect_vgrad(hx, hy, hw, hh, 70, (146, 214, 190), (92, 162, 140))
    # Sunlit curved crown highlight on top-left of head
    cv.rot_ellipse(cx - 46, hy + 28, 56, 22, -14, (194, 238, 222), 0.55)
    # Soft dark chin shadow
    cv.ellipse(cx, hy + hh - 6, 76, 14, (64, 116, 100), 0.35)

    # --- Dark Charcoal-Teal Rounded Faceplate / Visor ---
    fx, fy, fw, fh = cx - 88, 444, 176, 126
    # Inset bezel
    cv.rounded_rect(fx - 5, fy - 5, fw + 10, fh + 10, 48, (72, 124, 108))
    cv.rounded_rect_vgrad(fx, fy, fw, fh, 44, (44, 58, 62), (32, 44, 48))
    # Soft glossy glass reflection on upper visor
    cv.rot_ellipse(cx - 38, fy + 20, 46, 12, -10, (112, 144, 148), 0.22)

    # --- Expressive Glowing Amber Eyes ---
    # Left eye: ONE BIG GLOWING AMBER EYE SQUINTING HAPPILY
    lex, ley = cx - 42, 502
    cv.radial_glow(lex, ley, 46, 42, (255, 176, 46), 0.42, rings=12)
    cv.circle(lex, ley, 24, (248, 160, 34))
    cv.circle(lex, ley - 1, 20, (255, 194, 64))
    cv.circle(lex - 2, ley - 3, 14, (255, 228, 122))
    # Bright specular sparkle
    cv.circle(lex - 7, ley - 8, 5.5, (255, 252, 236))
    cv.circle(lex + 7, ley - 4, 2.4, (255, 248, 224), 0.85)
    # Happy bottom squint cheek-lid pushing up warmly into the bottom of the eye!
    cv.ellipse(lex, ley + 24, 30, 16, (36, 48, 52))
    cv.arc(lex, ley + 22, 24, 13, 202, 338, 3.2, (255, 198, 72), 0.72)

    # Right eye: HAPPY GLOWING AMBER ARC (joyful closed winking/smiling eye)
    rex, rey = cx + 44, 508
    cv.radial_glow(rex, rey - 6, 40, 32, (255, 178, 48), 0.36, rings=10)
    cv.arc(rex, rey + 4, 23, 22, 202, 338, 11.5, (246, 158, 34))
    cv.arc(rex, rey + 4, 23, 22, 204, 336, 7.0, (255, 204, 78))
    cv.arc(rex, rey + 4, 23, 22, 208, 332, 3.0, (255, 242, 178))

    # --- Rosy Cheeks ---
    cv.radial_glow(cx - 62, 534, 23, 14, (246, 128, 122), 0.58, rings=9)
    cv.radial_glow(cx + 62, 534, 23, 14, (246, 128, 122), 0.58, rings=9)

    # --- Earnest Little Proud Smile ---
    cv.arc(cx, 526, 16, 13, 24, 156, 4.8, (255, 196, 78))
    cv.arc(cx, 526, 16, 13, 28, 152, 2.2, (255, 238, 176))

    # --- Flour Handprints and White Splodges on Robot's Face & Head ---
    # 1. Fluffy flour splodge draped across upper-right crown of head
    for sx, sy, rx, ry, ang, a in [
        (cx + 62, 426, 40, 20, 18, 0.94),
        (cx + 84, 444, 28, 16, 36, 0.92),
        (cx + 40, 418, 24, 13, 6, 0.88),
        (cx + 96, 462, 18, 14, 52, 0.82),
        (cx + 58, 442, 22, 12, 12, 0.72),
    ]:
        cv.rot_ellipse(sx, sy, rx, ry, ang, (252, 249, 242), a)
    cv.radial_glow(cx + 68, 434, 52, 30, (255, 253, 248), 0.42, rings=7)

    # 2. Distinct white FLOUR HANDPRINT smudged on the left cheek / visor edge!
    # Like the little robot wiped its face with a flour-covered mitten-hand
    hpx, hpy = cx - 78, 536
    # Soft powdery halo behind handprint
    cv.radial_glow(hpx, hpy - 4, 34, 30, (255, 253, 248), 0.35, rings=6)
    # Palm print
    cv.rot_ellipse(hpx, hpy + 6, 15, 13, -18, (252, 249, 243), 0.88)
    # Four cute splayed stubby fingers reaching up-left/up-right
    fingers = [
        (hpx - 15, hpy - 2, 5.2, 10.5, -52),   # thumb
        (hpx - 8, hpy - 12, 5.0, 12.0, -24),   # index
        (hpx + 3, hpy - 14, 5.0, 12.5, -4),    # middle
        (hpx + 13, hpy - 10, 4.6, 10.5, 18),   # pinky
    ]
    for fx_p, fy_p, frx, fry, fang in fingers:
        cv.rot_ellipse(fx_p, fy_p, frx, fry, fang, (253, 250, 244), 0.86)
    # Tiny flour speckling around handprint so it reads as powdery, not a sticker
    cv.speckle(rng, hpx, hpy, 28, 26, 22, 1.0, 3.0, (255, 253, 248), 0.42, 0.85)

    # 3. Extra cute white flour splodges on brow, right cheek, and chin
    cv.rot_ellipse(cx - 26, 434, 20, 10, -8, (253, 250, 244), 0.80)
    cv.rot_ellipse(cx - 12, 440, 11, 7, 12, (253, 250, 244), 0.72)
    cv.rot_ellipse(cx + 88, 542, 18, 12, -22, (252, 249, 242), 0.78)
    cv.rot_ellipse(cx + 32, 578, 22, 9, 6, (252, 249, 242), 0.74)
    cv.speckle(rng, cx, 496, 112, 86, 48, 1.2, 4.2, (255, 253, 248), 0.35, 0.88)


def draw_sourdough_loaf(cv, rng):
    # Heroic golden glow behind the triumphant loaf!
    cv.radial_glow(518, 286, 236, 174, (255, 236, 174), 0.34, rings=14, power=1.5)

    # Gentle curling warm steam wisps rising above the freshly baked loaf
    steam_col = (255, 251, 242)
    for sx, sy, h_s, amp in [(446, 195, 86, 14), (532, 152, 92, -16), (612, 186, 82, 13)]:
        p0 = (sx, sy)
        p1 = (sx + amp, sy - h_s * 0.33)
        p2 = (sx - amp, sy - h_s * 0.66)
        p3 = (sx + amp * 0.4, sy - h_s)
        cv.bezier(p0, p1, p2, p3, 9.5, steam_col, 0.22, steps=24)
        cv.bezier(p0, p1, p2, p3, 4.5, steam_col, 0.30, steps=24)

    # --- Hilariously Lopsided Big Golden-Brown Sourdough Loaf ---
    # Base shadow under the loaf where robot hands cradle it
    cv.ellipse(512, 392, 126, 26, (94, 46, 18), 0.55)

    # Dark caramelized crust outer rim (sculpted lumpy silhouette!)
    rim_col = (124, 58, 22)
    lobes_rim = [
        (506, 344, 152, 68, -3),     # wide base belly
        (434, 314, 92, 66, -16),     # squished lower-left shoulder
        (574, 276, 114, 96, 18),     # HUGE hilarious puffed-up right bulge!
        (482, 264, 84, 62, -12),     # goofy secondary upper-left hump
        (612, 326, 76, 54, 12),      # overhanging right cheek
    ]
    for lx, ly, rx, ry, ang in lobes_rim:
        cv.rot_ellipse(lx, ly, rx + 5, ry + 5, ang, rim_col)

    # Rich toasted caramel-amber crust body
    lobes_mid = [
        (506, 342, 148, 64, -3, (194, 112, 42), (138, 68, 26)),
        (434, 312, 88, 62, -16, (206, 124, 48), (146, 74, 28)),
        (482, 262, 80, 58, -12, (224, 146, 62), (168, 88, 34)),
        (574, 274, 110, 92, 18, (232, 154, 66), (162, 82, 30)),
        (610, 324, 72, 50, 12, (208, 124, 48), (144, 70, 26)),
    ]
    for lx, ly, rx, ry, ang, c0, c1 in lobes_mid:
        cv.rot_ellipse_vgrad(lx, ly, rx, ry, ang, c0, c1)

    # Warm golden-honey sunlit top domes
    cv.rot_ellipse(568, 242, 78, 52, 16, (242, 178, 86), 0.72)
    cv.rot_ellipse(478, 244, 54, 34, -14, (238, 172, 80), 0.65)
    cv.rot_ellipse(422, 294, 46, 30, -20, (228, 158, 72), 0.45)

    # Deep toasted bottom crust band
    cv.rot_ellipse(512, 376, 134, 26, -2, (124, 58, 22), 0.58)

    # Subtle oven-spring crust mottling & tiny golden blisters
    cv.speckle(rng, 525, 302, 138, 72, 60, 2.0, 6.5, (148, 74, 28), 0.16, 0.36)
    cv.speckle(rng, 535, 272, 115, 58, 42, 1.5, 4.5, (248, 198, 112), 0.20, 0.42)

    # --- Classic Artisan Scored Slash Marks (burst open with crispy ear!) ---
    # Main sweeping slash across the giant right bulge
    # Outer crispy dark-brown caramelized "ear" lip
    cv.rot_ellipse(566, 254, 68, 28, 24, (126, 54, 18), 0.90)
    # Split open interior revealing warm golden-cream sourdough crumb
    cv.rot_ellipse(564, 259, 62, 22, 24, (244, 212, 144))
    cv.rot_ellipse(562, 261, 50, 14, 24, (252, 232, 182))
    # Crisp dark curled ear ridge overhanging the top edge of the slash
    cv.bezier((508, 234), (546, 226), (594, 244), (628, 278), 7.5, (108, 44, 14))
    cv.bezier((512, 233), (548, 226), (592, 243), (624, 274), 3.0, (186, 98, 38), 0.7)
    # Crumb texture dots inside open slash
    cv.speckle(rng, 562, 260, 44, 12, 22, 1.2, 2.8, (218, 174, 102), 0.35, 0.65, 24)

    # Secondary smaller slash on the goofy upper-left hump
    cv.rot_ellipse(462, 276, 44, 17, -22, (132, 58, 20), 0.88)
    cv.rot_ellipse(463, 280, 38, 13, -22, (244, 212, 146))
    cv.rot_ellipse(464, 281, 28, 8, -22, (252, 232, 182))
    cv.bezier((426, 294), (446, 274), (474, 264), (502, 260), 6.0, (112, 48, 16))

    # Third cute little score nick on the lower-right bulge
    cv.rot_ellipse(618, 324, 26, 10, 34, (132, 58, 20), 0.82)
    cv.rot_ellipse(617, 326, 21, 7, 34, (244, 212, 146))

    # Powdery white artisan flour dusting on top shoulders of the loaf
    cv.radial_glow(452, 250, 52, 28, (255, 252, 244), 0.44, rings=8)
    cv.radial_glow(538, 218, 56, 26, (255, 252, 244), 0.36, rings=8)
    cv.radial_glow(412, 314, 34, 24, (255, 252, 244), 0.32, rings=7)
    cv.speckle(rng, 514, 276, 126, 68, 55, 1.0, 3.4, (255, 252, 244), 0.30, 0.72)

    # Re-draw front tips of the robot's cute floury fingers gripping the bottom rim of the loaf
    for side in (-1, 1):
        hx = 512 + side * 98
        hy = 402
        cv.rot_ellipse(hx - side * 8, hy - 8, 12, 9, side * 14, (98, 116, 120))
        cv.rot_ellipse(hx - side * 10, hy - 10, 8, 5, side * 14, (148, 168, 170), 0.7)
        cv.circle(hx - side * 8, hy - 10, 6, (255, 253, 248), 0.45)


def draw_foreground_flour_and_finish(cv, rng):
    # Scattered flour dots & tiny puffs across the wooden counter and drifting in the air
    cv.speckle(rng, 495, 804, 390, 54, 110, 1.2, 4.4, (255, 253, 248), 0.45, 0.92)
    # Floating flour motes drifting softly in the sunbeam air
    cv.speckle(rng, 440, 420, 340, 260, 70, 1.4, 3.8, (255, 252, 242), 0.28, 0.68)

    # Warm storybook corner vignette
    cv.vignette(col=(52, 30, 16), strength=0.38, rings=24)


def render():
    rng = random.Random(20260412)
    cv = Canvas(OUT_W, OUT_H, SS)

    draw_kitchen_background(cv)
    draw_window(cv)
    draw_bunting(cv)
    draw_hanging_utensils(cv)
    draw_sunbeams(cv)
    draw_wooden_counter(cv, rng)
    draw_flour_cloud_back(cv, rng)
    draw_flour_bag_and_spill(cv, rng)
    draw_bowl_and_rolling_pin(cv, rng)
    draw_robot(cv, rng)
    draw_sourdough_loaf(cv, rng)
    draw_foreground_flour_and_finish(cv, rng)

    return cv.to_png_bytes()


def main():
    png_bytes = render()
    out_dir = os.path.dirname(OUTPUT_PATH)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(OUTPUT_PATH, "wb") as f:
        f.write(png_bytes)


if __name__ == "__main__":
    main()
