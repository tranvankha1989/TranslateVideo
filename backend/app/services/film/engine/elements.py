"""Hình thái của nhân vật: mỗi hệ (lôi, hoả, phong, thuỷ, thổ) có hiệu ứng quanh người, trên vũ khí và trong chưởng riêng."""
import numpy as np

from . import draw as D
from .draw import RR, U, bgr, circ, line, poly
from .motion import CHEST, HIP, LE, LF, LH, LK, NECK, RE, RF, RH, RK

COLORS = {"lightning": (53, 224, 255), "fire": (255, 122, 30), "wind": (140, 240, 180), "water": (60, 140, 255), "earth": (208, 150, 74)}
SOUND = {"lightning": "thunder", "fire": "blaze", "wind": "swoosh", "water": "splash", "earth": "rock"}
DEFAULT = {"el": "lightning", "col": bgr(*COLORS["lightning"]), "image": None}
BONES = ((NECK, LE), (LE, LH), (NECK, RE), (RE, RH), (HIP, LK), (LK, LF), (HIP, RK), (RK, RF), (NECK, HIP))


def tones(col):
    """Ba sắc đậm, chính, sáng của một màu."""
    return tuple(k * .62 for k in col), tuple(col), tuple(k + (255 - k) * .68 for k in col)


def _glow(col, g):
    return tuple(g * k / 255 for k in col)


def _rock(f, c, r, col, seed, spin):
    deep, mid, light = tones(tuple(k * .72 for k in col))
    n = 6
    pts = [np.array(c) + r * (.72 + .45 * RR[(seed * 17 + k) % 6000][0]) * np.array([np.cos(a), np.sin(a)])
           for k, a in enumerate(np.linspace(0, 2 * np.pi, n + 1)[:-1] + spin)]
    poly(f, pts, tuple(k * .5 for k in deep))
    poly(f, [np.array(c) + (p - c) * .82 for p in pts], mid)
    up = sorted(pts, key=lambda p: p[1])[:3]
    poly(f, [*(np.array(c) + (p - c) * .82 for p in up), c], light)


def _ribbon(f, fx, pts, col, w, glow=.35):
    """Dải cong thon hai đầu (gió, nước)."""
    n = len(pts) - 1
    deep, mid, light = tones(col)
    for sc, cl in ((1.7, mid), (.7, light)):
        for k in range(n):
            line(f, pts[k], pts[k + 1], cl, w * sc * np.sin(np.pi * (k + .7) / (n + .4)))
    for k in range(0, n, 2):
        line(fx, np.array(pts[k]) / 2, np.array(pts[min(n, k + 2)]) / 2, _glow(col, glow), w * 1.5)


def _swirl(f, fx, v, x, y, rx, ry, a0, arc, col, w, rise=0.):
    """Một đoạn vòng xoáy quanh người, chỉ vẽ nửa phía trước."""
    run = []
    for t in np.linspace(a0, a0 + arc, 15):
        if np.sin(t) < .12:
            run.append(v.p(x + rx * np.cos(t), y - ry * np.sin(t) + rise * (t - a0)))
        elif len(run) > 2:
            _ribbon(f, fx, run, col, w)
            run = []
        else:
            run = []
    if len(run) > 2:
        _ribbon(f, fx, run, col, w)


