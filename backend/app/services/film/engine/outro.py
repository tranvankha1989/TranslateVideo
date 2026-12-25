"""Đoạn cuối tập mời người xem bấm thích và đăng ký, đứng riêng sau khi chuyện đã hết."""
import cv2
import numpy as np
from PIL import Image, ImageDraw

from .draw import RR, TALL, Ht, W, bgr, circ, font, line, poly
from .motion import ss
from .stage import Canh, quang

THUMB = [(-.95, .05), (-.55, .05), (-.55, .9), (-.95, .9), None,  # cổ tay áo, rồi tới bàn tay
         (-.45, .1), (-.12, -.3), (.02, -.95), (.2, -1.), (.34, -.82), (.34, -.55), (.24, -.16), (.82, -.16), (.95, .0), (.92, .18), (.84, .3), (.86, .46), (.74, .58), (.74, .72), (.6, .86), (.5, .9), (-.2, .9), (-.45, .78)]
GOLD, RED, INK = bgr(255, 206, 110), bgr(214, 40, 44), bgr(255, 250, 240)


def _label(f, words, x, y, size, col):
    """Một dòng chữ có tâm ở (x, y)."""
    ft = font(max(8, int(size)))
    a, b, c, d = ft.getbbox(words)
    im = Image.new("L", (c - a + 8, d - b + 8))
    ImageDraw.Draw(im).text((4 - a, 4 - b), words, fill=255, font=ft)
    m = np.asarray(im, np.float32)[..., None] / 255
    h, w = m.shape[:2]
    x0, y0 = int(x - w / 2), int(y - h / 2)
    if x0 >= 0 and y0 >= 0 and x0 + w <= f.shape[1] and y0 + h <= f.shape[0]:
        f[y0:y0 + h, x0:x0 + w] = (f[y0:y0 + h, x0:x0 + w] * (1 - m) + np.array(col, np.float32) * m).astype(np.uint8)


def _box(f, x, y, w, h, col):
    r = h / 2
    line(f, (x - w / 2 + r, y), (x + w / 2 - r, y), col, h)


def _pop(q, t0):
    """Bung ra hơi quá cỡ rồi về đúng cỡ."""
    u = np.clip((q - t0) / 14, 0, 1)
    return float(ss(u) + .16 * np.sin(np.pi * u) * u) if u else 0.


def _press(q, t):
    """Lún xuống lúc bị bấm."""
    return 1 - .14 * float(np.exp(-((q - t) / 3.2) ** 2))


def _bell(f, x, y, r, tilt, col):
    c, s = np.cos(tilt), np.sin(tilt)
    at = lambda a, b: (x + (a * c - b * s) * r, y + (a * s + b * c) * r)
    poly(f, [at(*p) for p in ((-.18, -.95), (.18, -.95), (.5, -.72), (.66, -.3), (.7, .25), (.95, .55), (-.95, .55), (-.7, .25), (-.66, -.3), (-.5, -.72))], col)
    circ(f, at(0, .74), .2 * r, col)
    circ(f, at(0, -1.), .12 * r, col)


def build(title: str, words: str, voice: float) -> Canh:
    S = Canh("outro", None)
    say_at = 22
    S.end = max(165., say_at + voice * 30 + 34)
    S.cams, S.bar = [(0, .1, (0, 0, 1))], [(0, 0)]
    mid, u = (930, 1.25) if TALL else (560, 1.)
    like, sub = 62, 92
    lx, sx, bx = (W / 2, W / 2 - 60, W / 2 + 300) if TALL else (W / 2 - 330, W / 2 + 40, W / 2 + 350)
    ly, sy = (mid - 130, mid + 130) if TALL else (mid, mid)

    def draw(f, fx, v, q, i):
        quang(fx, (W // 4, int(mid / 2)), 420, (.16, .10, .05))
        for k in range(46):
            r = RR[k * 11]
            circ(f, ((r[0] * 2100 + q * (2 + 3 * r[1])) % (W + 80) - 40, (r[2] * 1100 * Ht / 1080 + q * (1.4 + 2 * r[3])) % Ht), 1.6 + 2 * r[4], bgr(120, 96, 70))
        k = _pop(q, 14) * _press(q, like) * u
        if k > .05:
            on = q >= like
            circ(f, (lx, ly), 92 * k, GOLD if on else bgr(70, 76, 96))
            hand, part = [], INK if not on else bgr(60, 40, 20)
            for p in (*THUMB, None):
                if p is None:
                    poly(f, hand, part)
                    hand = []
                else:
                    hand.append((lx + p[0] * 52 * k, ly + p[1] * 52 * k))
        for t in (like, sub):  # vòng sáng toả ra lúc bấm
            g = (q - t) / 16
            if 0 < g < 1:
                c = (lx, ly) if t == like else (sx, sy)
                for a in np.arange(0, 6.28, .5236):
                    e = np.array([np.cos(a), np.sin(a) * (1 if t == like else .6)])
                    r0 = (110 if t == like else 190) * u
                    line(f, c + e * (r0 + 60 * g), c + e * (r0 + 60 * g + 26 * (1 - g)), GOLD, 5 * (1 - g) + 1)
        k = _pop(q, 22) * _press(q, sub) * u
        if k > .05:
            on = q >= sub
            _box(f, sx, sy, 400 * k, 112 * k, bgr(74, 80, 98) if on else RED)
            _label(f, "ĐÃ ĐĂNG KÝ" if on else "ĐĂNG KÝ", sx, sy, 50 * k, INK)
        k = _pop(q, 30) * u
        if k > .05:
            ring = max(0., q - sub - 6)
            _bell(f, bx, sy, 50 * k, .42 * np.sin(ring * .75) * np.exp(-ring / 22) if ring else 0, GOLD if ring else INK)
        way = [(30, (W * .62, mid + 420)), (like, (lx + 20, ly + 20)), (like + 8, (lx + 20, ly + 20)), (sub, (sx + 70, sy + 24)), (sub + 14, (sx + 70, sy + 24)), (sub + 40, (W * .7, mid + 520))]
        if way[0][0] < q < way[-1][0]:  # con trỏ đi bấm từng nút
            n = max(j for j, w in enumerate(way) if w[0] <= q)
            (a, p), (b, r) = way[n], way[n + 1]
            x, y = np.array(p) + (np.array(r) - p) * float(ss((q - a) / (b - a)))
            shape = np.array([(0, 0), (0, 58), (14, 46), (24, 70), (36, 65), (26, 42), (44, 42)]) * u
            cv2.fillPoly(f, [np.int32((shape * 1.0 + (x, y)) * 16)], (255, 255, 255), cv2.LINE_AA, 4)
            cv2.polylines(f, [np.int32((shape + (x, y)) * 16)], True, (30, 24, 24), 4, cv2.LINE_AA, 4)
        return f

    S.pre = [draw]
    size = 84 if len(title) <= 26 else 64
    S.txt = [(4, S.end, title, 520 if TALL else 330, size, (255, 232, 190))]
    if words:
        S.txt.append((say_at, S.end, words, 1330 if TALL else 800, 52 if TALL else 48, (240, 236, 228)))
    if voice:
        S.vd["loi"] = voice
        S.noi(say_at, "loi", "", "")
    S.sfx = [(14, "swoosh", .4, 0), (like, "cock", .7, -.2), (sub, "cock", .9, .1), (sub + 6, "unsheathe", .35, .2)]
    S.fin, S.fout = 6, 10
    S.xong()
    return S
