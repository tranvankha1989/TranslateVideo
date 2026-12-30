"""Thân người không còn nguyên: đứt đôi ở thắt lưng, thủng một lỗ, hay phân thân tan thành khói sáng. Diễn lúc nào thì xem deadly.py."""
from functools import lru_cache

import cv2
import numpy as np

from .draw import RR, W, Ht, bgr, circ, line
from .motion import CHEST, HEAD, HIP, LE, LH, NECK, RE, RH, mix_limb, ss
from .wounds import color

WAIST, HEART = .34, .32  # chỗ đứt cách hông, chỗ thủng cách cổ bao nhiêu phần thân
GONE = -900  # mốc trước số này: chuyện của cảnh trước, giờ chỉ còn nằm đó
UP = ((44, 26), (30, -6)), ((40, 30), (22, -8))  # hai tay (khuỷu, bàn tay) co lên trước ngực, để không thò sang phía bên kia vết chém


def _tuck(p, w, k, f):
    """Co hai tay lên trên thắt lưng."""
    for (e, h), (E, H) in zip(((LE, LH), (RE, RH)), UP):
        p[e], p[h] = mix_limb(p[NECK], p[e], p[h], p[NECK] + np.array([E[0] * f * .8, -E[1]]) * k, p[NECK] + np.array([H[0] * f * 1.4, H[1]]) * k, w)
    return p


def upper(c, q):
    """Nửa thân trên đang ở đâu: trượt theo đường chém, đổ ngửa ra rồi nằm yên."""
    t0, way = c.halve
    s, k = q - t0, c.k
    old = t0 < GONE
    p = c.at(0 if old else t0, False).copy()
    p = _tuck(p, 1. if old else float(ss(s / 5)), k, c.f(q))
    m = p[HIP] + (p[NECK] - p[HIP]) * WAIST
    drop = 60. if old else max(0., min(s, 60) - 6)  # lặng một thoáng rồi mới trượt
    lean = 1.62 * float(ss(drop / 24)) * way
    if old:
        up = p[NECK] - p[HIP]
        lean -= np.arctan2(up[0], up[1])
    r = np.array([[np.cos(lean), np.sin(lean)], [-np.sin(lean), np.cos(lean)]])
    to = np.array([(0 if old else m[0]) + way * (2.2 * min(max(s, 0), 6) * k + 128 * k * float(ss(drop / 26))), max(24 * k, m[1] - .42 * drop * drop)])
    if old:
        to[0] = c.x(0) + way * 141 * k
    return (p - m) @ r.T + to


def _line_of(v, p):
    """(điểm giữa vết chém, hướng lên phía đầu) trên màn hình."""
    a, b = np.array(v.p(*p[HIP])), np.array(v.p(*p[NECK]))
    u = (b - a) / max(1e-6, np.hypot(*(b - a)))
    slant = .22
    return a + (b - a) * WAIST, np.array([u[0] - slant * -u[1], u[1] + slant * -u[0]]) / np.hypot(1, slant)


def _side(shape, m, u):
    """Phần màn hình nằm về phía u của đường chém."""
    n, far = np.array([-u[1], u[0]]), 4000
    mask = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.round(np.array([m + n * far, m + n * far + u * far, m - n * far + u * far, m - n * far])).astype(np.int32)], 1)
    return mask


def _box(f, at, r):
    x0, x1 = max(0, int(at[0] - r)), min(f.shape[1], int(at[0] + r))
    y0, y1 = max(0, int(at[1] - r)), min(f.shape[0], int(at[1] + r))
    return None if x1 - x0 < 4 or y1 - y0 < 4 else (slice(y0, y1), slice(x0, x1))


