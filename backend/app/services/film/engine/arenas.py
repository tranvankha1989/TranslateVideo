"""Đấu trường kiếm hiệp: giữa trận hai người vút lên ngọn trúc, mỏm đá trên biển mây, mặt nước hay nóc nhà mà đánh, rồi mới đáp xuống đất."""
from functools import lru_cache

import cv2
import numpy as np

from . import draw as D
from .backgrounds import base, is_dark, noise
from .draw import OX, OY, RR, W, Ht, bgr, line, poly
from .motion import HIP, LF, RF, ss

# nơi chốn -> chỗ giao đấu. Trong nhà, trong hang thì không bay đi đâu được
PLACES = {"bamboo": "tips", "forest": "crowns", "peak": "spires", "snow": "spires", "desert": "spires", "ruins": "spires", "storm": "spires", "red": "rocks", "abyss": "rocks",
          "river": "water", "harbor": "water", "sunset": "water", "dawn": "water", "night": "water", "village": "roof", "street": "roof", "camp": "crowns"}
PERCH = ("tips", "crowns", "spires", "rocks")  # chỉ có chỗ đặt chân, giữa là khoảng không: phải nhún người lao vào nhau
MIST = {"tips": (236, 240, 214), "crowns": (214, 230, 214), "spires": (240, 242, 248), "rocks": (150, 60, 66), "roof": (232, 214, 204), "water": (220, 236, 240)}
WIDE, TALLNESS = 2400, 700


def kind(place, art=None, floor=None):
    """floor: tranh của nơi này vẽ mặt đất hay mặt nước."""
    kd = PLACES.get(base(place))
    if art and "deep" in art:  # ngọn trúc, nóc nhà app tự vẽ không hợp nét với tranh; mặt nước thì phải có trong tranh
        return "water" if floor == "water" else kd if kd in ("spires", "rocks") else None
    return kd


def active(S, q):
    return next((a for a in S.arenas if a["t0"] <= q < a["t1"]), None)


# ── Phông xa ────────────────────────────────────────────────────────────────
_strips = {}


