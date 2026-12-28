"""Bốn cách tung chiêu có người, có vật hiện ra: triệu hồi linh thú lao tới, gọi vật khổng lồ giáng xuống, phân thân và trận pháp.

form["thing"] là hình AI vẽ (linh thú, thần binh, cột trận); chưa có thì app tự vẽ rồng khí, cự kiếm, kiếm trận theo màu của chiêu.
Mỗi hàm trả về hàm vẽ (f, fx, w, q, i, s), s = số nhịp tính từ lúc ra chiêu; s âm là còn đang tụ lực.
"""
import copy
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import draw as D
from . import vfx
from .draw import RR, U, circ, line, poly
from .elements import _glow, tones
from .motion import CHEST, HIP, ss
from .puppet import paste, read_rgba

KINDS = ("summon", "drop", "clone", "array")
PICTURED = ("summon", "drop", "array")  # chiêu nào dùng được hình của người dùng
PILLARS = 8
RING = 250.  # bán kính trận, FLAT = trận nằm bẹp trên đất bao nhiêu
FLAT = .26
SWOOP = 22   # linh thú lao xuyên qua địch lần đầu sau bấy nhiêu nhịp
CLONES = ((-150, 12), (130, 22), (-270, 32), (250, 46), (-60, 46))  # (đứng lệch so với người thật, lúc chém tới)


@lru_cache(maxsize=16)
def _thing(path):
    img = read_rgba(Path(path))
    k = 700 / max(img.shape[:2])
    return cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img


def _place(f, w, path, o, size, ang=0., flip=False, al=1.):
    """Đặt hình vào cảnh: tâm o, cạnh dài size (toạ độ cảnh), xoay ang (rad, ngược kim đồng hồ), flip = lật ngang."""
    img = _thing(path)
    h, b = img.shape[:2]
    k = size * w.z / max(h, b)
    if k * max(h, b) < 3 or al <= .02:
        return
    c, s = np.cos(-ang), np.sin(-ang)
    L = np.array([[c, -s], [s, c]]) @ np.diag([-k if flip else k, k])
    M = np.column_stack([L, np.array(w.p(*o), float) - L @ np.array([b / 2, h / 2])])
    if al < 1:
        img = img.copy()
        img[..., 3] = (img[..., 3] * al).astype(np.uint8)
    paste(f, img, M)


def _halo(fx, w, o, r, col, g):
    from .stage import quang
    if g > .01:
        quang(fx, np.array(w.p(*o)) / 2, r * w.z, _glow(col, g))


# ── Linh thú ──
def _curve(points, times):
    """Đường bay trơn qua các điểm, đúng lúc."""
    P, T = np.array(points, float), np.array(times, float)
    M = np.gradient(P, T, axis=0)

    def at(t):
        t = float(np.clip(t, T[0], T[-1]))
        k = int(np.clip(np.searchsorted(T, t, "right") - 1, 0, len(T) - 2))
        n = T[k + 1] - T[k]
        u = (t - T[k]) / n
        return (2 * u ** 3 - 3 * u ** 2 + 1) * P[k] + (u ** 3 - 2 * u ** 2 + u) * n * M[k] + (3 * u ** 2 - 2 * u ** 3) * P[k + 1] + (u ** 3 - u ** 2) * n * M[k + 1]

    return at


SKULL = [(-.75, .42), (-.2, .66), (.35, .56), (.75, .30), (1.35, .30), (1.55, .10), (1.42, -.06), (.6, -.08), (-.1, -.12), (-.75, -.42)]
JAW = [(-.25, -.12), (.5, -.14), (1.22, -.10), (1.12, -.28), (.35, -.42), (-.35, -.46)]
HORN = [(-.05, .52), (-.55, 1.02), (-1.35, 1.30), (-.85, .82), (-.42, .42)]


