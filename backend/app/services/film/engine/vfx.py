"""Hiệu ứng sống: lửa, khói, năng lượng tính theo mật độ rồi tô màu theo độ nóng, hạt bay để lại vệt, không khí rung.

Mọi thứ chỉ phụ thuộc vào nhịp phim q nên vẽ khung nào trước cũng ra cùng một hình.
"""
import zlib
from functools import lru_cache

import cv2
import numpy as np

from .draw import RR, Ht, W, bgr, circ, line, poly
from .motion import CHEST, LF, LH, NECK, RE, RF, RH, ss

Q = 3  # vẽ mật độ ở một phần ba cỡ hình rồi phóng lên, vừa mềm vừa nhanh
TILE = 512


@lru_cache(maxsize=1)
def _noise():
    """Hai tấm nhiễu ghép liền được bốn phía, giá trị 0..1."""
    out = []
    for seed in (3, 8):
        rng, sum_ = np.random.default_rng(seed), np.zeros((TILE, TILE), np.float32)
        for k, g in ((8, 1.), (16, .55), (32, .3), (64, .16)):
            a = rng.random((k, k), np.float32)
            a = np.pad(a, 3, mode="wrap")
            s = TILE // k
            big = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
            sum_ += g * big[3 * s:3 * s + TILE, 3 * s:3 * s + TILE]
        lo, hi = np.percentile(sum_, (1, 99))
        out.append(np.clip((sum_ - lo) / (hi - lo), 0, 1))
    return out


def noise(x, y, which=0):
    """Lấy nhiễu tại toạ độ bất kỳ (mảng), lặp lại vô tận."""
    return cv2.remap(_noise()[which], np.mod(x, TILE - 1).astype(np.float32), np.mod(y, TILE - 1).astype(np.float32), cv2.INTER_LINEAR)


@lru_cache(maxsize=64)
def ramp(col: tuple, kind="fire"):
    """Bảng màu theo độ nóng 0..1: (màu, độ đặc)."""
    c = np.array(col, np.float32)
    hot = c + (255 - c) * .72
    if kind == "smoke":
        keys = [(0, c * .6, 0), (.25, c * .7, .16), (.6, c * .95, .62), (1, c * 1.15 + 10, .9)]
    elif kind == "water":
        keys = [(0, c * .35, 0), (.12, c * .42, .55), (.4, c * .85, .88), (.7, hot, .95), (.86, np.full(3, 252.), 1), (1, np.full(3, 255.), 1)]
    elif kind == "wind":
        keys = [(0, c * .6, 0), (.25, c * .8, .16), (.6, c, .55), (.85, hot, .85), (1, np.full(3, 255.), 1)]
    else:  # lửa, năng lượng: rìa sẫm, thân đúng màu, lõi trắng nóng; màu ngả dần về phía sáng hơn cho giống lửa thật
        warm = np.clip(c * [.9, 1.35, 1.1] + [10, 46, 10], 0, 255) if c[2] > c[0] + 60 else np.clip(c + (255 - c) * .38, 0, 255)
        keys = [(0, c * .25, 0), (.10, c * .40, .45), (.30, c * .72, .9), (.52, c, 1), (.70, warm, 1), (.88, warm + (255 - warm) * .6, 1), (1, np.full(3, 255.), 1)]
    x = np.linspace(0, 1, 256)
    at = [k[0] for k in keys]
    rgb = np.stack([np.interp(x, at, [k[1][n] for k in keys]) for n in range(3)], 1)
    return np.clip(rgb, 0, 255).astype(np.float32), np.interp(x, at, [k[2] for k in keys]).astype(np.float32)


