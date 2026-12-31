"""Cọ vẽ hiệu ứng: vệt chém nhiều lớp lõi trắng, tia nổ, vòng lực, sét rẽ nhánh, quầng sáng màu. Vẽ xong gọi over() để đặt lên hình."""
import math
import random

import cv2
import numpy as np

WHITE, ORANGE = (255, 255, 255), (40, 130, 255)
mix = lambda c, d, k: tuple(a + (b - a) * k for a, b in zip(c, d))


def vivid(code: str) -> tuple:
    """Màu chiêu (BGR), kéo sáng lên để tối mấy cũng phát quang."""
    r, g, b = (int(code[i:i + 2], 16) for i in (1, 3, 5))
    top = max(r, g, b, 1)
    r, g, b = (v * 255 / top for v in (r, g, b))
    low = min(r, g, b)
    r, g, b = (v if low < 60 else v - (low - 60) * (1 - (v / 255) ** 4) for v in (r, g, b))
    return (float(b), float(g), float(r))


def arc(x, y, rx, ry, a0, a1, tilt=0., n=48):
    t = np.linspace(a0, a1, n)
    c, q, u, v = math.cos(tilt), math.sin(tilt), np.cos(t) * rx, np.sin(t) * ry
    return np.stack([x + u * c - v * q, y + u * q + v * c], 1)