def cut(f, v, c, p, q, draw, blood=True):
    """Vẽ người đã đứt đôi: draw(hình, dáng) vẽ cả người, mỗi nửa chỉ giữ lại phần của mình."""
    k, ink = c.k * v.z, color(c.look)
    low = _tuck(p.copy(), 1., c.k, c.f(q))
    for pose, top in ((low, False), (upper(c, q), True)):
        ov = f.copy()
        draw(ov, pose)
        m, u = _line_of(v, pose)
        u = u if top else -u
        b = _box(f, m + u * 100 * k, 260 * k)
        if b is None:
            continue
        o = np.array([b[1].start, b[0].start])
        keep = _side(f[b].shape, m - o, u) & (cv2.absdiff(f[b], ov[b]).max(2) > 2).astype(np.uint8)
        rim = keep & (1 - _side(f[b].shape, m - o + u * 6 * k, u))  # mép vết chém
        f[b] = np.where(keep[..., None] > 0, ov[b], f[b])
        if blood:
            f[b][rim > 0] = ink[1]
            inner = rim & (1 - _side(f[b].shape, m - o + u * 3 * k, u))
            f[b][inner > 0] = ink[0]


def heart(p):
    """Chỗ bị đâm thủng, trong thế giới."""
    return p[NECK] + (p[HIP] - p[NECK]) * HEART


def pierce_hole(f, fx, base, v, c, p, q):
    """Lỗ thủng nhìn xuyên ra cảnh phía sau: viền rực lên rồi nguội dần. base = hình trước khi vẽ người này."""
    t0, wide, hot = c.hole
    s, k = q - t0, c.k * v.z
    if s < 0:
        return
    o = np.array(v.p(*heart(p)))
    r = wide * k * (1. if t0 < GONE else min(1., .35 + s / 5))
    b = _box(f, o, r * 2.4 + 3)
    if b is None or r < 1:
        return
    Y, X = np.mgrid[b[0], b[1]].astype(np.float32)
    g = np.arctan2(Y - o[1], X - o[0])
    jag = 1 + .10 * np.sin(g * 5 + 1.3) + .07 * np.sin(g * 11 + c.beat * 9)  # mép rách, không tròn như khoan
    d = np.hypot(X - o[0], Y - o[1]) / jag
    hit = cv2.absdiff(f[b], base[b]).max(2) > 2  # chỉ khoét trong phần thân người
    heat = 0. if t0 < GONE else max(0., 1 - s / 46)
    dark, ember = np.array(color(c.look)[1], float) * .6, np.array(hot, float)
    ring = np.clip((r * 1.42 - d) / 1.5, 0, 1) * hit
    hole = np.clip((r - d) / 1.5, 0, 1) * hit
    tint = dark * (1 - heat) + (ember * .55 + 255 * .45 * heat) * heat
    out = f[b] * (1 - ring[..., None]) + tint * ring[..., None]
    f[b] = (out * (1 - hole[..., None]) + base[b] * hole[..., None]).astype(np.uint8)
    for n in range(9):  # vết nứt toả ra từ miệng lỗ
        x = RR[n * 29 + 11]
        g0 = n / 9 * 2 * np.pi + x[0] * .5
        a, long = o + np.array([np.cos(g0), np.sin(g0)]) * r * 1.2, r * (.5 + 1.1 * x[1]) * min(1., s / 6)
        b_ = a + np.array([np.cos(g0 + .5 * (x[2] - .5)), np.sin(g0 + .5 * (x[2] - .5))]) * long
        cx, cy = int(np.clip(b_[0], 0, W - 1)), int(np.clip(b_[1], 0, Ht - 1))
        if cv2.absdiff(f[cy:cy + 1, cx:cx + 1], base[cy:cy + 1, cx:cx + 1]).max() > 2:
            line(f, a, b_, tuple(float(u) for u in tint), max(1., 2.4 * k))
    if heat > 0:
        circ(fx, o / 2, r * 1.9 / 2 + 2, tuple(float(x) / 255 * .5 * heat for x in hot))


