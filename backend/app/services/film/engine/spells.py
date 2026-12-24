"""Tiếng của chiêu thức. Mỗi hệ có chất liệu riêng, mỗi cách tung chiêu có nhịp riêng.

Một chiêu nghe thành bốn đoạn: tụ lực, tung ra, trúng đích, dư âm. Chất liệu lấy từ tiếng thật có sẵn (lửa, đá, nước, sấm,
kính, kim loại) chồng với tiếng tạo bằng công thức.
"""
from functools import lru_cache

import numpy as np

from .mixer import SR, _bp, _lp, _norm, _sound, _speed

ELEMENTS = ("lightning", "fire", "wind", "water", "earth", "ice", "poison", "light", "dark", "custom")


def _t(d):
    return np.arange(int(d * SR)) / SR


def _fit(x, d):
    """Cắt hoặc lặp cho vừa d giây."""
    n = int(d * SR)
    return np.resize(x, n) if len(x) < n else x[:n]


def _add(out, x, at, g=1.):
    i = int(max(0, at) * SR)
    x = x[:max(0, len(out) - i)]
    out[i:i + len(x)] += x * g


def _sweep(f, d):
    """Sóng sin có cao độ chạy theo đường f(u), u từ 0 tới 1."""
    u = np.linspace(0, 1, int(d * SR), endpoint=False)
    return np.sin(2 * np.pi * np.cumsum(f(u)) / SR)


def _air(rng, d, f0, f1, width=.7):
    """Luồng gió có cao độ trượt từ f0 tới f1: trộn dần bốn dải tiếng ồn."""
    n, u = rng.standard_normal(int(d * SR)), np.linspace(0, 1, int(d * SR), endpoint=False)
    out = np.zeros_like(u)
    for k in range(4):
        c = f0 * (f1 / f0) ** (k / 3)
        out += _bp(n, c * (1 - width / 2), min(c * (1 + width / 2), 15000)) * np.maximum(0, 1 - abs(u * 3 - k)) * (1000 / c) ** .15
    return out


def _tex(el, d, rng, dense=1.):
    """Chất liệu của hệ, kéo dài d giây, độ to quanh 1."""
    t = _t(d)
    n = len(t)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    if el == "lightning":
        gate = np.zeros(n)
        for _ in range(int(34 * d * dense) + 2):
            i, k = rng.integers(0, max(1, n - 200)), int(SR * rng.uniform(.002, .018))
            gate[i:i + k] += rng.uniform(.4, 1.6) * np.linspace(1, 0, len(gate[i:i + k])) ** 2
        buzz = np.sign(np.sin(2 * np.pi * 96 * t)) * (.5 + .5 * np.sin(2 * np.pi * 13 * t))
        return _bp(noise, 1800, 11000) * gate * 1.5 + _bp(buzz, 300, 3200) * .22
    if el == "fire":
        x = _fit(_sound("fire"), d)
        return _norm(x) * 1.1 + _bp(noise, 90, 700) * (1 + .5 * np.sin(2 * np.pi * 7 * t + 2 * np.sin(5 * t))) * .9
    if el == "wind":
        swirl = .55 + .45 * np.sin(2 * np.pi * 1.7 * t)
        return _bp(noise, 260, 900) * swirl * 1.6 + _bp(noise[::-1], 1100, 2600) * (1 - swirl) * 1.3
    if el in ("water", "poison"):
        low = el == "poison"
        for _ in range(int((26 if low else 38) * d * dense) + 3):  # bọt nước
            b = rng.uniform(.03, .11)
            f0 = rng.uniform(140, 420) if low else rng.uniform(320, 1300)
            _add(out, _sweep(lambda u: f0 * (1 + 1.1 * u), b) * np.hanning(int(b * SR)), rng.uniform(0, d), rng.uniform(.2, .7))
        return out * (.9 if low else .6) + (_bp(noise, 3800, 9500) * (.35 + .3 * np.sin(2 * np.pi * 3 * t)) * .45 if low else _bp(noise, 350, 2400) * .7)
    if el == "earth":
        out = _lp(noise, 95) * 5
        for _ in range(int(11 * d * dense) + 2):
            _add(out, _speed(_sound(("stone", "crack")[rng.integers(2)]), rng.uniform(.7, 1.7)), rng.uniform(0, d), rng.uniform(.15, .5))
        return out
    if el == "ice":
        for _ in range(int(30 * d * dense) + 4):  # tinh thể lanh canh
            b, f0 = rng.uniform(.12, .5), rng.uniform(2100, 6800)
            _add(out, np.sin(2 * np.pi * f0 * _t(b)) * np.exp(-_t(b) * 14), rng.uniform(0, d), rng.uniform(.08, .3))
        return out + _bp(noise, 5200, 12000) * .16
    if el == "light":
        for k, f0 in enumerate((440, 554.4, 659.3, 880, 1318.5)):  # hợp âm trưởng ngân như chuông
            out += np.sin(2 * np.pi * f0 * t + 1.5 * np.sin(2 * np.pi * (4.2 + k * .3) * t)) * .22 / (1 + .25 * k)
        for _ in range(int(12 * d * dense) + 2):
            b, f0 = .5, rng.choice([1760, 2217, 2637, 3520])
            _add(out, np.sin(2 * np.pi * f0 * _t(b)) * np.exp(-_t(b) * 8), rng.uniform(0, d), .13)
        return out
    if el == "dark":
        saw = sum(((f0 * t) % 1 - .5) for f0 in (46, 46.7, 69.4))
        growl = _lp(saw, 420) * (.6 + .4 * np.sin(2 * np.pi * 21 * t))
        return growl * 1.1 + _bp(noise, 500, 1500) * (.5 + .5 * np.sin(2 * np.pi * 2.3 * t)) ** 3 * .6
    return _tex("lightning", d, rng, dense * .5) * .6 + _tex("light", d, rng, dense) * .7