def _dragon(f, fx, w, at, s, size, form, q, g):
    """Rồng khí uốn lượn theo đường bay: đầu ở chỗ hiện tại, thân là những chỗ đầu vừa đi qua."""
    deep, mid, light = tones(form["col"])
    ink = tuple(k * .28 for k in deep)
    n = 46
    P = np.array([at(s - .62 * k) for k in range(n)])
    T = np.gradient(P, axis=0) * -1
    T /= np.linalg.norm(T, axis=1)[:, None] + 1e-6
    N = np.column_stack([-T[:, 1], T[:, 0]])
    P = P + N * (np.sin(q * .34 - np.arange(n) * .42) * np.minimum(np.arange(n) * 2.2, 26))[:, None]  # uốn mình
    out = [k for k in range(n) if s - .62 * k >= -7]  # phần chưa chui ra khỏi cổng thì chưa thấy
    R = size * .40 * np.minimum(1, .72 + .05 * np.arange(n)) * (1 - np.arange(n) / n) ** .62
    up = N * np.where(N[:, 1:] >= 0, 1, -1)  # phía lưng
    for k in reversed(out):
        if k % 2 == 0 and k > 1:  # vây lưng
            b = P[k] + up[k] * R[k] * .8
            poly(f, [w.p(*(b + T[k] * R[k] * .6)), w.p(*(b + up[k] * R[k] * .95 - T[k] * R[k] * 1.1)), w.p(*(b - T[k] * R[k] * .6))], light)
    for sc, col, off in ((1.16, ink, 0), (1., mid, 0), (.62, light, -.34)):  # viền mực, thân, bụng sáng
        for k in reversed(out[1:]):
            a, b = P[k] + up[k] * R[k] * off, P[k - 1] + up[k - 1] * R[k - 1] * off
            line(f, w.p(*a), w.p(*b), col, max(1., 2 * R[k] * sc * w.z))
    for k in out[2:]:  # vảy
        if k % 2:
            line(f, w.p(*(P[k] + up[k] * R[k] * .75)), w.p(*(P[k] + up[k] * R[k] * -.05 - T[k] * R[k] * .35)), deep, 3 * w.z)
    for k, way in ((11, 1), (24, 1)):  # chân có vuốt
        if k in out:
            o = P[k] - up[k] * R[k] * .7
            knee = o - up[k] * size * .24 - T[k] * size * .14 * np.sin(q * .3 + k)
            paw = knee - up[k] * size * .12 + T[k] * size * .17
            for a, b in ((o, knee), (knee, paw)):
                line(f, w.p(*a), w.p(*b), ink, size * .15 * w.z)
                line(f, w.p(*a), w.p(*b), mid, size * .095 * w.z)
            for j in (-.5, 0, .5):
                line(f, w.p(*paw), w.p(*(paw + (T[k] * np.cos(j) - up[k] * np.sin(j + .5)) * size * .15)), light, 4 * w.z)
    for k in out[::5]:
        _halo(fx, w, P[k], R[k] * 3.2, form["col"], .22 * g)
    # đầu
    head, t = P[0], T[0]
    v = np.array([-t[1], t[0]]) * (1 if t[0] >= 0 else -1)
    put = lambda x, y: w.p(*(head + t * x * size * .62 + v * y * size * .62))
    gape = .16 + .14 * np.sin(q * .5)
    for j in range(7):  # bờm bay ra sau
        r = RR[(j * 13) % 6000]
        a = (-.55 - .1 * j, .5 - .16 * j)
        poly(f, [put(a[0] + .3, a[1] + .16), put(a[0] - 1.1 - .5 * r[0], a[1] + .22 + .18 * np.sin(q * .4 + j)), put(a[0] + .25, a[1] - .16)], light if j % 2 else mid)
    for dx, col in ((-.22, deep), (0, light)):
        poly(f, [put(x + dx, y) for x, y in HORN], col)
    jaw = [(x, y - gape * max(0, x)) for x, y in JAW]
    for grow, a, b in ((1.13, ink, ink), (1., deep, mid)):
        for shape, col in ((jaw, a), (SKULL, b)):
            c = np.mean(shape, 0)
            poly(f, [put(*(c + (np.array(p) - c) * grow)) for p in shape], col)
    for x in (.62, .85, 1.08, 1.3):  # răng
        poly(f, [put(x, -.04), put(x + .06, -.24), put(x + .13, -.04)], (255, 255, 255))
    poly(f, [put(.18, .34), put(.62, .22), put(.32, .10)], (255, 255, 255))
    circ(f, put(.40, .22), size * .035 * w.z, ink)
    line(f, put(.05, .50), put(.72, .27), ink, 5 * w.z)
    circ(f, put(1.38, .16), size * .025 * w.z, ink)
    for sg in (1, -1):  # râu
        W_ = [put(1.3 - .28 * j, -.02 + sg * (.10 + .05 * j) + .13 * np.sin(q * .3 + j * .8 + sg)) for j in range(8)]
        for j, (a, b) in enumerate(zip(W_, W_[1:])):
            line(f, a, b, light, max(1, (6 - .7 * j)) * w.z)
    _halo(fx, w, head, size * 1.5, form["col"], .5 * g)


