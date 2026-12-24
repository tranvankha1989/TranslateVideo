"""Động tác người thật (CMU mocap, đã rút gọn) và diễn viên ghép các động tác lại."""

from functools import lru_cache
from pathlib import Path

import numpy as np

HIP, CHEST, NECK, HEAD, LE, LH, RE, RH, LK, LF, LT, RK, RF, RT = range(14)
HEIGHT = 290.0  # chiều cao nhân vật người lớn
IDLE = {("02_09", 238), ("111_19", 120)}  # các đoạn đứng thở: hai chân trụ yên, chỉ thân trên và tay cử động
LEGS = (HIP, LK, LF, LT, RK, RF, RT)
ASSETS = Path(__file__).resolve().parent.parent / "assets"


def ss(x):
    return (lambda x: x * x * (3 - 2 * x))(np.clip(x, 0, 1))


@lru_cache(maxsize=1)
def _all():
    with np.load(ASSETS / "motions.npz") as z:
        return {k[1:]: z[k].astype(np.float64) for k in z.files}


def pose(c, f):
    """Tư thế của đoạn `c` tại khung `f` (30 khung/giây; dữ liệu lưu 60)."""
    o = _all()[c]
    f = np.clip(f * 2, 0, len(o) - 1.001)
    i = int(f)
    return o[i] * (1 - (f - i)) + o[i + 1] * (f - i)


class Actor:
    def __init__(s, x, face):
        s.seg = []
        s.xk = [(0, x)]
        s.yk = []
        s.fly = []  # (t0, t1, cao lúc đầu, cao lúc cuối, kiểu nhanh dần/chậm dần): bay lên, hạ xuống
        s.hits = []
        s.face = [(0, face)]
        s.jit = []

    def play(s, t, c, a, b, v=1.0, mode="hold", bl=4):
        s.seg.append((t, c, a, b, v, mode, bl))

    def move(s, t0, t1, x, ease="s"):
        s.xk += [(t0, s.x(t0), ease), (t1, x, ease)]

    def x(s, t):
        k = s.xk
        if t <= k[0][0]:
            return k[0][1]
        for p, q in zip(k, k[1:]):
            if p[0] <= t < q[0]:
                u = (t - p[0]) / (q[0] - p[0])
                e = q[2] if len(q) > 2 else "s"
                u = ss(u) if e == "s" else 1 - (1 - u) ** 3 if e == "out" else u**2 if e == "in" else u
                return p[1] + (q[1] - p[1]) * u
        return k[-1][1]

    def f(s, t):
        return [f for (a, f) in s.face if a <= max(t, 0)][-1]

    def src(s, g, t):
        T, c, a, b, v, mode, _ = g
        d = (t - T) * v
        if mode == "pp":
            L = b - a
            d = d % (2 * L)
            d = L - abs(L - d)
            d = L * ss(d / L)
        elif mode == "loop":
            d = d % (b - a)
        elif mode == "back":  # chạy ngược: từ b lùi về a
            d = max(0, b - a - d)
        p = pose(c, a + min(d, b - a))
        if (c, a) in IDLE:
            still = pose(c, a)
            p = p + (still[HIP] - p[HIP])
            p[list(LEGS)] = still[list(LEGS)]
        return p

    def at(s, t):
        i = max([k for k, g in enumerate(s.seg) if g[0] <= t] or [0])
        g = s.seg[i]
        p = s.src(g, t)
        if i and t - g[0] < g[6]:
            p = s.src(s.seg[i - 1], t) * (1 - ss((t - g[0]) / g[6])) + p * ss((t - g[0]) / g[6])
        p = p.copy()
        for T, ang, dur in s.hits:  # trúng đòn: gập người ra sau rồi bật lại
            if T <= t < T + dur:
                u = (t - T) / dur
                th = np.radians(ang) * min(1, u * 7) * (1 - ss(u))
                r = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
                for j in (CHEST, NECK, HEAD, LE, LH, RE, RH):
                    w = 0.6 if j == CHEST else 1.0
                    q = p[HIP] + (p[j] - p[HIP]) @ r.T
                    p[j] = p[j] * (1 - w) + q * w
        for T0, T1, h in s.yk:
            if T0 < t < T1:
                u = (t - T0) / (T1 - T0)
                p[:, 1] += 4 * h * u * (1 - u)
        for T0, T1, y0, y1, ease in s.fly:
            if T0 <= t < T1:
                u = (t - T0) / (T1 - T0)
                p[:, 1] += y0 + (y1 - y0) * (u * u if ease == "in" else 1 - (1 - u) ** 2 if ease == "out" else ss(u))
        fx = s.f(t)
        p[:, 0] = p[:, 0] * fx + s.x(t)
        return p

    def ext(s, c, f, j):
        return pose(c, f)[j]
