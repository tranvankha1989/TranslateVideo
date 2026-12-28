"""Tiếng của một chiêu thức: một bản âm thanh liền mạch khớp với hình, gồm ba đoạn tụ lực, phóng ra và trúng đích.

Mỗi hệ có tiếng tụ lực và tiếng nổ riêng (sét rít như bầy chim, lửa phừng phừng, băng rạn nứt...), mỗi cách tung chiêu có nhịp
phóng riêng. Chất liệu lấy từ tiếng thật có sẵn trong app chồng với tiếng ồn đã lọc; không dùng âm kéo cao dần vì nghe giả.
Độ to cân theo đoạn: tụ lực nhỏ, phóng vừa, trúng đích to nhất.
"""
from functools import lru_cache

import numpy as np
from scipy.signal import fftconvolve

from .mixer import SR, _bp, _lp, _norm, _sound, _speed
from .spells import _air, _fit, _hit, _tex

TAIL = 3.2  # giây còn vang sau khi trúng đích
LEVELS = (.075, .125, .27)  # độ to của ba đoạn
OWN = {"lightning": "bolt", "fire": "ball", "wind": "tornado", "ice": "slash", "light": "sky"}  # cách phóng đã phối riêng cho hệ


def _env(d, *points):
    """Đường âm lượng qua các điểm (giây, mức)."""
    return np.interp(np.arange(int(d * SR)) / SR, [a for a, _ in points], [b for _, b in points])


def _fall(d, k):
    return np.exp(-np.arange(int(d * SR)) / SR * k)


def _even(x):
    return x / (np.sqrt((x ** 2).mean()) + 1e-9) * .2