def summon(a, v, form, c0, c1, c2, d):
    from .moves import _seal
    L, x0, X = c2 - c1, a.x(c1), v.x(c1)
    base = max(0., a.at(c1, False)[HIP, 1] - 150)
    gate = np.array([x0 - d * 90, 430. + base])
    far = X + d * 150
    at = _curve([gate - [d * 170, 60], gate, [x0 + d * 110, 560 + base], [X, 150], [far, 300], [X - d * 60, 600], [X, 120]],
                [-8, 0, 7, SWOOP, SWOOP + 7, SWOOP + 16, L])

    def draw(f, fx, w, q, i, s):
        g = float(np.clip((s + c1 - c0 - 6) / 14, 0, 1)) * float(np.clip((26 - s) / 10, 0, 1))
        _seal(f, fx, w, gate, 175, g, q, {**form, "icon": None})
        if g > 0:
            _halo(fx, w, gate, 210 * g, form["col"], .35 * g)
        if not -6 <= s < L + 5:
            return
        fade = min(1, (L + 5 - s) / 6)
        if form.get("thing"):
            p = at(s)
            t = U(at(s + .8) - at(s - .8))
            back = t[0] < 0
            ang = np.arctan2(t[1], t[0]) if not back else np.arctan2(-t[1], -t[0])
            size = 430 * float(np.clip((s + 6) / 12, .15, 1))
            for k in (3, 2, 1):  # tàn ảnh phía sau
                _place(f, w, form["thing"], at(s - 1.5 * k), size * (1 - .05 * k), ang, back, .20 * fade)
            _halo(fx, w, p, size * .75, form["col"], .45 * fade)
            _place(f, w, form["thing"], p, size * (1 + .02 * np.sin(q * .5)), ang + .07 * np.sin(q * .45), back, fade)
        else:
            _dragon(f, fx, w, at, s, 118, form, q, fade)
        vfx.sparks(f, fx, w, q, lambda t: tuple(at(t - c1)), c1 - 4, c2, 110, form["col"], 8, 26, .2, 71, (0, 2), 1.2, swirl=.5)

    return draw


# ── Vật khổng lồ ──
def _great_sword(f, fx, w, x, y, h, form, g):
    """Cự kiếm bằng khí, mũi chúc xuống ở (x, y), dài h."""
    deep, mid, light = tones(form["col"])
    b = h * .075
    P = lambda dx, u: w.p(x + dx, y + h * u)
    for k, cl in ((1.35, tuple(c * .35 for c in deep)), (1., mid)):
        poly(f, [P(0, -.012 * k), P(b * k, .09), P(b * k, .70), P(-b * k, .70), P(-b * k, .09)], cl)
    poly(f, [P(0, 0), P(b, .09), P(b, .70), P(0, .70)], deep)
    poly(f, [P(-b * .16, .08), P(b * .16, .08), P(b * .16, .70), P(-b * .16, .70)], light)
    poly(f, [P(-b * 2.9, .74), P(-b * 2.2, .69), P(b * 2.2, .69), P(b * 2.9, .74), P(b * .9, .735), P(-b * .9, .735)], light)
    poly(f, [P(-b * .34, .735), P(b * .34, .735), P(b * .34, .93), P(-b * .34, .93)], deep)
    circ(f, P(0, .95), b * .62 * w.z, light)
    for u in (.16, .30, .44, .58):  # hoa văn khắc trên lưỡi
        poly(f, [P(-b * .62, u), P(0, u + .035), P(b * .62, u), P(0, u + .015)], light)
    if h > 400:
        for u in (.12, .32, .52, .72):
            _halo(fx, w, (x, y + h * u), b * 4.2, form["col"], .30 * g)
    else:
        _halo(fx, w, (x, y + h * .4), b * 5, form["col"], .16 * g)