def splat(f, o, r, cols, seed, way=(0, 0), drip=0.):
    """Vết máu loang mép lởm chởm, kéo dài về phía way, có giọt chảy xuống."""
    way = np.array(way, float)
    for col, big in ((cols[1], 1.28), (cols[0], 1.)):
        pts = []
        for n in range(26):
            a, x = n / 26 * 2 * np.pi, RR[(n * 17 + seed * 31) % 6000]
            d = np.array([np.cos(a), np.sin(a)])
            pts.append(o + d * r * big * ((.55 + .3 * x[0]) if n % 2 else (.85 + .6 * x[1])) + way * r * max(0., d @ way) * (.4 + 1.5 * x[2]) * (n % 2 == 0))
        cv2.fillPoly(f, [np.round(np.array(pts) * 16).astype(np.int32)], col, cv2.LINE_AA, 4)
    for n, u in enumerate((-.4, .15, .5)):
        if drip > 0:
            q = o + np.array([u * r, r * .5])
            end = q + [0, r * drip * (1.1 + 1.5 * RR[seed * 7 + n][0])]
            line(f, q, end, cols[0], max(1., r * .2))
            circ(f, end, max(1., r * .16), cols[0])


def stabbed(f, v, c, p, q, by, blade):
    """Kiếm cắm qua người: khúc trước nằm đè lên ngực tới chỗ vào, khúc giữa khuất trong thân, mũi ló ra sau lưng có máu. Rút ra thì chỉ còn vết đâm nhỏ."""
    t0, out, _, blood = c.stab
    k, ink, s = c.k * v.z, color(c.look), q - t0
    if q < out + 9:
        a, b = by.sword(q)
        A, B = np.array(v.p(*a)), np.array(v.p(*b))
        d = (B - A) / max(1e-6, np.hypot(*(B - A)))
        o = A + d * float(np.clip((np.array(v.p(*heart(p))) - A) @ d, 0, np.hypot(*(B - A))))  # chỗ lưỡi kiếm vào người
        ov = f.copy()
        blade(ov)
        keep = _side(f.shape, o, -d)
        f[keep > 0] = ov[keep > 0]
        if blood:
            n = np.array([-d[1], d[0]])
            tip = float((B - o) @ d)
            for u0, u1, seed in ((-26 * k, 2 * k, 3), (tip - 58 * k, tip - 30 * k, 9))[:2 if tip > 60 * k else 1]:  # lưỡi dính máu ở chỗ vào và ở mũi
                pts = [o + d * u0] + [o + d * (u0 + (u1 - u0) * j / 6) + n * 4.2 * k * (.45 + .75 * RR[seed + j][0]) * (1 if j % 2 else .4) for j in range(1, 7)] + [o + d * (u0 + (u1 - u0) * j / 6) - n * 4.2 * k * (.35 + .65 * RR[seed + j][1]) for j in range(6, 0, -1)]
                cv2.fillPoly(f, [np.round(np.array(pts) * 16).astype(np.int32)], ink[0], cv2.LINE_AA, 4)
            grow = float(ss(s / 4))
            back = o + d * 36 * k
            for j in range(8 if tip > 60 * k else 0):  # tia máu bắn theo mũi kiếm ra sau lưng
                x = RR[j * 23 + 41]
                g = np.arctan2(d[1], d[0]) + (.35 + .75 * x[0]) * (1 if j % 2 else -1)
                e = np.array([np.cos(g), np.sin(g)])
                r = (10 + 24 * x[1]) * k * grow
                m = back + e * r * .45
                w = np.array([-e[1], e[0]]) * (1.6 + 2 * x[2]) * k
                cv2.fillPoly(f, [np.round(np.array([back, m + w, back + e * r, m - w]) * 16).astype(np.int32)], ink[0], cv2.LINE_AA, 4)
                circ(f, back + e * r * (1.2 + .3 * x[3]), (1.4 + 1.6 * x[4]) * k * grow, ink[0])
            splat(f, o if q < out else np.array(v.p(*heart(p))), 9.5 * k * grow, ink, 5, -d * .7, min(1., s / 16))
    elif blood:
        splat(f, np.array(v.p(*heart(p))), 9 * k, ink, 5, (0, 0), 1. if p[NECK, 1] > 90 * c.k else 0.)