def _hit(el, rng):
    """Mảng nổ đặc trưng lúc chất liệu đập vào đích (chưa có tiếng nổ trầm)."""
    if el == "lightning":
        crack = _bp(rng.standard_normal(int(.35 * SR)), 1200, 12000) * np.exp(-_t(.35) * 22) * 3
        return _mix(1.5, (_norm(_sound("thunder_01")), 0, .9), (_norm(crack), 0, 1.))
    if el == "fire":
        return _mix(1.6, (_norm(_air(rng, .7, 900, 130)) * np.exp(-_t(.7) * 3), 0, 1.), (_norm(_tex("fire", 1.5, rng)) * np.exp(-_t(1.5) * 2.2), .04, .7))
    if el == "wind":
        return _mix(1.3, (_norm(_air(rng, .8, 2400, 240)) * np.exp(-_t(.8) * 3.2), 0, 1.), (_norm(_sound("swoosh_04")), .02, .6))
    if el == "water":
        return _mix(1.6, (_norm(_sound("splash")), 0, 1.), (_norm(_speed(_sound("splash"), .6)), .05, .8), (_norm(_tex("water", 1.2, rng)) * np.exp(-_t(1.2) * 3), .15, .4))
    if el == "earth":
        return _mix(1.7, (_norm(_speed(_sound("stone"), .55)), 0, 1.), (_norm(_sound("crack")), .01, .6), (_norm(_speed(_sound("stone"), 1.2)), .2, .4), (_norm(_speed(_sound("stone"), 1.5)), .36, .25))
    if el == "ice":
        return _mix(1.6, (_norm(_sound("glass")), 0, 1.), (_norm(_speed(_sound("glass"), 1.5)), .06, .5), (_norm(_sound("crack")), 0, .5), (_norm(_tex("ice", 1.2, rng)) * np.exp(-_t(1.2) * 3), .1, .5))
    if el == "poison":
        hiss = _bp(rng.standard_normal(int(1.2 * SR)), 3000, 9000) * np.exp(-_t(1.2) * 2.6)
        return _mix(1.5, (_norm(_speed(_sound("splash"), .75)), 0, .8), (_norm(hiss), .05, .6), (_norm(_tex("poison", 1.2, rng)) * np.exp(-_t(1.2) * 2), .1, .6))
    if el == "light":
        bell = sum(np.sin(2 * np.pi * f0 * _t(1.8)) * np.exp(-_t(1.8) * k) for f0, k in ((523, 2), (784, 2.6), (1319, 3.4), (2637, 5)))
        return _mix(1.8, (_norm(bell), 0, 1.), (_norm(_air(rng, .5, 500, 4000)) * np.exp(-_t(.5) * 4), 0, .5))
    if el == "dark":
        drop = _sweep(lambda u: 170 * (1 - u) ** 2 + 30, 1.2) * np.exp(-_t(1.2) * 1.8)
        return _mix(1.6, (_norm(drop), 0, 1.), (_norm(_tex("dark", 1.4, rng)) * np.exp(-_t(1.4) * 2), 0, .8), (_norm(_lp(_sound("cannon"), 700)), 0, .6))
    return _mix(1.7, (_hit("light", rng), 0, .7), (_hit("lightning", rng), 0, .6))