def drop(a, v, form, c0, c1, c2, d):
    from .moves import _seal
    L, X = c2 - c1, v.x(c1)

    def draw(f, fx, w, q, i, s):
        if s < -8 or s > L + 34:
            return
        x = v.x(min(q, c2))
        g = float(ss((s + 8) / 18)) * float(np.clip((L + 34 - s) / 14, 0, 1))
        cy = 760.
        _seal(f, fx, w, (x, cy), 300, g * float(np.clip((L + 6 - s) / 8, 0, 1)), q, {**form, "icon": None}, .30)
        _seal(f, fx, w, (x, 8), 210, g * float(np.clip((L + 4 - s) / 8, 0, 1)) * .9, q, form, .22)
        fall = float(np.clip((s - L + 9) / 9, 0, 1)) ** 2.2  # treo lơ lửng rồi ập xuống
        size, tall = 430., 560.
        grow = float(ss((s + 4) / 22))
        if grow <= 0:
            return
        hang = 540. + 10 * np.sin(q * .2)
        if s > L:
            size, tall = size * 1.02, tall * 1.0
        if form.get("thing"):
            img = _thing(form["thing"])
            half = size * img.shape[0] / max(img.shape[:2]) / 2
            y = (hang + half) * (1 - fall) + (half - 24) * fall
            if 0 < fall < 1:
                for k in (3, 2, 1):
                    _place(f, w, form["thing"], (x, y + 70 * k), size, 0, d < 0, .16)
            _halo(fx, w, (x, y), size * .7, form["col"], .4 * g)
            _place(f, w, form["thing"], (x, y), size * grow, 0, d < 0, g)
        else:
            y = hang * (1 - fall) - 46 * fall
            ov = f.copy()
            _great_sword(ov, fx, w, x, y, tall * grow, form, g)
            cv2.addWeighted(ov, g, f, 1 - g, 0, f)
        for k in range(16):  # linh khí kéo xuống theo
            r = RR[(k * 37 + 9) % 6000]
            ph = (q * .05 + r[0]) % 1
            px = x + (r[1] - .5) * 420
            line(f, w.p(px, 720 * (1 - ph)), w.p(px, 720 * (1 - ph) + 60), tones(form["col"])[2], 3 * g * np.sin(np.pi * ph) * w.z)

    return draw


# ── Phân thân ──
def _double(a, n, c1, c2, v, d):
    """Một phân thân: bước ra từ người thật, đứng thủ thế rồi lao xuyên qua địch đúng lúc của mình."""
    off, hit = CLONES[n]
    c = copy.copy(a)
    x0, X, H = a.x(c1), v.x(c1), max(0., a.at(c1, False)[HIP, 1] - 150)
    last_ = c1 + hit >= c2 - 5
    tc = c2 if last_ else c1 + hit
    side = (1 if n == 3 else -1) if last_ else 1  # hai phân thân cuối ập vào từ hai phía
    from .motion import Actor
    for k, val in vars(Actor(x0, a.f(c1))).items():
        setattr(c, k, val)
    c.k, c.build, c.beat = a.k, a.build, (a.beat + .37 * n) % 1
    for k in ("aims", "cross", "paths", "reach", "looks", "limp", "bloom", "rides", "palms", "air", "mute", "hold"):
        setattr(c, k, [])
    c.hold = [(0, "guard")]
    c.hot = [(c1 - 20, c2 + 40)]
    c.eye, c.mood, c.wound = [(0, "angry")], [(0, "normal")], [(0, 0)]
    born = c1 - 10 + 2 * n
    spot = x0 + off
    c.move(born, born + 9, spot, "out")
    go = tc - 9
    if last_ and side > 0:  # vòng ra sau lưng địch trước đã
        c.move(born + 12, go - 6, X + d * 330, "s")
        c.face.append((go - 5, -d))
        c.fly += [(born + 12, (born + go) / 2 + 3, 0, 330, "out"), ((born + go) / 2 + 3, go - 4, 330, 0, "in")]
        c.move(go, tc + 7, X - d * 150, "s")
    else:
        c.move(go, tc + 7, X + d * (170 if not last_ else 120), "s")
    if H > 0 and not (last_ and side > 0):  # người thật đang ở trên cao thì phân thân từ trên cao đâm xuống
        c.fly += [(born, go, H, H, "s"), (go, tc, H, 0, "in")]
    c.act(born, ("guard", 0), ("coil", go - born), ("blade_up", 4), ("blade_down", 5), ("lunge", 8), bl=1)
    c.span = (born, tc + 12)
    c.strike = tc
    return c


