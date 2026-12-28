"""Bối cảnh tự vẽ (không dùng ảnh của ai). Vẽ một lần rồi cất vào đĩa; ảnh người dùng tải lên cũng dùng được."""

import json
import os
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np

CACHE_VERSION = "v1"
BACKGROUNDS = {
    "sunset": "Vịnh đá hoàng hôn",
    "dawn": "Vịnh đá buổi sáng",
    "night": "Vịnh đá ban đêm",
    "harbor": "Bến thuyền đêm",
    "bamboo": "Rừng trúc",
    "snow": "Đồng tuyết",
    "red": "Đêm trăng đỏ",
    "abyss": "Ma vực",
    "ruins": "Chiến trường tàn",
    "storm": "Giông bão",
    "forest": "Rừng già",
    "village": "Làng quê",
    "street": "Phố cổ",
    "camp": "Doanh trại",
    "hall": "Đại điện",
    "cave": "Hang động",
    "peak": "Đỉnh núi trên mây",
    "river": "Bờ suối, thác nước",
    "desert": "Sa mạc",
}
INSIDE = ("hall", "cave")  # trong nhà, trong hang: ngày đêm như nhau, không mưa gió
MORE = ("forest", "village", "street", "camp", "hall", "cave", "peak", "river", "desert")  # vẽ ở places.py
TIMED = ("bamboo", "snow", "ruins", *(k for k in MORE if k not in INSIDE))  # những nơi vẽ được cả chiều tối và đêm
VIEWS = 4  # số góc nhìn khác nhau của cùng một nơi


