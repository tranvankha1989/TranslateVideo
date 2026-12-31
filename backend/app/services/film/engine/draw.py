"""Bút vẽ của phim: nét, lửa, tia lửa, khói, chùm sáng, chữ, nền nhiều lớp."""

import os
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .motion import HEAD, HIP, LF, RF

# Khổ phim: tiến trình vẽ được mở riêng cho từng việc nên khổ dọc báo qua biến môi trường
TALL = os.environ.get("FILM_TALL") == "1"
W, Ht = (1080, 1920) if TALL else (1920, 1080)
OX, OY = W // 2, 1100 if TALL else 610  # điểm trên hình ứng với chỗ máy quay nhìn vào
S = 16


def bgr(r, g, b):
    return (b, g, r)


RR = np.random.default_rng(5).random((6000, 6))
yy, xx = np.mgrid[-1 : 1 : Ht * 1j, -1 : 1 : W * 1j]
VG = (1 - 0.30 * np.clip((xx**2 * 0.8 + yy**2 * 0.8) - 0.45, 0, 1))[..., None].astype(np.float32).repeat(3, 2)
FONTS = ("C:/Windows/Fonts/seguisbi.ttf", "C:/Windows/Fonts/segoeuii.ttf", "C:/Windows/Fonts/arialbi.ttf", "C:/Windows/Fonts/arial.ttf")


@lru_cache(maxsize=16)
def font(size):
    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


class View:
    """Máy quay: đổi toạ độ thế giới sang điểm ảnh."""

    def __init__(s, cx, cy, z, dx=0, dy=0, hill=None):
        s.cx, s.cy, s.z, s.dx, s.dy, s.hill = cx, cy, z, dx, dy, hill

    def p(s, x, y):
        if s.hill:  # mọi thứ đứng trên đất đều nâng lên theo mặt đất
            y = y + s.hill(x)
        return (OX + (x - s.cx) * s.z + s.dx, OY - (y - s.cy) * s.z + s.dy)


def ip(q):
    return (int(round(q[0] * S)), int(round(q[1] * S)))


def U(d):
    return np.asarray(d, float) / (np.linalg.norm(d) + 1e-6)


def line(im, a, b, c, w):
    cv2.line(im, ip(a), ip(b), c, max(1, int(round(w))), cv2.LINE_AA, 4)


def circ(im, a, r, c, w=-1):
    if r >= 0.5:
        cv2.circle(im, ip(a), int(r * S), c, w if w < 0 else max(1, int(w)), cv2.LINE_AA, 4)


def poly(im, pts, c):
    cv2.fillPoly(im, [np.round(np.array(pts) * S).astype(np.int32)], c, cv2.LINE_AA, 4)