def clone(a, v, form, c0, c1, c2, d):
    from . import stage
    team = [_double(a, n, c1, c2, v, d) for n in range(len(CLONES))]
    deep, mid, light = tones(form["col"])

    def draw(f, fx, w, q, i, s):
        for n, c in enumerate(team):
            t0, t1 = c.span
            for t, y in ((t0, 120), (t1 - 5, 120)):  # hiện ra và tan đi trong một làn khói
                if t <= q < t + 30:
                    vfx.smoke(f, fx, w, q, c.x(t), 60, t, 28, 62, tuple(.5 * k + 90 for k in form["col"]), n, 7, 1.5, 2.2, .75, form["col"])
            if not t0 <= q < t1:
                continue
            p = c.at(q)
            al = .92 * min(1, (q - t0 + 1) / 5) * min(1, (t1 - q) / 5)
            u = stage.beside(w, c, q)
            if c.strike - 9 <= q < c.strike + 6:  # tàn ảnh lúc lao
                for k in (3, 2, 1):
                    ov = f.copy()
                    stage.man(ov, u, c, c.at(q - 1.6 * k), i, q, mono=mid)
                    cv2.addWeighted(ov, .30 - .07 * k, f, .70 + .07 * k, 0, f)
            ov = f.copy()
            stage.man(ov, u, c, p, i, q)
            stage.weapon(ov, fx, u, c, p, q, 0)
            ink = ov.copy()
            stage.man(ink, u, c, p, i, q, mono=mid)
            cv2.addWeighted(ink, .15, ov, .85, 0, ov)  # nhuộm nhẹ màu của chiêu để biết đâu là người thật
            cv2.addWeighted(ov, al, f, 1 - al, 0, f)
            _halo(fx, w, p[CHEST], 150, form["col"], .20 * al)
            b = q - c.strike
            if 0 <= b < 7:  # vết chém ngang người địch
                o, way = v.at(q)[CHEST], (n % 2 * 2 - 1) * .5
                e = np.array([np.cos(way), np.sin(way)]) * 190
                k = 1 - b / 7
                for wd, cl in ((26, mid), (11, (255, 255, 255))):
                    P, R = w.p(*(o - e)), w.p(*(o + e))
                    m = w.p(*(o + [e[1] * .06 * wd, 0]))
                    poly(f, [P, (m[0], m[1] - wd * k * w.z), R, (m[0], m[1] + wd * k * w.z)], cl)
                _halo(fx, w, o, 230, form["col"], .6 * k)

    return draw


