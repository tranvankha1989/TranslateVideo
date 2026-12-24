"""Các cách tung chiêu. Mỗi kỹ năng có một cách ra đòn riêng, màu và chất liệu lấy theo hệ của nó.

Mốc thời gian chung: c0 bắt đầu tụ lực, c1 ra chiêu, c2 trúng đích.
"""
import numpy as np

from . import draw as D
from .draw import RR, U, bgr, circ, line, poly
from .elements import _chip, _glow, _ribbon, _swirl, tones
from .motion import CHEST, HIP, LH, RH
from .stage import quang


def _ease(t):
    t = float(np.clip(t, 0, 1))
    return t * t * (3 - 2 * t)


def _orb(f, fx, w, o, r, q, i, form, seed=0):
    """Một quả cầu sức mạnh theo hệ, tâm o và bán kính r ở toạ độ cảnh."""
    el, col, z = form["el"], form["col"], w.z
    deep, mid, light = tones(col)
    o = np.array(o, float)
    c = np.array(w.p(*o))
    quang(fx, c / 2, r * 1.5 * z, _glow(col, .35 if form["icon"] else .8))
    if form["icon"] or el == "earth":
        _chip(f, c, r * (.9 if form["icon"] else 1.05) * z, form, seed + 3, q * .16)
        return
    if el == "fire":
        for g, cl in ((1, deep), (.78, mid)):  # lưỡi lửa bốc lên từ quả cầu
            for k in range(6):
                x = (k - 2.5) * r * .36 * g
                y = np.sqrt(max(0, (r * g) ** 2 - x * x)) * .8
                h = r * g * (.75 + .5 * np.sin(q * .8 + k * 2.3 + seed) + .5 * (1 - abs(k - 2.5) / 2.5))
                lean = r * .22 * np.sin(q * .6 + k)
                poly(f, [w.p(*(o + p)) for p in ([x - r * .3 * g, y - r * .3], [x - r * .13 * g + lean * .4, y + h * .45], [x + lean, y + h], [x + r * .2 * g + lean * .3, y + h * .35], [x + r * .3 * g, y - r * .3])], cl)
    for g, cl in ((1, deep), (.84, mid), (.58, light), (.3, (255, 255, 255))):
        circ(f, c, r * g * z * (1 + .04 * np.sin(q * 1.7)), cl)
    if el == "lightning":
        for k in range(4):
            t = RR[((i // 2) * 7 + k * 31 + seed) % 6000][0] * 6.28
            e = np.array([np.cos(t), np.sin(t)])
            D.bolt(f, fx, w.p(*(o + e * r * .5)), w.p(*(o + e * r * 1.7)), col, 2.6 * z, (i // 2) * 5 + k + seed, .25, .3)
    elif el in ("wind", "water"):
        for s in range(3):
            t = np.linspace(0, 2.4, 9) + q * .5 + s * 2.1
            _ribbon(f, fx, [w.p(o[0] + r * 1.2 * np.cos(u), o[1] + r * 1.2 * np.sin(u)) for u in t], col, r * .07 * z)


def _shards(f, w, x, y, s, n, form, size=16, power=20, life=26, seed=0):
    """Mảnh vỡ văng ra từ một điểm rồi rơi xuống."""
    if not 0 <= s < life:
        return
    deep, mid, light = tones(form["col"])
    for k in range(n):
        r = RR[(k * 29 + seed * 71 + 5) % 6000]
        o = w.p(x + (r[0] - .5) * power * 1.6 * s, max(4, y + (r[1] * power - .3 * power) * s - .55 * s * s))
        g = size * (.5 + .8 * r[2]) * (1 - s / life) ** .5 * w.z
        if form["el"] == "earth" or form["extra"]:
            _chip(f, np.array(o), g, form, k + seed, s * .3 + k)
        else:
            circ(f, o, g * .55, mid if k % 3 else light)


def _burst(f, fx, w, x, y, s, form, big=1.):
    """Nổ tung lúc trúng đích."""
    if not 0 <= s < 24:
        return f
    u = s / 24
    deep, mid, light = tones(form["col"])
    c = np.array(w.p(x, y))
    circ(f, c, 330 * big * (1 - (1 - u) ** 3) * w.z, mid, 26 * (1 - u) ** 2 * w.z + 1)
    if s < 9:
        g = 1 - s / 9
        for k, cl in ((1, mid), (.7, light), (.42, (255, 255, 255))):
            circ(f, c, 170 * big * k * (.55 + .45 * g) * g ** .4 * w.z, cl)
        D.star(f, fx, w, x, y, 230 * big * g + 20, form["col"], .3)
    quang(fx, c / 2, 330 * big * w.z, _glow(form["col"], (.35 if form["icon"] else .7) * (1 - u)))
    _shards(f, w, x, y, s, int(20 * big), form, 20 * big, 24, 24)
    return f


def _guard(f, fx, w, v, d, q, s, form):
    """Tấm chắn sáng khi đích đỡ được."""
    if not -14 <= s < 20:
        return
    g = min(1, (s + 14) / 6) * min(1, (20 - s) / 8)
    x = v.x(q) - d * 74
    pts = [w.p(x - d * 34 * np.cos(t), 165 + 190 * np.sin(t)) for t in np.linspace(-1.25, 1.25, 13)]
    _ribbon(f, fx, pts, bgr(190, 225, 255), 15 * g * w.z)
    if 0 <= s < 12:
        D.star(f, fx, w, x, 170, 130 * (1 - s / 12) + 10, bgr(190, 225, 255), .4)


def _spike(f, w, x, h, half, lean, form):
    deep, mid, light = tones(tuple(k * .85 for k in form["col"]))
    tip = w.p(x + lean, h)
    poly(f, [w.p(x - half, -8), tip, w.p(x + half, -8)], mid)
    poly(f, [w.p(x + half * .1, -8), tip, w.p(x + half, -8)], deep)
    line(f, w.p(x - half, -8), tip, light, 3 * w.z)


def _spear(f, fx, w, o, d, size, form):
    """Mũi thương ánh sáng bay theo hướng d."""
    deep, mid, light = tones(form["col"])
    d = U(d)
    n = np.array([-d[1], d[0]])
    o = np.array(o, float)
    for g, cl in ((1, deep), (.7, mid), (.36, (255, 255, 255))):
        poly(f, [w.p(*(o + d * size * (.35 + .65 * g))), w.p(*(o + n * size * .16 * g)), w.p(*(o - d * size * 1.5 * g)), w.p(*(o - n * size * .16 * g))], cl)
    line(fx, np.array(w.p(*(o - d * size))) / 2, np.array(w.p(*(o + d * size * .8))) / 2, _glow(form["col"], .7), size * .22 * w.z)


def _missile(f, fx, w, o, d, size, q, i, form, seed):
    """Một viên trong cơn mưa: mảnh, ngọn lửa, giọt hay mũi thương tuỳ hệ."""
    if form["el"] == "earth" or form["icon"] or form["chip"]:
        tail = np.array(o) - U(d) * size * 3
        line(f, w.p(*tail), w.p(*o), tones(form["col"])[1], size * .35 * w.z)
        _chip(f, np.array(w.p(*o)), size * .8 * w.z, form, seed, q * .3 + seed)
    elif form["el"] in ("fire", "water"):
        d = U(d)
        n = np.array([-d[1], d[0]])
        for g, cl in zip((1, .72, .4), (*tones(form["col"])[:2], tones(form["col"])[2])):
            r = size * .5 * g
            poly(f, [w.p(*(np.array(o) + n * r)), w.p(*(np.array(o) - d * size * 2.6 * g)), w.p(*(np.array(o) - n * r))], cl)
            circ(f, w.p(*o), r * w.z, cl)
        circ(fx, np.array(w.p(*o)) / 2, size * .6 * w.z, _glow(form["col"], .5))
    else:
        _spear(f, fx, w, o, d, size * 1.5, form)


def prepare(S, a, v, move, form, c0, c1, c2, blocked, d):
    """Tư thế tay, chuyển động của đích và tiếng động riêng của từng chiêu."""
    up = lambda q: a.goc(q)[CHEST] + [30 * d, 260]
    down = lambda q: a.goc(q)[HIP] + [120 * d, -70]
    ahead = lambda q: v.goc(min(q, c2))[CHEST]
    if move in ("sky", "rain"):
        a.aim(c0 + 4, c1 + 14, "R", up)
        a.aim(c0 + 4, c1 + 14, "L", up)
    elif move in ("bind", "spikes"):
        a.aim(c1 - 14, c2 - 6, "R", down)
        a.aim(c1 - 14, c2 - 6, "L", down)
    elif move in ("bolt", "tornado"):
        a.aim(c1 - 5, c2 - 4, "R", ahead)
    kind = form["kind"]
    S.sfx.append((c0, f"cast:{kind}", .8, 0))
    hits = {"bolt": (c1, c1 + 14, c1 + 28), "ball": (c1 + 4,), "bind": (c1, c1 + 14, c2 - 1), "sky": (c1 + 8, c1 + 22, c2 - 2),
            "rain": (c1 + 6, c1 + 18, c1 + 30, c2 - 4), "spikes": (c1, c1 + 16, c1 + 32), "tornado": (c1, c1 + 18, c1 + 34),
            "wave": (c1, c1 + 24), "slash": (c1, c1 + 12, c1 + 24)}[move]
    S.sfx += [(t, f"go:{kind}:{move}", .85, 0) for t in hits if t < c2 - 3]
    S.sfx.append((c2 - 1, f"strike:{kind}", .55 if blocked else 1., 0))
    if blocked:
        S.sfx.append((c2 - 1, "clang", .8, 0))
    S.shk += [(t, 11) for t in hits]
    if blocked:
        return
    if move == "tornado":
        v.yk.append((c1 + 20, c2 + 6, 210))
    elif move == "bind":
        v.hits += [(c1 + k, (-1) ** n * 16, 12) for n, k in enumerate((18, 27, 36))]
    elif move in ("bolt", "rain", "sky", "slash"):
        v.hits += [(t + (12 if move == "slash" else 2), 13, 10) for t in hits[:-1]]


def paint(move, a, v, form, c0, c1, c2, blocked):
    """Hàm vẽ chồng lên từng khung hình của chiêu."""
    d = a.f(c0 + 1)
    x0, X = a.x(c1), v.x(c1)
    col = form["col"]
    deep, mid, light = tones(col)
    low = d * 90 + x0  # chỗ chiêu bắt đầu chạy trên mặt đất

    def charge(f, fx, w, q, i):
        g = _ease((q - c0) / (c1 - c0))
        p = a.at(q)
        if move in ("bind", "spikes"):
            o = np.array([x0, 6.])
            for k in range(3):
                r = (60 + 150 * ((q * .03 + k / 3) % 1)) * g
                pts = [w.p(o[0] + r * 1.5 * np.cos(t), o[1] + r * .24 * np.sin(t)) for t in np.linspace(0, 6.28, 25)]
                _ribbon(f, fx, pts, col, 5 * g * w.z)
            _shards(f, w, x0, 8, (q * 1.3) % 22, 9, form, 11 * g, 9, 22, int(q / 17))
        elif move in ("sky", "rain"):
            for k in range(2 + int(4 * g)):
                r = RR[(k * 37 + 11) % 6000]
                t = (q * .05 * (.8 + r[1]) + r[0]) % 1
                o = p[RH] + [(r[2] - .5) * 130, 520 * t]
                line(f, w.p(*o), w.p(o[0], o[1] + 90 * g), mid, 5 * (1 - t) * w.z)
            _orb(f, fx, w, p[[LH, RH]].mean(0) + [0, 50], 34 * g, q, i, form)
        elif move != "slash":
            _orb(f, fx, w, p[[LH, RH]].mean(0) + [0, 52], (14 + (84 if move == "ball" else 34) * g), q, i, form)
        for k in range(14):
            r = RR[(k * 41) % 6000]
            ph = (q * .07 + r[0]) % 1
            e = np.array([np.cos(r[1] * 6.28), np.sin(r[1] * 6.28)]) * (1 - ph)
            o = p[CHEST] + [0, 40]
            line(f, w.p(*(o + e * 260)), w.p(*(o + e * 215)), mid, 4 * ph * w.z)

    def bolt(f, fx, w, q, i, s):
        if s > c2 - c1 + 3:
            return
        beat = s % 14
        g = max(.35, 1 - beat / 11)
        p, goal = a.at(q)[RH], v.at(q)[CHEST]
        for k in range(3):
            D.bolt(f, fx, w.p(*p), w.p(*(goal + [0, (k - 1) * 52])), col, (11 if k == 1 else 5) * g * w.z, (i // 2) * 9 + k * 3, .055 + .02 * abs(k - 1), .5)
        for k in range(3):  # nhánh rẽ xuống đất
            u = .25 + .22 * k
            o = p + (goal - p) * u
            D.bolt(f, fx, w.p(*o), w.p(o[0] + 70 * np.sin(i + k), 4), col, 2.6 * g * w.z, (i // 2) * 5 + k, .2, .2)
        for k in range(4):  # điện chạy trên người đích
            r = RR[((i // 2) * 13 + k * 7) % 6000]
            D.bolt(f, fx, w.p(goal[0] + 70 * (r[0] - .5), 20 + 80 * k), w.p(goal[0] + 110 * (r[1] - .5), 95 + 80 * k), col, 2.4 * w.z, i // 2 + k, .3, .25)
        D.star(f, fx, w, goal[0], goal[1], 120 * g, col, i * .7)

    def ball(f, fx, w, q, i, s):
        n = c2 - c1 - 6
        if s < 6:
            _orb(f, fx, w, a.at(q)[RH] + [d * 40, 20], 98, q, i, form)
        elif s < n + 6:
            at = lambda k: np.array([x0 + d * 90, 215.]) + (np.array([X - d * 40, 165.]) - [x0 + d * 90, 215.]) * ((k / n) ** 1.6) + [0, 150 * np.sin(np.pi * (k / n) ** 1.3)]
            if form["el"] == "fire":
                D.flame(f, fx, w, q, lambda t: at(t - c1 - 6) if t > c1 + 6 else None, 2.6, 96, 90, 13, glow=.3, cols=tones(col))
            for k in range(9 if form["el"] != "fire" else 0, 0, -1):  # đuôi
                t = s - 6 - k * 1.5
                if t > 0:
                    circ(f, w.p(*at(t)), 80 * (1 - k / 10) * w.z, (deep, mid, light)[k % 3])
            _orb(f, fx, w, at(s - 6), 98, q, i, form)

    def bind(f, fx, w, q, i, s):
        run = _ease(s / 15)
        if s < 40:  # vết nứt chạy tới chân đích
            for k in range(11):
                u = (k + .5) / 11
                if u < run:
                    h = 62 * np.sin(np.pi * np.clip((s - 15 * u) / 16, 0, 1)) + 5
                    _spike(f, w, low + (X - d * 70 - low) * u, h, 20, d * 14, form)
        g = _ease((s - 14) / 8) * (1 if s < c2 - c1 else 0)
        if g > 0:
            c = v.x(q)
            tight = 1 + .05 * np.sin(q * 1.3)
            for k in range(4):  # các vòng siết quanh chân, thân
                y, r = (16 + 46 * k) * g, (86 - 8 * k) * tight
                if form["el"] in ("wind", "water") and not form["icon"]:
                    _swirl(f, fx, w, c, y, r, r * .3, -q * .25 + k, 4.6, col, 10 * g * w.z)
                elif form["el"] == "lightning":
                    pts = [w.p(c + r * np.cos(t), y - r * .3 * np.sin(t)) for t in np.linspace(.1, 3.04, 5)]
                    for m in range(4):
                        D.bolt(f, fx, pts[m], pts[m + 1], col, 4 * w.z, i // 2 + k * 5 + m, .25, .3)
                elif form["el"] == "fire":
                    D.flame(f, fx, w, q, lambda t, y=y, r=r, k=k: (c + r * np.cos(t * 2.9 + k), y), 1.6, 24, 40 + k, 8, glow=.25, cols=tones(col))
                else:
                    for m in range(6):
                        t = .25 + m * .53
                        _chip(f, np.array(w.p(c + r * np.cos(t), y - r * .3 * np.sin(t))), 25 * g * w.z, form, k * 7 + m, k + m)
            for sg in (-1, 1):
                _spike(f, w, c + sg * 96, 150 * g, 34, -sg * 58, form)

    def sky(f, fx, w, q, i, s):
        g = min(1, s / 8) * float(np.clip((c2 - c1 + 14 - s) / 10, 0, 1))
        y = 610
        if g > 0:  # tầng mây xoáy trên đầu đích
            dark = tuple(k * .28 + 26 for k in col)
            for k in range(15):
                r = RR[(k * 19 + 6) % 6000]
                t = q * .03 * (.6 + r[1]) + k * .42
                circ(f, w.p(X + 290 * np.cos(t), y + 46 * np.sin(t) + 26 * r[2]), (62 + 44 * r[3]) * g * w.z, dark if k % 3 else tuple(k_ * .36 + 20 for k_ in col))
            quang(fx, np.array(w.p(X, y)) / 2, 330 * g * w.z, _glow(col, .3))
        for n, t0 in enumerate((8, 22, c2 - c1 - 2)):
            b, last = s - t0, n == 2
            x = X + (0 if last else (-1) ** n * 120)
            if form["el"] in ("lightning", "wind") and not form["icon"]:
                if 0 <= b < 11:
                    k = (1 - b / 11) * (2.2 if last else 1)
                    if form["el"] == "lightning":
                        D.bolt(f, fx, w.p(x + 60, y), w.p(x, 0), col, 12 * k * w.z, (i // 2) * 3 + n, .10, .7)
                    else:  # cột sáng
                        for m, cl in ((1, mid), (.62, light), (.3, (255, 255, 255))):
                            h = 74 * k * m
                            poly(f, [w.p(x - h, y), w.p(x + h, y), w.p(x + h * .8, 0), w.p(x - h * .8, 0)], cl)
                        line(fx, np.array(w.p(x, y)) / 2, np.array(w.p(x, 0)) / 2, _glow(col, .8), 80 * k * w.z)
                    D.star(f, fx, w, x, 12, 120 * k, col, n)
            elif -11 <= b < 0:
                u = 1 + b / 11
                _orb(f, fx, w, [x + (1 - u) * -d * 130, y - (y - 60) * u * u], 92 if last else 48, q, i, form, n * 9)
            if 0 <= b < 22:
                _shards(f, w, x, 10, b, 12, form, 15, 15, 22, n)

    def rain(f, fx, w, q, i, s):
        for k in range(26):
            r = RR[(k * 47 + 21) % 6000]
            t0 = 4 + (c2 - c1 - 12) * k / 26
            b = s - t0
            x, y = X + (r[0] - .5) * 330, 30 + 170 * r[1] * (k % 2)
            way = np.array([d * 200, -620.])
            if 0 <= b < 9:
                _missile(f, fx, w, np.array([x, y]) - way * (1 - b / 9), way, 30 + 14 * r[2], q, i, form, k)
            elif 9 <= b < 21:
                _shards(f, w, x, y, b - 9, 5, form, 11, 13, 12, k)

    def spikes(f, fx, w, q, i, s):
        n = 12
        for k in range(n):
            r = RR[(k * 53 + 3) % 6000]
            u = (k + .4) / n
            b = s - u * (c2 - c1 - 3)
            sink = float(np.clip((c2 - c1 + 30 - s) / 14, 0, 1))
            if b > 0 and sink > 0:
                big = 1.7 if k >= n - 2 and not blocked else 1
                h = (95 + 120 * u + 50 * r[0]) * big * min(1, b / 3.5) * (1 + .18 * max(0, 1 - abs(b - 4) / 4)) * sink
                x = low + (X - low) * min(1, (k + .6) / n)
                for e, c in ((-26, .62), (24, .7), (0, 1)):
                    _spike(f, w, x + e, h * c, 27 * big ** .5, d * (40 + e), form)
                quang(fx, np.array(w.p(x, 20)) / 2, 100 * sink * w.z, _glow(col, .12))
                _shards(f, w, x, 12, b, 5, form, 10, 11, 16, k)

    def tornado(f, fx, w, q, i, s):
        g = min(1, s / 12) * float(np.clip((c2 - c1 + 16 - s) / 12, 0, 1))
        if g <= 0:
            return
        c = x0 + d * 150 + (X - x0 - d * 150) * _ease(s / 24)
        for k in range(11):
            y = 12 + 44 * k
            sway = 16 * np.sin(q * .16 + k * .5)
            _swirl(f, fx, w, c + sway, y, (40 + 16 * k) * g, (9 + 3.4 * k) * g, -q * .55 + k * .8, 4.9, col, (5 + .7 * k) * g * w.z)
        if form["el"] == "fire":
            for k in range(4):
                D.flame(f, fx, w, q, lambda t, k=k: (c + (50 + 34 * k) * np.cos(t * 1.7 + k), 40 + 100 * k), 1.6, 34, 60 + k, 8, glow=.3, cols=tones(col))
        elif form["el"] == "lightning":
            for k in range(3):
                D.bolt(f, fx, w.p(c + 60 * np.sin(i + k), 440), w.p(c + 40 * np.cos(i * 2 + k), 10), col, 3.5 * g * w.z, i // 2 + k * 7, .16, .3)
        for k in range(16):  # đồ vật bị cuốn theo
            r = RR[(k * 31 + 2) % 6000]
            y = (r[0] * 460 + q * 5) % 460
            t = q * .35 + r[1] * 6.28
            if np.sin(t) < .3:
                o = np.array(w.p(c + (50 + .4 * y) * np.cos(t), y))
                _chip(f, o, (9 + 9 * r[2]) * g * w.z, form, k, q * .3) if form["el"] == "earth" or form["extra"] else circ(f, o, (4 + 4 * r[2]) * g * w.z, light)

    def wave(f, fx, w, q, i, s):
        far = c2 - c1
        g = min(1, s / 10) * float(np.clip((far + 18 - s) / 14, 0, 1))
        if g <= 0:
            return
        head = x0 + d * 120 + (X - x0 - d * 60) * min(1.15 if not blocked else .93, s / far)
        H, L = 300 * g, 420
        top = lambda u: H * (u ** 1.7) * (1 + .05 * np.sin(u * 22 + q * .5))
        if form["el"] == "fire" or (form["el"] == "earth" or form["icon"]):
            if form["el"] == "fire":
                for k in range(7):
                    D.flame(f, fx, w, q, lambda t, k=k: (head - d * 52 * k + 20 * np.sin(t + k), 20 + (120 - 14 * k) * abs(np.sin(t * 1.9 + k)) * g), 1.5, 74 * g, 120 + k, 10, glow=.22, cols=tones(col))
            else:
                for k in range(40):
                    r = RR[(k * 17 + 8) % 6000]
                    u = r[0]
                    _chip(f, np.array(w.p(head - d * L * (1 - u) * .8, top(u) * r[1] + 14 * abs(np.sin(q * .5 + k)))), (22 + 24 * r[2]) * w.z, form, k, q * .22 + k)
            return
        us = np.linspace(0, 1, 16)
        for m, cl in ((1, deep), (.82, mid), (.5, light)):
            crest = [w.p(head - d * L * (1 - u), top(u) * m) for u in us]
            curl = [w.p(head + d * (70 * np.sin(t) * m), H * m * (1 - .24 * (1 - np.cos(t)))) for t in np.linspace(0, 2.5, 7)]  # ngọn sóng cuộn
            face = [w.p(head + d * (26 - 60 * np.sin(np.pi * t)) * m, H * .5 * m * (1 - t)) for t in np.linspace(0, 1, 6)]
            poly(f, crest + curl + face + [w.p(head - d * L, -10)], cl)
        quang(fx, np.array(w.p(head - d * 60, H * .5)) / 2, 330 * g * w.z, _glow(col, .3))
        for k in range(26):  # bọt trắng
            r = RR[(k * 23 + 14) % 6000]
            t = (q * .06 + r[0]) % 1
            o = (head + d * (80 * r[1] - 30 + 60 * t), H * (.78 + .35 * r[2]) - 170 * t * t)
            if form["extra"]:
                _chip(f, np.array(w.p(*o)), 13 * g * w.z, form, k, q * .2)
            else:
                circ(f, w.p(*o), (5 + 10 * r[3]) * (1 - t) * g * w.z, (255, 255, 255) if k % 2 else light)

    def slash(f, fx, w, q, i, s):
        for n, t0 in enumerate((0, 12, 24, 34)):
            last = n == 3
            fly = 13 if not last else c2 - c1 - t0
            b = s - t0
            if not 0 <= b < fly + 5:
                continue
            u = b / fly
            c = np.array([x0 + d * 100 + (X - x0 - d * 60) * u, 170.])
            R = (118 if last else 80) * (1 + .3 * u)
            tilt = 0 if last else (.75, -.75, .3)[n]
            fade = float(np.clip((fly + 5 - b) / 5, 0, 1))
            for wide, cl in ((1, deep), (.72, mid), (.36, (255, 255, 255))):
                rim, back = [], []
                for t in np.linspace(-1.35, 1.35, 15):
                    e = np.array([np.cos(t + tilt) * d, np.sin(t + tilt)])
                    rim.append(w.p(*(c + e * R)))
                    back.append(w.p(*(c + e * R - np.array([np.cos(tilt) * d, np.sin(tilt)]) * 58 * wide * fade * np.cos(t * 1.16))))
                poly(f, rim + back[::-1], cl)
            quang(fx, np.array(w.p(*c)) / 2, R * 1.6 * w.z, _glow(col, .5 * fade))
            for k in range(6):
                r = RR[(k * 27 + n * 5) % 6000]
                o = c - [d * (40 + 150 * r[0]), (r[1] - .5) * 180]
                _chip(f, np.array(w.p(*o)), 12 * fade * w.z, form, k, q * .2) if form["extra"] or form["el"] == "earth" else line(f, w.p(*o), w.p(o[0] - d * 60, o[1]), mid, 3 * fade * w.z)

    act = {"bolt": bolt, "ball": ball, "bind": bind, "sky": sky, "rain": rain, "spikes": spikes, "tornado": tornado, "wave": wave, "slash": slash}[move]

    def run(f, fx, w, q, i):
        if c0 + 6 < q < c1:
            charge(f, fx, w, q, i)
        if c1 <= q < c2 + 34:
            act(f, fx, w, q, i, q - c1)
            if blocked:
                _guard(f, fx, w, v, d, q, q - c2 + 8, form)
            if q >= c2:
                f = _burst(f, fx, w, X - (d * 90 if blocked else 0), 60 if move in ("sky", "spikes", "bind") else 150, q - c2, form, .55 if blocked else 1.15 if move in ("ball", "sky") else .85)
        return f

    return run