class Track:
    """a: lúc phóng, b: lúc trúng đích, tính bằng giây từ khi bắt đầu tụ lực."""

    def __init__(self, seed, a, b):
        self.a, self.b, self.n = a, b, int((b + TAIL) * SR)
        self.r, self.x = np.random.default_rng(seed), np.zeros((self.n, 2))

    def put(self, y, at, g=1., pan=0.):
        """pan: một số, hoặc dãy số khi tiếng bay ngang; âm là phía đích, dương là phía người tung chiêu."""
        i = int(at * SR)
        if i < 0:
            y, i = y[-i:], 0
        y = np.asarray(y)[:max(0, self.n - i)] * g
        if not len(y):
            return
        pan = np.interp(np.linspace(0, 1, len(y)), np.linspace(0, 1, len(pan)), pan) if np.ndim(pan) else np.full(len(y), pan)
        self.x[i:i + len(y), 0] += y * np.sqrt((1 - pan) / 2) * 1.414
        self.x[i:i + len(y), 1] += y * np.sqrt((1 + pan) / 2) * 1.414

    def white(self, d):
        return self.r.standard_normal(int(d * SR))

    # ── chất liệu ──
    def birds(self, d, dense, f=(2600, 6200)):
        """Nghìn con chim điện: hàng trăm tiếng chiêm chiếp cực ngắn chồng nhau, thêm tiếng chim thật tua nhanh."""
        n, r = int(d * SR), self.r
        out = np.zeros(n)
        for _ in range(int(d * dense)):
            k = int(SR * r.uniform(.012, .038))
            i, u = r.integers(0, max(1, n - k)), np.linspace(0, 1, k)
            ph = 2 * np.pi * np.cumsum(r.uniform(*f) * (1 + r.choice([-.35, .45, .7]) * np.sin(np.pi * u * r.uniform(.5, 1.2)))) / SR
            y = (np.sin(ph + 1.8 * np.sin(ph * .5)) + .35 * np.sin(2 * ph)) * np.sin(np.pi * u) ** .7 * r.uniform(.25, 1.) ** 2
            out[i:i + k] += y[:n - i]
        bed, real = _sound("bed_birds"), np.zeros(n)
        for v in (1.9, 2.4, 3.1):
            y = _fit(np.roll(_speed(bed, v), r.integers(0, len(bed))), d)[:n]
            real[:len(y)] += _even(y)
        t = np.arange(n) / SR
        buzz = np.convolve(.62 + .38 * np.sign(np.sin(2 * np.pi * (47 + 9 * np.sin(2 * np.pi * 1.3 * t)) * t)), np.ones(60) / 60, "same")
        return _even(np.tanh((_even(out) + _bp(real, 2000, 9500) * .55) * 4) * buzz)

    def crackle(self, d, dense, lo=1400, hi=11000):
        """Tia điện nổ lách tách."""
        n = int(d * SR)
        out = np.zeros(n)
        for _ in range(int(d * dense)):
            i = self.r.integers(0, n)
            k = min(int(SR * self.r.exponential(.006)) + 30, n - i)
            out[i:i + k] += self.r.standard_normal(k) * np.linspace(1, 0, k) ** 1.5 * self.r.pareto(2.2) * .5
        return _even(np.tanh(_bp(out, lo, hi) * 2.5))

    def current(self, d, f=100):
        """Dòng điện cao thế rè."""
        t = np.arange(int(d * SR)) / SR
        j = np.cumsum(self.r.standard_normal(len(t))) / SR * 14
        k = np.arange(0, d + .02, .02)
        return _even(np.tanh(_bp(((f * t + j) % 1 - .5) + .7 * ((f * 1.503 * t + j * 1.3) % 1 - .5), 260, 5200) * 3) * np.interp(t, k, self.r.uniform(.35, 1., len(k))))

    def boom(self, deep=1., bright=2600):
        """Nổ: đập ngực rồi ầm vang."""
        t = np.arange(int(2.6 * SR)) / SR
        out = np.sin(2 * np.pi * np.cumsum(34 + 95 * np.exp(-t * 16)) / SR) * np.exp(-t * 3.1) * deep
        for name, v, g in (("boom", .82, .9), ("cannon", .7, .7), ("boom", .55, .5)):
            y = _norm(_lp(_speed(_sound(name), v), bright))[:len(out)]
            out[:len(y)] += y * g
        return _norm(np.tanh(out * 1.3))

    def roll(self, d, lo, hi, shake=0.):
        """Tiếng ồn lọc trong một dải, có thể rung."""
        x = _bp(self.white(d), lo, hi)
        t = np.arange(len(x)) / SR
        return _even(x * (1 + shake * np.sin(2 * np.pi * (7 + 3 * np.sin(t * 2.1)) * t)))

    def fire(self, d):
        return _even(_fit(_sound("fire"), d) + 0.)

    def gale(self, d, v):
        return _even(_fit(np.roll(_speed(_sound("bed_gale"), v), self.r.integers(0, SR)), d))

    def roar(self, d):
        """Tiếng gầm: hơi thở khàn rung trong cổ họng, trầm dần."""
        t = np.arange(int(d * SR)) / SR
        f = np.interp(t, [0, d * .25, d], [62, 88, 46]) * (1 + .05 * np.sin(2 * np.pi * 6 * t))
        x = np.tanh(3 * np.sin(2 * np.pi * np.cumsum(f) / SR + 1.6 * np.sin(2 * np.pi * np.cumsum(f * .5) / SR))) + .9 * self.r.standard_normal(len(t))
        x = _bp(x, 90, 420) + .8 * _bp(x, 480, 1100) + .35 * _bp(x, 1700, 3200)
        rasp = .6 + .4 * np.sin(2 * np.pi * np.cumsum(f * .5) / SR)
        return _even(np.tanh(_even(x) * 5) * rasp) * _env(d, (0, 0), (.12, 1.), (d * .6, .9), (d, 0))

    def spin(self, d, f0, f1, depth=.55):
        t = np.arange(int(d * SR)) / SR
        return 1 - depth + depth * np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, len(t))) / SR)

    def freeze(self, d, dense):
        """Băng đông cứng: rạn nứt li ti."""
        n = int(d * SR)
        out, w = np.zeros(n), int(.05 * SR)
        for _ in range(int(d * dense)):
            y = _bp(_speed(_sound("crack"), self.r.uniform(1.5, 3.4)), 900, 11000)[:w]
            y = y * np.linspace(1, 0, w)[:len(y)]
            i = self.r.integers(0, max(1, n - len(y)))
            out[i:i + len(y)] += y[:n - i] * self.r.uniform(.2, 1.)
        return _even(out)

    def choir(self, d):
        """Hợp xướng hơi thở (tiếng ồn quanh vài cao độ), không phải tiếng chuông."""
        return _even(sum(_bp(self.white(d), f * .96, f * 1.04) * g for f, g in ((310, 1.), (465, .8), (620, .7), (930, .45), (1240, .3))))

    def rubble(self, d, dense):
        """Đất đá lăn, va vào nhau."""
        n = int(d * SR)
        out = _bp(self.white(d), 45, 230)[:n] * .35
        for _ in range(int(d * dense)):
            y, i = _speed(_sound("stone"), self.r.uniform(.6, 1.7)), self.r.integers(0, n)
            out[i:i + len(y)] += _norm(y)[:n - i] * self.r.uniform(.1, .6)
        return _even(out)

    def texture(self, el, d):
        """Chất liệu đặc trưng của hệ, dùng khi hệ đó đi với cách tung chiêu của hệ khác."""
        if el == "lightning":
            return _even(self.birds(d, 170) + .7 * self.crackle(d, 160) + .5 * self.current(d))
        if el in ("fire", "wind", "ice", "light", "earth"):
            return {"fire": self.fire, "wind": lambda d: self.gale(d, 1.3), "ice": lambda d: self.freeze(d, 80), "light": self.choir, "earth": lambda d: self.rubble(d, 11)}[el](d)
        return _even(_tex(el, d, self.r, 1.5))

    def stones(self, at, count, spread=1.1, g=.26):
        for _ in range(count):
            self.put(_norm(_speed(_sound("stone"), self.r.uniform(.6, 1.5))), at + self.r.uniform(0, spread), self.r.uniform(.08, g), self.r.uniform(-.7, .7))

    def glass(self, v):
        return _norm(_speed(_sound("glass"), v))