def _ribbon(f, fx, pts, wide, al, core=True):
    """Dải khí uốn lượn: giữa dày, hai đầu nhọn, ngoài xanh nhạt trong trắng, toả sáng nhẹ."""
    pts = np.asarray(pts, float)
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-6
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    body = np.sin(np.pi * np.linspace(0, 1, len(pts)) ** .8)[:, None]
    x0, y0 = np.floor(pts.min(0) - wide - 2).astype(int)
    x1, y1 = np.ceil(pts.max(0) + wide + 2).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(f.shape[1], x1), min(f.shape[0], y1)
    if x1 - x0 < 3 or y1 - y0 < 3:
        return
    part, o = f[y0:y1, x0:x1], np.array([x0, y0])
    for col, w, k in ((bgr(150, 226, 244), 1., .62), (bgr(255, 255, 255), .5, .95))[:2 if core else 1]:
        ov = part.copy()
        edge = np.concatenate([pts + n * wide * w * body, (pts - n * wide * w * body)[::-1]]) - o
        cv2.fillPoly(ov, [np.round(edge * 16).astype(np.int32)], col, cv2.LINE_AA, 4)
        cv2.addWeighted(ov, k * al, part, 1 - k * al, 0, part)
    for a, b in zip(pts[::3], pts[3::3]):
        line(fx, a / 2, b / 2, (.20 * al, .17 * al, .08 * al), wide * 1.1)


def swirl(t0, t1, who, back):
    """Khí xoáy quanh người đang dồn lực. back: nửa vòng khuất sau lưng, vẽ trước người; còn lại vòng ra trước mặt."""
    def run(f, fx, v, q, i):
        if not t0 < q < t1:
            return f
        g = float(ss((q - t0) / 10) * (1 - ss((q - t1 + 6) / 6)))
        x, k = who.x(q), who.k
        for n in range(5):
            r = RR[n * 57 + 9]
            y = (16, 44, 92, 150, 214)[n] * k
            wide = (196, 172, 150, 158, 130)[n] * k * (.7 + .3 * g)
            a0, span = q * (.17 + .03 * r[2]) + n * 2.2, 2.3 + .7 * r[1]
            A = a0 + np.linspace(0, 1, 34) * span
            P = np.stack([x + wide * np.cos(A), y + wide * .24 * np.sin(A) + 26 * k * np.linspace(-.5, .5, 34)], 1)
            if n > 2 and not back:  # ngang ngực trở lên thì chỉ vòng sau lưng, không che mặt
                continue
            seen = np.sin(A) > 0 if back and n <= 2 else np.full(34, True) if back else np.sin(A) <= .12
            runs, start = [], None
            for j, on in enumerate([*seen, False]):
                if on and start is None:
                    start = j
                elif not on and start is not None:
                    runs.append((start, j))
                    start = None
            for j0, j1 in runs:
                if j1 - j0 > 6:
                    _ribbon(f, fx, [v.p(*o) for o in P[j0:j1]], (7.5 + 5 * r[0]) * k * v.z * g * (j1 - j0) / 34, .9)
        if back:
            for n in range(10):  # khí tạt ra sát mặt đất
                r = RR[n * 13 + int(q / 3) * 7 + 77]
                side = 1 if n % 2 else -1
                o = np.array([x + side * (96 + 34 * r[0]) * k, 4.])
                far = (46 + 74 * r[1]) * k * g
                up = far * (.18 + .5 * r[2])
                P = [o + [side * far * u, up * u ** 1.6] for u in np.linspace(0, 1, 9)]
                _ribbon(f, fx, [v.p(*e) for e in P], (3 + 4 * r[3]) * k * v.z, .75)
            return f
        for n in range(8):
            r = RR[n * 71 + 3]
            a = q * (.07 + .05 * r[2]) + n * .9
            o = np.array(v.p(x + (120 + 90 * r[0]) * k * np.cos(a), (24 + 210 * r[1]) * k + 22 * np.sin(a * 1.3) * k))
            t = a * 2.3 + n
            e = np.array([np.cos(t), np.sin(t)]) * (8 + 5 * r[3]) * v.z * g
            m = np.array([-e[1], e[0]]) * .45
            leaf = np.array([o - e, o - e * .3 + m, o + e * .5 + m * .7, o + e, o + e * .4 - m * .6, o - e * .4 - m * .8])
            cv2.fillPoly(f, [np.round(leaf * 16).astype(np.int32)], bgr(112, 158, 66), cv2.LINE_AA, 4)
            cv2.polylines(f, [np.round(leaf * 16).astype(np.int32)], True, bgr(46, 74, 30), max(1, int(1.3 * v.z)), cv2.LINE_AA, 4)
            line(f, o - e, o + e * .8, bgr(62, 98, 40), max(1, 1.2 * v.z))
        return f
    return run


