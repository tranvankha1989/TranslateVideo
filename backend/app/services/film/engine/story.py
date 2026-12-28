"""Hình minh hoạ cho lời người kể chuyện: nơi chốn riêng, bóng hình theo nội dung, hoặc ảnh của người dùng."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import draw as D
from . import murals
from .backgrounds import cut_window, load_background, read_image
from .deep import CLOSE
from .draw import RR, TALL, Ht, W, bgr, circ, line, poly

EMBERS = ("abyss", "ruins", "red")


PAINTED: dict[str, Path] = {}  # nơi chốn -> tranh bối cảnh riêng của phim, tiến trình vẽ điền vào


@lru_cache(maxsize=3)
def _place(key, cache_dir):
    return load_background(key, Path(cache_dir), PAINTED.get(key))


@lru_cache(maxsize=2)
def _photo(path, x, y, zoom):
    return cut_window(read_image(Path(path)), W, Ht, {"x": x, "y": y, "zoom": zoom})


def _glow(fx, c, r, col):
    from .stage import quang

    quang(fx, (c[0] / 2, c[1] / 2), max(8, r / 2), col)


def _demon(f, fx, v, u, q, key):
    """Bóng ma tôn khổng lồ dâng lên sau dãy núi."""
    k = (1.05 if TALL else .72) * v.z
    x0, y0 = W / 2 - v.cx * .1, v.p(0, 172)[1] + 60 * (1 - min(1, u * 1.6)) * k
    at = lambda x, y: (x0 + x * k, y0 - y * k)
    half = [(0, 548), (30, 560), (58, 585), (84, 640), (128, 700), (120, 630), (112, 560), (92, 500), (80, 452), (110, 425), (190, 440), (262, 500), (250, 420),
            (320, 372), (380, 200), (430, 0)]
    shape = [at(x, y) for x, y in half] + [at(-x, y) for x, y in reversed(half)]
    M = np.zeros((Ht, W), np.uint8)
    poly(M, shape, 255)
    M = cv2.GaussianBlur(M, (0, 0), 3)
    halo = cv2.resize(cv2.GaussianBlur(cv2.resize(M, (W // 8, Ht // 8)), (0, 0), 13 * k), (W, Ht))  # quầng đỏ sau lưng cho nổi trên trời tối
    f = D.over(f, bgr(214, 44, 34), (halo * .62 * min(1, u * 3 + .3)).astype(np.uint8))
    fade = np.clip((y0 - np.arange(Ht)) / (260 * k), 0, 1)[:, None] ** .7  # tan dần vào sương phía dưới
    f = D.over(f, bgr(20, 8, 20), (M * fade * .93 * min(1, u * 3 + .3)).astype(np.uint8))
    beat = .8 + .2 * np.sin(q / 9)
    for s in (-1, 1):
        poly(f, [at(s * 14, 508), at(s * 52, 530), at(s * 46, 508), at(s * 24, 498)], bgr(255, 84, 50))
        poly(f, [at(s * 22, 507), at(s * 46, 521), at(s * 42, 509)], bgr(255, 226, 170))
        _glow(fx, at(s * 34, 512), 110 * k, (.08 * beat, .16 * beat, .95 * beat))
    return f


def _army(f, fx, v, u, q, key):
    """Đoàn quân đứng kín đường chân trời, giáo tua tủa."""
    for row, (y, k, col) in enumerate(((66, .62, bgr(44, 26, 44)), (20, .82, bgr(26, 14, 28)))):
        gap = 78 * k
        for n in range(-26, 27):
            r = RR[(n * 13 + row * 700) % 6000]
            x = (n + .5 * row + .25 * r[0]) * gap
            up = 3 * np.sin(q / 7 + r[1] * 6)
            p = lambda a, b: v.p(x + a * k, y + b * k + up)
            if not -80 < p(0, 0)[0] < W + 80:
                continue
            w = 15 * k * v.z
            line(f, p(0, 96), p(-14, 0), col, w)
            line(f, p(0, 96), p(15, 0), col, w)
            line(f, p(0, 96), p(2, 172), col, w * 1.15)
            circ(f, p(4, 206), 27 * k * v.z, col)
            for s in (-1, 1):
                poly(f, [p(4 + s * 12, 224), p(4 + s * 30, 226), p(4 + s * 32, 262)], col)
            line(f, p(2, 160), p(34, 122), col, w * .85)
            line(f, p(34, 20), p(38, 300 + 26 * r[2]), col, 6 * k * v.z)
            t = 300 + 26 * r[2]
            poly(f, [p(28, t), p(38, t + 44), p(48, t)], col)
            if row:
                circ(f, p(14, 208), 3.6 * v.z, bgr(255, 110, 70))
                circ(fx, np.array(p(14, 208)) / 2, 5 * v.z, (.05, .16, .8))
    return f


def _seal(f, fx, v, u, q, key):
    """Trận pháp phong ấn xoay trên mặt đất, cột sáng dựng lên."""
    on, (cx, cy) = min(1, u * 2.4), v.p(0, -26)
    gold, light = bgr(255, 206, 110), bgr(255, 244, 206)
    R = 360 * v.z * (.6 + .4 * on)
    ring = lambda a, r: (cx + np.cos(a) * R * r, cy + np.sin(a) * R * r * .27)
    ov = f.copy()
    beam = R * .62
    poly(ov, [(cx - beam, cy), (cx + beam, cy), (cx + beam * .8, 0), (cx - beam * .8, 0)], bgr(255, 222, 150))
    g = np.clip(np.arange(Ht) / max(cy, 1), 0, 1)[:, None] ** 1.6 * .5 * on * (.9 + .1 * np.sin(q / 5))
    f = D.over(f, ov, np.repeat((g * 255).astype(np.uint8), W, 1))
    a = np.linspace(0, 2 * np.pi, 73)
    for r, w in ((1, 7), (.86, 3), (.56, 4)):
        P = [ring(t, r) for t in a]
        for m in range(72):
            line(f, P[m], P[m + 1], gold if w > 3 else light, w * v.z)
            line(fx, np.array(P[m]) / 2, np.array(P[m + 1]) / 2, (.10 * on, .34 * on, .62 * on), w * v.z)
    for s in (0, 1):  # sao tám cánh
        P = [ring(q / 60 + s * np.pi / 4 + m * np.pi / 2, .86) for m in range(5)]
        for m in range(4):
            line(f, P[m], P[m + 1], light, 3.4 * v.z)
    for m in range(24):  # ký tự quanh vòng
        t = -q / 80 + m * np.pi / 12
        line(f, ring(t, .90), ring(t + .05 * (m % 3 - 1), .97), light, 5 * v.z)
    for m in range(44):  # bụi sáng bay lên
        r = RR[(m * 17) % 6000]
        h = (q * .010 * (.5 + r[1]) + r[0]) % 1
        c = (cx + (r[2] * 2 - 1) * beam * .95, cy - h * Ht * .62)
        circ(f, c, (4 - 3 * h) * v.z, light)
        circ(fx, np.array(c) / 2, 4 * v.z, (.12, .4, .7))
    return f


SIGNS = {"demon": _demon, "army": _army, "seal": _seal, **murals.ART}


def _embers(f, fx, v, q):
    for k in range(60):
        r = RR[(k * 29 + 5) % 6000]
        h = (q * .0065 * (.5 + r[1]) + r[0]) % 1
        c = ((r[2] * 1.3 - .15) * W + 150 * h + 26 * np.sin(h * 11 + k), Ht * (.98 - h * .95))
        size = (5 - 3.6 * h) * (.6 + r[3])
        circ(f, c, size, bgr(255, 150 + int(70 * r[4]), 70))
        circ(fx, np.array(c) / 2, size * .9, (.04, .26, .75))


def _look(cam: int, u: float):
    """Bốn kiểu máy quay luân phiên, để hai hình liền nhau không bao giờ chuyển động giống nhau."""
    e = u * u * (3 - 2 * u)
    far = 110 if TALL else 190
    return ((-40 + 80 * u, 172 + 10 * u, 1.0 + .16 * u),  # tiến dần vào
            (-far + 2 * far * e, 210, 1.30),              # lướt ngang, sát hơn
            (0, 330 - 150 * e, 1.14),                     # từ trên trời hạ xuống
            (30 - 60 * u, 185, 1.34 - .26 * e))[cam % 4]  # lùi ra xa


def picture(shot: dict, k: int, q: float) -> np.ndarray:
    """Khung thứ k của một hình minh hoạ."""
    from .stage import V2, _world, bloom, nen

    u = float(np.clip(k / max(1, shot["n"]), 0, 1))
    if shot.get("image"):
        f, (x, y, z) = _photo(shot["image"], *shot["window"]), _look(shot["cam"], u)
        z = 1.02 + (z - 1) * .5
        tx = float(np.clip(W / 2 * (1 - z) - x * .3, W * (1 - z), 0))
        ty = float(np.clip(Ht * .45 * (1 - z) + (y - 180) * .4, Ht * (1 - z), 0))
        return cv2.warpAffine(f, np.float32([[z, 0, tx], [0, z, ty]]), (W, Ht), borderMode=cv2.BORDER_REPLICATE)
    key, art = shot["place"], _place(shot["place"], shot["cache"])
    if shot.get("act"):
        S, start = shot["act"]
        S.art = art
        if "deep" in art:  # tranh vẽ sẵn: đặt tranh theo máy quay của đoạn diễn này
            if not hasattr(S, "deep_mid"):
                art["deep"].follow(S)
                S.deep_mid = art["deep"].mid
            art["deep"].mid = S.deep_mid
        f = _world(S, min(S.N - 1, start + k))
        S.art = None
        return f
    x, y, z = _look(shot["cam"], u)
    if "deep" in art:
        art["deep"].mid, z = 0., z * CLOSE
    v = V2(x, y, z)
    f, fx = nen(key, v, art), np.zeros((Ht // 2, W // 2, 3), np.float32)
    if shot.get("sign"):
        a, b = shot["span"]
        f = SIGNS[shot["sign"]](f, fx, v, a + (b - a) * u, k + a * 2 * shot["n"], key)
    if key in EMBERS:
        _embers(f, fx, v, q)
    f = bloom(f, fx)
    return D.fg(f, v, art) if art.get("fg") is not None else f