def bolt(f, fx, a, b, col, w, seed, jag=0.2, glow=0.5):
    """Một tia điện gãy khúc từ a tới b (điểm ảnh); seed đổi thì tia đổi dáng."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    n = np.array([-d[1], d[0]])
    pts = [a]
    for k in range(1, 6):
        pts.append(a + d * k / 6 + n * (RR[(seed * 7 + k * 13) % 6000][k % 6] - 0.5) * 2 * jag)
    pts.append(b)
    g = tuple(glow * c / 255 for c in col)
    for p, q in zip(pts, pts[1:]):
        line(f, p, q, col, w * 2.2)
        line(fx, p / 2, q / 2, g, w * 2)
    for p, q in zip(pts, pts[1:]):
        line(f, p, q, (255, 255, 255), w)


def limb(im, a, b, c, col, w):
    """tay chân: đường cong mềm qua khớp"""
    a, b, c = map(np.array, (a, b, c))
    p = [a]
    q0, q1 = b + (a - b) * 0.28, b + (c - b) * 0.28
    p += [q0 * (1 - t) ** 2 + 2 * t * (1 - t) * b + q1 * t * t for t in np.linspace(0, 1, 6)] + [c]
    for u, v in zip(p, p[1:]):
        line(im, u, v, col, w)


def over(f, top, alpha):
    """Chồng lớp `top` (ảnh hoặc một màu) lên f theo độ đục alpha 0..255."""
    rows = np.flatnonzero(cv2.reduce(alpha, 1, cv2.REDUCE_MAX))
    if not len(rows):
        return f
    a, b = rows[0], rows[-1] + 1
    w = alpha[a:b].astype(np.float32) / 255
    if not isinstance(top, np.ndarray):
        top = np.full((b - a, W, 3), top, np.uint8)
    else:
        top = top[a:b]
    f[a:b] = cv2.blendLinear(top, f[a:b], w, 1 - w)
    return f


def rolling(v, c, a, M):
    """Lớp đất uốn theo độ cao mặt đất: mỗi cột ảnh nâng lên đúng bằng chỗ chân người đứng."""
    X = np.arange(W, dtype=np.float32)
    lift = v.hill(v.cx + (X - OX - v.dx) / v.z) * v.z
    mx = np.broadcast_to(((X - M[0, 2]) / M[0, 0]).astype(np.float32), (Ht, W)).copy()
    my = ((np.arange(Ht, dtype=np.float32)[:, None] + lift[None] - M[1, 2]) / M[1, 1]).astype(np.float32)
    edge = cv2.BORDER_REFLECT_101 if TALL else cv2.BORDER_REPLICATE
    top = my < 0  # trên mép lớp đất thì trong suốt, dưới mép thì kéo dài
    al = cv2.remap(a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    al[top] = 0
    return cv2.remap(c, mx, my, cv2.INTER_LINEAR, borderMode=edge), al


def bg(v, art):
    f, HZ = None, float(OY)
    for k in ("sky", "mt1", "sea", "mt2", "gnd"):
        c, a, (ox, oy), p = art[k]
        zl = 1 + (v.z - 1) * p**0.5 if p < 1 else v.z
        by = 0 if k == "gnd" else -190
        px = v.dx * p**0.5
        py = v.dy * p**0.5
        M = np.float32([[zl, 0, OX - (ox + v.cx * p) * zl + px], [0, zl, OY - (oy - by - v.cy * (p if p < 1 else 1)) * zl + py]])
        if k != "gnd" and k != "sky":
            M[1, 2] = HZ - oy * zl
        if k == "sky":
            HZ = OY - (190 - 170) * 1 - (170 - v.cy) * 0.35 + py * 0.5 - (v.z - 1) * 60
            M[1, 2] = HZ - oy * zl
        if k == "gnd" and v.hill:
            f = over(f, *rolling(v, c, a, M))
            continue
        I = cv2.warpAffine(c, M, (W, Ht), borderMode=cv2.BORDER_REPLICATE)
        if f is None:
            f = I
        elif a is None:
            y0 = int(np.clip(M[1, 2], 0, Ht))
            f[y0:] = I[y0:]
        else:
            # Khổ dọc nhìn xuống dưới hết lớp đất: kéo dài mép đất, không để lộ lớp nền phía sau
            f = over(f, I, cv2.warpAffine(a, M, (W, Ht), borderMode=cv2.BORDER_REPLICATE if TALL and k == "gnd" else cv2.BORDER_CONSTANT))
    return f


def fg(f, v, art):
    c, a, (ox, oy), p = art["fg"]
    z = v.z * 1.15
    M = np.float32(
        [
            [z, 0, OX - (ox + v.cx * p) * z + v.dx * 1.4],
            [0, z, Ht - (oy - 40) * z + (v.cy - 150) * 1.3 * z + v.dy * 1.4 + (v.z - 0.8) * 150],
        ]
    )
    M[1, 2] = max(M[1, 2], Ht - a.shape[0] * z)  # máy quay cúi thấp thì mép dưới lớp cỏ vẫn sát đáy khung
    return over(f, tuple(int(x) for x in c[0, 0]), cv2.warpAffine(a, M, (W, Ht)))


def shadow(f, v, p, bx):
    x, y = v.p((p[HIP, 0] + (p[LF, 0] + p[RF, 0]) / 2) / 2, -2)
    h = np.clip(1 - p[[LF, RF, HIP, HEAD], 1].min() / 420, 0.25, 1)
    w = 70 + abs(p[HEAD, 0] - p[HIP, 0]) * 0.6
    x0, x1, y0, y1 = [int(k) for k in (x - w * 1.6 * v.z, x + w * 1.6 * v.z, y - 26 * v.z, y + 26 * v.z)]
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(W, x1), min(Ht, y1)
    if x1 <= x0 or y1 <= y0:
        return
    M = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.ellipse(M, (int(x - x0), int(y - y0)), (int(w * h * v.z), int(10 * h * v.z)), 0, 0, 360, int(120 * h), -1, 16)
    M = cv2.GaussianBlur(M, (0, 0), 4)[..., None] / 255.0
    f[y0:y1, x0:x1] = (f[y0:y1, x0:x1] * (1 - M) + np.array(bgr(24, 20, 44)) * M).astype(np.uint8)


def flame(im, fx, v, s, org, rate, size, seed, life=11, wind=(0, 0), t0=-1e9, t1=1e9, glow=0.35, cols=None):
    """lửa kiểu hoạt hình: hạt sinh ra ở org(t), bay lên rồi nhỏ dần"""
    L = []
    for k in range(int((s - life) * rate), int(s * rate) + 1):
        b = k / rate
        if not t0 <= b <= t1:
            continue
        a = (s - b) / life
        if not 0 <= a < 1:
            continue
        r = RR[(k * 7 + seed * 911) % 6000]
        o = org(b)
        if o is None:
            continue
        x = o[0] + (r[0] - 0.5) * size * 1.1 + (wind[0] + (r[2] - 0.5) * 3.2) * a * life + np.sin(a * 5 + r[3] * 6) * size * 0.22
        y = o[1] + (r[1] - 0.5) * size * 0.6 + (4.2 + 5.5 * r[4]) * a * life * size / 34 + wind[1] * a * life
        L.append((a, v.p(x, y), size * (0.40 + 0.36 * r[5]) * (1 - a) ** 0.6 * v.z, np.sin(a * 6 + r[3] * 6) * 0.45 + wind[0] * 0.12))
    c0, c1, c2 = cols or (bgr(214, 52, 30), bgr(255, 132, 24), bgr(255, 226, 96))
    lit = tuple(glow * k / 255 for k in cols[1]) if cols else (0.05 * glow, 0.35 * glow, 1.0 * glow)
    for sc, col, lim in ((1, c0, 1), (0.76, c1, 0.8), (0.46, c2, 0.55)):
        for a, q, r, k in L:
            if a < lim:
                R = r * sc * (1 if a < lim * 0.6 else (1 - (a - lim * 0.6) / (lim * 0.4)) ** 0.5)
                x, y = q
                tip = R * (1.5 + 2.6 * a)
                circ(im, (x, y), R, col)
                poly(
                    im,
                    [
                        (x - R * 0.97, y - R * 0.12),
                        (x - R * 0.5 + k * R * 0.4, y - tip * 0.62),
                        (x + k * R, y - tip),
                        (x + R * 0.55 + k * R * 0.3, y - tip * 0.55),
                        (x + R * 0.97, y - R * 0.12),
                    ],
                    col,
                )
    for a, q, r, k in L:
        circ(fx, np.array(q) / 2, r * 0.6, lit)


def sparks(im, fx, v, s, x, y, t0, n, col, pw, seed, life=16, g=0.55):
    a = s - t0
    if not 0 <= a < life:
        return
    for k in range(n):
        r = RR[(k * 13 + seed * 401) % 6000]
        an = r[0] * 2 * np.pi
        sp = pw * (0.25 + r[1])
        lf = life * (0.45 + 0.55 * r[2])
        if a >= lf:
            continue

        def f(t):
            return (
                x + np.cos(an) * sp * (1 - np.exp(-t * 0.16)) / 0.16,
                y + np.sin(an) * sp * (1 - np.exp(-t * 0.16)) / 0.16 - g * t * t * 0.5,
            )

        p, q = v.p(*f(a)), v.p(*f(max(0, a - 1.8)))
        w = (1 - a / lf) * (3 + 5 * r[3]) * v.z
        line(im, p, q, (255, 255, 255) if r[4] > 0.45 else col, w)
        line(fx, np.array(p) / 2, np.array(q) / 2, tuple(c / 255 * 0.9 for c in col), w)


def star(im, fx, v, x, y, R, col, rot=0, n=8):
    c = np.array(v.p(x, y))
    pts = [
        c + np.array([np.cos(t), np.sin(t)]) * R * v.z * (1 if k % 2 == 0 else 0.3) * (1 if k % 4 == 0 else 0.68)
        for k, t in enumerate(np.linspace(0, 2 * np.pi, 2 * n + 1)[:-1] + rot)
    ]
    poly(im, pts, (255, 255, 255))
    poly(fx, np.array(pts) / 2, tuple(k / 255 * 1.2 for k in col))


def puffs(f, v, s, t0, x, n, spread, size, life, seed, col, up=1.2, dirx=0):
    a = s - t0
    if not 0 <= a < life:
        return f
    M = np.zeros((Ht // 2, W // 2), np.uint8)
    u = a / life
    for k in range(n):
        r = RR[(k * 17 + seed * 577) % 6000]
        e = 1 - np.exp(-a * 0.11)
        px = x + ((r[0] - 0.5) * 2 * spread + dirx) * e
        py = 8 + (r[1] * size * 0.9) + up * a * (0.4 + r[2])
        R = size * (0.45 + 0.75 * r[3]) * (0.35 + 0.75 * e) * (1 - u) ** 0.45
        circ(M, np.array(v.p(px, py)) / 2, R * v.z / 2, 255)
    M = cv2.GaussianBlur(M, (0, 0), 2.2)
    hi = cv2.warpAffine(M, np.float32([[1, 0, 5 * v.z], [0, 1, 9 * v.z]]), (W // 2, Ht // 2), borderMode=cv2.BORDER_REPLICATE)
    lt = cv2.resize(cv2.subtract(M, hi), (W, Ht))
    M = cv2.resize(M, (W, Ht))
    al = (M[..., None] / 255.0 * min(0.92, 1.5 * (1 - u))).astype(np.float32)
    c = np.array(col, np.float32) * (1 - lt[..., None] / 255.0) + np.array(bgr(255, 226, 178) if sum(col) > 400 else bgr(150, 166, 206), np.float32) * (lt[..., None] / 255.0)
    return (f * (1 - al) + c * al).astype(np.uint8)


def beam(im, fx, v, p0, p1, R, cols, s, seed):
    p0, p1 = np.array(p0), np.array(p1)
    n = 26
    d = p1 - p0
    L = np.linalg.norm(d)
    if L < 5:
        return
    t = np.linspace(0, 1, n)
    for sc, col in zip((1, 0.68, 0.36), cols):
        up, dn = [], []
        for k in t:
            wv = 1 + 0.16 * np.sin(k * L / 26 - s * 1.7 + seed) + 0.1 * np.sin(k * L / 11 - s * 3.1)
            h = R * sc * wv * min(1, k * 7 + 0.25)
            c = p0 + d * k
            up.append(v.p(c[0], c[1] + h))
            dn.append(v.p(c[0], c[1] - h))
        poly(im, up + dn[::-1], col)
        if sc == 0.68:
            poly(fx, np.array(up + dn[::-1]) / 2, tuple(c / 255 * 0.8 for c in cols[0]))
    for k in range(9):  # tia điện quấn quanh
        r = RR[(int(s * 1.3) * 31 + k * 7 + seed) % 6000]
        x0 = r[0]
        pts = []
        for j in range(5):
            kk = min(1, x0 + j * 0.035)
            c = p0 + d * kk
            rr = RR[(int(s * 1.3) * 17 + k * 11 + j + seed) % 6000]
            pts.append(v.p(c[0], c[1] + (rr[1] - 0.5) * R * 3.4))
        for a, b in zip(pts, pts[1:]):
            line(im, a, b, cols[1], 3 * v.z)


@lru_cache(maxsize=8)
def _letters(t, size, edge):
    """(ruột chữ, viền chữ) của một dòng. Một câu đứng trên hình vài giây nên chỉ vẽ chữ một lần."""
    ft, out = font(size), []
    for wide in (0, edge):
        m = Image.new("L", (W, 130), 0)
        ImageDraw.Draw(m).text((W // 2, 60), t, 255, font=ft, anchor="mm", stroke_width=wide, stroke_fill=255)
        out.append(np.array(m)[..., None] / 255.0)
    return out


def text(f, t, al, y=985, size=46, color=(255, 255, 255), centred=TALL):
    ft = font(size)
    if ft.getlength(t) > W - 110:  # chữ dài thì xuống dòng, cân đều các dòng
        def wrap(wide):
            rows = [""]
            for w in t.split():
                if rows[-1] and ft.getlength(f"{rows[-1]} {w}") > wide:
                    rows.append(w)
                else:
                    rows[-1] = f"{rows[-1]} {w}".strip()
            return rows

        rows = wrap(W - 110)
        for wide in range(int(ft.getlength(t) / len(rows)), W - 110, 20):  # hẹp nhất mà không thêm dòng: dòng cuối khỏi lẻ một chữ
            if len(even := wrap(wide)) == len(rows):
                rows = even
                break
        if len(rows) > 1:
            if not centred:  # khổ ngang: chữ sát đáy hình, thêm dòng thì đẩy lên trên
                y -= (len(rows) - 1) * size * .64
            half = (len(rows) - 1) / 2 * size * 1.28
            y = min(max(y, 60 + half), Ht - 70 - half)  # người dùng kéo sát mép: cả khối chữ vẫn nằm trong hình
            for k, row in enumerate(rows):
                text(f, row, al, int(y + (k - (len(rows) - 1) / 2) * size * 1.28), size, color)
            return
        size = int(size * (W - 110) / ft.getlength(t))
        ft = font(size)
    y = min(max(y, 60), Ht - 70)
    edge = min(5, max(2, round(size / 9)))  # chữ nhỏ thì viền mảnh theo
    fill, rim = _letters(t, size, edge)
    o = rim * al * 0.85
    k = fill * al
    r = f[y - 60 : y + 70]
    r = r * (1 - o) + np.array([30, 16, 14]) * o
    r = r * (1 - k) + np.array(color[::-1]) * k
    f[y - 60 : y + 70] = r.astype(np.uint8)


def speed(f, v, x, y, seed, al, dark=False):
    M = np.zeros((Ht // 2, W // 2), np.uint8)
    c = np.array(v.p(x, y)) / 2
    for k in range(70):
        r = RR[(k * 19 + seed * 101) % 6000]
        an = r[0] * 2 * np.pi
        d = np.array([np.cos(an), np.sin(an)])
        n = np.array([-d[1], d[0]])
        r0 = 210 + 240 * r[1]
        poly(M, [c + d * r0, c + d * 1300 + n * (6 + 22 * r[2]), c + d * 1300 - n * (6 + 22 * r[2])], 255)
    M = cv2.resize(M, (W, Ht))[..., None] / 255.0 * al
    return (f * (1 - M) + (0 if dark else 255) * M).astype(np.uint8)