def rays(t0, t1, spot):
    """Nét tốc độ kiểu truyện tranh từ mép khung lao vào chỗ ra đòn."""
    def run(f, fx, v, q, i):
        if not t0 <= q < t1:
            return f
        g = min(1., (t1 - q) / 8)
        o = np.array(v.p(*spot(q)))
        R, ov = np.hypot(W, Ht) * .62, f.copy()
        for n in range(40):
            r = RR[n * 19 + int(q / 2) * 41 + 5]
            a = (n + r[0]) / 40 * 2 * np.pi
            d = np.array([np.cos(a), np.sin(a)])
            m = np.array([-d[1], d[0]]) * (2 + 5 * r[1])
            # bắt đầu từ mép khung nhìn thấy, không phải từ xa tít
            edge = min((W - o[0] if d[0] > 0 else o[0]) / max(1e-3, abs(d[0])), (Ht - o[1] if d[1] > 0 else o[1]) / max(1e-3, abs(d[1])), R) + 20
            cv2.fillPoly(ov, [np.round(np.array([o + d * edge + m, o + d * max(150 * v.z, edge * (.62 + .25 * r[2])), o + d * edge - m]) * 16).astype(np.int32)], bgr(70, 58, 40), cv2.LINE_AA, 4)
        cv2.addWeighted(ov, .5 * g, f, 1 - .5 * g, 0, f)
        return f
    return run


def rush(t0, t1, who, d):
    """Vệt khí kéo dài phía sau người vừa lao tới."""
    def run(f, fx, v, q, i):
        if not t0 <= q < t1:
            return f
        g = float(min(1., (q - t0 + 2) / 4) * (1 - ss((q - t0 - 6) / max(1, t1 - t0 - 6))))
        x = who.x(q)
        for n in range(7):
            r = RR[n * 83 + 19]
            y, long = (26 + 210 * (n + r[0]) / 7) * who.k, (150 + 190 * r[1]) * who.k * g
            s0 = x - d * (34 + 50 * r[2]) * who.k
            P = [(s0 - d * long * u, y + 7 * np.sin(u * 3 + n) * who.k) for u in np.linspace(0, 1, 12)]
            _ribbon(f, fx, [v.p(*o) for o in P], (2.6 + 3.4 * r[3]) * who.k * v.z, .8 * g)
        return f
    return run