def _mix(d, *parts):
    out = np.zeros(int(d * SR))
    for x, at, g in parts:
        _add(out, x, at, g)
    return _norm(np.tanh(_norm(out) * 1.4))


@lru_cache(maxsize=96)
def cast(el, d=1.55):
    """Tụ lực: chất liệu dày dần lên, cao độ kéo lên, hụt hơi ngay trước khi bung."""
    rng = np.random.default_rng(ELEMENTS.index(el) * 7 + 1)
    t = _t(d)
    u = t / d
    x = _norm(_tex(el, d, rng, .8)) * u ** 1.4
    base = {"dark": (38, 74), "earth": (34, 62), "fire": (60, 190), "poison": (70, 150), "water": (90, 260), "wind": (160, 620),
            "lightning": (90, 720), "ice": (420, 1250), "light": (220, 660), "custom": (110, 520)}[el]
    tone = _sweep(lambda k: base[0] + (base[1] - base[0]) * k ** 2, d) * u ** 1.6
    x = x + tone * (.42 if base[1] < 300 else .16) + _norm(_lp(rng.standard_normal(len(t)), 120)) * u ** 2 * (.5 if el in ("earth", "dark", "fire") else .2)
    x[-int(.05 * SR):] *= np.linspace(1, 0, int(.05 * SR))
    return _norm(x)


@lru_cache(maxsize=128)
def go(el, move):
    """Tung ra: một nhịp của chiêu, nghe được cả hệ lẫn cách đánh."""
    rng = np.random.default_rng(ELEMENTS.index(el) * 31 + sum(map(ord, move)))
    tex = lambda d, k: _norm(_tex(el, d, rng, 1.6)) * np.exp(-_t(d) * k)
    if move == "beam":  # luồng chưởng kéo dài
        d = 1.75
        t = _t(d)
        body = _norm(_tex(el, d, rng, 2)) * .8 + _norm(_lp(rng.standard_normal(len(t)), 300)) * .8 + np.sin(2 * np.pi * 62 * t) * .5
        return _norm(body * np.minimum(1, t / .03) * np.minimum(1, (d - t) / .12))
    if move == "ball":  # quả cầu rời tay, bay kèm tiếng gầm
        return _mix(1.1, (_norm(_sweep(lambda u: 210 - 150 * u, .4) * np.exp(-_t(.4) * 5)), 0, 1.), (tex(1.1, 1.6), 0, .9), (_norm(_air(rng, .9, 260, 900)) * np.hanning(int(.9 * SR)), .05, .5))
    if move == "bind":  # xiềng xích siết lại
        return _mix(.9, (tex(.8, 3.5), 0, .8), *((_norm(_sound(f"metal_0{k % 3}")), .05 + .07 * k, .5) for k in range(5)), (_norm(_speed(_sound("stone"), .8)), 0, .5))
    if move == "sky":  # rít từ trên cao lao xuống
        return _mix(.9, (_norm(_air(rng, .32, 4200, 500)) * np.linspace(.2, 1, int(.32 * SR)), 0, .8), (_hit(el, rng), .22, 1.))
    if move == "rain":  # nhiều mảnh nhỏ cắm xuống
        return _mix(.75, *((_norm(_hit(el, rng))[:int(.22 * SR)] * np.exp(-_t(.22) * 16), .075 * k + rng.uniform(0, .03), rng.uniform(.4, .9)) for k in range(8)))
    if move == "spikes":  # gai đâm lên từng cái
        return _mix(.8, *((_norm(_speed(_sound("crack" if k % 2 else "stone"), 1.1 + .12 * k)), .08 * k, .7) for k in range(5)), (tex(.7, 3), 0, .7))
    if move == "tornado":  # gió xoáy vòng quanh
        t = _t(1.1)
        spin = .45 + .55 * np.sin(2 * np.pi * (2.4 + 1.8 * t) * t) ** 2
        return _norm((_norm(_air(rng, 1.1, 300, 1300)) + _norm(_tex(el, 1.1, rng, 1.4)) * .6) * spin * np.minimum(1, (1.1 - t) / .25))
    if move == "wave":  # sóng dâng rồi đổ
        t = _t(1.2)
        swell = np.minimum(1, (t / .55) ** 1.6) * np.minimum(1, (1.2 - t) / .4)
        return _norm((_norm(_tex(el, 1.2, rng, 1.8)) + _norm(_lp(rng.standard_normal(len(t)), 520)) * .9) * swell)
    if move == "slash":  # lưỡi chém xé gió
        ring = sum(np.sin(2 * np.pi * f0 * _t(.6)) for f0 in (2350, 3710, 5280)) * np.exp(-_t(.6) * 9)
        return _mix(.7, (_norm(_air(rng, .22, 3800, 900)) * np.hanning(int(.22 * SR)), 0, 1.), (_norm(ring), .05, .28), (tex(.55, 6), .04, .8))
    return _mix(.8, (_hit(el, rng)[:int(.6 * SR)] * np.exp(-_t(.6) * 5), 0, 1.), (tex(.8, 4), 0, .8))  # bolt: tia giật từng nhát