def _strip(kd, layer):
    """Dải cảnh xa nối vòng: màu và độ đục, vẽ một lần rồi nhớ."""
    if (kd, layer) in _strips:
        return _strips[kd, layer]
    g = np.random.default_rng(len(kd) * 10 + layer)
    c, a = np.zeros((TALLNESS, WIDE, 3), np.uint8), np.zeros((TALLNESS, WIDE), np.uint8)

    def put(pts, col):
        for off in (-WIDE, 0, WIDE):  # vẽ cả sang hai bên để nối vòng không thấy mép
            P = [np.int32((np.asarray(pts, float) + [off, 0]) * 16)]
            cv2.fillPoly(c, P, bgr(*col), 16, 4)
            cv2.fillPoly(a, P, 255, 16, 4)

    def ball(x, y, rx, ry, col):
        t = np.linspace(0, 2 * np.pi, 26)[:-1]
        put(np.stack([x + rx * np.cos(t), y + ry * np.sin(t)], 1), col)

    if kd in ("tips", "crowns"):
        cols = (((150, 176, 128), (178, 200, 146)), ((92, 128, 76), (126, 160, 92)))[layer] if kd == "tips" else (((128, 162, 142), (152, 184, 158)), ((66, 108, 78), (92, 138, 92)))[layer]
        n = 26 if layer == 0 else 17
        for i in range(n):
            x, y, r = (i + g.uniform(.1, .9)) * WIDE / n, g.uniform(60, 230), g.uniform(70, 120) * (1 + .5 * layer)
            if kd == "tips":  # ngọn trúc rủ như lông chim
                for k in range(26):
                    u = k / 25
                    p = np.array([x + r * 1.3 * u ** 1.7, y + 520 * (1 - u) - 60 * np.sin(np.pi * u)])
                    for s in (-1, 1):
                        ang = g.uniform(.5, 1.2) * s + .5
                        e = p + np.array([np.cos(ang), np.sin(ang)]) * r * g.uniform(.5, .95)
                        m, nn = (p + e) / 2, np.array([-(e - p)[1], (e - p)[0]]) * .1
                        put([p, m + nn, e, m - nn], cols[k % 3 == 0])
            else:
                for k in range(16):
                    ball(x + g.uniform(-1, 1) * r * 1.2, y + 90 + g.uniform(-.2, 1) * r, r * .6, r * .42, cols[k > 10])
        put([(0, 420), (WIDE, 420), (WIDE, TALLNESS), (0, TALLNESS)], cols[0])
    elif kd in ("spires", "rocks"):
        cols = (((158, 176, 206), (196, 208, 226)), ((104, 124, 152), (150, 166, 186)))[layer] if kd == "spires" else (((96, 40, 52), (128, 52, 58)), ((58, 26, 40), (94, 40, 50)))[layer]
        n = 9 if layer == 0 else 5
        for i in range(n):
            x, w, y = (i + g.uniform(.15, .85)) * WIDE / n, g.uniform(50, 100) * (1 + .6 * layer), g.uniform(20, 300)
            L = [(x - w * (.35 + .65 * u) + g.uniform(-12, 12), y + 680 * u) for u in np.linspace(0, 1, 9)]
            R = [(x + w * (.35 + .65 * u) + g.uniform(-12, 12), y + 680 * u) for u in np.linspace(0, 1, 9)]
            put(L + R[::-1], cols[0])
            put(L + [(lx + w * .5, ly) for lx, ly in L[::-1]], cols[1])
            if kd == "spires":
                for k in range(3):
                    ball(x + g.uniform(-.5, .5) * w, y + 4 - 10 * k, w * .5, 14, (120, 150, 132) if layer == 0 else (70, 104, 88))
    else:  # mái nhà lô nhô phía xa
        cols = (((150, 146, 160), (178, 172, 180)), ((92, 88, 104), (126, 118, 128)))[layer]
        n = 9 if layer == 0 else 6
        for i in range(n):
            x, w, y = (i + g.uniform(.2, .8)) * WIDE / n, g.uniform(120, 190) * (1 + .4 * layer), g.uniform(120, 330)
            put([(x - w * .7, y + 60), (x + w * .7, y + 60), (x + w * .7, TALLNESS), (x - w * .7, TALLNESS)], cols[1])
            put([(x - w * 1.15, y + 58), (x - w * .8, y + 48), (x - w * .5, y), (x + w * .5, y), (x + w * .8, y + 48), (x + w * 1.15, y + 58), (x + w, y + 84), (x - w, y + 84)], cols[0])
    grain = cv2.resize(noise(TALLNESS // 4, WIDE // 4, 40, 3, 7), (WIDE, TALLNESS))[..., None]
    c = np.clip(c * (.92 + .16 * grain), 0, 255).astype(np.uint8)
    _strips[kd, layer] = c, a
    return c, a


def _shade(S, col):
    """Màu theo giờ trong cảnh: đêm thì xanh tối, chiều thì ngả vàng đỏ."""
    r, g, b = col
    if is_dark(S.nen):
        return .30 * r + 6, .38 * g + 8, .54 * b + 14
    if str(S.nen).endswith("@dusk"):
        return min(255, r * .92 + 14), g * .72, b * .68
    return col


def _tint(S, img):
    lut = np.array([_shade(S, (k, k, k)) for k in range(256)], np.float32)[:, ::-1]
    return cv2.LUT(img, np.clip(lut, 0, 255).astype(np.uint8)[None])


def _mist(f, S, kd, y0, y1, amount):
    """Sương phủ dần từ y0 (trong) tới y1 (đục)."""
    y0, y1 = int(y0), int(y1)
    col = np.array(_shade(S, MIST[kd])[::-1], np.float32)
    a, b = max(0, y0), Ht
    if a >= b:
        return
    k = (np.clip((np.arange(a, b) - y0) / max(1, y1 - y0), 0, 1) ** 1.3 * amount)[:, None, None].astype(np.float32)
    f[a:b] = (f[a:b] * (1 - k) + col * k).astype(np.uint8)


def back(S, v, q, ar, nen):
    """Nền của đấu trường, thay cho mặt đất."""
    kd = ar["kind"]
    if kd == "water" and "deep" in S.art:  # tranh đã vẽ sẵn mặt nước
        return nen(S.nen, v, S.art)
    if kd == "water":
        A = {k: x for k, x in S.art.items() if k not in ("gnd", "fg", "b3")} if "b1" in S.art else S.art
        f = _far(S, v, nen, 0) if "b1" not in S.art else None
        if f is None:
            clear = {**A, "b3": _none(S.art["b2"]), "gnd": _none(S.art["gnd"])}
            f = nen(S.nen, v, clear)
        return _sea(S, f, v, q)
    f = _far(S, v, nen, 330)
    if "image" not in S.art and "deep" not in S.art:
        for layer, (p, y, z0) in enumerate(((.16, -330, 1.), (.42, -230, 1.25)) if kd == "roof" else ((.16, 60, 1.), (.42, 250, 1.25))):
            c, a = _strip(kd, layer)
            zl = z0 * (1 + (v.z - 1) * p ** .5)
            top = OY + (y - (160 - v.cy) * p) * 1. + v.dy * p
            X = (np.arange(W, dtype=np.float32) - OX) / zl + (v.cx * p + 700 * layer) + WIDE / 2
            Y = ((np.arange(Ht, dtype=np.float32) - top) / zl)
            mx, my = np.broadcast_to((X % WIDE).astype(np.float32)[None], (Ht, W)).copy(), np.broadcast_to(Y.astype(np.float32)[:, None], (Ht, W)).copy()
            I = cv2.remap(c, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            al = cv2.remap(a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            al[Y < 0] = 0
            f = D.over(f, _tint(S, I), al)
            _mist(f, S, kd, top + 60, top + (520 if layer == 0 else 400), .78 if layer == 0 else .86)
    if kd != "roof":
        _clouds(S, f, v, q, kd)
    if kd == "roof":
        return _roof(S, f, v)
    for n, (x, who) in enumerate(ar["spots"]):
        PAINT[kd](S, f, v, q, x, _load(who, x, q), n)
    return f


def _none(layer):
    c, a, o, p = layer
    return c, np.zeros(c.shape[:2], np.uint8), o, p


def _far(S, v, nen, down):
    """Bầu trời của chính cảnh này; cảnh dưới đất chìm hẳn xuống."""
    A = S.art
    if "deep" in A:
        return nen(S.nen, type(v)(v.cx, v.cy + down * .5, v.z, v.dx, v.dy), A)
    if "image" in A:
        f = nen(S.nen, type(v)(v.cx, v.cy + down * .5, v.z, v.dx, v.dy), A)
        return cv2.GaussianBlur(f, (0, 0), 5)
    c, _, (ox, oy), p = A["sky"]
    zl = 1 + (v.z - 1) * p ** .5
    M = np.float32([[zl, 0, OX - (ox + v.cx * p) * zl], [0, zl, OY + 210 - oy * zl]])
    return cv2.warpAffine(c, M, (W, Ht), borderMode=cv2.BORDER_REFLECT_101)


def _clouds(S, f, v, q, kd):
    """Biển mây hay sương trôi ngang phía dưới chân."""
    col = _shade(S, MIST[kd])
    lit = tuple(min(255, c * 1.08 + 8) for c in col)
    ov = np.zeros((Ht // 4, W // 4, 3), np.uint8)
    al = np.zeros((Ht // 4, W // 4), np.uint8)
    for n in range(34):
        r = RR[(n * 23 + 5) % 6000]
        p = .5 + .6 * r[0]
        x = ((r[1] * 3000 + q * (1.1 + 1.6 * r[2]) - v.cx * p) % 3000 - 1500) * v.z * .8 + OX
        y = OY + (v.cy + 190 + 520 * r[3] * p) * v.z ** .5
        w, h = (150 + 170 * r[4]) * v.z, (34 + 34 * r[5]) * v.z
        for m, cc in ((ov, bgr(*(lit if n % 2 else col))), (al, 215)):
            cv2.ellipse(m, (int(x / 4), int(y / 4)), (int(w / 4), int(h / 4)), 0, 0, 360, cc, -1, cv2.LINE_AA)
    al = cv2.GaussianBlur(al, (0, 0), 7)
    ov = cv2.GaussianBlur(ov, (0, 0), 7).astype(np.float32) / np.maximum(1, al[..., None] / 215.)
    f[:] = D.over(f, cv2.resize(np.clip(ov, 0, 255).astype(np.uint8), (W, Ht)), cv2.resize(al, (W, Ht)))


# ── Chỗ đặt chân ────────────────────────────────────────────────────────────
def _load(c, x, q):
    """Đang có người đứng trên đó nặng nhẹ ra sao (0..1), kèm nhịp nhún sau khi vừa chạm chân."""
    p = c.at(q, False)
    near = max(0., 1 - abs(p[HIP, 0] - x) / 130)
    return near * float(np.clip(1 - (min(p[LF, 1], p[RF, 1]) - 10) / 70, 0, 1))


def _leaf(f, a, d, long, wide, col):
    n = np.array([-d[1], d[0]])
    poly(f, [a, a + d * long * .4 + n * wide, a + d * long, a + d * long * .4 - n * wide], col)


def _tips(S, f, v, q, x, load, n):
    """Ngọn trúc: thân cong lên từ trong sương, đầu ngọn oằn xuống dưới chân người."""
    z = v.z
    dark, mid, lit = (bgr(*_shade(S, c)) for c in ((58, 88, 44), (112, 146, 66), (166, 194, 98)))
    s = 1 if n % 2 else -1
    sway = 5 * np.sin(q / 17 + n) + 7 * load * np.sin(q / 5)
    top = np.array([x, -4.])
    P = []
    for u in np.linspace(0, 1, 22):  # thân từ dưới lên
        P.append(np.array([x - s * 210 * (1 - u) ** 1.8 + sway * u, -900 * (1 - u) ** 1.0 - 14 * np.sin(np.pi * u)]))
    P[-1] = top
    for i, (a, b) in enumerate(zip(P, P[1:])):
        w = (15 - 9 * i / 21) * z
        line(f, v.p(*a), v.p(*b), dark, w + 5 * z)
        line(f, v.p(*a), v.p(*b), mid, w)
        if i % 4 == 0:
            d = D.U(np.array(v.p(*b)) - np.array(v.p(*a)))
            nn = np.array([-d[1], d[0]]) * w * .75
            line(f, np.array(v.p(*a)) - nn, np.array(v.p(*a)) + nn, dark, 4 * z)
    ends = [np.array([x + s * (30 + 26 * k), -8 - (6 + 26 * load) * (k + 1) ** 1.25 + sway * .5]) for k in range(6)]  # phần ngọn chìa ra, có người đứng thì trĩu
    prev = top
    for k, e in enumerate(ends):
        line(f, v.p(*prev), v.p(*e), dark, (7 - .8 * k) * z)
        prev = e
    for i, a in enumerate(P[8:] + ends):
        for m in range(4):
            r = RR[(i * 7 + m * 31 + n * 97) % 6000]
            ang = -.35 - 1.5 * r[0] if m % 2 else np.pi + .35 + 1.5 * r[0]
            ang += .10 * np.sin(q / 13 + i + m)
            _leaf(f, np.array(v.p(*a)), np.array([np.cos(ang), -np.sin(ang)]), (52 + 46 * r[1]) * z, 6.5 * z, (dark, mid, lit)[int(r[2] * 3)])


def _crowns(S, f, v, q, x, load, n):
    """Ngọn cổ thụ: một cành ngang chắc chắn giữa tán lá."""
    z, dip = v.z, 7 * load * (1 + .4 * np.sin(q / 5))
    bark, dark, mid, lit = (bgr(*_shade(S, c)) for c in ((74, 58, 48), (44, 78, 54), (70, 116, 70), (118, 160, 88)))
    s = 1 if n % 2 else -1
    for a, b, w in (((x - s * 150, -520), (x - s * 90, -120), 40), ((x - s * 90, -120), (x + s * 20, -16 - dip), 26), ((x + s * 20, -16 - dip), (x + s * 120, -10 - 2 * dip), 15)):
        line(f, v.p(*a), v.p(*b), bark, w * z)
    for k in range(26):
        r = RR[(k * 11 + n * 53) % 6000]
        c = v.p(x - s * 40 + (r[0] - .5) * 420, -90 - 420 * r[1] - dip * .5)
        cv2.ellipse(f, (int(c[0]), int(c[1])), (int((70 + 50 * r[2]) * z), int((42 + 26 * r[2]) * z)), 0, 0, 360, (dark, dark, mid)[k % 3], -1, cv2.LINE_AA)
    P = [(x + u * 96, -10 - dip - 26 * u * u) for u in np.linspace(-1, 1, 9)]  # cành cong đỡ chân người, hai đầu chìm trong lá
    for a, b in zip(P, P[1:]):
        line(f, v.p(*a), v.p(*b), bark, 17 * z)
    for k in range(34):
        r = RR[(k * 17 + n * 71 + 9) % 6000]
        c = v.p(x + (r[0] - .5) * 380, -34 - 120 * r[1] - dip + 2 * np.sin(q / 14 + k))
        cv2.ellipse(f, (int(c[0]), int(c[1])), (int((26 + 26 * r[2]) * z), int((13 + 12 * r[2]) * z)), int(40 * (r[3] - .5)), 0, 360, (dark, mid, lit)[int(r[4] * 3)], -1, cv2.LINE_AA)


def _jag(a, b, seed, n=26, amp=9.):
    """Đường nứt gãy khúc từ a tới b."""
    rng = np.random.default_rng(seed)
    u = np.sort(np.r_[0, rng.uniform(.02, .98, n), 1])[:, None]
    P = np.array(a, float) * (1 - u) + np.array(b, float) * u
    P[1:-1, 0] += rng.uniform(-amp, amp, n)
    return P


@lru_cache(maxsize=12)
def _stone(wide, deep, cols, seed, foot, green):
    """Cột đá vẽ một lần theo lối truyện tranh: từng mặt đá sáng tối, viền mực, vết nứt, nét gạch bóng, rêu cỏ trên đỉnh."""
    K = 2.4  # mỗi đơn vị phim bao nhiêu điểm ảnh
    half = wide * 1.75 + 40
    rng = np.random.default_rng(seed)
    c = np.zeros((int((deep + 50) * K), int(2 * half * K), 3), np.uint8)
    a = np.zeros(c.shape[:2], np.uint8)
    to = lambda P: np.int32((np.asarray(P, float) + (half, 40)) * K)  # y đi xuống từ mặt đỉnh
    dark, mid, lit = (np.array(k[::-1], float) for k in cols)
    ink = tuple(int(k) for k in dark * .28)
    grow = (lambda u: .82 + .72 * u) if foot else (lambda u: 1.05 * (1 - u) ** .8 + .08)
    U = np.linspace(0, 1, 15)
    side = [np.array([(d * (wide * grow(u) + (rng.uniform(-6, 14) if 0 < n else 0)), 4 + deep * u) for n, u in enumerate(U)]) for d in (-1, 1)]
    whole = to(np.r_[side[0], side[1][::-1]])
    cv2.fillPoly(a, [whole], 255, cv2.LINE_AA)
    cut = [side[0]]
    for m, w in enumerate((.17, .40, .60, .82)):
        P = _jag((0, 4), (0, 4 + deep), seed * 7 + m, 22, 7)
        x0, x1 = (np.interp(P[:, 1], e[:, 1], e[:, 0]) for e in side)
        P[:, 0] += x0 + (x1 - x0) * w
        cut.append(P)
    cut.append(side[1])
    tone = (lit * .86 + mid * .14, lit, mid, dark * .55 + mid * .45, dark * .86)
    for m, t in enumerate(tone):
        cv2.fillPoly(c, [to(np.r_[cut[m], cut[m + 1][::-1]])], tuple(int(k) for k in t), cv2.LINE_AA)
    for k in range(int(deep / 34)):  # mảng đá sứt: một miếng sáng, bóng đổ ngay dưới
        m = int(rng.integers(0, 5))
        y = rng.uniform(30, deep)
        x0, x1 = (np.interp(y, cut[m + e][:, 1], cut[m + e][:, 0]) for e in (0, 1))
        h = rng.uniform(12, 34)
        bit = [(x0, y), (x0 * .4 + x1 * .6, y + rng.uniform(-7, 7)), (x1, y + rng.uniform(-9, 9)), (x1, y + h * .5), (x0 * .5 + x1 * .5, y + h), (x0, y + h * .6)]
        cv2.fillPoly(c, [to(bit)], tuple(int(k) for k in tone[m] * rng.choice((.80, .88, 1.08)).clip(0, 1.1)), cv2.LINE_AA)
        cv2.polylines(c, [to(bit[:3])], False, ink, int(1.6 * K), cv2.LINE_AA)
    for m in range(1, 5):
        cv2.polylines(c, [to(cut[m])], False, ink, int((2.6, 1.7, 2.2, 1.7)[m - 1] * K), cv2.LINE_AA)
    for k in range(int(deep / 26)):  # nét gạch bóng ở các mặt khuất
        m = int(rng.choice((2, 3, 4, 4)))
        y = rng.uniform(20, deep)
        x1 = np.interp(y, cut[m + 1][:, 1], cut[m + 1][:, 0])
        for n in range(int(rng.integers(3, 7))):
            q = y + n * 6.5
            cv2.line(c, *(tuple(int(e) for e in to(p)) for p in ((x1 - 2, q), (x1 - rng.uniform(12, 24), q + 9))), ink, max(1, int(.9 * K)), cv2.LINE_AA)
    c = np.where((a > 0)[..., None], c, 0).astype(np.uint8)
    cv2.polylines(c, [whole], True, ink, int(3.4 * K), cv2.LINE_AA)
    cv2.polylines(a, [whole], True, 255, int(3.4 * K), cv2.LINE_AA)
    g = wide * grow(0)
    top = [(-g - 10, 4), (-g * .6, -3), (g * .55, -3), (g + 10, 5), (g * .7, 17), (g * .1, 21), (-g * .55, 18)]
    flat = np.array((92, 148, 112)[::1], float) if green else lit * 1.08
    if green:  # cỏ rủ xuống mép đá
        xs = np.linspace(g + 10, -g - 10, 30)
        top = top[:4] + [(x, 12 + (rng.uniform(12, 34) if n % 2 else 0)) for n, x in enumerate(xs)]
    for im, col in ((c, tuple(int(min(255, k)) for k in flat)), (a, 255)):
        cv2.fillPoly(im, [to(top)], col, cv2.LINE_AA)
        cv2.polylines(im, [to(top)], True, ink if im is c else 255, int(2.6 * K), cv2.LINE_AA)
    return c, a, half, K


def _pillar(S, f, v, x, n, wide, deep, cols, seed, foot=True, green=False):
    c, a, half, K = _stone(wide, deep, cols, seed, foot, green)
    z = v.z / K
    x0, y0 = v.p(x - half, 40)
    M = np.float32([[z, 0, x0], [0, z, y0]])
    lo, hi = max(0, int(x0)), min(W, int(np.ceil(x0 + c.shape[1] * z)))
    up, dn = max(0, int(y0)), min(Ht, int(np.ceil(y0 + c.shape[0] * z)))
    if hi <= lo or dn <= up:
        return
    M[:, 2] -= (lo, up)
    how = cv2.INTER_AREA if z < .6 else cv2.INTER_LINEAR
    I = _tint(S, cv2.warpAffine(c, M, (hi - lo, dn - up), flags=how))
    A = cv2.warpAffine(a, M, (hi - lo, dn - up), flags=how)[..., None].astype(np.float32) / 255
    part = f[up:dn, lo:hi]
    part[:] = (part * (1 - A) + I * A).astype(np.uint8)


def _spires(S, f, v, q, x, load, n):
    snow = base(S.nen) == "snow"
    cols = ((92, 104, 132), (140, 154, 178), (238, 244, 250)) if snow else ((128, 78, 62), (184, 118, 86), (226, 168, 120)) if base(S.nen) == "desert" else ((70, 76, 92), (112, 120, 134), (166, 172, 176))
    _pillar(S, f, v, x, n, 86, 1100, cols, 40 + n * 61, green=not snow and base(S.nen) != "desert")
    if not snow and base(S.nen) != "desert":  # khóm cỏ và cây thông nhỏ bám vách
        s = 1 if n % 2 else -1
        dark, mid = (bgr(*_shade(S, c)) for c in ((44, 70, 58), (74, 108, 80)))
        a = np.array([x + s * 78, -70.])
        line(f, v.p(*a), v.p(*(a + [s * 70, 26])), bgr(*_shade(S, (70, 54, 48))), 9 * v.z)
        for k in range(5):
            c = v.p(*(a + [s * (28 + 17 * k), 14 + 9 * (k % 3) + 1.5 * np.sin(q / 15 + k)]))
            cv2.ellipse(f, (int(c[0]), int(c[1])), (int(32 * v.z), int(11 * v.z)), 0, 0, 360, (dark, mid)[k % 2], -1, cv2.LINE_AA)


def _rocks(S, f, v, q, x, load, n):
    """Tảng đá lơ lửng trên ma khí."""
    _pillar(S, f, v, x, n, 104, 230, ((52, 28, 38), (92, 50, 58), (150, 84, 80)), 90 + n * 47, False)
    for k in range(4):
        r = RR[(k * 29 + n * 13) % 6000]
        c = v.p(x + (r[0] - .5) * 330, -190 - 150 * r[1] + 8 * np.sin(q / 17 + k * 2))
        s = (10 + 16 * r[2]) * v.z
        poly(f, [np.array(c) + s * np.array(o) for o in ((-1, -.3), (-.2, -.8), (.9, -.4), (.7, .5), (-.3, .8))], bgr(*_shade(S, (74, 40, 48))))


PAINT = {"tips": _tips, "crowns": _crowns, "spires": _spires, "rocks": _rocks}


def _roof(S, f, v):
    """Nóc nhà: hai người đứng trên sống mái, ngói đổ dốc về phía người xem."""
    z = v.z
    tile, dark, lit, ridge = (bgr(*_shade(S, c)) for c in ((92, 100, 116), (58, 62, 78), (134, 142, 156), (72, 74, 88)))
    y0 = v.p(0, -6)[1]
    if y0 >= Ht:
        return f
    f[int(max(0, y0)):] = tile
    half = W / 2 / z + 60
    for n in range(int((v.cx - half) // 46), int((v.cx + half) // 46) + 2):  # hàng ngói âm dương xoè dần về phía trước
        a, b = np.array(v.p(n * 46, -6)), np.array(v.p(v.cx + (n * 46 - v.cx) * 1.7, -760))
        line(f, a, b, dark, 15 * z)
        line(f, a + [5 * z, 0], b + [9 * z, 0], lit, 5 * z)
    for k in range(1, 13):
        y = v.p(0, -6 - 26 * k * (1 + .11 * k))[1]
        if y < Ht:  # mép từng hàng ngói cong như vảy cá
            wide = 46 * (1 + .7 * (y - y0) / (754 * z))
            for n in range(int((v.cx - half) // 46), int((v.cx + half) // 46) + 2):
                x = OX + (n * 46 + 23 - v.cx) * z * wide / 46 + v.dx
                cv2.ellipse(f, (int(x), int(y)), (int(wide * .42 * z), int(9 * z * wide / 46)), 0, 0, 180, dark, max(1, int(4 * z)), cv2.LINE_AA)
    line(f, (0, y0 + 8 * z), (W, y0 + 8 * z), ridge, 30 * z)
    line(f, (0, y0 - 2 * z), (W, y0 - 2 * z), lit, 7 * z)
    for n in range(int((v.cx - half) // 118), int((v.cx + half) // 118) + 2):
        line(f, v.p(n * 118, -4), v.p(n * 118, -24), dark, 4 * z)
    _mist(f, S, "roof", y0 + 260 * z, y0 + 1000 * z, .5)
    return f


# ── Mặt nước ────────────────────────────────────────────────────────────────
def _tone(S):
    deep, shallow = ((26, 74, 98), (92, 150, 166))
    if base(S.nen) in ("sunset", "dawn"):
        deep, shallow = (62, 62, 96), (196, 132, 110)
    return np.array(_shade(S, deep)[::-1], np.float32), np.array(_shade(S, shallow)[::-1], np.float32)


def _sea(S, f, v, q):
    y0 = int(v.p(0, 46)[1])
    a = max(0, y0)
    if a >= Ht:
        return f
    deep, pale = _tone(S)
    k = (np.clip((np.arange(a, Ht) - y0) / (Ht * .42), 0, 1) ** .7)[:, None, None]
    f[a:] = np.clip(pale * (1 - k) + deep * k, 0, 255).astype(np.uint8)
    return f


def mirror(S, f, v, q):
    """Bóng người và trời in xuống nước, lay động theo sóng; vẽ sau khi mọi người đã lên hình."""
    line0 = int(v.p(0, -6)[1])
    a = max(1, line0)
    if a >= Ht - 2:
        return
    h = Ht - a
    Y = np.arange(h, dtype=np.float32)
    src = np.clip(line0 - Y * .92 - 2, 0, Ht - 1)
    amp = 1.5 + Y * .028
    X = np.arange(W, dtype=np.float32)
    mx = X[None] + (amp * np.sin(Y / (5 + Y * .012) + q * .22))[:, None] + (amp * .6 * np.sin(Y / 13 - q * .13))[:, None]
    img = cv2.remap(f, mx.astype(np.float32), np.broadcast_to(src[:, None], (h, W)).copy(), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    k = (.62 - .34 * np.clip(Y / (Ht * .4), 0, 1))[:, None, None]
    f[a:] = np.clip(f[a:] * (1 - k) + img * k, 0, 255).astype(np.uint8)
    foam = bgr(*_shade(S, (226, 244, 248)))
    for n in range(46):  # vệt sóng ngang
        r = RR[(n * 31 + 7) % 6000]
        y = line0 + h * r[0] ** 1.6
        u = (r[1] + q * .0016 * (1 + r[2])) % 1
        x = ((r[3] * 2600 - v.cx * .9 * v.z) % 2600) - 700
        w = (30 + 120 * r[4]) * np.sin(np.pi * u) * (.5 + (y - line0) / h)
        line(f, (x - w, y), (x + w, y), foam, 1 + 2.4 * (y - line0) / h)


def _low(c, q):
    p = c.at(q, False)
    return min(p[LF, 1], p[RF, 1])


def ripples(S, f, v, q, ar):
    """Chân chạm nước tới đâu gợn sóng tới đó; lướt nhanh thì nước toé lên hai bên."""
    painted = "deep" in S.art
    z, foam = v.z, bgr(212, 232, 242) if painted else bgr(*_shade(S, (232, 246, 250)))
    clear = f.copy() if painted else None  # trên tranh vẽ sẵn thì bọt nước hơi trong, khỏi thành chấm đặc
    for m, c in enumerate(ar["who"]):
        for n in range(9):
            t = (np.floor(q / 5) - n) * 5
            if t < ar["t0"] or _low(c, t) > 34:
                continue
            p, u = c.at(t, False), (q - t) / 45
            j = LF if int(t / 5) % 2 else RF
            o = v.p(p[j, 0], 2)
            cv2.ellipse(f, (int(o[0]), int(o[1])), (int((14 + 120 * u) * z), int((3 + 21 * u) * z)), 0, 0, 360, foam, max(1, int(4.2 * (1 - u) * z)), cv2.LINE_AA)
        for n in range(16):  # bụi nước sau gót lúc lướt đi
            t = (np.floor(q / 1.5) - n) * 1.5
            fast = c.x(t + 1) - c.x(t - 1)
            if t < ar["t0"] or abs(fast) < 14 or _low(c, t) > 40:
                continue
            s = q - t
            for k in range(3):
                r = RR[(int(t * 7) + k * 41 + m * 11) % 6000]
                y = (4 + 9 * r[1]) * s - .62 * s * s
                if y > 0:
                    D.circ(f, v.p(c.x(t) - np.sign(fast) * (10 + (3 + 5 * r[0]) * s), y), (2 + 4.5 * r[2]) * z, foam)
    for t, x, big in ar["splash"]:
        s = q - t
        if not 0 <= s < 30:
            continue
        for k in range(int(70 * big)):
            r = RR[(k * 13 + int(t)) % 6000]
            y = (7 + 17 * r[1] * big) * s - .72 * s * s
            if y > 0:
                D.circ(f, v.p(x + (r[0] - .5) * (30 + 13 * s * big), y), (2.5 + 7 * r[2] * (1 - s / 34)) * z, foam)
        u = s / 30
        o = v.p(x, 0)
        cv2.ellipse(f, (int(o[0]), int(o[1])), (int((40 + 330 * u) * z * big), int((8 + 56 * u) * z * big)), 0, 0, 360, foam, max(1, int(9 * (1 - u) * z)), cv2.LINE_AA)
    if painted:
        f[:] = cv2.addWeighted(f, .55, clear, .45, 0)


def leaves(S, f, v, q, ar):
    """Đạp lên ngọn trúc, ngọn cây thì lá rụng; đạp mỏm đá thì sỏi rơi."""
    kd = ar["kind"]
    if kd not in PERCH:
        return
    col = [bgr(*_shade(S, c)) for c in ({"tips": ((166, 194, 98), (112, 146, 66)), "crowns": ((118, 160, 88), (190, 150, 70))}.get(kd) or ((150, 150, 150), (96, 98, 108)))]
    for t, x, big in ar["splash"]:
        s = q - t
        if not 0 <= s < 60:
            continue
        for k in range(int(18 * big)):
            r = RR[(k * 17 + int(t) * 3) % 6000]
            if kd in ("tips", "crowns"):
                p = np.array(v.p(x + (r[0] - .5) * 210 + 26 * np.sin(s / 7 + k), -20 + 60 * r[1] - (2.2 + 2.4 * r[2]) * s))
                a = s / 6 + k
                _leaf(f, p, np.array([np.cos(a), np.sin(a) * .6]), 26 * v.z, 4.5 * v.z, col[k % 2])
            else:
                y = 3 * r[1] * s - .55 * s * s
                D.circ(f, v.p(x + (r[0] - .5) * (150 + 3 * s), y - 6), (2 + 6 * r[2]) * v.z, col[k % 2])


def front(S, f, v, q, ar):
    if ar["kind"] == "water":
        mirror(S, f, v, q)
        ripples(S, f, v, q, ar)
    leaves(S, f, v, q, ar)
    if ar["kind"] in ("spires", "rocks", "tips", "crowns"):  # vài dải mây lướt qua trước ống kính
        col = np.array(_shade(S, MIST[ar["kind"]])[::-1], np.float32)
        m = np.zeros((Ht // 8, W // 8), np.float32)
        for n in range(7):
            r = RR[(n * 37 + 11) % 6000]
            x = ((r[0] * 2600 + q * (5 + 5 * r[1]) - v.cx * 1.3) % 2600 - 700) / 8
            y = (OY + (330 + 420 * r[2]) * v.z ** .5) / 8
            cv2.ellipse(m, (int(x), int(y)), (int((220 + 160 * r[3]) / 8), int((46 + 30 * r[4]) / 8)), 0, 0, 360, .55, -1, cv2.LINE_AA)
        m = cv2.resize(cv2.GaussianBlur(m, (0, 0), 5), (W, Ht))[..., None]
        a = int(OY)
        f[a:] = (f[a:] * (1 - m[a:]) + col * m[a:]).astype(np.uint8)