def around(f, fx, v, c, p, i, q, form):
    """Hiệu ứng thường trực quanh người khi đang ở một hình thái."""
    from .stage import quang
    el, col, k = form["el"], form["col"], c.k
    z = v.z * k
    quang(fx, np.array(v.p(*p[CHEST])) / 2, 210 * z, _glow(col, .16))
    if el == "lightning":
        s = [np.array(v.p(*a)) for a in p]
        for n in range(6):
            seed = (i // 3) * 6 + n * 97
            r = RR[seed % 6000]
            if r[5] < .3:
                continue
            a, b = BONES[int(r[0] * len(BONES)) % len(BONES)]
            a, b = s[a], s[b]
            e = U(b - a)
            side = np.array([-e[1], e[0]]) * (1 if r[1] < .5 else -1) * z
            D.bolt(f, fx, a + (b - a) * .1 * r[2] + side * (10 + 14 * r[3]), b + side * (16 + 24 * r[4]) + e * 14 * z, col, 2.6 * z, seed, .24)
    elif el == "fire":
        for j, (joint, size) in enumerate(((LH, 15), (RH, 15), (LF, 17), (RF, 17), (NECK, 13))):
            D.flame(f, fx, v, q, lambda t, joint=joint: c.at(t)[joint] - [c.f(t) * (16 if joint == NECK else 0), 0], 1.1, size * k, 60 + j, 8, glow=.3, cols=tones(col))
        for n in range(9):
            r = RR[(n * 29) % 6000]
            a = (q * .02 * (.7 + r[1]) + r[0]) % 1
            circ(f, v.p(p[HIP][0] + (r[2] - .5) * 150 * k + 10 * np.sin(a * 9 + n), 20 + 300 * a * k), 4.2 * (1 - a) * z, tones(col)[2])
    elif el == "wind":
        x = p[HIP][0]
        for n in range(4):
            r = RR[n * 31 + 7]
            _swirl(f, fx, v, x, (30 + 78 * n + 14 * np.sin(q * .07 + n)) * k, (62 + 13 * n) * k, (17 + 3 * n) * k, -q * (.17 + .03 * r[0]) + n * 1.9, 2.5, col, 3.4 * z)
    elif el == "water":
        x = p[HIP][0]
        for n in range(2):
            _swirl(f, fx, v, x, (62 + 120 * n) * k, (86 - 10 * n) * k, 26 * k, -q * .10 + n * 2.6, 3.6, col, 7.5 * z, 9 * k)
        for n in range(8):
            r = RR[(n * 23 + 5) % 6000]
            a = (q * .013 * (.7 + r[1]) + r[0]) % 1
            o = v.p(x + (r[2] - .5) * 190 * k, 20 + 290 * a * k)
            g = (2.5 + 4.5 * r[3]) * np.sin(np.pi * a) * z
            circ(f, o, g, tones(col)[1])
            circ(f, (o[0] - g * .3, o[1] - g * .3), g * .4, (255, 255, 255))
    else:
        x = p[HIP][0]
        for n in range(7):
            r = RR[(n * 41 + 3) % 6000]
            t = q * .045 + n * .9
            if np.sin(t) > .25:
                continue
            o = v.p(x + (92 + 34 * r[0]) * k * np.cos(t), (40 + 250 * r[1] + 9 * np.sin(q * .09 + n)) * k - 22 * np.sin(t) * k)
            _rock(f, np.array(o), (9 + 9 * r[2]) * z, col, n, q * .03 * (1 if n % 2 else -1))


def blade(f, fx, v, c, a, b, z, q, form):
    """Vũ khí phát sáng theo hệ; a, b là chuôi và mũi trên màn hình."""
    el, col = form["el"], form["col"]
    d = U(b - a)
    n = np.array([-d[1], d[0]])
    line(fx, a / 2 + d * 6 * z, b / 2, _glow(col, .85), 9 * z)
    if el == "lightning":
        D.bolt(f, fx, a + d * 16 * z, b, col, 2.2 * z, int(q / 2) + 11, .10)
    elif el == "fire":
        for j, s in enumerate((.35, .65, .95)):
            D.flame(f, fx, v, q, lambda t, s=s: (lambda e: e[0] + (e[1] - e[0]) * s)(c.sword(t)), .9, 13 * c.k, 80 + j, 6, glow=.3, cols=tones(col))
    elif el in ("wind", "water"):
        turns, amp = (2.2, 13) if el == "wind" else (1.3, 11)
        for s in ((0, np.pi) if el == "wind" else (0,)):
            t = np.linspace(.1, 1, 14)
            _ribbon(f, fx, [a + (b - a) * u + n * amp * z * np.sin(u * turns * 6.28 - q * .5 + s) for u in t], col, (2.2 if el == "wind" else 4) * z)
    else:
        for k in range(5):
            u = .22 + .17 * k
            _rock(f, a + (b - a) * u + n * (8 if k % 2 else -8) * z, (7 - .6 * k) * z, col, k + 20, k)


def gather(f, fx, v, o, g, i, q, form):
    """Tụ lực trước khi đổi hình thái; g chạy từ 0 tới 1."""
    el, col, z = form["el"], form["col"], v.z
    if el == "lightning":
        for k in range(int(2 + 6 * g)):
            r = RR[((i // 2) * 11 + k * 53) % 6000]
            e = np.array([np.cos(r[0] * 6.28), abs(np.sin(r[0] * 6.28))])
            D.bolt(f, fx, v.p(*(o + e * (150 + 170 * r[1]))), v.p(*(o + e * 34)), col, (1.5 + 2 * g) * z, (i // 2) * 9 + k, .22)
        return
    for k in range(int(8 + 18 * g)):
        r = RR[(k * 43 + 9) % 6000]
        a = (q * .035 * (.7 + .6 * r[1]) + r[0]) % 1
        t = r[2] * 6.28 + (2.2 * a if el in ("wind", "water") else .3 * a)
        far = (300 - 260 * a) * (.7 + .5 * r[3])
        at = lambda s: v.p(*(o + np.array([np.cos(t - s), np.sin(t - s) * .8]) * (far + 60 * s)))
        c = np.array(at(0))
        if el == "earth":
            _rock(f, c, (6 + 13 * r[4]) * a * z, col, k, q * .1 + k)
        elif el == "wind":
            _ribbon(f, fx, [at(s) for s in np.linspace(0, .7, 6)], col, 3.2 * a * z)
        elif el == "water":
            circ(f, c, (4 + 9 * r[4]) * a * z, col)
            circ(f, c - 2 * z, (1.5 + 3 * r[4]) * a * z, (255, 255, 255))
        else:
            line(f, c, at(.12), tones(col)[1], 6 * a * z)
            circ(f, c, (3 + 6 * r[4]) * a * z, tones(col)[2])
        circ(fx, c / 2, 7 * a * z, _glow(col, .4))


def erupt(f, fx, v, o, s, i, q, c1, form):
    """Khoảnh khắc bung sức mạnh, s = số nhịp từ lúc bung (0..20)."""
    el, col, z = form["el"], form["col"], v.z
    g = 1 - s / 20
    x, y = v.p(*o)
    if el == "lightning":
        for k in range(3 if s < 11 else 0):
            D.bolt(f, fx, (x + (k - 1) * 170 * z + 40 * np.sin(i), -20), (x, y), col, (9 - 2.4 * k) * z * g, (i // 2) * 5 + k, .10, .9)
    elif el == "fire":
        D.flame(f, fx, v, q, lambda t: (o[0] + 130 * np.sin(t * 5.1), 10), 9, 64, 7, 12, t0=c1 - 1, t1=c1 + 9, glow=.4, cols=tones(col))
    elif el == "wind":
        for k in range(9):
            _swirl(f, fx, v, o[0], 14 + 52 * k, (60 + 20 * k) * (.5 + s / 14), 12 + 4 * k, -q * .5 + k, 4.4, col, 7 * g * z)
    elif el == "water":
        h = 560 * np.sin(np.pi * min(1, (s + 2) / 21))
        deep, mid, light = tones(col)
        for sc, cl in ((1, mid), (.62, light), (.28, (255, 255, 255))):
            w = 105 * sc * (.5 + .5 * g)
            ys = np.linspace(0, h * (.86 + .14 * sc), 9)
            wave = lambda u, sd: sd * w * (1.15 - .5 * u / (h + 1)) + 11 * np.sin(u / 40 - q * 1.1 + sd)
            poly(f, [v.p(o[0] + wave(u, -1), u) for u in ys] + [v.p(o[0], ys[-1] + 60 * sc)] + [v.p(o[0] + wave(u, 1), u) for u in ys[::-1]], cl)
        for k in range(26):
            r = RR[(k * 19) % 6000]
            circ(f, v.p(o[0] + (r[0] - .5) * 46 * s, h * r[1] + 26 * s * r[2] - 1.1 * s * s), (4 + 9 * r[3]) * g * z, light)
    else:
        up = min(1., s / 4) * min(1., g * 2.4)
        for k in range(7):
            r = RR[(k * 37 + 2) % 6000]
            e = (k - 3) * 78 + 24 * (r[0] - .5)
            h = (110 + 130 * r[1] + 26 * abs(k - 3)) * up
            deep, mid, light = tones(tuple(a * .75 for a in col))
            tip = v.p(o[0] + e * 1.45, h)
            poly(f, [v.p(o[0] + e - 34, -8), tip, v.p(o[0] + e + 34, -8)], mid)
            poly(f, [v.p(o[0] + e + 4, -8), tip, v.p(o[0] + e + 34, -8)], deep)
            line(f, v.p(o[0] + e - 34, -8), tip, light, 3 * z)
        for k in range(16):
            r = RR[(k * 23 + 8) % 6000]
            _rock(f, np.array(v.p(o[0] + (r[0] - .5) * 52 * s, 30 + (18 + 24 * r[1]) * s - 1.6 * s * s)), (7 + 11 * r[2]) * z * min(1, g * 2), col, k, s * .3)


def along(f, fx, v, a, b, i, q, form):
    """Chi tiết riêng của hệ bay dọc theo luồng chưởng từ a tới b (toạ độ cảnh)."""
    el, col, z = form["el"], form["col"], v.z
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    L = np.linalg.norm(d)
    if L < 40:
        return
    n = np.array([-d[1], d[0]]) / L
    if el == "lightning":
        for k in range(4):
            sd = n * (k - 1.5) * 46
            D.bolt(f, fx, v.p(*(a + sd * .3)), v.p(*(b + sd)), col, 4 * z, (i // 2) * 7 + k, .06)
    elif el == "fire":
        for k in range(int(L / 90)):
            r = RR[(k * 7 + 3) % 6000]
            D.flame(f, fx, v, q, lambda t, k=k, r=r: a + d * ((k * 90 + 16 * t) % L) / L + n * 50 * (r[0] - .3), .7, 34, 100 + k, 8, glow=.25, cols=tones(col))
    elif el in ("wind", "water"):
        for s in range(3 if el == "wind" else 2):
            u = np.linspace(0, 1, max(10, int(L / 22)))
            _ribbon(f, fx, [v.p(*(a + d * t + n * (74 if el == "wind" else 62) * min(1, t * 5 + .1) * np.sin(t * L / 70 - q * .75 + s * 6.28 / 3))) for t in u], col, (7 if el == "wind" else 11) * z)
    for k in range(int(L / (55 if el == "earth" else 80))):
        r = RR[(k * 13 + 4) % 6000]
        u = (r[0] + q * .035 * (.8 + .5 * r[1])) % 1
        o = np.array(v.p(*(a + d * u + n * 150 * (r[2] - .5))))
        if el == "earth":
            _rock(f, o, (13 + 20 * r[3]) * z, col, k, q * .25 + k)
        elif el == "water":
            circ(f, o, (4 + 8 * r[3]) * z, tones(col)[2])