def noise(h, w, cell, oct=4, seed=0):
    r = np.random.default_rng(seed)
    o = np.zeros((h, w), np.float32)
    a = 1
    t = 0
    for i in range(oct):
        c = max(2, cell >> i)
        g = r.random((h // c + 3, w // c + 3)).astype(np.float32)
        o += a * cv2.resize(g, (w + 2 * c, h + 2 * c), interpolation=cv2.INTER_CUBIC)[:h, :w]
        t += a
        a *= 0.5
    return o / t


def rgb(*c):
    return np.array(c[::-1], np.float32)


def grad(h, w, stops):
    y = np.linspace(0, 1, h)
    p = [s[0] for s in stops]
    c = np.array([rgb(*s[1]) for s in stops])
    return np.repeat(np.stack([np.interp(y, p, c[:, i]) for i in range(3)], -1)[:, None], w, 1).astype(np.float32)


def build():
    L = {}
    # Trời (gốc: giữa ảnh, đường chân trời ở hàng 1100)
    h, w = 1500, 3400
    s = grad(
        h,
        w,
        [
            (0, (38, 44, 92)),
            (0.3, (112, 72, 138)),
            (0.5, (222, 108, 118)),
            (0.64, (255, 176, 104)),
            (0.733, (255, 232, 170)),
            (1, (255, 232, 170)),
        ],
    )
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.hypot(X - 2050, Y - 930)
    s += np.exp(-d / 330)[..., None] * rgb(120, 80, 30)
    s = np.where((d < 118)[..., None], rgb(255, 248, 222), s)
    m = cv2.GaussianBlur((d < 118).astype(np.float32), (0, 0), 2)[..., None]
    s = s * (1 - m) + rgb(255, 248, 222) * m
    for k, (th, col, hi) in enumerate([(0.60, (196, 96, 128), (255, 178, 140)), (0.63, (240, 140, 120), (255, 214, 168))]):  # mây vẽ mảng
        n = cv2.resize(noise(h // 2, w // 6, 70, 5, 20 + k), (w, h), interpolation=cv2.INTER_CUBIC)
        band = np.exp(-(((Y - (480 + k * 260)) / 210) ** 2))
        v = n * (0.55 + 0.6 * band)
        a = np.clip((v - th) * 38, 0, 1)
        up = np.roll(v, -9, 0)
        lit = np.clip((v - np.roll(v, 14, 0)) * 60, 0, 1)
        c = rgb(*col) * (1 - lit[..., None]) + rgb(*hi) * lit[..., None]
        s = s * (1 - 0.85 * a[..., None]) + c * 0.85 * a[..., None]
    L["sky"] = (s, None, (1700, 1100), 0.06)
    # Núi đá vôi (2 lớp)
    for nm, sd, p, base, lit, hh, cnt in [
        ("mt1", 3, 0.14, (150, 104, 150), (214, 142, 150), 330, 13),
        ("mt2", 5, 0.24, (84, 70, 122), (178, 112, 130), 440, 9),
    ]:
        h, w = 620, 3800
        r = np.random.default_rng(sd)
        top = np.full(w, float(h))
        x = np.arange(w)
        for i in range(cnt):
            c = (i + 0.5 + r.uniform(-0.35, 0.35)) * w / cnt
            W = r.uniform(75, 190)
            A = hh * r.uniform(0.35, 1)
            prof = A * np.clip(1 - np.abs((x - c) / W) ** r.uniform(2.6, 4.5), 0, 1) ** 0.55
            top = np.minimum(top, h - prof)
        top += (noise(1, w, 34, 4, sd)[0] - 0.5) * 46 * (top < h - 1)
        Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
        a = np.clip(Y - top[None], 0, 1)
        n = noise(h, w, 46, 5, sd + 9)
        n2 = cv2.resize(noise(h // 5, w, 40, 4, sd + 2), (w, h))
        g = np.roll(top, -26) - np.roll(top, 26)
        li = np.clip((n2 - 0.5) * 9 + np.clip(g / 60, -1, 1)[None] * 0.7, 0, 1)
        li = np.round(li * 3) / 3
        c = rgb(*base) * (1 - li[..., None]) + rgb(*lit) * li[..., None]
        gr = np.clip(1 - (Y - top[None]) / 60 + (n - 0.5) * 3, 0, 1)[..., None] * (0.5 if nm == "mt2" else 0.25)
        c = c * (1 - gr) + rgb(72, 96, 96) * gr
        mist = np.clip((Y - (h - 190)) / 190, 0, 1)[..., None] ** 1.3 * 0.8
        c = c * (1 - mist) + rgb(255, 206, 160) * mist
        L[nm] = (c, a, (w // 2, h), p)
    # Biển
    h, w = 620, 3800
    s = grad(h, w, [(0, (255, 214, 156)), (0.12, (214, 140, 140)), (0.45, (96, 92, 146)), (1, (40, 54, 104))])
    n = cv2.resize(noise(h, w // 9, 26, 4, 4), (w, h))
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    s += ((n > 0.56) * np.clip(Y / 90, 0, 1))[..., None] * rgb(26, 20, 18)
    sx = np.exp(-(((X - 2060) / (70 + Y * 0.55)) ** 2)) * (n > 0.47)
    s += sx[..., None] * rgb(120, 86, 40)
    L["sea"] = (s, None, (1900, 0), 0.24)
    # Vách cỏ: hàng 200 = mặt đất chỗ chân nhân vật
    h, w = 900, 5200
    x = np.arange(w)
    edge = 150 + (noise(1, w, 160, 4, 8)[0] - 0.5) * 40
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    a = np.clip(Y - edge[None], 0, 1)
    n = noise(h, w, 60, 5, 12)
    st = cv2.resize(noise(h, w // 10, 18, 4, 13), (w, h))
    dep = Y - edge[None]
    v = np.round(np.clip((st - 0.36) * 3.2, 0, 1) * 3) / 3
    c = rgb(74, 92, 70) * (1 - v[..., None]) + rgb(142, 146, 84) * v[..., None]
    li = np.exp(-dep / 16)[..., None]
    c = c * (1 - li * 0.75) + rgb(255, 214, 132) * li * 0.75
    path = np.clip(1 - np.abs(dep - 66 - (n - 0.5) * 36) / 38, 0, 1)
    pa = np.clip(path * 4, 0, 1)[..., None]
    c = c * (1 - pa) + (rgb(176, 134, 96) * (0.86 + 0.28 * (n > 0.5)[..., None])) * pa
    dk = np.clip((dep - 140) / 420, 0, 1)[..., None]
    c = c * (1 - dk * 0.8) + rgb(28, 30, 52) * dk * 0.8
    c = np.ascontiguousarray(c)
    a = np.ascontiguousarray(a)
    r = np.random.default_rng(2)
    for i in range(2600):  # bụi cỏ
        gx = r.integers(5, w - 5)
        dp = r.choice([r.uniform(0, 16), r.uniform(112, 330)], p=[0.45, 0.55])
        gy = edge[gx] + dp
        ln = r.uniform(8, 20) * (1 + dp / 240)
        an = r.uniform(-0.5, 0.5)
        col = rgb(*((198, 186, 104) if r.random() < 0.35 and dp < 60 else (60, 80, 66) if dp > 110 else (104, 122, 78))) * (
            1 - min(dp, 320) / 520
        )
        q = (int(gx + np.sin(an) * ln), int(gy - np.cos(an) * ln))
        cv2.line(c, (gx, int(gy)), q, col.tolist(), 2, 16)
        cv2.line(a, (gx, int(gy)), q, 1.0, 2, 16)
    for i in range(26):  # đá
        gx = int(r.integers(60, w - 60))
        gy = int(edge[gx] + r.choice([8, 150, 230]))
        R = r.uniform(14, 40)
        t = np.linspace(0, 2 * np.pi, 9)[:-1] + r.uniform(0, 0.6)
        pts = np.stack([gx + np.cos(t) * R * r.uniform(0.85, 1.25, 8), gy + np.sin(t) * R * 0.62 * r.uniform(0.85, 1.15, 8)], -1)
        cv2.fillPoly(c, [pts.astype(np.int32)], rgb(88, 78, 98).tolist(), 16)
        cv2.fillPoly(a, [pts.astype(np.int32)], 1.0, 16)
        p2 = pts.copy()
        p2[:, 1] = np.minimum(p2[:, 1], gy - R * 0.05)
        cv2.fillPoly(c, [p2.astype(np.int32)], rgb(176, 136, 130).tolist(), 16)
    L["gnd"] = (c, a, (2600, 200), 1.0)
    # Cỏ tiền cảnh mờ
    h, w = 360, 6000
    c = np.full((h, w, 3), rgb(24, 24, 44), np.float32)
    a = np.zeros((h, w), np.float32)
    for i in range(520):
        gx = int(r.integers(0, w))
        ln = r.uniform(60, 230) * (0.5 + 0.8 * (np.sin(gx / 310.0) > 0.2))
        an = r.uniform(-0.35, 0.35)
        t = np.linspace(0, 1, 8)
        px = gx + np.sin(an) * ln * t**1.8
        py = h - ln * t
        for k in range(7):
            cv2.line(a, (int(px[k]), int(py[k])), (int(px[k + 1]), int(py[k + 1])), 1.0, max(1, int(9 * (1 - t[k]))), 16)
    L["fg"] = (c, cv2.GaussianBlur(a, (0, 0), 3.2), (3000, 360), 1.5)
    return {
        k: (np.clip(v[0], 0, 255).astype(np.uint8), None if v[1] is None else (v[1] * 255).astype(np.uint8), v[2], v[3])
        for k, v in L.items()
    }


def tone(c, mul, gray, add=(0, 0, 0)):
    c = c.astype(np.float32)
    g = c.mean(2, keepdims=True)
    return np.clip((c * (1 - gray) + g * gray) * np.array(mul[::-1], np.float32) + np.array(add[::-1], np.float32), 0, 255).astype(np.uint8)


def sky(stops, clouds, sun=None, seed=20, hz=0.733):
    h, w = 1500, 3400
    s = grad(h, w, stops)
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    if sun:
        x, y, rad, col, gl = sun
        d = np.hypot(X - x, Y - y)
        s += np.exp(-d / 380)[..., None] * rgb(*gl)
        m = cv2.GaussianBlur((d < rad).astype(np.float32), (0, 0), 2)[..., None]
        s = s * (1 - m) + rgb(*col) * m
    for k, (th, col, hi) in enumerate(clouds):
        n = cv2.resize(noise(h // 2, w // 6, 70, 5, seed + k), (w, h), interpolation=cv2.INTER_CUBIC)
        v = n * (0.55 + 0.6 * np.exp(-(((Y - (480 + k * 230)) / 240) ** 2)))
        a = np.clip((v - th) * 30, 0, 1)[..., None] * 0.85
        lit = np.clip((v - np.roll(v, 14, 0)) * 60, 0, 1)[..., None]
        s = s * (1 - a) + (rgb(*col) * (1 - lit) + rgb(*hi) * lit) * a
    return np.clip(s, 0, 255).astype(np.uint8)


def bam(sd, cnt, wd, col, hi, leaf, p):
    h, w = 1500, 4600
    q = np.random.default_rng(sd)
    c = np.full((h, w, 3), rgb(*leaf), np.float32)
    c = np.ascontiguousarray(c)
    a = np.zeros((h, w), np.float32)
    for i in range(cnt):
        x = (i + 0.5 + q.uniform(-0.45, 0.45)) * w / cnt
        W = wd * q.uniform(0.6, 1.25)
        le = q.uniform(-0.05, 0.05)
        sg = W * q.uniform(5, 7)
        y = h
        k = 0
        while y > -50:
            y2 = y - sg * (0.8 + 0.02 * k)
            xa, xb = x + (h - y) * le, x + (h - y2) * le
            P = np.array([(xa - W / 2, y), (xa + W / 2, y), (xb + W / 2, y2 + 3), (xb - W / 2, y2 + 3)])
            cv2.fillPoly(c, [P.astype(np.int32)], rgb(*col).tolist(), 16)
            cv2.fillPoly(a, [P.astype(np.int32)], 1.0, 16)
            P[1:3, 0] -= W * 0.62
            cv2.fillPoly(c, [P.astype(np.int32)], rgb(*hi).tolist(), 16)
            cv2.line(
                c,
                (int(xb - W * 0.6), int(y2 + 2)),
                (int(xb + W * 0.6), int(y2 + 2)),
                rgb(*[v * 0.72 for v in col]).tolist(),
                max(2, int(W * 0.12)),
                16,
            )
            y = y2
            k += 1
    for i in range(cnt * 46):
        x = q.uniform(0, w)
        y = abs(q.normal(0, 330))
        L = wd * q.uniform(1.2, 2.8)
        an = q.uniform(-0.2, 1.3) * (1 if q.random() < 0.5 else -1)
        d = np.array([np.sin(an), abs(np.cos(an))])
        n = np.array([-d[1], d[0]])
        o = np.array([x, y])
        P = np.array([o, o + d * L * 0.4 + n * L * 0.11, o + d * L, o + d * L * 0.4 - n * L * 0.11]).astype(np.int32)
        cc = rgb(*leaf) * q.uniform(0.85, 1.12)
        cv2.fillPoly(c, [P], cc.tolist(), 16)
        cv2.fillPoly(a, [P], 1.0, 16)
    return (np.clip(c, 0, 255).astype(np.uint8), (np.clip(a, 0, 1) * 255).astype(np.uint8), (w // 2, h), p)


def _night_sky():
    return sky(
        [(0, (10, 14, 32)), (0.45, (22, 30, 58)), (0.66, (44, 52, 84)), (0.733, (82, 78, 100)), (1, (82, 78, 100))],
        [(0.50, (26, 30, 52), (52, 58, 88)), (0.54, (36, 38, 62), (84, 72, 92))],
    )


def _retone(A, sky_img, marks, ground, foreground=None):
    """Đổi màu bộ nền gốc: marks = {lớp: (hệ số màu, độ xám, cộng thêm)}"""
    N = {"sky": (sky_img,) + A["sky"][1:]}
    for k, m in {**marks, "gnd": ground}.items():
        N[k] = (tone(A[k][0], *m),) + A[k][1:]
    N["fg"] = None if foreground is None else (tone(A["fg"][0], (1, 1, 1), 0, foreground),) + A["fg"][1:]
    return N


def _harbor_ground(A):
    c = tone(A["gnd"][0], (0.42, 0.47, 0.62), 0.55)
    a = A["gnd"][1].copy()
    h, w = a.shape
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    X0 = 2600 + 190  # mép nước
    st = cv2.resize(noise(h, w // 12, 14, 4, 31), (w, h))
    wat = grad(h, w, [(0, (40, 50, 76)), (0.2, (34, 44, 70)), (0.5, (20, 28, 50)), (1, (10, 14, 30))]) + ((st > 0.55) * 1.0)[
        ..., None
    ] * rgb(26, 32, 42)
    sh = np.clip((X - X0 - (Y - 160) * 0.35 - (noise(h, w, 50, 4, 5) - 0.5) * 90) / 6, 0, 1)
    wa = np.clip((Y - 150) / 3, 0, 1)
    c = c * (1 - sh[..., None]) + wat * sh[..., None]
    a = np.where(sh > 0.5, wa * 255, a).astype(np.uint8)
    c = np.clip(c, 0, 255).astype(np.uint8).copy()
    x0, x1 = X0 - 150, X0 + 700
    for x in range(x0 + 60, x1, 150):  # cọc cầu tàu
        for dy, q in ((182, 8), (214, 11)):
            cv2.rectangle(c, (x - q, dy), (x + q, dy + 150), (40, 34, 34), -1)
            cv2.rectangle(c, (x - q, dy), (x - q + 4, dy + 150), (74, 66, 70), -1)
    poly = np.array([(x0, 176), (x1, 176), (x1 + 16, 216), (x0 - 16, 216)], np.int32)
    cv2.fillPoly(c, [poly], (70, 72, 92), 16)
    cv2.fillPoly(a, [poly], 255)
    for x in range(x0, x1, 34):
        cv2.line(c, (x, 177), (x + int((x - (x0 + x1) / 2) * 0.03), 215), (46, 46, 62), 3, 16)
    cv2.rectangle(c, (x0 - 16, 216), (x1 + 16, 232), (44, 42, 56), -1)
    cv2.line(c, (x0, 177), (x1, 177), (116, 112, 128), 2)
    return (c, a) + A["gnd"][2:]


def _bamboo(A):
    T = {}
    h, w = 1500, 3400
    s = grad(h, w, [(0, (236, 196, 104)), (0.5, (255, 228, 150)), (0.8, (255, 244, 204)), (1, (255, 244, 204))])
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    s += np.exp(-np.hypot(X - 1500, Y - 700) / 420)[..., None] * rgb(40, 40, 50)
    T["sky"] = (np.clip(s, 0, 255).astype(np.uint8), None, (1700, 1100), 0.06)
    T["b1"] = bam(3, 44, 26, (226, 204, 122), (246, 228, 152), (232, 208, 120), 0.25)
    T["b2"] = bam(4, 26, 42, (168, 164, 74), (214, 204, 110), (186, 176, 78), 0.5)
    T["b3"] = bam(6, 13, 64, (104, 118, 52), (168, 168, 82), (126, 136, 58), 0.78)
    T["gnd"] = (tone(A["gnd"][0], (1.28, 1.14, 0.80), 0.25, (26, 18, 0)),) + A["gnd"][1:]
    T["fg"] = (tone(A["fg"][0], (1, 1, 1), 0, (30, 34, 0)),) + A["fg"][1:]
    return T


def _lava(layer):
    c, a, o, p = layer
    h, w = a.shape
    n = noise(h, w, 120, 5, 77)
    ridge = np.abs(n - 0.5)
    Y = np.mgrid[0:h, 0:w][0].astype(np.float32)
    deep = np.clip((Y - 215) / 30, 0, 1)  # chừa lối đi chỗ chân nhân vật
    hot = np.clip(1 - ridge / 0.010, 0, 1) * deep
    halo = np.clip(1 - ridge / 0.045, 0, 1) ** 2 * deep
    f = c.astype(np.float32) + halo[..., None] * rgb(120, 26, 4)
    f = f * (1 - hot[..., None]) + rgb(255, 176, 64) * hot[..., None]
    return np.clip(f, 0, 255).astype(np.uint8), a, o, p


def _wreck(layer):
    c, a, o, p = layer
    c, a = np.ascontiguousarray(c).copy(), a.copy()
    r = np.random.default_rng(8)
    steel, dark, wood = rgb(150, 150, 160).tolist(), rgb(58, 52, 60).tolist(), rgb(70, 48, 40).tolist()

    def stroke(x0, y0, x1, y1, col, t):
        for m, v in ((c, col), (a, 255)):
            cv2.line(m, (int(x0), int(y0)), (int(x1), int(y1)), v, int(t), 16)

    for i in range(74):
        x, y, k = r.uniform(60, a.shape[1] - 60), r.choice([176, 290, 380]) + r.uniform(-8, 26), r.uniform(0.8, 1.25)
        lean, kind = r.uniform(-0.45, 0.45), r.random()
        k *= 0.72 if y < 220 else 1.1
        up = lambda d: (x + lean * d * k, y - d * k)
        if kind < 0.5:  # gươm cắm đất
            stroke(x, y, *up(96), steel, 8 * k)
            stroke(x + 2, y, *up(96), dark, 2)
            g = up(96)
            stroke(g[0] - 20 * k, g[1] - 4, g[0] + 20 * k, g[1] + 4, wood, 7 * k)
            stroke(*g, *up(130), wood, 8 * k)
        elif kind < 0.8:  # giáo gãy
            stroke(x, y, *up(150), wood, 6 * k)
        else:  # cờ rách
            k *= 0.82  # cán cờ không vượt quá mép trên của lớp đất
            stroke(x, y, *up(196), wood, 7 * k)
            q0, q1 = up(192), up(112)
            s = 1 if lean > 0 else -1
            P = np.array([q0, (q0[0] + s * 88 * k, q0[1] + 14), (q0[0] + s * 60 * k, q0[1] + 34 * k), (q0[0] + s * 96 * k, q0[1] + 62 * k), (q0[0] + s * 44 * k, q0[1] + 66 * k), q1]).astype(np.int32)
            cv2.fillPoly(c, [P], rgb(96, 34, 36).tolist(), 16)
            cv2.fillPoly(a, [P], 255, 16)
    return c, a, o, p


NIGHT = {"mt1": ((0.30, 0.36, 0.50), 0.7), "sea": ((0.26, 0.33, 0.48), 0.8), "mt2": ((0.24, 0.29, 0.42), 0.7)}


def place_key(place: str, hour=None) -> str:
    """Tên nền theo nơi chốn và giờ trong ngày, ví dụ "bamboo@night". Vịnh đá có sẵn ba bức riêng cho sáng, chiều, đêm."""
    if hour and place in ("sunset", "dawn", "night"):
        return {"day": "dawn", "dusk": "sunset", "night": "night"}[hour]
    return f"{place}@{hour}" if hour in ("dusk", "night") and place in TIMED else place


def base(key) -> str:
    return (key or "").split("@")[0]


def is_dark(key) -> bool:
    return base(key) in ("night", "harbor", "red", "abyss", "storm", "cave") or (key or "").endswith("@night")


# màu của từng lớp khi chiều xuống và khi đêm: (hệ số màu, độ xám, cộng thêm)
HOURS = {"dusk": ((.80, .60, .60), .28, (10, 2, 14)), "night": ((.27, .35, .50), .58, (0, 3, 10))}


def _late(A, place, hour):
    """Cùng nơi đó nhưng trời đã về chiều hoặc đã tối."""
    m = HOURS[hour]
    N = {k: None if v is None else (tone(v[0], *m),) + v[1:] for k, v in A.items()}
    if hour == "night":
        far = _night_sky()
    else:
        far = sky(
            [(0, (62, 54, 92)), (0.4, (128, 88, 116)), (0.62, (206, 124, 104)), (0.733, (244, 176, 116)), (1, (244, 176, 116))],
            [(0.52, (92, 68, 98), (196, 120, 112)), (0.56, (140, 88, 104), (236, 160, 124))],
        )
    if place == "bamboo":  # tán trúc che kín, chỉ thấy khoảng trời sáng mờ
        far = cv2.GaussianBlur(far, (0, 0), 30)
        h, w = far.shape[:2]
        Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
        glow = np.exp(-np.hypot(X - 1500, Y - 700) / 420)[..., None] * (rgb(56, 72, 104) if hour == "night" else rgb(60, 34, 10))
        far = np.clip(far + glow, 0, 255).astype(np.uint8)
    N["sky"] = (far,) + A["sky"][1:]
    return N


def _paint(key):
    if base(key) in MORE:
        from .places import paint

        return paint(base(key), key.partition("@")[2] or None)
    if "@" in key:
        place, hour = key.split("@")
        return _late(_paint(place), place, hour)
    A = build()
    if key == "sunset":
        return A
    if key == "night":
        return _retone(A, _night_sky(), NIGHT, ((0.42, 0.47, 0.62), 0.55), (0, 2, 8))
    if key == "harbor":
        N = _retone(A, _night_sky(), NIGHT, ((0.42, 0.47, 0.62), 0.55))
        N["gnd"] = _harbor_ground(A)
        return N
    if key == "dawn":
        s = sky(
            [(0, (96, 150, 206)), (0.35, (150, 192, 222)), (0.6, (244, 214, 190)), (0.733, (255, 238, 206)), (1, (255, 238, 206))],
            [(0.56, (222, 214, 226), (255, 246, 238)), (0.60, (250, 214, 196), (255, 250, 238))],
            (1250, 985, 95, (255, 252, 236), (90, 66, 30)),
            40,
        )
        return _retone(
            A,
            s,
            {
                "mt1": ((0.98, 1.12, 1.18), 0.25, (8, 16, 22)),
                "mt2": ((0.86, 1.12, 1.16), 0.35, (6, 16, 18)),
                "sea": ((0.78, 1.05, 1.12), 0.35, (14, 30, 30)),
            },
            ((1.06, 1.16, 1.02), 0.05, (8, 12, 8)),
            (20, 34, 16),
        )
    if key == "bamboo":
        return _bamboo(A)
    if key == "snow":
        s = sky(
            [(0, (120, 140, 170)), (0.5, (172, 188, 208)), (0.733, (222, 230, 238)), (1, (222, 230, 238))],
            [(0.54, (150, 166, 190), (206, 216, 228)), (0.58, (186, 198, 214), (236, 240, 246))],
            None,
            60,
        )
        return _retone(
            A,
            s,
            {
                "mt1": ((0.92, 1.12, 1.18), 0.75, (40, 48, 60)),
                "mt2": ((0.80, 1.0, 1.1), 0.8, (26, 34, 48)),
                "sea": ((0.80, 0.98, 1.1), 0.8, (36, 46, 58)),
            },
            ((0.62, 0.68, 0.74), 0.92, (150, 158, 172)),
            (90, 100, 122),
        )
    if key == "red":
        s = sky(
            [(0, (20, 6, 16)), (0.45, (66, 14, 26)), (0.66, (132, 34, 34)), (0.733, (196, 70, 48)), (1, (196, 70, 48))],
            [(0.50, (38, 10, 22), (96, 24, 34)), (0.54, (60, 16, 28), (150, 44, 40))],
            (2050, 820, 130, (255, 120, 92), (110, 24, 16)),
            80,
        )
        return _retone(
            A,
            s,
            {"mt1": ((0.46, 0.24, 0.30), 0.6), "mt2": ((0.34, 0.17, 0.24), 0.6), "sea": ((0.52, 0.24, 0.28), 0.7)},
            ((0.56, 0.36, 0.40), 0.55),
            (10, 0, 2),
        )
    if key == "abyss":  # ma vực: trời đỏ sẫm, đất nứt lộ dung nham
        s = sky(
            [(0, (12, 4, 12)), (0.4, (44, 8, 20)), (0.64, (112, 22, 22)), (0.733, (226, 84, 34)), (1, (226, 84, 34))],
            [(0.47, (24, 6, 16), (78, 18, 26)), (0.52, (44, 10, 20), (170, 46, 30))],
            None,
            90,
        )
        N = _retone(
            A,
            s,
            {"mt1": ((0.36, 0.17, 0.20), 0.7), "mt2": ((0.20, 0.10, 0.14), 0.7), "sea": ((0.86, 0.26, 0.16), 0.6, (36, 4, 0))},
            ((0.32, 0.22, 0.27), 0.8),
            (6, 0, 0),
        )
        N["gnd"] = _lava(N["gnd"])
        return N
    if key == "ruins":  # chiến trường tàn: khói bụi, gươm gãy cắm đầy đất
        s = sky(
            [(0, (58, 52, 60)), (0.45, (104, 84, 78)), (0.66, (168, 124, 92)), (0.733, (214, 162, 108)), (1, (214, 162, 108))],
            [(0.47, (62, 54, 60), (120, 96, 88)), (0.51, (92, 74, 72), (176, 134, 104))],
            (1450, 900, 84, (255, 214, 150), (70, 34, 10)),
            110,
        )
        N = _retone(
            A,
            s,
            {
                "mt1": ((0.72, 0.68, 0.62), 0.7, (24, 14, 4)),
                "mt2": ((0.50, 0.46, 0.44), 0.75, (12, 6, 0)),
                "sea": ((0.62, 0.52, 0.42), 0.8, (10, 4, 0)),
            },
            ((0.62, 0.54, 0.50), 0.7),
            (8, 2, 0),
        )
        N["gnd"] = _wreck(N["gnd"])
        return N
    if key == "storm":  # giông bão: mây đen cuộn, chân trời hắt sáng lạnh
        s = sky(
            [(0, (16, 20, 34)), (0.45, (38, 46, 66)), (0.66, (74, 88, 108)), (0.733, (142, 158, 170)), (1, (142, 158, 170))],
            [(0.43, (22, 26, 42), (62, 72, 96)), (0.47, (34, 40, 58), (96, 108, 130))],
            None,
            130,
        )
        return _retone(
            A,
            s,
            {"mt1": ((0.42, 0.50, 0.62), 0.75), "mt2": ((0.28, 0.34, 0.45), 0.75), "sea": ((0.34, 0.44, 0.56), 0.8)},
            ((0.46, 0.52, 0.60), 0.6),
            (0, 4, 10),
        )
    raise KeyError(key)


def _write(path: Path, layers: dict) -> None:
    """Cất vào đĩa cho lần sau. Hai cảnh vẽ cùng lúc có thể cùng cất một nền, nên mỗi tiến trình một file tạm;
    người kia cất trước rồi (hoặc đang đọc) thì thôi, vì nội dung như nhau."""
    tmp = path.with_suffix(f".{os.getpid()}_{uuid4().hex[:6]}.tmp.npz")
    arrays, meta = {}, {}
    for k, v in layers.items():
        if v is None:
            meta[k] = None
            continue
        c, a, o, p = v
        arrays[k + "_c"] = c
        if a is not None:
            arrays[k + "_a"] = a
        meta[k] = [list(o), p]
    try:
        np.savez(tmp, meta=np.array(json.dumps(meta)), **arrays)
        os.replace(tmp, path)
    except OSError:
        pass  # cảnh khác vừa cất xong nền này: vẫn dùng bản trong bộ nhớ, không cần báo
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def _read(path: Path) -> dict:
    with np.load(path) as z:
        meta = json.loads(str(z["meta"]))
        return {
            k: None if m is None else (z[k + "_c"], z[k + "_a"] if k + "_a" in z.files else None, tuple(m[0]), m[1])
            for k, m in meta.items()
        }


def read_image(image: Path) -> np.ndarray:
    img = cv2.imdecode(np.fromfile(str(image), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Không đọc được ảnh nền.")
    return img


def cut_window(img: np.ndarray, w: int, h: int, frame: dict | None = None) -> np.ndarray:
    """Phóng ảnh phủ kín khung w×h rồi lấy phần người dùng chọn (mặc định là chính giữa)."""
    frame = frame or {}
    k = max(w / img.shape[1], h / img.shape[0]) * frame.get("zoom", 1)
    img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
    y, x = int((img.shape[0] - h) * frame.get("y", .5)), int((img.shape[1] - w) * frame.get("x", .5))
    return img[y : y + h, x : x + w]


def _from_image(image: Path, frame: dict | None = None, hour=None) -> dict:
    w, h = 3000, 1700
    pic = cut_window(read_image(image), w, h, frame)
    if hour in HOURS:
        pic = tone(pic, *HOURS[hour])
    return {"image": (pic, None, (w // 2, int(h * 0.84)), 0.45), "fg": None}


def _cache_path(key: str, cache_dir: Path) -> Path:
    return cache_dir / f"{CACHE_VERSION}_{key}.npz"


def cached(key: str, cache_dir: Path) -> bool:
    return _cache_path(key, cache_dir).exists()


# nơi mà cả hàng xa nhất cũng là cây, cột, vách mọc từ mặt đất (chỗ khác hàng xa nhất là núi, được trôi chậm)
GROWN = ("bamboo", "forest", "hall", "cave")


def rooted(key, layers: dict) -> dict:
    """Vật cắm chân trên đất phải đi liền với đất. Để mỗi hàng trôi một tốc độ thì cứ lia hay phóng máy là gốc cây trượt trên đất, trông như cây biết đi."""
    still = ("b1", "b2", "b3") if base(key) in GROWN else ("b2", "b3")
    return {k: v[:3] + (1.,) if v is not None and k in still else v for k, v in layers.items()}


def turned(layers: dict, view: int) -> dict:
    """Cùng một nơi nhìn từ góc khác: các lớp xa gần dịch đi khác nhau, góc lẻ thì lật ngang, nên hai cảnh ở một chỗ không trông y hệt."""
    view %= VIEWS
    if not view:
        return layers
    out, way = {}, (0, 1, -1, -1)[view]
    for k, v in layers.items():
        if v is None or k == "image":
            out[k] = v
            continue
        c, a, (ox, oy), p = v
        if view % 2:
            c, a = np.ascontiguousarray(c[:, ::-1]), None if a is None else np.ascontiguousarray(a[:, ::-1])
            ox = c.shape[1] - ox
        far = min(c.shape[1] / 2 - 1000 / max(.55, 1 - p * .4) - 500 * p, 620)
        out[k] = c, a, (int(ox + way * max(0, far) * (.45 + .55 * (1 - p)) * (1 if view < 3 else .55)), oy), p
    return out


def load_background(key: str, cache_dir: Path, image: Path | None = None, frame: dict | None = None, hour=None, view=0) -> dict:
    """Trả về các lớp nền; lần đầu vẽ mất vài chục giây, sau đó đọc từ đĩa. view: góc nhìn thứ mấy của nơi này."""
    from . import deep  # deep cần bảng màu theo giờ ở file này

    if image is not None and deep.is_place(image):
        return deep.load(image, cache_dir, hour)
    if view and image is None and base(key) != "harbor":  # bến thuyền có mép nước cố định
        return turned(load_background(key, cache_dir), view)
    if image is not None:
        return _from_image(image, frame, hour)
    if base(key) not in BACKGROUNDS:
        key = "sunset"
    path = _cache_path(key, cache_dir)
    if path.exists():
        try:
            return rooted(key, _read(path))
        except Exception:  # file hỏng: vẽ lại rồi cất đè lên
            pass
    cache_dir.mkdir(parents=True, exist_ok=True)
    layers = _paint(key)
    _write(path, layers)
    return rooted(key, layers)
