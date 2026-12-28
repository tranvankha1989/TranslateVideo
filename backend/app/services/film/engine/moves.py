"""Các cách tung chiêu. Mỗi kỹ năng có một cách ra đòn riêng, màu và chất liệu lấy theo hệ của nó.

Mốc thời gian chung: c0 bắt đầu tụ lực, c1 ra chiêu, c2 trúng đích.
"""
import cv2
import numpy as np

from . import draw as D
from . import conjure, vfx
from .draw import RR, U, bgr, circ, line, poly
from .elements import _chip, _glow, _icon, _ribbon, _swirl, tones
from .motion import CHEST, LH, NECK, RH
from .stage import quang


def _ease(t):
    t = float(np.clip(t, 0, 1))
    return t * t * (3 - 2 * t)


SKIN = {"fire": "fire", "lightning": "fire", "water": "water", "wind": "wind", "earth": "smoke"}  # chất liệu của khối năng lượng


def _skin(form):
    return "wind" if form["chip"] == "crystal" else SKIN[form["el"]]


def _orb(f, fx, w, o, r, q, i, form, seed=0):
    """Một quả cầu sức mạnh theo hệ, tâm o và bán kính r ở toạ độ cảnh: khối năng lượng cuộn quanh lõi sáng."""
    el, col, z = form["el"], form["col"], w.z
    if r < 3:
        return
    o = np.array(o, float)
    c = np.array(w.p(*o))
    quang(fx, c / 2, r * 2.1 * z, _glow(col, .55))
    F = vfx.Field.around([(c[0], c[1], r * 1.9 * z)])
    if not F.ok:
        return
    beat = 1 + .05 * np.sin(q * 1.3 + seed)
    F.blob(*c, r * 1.12 * beat * z, 1.25)
    for k in range(5):  # các búi năng lượng chạy vòng quanh
        t = q * (.30 + .05 * k) + k * 1.26 + seed
        F.blob(c[0] + np.cos(t) * r * .8 * z, c[1] - np.sin(t) * r * .8 * z, r * .55 * z, .8)
    rise = 6 if el == "fire" else 1.5
    F.lick(q, z, (0, -rise * z), max(.4, r / 95), .8 if el != "water" else .5, c, q * .06 if el != "fire" else 0)
    F.paint(f, fx, col, "fire" if el == "earth" else _skin(form), 1, .7)
    if el == "earth":
        for k in range(6):
            t = q * .16 + k * 1.05
            _chip(f, c + np.array([np.cos(t), -np.sin(t) * .8]) * r * .85 * z, r * .30 * z, form, seed + k, q * .16 + k)
    else:
        circ(fx, c / 2, r * .30 * z * beat, (.75, .75, .75))
    if el == "lightning":
        for k in range(5):
            t = RR[((i // 2) * 7 + k * 31 + seed) % 6000][0] * 6.28
            e = np.array([np.cos(t), np.sin(t)])
            D.bolt(f, fx, w.p(*(o + e * r * .4)), w.p(*(o + e * r * 1.8)), col, 2.4 * z, (i // 2) * 5 + k + seed, .25, .3)
    elif el in ("wind", "water"):
        for n in range(3):
            t = np.linspace(0, 2.4, 9) + q * .5 + n * 2.1
            _ribbon(f, fx, [w.p(o[0] + r * 1.25 * np.cos(u), o[1] + r * 1.25 * np.sin(u)) for u in t], col, r * .05 * z)


def _seal(f, fx, w, o, r, g, q, form, flat=1.):
    """Pháp trận xoay hiện ra lúc tụ lực; biểu tượng riêng của kỹ năng nằm ở giữa. flat < 1 = nằm trên mặt đất."""
    if g < .05:
        return
    ov, col, z = f.copy(), form["col"], w.z
    light, R = tones(col)[2], r * (.6 + .4 * g)
    put = lambda k, t: w.p(o[0] + R * k * np.cos(t), o[1] + R * k * np.sin(t) * flat)
    ring = lambda k, a=0., n=49, step=1: np.round(np.array([put(k, a + t) for t in np.linspace(0, 6.2832 * step, n)]) * 16).astype(np.int32)
    for k, wide in ((1, 4), (.90, 1.6), (.62, 2.4)):
        cv2.polylines(ov, [ring(k)], False, light, max(1, int(wide * z)), cv2.LINE_AA, 4)
        cv2.polylines(fx, [ring(k) // 2], False, _glow(col, .55 * g), max(1, int(wide * 1.6 * z)), cv2.LINE_AA, 4)
    for turn, way in ((0, 1), (np.pi / 3, 1)):  # hai tam giác lồng nhau xoay ngược chiều vòng chữ
        cv2.polylines(ov, [ring(.90, -q * .03 + turn, 4)], False, light, max(1, int(2 * z)), cv2.LINE_AA, 4)
    for k in range(18):
        t = q * .045 + k * 6.2832 / 18
        line(ov, put(.92, t), put(.985 if k % 3 else 1.08, t), light, (2 if k % 3 else 4) * z)
    cv2.addWeighted(ov, .85 * g, f, 1 - .85 * g, 0, f)
    if form["icon"] and flat == 1:
        _icon(f, w.p(*o), R * .46 * z * g, form["icon"])


def _shards(f, w, x, y, s, n, form, size=16, power=20, life=26, seed=0):
    """Mảnh vỡ văng ra từ một điểm rồi rơi xuống."""
    if not 0 <= s < life:
        return
    deep, mid, light = tones(form["col"])
    for k in range(n):
        r = RR[(k * 29 + seed * 71 + 5) % 6000]
        o = w.p(x + (r[0] - .5) * power * 1.6 * s, max(4, y + (r[1] * power - .3 * power) * s - .55 * s * s))
        g = size * (.5 + .8 * r[2]) * (1 - s / life) ** .5 * w.z
        if form["el"] == "earth" or form["extra"]:
            _chip(f, np.array(o), g, form, k + seed, s * .3 + k)
        else:
            circ(f, o, g * .55, mid if k % 3 else light)


def _burst(f, fx, w, x, y, q, t0, form, big=1.):
    """Nổ tung lúc trúng đích: mỗi hệ một chất liệu, tàn dư còn vương lại."""
    s, col, el = q - t0, form["col"], form["el"]
    if not 0 <= s < 60:
        return f
    grey = tuple(.30 * c + 58 for c in col) if el != "fire" else (74, 68, 70)
    f = vfx.burst(f, fx, w, q, x, y, t0, col, big, "fire" if el in ("fire", "lightning", "earth") else _skin(form), grey)
    if el == "lightning" and s < 26:  # điện còn chạy trên mặt đất
        for k in range(5):
            r = RR[((int(q * 30) // 60) * 17 + k * 23) % 6000]
            e = (r[0] - .5) * 620 * big
            D.bolt(f, fx, w.p(x + e * .15, 10 + 60 * r[1]), w.p(x + e, 4 + 90 * r[2] * (k % 2)), col, 4.5 * (1 - s / 26) * w.z, int(q) // 2 * 5 + k, .22, .5)
    elif el == "water" and s < 34:  # nước toé lên rồi rơi
        for k in range(46):
            r = RR[(k * 61 + 3) % 6000]
            vx, vy = (r[0] - .5) * 40 * big, (12 + 24 * r[1]) * big
            at = lambda t: w.p(x + vx * t, max(3, y * .4 + vy * t - .75 * t * t))
            line(f, at(max(0, s - 1.6)), at(s), tones(col)[2] if k % 3 else (255, 255, 255), (2 + 6 * r[2]) * (1 - s / 34) * w.z)
    _shards(f, w, x, y, s, int((22 if el == "earth" or form["extra"] else 0) * big), form, 22 * big, 26, 34)
    return f


def _guard(f, fx, w, v, d, q, s, form):
    """Tấm chắn sáng khi đích đỡ được."""
    if not -14 <= s < 20:
        return
    g = min(1, (s + 14) / 6) * min(1, (20 - s) / 8)
    x = v.x(q) - d * 74
    pts = [w.p(x - d * 34 * np.cos(t), 165 + 190 * np.sin(t)) for t in np.linspace(-1.25, 1.25, 13)]
    _ribbon(f, fx, pts, bgr(190, 225, 255), 15 * g * w.z)
    if 0 <= s < 12:
        D.star(f, fx, w, x, 170, 130 * (1 - s / 12) + 10, bgr(190, 225, 255), .4)


def _spike(f, w, x, h, half, lean, form):
    deep, mid, light = tones(tuple(k * .85 for k in form["col"]))
    tip = w.p(x + lean, h)
    poly(f, [w.p(x - half, -8), tip, w.p(x + half, -8)], mid)
    poly(f, [w.p(x + half * .1, -8), tip, w.p(x + half, -8)], deep)
    line(f, w.p(x - half, -8), tip, light, 3 * w.z)


def _spear(f, fx, w, o, d, size, form):
    """Mũi thương ánh sáng bay theo hướng d."""
    deep, mid, light = tones(form["col"])
    d = U(d)
    n = np.array([-d[1], d[0]])
    o = np.array(o, float)
    for g, cl in ((1, deep), (.7, mid), (.36, (255, 255, 255))):
        poly(f, [w.p(*(o + d * size * (.35 + .65 * g))), w.p(*(o + n * size * .16 * g)), w.p(*(o - d * size * 1.5 * g)), w.p(*(o - n * size * .16 * g))], cl)
    line(fx, np.array(w.p(*(o - d * size))) / 2, np.array(w.p(*(o + d * size * .8))) / 2, _glow(form["col"], .7), size * .22 * w.z)


def _missile(f, fx, w, o, d, size, q, i, form, seed):
    """Một viên trong cơn mưa: mảnh, ngọn lửa, giọt hay mũi thương tuỳ hệ."""
    if form["el"] == "earth" or form["icon"] or form["chip"]:
        tail = np.array(o) - U(d) * size * 3
        line(f, w.p(*tail), w.p(*o), tones(form["col"])[1], size * .35 * w.z)
        _chip(f, np.array(w.p(*o)), size * .8 * w.z, form, seed, q * .3 + seed)
    elif form["el"] in ("fire", "water"):
        d = U(d)
        n = np.array([-d[1], d[0]])
        for g, cl in zip((1, .72, .4), (*tones(form["col"])[:2], tones(form["col"])[2])):
            r = size * .5 * g
            poly(f, [w.p(*(np.array(o) + n * r)), w.p(*(np.array(o) - d * size * 2.6 * g)), w.p(*(np.array(o) - n * r))], cl)
            circ(f, w.p(*o), r * w.z, cl)
        circ(fx, np.array(w.p(*o)) / 2, size * .6 * w.z, _glow(form["col"], .5))
    else:
        _spear(f, fx, w, o, d, size * 1.5, form)


def vfx_bolt(f, fx, a, b, col, w, seed, jag=.12):
    """Tia sét chia nhánh: gãy khúc lớn trước, khúc nhỏ sau, thon về cuối, có nhánh con toé ra."""
    a, b = np.array(a, float), np.array(b, float)
    pts, amp = [a, b], np.linalg.norm(b - a) * jag
    for lv in range(5):
        out = [pts[0]]
        for k, (p, q) in enumerate(zip(pts, pts[1:])):
            e = q - p
            n = np.array([-e[1], e[0]]) / (np.linalg.norm(e) + 1e-6)
            out += [(p + q) / 2 + n * amp * (RR[(seed * 131 + lv * 47 + k * 11) % 6000][(seed + k) % 6] - .5) * 2, q]
        pts, amp = out, amp * .55
    m = len(pts) - 1
    runs = [(pts, w)]
    for j in range(4):
        r = RR[(seed * 59 + j * 17) % 6000]
        k = int((.12 + .75 * r[0]) * m)
        way = pts[min(m, k + 3)] - pts[max(0, k - 3)]
        t = np.arctan2(way[1], way[0]) + (1 if r[1] < .5 else -1) * (.35 + .6 * r[2])
        o, twig, step = pts[k], [pts[k]], np.linalg.norm(b - a) * (.02 + .025 * r[3])
        for h in range(7):
            t += (RR[(seed * 23 + j * 7 + h) % 6000][4] - .5) * 1.5
            o = o + np.array([np.cos(t), np.sin(t)]) * step
            twig.append(o)
        runs.append((twig, w * .42))
    for run, wide in runs:
        n = len(run) - 1
        for k in range(n):
            thin = wide * (1 - .45 * k / n)
            line(fx, run[k] / 2, run[k + 1] / 2, _glow(col, .9), thin * 1.7)
            line(f, run[k], run[k + 1], col, thin * 1.9)
    for run, wide in runs:
        n = len(run) - 1
        for k in range(n):
            line(f, run[k], run[k + 1], (255, 255, 255), wide * .8 * (1 - .45 * k / n))


def palms(p, move, r, k=1.):
    """Khí tụ ở đâu lúc vận công: chụm hai tay thì ở giữa, dang tay thì mỗi bàn tay một khối, tia và cầu thì ở tay đang giơ. Trả về [(tâm, bán kính)], không che mặt người tung chiêu."""
    a, b = p[RH], p[LH]
    if np.hypot(*(a - b)) < 72 * k:
        spots, r = [(a + b) / 2], r
    elif move in ("bolt", "ball", "sky", "rain"):
        spots = [a if move == "bolt" or a[1] >= b[1] else b]
    else:
        spots, r = [a, b], r * .62
    over = lambda o: [0, r * .95] if o[1] > p[NECK][1] else [0, 0]  # tay giơ cao thì khối khí nằm trên lòng bàn tay
    return [(o + over(o), r) for o in spots]


GROUNDED = ("bind", "spikes", "wave", "summon", "drop", "clone", "array")  # đứng vững trên đất mà tung, không nhún mình lên giữa trời
EARTHEN = ("bind", "spikes", "wave")  # chiêu chạy trên mặt đất: chân phải chạm đất mới tung được
CHARGE = 28  # tụ lực gọn, không đứng gồng lâu
FLIGHT = {"beam": 30, "ball": 34, "wave": 40, "spikes": 40, "bolt": 42, "rain": 44, "bind": 46, "clone": 46, "drop": 40}  # từ lúc ra chiêu tới cú nổ cuối; chưa ghi là 50


def times(move, c0):
    """Mốc ra chiêu và mốc nổ cuối của một chiêu bắt đầu tụ lực lúc c0."""
    return c0 + CHARGE, c0 + CHARGE + FLIGHT.get(move, 50)


def touches(move, c1):
    """Những lúc chiêu chạm vào người trước cú nổ cuối: chạm lúc nào thì trúng thương lúc đó. Chiêu bay tới một lần là nổ thì không có."""
    return [c1 + k for k in {"beam": (7, 17), "bolt": (2, 16, 30), "sky": (10, 24), "rain": (8, 20, 32), "slash": (13, 25, 37), "tornado": (24, 38), "bind": (15, 27, 36), "summon": (22,), "drop": (), "clone": (12, 22, 32), "array": (14, 27, 40)}.get(move, ())]


def prepare(S, a, v, move, form, c0, c1, c2, blocked, d):
    """Tư thế tay và chuyển động của đích riêng cho từng chiêu."""
    if move == "bolt":  # tia luôn đi từ đầu ngón tay tới đúng ngực kẻ địch
        a.aim(c1 - 4, c2 - 4, "R", lambda q: v.goc(min(q, c2))[CHEST])
    hits = {"bolt": (c1, c1 + 14, c1 + 28), "ball": (c1 + 4,), "bind": (c1, c1 + 14, c2 - 1), "sky": (c1 + 8, c1 + 22, c2 - 2),
            "rain": (c1 + 6, c1 + 18, c1 + 30, c2 - 4), "spikes": (c1, c1 + 16, c1 + 32), "tornado": (c1, c1 + 18, c1 + 34),
            "wave": (c1, c1 + 24), "slash": (c1, c1 + 12, c1 + 24), "summon": (c1 - 4, c1 + 22), "drop": (c1, c1 + 16), "clone": touches(move, c1),
            "array": (c1 + 4, *touches(move, c1))}[move]
    S.shk += [(t, 11) for t in hits]
    if blocked:
        return
    if move == "tornado":
        v.yk.append((c1 + 20, c2 + 6, 210))
    v.hits += [(t, (-1) ** n * 16 if move == "bind" else 13, 10) for n, t in enumerate(touches(move, c1))]


def guard(v, d, c2, form):
    """Chỉ riêng tấm chắn, để vẽ thêm lên hiệu ứng 3D."""
    def run(f, fx, w, q, i):
        _guard(f, fx, w, v, d, q, q - c2 + 8, form)
        return f

    return run


def paint(S, move, a, v, form, c0, c1, c2, blocked):
    """Hàm vẽ chồng lên từng khung hình của chiêu."""
    d = a.f(c0 + 1)
    x0, X = a.x(c1), v.x(c1)
    seal = form
    if form["icon"] and form["kind"] != "custom":  # biểu tượng chỉ hiện trong pháp trận; chiêu bay ra là năng lượng sống, không phải tấm hình
        form = {**form, "icon": None, "extra": form["el"] != "earth" and bool(form["chip"])}
    col = form["col"]
    deep, mid, light = tones(col)
    low = d * 90 + x0  # chỗ chiêu bắt đầu chạy trên mặt đất

    def charge(f, fx, w, q, i):
        g = _ease((q - c0) / (c1 - c0))
        p = a.at(q)
        hands = p[[LH, RH]].mean(0)
        ground = move in EARTHEN or move == "array"
        _seal(f, fx, w, [x0, 10.] if ground else palms(p, move, 50 * g, a.k)[0][0] if move != "slash" else p[RH], 190 if ground else 128, min(1, g * 1.6), q, seal, .24 if ground else 1.)
        if ground:
            org = lambda t: (x0 + 300 * (RR[int(t * 7) % 6000][0] - .5), 5)
            vfx.sparks(f, fx, w, q, org, c0 + 4, c1 + 6, int(50 * g) + 4, light, 3, 30, -.22, 3, (0, 9), 1.1, .5)
            _shards(f, w, x0, 8, (q * 1.3) % 22, 9, form, 11 * g, 9, 22, int(q / 17))
        elif move in ("sky", "rain"):
            F = vfx.Field.around([(*w.p(hands[0], hands[1] + k * 90), 90 * w.z) for k in range(8)])
            if F.ok:  # cột năng lượng từ tay dâng lên trời
                for k in range(16):
                    F.blob(*w.p(hands[0], hands[1] + 50 + k * 44 * g), 42 * g * w.z, .8 * (1 - k / 20), .8, 1.3)
                F.lick(q, w.z, (0, -22 * w.z), .8, .8)
                F.paint(f, fx, col, _skin(form), .9, .6)
            for o, r in palms(p, move, 34 * g, a.k):
                _orb(f, fx, w, o, r, q, i, form)
        elif move != "slash":
            for o, r in palms(p, move, 10 + (74 if move == "ball" else 26) * g, a.k):
                _orb(f, fx, w, o, r, q, i, form)
        o = p[CHEST] + [0, 40]
        for k in range(22):  # linh khí bị hút xoáy vào người
            r = RR[(k * 41) % 6000]
            ph = (q * .045 * (.8 + .5 * r[2]) + r[0]) % 1
            at = lambda u: w.p(*(o + np.array([np.cos(r[1] * 6.28 + 2.4 * u), np.sin(r[1] * 6.28 + 2.4 * u) * .8]) * (340 + 120 * r[3]) * (1 - u) ** 1.3))
            b, e = at(max(0, ph - .09)), at(ph)
            line(f, b, e, light if k % 3 else mid, (1 + 4.5 * ph) * g * w.z)
            line(fx, np.array(b) / 2, np.array(e) / 2, _glow(col, .5 * ph * g), 4 * w.z)

    def bolt(f, fx, w, q, i, s):
        if s > c2 - c1 + 3:
            return
        beat = s % 14
        g = max(.35, 1 - beat / 11)
        p, goal = a.at(q)[RH], v.at(q)[CHEST]
        A, B = np.array(w.p(*p)), np.array(w.p(*goal))
        F = vfx.Field.around([(*A, 90 * w.z), (*B, 130 * w.z)])
        if F.ok:  # luồng plasma bọc quanh tia sét
            for u in np.linspace(0, 1, 24):
                F.blob(*(A + (B - A) * u + [0, 16 * w.z * np.sin(u * 11 + q * .9)]), (30 + 30 * u) * w.z, .5 * g)
            go = (B - A) / (np.linalg.norm(B - A) + 1)
            F.lick(q, w.z, tuple(go * 40 * w.z), .7, .95, A, np.arctan2(go[1], go[0]), 2.6)
            F.paint(f, fx, col, "fire", .75, .7)
        for k in range(4):
            vfx_bolt(f, fx, w.p(*p), w.p(*(goal + [0, (k - 1.5) * 46])), col, (12 if k == 1 else 4.5) * g * w.z, (i // 2) * 9 + k * 3, .10 + .03 * abs(k - 1))
        vfx.sparks(f, fx, w, q, lambda t: tuple(v.at(t)[CHEST]), c1 + 1, c2, 90, col, 20, 20, .5, 4, (d * 6, 4), 1.1)
        for k in range(3):  # nhánh rẽ xuống đất
            u = .25 + .22 * k
            o = p + (goal - p) * u
            D.bolt(f, fx, w.p(*o), w.p(o[0] + 70 * np.sin(i + k), 4), col, 2.6 * g * w.z, (i // 2) * 5 + k, .2, .2)
        for k in range(4):  # điện chạy trên người đích
            r = RR[((i // 2) * 13 + k * 7) % 6000]
            D.bolt(f, fx, w.p(goal[0] + 70 * (r[0] - .5), 20 + 80 * k), w.p(goal[0] + 110 * (r[1] - .5), 95 + 80 * k), col, 2.4 * w.z, i // 2 + k, .3, .25)
        D.star(f, fx, w, goal[0], goal[1], 120 * g, col, i * .7)

    def ball(f, fx, w, q, i, s):
        n = c2 - c1 - 6
        if s < 6:
            _orb(f, fx, w, a.at(q)[RH] + [d * 40, 20], 98, q, i, form)
        elif s < n + 6:
            at = lambda k: np.array([x0 + d * 90, 215.]) + (np.array([X - d * 40, 165.]) - [x0 + d * 90, 215.]) * ((k / n) ** 1.6) + [0, 150 * np.sin(np.pi * (k / n) ** 1.3)]
            fly = lambda t: at(t - c1 - 6) if t > c1 + 6 else None
            vfx.smoke(f, fx, w, q, x0 + d * 90, 190, c1 + 5, 40, 60, tuple(.3 * c + 50 for c in col), 5, 6, 1.2, 2, .5, col)
            vfx.path(f, fx, w, q, fly, 104, col, 17, 1., "fire" if form["el"] == "earth" else _skin(form), 5 if form["el"] == "fire" else 1)
            vfx.sparks(f, fx, w, q, fly, c1 + 6, c2, 80, col, 7, 26, .25, 6, (0, 0), 1.2, swirl=.8)
            _orb(f, fx, w, at(s - 6), 92, q, i, form)

    def bind(f, fx, w, q, i, s):
        run = _ease(s / 15)
        if s < 40:  # vết nứt chạy tới chân đích
            for k in range(11):
                u = (k + .5) / 11
                if u < run:
                    h = 62 * np.sin(np.pi * np.clip((s - 15 * u) / 16, 0, 1)) + 5
                    _spike(f, w, low + (X - d * 70 - low) * u, h, 20, d * 14, form)
        g = _ease((s - 14) / 8) * (1 if s < c2 - c1 else 0)
        if g > 0:
            c = v.x(q)
            tight = 1 + .05 * np.sin(q * 1.3)
            for k in range(4):  # các vòng siết quanh chân, thân
                y, r = (16 + 46 * k) * g, (86 - 8 * k) * tight
                if form["el"] in ("wind", "water") and not form["icon"]:
                    _swirl(f, fx, w, c, y, r, r * .3, -q * .25 + k, 4.6, col, 10 * g * w.z)
                elif form["el"] == "lightning":
                    pts = [w.p(c + r * np.cos(t), y - r * .3 * np.sin(t)) for t in np.linspace(.1, 3.04, 5)]
                    for m in range(4):
                        D.bolt(f, fx, pts[m], pts[m + 1], col, 4 * w.z, i // 2 + k * 5 + m, .25, .3)
                elif form["el"] == "fire":
                    D.flame(f, fx, w, q, lambda t, y=y, r=r, k=k: (c + r * np.cos(t * 2.9 + k), y), 1.6, 24, 40 + k, 8, glow=.25, cols=tones(col))
                else:
                    for m in range(6):
                        t = .25 + m * .53
                        _chip(f, np.array(w.p(c + r * np.cos(t), y - r * .3 * np.sin(t))), 25 * g * w.z, form, k * 7 + m, k + m)
            for sg in (-1, 1):
                _spike(f, w, c + sg * 96, 150 * g, 34, -sg * 58, form)

    def sky(f, fx, w, q, i, s):
        g = min(1, s / 8) * float(np.clip((c2 - c1 + 14 - s) / 10, 0, 1))
        y = 610
        if g > 0:  # tầng mây xoáy trên đầu đích
            for lay, (size, shade, al) in enumerate(((1.15, .20, .95), (.72, .42, .7))):  # mây dày bị ánh chiêu hắt từ trong ra
                blobs = []
                for k in range(16):
                    r = RR[(k * 19 + 6 + lay * 301) % 6000]
                    t = q * .035 * (.6 + r[1]) + k * .42
                    blobs.append((*w.p(X + 360 * size * np.cos(t), y + 34 + 58 * np.sin(t) + 34 * r[2]), (95 + 60 * r[3]) * g * size * w.z, .8))
                F = vfx.Field.around(blobs)
                if F.ok:
                    for b in blobs:
                        F.blob(*b)
                    F.lick(q, w.z, (3 * w.z, 0), 1.5, .6)
                    F.paint(f, fx, tuple(k * shade + 30 for k in col), "smoke", al * g, 0)
            quang(fx, np.array(w.p(X, y)) / 2, 330 * g * w.z, _glow(col, .4))
            _seal(f, fx, w, [X, y - 30], 210, g * .8, q, {**form, "icon": None}, .22)
        for n, t0 in enumerate((8, 22, c2 - c1 - 2)):
            b, last = s - t0, n == 2
            x = X + (0 if last else (-1) ** n * 120)
            if form["el"] in ("lightning", "wind") and not form["icon"]:
                if 0 <= b < 11:
                    k = (1 - b / 11) * (2.2 if last else 1)
                    if form["el"] == "lightning":
                        vfx_bolt(f, fx, w.p(x + 60, y), w.p(x, 0), col, 13 * k * w.z, (i // 2) * 3 + n, .13)
                    else:  # cột sáng
                        F = vfx.Field.around([(*w.p(x, y), 110 * k * w.z), (*w.p(x, 0), 150 * k * w.z)])
                        if F.ok:
                            for u in np.linspace(0, 1, 22):
                                F.blob(*w.p(x, y * (1 - u)), (62 + 34 * u * u) * k * w.z, 1.1)
                            F.lick(q, w.z, (0, 46 * w.z), .8, .7, w.p(x, y), np.pi / 2, 3.2)
                            F.paint(f, fx, col, "fire", 1, .8)
                        line(fx, np.array(w.p(x, y)) / 2, np.array(w.p(x, 0)) / 2, _glow(col, .8), 80 * k * w.z)
                    D.star(f, fx, w, x, 12, 120 * k, col, n)
            elif -11 <= b < 0:
                u = 1 + b / 11
                fall = lambda t, x=x, z0=c1 + t0 - 11: None if t < z0 else (x + (1 - (t - z0) / 11) * -d * 130, y - (y - 60) * ((t - z0) / 11) ** 2)
                vfx.path(f, fx, w, q, fall, 84 if last else 46, col, 9, .6, "fire" if form["el"] == "earth" else _skin(form), 2)
                _orb(f, fx, w, [x + (1 - u) * -d * 130, y - (y - 60) * u * u], 76 if last else 42, q, i, form, n * 9)
            if 0 <= b < 34 and not last:
                vfx.smoke(f, fx, w, q, x, 14, c1 + t0, 32, 58, tuple(.3 * c + 56 for c in col), n, 6, 1.6, 2, .6, col)
                vfx.sparks(f, fx, w, q, lambda t, x=x: (x, 10), c1 + t0, c1 + t0 + 2, 34, col, 19, 30, .7, n + 20, (0, 12), 1.2, 2.6)
                if form["el"] == "earth" or form["extra"]:
                    _shards(f, w, x, 10, b, 9, form, 15, 15, 22, n)

    def rain(f, fx, w, q, i, s):
        for k in range(5):  # sương lửa, hơi lạnh cuộn dưới chân đích
            vfx.smoke(f, fx, w, q, X + (k - 2) * 80, 14, c1 + 12 + 8 * k, 44, 60, tuple(.35 * c + 50 for c in col), k, 5, 1.5, 1.4, .5, col)
        for k in range(26):
            r = RR[(k * 47 + 21) % 6000]
            t0 = 4 + (c2 - c1 - 12) * k / 26
            b = s - t0
            x, y = X + (r[0] - .5) * 330, 30 + 170 * r[1] * (k % 2)
            way = np.array([d * 200, -620.])
            if 0 <= b < 9:
                _missile(f, fx, w, np.array([x, y]) - way * (1 - b / 9), way, 30 + 14 * r[2], q, i, form, k)
            elif 9 <= b < 27:
                vfx.sparks(f, fx, w, q, lambda t, x=x, y=y: (x, y), c1 + t0 + 9, c1 + t0 + 10, 9, col, 12, 18, .6, k, (0, 7), 1.1, 3)
                if form["el"] == "earth" or form["extra"]:
                    _shards(f, w, x, y, b - 9, 4, form, 11, 13, 12, k)
                elif b < 15:
                    circ(fx, np.array(w.p(x, y)) / 2, 34 * (1 - (b - 9) / 6) * w.z, _glow(col, .8))

    def spikes(f, fx, w, q, i, s):
        n = 12
        for k in range(n):
            r = RR[(k * 53 + 3) % 6000]
            u = (k + .4) / n
            b = s - u * (c2 - c1 - 3)
            sink = float(np.clip((c2 - c1 + 30 - s) / 14, 0, 1))
            if b > 0 and sink > 0:
                big = 1.7 if k >= n - 2 and not blocked else 1
                h = (95 + 120 * u + 50 * r[0]) * big * min(1, b / 3.5) * (1 + .18 * max(0, 1 - abs(b - 4) / 4)) * sink
                x = low + (X - low) * min(1, (k + .6) / n)
                for e, c in ((-26, .62), (24, .7), (0, 1)):
                    _spike(f, w, x + e, h * c, 27 * big ** .5, d * (40 + e), form)
                quang(fx, np.array(w.p(x, 60)) / 2, 190 * sink * w.z, _glow(col, .16 + .3 * max(0, 1 - b / 9)))
                _shards(f, w, x, 12, b, 5, form, 10, 11, 16, k)
                vfx.sparks(f, fx, w, q, lambda t, x=x: (x, 20), q - b, q - b + 2, 12, light, 13, 26, .5, k + 40, (d * 3, 12), 1, 2.4)
                if k % 2:
                    vfx.smoke(f, fx, w, q, x, 8, q - b, 40, 46, tuple(.45 * c + 70 for c in col), k, 5, 1.9, .9, .42)

    def tornado(f, fx, w, q, i, s):
        g = min(1, s / 12) * float(np.clip((c2 - c1 + 16 - s) / 12, 0, 1))
        if g <= 0:
            return
        c = x0 + d * 150 + (X - x0 - d * 150) * _ease(s / 24)
        x1, y1 = w.p(c, 12)
        F = vfx.Field.around([(*w.p(c, 250), 330 * w.z)])
        if F.ok:  # thân lốc: thớ gió chạy vòng quanh một cái phễu
            h = (y1 - F.Y) / w.z
            sway = 16 * np.sin(q * .16 + h / 88)
            wide = (34 + .37 * np.clip(h, 0, 600)) * g
            u = ((F.X - x1) / w.z - sway) / wide
            t = np.arcsin(np.clip(u, -.999, .999))
            spin = q * .42 * np.sign(d)
            k1 = vfx.noise((t - spin) * 38, h * 1.15 - t * 60 + q * 3)
            k2 = vfx.noise((np.pi - t - spin) * 38 + 200, h * 1.15 + t * 60 + q * 3, 1)  # nửa phía sau
            edge = np.clip((1 - np.abs(u)) * 5, 0, 1) * np.clip(h / 20, 0, 1) * np.clip((520 - h) / 120, 0, 1)
            F.d = (.72 * np.clip(k1 * 2 - .7, 0, 1) + .3 * np.clip(k2 * 1.8 - .7, 0, 1) + .2 + .3 * np.abs(u) ** 5).astype(np.float32) * edge * g
            F.paint(f, fx, col, "fire" if form["el"] == "fire" else "wind", .95, .5)
        for k in range(0, 11, 2):
            y = 12 + 44 * k
            _swirl(f, fx, w, c + 16 * np.sin(q * .16 + k * .5), y, (44 + 17 * k) * g, (9 + 3.4 * k) * g, -q * .55 + k * .8, 3.2, col, (2.4 + .3 * k) * g * w.z)
        vfx.smoke(f, fx, w, q, c, 6, c1 + 4, 60, 70, tuple(.3 * k + 60 for k in col), 3, 9, 2.2, .8, .55)
        if form["el"] == "fire":
            for k in range(4):
                D.flame(f, fx, w, q, lambda t, k=k: (c + (50 + 34 * k) * np.cos(t * 1.7 + k), 40 + 100 * k), 1.6, 34, 60 + k, 8, glow=.3, cols=tones(col))
        elif form["el"] == "lightning":
            for k in range(3):
                D.bolt(f, fx, w.p(c + 60 * np.sin(i + k), 440), w.p(c + 40 * np.cos(i * 2 + k), 10), col, 3.5 * g * w.z, i // 2 + k * 7, .16, .3)
        for k in range(16):  # đồ vật bị cuốn theo
            r = RR[(k * 31 + 2) % 6000]
            y = (r[0] * 460 + q * 5) % 460
            t = q * .35 + r[1] * 6.28
            if np.sin(t) < .3:
                o = np.array(w.p(c + (50 + .4 * y) * np.cos(t), y))
                _chip(f, o, (9 + 9 * r[2]) * g * w.z, form, k, q * .3) if form["el"] == "earth" or form["extra"] else circ(f, o, (4 + 4 * r[2]) * g * w.z, light)

    def wave(f, fx, w, q, i, s):
        far = c2 - c1
        g = min(1, s / 10) * float(np.clip((far + 18 - s) / 14, 0, 1))
        if g <= 0:
            return
        head = x0 + d * 120 + (X - x0 - d * 60) * min(1.15 if not blocked else .93, s / far)
        H, L = 300 * g, 420
        top = lambda u: H * (u ** 1.7) * (1 + .05 * np.sin(u * 22 + q * .5))
        if form["el"] == "fire" or (form["el"] == "earth" or form["icon"]):
            if form["el"] == "fire":
                blobs = [(*w.p(head - d * (24 + 38 * k) + 14 * np.sin(q * .5 + k), (150 - 11 * k) * g * (.35 + .65 * m)), (92 - 5 * k) * g * w.z, 1.1 - .06 * k) for k in range(11) for m in (0, .5, 1)]
                F = vfx.Field.around(blobs)
                if F.ok:
                    for b in blobs:
                        F.blob(*b)
                    F.lick(q, w.z, (d * 9 * w.z, -12 * w.z), 1.5, .95)
                    F.paint(f, fx, col, "fire", 1, .7)
                vfx.sparks(f, fx, w, q, lambda t: (x0 + d * 120 + (X - x0 - d * 60) * min(1.1, (t - c1) / far), 120), c1, c2 + 8, 90, col, 9, 28, -.1, 8, (-d * 5, 7), 1.3, 2.6, .9)
            else:
                for k in range(40):
                    r = RR[(k * 17 + 8) % 6000]
                    u = r[0]
                    _chip(f, np.array(w.p(head - d * L * (1 - u) * .8, top(u) * r[1] + 14 * abs(np.sin(q * .5 + k)))), (22 + 24 * r[2]) * w.z, form, k, q * .22 + k)
            return
        us = np.linspace(0, 1, 16)
        base = f.copy()
        for m, cl in ((1, deep), (.82, mid), (.5, light)):
            crest = [w.p(head - d * L * (1 - u), top(u) * m) for u in us]
            curl = [w.p(head + d * (70 * np.sin(t) * m), H * m * (1 - .24 * (1 - np.cos(t)))) for t in np.linspace(0, 2.5, 7)]  # ngọn sóng cuộn
            face = [w.p(head + d * (26 - 60 * np.sin(np.pi * t)) * m, H * .5 * m * (1 - t)) for t in np.linspace(0, 1, 6)]
            poly(f, crest + curl + face + [w.p(head - d * L, -10)], cl)
        F = vfx.Field.around([(*w.p(head - d * 150, H * .5), 330 * w.z)])
        if F.ok:  # vân nước chảy và bọt trên thân sóng
            y0, x1, z0 = F.y0 * vfx.Q, F.x0 * vfx.Q, slice(F.y0 * vfx.Q, F.y1 * vfx.Q)
            body = np.abs(f[z0, x1:F.x1 * vfx.Q].astype(np.int16) - base[z0, x1:F.x1 * vfx.Q]).max(2)[::vfx.Q, ::vfx.Q] > 6
            n = vfx.noise((F.X - w.p(head, 0)[0]) * .30 / w.z + q * 5 * d, F.Y * .75 / w.z + (F.X * .2 * d) / w.z)
            m = vfx.noise((F.X - w.p(head, 0)[0]) * .9 / w.z + q * 9 * d, F.Y * 1.3 / w.z, 1)
            high = np.clip((w.p(0, H * .55)[1] - F.Y) / (H * .4 * w.z), 0, 1)
            F.d = (np.clip(n * 1.25 - .32 + .42 * high * m, 0, 1) * body[:F.d.shape[0], :F.d.shape[1]]).astype(np.float32)
            F.d = vfx.cv2.GaussianBlur(F.d, (0, 0), .8)
            F.paint(f, fx, col, "water", .85, .25)
        quang(fx, np.array(w.p(head - d * 60, H * .5)) / 2, 330 * g * w.z, _glow(col, .3))
        vfx.smoke(f, fx, w, q, X, 10, c2 - 12, 50, 80, (235, 228, 214), 9, 8, 2, 1.2, .5)
        for k in range(26):  # bọt trắng
            r = RR[(k * 23 + 14) % 6000]
            t = (q * .06 + r[0]) % 1
            o = (head + d * (80 * r[1] - 30 + 60 * t), H * (.78 + .35 * r[2]) - 170 * t * t)
            if form["extra"]:
                _chip(f, np.array(w.p(*o)), 13 * g * w.z, form, k, q * .2)
            else:
                circ(f, w.p(*o), (5 + 10 * r[3]) * (1 - t) * g * w.z, (255, 255, 255) if k % 2 else light)

    def slash(f, fx, w, q, i, s):
        for n, t0 in enumerate((0, 12, 24, 34)):
            last = n == 3
            fly = 13 if not last else c2 - c1 - t0
            b = s - t0
            if not 0 <= b < fly + 5:
                continue
            u = b / fly
            c = np.array([x0 + d * 100 + (X - x0 - d * 60) * u, 170.])
            R = (118 if last else 80) * (1 + .3 * u)
            tilt = 0 if last else (.75, -.75, .3)[n]
            fade = float(np.clip((fly + 5 - b) / 5, 0, 1))
            tail = [(*w.p(*(c + np.array([np.cos(t + tilt) * d, np.sin(t + tilt)]) * R * .92 - [d * 34 * m, 0])), (38 - 4 * m) * fade * w.z * np.cos(t * .9), .62 - .09 * m) for t in np.linspace(-1.25, 1.25, 11) for m in range(7)]
            F = vfx.Field.around(tail)
            if F.ok:  # luồng kiếm khí kéo dài phía sau lưỡi
                for b_ in tail:
                    F.blob(*b_)
                F.lick(q, w.z, (d * 34 * w.z, 0), .5, .95, (0, 0), 0, 3.6)
                F.paint(f, fx, col, _skin(form) if form["el"] != "earth" else "wind", .9 * fade, .6)
            for wide, cl in ((.62, mid), (.34, (255, 255, 255))):
                rim, back = [], []
                for t in np.linspace(-1.35, 1.35, 15):
                    e = np.array([np.cos(t + tilt) * d, np.sin(t + tilt)])
                    rim.append(w.p(*(c + e * R)))
                    back.append(w.p(*(c + e * R - np.array([np.cos(tilt) * d, np.sin(tilt)]) * 58 * wide * fade * np.cos(t * 1.16))))
                poly(f, rim + back[::-1], cl)
            quang(fx, np.array(w.p(*c)) / 2, R * 1.6 * w.z, _glow(col, .4 * fade))
            vfx.sparks(f, fx, w, q, lambda t, t0=t0, fly=fly: (x0 + d * 100 + (X - x0 - d * 60) * (t - c1 - t0) / fly, 170 + 150 * np.sin(t * 9)), c1 + t0, c1 + t0 + fly, 40, col, 5, 20, .2, n + 30, (-d * 9, 0), 1.1, 1.4)
            for k in range(6):
                r = RR[(k * 27 + n * 5) % 6000]
                o = c - [d * (40 + 150 * r[0]), (r[1] - .5) * 180]
                _chip(f, np.array(w.p(*o)), 12 * fade * w.z, form, k, q * .2) if form["extra"] or form["el"] == "earth" else line(f, w.p(*o), w.p(o[0] - d * 60, o[1]), mid, 3 * fade * w.z)

    act = {"bolt": bolt, "ball": ball, "bind": bind, "sky": sky, "rain": rain, "spikes": spikes, "tornado": tornado, "wave": wave, "slash": slash}.get(move)
    scene = conjure.build(S, move, a, v, form, c0, c1, c2) if move in conjure.KINDS else None

    def middle(f, fx, w, q, i):
        """Chỉ riêng linh thú, vật, phân thân, trận: vẽ kèm cả khi phần còn lại đã có bản 3D."""
        if scene and c0 + 6 < q < c2 + 34:
            scene(f, fx, w, q, i, q - c1)
        return f

    def run(f, fx, w, q, i):
        if c0 + 6 < q < c1:
            charge(f, fx, w, q, i)
        if scene:
            f = middle(f, fx, w, q, i)
        if c1 <= q < c2 + 60:
            if act and q < c2 + 34:
                act(f, fx, w, q, i, q - c1)
            if blocked:
                _guard(f, fx, w, v, d, q, q - c2 + 8, form)
            if q >= c2:
                f = _burst(f, fx, w, X - (d * 90 if blocked else 0), 60 if move in ("sky", "spikes", "bind", "drop", "array") else 150, q, c2, form, .55 if blocked else 1.15 if move in ("ball", "sky", "drop", "array") else .85)
        return f

    run.middle = middle if scene else None
    return run