class Field:
    """Một mảng mật độ phủ vùng hình cần vẽ; đổ các đốm vào rồi `paint`."""

    def __init__(s, x0, y0, x1, y1):
        s.x0, s.y0 = max(0, int(x0 // Q)), max(0, int(y0 // Q))
        s.x1, s.y1 = min(W // Q, int(x1 // Q) + 1), min(Ht // Q, int(y1 // Q) + 1)
        s.ok = s.x1 - s.x0 > 2 and s.y1 - s.y0 > 2
        if s.ok:
            s.Y, s.X = np.mgrid[s.y0:s.y1, s.x0:s.x1].astype(np.float32) * Q  # toạ độ điểm ảnh trên hình
            s.d = np.zeros(s.X.shape, np.float32)

    @classmethod
    def around(cls, blobs, pad=1.5):
        b = np.array([(x, y, r) for x, y, r, *_ in blobs if r > 0] or [(-99, -99, 1)], float)
        return cls((b[:, 0] - b[:, 2] * pad).min(), (b[:, 1] - b[:, 2] * pad * 1.3).min(), (b[:, 0] + b[:, 2] * pad).max(), (b[:, 1] + b[:, 2] * pad).max())

    def blob(s, x, y, r, g=1., sx=1., sy=1.):
        """Đốm mềm; sx, sy kéo dài theo chiều ngang, dọc."""
        rx, ry = r * sx / Q, r * sy / Q
        cx, cy = x / Q - s.x0, y / Q - s.y0
        a, b = max(0, int(cx - rx * 1.5)), min(s.d.shape[1], int(cx + rx * 1.5) + 2)
        c, e = max(0, int(cy - ry * 1.5)), min(s.d.shape[0], int(cy + ry * 1.5) + 2)
        if a >= b or c >= e or r <= 0:
            return
        yy, xx = np.ogrid[c:e, a:b]
        v = np.clip(1 - (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) / 2.2, 0, 1) ** 2
        cut = s.d[c:e, a:b]
        cut += (v * g).astype(np.float32) * (1 - .55 * np.minimum(cut, 1))  # chồng lên nhau thì đậm dần chứ không cháy trắng

    def lick(s, q, z, flow=(0, 0), size=1., much=.75, origin=(0, 0), turn=0., stretch=1.):
        """Cho nhiễu trôi qua để rìa bị gặm thành lưỡi; flow = điểm ảnh mỗi nhịp, turn và stretch = hướng và độ dài của thớ."""
        k = .42 / (z * size)
        x, y = s.X - origin[0], s.Y - origin[1]
        if turn or stretch != 1:
            c, n = np.cos(turn), np.sin(turn)
            x, y = (x * c + y * n) / stretch, -x * n + y * c
            flow = ((flow[0] * c + flow[1] * n) / stretch, -flow[0] * n + flow[1] * c)
        a = noise((x - flow[0] * q) * k, (y - flow[1] * q) * k)
        b = noise((x - flow[0] * q * 1.7) * k * 2.3 + 91 + a * 46, (y - flow[1] * q * 1.7) * k * 2.3 + 37, 1)
        n = a * .6 + b * .4
        solid = 1 - np.exp(-1.5 * s.d)  # 0 ở rìa, gần 1 ở giữa
        cut = np.clip((solid - (1 - n) * much * .95) / (1 - much * .45), 0, 1)  # rìa bị gặm thành lưỡi, thành lỗ
        fold = 1 - np.abs(2 * b - 1)  # vân sáng tối bên trong
        s.d = cut * (.50 + .28 * n + .26 * fold * n + .26 * np.clip(solid * 1.5 - .75, 0, 1) * (n > 0))

    def paint(s, f, fx, col, kind="fire", al=1., glow=.5):
        """Tô màu theo độ nóng rồi đặt lên hình; trả lại lớp sáng cho fx."""
        if not s.ok or al <= 0 or s.d.max() < .02:
            return
        rgb, a = ramp(tuple(int(k) for k in col), kind)
        d = cv2.resize(s.d, None, fx=Q, fy=Q, interpolation=cv2.INTER_CUBIC)
        if kind == "smoke":  # sáng ở phía trên, tối ở phía dưới từng búi khói
            soft = cv2.GaussianBlur(s.d, (0, 0), 2.2)
            lit = np.clip((soft - np.roll(soft, 3, 0)) * 3.2, -.45, .5)
            lit = cv2.resize(lit, (d.shape[1], d.shape[0]), interpolation=cv2.INTER_LINEAR)[..., None]
        i = np.clip(d * 255, 0, 255).astype(np.uint8)
        x, y = s.x0 * Q, s.y0 * Q
        cut = f[y:y + i.shape[0], x:x + i.shape[1]]
        i = i[:cut.shape[0], :cut.shape[1]]
        w = (a[i] * al)[..., None]
        body = rgb[i]
        if kind == "smoke":
            body = body * (1 + lit[:i.shape[0], :i.shape[1]])
        cut[:] = np.clip(cut * (1 - w) + body * w, 0, 255).astype(np.uint8)
        if glow:
            half = fx[s.y0 * Q // 2:, s.x0 * Q // 2:]
            g = cv2.resize(s.d, (i.shape[1] // 2, i.shape[0] // 2), interpolation=cv2.INTER_LINEAR)
            half = half[:g.shape[0], :g.shape[1]]
            half += np.clip(g[:half.shape[0], :half.shape[1], None], 0, 1) * (np.array(col, np.float32) / 255 * glow * al)


def path(f, fx, w, q, at, r, col, life=12, step=.75, kind="fire", rise=5., much=.8, al=1., glow=.5, fade=.62):
    """Khối năng lượng bay theo at(t), kéo đuôi theo đường vừa đi. at trả về None khi chưa ra hoặc đã tắt."""
    blobs = []
    for k in np.arange(0, life, step):
        o = at(q - k)
        if o is None:
            continue
        u = k / life
        x, y = w.p(o[0], o[1] + rise * k * .8)
        n = np.sin(k * 1.3 + q * .4) * r * .16 * u
        blobs.append((x + n * w.z, y, r * (1 - u) ** fade * w.z, (1.15 - .85 * u)))
    if not blobs:
        return
    F = Field.around(blobs)
    if not F.ok:
        return
    for b in blobs:
        F.blob(*b)
    near, far = np.array(blobs[0][:2]), np.array(blobs[min(len(blobs) - 1, 4)][:2])
    go = (near - far) / (4 * step) if len(blobs) > 4 else np.zeros(2)
    F.lick(q, w.z, (go[0] * .35, go[1] * .35 - rise * 1.6 * w.z), r / 70, much)
    F.paint(f, fx, col, kind, al, glow)


def sparks(f, fx, w, q, org, t0, t1, n, col, power=16, life=26, drop=.35, seed=0, way=(0, 0), size=1., spread=6.28, swirl=0.):
    """Tàn lửa: sinh ra từ org(t) trong khoảng t0..t1, văng ra, chậm dần, nguội dần; vệt kéo theo hướng bay.
    way = đà ban đầu, spread = góc toả quanh hướng đó."""
    c = np.array(col, float)
    aim = np.arctan2(way[1], way[0]) if any(way) else 0
    for k in range(n):
        r = RR[(k * 37 + seed * 211 + 5) % 6000]
        born = t0 + (t1 - t0) * (k + r[5]) / n
        lf = life * (.45 + .75 * r[2])
        a = q - born
        if not 0 <= a < lf:
            continue
        o = org(born)
        if o is None:
            continue
        an = aim + (r[0] - .5) * spread
        v = power * (.2 + r[1] ** 1.5 * 1.2)

        def at(t):
            e = (1 - np.exp(-t * .11)) / .11
            wob = swirl * np.sin(t * .35 + r[3] * 6.28) * t * .12
            return w.p(o[0] + np.cos(an) * v * e + way[0] * .35 * e + wob, max(3, o[1] + np.sin(an) * v * e + way[1] * .35 * e - drop * t * t * .5))
        u = a / lf
        p, b = at(a), at(max(0, a - 2.6 * (1 - u * .5)))
        heat = (1 - u) ** 1.4
        tint = c * (.35 + .65 * min(1, 2.2 * (1 - u))) + (255 - c) * max(0, heat - .35) * 1.3
        g = (1.4 + 3.4 * r[4]) * (1 - u) ** .5 * size * w.z
        tint = tuple(float(x) for x in np.clip(tint, 0, 255))
        cv2.line(f, (int(b[0] * 16), int(b[1] * 16)), (int(p[0] * 16), int(p[1] * 16)), tint, max(1, int(round(g))), cv2.LINE_AA, 4)
        circ(fx, (p[0] / 2, p[1] / 2), g * 1.1 + .6, tuple(x / 255 * .75 * (1 - u) for x in c))


def smoke(f, fx, w, q, x, y, t0, life, size, col, seed=0, n=9, wide=1., rise=2.6, al=.8, lit=None):
    """Khói cuộn lên rồi tan; lit = màu lửa hắt vào lúc đầu."""
    a = q - t0
    if not 0 <= a < life:
        return
    u = a / life
    e = 1 - np.exp(-a * .12)
    blobs = []
    for k in range(n):
        r = RR[(k * 53 + seed * 97 + 11) % 6000]
        blobs.append((*w.p(x + (r[0] - .5) * 2.4 * size * wide * (.35 + e), y + r[1] * size * .5 + rise * a * (.35 + r[2])), size * (.42 + .4 * r[3]) * (.45 + .9 * e) * w.z, .85))
    F = Field.around(blobs)
    if not F.ok:
        return
    for b in blobs:
        F.blob(*b)
    F.lick(q, w.z, (0, -rise * .9 * w.z), max(.7, size / 60), .62 + .3 * u)
    fade = min(1, a / 3) * (1 - u) ** .8
    if lit is not None and u < .45:
        g = (1 - u / .45)
        col = tuple(c * (1 - .6 * g) + l * .6 * g for c, l in zip(col, lit))
    F.paint(f, fx, col, "smoke", al * fade, 0)


def ripple(f, w, x, y, r, wide, push):
    """Không khí bị ép thành vòng tròn lan ra: bẻ cong cảnh phía sau. Trả lại hình mới."""
    cx, cy = w.p(x, y)
    r, wide = r * w.z, wide * w.z
    x0, x1 = max(0, int(cx - r - wide)), min(W, int(cx + r + wide))
    y0, y1 = max(0, int(cy - r - wide)), min(Ht, int(cy + r + wide))
    if x1 - x0 < 8 or y1 - y0 < 8 or push < .3:
        return f
    k = 4
    Y, X = np.mgrid[y0:y1:k, x0:x1:k].astype(np.float32)
    dx, dy = X - cx, Y - cy
    d = np.hypot(dx, dy) + 1e-3
    g = np.exp(-((d - r) / (wide * .45)) ** 2) * push * w.z / d
    size = (x1 - x0, y1 - y0)
    mx = cv2.resize((X - dx * g).astype(np.float32), size) + 0
    my = cv2.resize((Y - dy * g).astype(np.float32), size)
    f[y0:y1, x0:x1] = cv2.remap(f, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return f


def burst(f, fx, w, q, x, y, t0, col, big=1., kind="fire", grey=(96, 88, 84), seed=0):
    """Nổ: chớp trắng, quả cầu năng lượng bung ra rồi bị gặm tan, sóng không khí, tàn lửa rơi, khói bay lên."""
    s = q - t0
    if not 0 <= s < 60:
        return f
    e = 1 - np.exp(-s * .22)
    if s < 15:
        f = ripple(f, w, x, y, 60 + 520 * big * (1 - (1 - s / 15) ** 2), 120 * big, 34 * (1 - s / 15))
    smoke(f, fx, w, q, x, max(20, y - 60), t0 + 3, 56, 112 * big, grey, seed, 11, 1.4, 3.4, .8, col)
    if s < 26:
        u = s / 26
        blobs = [(*w.p(x, y), 120 * big * (.6 + .6 * e) * w.z, 1.5 * (1 - u) ** 1.2)]
        for k in range(17):
            r = RR[(k * 71 + seed * 31 + 9) % 6000]
            t = k / 17 * 6.28 + r[0] * .5
            for m in range(5):  # mỗi hướng một lưỡi thon dần
                far = (60 + (170 + 250 * r[1]) * m / 4) * big * e
                blobs.append((*w.p(x + np.cos(t) * far, max(6, y + np.sin(t) * far * .8 + 1.8 * s)), (66 - 10 * m + 26 * r[2]) * big * (1 - u) ** .4 * w.z, .62 * (1 - u) ** .6))
        F = Field.around(blobs)
        if F.ok:
            for b in blobs:
                F.blob(*b)
            F.lick(q, w.z, (0, -7 * w.z), 1.25 * big, .62 + .38 * u, w.p(x, y))
            F.paint(f, fx, col, kind, 1, .8 * (1 - u))
    if s < 5:  # chớp
        c = np.array(w.p(x, y))
        for k in range(12):
            r = RR[(k * 19 + seed * 7 + 2) % 6000]
            t = r[0] * 6.28
            tip, side = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
            L = (260 + 330 * r[1]) * big * (.6 + .12 * s) * w.z
            cv2.fillPoly(f, [np.round(np.array([c + side * 13 * w.z * (1 - s / 5), c + tip * L, c - side * 13 * w.z * (1 - s / 5)]) * 16).astype(np.int32)], (255, 255, 255), cv2.LINE_AA, 4)
        circ(f, c, 120 * big * (1 - s / 6) * w.z, (255, 255, 255))
        circ(fx, c / 2, 170 * big * (1 - s / 6) * w.z, tuple(k / 255 * .8 for k in col))
    sparks(f, fx, w, q, lambda t: (x, y), t0, t0 + 3, int(64 * big), col, 30 * big, 46, .62, seed, size=1.35)
    return f


def _shard(x, y, h, w, lean, seed):
    """Một mũi băng: thân sáu cạnh, đỉnh nhọn, chẻ hai mặt sáng tối."""
    tip, a, b = np.array([x + lean * h, y - h]), np.array([x - w, y]), np.array([x + w, y])
    ka, kb = a + (tip - a) * .62 + [-w * .25, 0], b + (tip - b) * .55 + [w * .25, 0]
    mid = (a + b) / 2 + [w * (.25 + .3 * RR[seed % 6000][0]), 0]
    return np.array([a, ka, tip, kb, b]), np.array([mid, tip, kb, b])


def frozen(a, span, up=.62, still=False):
    """Băng mọc quanh chân nhân vật rồi vỡ tung lúc thoát ra. span = [từ, tới] còn sửa được về sau; up = cao tới đâu; still: băng có sẵn từ đầu cảnh."""
    seed = zlib.crc32(a.id.encode()) % 900

    def draw(f, fx, w, q):
        t0, t1 = span
        if q < t0 or q > t1 + 26:
            return
        p, k = a.at(min(q, t1)), a.k * w.z
        foot = (p[LF] + p[RF]) / 2
        base = np.array(w.p(foot[0], min(p[LF][1], p[RF][1]) - 14))
        tall = 300 * k * up * (1 if still else min(1, .25 + (q - t0) / 26))
        gone = max(0, q - t1)
        if gone:  # vỡ thành mảnh văng ra
            sparks(f, fx, w, q, lambda _: (foot[0], foot[1] + 60 * a.k), t1, t1 + 2, 34, (255, 236, 190), power=15, life=24, drop=.9, seed=seed, size=1.6)
            if gone > 3:
                return
        n = 11
        x0, x1 = int(base[0] - 130 * k), int(base[0] + 130 * k)
        y0, y1 = int(base[1] - tall * 1.25), int(base[1] + 16 * k)
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(f.shape[1], x1), min(f.shape[0], y1)
        if x1 - x0 < 4 or y1 - y0 < 4:
            return
        cut = f[y0:y1, x0:x1]
        lay, line_ = cut.copy(), cut.copy()
        mask = np.zeros(cut.shape[:2], np.uint8)
        order = sorted(range(n), key=lambda m: -abs(m - (n - 1) / 2) * 0 + RR[(m * 13 + seed) % 6000][1])
        for m in order:
            r = RR[(m * 37 + seed) % 6000]
            u = m / (n - 1) * 2 - 1
            h = tall * (1.08 - .72 * abs(u) ** 1.3) * (.72 + .38 * r[0])
            body, dark = _shard(base[0] + u * 78 * k, base[1] + (10 - 6 * abs(u)) * k, h, (17 + 9 * r[1]) * k, u * .30 + (r[2] - .5) * .12, m * 7 + seed)
            P = lambda z: np.int32((z - [x0, y0]) * 16)
            glow = .5 + .5 * np.sin(q * .07 + m)
            cv2.fillPoly(lay, [P(body)], (255, 226 + 18 * r[0], 170 + 30 * r[1] + 14 * glow), cv2.LINE_AA, 4)
            cv2.fillPoly(lay, [P(dark)], (232, 176, 104), cv2.LINE_AA, 4)
            cv2.fillPoly(mask, [P(body)], 255, cv2.LINE_AA, 4)
            cv2.polylines(line_, [P(body)], True, (255, 250, 236), max(1, int(2.2 * k)), cv2.LINE_AA, 4)
            cv2.line(line_, *(tuple(int(c) for c in z) for z in P(dark[:2])), (255, 246, 226), max(1, int(1.4 * k)), cv2.LINE_AA, 4)
        see = (mask[..., None] / 255 * .66).astype(np.float32)  # nhìn xuyên được qua băng
        cut[:] = (cut * (1 - see) + lay * see).astype(np.uint8)
        d = (np.abs(line_.astype(np.int16) - f[y0:y1, x0:x1]).max(2, keepdims=True) > 0) & (np.abs(line_.astype(np.int16) - 245).max(2, keepdims=True) < 24)
        cut[:] = np.where(d, (cut * .3 + line_ * .7).astype(np.uint8), cut)
        for m in range(5):  # hơi lạnh lững lờ dưới chân
            r = RR[(m * 53 + seed + 3) % 6000]
            z = ((q * .012 + r[0]) % 1)
            circ(fx, (base[0] + (r[1] * 2 - 1) * 90 * k + 30 * k * z, base[1] - 30 * k * z), (26 + 30 * z) * k, tuple(c * .10 * np.sin(z * 3.14) for c in (1., .92, .7)))

    def fx_(f, fx, w, q, i):
        draw(f, fx, w, q)
        return f

    return fx_


def bandage(a, t0, t1):
    """Dải băng quấn dần quanh cẳng tay từ t0 tới t1."""
    return bleed(a, t0, ((0, 0, 0),), False, t1)


def bleed(a, t0, col, blood=True, wrap=0):
    """Vết thương cũ trên cẳng tay tái phát: máu sẫm từ trong thấm loang ra lớp băng, đọng ở mép dưới thành một, hai dòng mảnh rồi nhỏ giọt.

    Không quầng sáng, không viền sáng: có là người xem tưởng chiêu thức."""
    seed = zlib.crc32(a.id.encode()) % 700
    red = np.array(col[0][:3], float)
    fresh, dark, dry = red * .72, red * .40, red * .55 + np.array([26, 34, 40])
    half = (10.4 if a.look.get("body_image") else 9.) * a.k  # nửa bề dày cẳng tay

    def draw(f, w, q):
        if q < t0 and t0 > 0:
            return
        s, p, z = q - t0, a.at(q), a.k * w.z
        e, h = np.array(w.p(*p[RE])), np.array(w.p(*p[RH]))
        long = np.linalg.norm(h - e) + 1e-6
        way = (h - e) / long
        nor = np.array([-way[1], way[0]])
        nor = nor if nor[1] > 0 else -nor  # hướng xuống dưới trên màn hình
        wide = half * w.z
        reach = int(long * .5 + wide * 2 + 4)
        mid = e + (h - e) * .56
        x0, y0 = max(0, int(mid[0]) - reach), max(0, int(mid[1]) - reach)
        x1, y1 = min(f.shape[1], int(mid[0]) + reach), min(f.shape[0], int(mid[1]) + reach)
        if x1 - x0 < 3 or y1 - y0 < 3:
            return
        Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        u = ((X - mid[0]) * way[0] + (Y - mid[1]) * way[1]) / wide  # dọc cánh tay
        v = ((X - mid[0]) * nor[0] + (Y - mid[1]) * nor[1]) / wide  # ngang cánh tay, 1 là mép dưới
        size = long * .27 / wide
        part = f[y0:y1, x0:x1].astype(np.float32)
        n0, n1 = noise(u * 26 + seed, v * 26 + 90), noise(u * 74 + 40, v * 74 + seed, 1)

        # lớp băng quấn chéo
        turn = (u + v * .42) * 1.55
        edge = np.abs(turn - np.round(turn))
        fold = np.clip((edge - .40) / .07, 0, 1)
        cloth = np.clip((1.04 + .05 * np.cos(u * 5) - np.abs(v)) * wide / 1.3, 0, 1) * np.clip((size + .10 * np.sin(v * 3) - np.abs(u)) * wide / 1.3, 0, 1)
        if wrap:
            cloth = cloth * np.clip((-size + 2.2 * size * min(1., s / (wrap - t0)) - u) * wide / 2 + .5, 0, 1)
        shade = (1.02 - .30 * np.clip(v * .5 + .5, 0, 1) ** 1.6 - .26 * fold + .05 * (n1 - .5))[..., None]
        band = np.array([196, 212, 222], np.float32) * shade
        rim = np.clip((np.abs(v) - .86) / .08, 0, 1)[..., None] * .88  # nét viền như nét vẽ nhân vật
        ink_ = np.array([34, 28, 30], np.float32)

        if blood:  # máu thấm: loang nhanh rồi chậm dần, nặng về phía dưới, mép lem theo thớ vải
            grow = 1 - np.exp(-max(0., s) / 26)
            far = np.sqrt((u * .82 + .06) ** 2 + (np.maximum(v - .15, 0) * .62) ** 2 + (np.minimum(v - .15, 0) * 1.12) ** 2)
            far = far + (n0 - .5) * .62 + (n1 - .5) * .20 + fold * .10
            size_ = .12 + 1.02 * grow
            soak = np.clip((size_ - far) / .20, 0, 1)
            core = np.clip((size_ * .62 - far) / .34, 0, 1)
            ink = dry * (1 - soak[..., None]) + fresh * soak[..., None]
            ink = ink * (1 - core[..., None]) + dark * core[..., None]
            ink = ink * (.72 + .28 * shade)
            wet = (soak * (.80 + .16 * core))[..., None]
            band = band * (1 - wet) + ink * wet
        band = band * (1 - rim) + ink_ * rim
        cloth = cloth[..., None]
        f[y0:y1, x0:x1] = np.clip(part * (1 - cloth) + band * cloth, 0, 255).astype(np.uint8)
        if not blood or s < 14 or t0 <= 0 or s > 130:  # máu nhỏ giọt một lúc rồi cầm; vết thương từ cảnh trước chỉ còn lớp băng
            return

        # dòng máu mảnh bám theo mép dưới cánh tay, tới chỗ thấp thì đọng giọt và rơi
        slope = way if way[1] >= 0 else -way
        for m, (at, born, length) in enumerate(((.10, 16, 1.35), (-.55, 40, .8))):
            k = float(np.clip((s - born) / 46, 0, 1))
            if k <= 0:
                continue
            k = 1 - (1 - k) ** 2
            start = mid + way * at * wide + nor * wide * .80
            pts = [start + (slope * (.25 + .5 * abs(slope[1])) * t * 1.5 + np.array([.05 * np.sin(t * 6 + m), t * .55])) * wide * length for t in np.linspace(0, k, 12)]
            thick = max(.8, 1.15 * z * (1 - .25 * m))
            for j, (p0, p1) in enumerate(zip(pts, pts[1:])):
                line(f, p0, p1, tuple(dark), thick * (1.25 - .5 * j / 11))
            for j, (p0, p1) in enumerate(zip(pts, pts[1:])):
                line(f, p0, p1, tuple(fresh), thick * (.8 - .3 * j / 11))
            tip, every = pts[-1], 40 + 17 * m
            if k < .96:
                circ(f, tip, thick * .75, tuple(fresh))
                continue
            c = (s - born) % every
            swell = min(1., c / (every * .62))
            _drop(f, tip + [0, thick * swell], thick * (.55 + .75 * swell) if c < every * .62 else thick * .5, 0, fresh, dark)
            if c >= every * .62:
                g = c - every * .62
                y = tip[1] + .62 * g * g * w.z
                if y < w.p(0, 0)[1]:
                    _drop(f, np.array([tip[0], y]), thick * 1.05, min(2.4, .35 * g), fresh, dark)

    def fx_(f, fx, w, q, i):
        draw(f, w, q)
        return f

    return fx_


def _drop(f, c, r, tail, fresh, dark):
    """Một giọt máu: tròn ở dưới, nhọn dần lên trên, có đốm sáng bé."""
    if tail > 0:
        t = np.linspace(0, 1, 7)[1:]
        for k in t:
            circ(f, c - [0, r * tail * k], max(.4, r * (1 - k) * .9), tuple(fresh))
    circ(f, c, r, tuple(dark))
    circ(f, c - [r * .08, r * .12], r * .82, tuple(fresh))
    if r > 2.5:
        circ(f, c - [r * .32, r * .30], r * .18, (190, 190, 214))


def mend(a, v, t0, t1, col):
    """Vận công chữa thương: chân khí từ hai lòng bàn tay chảy thành dải sáng, xoáy vào chỗ đau rồi lan khắp cánh tay người kia."""
    pale = tuple(int(c + (255 - c) * .38) for c in col)
    glow = tuple(c / 255 for c in col)

    def fx_(f, fx, w, q, i):
        if not t0 <= q < t1 + 12:
            return f
        g = float(ss((q - t0) / 12) * (1 - ss((q - t1) / 12)))
        p, o, z = a.at(q), v.at(q), w.z * a.k
        spot = o[RE] * .4 + o[RH] * .6
        from .stage import quang

        c = np.array(w.p(*spot))
        quang(fx, c / 2, 96 * z * (.9 + .1 * np.sin(q * .3)), tuple(.26 * g * x for x in glow))
        ov = f.copy()
        for side, j in ((1, LH), (-1, RH)):
            h = p[j]
            quang(fx, np.array(w.p(*h)) / 2, 40 * z, tuple(.20 * g * x for x in glow))
            for n in range(3):  # mỗi tay ba sợi chân khí
                r = RR[(n * 31 + 7 + (0 if side > 0 else 200)) % 6000]
                pts = []
                for u in np.linspace(0, 1, 15):
                    s = u * (1 - .25 * r[0])
                    bow = np.sin(np.pi * u) * (8 + 20 * r[1]) * side + 5 * np.sin(u * 9 - q * .35 + n * 2)
                    d = spot - h
                    m = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-6)
                    pts.append(w.p(*(h + d * u + m * bow * a.k)))
                for k, (x, y) in enumerate(zip(pts, pts[1:])):
                    run = .35 + .65 * max(0., np.sin(k * .55 - q * .42 + n)) ** 2
                    line(ov, x, y, pale, (.5 + 1.5 * run) * z * g)
                    line(fx, np.array(x) / 2, np.array(y) / 2, tuple(.06 * run * g * c_ for c_ in glow), 4 * z)
        for n in range(2):  # vòng khí xoáy quanh chỗ đau
            r = (13 + 9 * n) * z * (1 + .06 * np.sin(q * .3 + n))
            turn = np.degrees(q * (.14 + .03 * n) * (1 if n % 2 else -1))
            cv2.ellipse(ov, tuple(int(k) for k in c), (int(r * 1.35), int(max(1, r * .62))), turn * .2, turn, turn + 230, pale, max(1, int(1.1 * z)), cv2.LINE_AA)
        for n in range(26):  # đốm sáng dâng lên
            r = RR[(n * 53 + 90) % 6000]
            u = (q * .016 * (.7 + r[1]) + r[0]) % 1
            e = w.p(spot[0] + (r[2] - .5) * 130 * a.k + 8 * np.sin(q * .15 + n), spot[1] - 34 + 150 * u)
            circ(ov, e, (.9 + 1.7 * r[3]) * (1 - u) * z * g, pale)
            circ(fx, np.array(e) / 2, 2.6 * z * g * (1 - u), tuple(.2 * x for x in glow))
        return cv2.addWeighted(ov, .3 + .5 * g, f, .7 - .5 * g, 0)

    return fx_


def pool(x, t0, k, dip, shade=1., painted=False):
    """Vũng nước ở mép suối ngay trước mặt người quỳ. Trả về (phần vẽ sau người, phần nước phủ lên bàn tay đang nhúng)."""
    wide, high = 172 * k, 34 * k
    deep, mid, foam = (tuple(int(c * shade) for c in x_) for x_ in (bgr(38, 92, 116), bgr(86, 158, 176), bgr(214, 240, 244)))

    def shape(w, dx, dy, grow=1., a0=0., a1=2 * np.pi, n=44):
        return [w.p(x + np.cos(a) * wide * grow * (1 + .05 * np.sin(3 * a + 1)) + dx, -16 * k + np.sin(a) * high * grow + dy) for a in np.linspace(a0, a1, n)]

    def mirror(f, fx, w, q, i):
        """Trên tranh vẽ sẵn: vũng nước soi bóng chính cảnh vật phía sau, bờ cỏ lởm chởm, không dán một mảng màu phẳng."""
        ring = lambda grow, n=90: np.array([w.p(x + np.cos(a) * wide * .82 * grow * (1 + .07 * np.sin(3 * a + 1) + .035 * np.sin(11 * a)), -16 * k + np.sin(a) * high * .8 * grow * (1 + .08 * np.sin(5 * a)))
                                            for a in np.linspace(0, 2 * np.pi, n, endpoint=False)], np.float32)
        edge = ring(1.)
        x0, y0 = np.maximum(np.floor(edge.min(0)).astype(int) - 12, 0)
        x1, y1 = np.minimum(np.ceil(edge.max(0)).astype(int) + 12, (f.shape[1], f.shape[0]))
        if x1 - x0 < 4 or y1 - y0 < 4:
            return f
        size, off = (y1 - y0, x1 - x0), np.float32([x0, y0])
        fill = lambda pts, soft: cv2.GaussianBlur(cv2.fillPoly(np.zeros(size, np.uint8), [np.round((pts - off) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4), (0, 0), soft).astype(np.float32)[..., None] / 255
        gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        wave = np.sin(gy / (5 * w.z * k) + q * .12) * 3 * w.z * k
        see = cv2.remap(f, (gx + wave).astype(np.float32), np.maximum(0, edge[:, 1].min() - 60 * w.z * k - (gy - y0) * 5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        see = cv2.GaussianBlur(see, (0, 0), 2.2 * w.z * k).astype(np.float32)
        water = see * .62 + np.float32(mid) * .30
        part = f[y0:y1, x0:x1].astype(np.float32)
        rim = fill(ring(1.09), 2.5 * w.z * k)
        part = part * (1 - .55 * rim)
        body = fill(edge, .8 * w.z)
        part = part * (1 - body) + water * body
        f[y0:y1, x0:x1] = np.clip(part, 0, 255).astype(np.uint8)
        for n in range(7):  # vài vệt sáng mảnh trôi trên mặt nước
            r = RR[(n * 17 + 3) % 6000]
            u = (r[0] + q * .0022 * (1 + r[1])) % 1
            c, y = x + (u - .5) * 1.1 * wide, -16 * k + (r[2] - .5) * high * .8
            long = 15 * k * np.sin(np.pi * u)
            line(f, w.p(c - long, y), w.p(c + long, y), tuple(int(.75 * v) for v in foam), 1. * w.z * k)
        for n in range(26):  # cỏ mọc quanh bờ
            r = RR[(n * 29 + 11) % 6000]
            a = 2 * np.pi * (n + r[0]) / 26
            gx_, gy_ = x + np.cos(a) * wide * .86, -16 * k + np.sin(a) * high * .86
            for m in (-1, 0, 1):
                line(f, w.p(gx_ + m * 3 * k, gy_), w.p(gx_ + m * 7 * k + 4 * k * (r[1] - .5), gy_ + (9 + 9 * r[2]) * k), bgr(int(34 * shade), int(58 * shade), int(36 * shade)), 1.6 * w.z * k)
        return f

    def back(f, fx, w, q, i):
        """Rút tay lên rồi thì vũng nước tan dần, không nằm lì dưới chân mọi người."""
        left = 1 - float(ss((q - dip[1] - 8) / 26))
        if left <= 0:
            return f
        if left < 1:
            return cv2.addWeighted(still(f.copy(), fx, w, q, i), left, f, 1 - left, 0)
        return still(f, fx, w, q, i)

    def still(f, fx, w, q, i):
        if painted:
            return mirror(f, fx, w, q, i)
        poly(f, shape(w, 0, -3 * k, 1.08), bgr(92, 84, 78))
        poly(f, shape(w, 0, 0), deep)
        poly(f, shape(w, 0, -5 * k, .86), mid)
        for n in range(9):  # vệt sáng trôi trên mặt nước
            r = RR[(n * 17 + 3) % 6000]
            u = (r[0] + q * .0022 * (1 + r[1])) % 1
            c, y = x + (u - .5) * 1.5 * wide, -16 * k + (r[2] - .5) * high * 1.1
            long = 26 * k * np.sin(np.pi * u)
            line(f, w.p(c - long, y), w.p(c + long, y), foam, 1.8 * w.z * k)
        return f

    def front(f, fx, w, q, i):
        on = float(ss((q - t0 + 4) / 8)) * (1 - float(ss((q - dip[1]) / 8)) if dip[1] < 1e8 else 1.)
        if on <= 0:
            return f
        hx = dip[3](min(q, dip[1]))[0]
        top = f.copy()
        surface = [w.p(hx + u * 46 * k, 11 * k + 1.6 * np.sin(u * 7 + q * .25) * k) for u in np.linspace(-1, 1, 15)]
        poly(top, surface + [w.p(hx + u * 46 * k, 11 * k - 26 * k * np.sqrt(max(0, 1 - u * u))) for u in np.linspace(1, -1, 15)], mid)
        f = cv2.addWeighted(top, .74 * on, f, 1 - .74 * on, 0)
        c = np.array(w.p(hx, 9 * k))
        for n in range(4):  # gợn sóng lan ra từ cổ tay
            u = ((q - t0) / 46 + n / 4) % 1
            g = (1 - u) * on
            cv2.ellipse(f, tuple(int(v_) for v_ in c), (int((16 + 92 * u) * k * w.z), int((4 + 18 * u) * k * w.z)), 0, 0, 360, tuple(int(b_ * g + m_ * (1 - g)) for b_, m_ in zip(foam, mid)), max(1, int(2.6 * g * k * w.z)), cv2.LINE_AA)
        s = q - t0
        if 0 <= s < 24:  # nước bắn lên lúc nhúng tay
            for n in range(14):
                r = RR[(n * 41 + 9) % 6000]
                vx, vy = (r[0] - .5) * 7, 4 + 6 * r[1]
                y = 9 * k + vy * s - .8 * s * s
                if y > 4 * k:
                    circ(f, w.p(hx + vx * s, y), (1.6 + 2 * r[2]) * w.z * k, foam)
        return f

    return back, front