class Brush:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.c, self.a = np.zeros((h, w, 3), np.float32), np.zeros((h, w, 1), np.float32)
        self.glow = np.zeros((h // 4, w // 4, 3), np.float32)
        self.used = False

    def fill(self, pts, col, k, net=0.):
        """Tô một hình, hoặc kẻ một nét dày net."""
        p = np.asarray(pts, np.float32)
        if k <= 0 or not np.isfinite(p).all():
            return
        lo, hi = np.floor(p.min(0) - net - 3), np.ceil(p.max(0) + net + 3)
        x0, y0, x1, y1 = int(max(0, lo[0])), int(max(0, lo[1])), int(min(self.w, hi[0])), int(min(self.h, hi[1]))
        if x1 <= x0 or y1 <= y0:
            return
        self.used = True
        m, q = np.zeros((y1 - y0, x1 - x0), np.uint8), np.int32(np.round((p - [x0, y0]) * 8))
        if net:
            cv2.polylines(m, [q], False, 255, max(1, int(round(net))), cv2.LINE_AA, 3)
        else:
            cv2.fillPoly(m, [q], 255, cv2.LINE_AA, 3)
        m = m[..., None].astype(np.float32) / 255 * min(1, k)
        self.c[y0:y1, x0:x1] = self.c[y0:y1, x0:x1] * (1 - m) + m * np.array(col, np.float32)
        self.a[y0:y1, x0:x1] = self.a[y0:y1, x0:x1] * (1 - m) + m

    def shine(self, pts, col, k, net):
        m = np.zeros(self.glow.shape[:2], np.uint8)
        cv2.polylines(m, [np.int32(np.asarray(pts, np.float32) * 2)], False, 255, max(1, int(round(min(net * .6, 26) / 4))), cv2.LINE_AA, 3)
        self.glow, self.used = np.maximum(self.glow, m[..., None].astype(np.float32) / 255 * k * np.array(col, np.float32)), True

    def halo(self, x, y, r, col, k):
        yy, xx = np.ogrid[0:self.h // 4, 0:self.w // 4]
        m = np.exp(-((xx * 4. - x) ** 2 + (yy * 4. - y) ** 2) / (2 * (max(4, r) * .55) ** 2)).astype(np.float32)
        self.glow, self.used = np.maximum(self.glow, m[..., None] * np.array(col, np.float32) * k), True

    def line(self, pts, col, w, k=1.):
        self.shine(pts, col, k, w + 3)
        self.fill(pts, col, k * .55, w + 2.5)
        self.fill(pts, mix(col, WHITE, .75), k, max(1, w * .6))

    def shard(self, pts, col, k=1.):
        self.shine([*pts, pts[0]], col, k, 5)
        self.fill(pts, mix(col, WHITE, .55), k)

    def slash(self, pts, w, col, k=1., seed=0, threads=6, full=.8, wide=1.6):
        """Nhát cọ thon hai đầu, sáng ở mép ngoài, có sợi mảnh chạy theo."""
        if k <= 0:
            return
        p = np.asarray(pts, np.float32)
        n = len(p)
        d = np.gradient(p, axis=0)
        d /= np.hypot(d[:, 0], d[:, 1])[:, None] + 1e-6
        side, b = np.stack([d[:, 1], -d[:, 0]], 1), (np.sin(np.pi * np.linspace(0, 1, n) ** .8) ** full)[:, None] * w
        self.shine(p, col, k * .8, w * wide)
        for f, c, kk in ((1., mix(col, (0, 0, 0), .35), .5), (.8, col, .8), (.55, mix(col, WHITE, .45), .95), (.3, WHITE, 1.)):
            m = p + side * b * (1 - f) * .42
            self.fill(np.concatenate([m + side * b * f * .5, (m - side * b * f * .5)[::-1]]), c, k * kk)
        r = random.Random(seed)
        for j in range(threads):
            a0 = r.uniform(0, .45)
            i = int(a0 * (n - 1))
            e = max(i + 4, int(min(1, a0 + r.uniform(.3, .6)) * (n - 1)))
            q, s = p[i:e + 1], side[i:e + 1]
            off, g, ww = (-.55 - r.uniform(.1, 1.3)) if j % 4 else .75, np.sin(np.linspace(0, np.pi, len(q)))[:, None], r.uniform(.7, 2.2)
            m = q + s * w * off
            self.fill(np.concatenate([m + s * g * ww, (m - s * g * ww)[::-1]]), mix(col, WHITE, r.uniform(.3, .8)), k * r.uniform(.5, .95))

    def ray(self, x, y, g, r0, r1, w, col, k=1.):
        e, c = np.array([math.cos(g), math.sin(g)]), np.array([x, y])
        q, l = np.array([-e[1], e[0]]), r1 - r0
        self.fill([c + e * r0, c + e * (r0 + l * .25) + q * w / 2, c + e * r1, c + e * (r0 + l * .25) - q * w / 2], mix(col, WHITE, .35), k * .85)
        self.shine([c + e * r0, c + e * r1], col, k * .7, w)
        self.fill([c + e * r0, c + e * (r0 + l * .25) + q * w / 5, c + e * (r0 + l * .7), c + e * (r0 + l * .25) - q * w / 5], WHITE, k)

    def ring(self, x, y, rx, ry, col, w, k=1., tilt=0.):
        self.line(arc(x, y, rx, ry, 0, 2 * math.pi, tilt, 72), col, w, k)

    def burst(self, x, y, t, long, col, R, seed=0, ring=True, core=None):
        """Một cú nổ sáng kéo dài long nhịp."""
        if not 0 <= t < long:
            return
        r, u, core = random.Random(seed), t / long, core or col
        f, grow = (1 - u) ** .8, 1 - (1 - min(1, (t + 1) / 3.5)) ** 2
        self.halo(x, y, R * (.55 + .3 * u), col, f * .95)
        for _ in range(22):
            g, l = r.uniform(0, 6.283), R * r.uniform(.45, 1.45) * grow
            self.ray(x, y, g, R * .12 + l * u * .75, l + R * .12, r.uniform(3, 9) * f * R / 110, core if r.random() < .6 else col, f)
        for _ in range(4):
            self.ray(x, y, r.uniform(-.5, .5) + (math.pi if r.random() < .5 else 0), 0, R * 2.1 * grow, 5 * f * R / 110, col, f * .8)
        c, q = R * .30 * f * grow, np.linspace(0, 6.283, 25)
        rr = np.where(np.arange(25) % 2, c * .55, c * 1.5)
        self.fill(np.stack([x + np.cos(q) * rr, y + np.sin(q) * rr], 1), mix(core, WHITE, .5), 1.)
        self.fill(np.stack([x + np.cos(q) * c * .7, y + np.sin(q) * c * .7], 1), WHITE, 1.)
        if ring:
            rr = R * (.35 + 1.05 * (1 - (1 - u) ** 2))
            self.ring(x, y, rr, rr, col, 5 * f + 1, f * .9)
        for _ in range(16):
            g, v = r.uniform(0, 6.283), r.uniform(.5, 1.7) * R * (1 - (1 - u) ** 2)
            self.line([(x + math.cos(g) * v, y + math.sin(g) * v + t * t * .4), (x + math.cos(g) * (v + 13 * f), y + math.sin(g) * (v + 13 * f) + t * t * .4)], core, 2.2, f)

    def bolt(self, a, b, seed, col, w=3., k=1., forks=3, bend=.17, deep=0):
        """Sét rẽ nhánh."""
        r, p = random.Random(seed), [np.array(a, float), np.array(b, float)]
        long = float(np.hypot(*(p[1] - p[0])))
        if long < 6 or k <= 0:
            return
        for q in range(5 if long > 140 else 4 if long > 60 else 3):
            o = [p[0]]
            for u, v in zip(p, p[1:]):
                d = v - u
                o += [(u + v) / 2 + np.array([-d[1], d[0]]) * r.uniform(-1, 1) * bend * (1.25 if q == 0 else 1.), v]
            p = o
        n = len(p)
        m = max(2, n // 2)
        self.shine(p, col, k, w * 4)
        for q, (i, j) in enumerate(((0, m + 1), (m, n))):
            ww = w * (1 if q == 0 else .65)
            self.fill(p[i:j], mix(col, (0, 0, 0), .15), k * .5, ww * 2.6)
            self.fill(p[i:j], mix(col, WHITE, .4), k * .9, ww * 1.5)
            self.fill(p[i:j], WHITE, k, max(1, ww * .7))
        for _ in range(forks if deep < 2 else 0):
            i, d = r.randint(1, n - 2), p[-1] - p[0]
            g, l = math.atan2(d[1], d[0]) + r.choice((-1, 1)) * r.uniform(.4, 1.), long * r.uniform(.22, .5)
            self.bolt(p[i], p[i] + np.array([math.cos(g), math.sin(g)]) * l, r.randint(0, 10 ** 6), col, w * .55, k * .85, max(0, forks - 2), bend, deep + 1)

    def over(self, o, dim=.4):
        if not self.used:
            return o
        g = sum(cv2.GaussianBlur(self.glow, (0, 0), s) * k for s, k in ((2.5, .75), (8, .8), (22, .75)))
        g = np.clip(cv2.resize(g, (self.w, self.h), interpolation=cv2.INTER_LINEAR), 0, 255)
        o = np.clip(o, 0, 255) * (1 - g.max(2, keepdims=True) / 255 * dim)
        o = 255 - (255 - o) * (255 - g * .9) / 255
        o = o * (1 - self.a) + self.c
        return 255 - (255 - np.clip(o, 0, 255)) * (255 - g * .22 * self.a) / 255


def dust(o, x, y, t, seed, way=0, n=9, big=1.):
    """Bụi xoè thành những vệt nhọn sát đất."""
    if not 0 <= t < 16:
        return o
    H, W = o.shape[:2]
    r, m, f, grow = random.Random(seed), np.zeros((H, W), np.uint8), (1 - t / 16) ** 1.2, 1 - (1 - min(1, (t + 1) / 5)) ** 2
    for _ in range(n):
        s = way if way and r.random() < .75 else r.choice((-1, 1))
        g, l = -r.uniform(.05, .75), r.uniform(50, 150) * big * grow
        e = np.array([math.cos(g) * s, math.sin(g)])
        q, c, st = np.array([-e[1], e[0]]), np.array([x + s * r.uniform(5, 35), y]), l * t / 16 * .8
        cv2.fillPoly(m, [np.int32(np.array([c + e * st, c + e * (st + l * .35) + q * 7 * big * f, c + e * (st + l), c + e * (st + l * .35) - q * 5 * big * f]) * 8)], int(r.uniform(120, 235)), cv2.LINE_AA, 3)
    a = (cv2.GaussianBlur(m, (0, 0), 1.1).astype(np.float32) / 255 * f * .8)[..., None]
    return o * (1 - a) + np.array([185, 214, 232], np.float32) * a


def debris(o, x, y, t, seed, n=16, tones=((70, 78, 86), (96, 104, 112), (150, 160, 168)), big=1.):
    """Mảnh vụn văng ra rồi rơi xuống."""
    if not 0 <= t < 20:
        return o
    H, W = o.shape[:2]
    r, m, a = random.Random(seed), np.zeros((H, W, 3), np.uint8), np.zeros((H, W), np.uint8)
    for _ in range(n):
        g, v = r.uniform(-3.3, .2), r.uniform(8, 24) * big
        h, l = r.uniform(0, 6) + t * .35, r.uniform(5, 11) * big
        c, e = np.array([x + math.cos(g) * v * t * .85, y + math.sin(g) * v * t * .7 + t * t * .55]), np.array([math.cos(h), math.sin(h)])
        q, w = np.array([-e[1], e[0]]), l * r.uniform(.3, .6)
        poly = [np.int32(np.clip(np.array([c + e * l, c + q * w, c - e * l, c - q * w]), -4000, 4000) * 8)]
        cv2.fillPoly(m, poly, r.choice(tones), cv2.LINE_8, 3)
        cv2.fillPoly(a, poly, 255, cv2.LINE_AA, 3)
    k = (a.astype(np.float32) / 255 * (1 - t / 20))[..., None]
    return o * (1 - k) + m * k