# ── Trận pháp ──
def array(S, a, v, form, c0, c1, c2, d):
    from .moves import _seal
    L = c2 - c1
    deep, mid, light = tones(form["col"])
    around = [(k * 2 * np.pi / PILLARS + .2) for k in range(PILLARS)]
    pulses = (14, 27, 40)

    def pillar(f, fx, w, x, k, s, q):
        th = around[k]
        b = s + 4 - 1.5 * k  # lần lượt cắm xuống quanh địch
        if b < 0:
            return
        shut = 1 - .30 * float(ss((s - L + 14) / 14))
        px, py = x + RING * shut * np.cos(th), RING * FLAT * shut * np.sin(th)
        y = 520 * max(0, 1 - b / 7) ** 1.6 + 26 * float(np.clip((s - L + 12) / 12, 0, 1))
        al = min(1, b / 3) * float(np.clip((L + 8 - s) / 7, 0, 1))
        if al <= 0:
            return
        h = 250 * (1 - .12 * np.sin(th))
        if form.get("thing"):
            img = _thing(form["thing"])
            half = h * img.shape[0] / max(img.shape[:2]) / 2
            _place(f, w, form["thing"], (px, py + y + half - 14), h, 0, np.cos(th) > 0, al)
            _halo(fx, w, (px, py + y + half), 90, form["col"], .28 * al)
        else:
            ov = f.copy()
            _great_sword(ov, fx, w, px, py + y - 22, h, form, .7 * al)
            cv2.addWeighted(ov, al, f, 1 - al, 0, f)
        if 7 <= b < 12:
            circ(fx, np.array(w.p(px, py)) / 2, 40 * (12 - b) / 5 * w.z, _glow(form["col"], .9))

    def tops(s, x):
        shut = 1 - .30 * float(ss((s - L + 14) / 14))
        return [np.array([x + RING * shut * np.cos(t), RING * FLAT * shut * np.sin(t) + 165]) for t in around]

    def wall(f, fx, w, x, s, q, i, back):
        """Màn sáng nối các cột, nửa sau vẽ trước người, nửa trước vẽ đè lên người."""
        g = float(np.clip((s - 9) / 6, 0, 1)) * float(np.clip((L + 5 - s) / 6, 0, 1))
        if g <= 0:
            return
        P, ov = tops(s, x), f.copy()
        near = [k for k in range(PILLARS) if (np.sin(around[k]) + np.sin(around[(k + 1) % PILLARS]) > 0) == back]
        for k in near:
            a_, b_ = P[k], P[(k + 1) % PILLARS]
            poly(ov, [w.p(*a_), w.p(*b_), w.p(b_[0], b_[1] - 160), w.p(a_[0], a_[1] - 160)], mid)
        cv2.addWeighted(ov, .15 * g, f, 1 - .15 * g, 0, f)
        for k in near:
            a_, b_ = P[k], P[(k + 1) % PILLARS]
            if form["el"] == "lightning":
                D.bolt(f, fx, w.p(*a_), w.p(*b_), form["col"], 4 * g * w.z, i // 2 * 3 + k, .12, .4)
            else:
                line(f, w.p(*a_), w.p(*b_), light, 4 * g * w.z)
                line(fx, np.array(w.p(*a_)) / 2, np.array(w.p(*b_)) / 2, _glow(form["col"], .7 * g), 5 * w.z)

    spot = lambda q: v.x(min(q, c2))

    def behind(f, fx, w, q, i):  # nửa trận ở phía sau lưng địch
        s = q - c1
        if not -14 <= s < L + 8:
            return f
        x = spot(q)
        g = float(np.clip((s + 14) / 10, 0, 1)) * float(np.clip((L + 8 - s) / 8, 0, 1))
        _seal(f, fx, w, (x, 6), RING * 1.12, g, q, form, FLAT)
        _seal(f, fx, w, (x, 6), RING * .62, g * .8, -q * 1.6, {**form, "icon": None}, FLAT)
        for k in range(PILLARS):
            if np.sin(around[k]) > 0:
                pillar(f, fx, w, x, k, s, q)
        wall(f, fx, w, x, s, q, i, True)
        return f

    S.mid.append(behind)

    def draw(f, fx, w, q, i, s):
        if not 0 <= s < L + 8:
            return
        x, foe = spot(q), v.at(min(q, c2))[CHEST]
        for n, t in enumerate(pulses):  # các cột cùng phóng vào giữa
            b = s - t
            if 0 <= b < 8:
                for k, o in enumerate(tops(s, x)):
                    if form["el"] == "lightning":
                        D.bolt(f, fx, w.p(*o), w.p(*foe), form["col"], 6 * (1 - b / 8) * w.z, i // 2 * 7 + k + n, .15, .5)
                    else:
                        e = o + (foe - o) * min(1, (b + 1) / 3)
                        for wd, cl in ((13, mid), (5, (255, 255, 255))):
                            line(f, w.p(*o), w.p(*e), cl, wd * (1 - b / 8) * w.z)
                        line(fx, np.array(w.p(*o)) / 2, np.array(w.p(*e)) / 2, _glow(form["col"], 1 - b / 8), 9 * w.z)
                _halo(fx, w, foe, 170, form["col"], .35 * (1 - b / 8))
        for k in range(PILLARS):
            if np.sin(around[k]) <= 0:
                pillar(f, fx, w, x, k, s, q)
        wall(f, fx, w, x, s, q, i, False)
        for k in range(18):  # ký tự sáng bay lên trong trận
            r = RR[(k * 43 + 7) % 6000]
            ph = (q * .022 * (.7 + r[2]) + r[0]) % 1
            g = np.sin(np.pi * ph) * float(np.clip(s / 12, 0, 1))
            o = np.array([x + (r[1] - .5) * 1.7 * RING, 10 + 330 * ph])
            for m in range(3):
                line(f, w.p(o[0] - 9, o[1] - 8 * m), w.p(o[0] + 9 * (1 if (k + m) % 3 else .1), o[1] - 8 * m), light, 3 * g * w.z)

    return draw


def build(S, move, a, v, form, c0, c1, c2):
    d = a.f(c0 + 1)
    return array(S, a, v, form, c0, c1, c2, d) if move == "array" else {"summon": summon, "drop": drop, "clone": clone}[move](a, v, form, c0, c1, c2, d)