@lru_cache(maxsize=1)
def _grain():
    rnd = np.random.default_rng(7)
    out = np.zeros((Ht, W), np.float32)
    for n, w in ((24, .55), (60, .3), (170, .15)):
        out += w * cv2.resize(rnd.random((max(2, Ht * n // max(W, Ht)), n), np.float32), (W, Ht), interpolation=cv2.INTER_CUBIC)
    lo, hi = np.quantile(out, .02), np.quantile(out, .98)
    return np.clip((out - lo) / (hi - lo), 0, 1)


def dissolve(f, fx, base, v, c, p, q):
    """Phân thân tan: vỡ dần từ chỗ trúng đòn ra khắp người, mép cháy sáng rồi hoá thành khói."""
    t0, t1, col = c.fade
    u = float(np.clip((q - t0) / (t1 - t0), 0, 1))
    if u <= 0:
        return
    o = np.array(v.p(*heart(p)))
    b = _box(f, o, 330 * c.k * v.z)
    if b is None:
        return
    Y, X = np.mgrid[b[0], b[1]].astype(np.float32)
    near = np.clip(np.hypot(X - o[0], Y - o[1]) / (230 * c.k * v.z), 0, 1)
    when = .45 * _grain()[b] + .55 * near  # chỗ nào tan trước
    mine = cv2.absdiff(f[b], base[b]).max(2) > 2
    out, x = f[b].astype(np.float32), u * 1.12
    ghost = min(1., u * 2.2) * .55  # cả người trong dần
    out += (np.array(col, np.float32) * .5 + out * .5 - out) * (ghost * mine)[..., None]
    edge = np.clip(1 - np.abs(when - x) / .05, 0, 1) * mine
    out += (np.minimum(255, np.array(col, np.float32) * .5 + 140) - out) * edge[..., None]
    out = np.where(((when < x - .02) & mine)[..., None], base[b], out)
    f[b] = np.clip(out, 0, 255).astype(np.uint8)
    glow = cv2.resize(edge.astype(np.float32), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    y, w = b[0].start // 2, b[1].start // 2
    part = fx[y:y + glow.shape[0], w:w + glow.shape[1]]
    part += glow[:part.shape[0], :part.shape[1], None] * np.array(col, np.float32) / 255 * .8


def streak(t0, x0, x1, y, col=(255, 236, 206), winds=8):
    """Vệt lướt qua: một đường sáng thật mảnh kéo ngang đôi thủ, kèm các sợi gió, tắt dần từ đuôi."""
    def run(f, fx, v, q, i):
        s = q - t0
        if not -4 <= s < 18:
            return f
        head, tail = min(1., (s + 4) / 7), float(np.clip((s - 3) / 13, 0, 1)) ** 1.5
        for n in range(winds + 1):
            r = RR[n * 41 + 13]
            off = 0 if n == 0 else (r[0] - .5) * 190
            a, b = x0 + (x1 - x0) * min(1, tail + .2 * r[1] * (n > 0)), x0 + (x1 - x0) * head
            if (b - a) * (x1 - x0) <= 0:
                continue
            A, B = np.array(v.p(a, y + off)), np.array(v.p(b, y + off * .9))
            wide = (9 if n == 0 else 2.2 + 2 * r[2]) * v.z * (1 - max(0, s) / 18)
            mid, up = (A + B) / 2, np.array([0, 1.])
            cv2.fillPoly(f, [np.round(np.array([A, mid - up * wide, B, mid + up * wide]) * 16).astype(np.int32)], (255, 255, 255) if n == 0 else col, cv2.LINE_AA, 4)
            line(fx, A / 2, B / 2, (.55, .4, .2) if n == 0 else (.12, .09, .05), wide * 1.6)
        return f
    return run


def glint(t0, spot, size=1.):
    """Ánh thép loé lên một thoáng."""
    def run(f, fx, v, q, i):
        s = q - t0
        if 0 <= s < 9:
            g = np.sin(np.pi * (s + 1) / 10)
            o, L = np.array(v.p(*spot(q))), 74 * size * g * v.z
            for a, m in ((.35, 1.), (.35 + np.pi / 2, .55)):
                d = np.array([np.cos(a), np.sin(a)])
                n = np.array([-d[1], d[0]]) * 3.4 * g * v.z
                cv2.fillPoly(f, [np.round(np.array([o - d * L * m, o + n, o + d * L * m, o - n]) * 16).astype(np.int32)], (255, 255, 255), cv2.LINE_AA, 4)
            circ(fx, o / 2, 26 * g * v.z, (.7, .6, .4))
        return f
    return run