@lru_cache(maxsize=32)
def strike(el):
    """Trúng đích: tiếng nổ trầm, chất liệu vỡ ra, dư âm kéo dài."""
    rng = np.random.default_rng(ELEMENTS.index(el) * 17 + 5)
    tail = _norm(_tex(el, 2.2, rng, .7)) * np.exp(-_t(2.2) * 1.9)
    soft = el in ("light", "wind", "ice")
    return _mix(2.4, (_norm(_lp(_sound("boom"), 700 if soft else 2600)), 0, .55 if soft else .9), (_hit(el, rng), 0, 1.), (tail, .12, .4))


@lru_cache(maxsize=32)
def wake(el):
    """Thức tỉnh: nhịp trống trầm, sức mạnh bung ra rồi ngân dài."""
    rng = np.random.default_rng(ELEMENTS.index(el) * 23 + 9)
    drum = np.sin(2 * np.pi * np.cumsum(40 + 80 * np.exp(-_t(1.4) * 28)) / SR) * np.exp(-_t(1.4) * 3)
    hum = sum(np.sin(2 * np.pi * f0 * _t(3)) for f0 in ((55, 82.5, 110) if el in ("dark", "earth", "poison") else (110, 165, 220, 330))) * np.exp(-_t(3) * 1.1)
    return _mix(3.2, (drum, 0, 1.), (_hit(el, rng), 0, .9), (_norm(_tex(el, 2.6, rng, 1.4)) * np.exp(-_t(2.6) * 1.2), .05, .6), (_norm(hum), .03, .4))


@lru_cache(maxsize=4)
def cough(k=0):
    """Ho ra máu: hai hơi bật mạnh rồi tiếng nhỏ giọt."""
    rng = np.random.default_rng(40 + k)
    out = np.zeros(int(1.1 * SR))
    for at, d, g in ((0, .16, 1.), (.27, .20, .8)):
        n, t = rng.standard_normal(int(d * SR)), _t(d)
        _add(out, (_bp(n, 380, 760) * 1.4 + _bp(n, 1100, 1900) * .8 + _lp(n, 220)) * np.minimum(1, t / .006) * np.exp(-t * 17), at, g)
    _add(out, _norm(_speed(_sound("splash"), 1.9)), .42, .22)
    return _norm(out)


def play(name):
    """Tên trong bảng tiếng động: cast:hệ, go:hệ:cách, strike:hệ, wake:hệ, cough."""
    kind, *rest = name.split(":")
    if kind == "cough":
        return cough(int(rest[0]) if rest else 0)
    el = rest[0] if rest[0] in ELEMENTS else "custom"
    return go(el, rest[1]) if kind == "go" else {"cast": cast, "strike": strike, "wake": wake}[kind](el)
