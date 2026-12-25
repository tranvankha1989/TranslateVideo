"""Động tác người thật (CMU mocap, đã rút gọn) và diễn viên ghép các động tác lại."""

from functools import lru_cache
from pathlib import Path

import numpy as np

HIP, CHEST, NECK, HEAD, LE, LH, RE, RH, LK, LF, LT, RK, RF, RT = range(14)
HEIGHT = 290.0  # chiều cao nhân vật người lớn
IDLE = {("02_09", 238), ("111_19", 120)}  # các đoạn đứng thở: hai chân trụ yên, chỉ thân trên và tay cử động
LEGS = (HIP, LK, LF, LT, RK, RF, RT)
UPPER = (CHEST, NECK, HEAD, LE, LH, RE, RH)
PARENT = np.array([-1, HIP, HIP, NECK, NECK, LE, NECK, RE, HIP, LK, LF, HIP, RK, RF])  # xương nào mọc từ khớp nào
WALK_CYCLE, RUN_CYCLE = ("02_01", 28.5, 61.5), ("49_04", 6.5, 27.0)  # đúng một vòng bước, đầu cuối khớp nhau
STRIDE = {"02_01": 6.7, "49_04": 10.75}  # người cao 1 đi được bao xa trong mỗi khung của đoạn gốc
ASSETS = Path(__file__).resolve().parent.parent / "assets"


def ss(x):
    return (lambda x: x * x * (3 - 2 * x))(np.clip(x, 0, 1))


def ramp(u, n, both):
    """Đi đều nhưng có lấy đà ở đầu, both = còn chậm dần ở cuối. n = số khung của cả quãng."""
    r = min(.4, 9 / max(n, 1))
    top = 1 / (1 - r * (1 if both else .5))  # tốc độ lúc đi đều
    if u < r:
        return top * u * u / (2 * r)
    if both and u > 1 - r:
        return 1 - top * (1 - u) ** 2 / (2 * r)
    return top * (u - r / 2)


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


def fit(p, build):
    """Đổi tỉ lệ thân, chân của bộ xương theo hình vẽ (build = hệ số thân, hệ số chân); bàn chân đang chống đất đứng nguyên chỗ."""
    torso, leg = build
    o = p.copy()
    up = p[NECK] - p[HIP]
    long = np.linalg.norm(up) + 1e-6
    up = up / long * max(long, 40) * torso  # thân quay xiên về phía người xem cũng không bị bẹp
    neck = p[HIP] + up
    for j in (HEAD, LE, LH, RE, RH):
        o[j] = p[j] - p[NECK] + neck
    o[CHEST] = o[NECK] = neck
    for a, b, c in ((LK, LF, LT), (RK, RF, RT)):
        o[a] = p[HIP] + (p[a] - p[HIP]) * leg
        o[b] = o[a] + (p[b] - p[a]) * leg
        o[c] = o[b] + p[c] - p[b]
    w = np.exp(-(p[[LF, RF], 1] - p[[LF, RF], 1].min()) / 30)
    o += (w[:, None] * (p[[LF, RF]] - o[[LF, RF]])).sum(0) / w.sum()
    o[:, 1] += max(0., min(p[:, 1].min(), 8) - o[:, 1].min())
    return o


def bones(p):
    """Toạ độ khớp -> (gốc hông, độ dài từng xương, góc từng xương)."""
    d = p[1:] - p[PARENT[1:]]
    return p[HIP].copy(), np.hypot(d[:, 0], d[:, 1]), np.arctan2(d[:, 1], d[:, 0])


def joints_of(hip, long, ang):
    p = np.zeros((14, 2))
    p[HIP] = hip
    d = np.stack([long * np.cos(ang), long * np.sin(ang)], 1)
    for j in range(1, 14):
        p[j] = p[PARENT[j]] + d[j - 1]
    return p


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def mix_limb(root, e, h, E, H, w):
    """Trộn hai thế tay theo góc khớp, để cánh tay xoay chứ không co ngắn lại giữa chừng."""
    out, at = [], np.asarray(root, float)
    for a, b in ((e - root, E - root), (h - e, H - E)):
        la, lb = np.hypot(*a), np.hypot(*b)
        g = np.arctan2(a[1], a[0])
        g += wrap(np.arctan2(b[1], b[0]) - g) * w
        at = at + (la + (lb - la) * w) * np.array([np.cos(g), np.sin(g)])
        out.append(at)
    return out