# ── Tụ lực ──
def charge(s, el):
    A = s.a
    if el == "lightning":
        s.put(s.birds(A, 150) * _env(A, (0, 0), (.3, .25), (A - .48, .95), (A - .06, 1.), (A, .1)), 0, 1.05, .35)
        s.put(s.crackle(A, 120) * _env(A, (0, .15), (A - .4, .8), (A - .05, .9), (A, .1)), 0, .8, .3)
        s.put(s.current(A, 92) * _env(A, (0, 0), (A - .3, .8), (A - .05, .9), (A, .05)), 0, .5, .3)
        s.put(_norm(_sound("thunder_01")), A - .40, .62, .2)  # sét giáng xuống mũi kiếm
        s.put(_norm(_bp(s.white(.3), 900, 12000) * _fall(.3, 26)), A - .385, .75, .15)
        s.put(s.boom(.7, 900), A - .38, .33, .2)
    elif el == "fire":
        s.put(s.fire(A) * _env(A, (0, .15), (A - .3, 1.1), (A, .9)), 0, 1.5, .35)
        s.put(s.roll(A, 45, 260, .35) * _env(A, (0, .1), (A - .1, 1.2), (A, .7)), 0, 1.5, .3)
        s.put(s.roll(A, 300, 1500, .5) * _env(A, (0, 0), (.9, .3), (A - .05, .85), (A, .3)), 0, .8, .3)
    elif el == "wind":
        s.put(s.gale(A, 1.25) * _env(A, (0, .1), (A - .3, 1.1), (A, .8)) * s.spin(A, 1.5, 4), 0, 1.5, .3)
        s.put(s.roll(A, 500, 1900) * _env(A, (0, 0), (A - .2, .8), (A, .5)) * s.spin(A, 1.5, 4, .8), 0, .8, .3)
    elif el == "ice":
        s.put(s.freeze(A, 46) * _env(A, (0, .2), (A - .2, 1.1), (A, .6)), 0, 1.25, .3)
        s.put(s.roll(A, 2600, 9000) * _env(A, (0, 0), (A - .2, .45), (A, .2)), 0, .6, .3)
        s.put(s.roll(A, 50, 200) * _env(A, (0, 0), (A - .2, 1.), (A, .4)), 0, 1.1, .3)
        s.put(s.crackle(A, 60) * _env(A, (0, .1), (A - .2, .6), (A, .2)), 0, .55, .3)
    elif el in ("light", "custom"):
        s.put(s.choir(A) * _env(A, (0, 0), (A - .3, 1.), (A, .8)), 0, .85, .3)
        s.put(s.roll(A, 40, 170, .2) * _env(A, (0, 0), (A - .2, 1.2), (A, .8)), 0, 1.5, .3)
        s.put(s.roll(A, 2500, 8000, .7) * _env(A, (0, 0), (A - .2, .45), (A, .3)), 0, .5, .3)
    else:
        s.put(s.texture(el, A) * _env(A, (0, .1), (A - .3, 1.1), (A, .6)), 0, 1.4, .3)
        s.put(s.roll(A, 45, 210, .3) * _env(A, (0, 0), (A - .15, 1.1), (A, .6)), 0, 1.3, .3)


# ── Phóng ra ──
def release(s, el, move):
    A, L, own = s.a, s.b - s.a, OWN.get(el) == move
    tex = lambda d: s.texture(el, d)
    if move == "bolt":
        if el == "lightning":
            s.put(s.birds(L + .05, 300, (2900, 7200)) * _env(L + .05, (0, 1), (L - .04, .8), (L, .15)), A, 1.15, [.3, -.3])
            s.put(s.current(L, 118) * _env(L, (0, 1), (L - .03, .75), (L, .1)), A, .85, [.3, -.4])
        else:
            s.put(tex(L) * _env(L, (0, 1), (L, .7)), A, 1.4, [.3, -.3])
        for t, g in ((0, 1.), (14 / 30, .8), (28 / 30, .85), (41 / 30, .95)):
            s.put(_norm(_bp(s.white(.34), 700, 11500) * _fall(.34, 15) + _lp(s.white(.34), 180) * _fall(.34, 9) * 2.4), A + t, .62 * g, -.15)
            s.put((s.crackle(.4, 420) if el == "lightning" else tex(.4)) * _fall(.4, 5), A + t, 1.5 * g, -.3)
    elif move in ("ball", "beam"):
        beam = move == "beam"
        g = _env(L + .1, (0, 1.), (L - .03, 1.1), (L + .1, .1)) if beam else _env(L + .1, (0, .9), (.25, .6), (L * .6, .8), (L - .03, 1.5), (L + .1, .1))
        way, f = [.3, -.1, -.2] if beam else [.35, .1, -.35], np.linspace(0, 1, len(g))
        s.put(s.roll(L + .1, 55, 380, .45) * g, A, 2.1, way)
        s.put((s.roll(L + .1, 350, 1300) * (1 - f) + s.roll(L + .1, 800, 3000) * f) * g, A, .8 if beam else 1.15, way)
        s.put((s.fire(L + .1) if el == "fire" else tex(L + .1)) * g, A, 1.6, [.3, -.3])
        s.put(_norm(_lp(s.white(.6), 420) * _fall(.6, 7)), A, .7, .3)
        if beam:
            s.put(s.boom(.8, 1200), A, .6, .3)
    elif move == "tornado":
        d = L + .25
        g = _env(d, (0, .5), (.35, 1.), (L, 1.25), (d, 0))
        for v, f, k, p in ((1., (3, 5.5), 1.9, [.3, -.4]), (1.5, (3.3, 6), 1.2, [.1, -.5]), (.6, (2, 3.5), 1.5, [.3, -.3])):
            s.put(s.gale(d, v) * g * s.spin(d, *f), A, k, p)
        s.put(s.roll(d, 60, 300, .4) * g, A, 1.7, [.3, -.3])
        s.put(s.roll(d, 1500, 5200) * g * s.spin(d, 4, 8, .85), A, .6, [.4, -.5])
        s.put((_even(_fit(_sound("bed_leaves"), d)) if own else tex(d)) * g, A, .9 if own else 1.5, [.2, -.4])
        s.stones(A + .4, 7, L - .5, .14)
    elif move == "slash":
        for t, fly, to in ((0, 13, .85), (12, 13, .85), (24, 13, .95), (34, 16, 1.3)):
            t, f = t / 30, fly / 30
            s.put(_norm(_bp(_air(s.r, .30, 5200, 700), 300, 9000) * np.hanning(int(.30 * SR))), A + t - .05, .95 * to, [.35, -.1])
            s.put(_norm(_sound(f"swish_0{s.r.integers(0, 9)}")), A + t - .03, .6 * to, .25)
            s.put((s.freeze(f + .1, 90) if el == "ice" else tex(f + .1)) * _env(f + .1, (0, .4), (f, 1), (f + .1, .2)), A + t, to, [.2, -.35])
            if el in ("ice", "lightning"):
                s.put(s.crackle(f, 130), A + t, .6 * to, [.2, -.35])
            if to < 1.2:
                if el == "ice":
                    s.put(s.glass(s.r.uniform(.9, 1.2)), A + t + f, .5, -.35)
                s.put(_norm(_sound("crack")), A + t + f, .42, -.35)
                s.put(_norm(_lp(_sound("hit_03"), 500)), A + t + f, .6, -.3)
    elif move == "sky":
        s.put((s.choir(L + .1) if el in ("light", "custom") else tex(L + .1)) * _env(L + .1, (0, .6), (L, 1.2), (L + .1, .1)), A, .75, -.2)
        s.put(s.roll(L, 38, 150, .3) * _env(L, (0, .6), (L, 1.7)), A, 1.7, -.2)
        for j in range(11):  # mưa kiếm cắm xuống
            t, p, g = A + (6 + j * 3.3) / 30, s.r.uniform(-.7, .2), s.r.uniform(.75, 1.)
            s.put(_norm(_air(s.r, .24, 5200, 1100)) * np.linspace(.1, 1, int(.24 * SR)), t, .38 * g, p)
            y = _norm(_speed(_sound(f"sword_0{j % 10}"), s.r.uniform(.72, .9)))[:int(.35 * SR)]
            s.put(y * _fall(.35, 9)[:len(y)], t + 7 / 30, .34 * g, p)
            s.put(_norm(_lp(_sound("thud_00"), 900)), t + 7 / 30, .55 * g, p)
        d = 17 / 30 + .02  # đại kiếm giáng xuống
        s.put(_norm(_air(s.r, d, 4200, 260)) * np.linspace(.05, 1, int(d * SR)) ** 2, s.b - d, 1.25, -.2)
        s.put(_norm(_lp(s.white(d), 300) * np.linspace(0, 1, int(d * SR)) ** 2), s.b - d, 1., -.2)
    elif move == "rain":
        s.put(tex(L) * _env(L, (0, .4), (L, 1.)), A, .9, -.2)
        s.put(s.roll(L, 40, 180, .3) * _env(L, (0, .4), (L, 1.2)), A, 1.2, -.2)
        hits = [_norm(_hit(el, s.r))[:int(.3 * SR)] * _fall(.3, 13) for _ in range(5)]
        for j in range(30):
            t, p, g = A + (12 + j * (L * 30 - 13) / 30) / 30, s.r.uniform(-.75, .25), s.r.uniform(.5, 1.)
            if t < s.b:
                s.put(_norm(_air(s.r, .2, 4600, 1200)) * np.linspace(.1, 1, int(.2 * SR)), t - .2, .28 * g, p)
                s.put(_speed(hits[j % 5], s.r.uniform(.85, 1.3)), t, .5 * g, p)
    elif move == "spikes":
        s.put(s.rubble(L, 14) * _env(L, (0, .7), (L, 1.4)), A, 1.5, [.35, -.3])
        s.put(tex(L) * _env(L, (0, .5), (L, 1.1)), A, .9, [.35, -.3])
        for j in range(22):
            u = (j + .5) / 22
            s.put(_norm(_speed(_sound("crack" if j % 2 else "stone"), s.r.uniform(.8, 1.4))), A + u * (L - .1), .35 + .45 * u, .35 - .65 * u)
            s.put(_norm(_lp(_sound("thud_00"), 700)), A + u * (L - .1), .3 + .4 * u, .35 - .65 * u)
    elif move == "bind":
        s.put(s.rubble(.5, 20) * _env(.5, (0, 1), (.5, .5)), A, 1.4, [.35, -.3])
        s.put(tex(L) * _env(L, (0, .4), (.45, 1.), (L, 1.2)), A, 1.4, [.2, -.3])
        s.put(s.roll(L, 50, 260, .5) * _env(L, (0, .2), (L, 1.4)), A, 1.4, -.25)
        for j, t in enumerate((.42, .58, .74, .9, 1.2, 1.42)):  # từng vòng khép lại
            s.put(_norm(_speed(_sound("stone" if el in ("earth", "ice") else "swoosh_04"), .9 + .08 * j)), A + t, .55, -.3)
            s.put(_norm(_lp(_sound("thud_00"), 800)), A + t + .05, .5, -.3)
    elif move == "summon":  # cổng mở, tiếng gầm, thân lướt qua hai lượt
        s.put(s.roll(.7, 60, 700, .3) * _env(.7, (0, .3), (.2, 1.), (.7, .1)), A - .2, 1.3, .35)
        s.put(s.roar(1.25), A - .05, 1.5, [.35, 0, -.4])
        s.put(tex(L) * _env(L, (0, .5), (22 / 30, 1.2), (L * .8, .5), (L, 1.3)), A, 1.1, [.35, -.5, -.2])
        for t, g in ((22 / 30, 1.), (L, 1.2)):
            s.put(_norm(_air(s.r, .5, 3000, 260)) * np.hanning(int(.5 * SR)), A + t - .3, 1. * g, [.4, -.4])
        s.put(_norm(_lp(_sound("hit_03"), 700)), A + 22 / 30, .8, -.25)
    elif move == "drop":  # treo nặng trên đầu rồi ập xuống
        s.put(s.roll(L, 32, 150, .25) * _env(L, (0, .3), (L - .3, 1.3), (L, 1.7)), A, 2., -.2)
        s.put(tex(L) * _env(L, (0, .4), (L - .3, .8), (L, .5)), A, .8, -.2)
        d = .55
        s.put(_norm(_air(s.r, d, 3600, 200)) * np.linspace(.05, 1, int(d * SR)) ** 2, s.b - d, 1.6, -.2)
        s.put(_norm(_lp(s.white(d), 260) * np.linspace(0, 1, int(d * SR)) ** 2), s.b - d, 1.2, -.2)
    elif move == "clone":  # từng bóng bật ra, lướt tới, chém
        for n in range(5):
            s.put(_norm(_bp(s.white(.22), 250, 3200) * _fall(.22, 14)), A - .33 + n * 2 / 30, .5, .3 - .1 * n)
        for t, g in ((12, .9), (22, .9), (32, 1.), (L * 30, 1.2)):
            t = A + t / 30
            s.put(_norm(_bp(_air(s.r, .32, 5200, 600), 300, 9000) * np.hanning(int(.32 * SR))), t - .2, 1.1 * g, [.4, -.3])
            s.put(_norm(_sound(f"swish_0{s.r.integers(0, 9)}")), t - .08, .7 * g, -.2)
            s.put(_norm(_lp(_sound("hit_03"), 900)), t, .55 * g, -.25)
        s.put(tex(L) * _env(L, (0, .3), (L, .9)), A, .6, -.2)
    elif move == "array":  # tám cột cắm xuống, trận rung, ba nhịp dội vào giữa
        for k in range(8):
            t, p = A + (3 + 1.5 * k) / 30, -.2 + .45 * np.cos(k * .785 + .2)
            s.put(_norm(_lp(_sound("thud_00"), 900)), t, .75, p)
            s.put(_norm(_speed(_sound("stone"), .7 + .05 * k)), t, .4, p)
        s.put(s.roll(L, 45, 240, .4) * _env(L, (0, .1), (.5, .8), (L, 1.5)), A, 1.7, -.2)
        s.put(tex(L) * _env(L, (0, .1), (.5, .9), (L, 1.3)), A, 1.2, -.2)
        for t in (14, 27, 40):
            s.put(_norm(_bp(s.white(.35), 200, 5200) * _fall(.35, 11)), A + t / 30, .75, -.2)
            s.put(_norm(_lp(_sound("hit_03"), 600)), A + t / 30, .7, -.2)
    else:  # wave
        g = _env(L, (0, .4), (L * .6, 1.), (L, 1.5))
        s.put(s.roll(L, 40, 320, .25) * g, A, 2.2, [.35, -.3])
        s.put(tex(L) * g, A, 1.7, [.35, -.3])
        s.put(s.roll(L, 700, 5000) * g * s.spin(L, 1.5, 3, .3), A, .9 if el in ("water", "wind") else .5, [.35, -.3])
        s.put(_norm(_speed(_sound("splash" if el == "water" else "swoosh_04"), .6)), A, .8, .3)