def swing(p, j, ang, *kids):
    """Xoay khớp j và các khớp con quanh khớp mẹ."""
    o = p[PARENT[j]].copy()
    r = np.array([[np.cos(ang), np.sin(ang)], [-np.sin(ang), np.cos(ang)]])
    for k in (j, *kids):
        p[k] = o + (p[k] - o) @ r


class Actor:
    k = 1.0
    beat = 0.0  # mỗi người lệch nhịp nhau, xem NV
    build = None  # (hệ số thân, hệ số chân) khi nhân vật có hình vẽ riêng, xem puppet.build

    def __init__(s, x, face):
        s.seg = []
        s.xk = [(0, x)]
        s.yk = []
        s.fly = []  # (t0, t1, cao lúc đầu, cao lúc cuối, kiểu nhanh dần/chậm dần): bay lên, hạ xuống
        s.hits = []
        s.face = [(0, face)]
        s.jit = []
        s.talk = []  # (từ, tới): đang nói thì gật đầu, đưa tay theo lời
        s._offs = {}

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
                u = ss(u) if e == "s" else 1 - (1 - u) ** 3 if e == "out" else u**2 if e == "in" else ramp(u, q[0] - p[0], e == "w") if e in ("w", "g") else u
                return p[1] + (q[1] - p[1]) * u
        return k[-1][1]

    def f(s, t):
        return [f for (a, f) in s.face if a <= max(t, 0)][-1]

    def src(s, g, t):
        T, c, a, b, v, mode, _ = g
        d = (t - T) * v
        if (c, a) in IDLE:
            return s.stand(c, a, b, v, t)
        over = 0.0
        if mode == "pp":
            L = b - a
            d = d % (2 * L)
            d = L - abs(L - d)
            d = L * ss(d / L)
        elif mode == "loop":
            d = abs(s.x(t) - s.x(T)) / (STRIDE[c] * s.k)  # chân bước theo quãng đường nên không trượt trên đất
            d = (d + s.beat * (b - a)) % (b - a)
            return pose(c, a + d) + (pose(c, a) - pose(c, b)) * (d / (b - a))
        elif mode == "back":  # chạy ngược: từ b lùi về a
            d = max(0, b - a - d)
        elif d > b - a and v > .3:  # hết đòn còn theo đà thêm một chút rồi mới dừng hẳn
            over = 3 * (1 - np.exp(-(d - b + a) / 3))
        p = pose(c, a + min(d, b - a) + over)
        if over and p[HIP, 1] > 120:
            p[list(UPPER), 1] += 1.6 * np.sin((t - T) / 11) * min(1, over / 3)
        return p

    def stand(s, c, a, b, v, t):
        """Đứng: thở, dồn trọng tâm từ chân này sang chân kia; đang nói thì gật đầu và đưa tay."""
        still, L, r = pose(c, a), b - a, s.beat * 2 * np.pi
        slow = .85 + .3 * ((s.beat * 7) % 1)
        d = L / 2 * (1 - np.cos(np.pi * (t * v * slow / L + s.beat * 2)))
        p = pose(c, a + d)
        p = p + (still[HIP] - p[HIP])
        p[list(LEGS)] = still[list(LEGS)]
        side = 6.5 * np.sin(t * slow / 41 + r) + 3 * np.sin(t * slow / 23 + 2 * r)
        low = -2.2 - 1.6 * np.cos(t * slow / 20.5 + 2 * r)
        p[HIP] += [side, low]
        for j in (LK, RK):
            p[j] += [side * .55 - low * .8, low * .5]
        for j in UPPER:
            p[j] += [side * (.55 if j != HEAD else .35), low + 2.4 * np.sin(t * slow / 13 + r)]
        swing(p, HEAD, .07 * np.sin(t * slow / 31 + 3 * r))
        for t0, t1 in s.talk:
            if t0 < t < t1:
                on = ss((t - t0) / 8) * ss((t1 - t) / 8)
                swing(p, HEAD, on * (.075 * np.sin(t * .37 + r) + .05 * np.sin(t * .21 + 2 * r)))
                n, u = divmod((t - t0) / (30 + 8 * s.beat) + s.beat, 1)
                w = (n * .618 + s.beat * 3.7) % 1  # mỗi nhịp một kiểu đưa tay khác nhau, có nhịp để yên
                g = on * np.sin(np.pi * u) ** 2 * (0 if w < .25 else .5 + .6 * w)
                e, h = (RE, RH) if w > .55 else (LE, LH)
                swing(p, e, .30 * g, h)
                fore = p[h] - p[e]
                turn = wrap(.25 - np.arctan2(fore[1], fore[0]))
                swing(p, h, (turn if abs(turn) < 2.4 else 1.) * .55 * g)
        if s.build:  # người có hình vẽ chân to: đứng dạng chân ra một chút, không thì hai chân bắt chéo
            gap = p[RF, 0] - p[LF, 0]
            add = (40 * (1 if gap >= 0 else -1) - gap) / 2 if abs(gap) < 40 else 0
            for j, w in ((RF, 1), (RT, 1), (RK, .5), (LF, -1), (LT, -1), (LK, -.5)):
                p[j, 0] += add * w
        return p

    def carry(s, i):
        """Lúc đổi sang động tác thứ i, dáng cũ lệch dáng mới bao nhiêu và đang trôi nhanh cỡ nào."""
        key = (i, len(s.seg), len(s.xk), s.seg[i], s.seg[i - 1])
        if key not in s._offs:
            T = s.seg[i][0]
            old, new = s.state(i - 1, T), s.src(s.seg[i], T)
            (h0, l0, a0), (h1, l1, a1) = bones(old), bones(new)
            (h2, l2, a2), (h3, l3, a3) = bones(s.state(i - 1, T - 1)), bones(s.src(s.seg[i], T + 1))
            turn = wrap(a0 - a1)
            step = [np.where((old[f, 1] < 26) & (new[f, 1] < 26), min(16., .22 * abs(old[f, 0] - new[f, 0])), 0.) for f in (LF, RF)]
            s._offs[key] = (h0 - h1, l0 - l1, turn), (np.clip(h0 - h2 - h3 + h1, -8, 8), np.clip(l0 - l2 - l3 + l1, -4, 4), np.clip(wrap(a0 - a2) - wrap(a3 - a1), -.22, .22)), step
        return s._offs[key]

    def state(s, i, t):
        """Dáng của động tác thứ i, còn mang theo dáng và đà của động tác trước rồi tắt dần."""
        g = s.seg[i]
        p = s.src(g, t)
        n = g[6] * (1.8 if g[5] != "hold" else 1.4) + 1
        if not i or g[6] <= 1 or t - g[0] >= n:
            return p
        u = max(0., (t - g[0]) / n)
        a, b = (1 - u) ** 2 * (1 + 2 * u), u * (1 - u) ** 2 * n
        gap, speed, step = s.carry(i)
        hip, long, ang = (x + y * a + z * b for x, y, z in zip(bones(p), gap, speed))
        p = joints_of(hip, np.maximum(long, 0), ang)
        for up, (k, f, toe) in zip(step, ((LK, LF, LT), (RK, RF, RT))):  # đổi chỗ đứng thì nhấc chân bước, không lê chân
            y = up * 4 * u * (1 - u)
            p[k, 1] += y * .5
            p[[f, toe], 1] += y
        return p

    def turn(s, t):
        """1 hoặc -1 khi nhìn hẳn một phía; ở giữa là đang xoay người."""
        for T, f in s.face:
            if T > 1 and abs(t - T) < 3.5 and s.f(T - .01) != f:
                c = np.sin(np.pi / 2 * (t - T) / 3.5) * f
                return c if abs(c) > .2 else .2 * s.f(t)
        return s.f(t)

    def at(s, t):
        i = max([k for k, g in enumerate(s.seg) if g[0] <= t] or [0])
        p = s.state(i, t).copy()
        for T, ang, dur in s.hits:  # trúng đòn: gập người ra sau rồi bật lại
            if T <= t < T + dur:
                u = (t - T) / dur
                th = np.radians(ang) * min(1, u * 7) * (1 - ss(u))
                r = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
                for j in (CHEST, NECK, HEAD, LE, LH, RE, RH):
                    w = 0.6 if j == CHEST else 1.0
                    q = p[HIP] + (p[j] - p[HIP]) @ r.T
                    p[j] = p[j] * (1 - w) + q * w
        if s.build:
            p = fit(p, s.build)
        for T0, T1, h in s.yk:
            if T0 < t < T1:
                u = (t - T0) / (T1 - T0)
                p[:, 1] += 4 * h * u * (1 - u)
        for T0, T1, y0, y1, ease in s.fly:
            if T0 <= t < T1:
                u = (t - T0) / (T1 - T0)
                p[:, 1] += y0 + (y1 - y0) * (u * u if ease == "in" else 1 - (1 - u) ** 2 if ease == "out" else ss(u))
        p[:, 0] = p[:, 0] * s.turn(t) + s.x(t)
        return p

    def ext(s, c, f, j):
        return pose(c, f)[j]