# ── Trúng đích ──
def impact(s, el, move):
    B = s.b
    if el == "lightning":
        s.put(s.boom(), B, 1.05, -.2)
        s.put(_norm(_bp(s.white(.5), 1000, 13000) * _fall(.5, 13)), B - .01, .95, -.2)
        s.put(_norm(_sound("thunder_00")), B + .02, .85, -.1)
        s.put(s.birds(1.6, 120) * _fall(1.6, 2.8), B + .06, .75, -.25)
        s.put(s.crackle(2.2, 130) * _fall(2.2, 1.7), B + .1, .85, -.2)
    elif el == "fire":
        s.put(s.boom(1.1, 3200), B, 1.15, -.2)
        s.put(_norm(_bp(s.white(1.1), 180, 3600) * _fall(1.1, 4.2)), B, .95, -.15)
        s.put(s.boom(.6, 1200), B + .17, .5, .1)
        s.put(s.fire(3.) * _fall(3., 1.1), B + .08, 2.4, -.2)
        s.put(s.roll(2.6, 40, 190, .3) * _fall(2.6, 1.3), B + .1, 1.8)
        s.stones(B + .35, 9)
    elif el == "wind":
        s.put(s.boom(.9, 1100), B, .8, -.2)
        s.put(_norm(_air(s.r, 1.3, 3200, 220)) * _fall(1.3, 3.), B - .02, 1.15, [-.2, .5])
        s.put(_norm(_air(s.r, 1., 1800, 300)) * _fall(1., 3.5), B + .1, .7, [-.2, -.8])
        s.put(s.gale(2.6, .9) * _fall(2.6, 1.4), B + .05, 1.7)
    elif el == "ice":
        s.put(s.boom(.95, 1300), B, .95, -.2)
        for name, v, at, g, p in (("glass", .62, 0, 1., -.2), ("glass", .95, .05, .7, .1), ("crack", .6, .02, .8, -.3), ("stone", .7, .06, .6, 0.)):
            s.put(_norm(_speed(_sound(name), v)), B + at, g, p)
        s.put(s.freeze(1.2, 80) * _fall(1.2, 2.2), B + .05, 1.4, -.2)
        s.put(s.roll(1.8, 2800, 10000) * _fall(1.8, 2.6), B, .9)
        for _ in range(12):
            s.put(s.glass(s.r.uniform(1.5, 2.6)), B + .4 + s.r.uniform(0, 1.), s.r.uniform(.05, .16), s.r.uniform(-.8, .6))
        s.put(s.freeze(.9, 60) * _fall(.9, 1.6), B + 1.55, .9, -.2)
    elif el in ("light", "custom"):
        s.put(s.boom(1.2, 2600), B, 1.2, -.2)
        if move == "sky":
            s.put(_norm(_speed(_sound("sword_04"), .42)), B, .55, -.2)
        s.put(_norm(_speed(_sound("stone"), .5)), B + .02, .8)
        s.put(_norm(_sound("thunder_00")), B + .04, .8)
        s.put(s.boom(.8, 900), B + .22, .5)
        s.put(s.choir(2.8) * _fall(2.8, 1.2), B + .1, .95)
        s.put(s.roll(2.4, 40, 170, .25) * _fall(2.4, 1.4), B + .1, 1.7)
        s.stones(B + .35, 9, 1.)
    else:  # nước, đất, độc, bóng tối
        s.put(s.boom(1.1 if el in ("earth", "dark") else .8, 1500), B, 1., -.2)
        s.put(_norm(_hit(el, s.r)), B, 1.1, -.2)
        s.put(s.texture(el, 2.4) * _fall(2.4, 1.7), B + .06, 1.5, -.15)
        s.put(s.roll(2.2, 40, 180, .25) * _fall(2.2, 1.6), B + .08, 1.4)
        if el == "earth":
            s.put(_norm(_speed(_sound("crack"), .55)), B + .02, .9, -.2)
            s.stones(B + .2, 18, 1.4, .4)


@lru_cache(maxsize=24)
def track(el, move, a, b, blocked=False):
    """Bản âm thanh hai kênh của một chiêu; người tung chiêu ở bên phải."""
    s = Track(11 + sum(map(ord, el + move)), a, b)
    charge(s, el)
    release(s, el, move)
    impact(s, el, move)
    x, T, d = s.x, np.arange(s.n) / SR, s.n / SR
    level = lambda t0, t1: np.sqrt((x[int(t0 * SR):int(t1 * SR)] ** 2).mean()) + 1e-9
    k = [LEVELS[0] / level(.35, a - .1), LEVELS[1] / level(a, b - .1), LEVELS[2] * (.55 if blocked else 1) / level(b, b + .6)]
    g = np.interp(T, [0, a - .03, a, b - .02, b, d], [k[0], k[0], k[1], k[1], k[2], k[2]])
    # hụt hơi một thoáng trước khi phóng và trước khi nổ thì cú sau nghe mạnh hơn
    hold = np.interp(T, [0, b - .05, b - .015, b, d], [1, 1, .4, 1, 1]) if el == "lightning" else np.interp(T, [0, a - .11, a - .05, a - .01, a, b - .06, b - .02, b, d], [1, 1, .25, .25, 1, 1, .35, 1, 1])
    x = x * (g * hold)[:, None]
    r, n = np.random.default_rng(3), int(1.9 * SR)
    room = np.stack([_lp(r.standard_normal(n) * _fall(1.9, 3.6)[:n], 3600) for _ in range(2)], 1)
    room /= np.sqrt((room ** 2).sum(0))
    x = x + .17 * np.stack([fftconvolve(x[:, c], room[:, c])[:s.n] for c in range(2)], 1)
    x *= np.interp(T, [0, d - .7, d], [1, 1, 0])[:, None]
    return np.where(np.abs(x) > .7, np.sign(x) * (.7 + .27 * np.tanh((np.abs(x) - .7) / .27)), x)
