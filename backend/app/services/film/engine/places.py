"""Những nơi vẽ thêm từ bản 3.26: rừng già, làng, phố cổ, doanh trại, đại điện, hang động, đỉnh núi, bờ suối, sa mạc.
Mỗi nơi gồm trời, ba lớp cảnh xa gần, mặt đất và cỏ tiền cảnh. Tự vẽ bằng mảng màu, không dùng ảnh của ai."""
import cv2
import numpy as np

from .backgrounds import _night_sky, build, grad, noise, rgb, sky, tone

INSIDE = ("hall", "cave")  # trong nhà, trong hang: ngày đêm như nhau
NAMES = {
    "forest": "Rừng già", "village": "Làng quê", "street": "Phố cổ", "camp": "Doanh trại", "hall": "Đại điện",
    "cave": "Hang động", "peak": "Đỉnh núi trên mây", "river": "Bờ suối, thác nước", "desert": "Sa mạc",
}
H, WIDE = 1500, 4600
BASE = H - 20  # chân cảnh vật, chìm nhẹ xuống sau mép đất


class Lay:
    """Một lớp cảnh trong suốt để vẽ mảng màu lên."""

    def __init__(s, h=H, w=WIDE, col=(0, 0, 0)):
        s.c = np.ascontiguousarray(np.full((h, w, 3), rgb(*col), np.float32))
        s.a = np.zeros((h, w), np.float32)
        s.lamps = []  # (x, y, bán kính, màu): chỗ có đèn, trời tối thì sáng lên

    def poly(s, pts, col, alpha=True):
        P = [np.int32(np.asarray(pts, float) * 16)]
        cv2.fillPoly(s.c, P, rgb(*col).tolist(), 16, 4)
        if alpha:
            cv2.fillPoly(s.a, P, 1., 16, 4)

    def line(s, a, b, col, t):
        for m, v in ((s.c, rgb(*col).tolist()), (s.a, 1.)):
            cv2.line(m, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), v, max(1, int(t)), 16)

    def oval(s, x, y, rx, ry, col, ang=0):
        for m, v in ((s.c, rgb(*col).tolist()), (s.a, 1.)):
            cv2.ellipse(m, (int(x), int(y)), (max(1, int(rx)), max(1, int(ry))), ang, 0, 360, v, -1, 16)

    def done(s, p, mist=None, grain=.07, seed=3, tall=420):
        """mist: màu sương phủ dần xuống chân cảnh vật."""
        h, w = s.a.shape
        n = cv2.resize(noise(h // 4, w // 4, 46, 4, seed), (w, h), interpolation=cv2.INTER_LINEAR)
        c = s.c * (1 + (np.round(n * 5) / 5 - .5) * 2 * grain)[..., None]
        if mist is not None:
            k = np.clip((np.arange(h) - (h - tall)) / tall, 0, 1)[:, None, None] ** 1.4 * .72
            c = c * (1 - k) + rgb(*mist) * k
        return np.clip(c, 0, 255).astype(np.uint8), (np.clip(s.a, 0, 1) * 255).astype(np.uint8), (w // 2, h), p


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def leaves(L, q, x, y, r, col, n=26, flat=.62):
    """Một tán lá: các cụm tròn, dưới tối trên sáng."""
    dark, lit = mix(col, (18, 30, 44), .34), mix(col, (255, 244, 176), .30)
    for shade, up, size, cnt in ((dark, .12, .52, n), (col, -.06, .42, n), (lit, -.26, .26, n * 2 // 3)):
        for _ in range(cnt):
            t, d = q.uniform(0, 6.28), q.uniform(0, 1) ** .6
            k = r * size * q.uniform(.55, 1)
            L.oval(x + np.cos(t) * d * r, y + (np.sin(t) * d * flat + up) * r, k, k * .72, mix(shade, col, q.uniform(0, .3)), q.uniform(-25, 25))


def tree(L, q, x, W, tall, col, leaf, crown=1., bare=False):
    """Thân cây to dần xuống gốc, có rễ, cành và tán."""
    lean, y1 = q.uniform(-.07, .07), BASE - tall
    ys = np.linspace(BASE, y1, 14)
    u = (BASE - ys) / tall
    mid = x + lean * (BASE - ys) + np.sin(u * 5 + x) * W * .16
    wide = W * (.5 - .24 * u + .55 * np.exp(-u * 16))
    dark, lit = mix(col, (14, 18, 34), .38), mix(col, (255, 232, 170), .28)
    L.poly([*zip(mid - wide, ys), *zip((mid + wide)[::-1], ys[::-1])], col)
    L.poly([*zip(mid - wide, ys), *zip((mid - wide * .35)[::-1], ys[::-1])], lit)
    L.poly([*zip(mid + wide * .25, ys), *zip((mid + wide)[::-1], ys[::-1])], dark)
    for _ in range(int(tall / 90)):  # vân vỏ cây
        k = q.uniform(.04, .9)
        cx, r = np.interp(k, u, mid), np.interp(k, u, wide)
        a = cx + q.uniform(-.7, .7) * r
        L.line((a, BASE - k * tall), (a + q.uniform(-3, 3), BASE - k * tall - q.uniform(26, 80)), dark, W * .045)
    for _ in range(4 if W > 40 else 2):  # cành
        k, side = q.uniform(.5, .95), q.choice([-1, 1])
        a = np.array([np.interp(k, u, mid), BASE - k * tall])
        b = a + [side * W * q.uniform(1.6, 3.4), -W * q.uniform(.8, 2.4)]
        m = (a + b) / 2 + [0, W * .3]
        for p0, p1, t in ((a, m, .26), (m, b, .15)):
            L.line(p0, p1, dark, W * t)
        if not bare:
            leaves(L, q, *b, W * 1.5 * crown, leaf, 14)
    if not bare:
        for _ in range(3):
            leaves(L, q, mid[-1] + q.uniform(-1.6, 1.6) * W, y1 + q.uniform(-.4, 1.1) * W, W * 2.5 * crown, leaf, 24)


def bush(L, q, x, r, col):
    leaves(L, q, x, BASE - r * .3, r, col, 18, .5)


def ridge(L, q, high, col, lit, cnt, sharp=1.):
    """Dãy núi hoặc đồi: sharp lớn thì nhọn."""
    w = L.a.shape[1]
    x = np.arange(0, w + 8, 8)
    top = np.zeros(len(x))
    for i in range(cnt):
        c, r = (i + q.uniform(.1, .9)) * w / cnt, w / cnt * q.uniform(.6, 1.25)
        top = np.maximum(top, high * q.uniform(.45, 1) * np.clip(1 - np.abs((x - c) / r) ** (2.2 / sharp), 0, 1))
    top += (noise(1, len(x), 14, 4, int(q.integers(999)))[0] - .5) * high * .12 * sharp
    y = BASE - top
    L.poly([(0, H), *zip(x, y), (w, H)], col)
    for i in range(cnt * 7):  # mảng sáng phía mặt trời
        k = int(q.integers(4, len(x) - 14))
        d = q.uniform(.1, .7) * top[k]
        n = int(q.integers(5, 13))
        xs = x[k:k + n]
        L.poly([*zip(xs, y[k:k + n] + d * .25), (xs[-1] - 10, y[k] + d + 20), (xs[0] - 30, y[k] + d * .8)], mix(col, lit, q.uniform(.4, 1)))
    above = cv2.fillPoly(np.zeros_like(L.a), [np.int32([(0, H), *zip(x, y), (w, H)])], 1.)
    L.a = np.minimum(L.a, np.maximum(above, 0))


def lantern(L, x, y, r, col=(214, 52, 40)):
    L.line((x, y - r * 2.2), (x, y - r), (60, 40, 34), max(2, r * .1))
    L.oval(x, y, r, r * .86, col)
    L.oval(x, y, r * .5, r * .84, mix(col, (255, 196, 110), .55))
    for s in (-1, 1):
        L.poly([(x - r * .45, y + s * r * .78), (x + r * .45, y + s * r * .78), (x + r * .4, y + s * r), (x - r * .4, y + s * r)], (92, 58, 34))
    L.line((x, y + r), (x, y + r * 1.8), (222, 170, 80), max(2, r * .14))
    L.lamps.append((x, y, r * 3.4, (255, 150, 70)))


def roof(L, x, y, w, h, col, lit, curl=.12):
    """Mái ngói cong hai đầu."""
    u = np.linspace(-1, 1, 25)
    eave = [(x + k * w, y - curl * h * (abs(k) ** 5) * 5) for k in u]
    top = [(x + k * w * .60, y - h + h * .10 * (1 - abs(k) ** 3)) for k in u[::-1]]
    L.poly([*eave, *top], col)
    for k in np.linspace(-.96, .96, max(7, int(w / 17))):
        a, b = (x + k * w * .62, y - h * .90), (x + k * w * .97, y - curl * h * abs(k) ** 5 * 5)
        L.line(a, b, mix(col, (12, 12, 26), .35), 3)
        L.line((a[0] + 5, a[1]), (b[0] + 6, b[1]), lit, 2)
    L.line((x - w * .62, y - h), (x + w * .62, y - h), mix(col, (16, 14, 24), .45), h * .13)
    for a, b in zip(eave, eave[1:]):
        L.line(a, b, mix(col, (16, 14, 24), .5), h * .09)


def window(L, x, y, w, h, lit=(255, 206, 120), frame=(76, 48, 36)):
    L.poly([(x - w, y - h), (x + w, y - h), (x + w, y + h), (x - w, y + h)], frame)
    L.poly([(x - w * .82, y - h * .84), (x + w * .82, y - h * .84), (x + w * .82, y + h * .84), (x - w * .82, y + h * .84)], lit)
    for k in (-.4, 0, .4):
        L.line((x + k * w, y - h), (x + k * w, y + h), frame, max(2, w * .07))
    L.line((x - w, y), (x + w, y), frame, max(2, w * .07))
    L.lamps.append((x, y, max(w, h) * 2.4, (255, 176, 84)))


def hut(L, q, x, k, wall=(206, 172, 124), straw=(182, 140, 78)):
    """Nhà tranh vách đất."""
    w, h = 210 * k, 170 * k
    dark = mix(wall, (40, 26, 34), .35)
    L.poly([(x - w, BASE), (x - w, BASE - h), (x + w, BASE - h), (x + w, BASE)], wall)
    L.poly([(x + w * .35, BASE), (x + w * .35, BASE - h), (x + w, BASE - h), (x + w, BASE)], mix(wall, dark, .4))
    for t in (-1, -.42, .35, 1):
        L.line((x + t * w, BASE), (x + t * w, BASE - h), (104, 72, 48), 13 * k)
    d = -.05
    L.poly([(x + (d - .24) * w, BASE), (x + (d - .24) * w, BASE - h * .78), (x + (d + .24) * w, BASE - h * .78), (x + (d + .24) * w, BASE)], (72, 46, 34))
    window(L, x + w * .68, BASE - h * .55, 34 * k, 28 * k)
    top, over = BASE - h - 170 * k, w + 60 * k
    L.poly([(x - over, BASE - h + 26 * k), (x - w * .62, top), (x + w * .62, top), (x + over, BASE - h + 26 * k)], straw)
    for i in range(int(130 * k) + 40):  # cọng rơm
        u = q.uniform(-1, 1)
        v = q.uniform(0, 1)
        r = lambda v: (x + u * (w * .62 + (over - w * .62) * v), top + (BASE - h + 26 * k - top) * v)
        L.line(r(v * .8), r(min(1.06, v * .8 + .24)), mix(straw, (92, 60, 40) if q.random() < .5 else (244, 214, 140), q.uniform(.2, .6)), 3 * k)
    L.line((x - w * .66, top), (x + w * .66, top), mix(straw, (80, 52, 40), .5), 22 * k)


def tent(L, q, x, k, col):
    """Lều da thú, cọc chụm trên đỉnh."""
    w, h = 170 * k, 300 * k
    y1 = BASE - h
    for t in (-.10, .05, .16):
        L.line((x, y1 + 20 * k), (x + t * w * 2.4, y1 - 60 * k), (92, 64, 46), 8 * k)
    L.poly([(x - w, BASE), (x - w * .52, BASE - h * .52), (x, y1), (x + w * .52, BASE - h * .52), (x + w, BASE)], col)
    L.poly([(x + w * .14, BASE), (x + w * .06, BASE - h * .5), (x, y1), (x + w * .52, BASE - h * .52), (x + w, BASE)], mix(col, (30, 22, 40), .32))
    for v in (.24, .58):  # băng hoa văn
        a = w * (1 - v * .93)
        y = BASE - h * v
        L.poly([(x - a, y), (x + a, y), (x + a * .94, y - 22 * k), (x - a * .94, y - 22 * k)], mix(col, (150, 44, 36), .72))
        for t in np.linspace(-.85, .85, 9):
            L.poly([(x + t * a - 9 * k, y - 2), (x + t * a, y - 20 * k), (x + t * a + 9 * k, y - 2)], (236, 206, 150))
    L.poly([(x - w * .30, BASE), (x - w * .05, BASE - h * .44), (x + w * .16, BASE)], (48, 32, 34))


def torch(L, x, k):
    L.line((x, BASE), (x, BASE - 190 * k), (84, 56, 40), 11 * k)
    y = BASE - 200 * k
    L.poly([(x - 17 * k, y + 22 * k), (x + 17 * k, y + 22 * k), (x + 11 * k, y + 44 * k), (x - 11 * k, y + 44 * k)], (60, 46, 46))
    for col, r in (((238, 96, 34), 1.), ((255, 172, 60), .66), ((255, 240, 180), .34)):
        L.poly([(x - 19 * k * r, y + 20 * k), (x - 15 * k * r, y - 8 * k * r), (x + 3 * k, y - 48 * k * r), (x + 16 * k * r, y - 6 * k * r), (x + 18 * k * r, y + 20 * k)], col)
    L.lamps.append((x, y - 6 * k, 150 * k, (255, 146, 60)))


def banner(L, x, k, col):
    top = BASE - 360 * k
    L.line((x, BASE), (x, top), (82, 58, 46), 9 * k)
    L.line((x, top + 12 * k), (x + 92 * k, top + 12 * k), (82, 58, 46), 7 * k)
    L.poly([(x + 8 * k, top + 14 * k), (x + 88 * k, top + 14 * k), (x + 84 * k, top + 190 * k), (x + 48 * k, top + 164 * k), (x + 12 * k, top + 196 * k)], col)
    L.oval(x + 48 * k, top + 84 * k, 24 * k, 24 * k, mix(col, (255, 224, 150), .75))
    L.oval(x + 48 * k, top + 84 * k, 14 * k, 14 * k, col)


def pillar(L, x, r, col, y0=0):
    dark, lit = mix(col, (20, 6, 20), .45), mix(col, (255, 180, 120), .30)
    L.poly([(x - r, y0), (x + r, y0), (x + r, BASE), (x - r, BASE)], col)
    L.poly([(x - r * .72, y0), (x - r * .34, y0), (x - r * .34, BASE), (x - r * .72, BASE)], lit)
    L.poly([(x + r * .35, y0), (x + r, y0), (x + r, BASE), (x + r * .35, BASE)], dark)
    L.poly([(x - r * 1.5, BASE), (x - r * 1.2, BASE - r * .9), (x + r * 1.2, BASE - r * .9), (x + r * 1.5, BASE)], (112, 104, 112))
    for y in (BASE - r * 1.4, BASE - 900):
        L.poly([(x - r * 1.06, y), (x + r * 1.06, y), (x + r * 1.06, y - r * .5), (x - r * 1.06, y - r * .5)], (222, 172, 84))


def spike(L, q, x, r, tall, col, lit, down=False):
    """Nhũ đá: mọc lên hoặc rủ xuống."""
    u = np.linspace(0, 1, 9)
    wide = r * (1 - u) ** .8 * (1 + .18 * np.sin(u * 11 + x))
    y = u * tall if down else BASE - u * tall
    cx = x + np.sin(u * 3 + x) * r * .12
    L.poly([*zip(cx - wide, y), *zip((cx + wide)[::-1], y[::-1])], col)
    L.poly([*zip(cx - wide * .82, y), *zip((cx - wide * .3)[::-1], y[::-1])], lit)


def ground(A, main, light, dark, edge, kind="soil", seed=5):
    """Mặt đất riêng cho nơi không có cỏ: đất đá, cát, lát đá, sàn điện."""
    h, w = 900, 5200
    x = np.arange(w)
    rim = 150 + ((noise(1, w, 200, 4, seed)[0] - .5) * (34 if kind in ("soil", "sand") else 0))
    Y = np.mgrid[0:h, 0:w][0].astype(np.float32)
    dep = Y - rim[None]
    a = np.clip(dep, 0, 1)
    st = cv2.resize(noise(h, w // 12, 20, 4, seed + 1), (w, h))
    v = np.round(np.clip((st - .34) * 3, 0, 1) * 3) / 3 * (.55 if kind == "tile" else 1)
    c = rgb(*main) * (1 - v[..., None]) + rgb(*light) * v[..., None]
    c = np.ascontiguousarray(c)
    r = np.random.default_rng(seed)
    if kind in ("tile", "paved"):
        rows = [0, 26, 60, 104, 162, 238, 338, 470, 650, 760]
        for k, (y0, y1) in enumerate(zip(rows, rows[1:])):
            cv2.line(c, (0, 150 + y0), (w, 150 + y0), rgb(*dark).tolist(), 2 + k // 2, 16)
            size = 150 + 34 * k
            for gx in range(-size, w + size, size):
                gx += (k % 2) * size // 2 if kind == "paved" else 0
                cv2.line(c, (gx, 150 + y0), (gx + (12 if kind == "tile" else int(r.integers(-6, 6))), 150 + y1), rgb(*dark).tolist(), 2 + k // 3, 16)
                if kind == "paved" and r.random() < .3:
                    cv2.rectangle(c, (gx + 5, 153 + y0), (gx + size - 5, 147 + y1), (rgb(*mix(main, light, r.uniform(0, .8)))).tolist(), -1)
    else:
        for i in range(70 if kind == "soil" else 18):
            gx, gy, R = r.uniform(30, w - 30), 150 + r.choice([14, 150, 260, 380]) + r.uniform(0, 50), r.uniform(8, 34)
            t = np.linspace(0, 6.28, 9)[:-1]
            pts = np.stack([gx + np.cos(t) * R * r.uniform(.8, 1.2, 8), gy + np.sin(t) * R * .55], -1)
            cv2.fillPoly(c, [pts.astype(np.int32)], rgb(*dark).tolist(), 16)
            pts[:, 1] = np.minimum(pts[:, 1], gy - R * .06)
            cv2.fillPoly(c, [pts.astype(np.int32)], rgb(*mix(main, light, .9)).tolist(), 16)
    li = np.exp(-np.clip(dep, 0, None) / 12)[..., None] * .7
    c = c * (1 - li) + rgb(*edge) * li
    dk = np.clip((dep - 150) / 430, 0, 1)[..., None] * .75
    c = c * (1 - dk) + rgb(*mix(dark, (12, 12, 30), .5)) * dk
    return np.clip(c, 0, 255).astype(np.uint8), (a * 255).astype(np.uint8), (2600, 200), 1.0


def _sky(stops, clouds=(), sun=None, seed=200):
    return sky(stops, clouds, sun, seed), None, (1700, 1100), .06


DAY = [(0, (92, 150, 208)), (.4, (150, 198, 226)), (.66, (222, 232, 220)), (.733, (250, 240, 212)), (1, (250, 240, 212))]
DAY_CLOUDS = [(.55, (212, 222, 232), (255, 253, 246)), (.59, (232, 230, 226), (255, 255, 250))]


def _forest(A, q):
    far = grad(H, 3400, [(0, (120, 164, 120)), (.45, (188, 214, 150)), (.8, (236, 240, 190)), (1, (236, 240, 190))])
    Y, X = np.mgrid[0:H, 0:3400].astype(np.float32)
    far += np.exp(-np.hypot(X - 1900, Y - 620) / 460)[..., None] * rgb(46, 40, 30)
    a, b, c = Lay(), Lay(), Lay()
    for i in range(34):
        tree(a, q, (i + q.uniform(.1, .9)) * WIDE / 34, 34 * q.uniform(.7, 1.3), q.uniform(1050, 1450), (128, 152, 118), (150, 186, 126), .9)
    for i in range(15):
        tree(b, q, (i + q.uniform(.1, .9)) * WIDE / 15, 70 * q.uniform(.8, 1.2), q.uniform(1150, 1500), (100, 104, 80), (104, 150, 84), .9)
    for i in range(22):
        bush(b, q, q.uniform(0, WIDE), q.uniform(60, 120), (96, 142, 82))
    for i in range(7):
        tree(c, q, (i + q.uniform(.2, .8)) * WIDE / 7, 132 * q.uniform(.85, 1.15), 1620, (92, 74, 62), (70, 114, 66), .7)
    for i in range(16):
        bush(c, q, q.uniform(0, WIDE), q.uniform(50, 110), (64, 106, 60))
    return {"sky": (np.clip(far, 0, 255).astype(np.uint8), None, (1700, 1100), .06), "b1": a.done(.25, (222, 234, 184)), "b2": b.done(.5, (176, 200, 140)), "b3": c.done(.78),
            "gnd": (tone(A["gnd"][0], (.80, 1.04, .72), .1, (0, 6, 0)),) + A["gnd"][1:], "fg": (tone(A["fg"][0], (1, 1, 1), 0, (4, 24, 2)),) + A["fg"][1:]}, (a, b, c)


def _village(A, q):
    a, b, c = Lay(), Lay(), Lay()
    ridge(a, q, 470, (124, 160, 142), (166, 194, 150), 6, .9)
    ridge(a, q, 300, (120, 164, 110), (176, 204, 124), 8, .7)
    for i in range(9):
        x = (i + q.uniform(.2, .8)) * WIDE / 9
        hut(b, q, x, q.uniform(.44, .58), (188, 168, 132), (170, 142, 92))
        tree(b, q, x + 230, 26, q.uniform(260, 420), (112, 92, 70), (112, 156, 82), 1.2)
    for i in range(30):
        bush(b, q, q.uniform(0, WIDE), q.uniform(30, 60), (112, 152, 84))
    for i in range(5):
        x = (i + .5 + q.uniform(-.14, .14)) * WIDE / 5
        hut(c, q, x, q.uniform(.96, 1.12))
        tree(c, q, x + q.choice([-1, 1]) * 370, 46, q.uniform(520, 760), (104, 78, 60), (96, 140, 66), 1.5)
        for k in range(9):  # hàng rào tre
            fx = x + 250 + k * 34
            c.line((fx, BASE), (fx + 3, BASE - 92 - 10 * (k % 2)), (150, 122, 76), 9)
        for y in (34, 70):
            c.line((x + 240, BASE - y), (x + 535, BASE - y - 4), (168, 138, 88), 7)
    return {"sky": _sky(DAY, DAY_CLOUDS), "b1": a.done(.22, (228, 234, 206)), "b2": b.done(.5, (206, 216, 170), tall=200), "b3": c.done(.78),
            "gnd": (tone(A["gnd"][0], (1.08, 1.12, .84), .05, (6, 10, 0)),) + A["gnd"][1:], "fg": (tone(A["fg"][0], (1, 1, 1), 0, (18, 34, 6)),) + A["fg"][1:]}, (a, b, c)


def _shop(L, q, x, w, k, wall, tiles):
    floor = 250 * k
    dark = mix(wall, (40, 20, 30), .4)
    for lv in (0, 1):
        ww, y0 = w * (1 - .12 * lv), BASE - lv * (floor + 60 * k)
        L.poly([(x - ww, y0), (x - ww, y0 - floor), (x + ww, y0 - floor), (x + ww, y0)], wall)
        for t in np.linspace(-1, 1, 5):
            L.line((x + t * ww, y0), (x + t * ww, y0 - floor), (120, 44, 38), 15 * k)
        if lv:
            for t in (-.5, 0, .5):
                window(L, x + t * ww, y0 - floor * .5, 44 * k, 62 * k)
        else:
            L.poly([(x - ww * .46, y0), (x - ww * .46, y0 - floor * .80), (x + ww * .46, y0 - floor * .80), (x + ww * .46, y0)], dark)
            for s in (-1, 1):
                window(L, x + s * ww * .74, y0 - floor * .46, 36 * k, 58 * k)
        roof(L, x, y0 - floor + 12 * k, ww + 74 * k, 96 * k, tiles, mix(tiles, (190, 206, 226), .4))
    for s in (-1, 1):
        lantern(L, x + s * w * .52, BASE - floor + 66 * k, 27 * k)
    L.poly([(x - w * .3, BASE - floor * .98), (x + w * .3, BASE - floor * .98), (x + w * .3, BASE - floor * .80), (x - w * .3, BASE - floor * .80)], (74, 36, 32))
    L.line((x - w * .2, BASE - floor * .89), (x + w * .2, BASE - floor * .89), (226, 180, 96), 8 * k)


def _street(A, q):
    a, b, c = Lay(), Lay(), Lay()
    ridge(a, q, 380, (142, 160, 176), (180, 190, 190), 7, 1.)
    for i in range(5):  # tháp nhiều tầng ở xa
        x = (i + q.uniform(.2, .8)) * WIDE / 5
        for lv in range(5):
            w, y = 92 - 11 * lv, BASE - 250 - lv * 92
            a.poly([(x - w, y + 92), (x - w, y), (x + w, y), (x + w, y + 92)], (168, 140, 138))
            roof(a, x, y + 6, w + 34, 34, (116, 122, 142), (170, 178, 190))
        a.poly([(x - 96, BASE), (x - 96, BASE - 250), (x + 96, BASE - 250), (x + 96, BASE)], (160, 134, 134))
        a.line((x, BASE - 720), (x, BASE - 640), (150, 126, 110), 9)
    x = 0
    while x < WIDE + 200:
        w = q.uniform(150, 200)
        _shop(b, q, x + w, w, .72, mix((206, 176, 144), (170, 136, 116), q.random()), (92, 98, 116))
        x += 2 * w + 90
    for i in range(5):
        _shop(c, q, (i + .5) * WIDE / 5 + q.uniform(-70, 70), q.uniform(250, 290), 1.06, mix((198, 158, 120), (172, 122, 98), q.random()), (62, 66, 86))
    for i in range(5):  # dây đèn lồng vắt qua phố
        x0, y0 = i * WIDE / 5, BASE - 700
        P = [(x0 + t * WIDE / 5, y0 + 120 * 4 * t * (1 - t)) for t in np.linspace(0, 1, 13)]
        for p0, p1 in zip(P, P[1:]):
            c.line(p0, p1, (70, 48, 44), 4)
        for p0 in P[1:-1:2]:
            lantern(c, p0[0], p0[1] + 42, 20, (222, 74, 46))
    return {"sky": _sky(DAY, DAY_CLOUDS, None, 210), "b1": a.done(.22, (226, 224, 212)), "b2": b.done(.5, (206, 190, 170), tall=180), "b3": c.done(.78),
            "gnd": ground(A, (136, 126, 122), (172, 160, 148), (84, 76, 84), (214, 196, 168), "paved"), "fg": None}, (a, b, c)


def _camp(A, q):
    a, b, c = Lay(), Lay(), Lay()
    ridge(a, q, 620, (128, 142, 164), (188, 184, 186), 8, 1.5)
    ridge(a, q, 260, (118, 130, 112), (160, 164, 122), 9, .8)
    for i in range(16):
        tent(b, q, (i + q.uniform(.1, .9)) * WIDE / 16, q.uniform(.42, .58), mix((178, 152, 120), (150, 120, 104), q.random()))
    for i in range(6):
        torch(b, (i + q.uniform(.2, .8)) * WIDE / 6, .6)
    x = 0
    while x < WIDE:  # hàng rào cọc nhọn
        k = q.uniform(.9, 1.1)
        b.poly([(x - 9, BASE), (x - 9, BASE - 84 * k), (x, BASE - 108 * k), (x + 9, BASE - 84 * k), (x + 9, BASE)], mix((126, 94, 66), (92, 68, 54), q.random()))
        x += 21
    for i in range(6):
        x = (i + .5 + q.uniform(-.12, .12)) * WIDE / 6
        tent(c, q, x, q.uniform(1.0, 1.25), mix((190, 158, 116), (150, 110, 88), q.random()))
        banner(c, x + 290, 1.15, (142, 38, 40) if i % 2 else (44, 70, 112))
        torch(c, x - 290, 1.)
    return {"sky": _sky([(0, (112, 142, 180)), (.45, (170, 188, 204)), (.733, (238, 226, 200)), (1, (238, 226, 200))], DAY_CLOUDS, None, 220), "b1": a.done(.2, (224, 220, 206)),
            "b2": b.done(.5, (196, 186, 160), tall=160), "b3": c.done(.78), "gnd": ground(A, (138, 112, 84), (170, 142, 104), (92, 72, 60), (222, 190, 140)), "fg": (tone(A["fg"][0], (1, 1, 1), 0, (22, 18, 0)),) + A["fg"][1:]}, (a, b, c)


def _hall(A, q):
    far = grad(H, 3400, [(0, (34, 14, 20)), (.5, (92, 34, 32)), (.733, (150, 66, 44)), (1, (150, 66, 44))])
    a, b, c = Lay(), Lay(), Lay()
    a.poly([(0, 0), (WIDE, 0), (WIDE, H), (0, H)], (112, 42, 38))
    for i in range(11):  # vách gỗ có cửa sổ chạm
        x = (i + .5) * WIDE / 11
        a.poly([(x - 170, BASE - 120), (x - 170, BASE - 760), (x + 170, BASE - 760), (x + 170, BASE - 120)], (84, 28, 30))
        if i % 2:
            window(a, x, BASE - 460, 132, 250, (240, 176, 100), (66, 26, 26))
            for k in (-.5, .5):
                a.line((x - 132, BASE - 460 + k * 250), (x + 132, BASE - 460 + k * 250), (66, 26, 26), 9)
        else:  # tranh cuộn
            a.poly([(x - 96, BASE - 210), (x - 96, BASE - 700), (x + 96, BASE - 700), (x + 96, BASE - 210)], (216, 196, 156))
            for k in range(4):
                h0 = q.uniform(80, 230)
                m = x - 80 + k * 44
                a.poly([(m - 46, BASE - 240), (m, BASE - 240 - h0), (m + 46, BASE - 240)], mix((120, 128, 132), (176, 170, 150), k / 4))
            a.oval(x + 40, BASE - 620, 24, 24, (196, 60, 48))
    a.poly([(0, BASE - 800), (WIDE, BASE - 800), (WIDE, BASE - 850), (0, BASE - 850)], (206, 156, 74))
    a.poly([(0, BASE - 60), (WIDE, BASE - 60), (WIDE, H), (0, H)], (70, 26, 28))
    for i in range(10):
        x = (i + .5) * WIDE / 10
        pillar(b, x, 44, (158, 42, 38))
        lantern(b, x + WIDE / 20, 560, 58)
        b.line((x + WIDE / 20, 0), (x + WIDE / 20, 440), (70, 40, 34), 6)
    b.poly([(0, 0), (WIDE, 0), (WIDE, 210), (0, 210)], (88, 28, 32))
    for i in range(60):
        x = i * WIDE / 60
        b.poly([(x, 210), (x + 60, 210), (x + 30, 262)], (204, 154, 76))
    for i in range(4):
        x = (i + .5) * WIDE / 4
        pillar(c, x, 78, (142, 32, 34))
        for s in (-1, 1):  # màn che buông
            P = [(x + s * 78, 0), (x + s * 330, 0), (x + s * 250, 300), (x + s * 120, 620), (x + s * 84, 700)]
            c.poly(P, (128, 26, 40))
            c.poly([P[0], (x + s * 170, 0), (x + s * 140, 340), P[4]], (164, 44, 52))
    return {"sky": (np.clip(far, 0, 255).astype(np.uint8), None, (1700, 1100), .06), "b1": a.done(.3, None, .04), "b2": b.done(.5, None, .04), "b3": c.done(.78, None, .04),
            "gnd": ground(A, (104, 60, 54), (150, 92, 72), (62, 32, 36), (232, 176, 108), "tile"), "fg": None}, (a, b, c)


def _cave(A, q):
    far = grad(H, 3400, [(0, (10, 14, 28)), (.5, (24, 44, 66)), (.733, (54, 96, 116)), (1, (54, 96, 116))])
    Y, X = np.mgrid[0:H, 0:3400].astype(np.float32)
    far += np.exp(-np.hypot((X - 1700) / 1.6, Y - 820) / 330)[..., None] * rgb(40, 96, 110)
    a, b, c = Lay(), Lay(), Lay()
    for L, n, r, col, lit in ((a, 30, 90, (42, 66, 88), (70, 104, 124)), (b, 17, 130, (32, 46, 68), (58, 84, 106)), (c, 8, 190, (20, 28, 46), (40, 58, 80))):
        for i in range(n):
            for down in (True, False):
                x = (i + q.uniform(0, 1)) * WIDE / n
                spike(L, q, x, r * q.uniform(.6, 1.3), (q.uniform(420, 900) if down else q.uniform(90, 330 if L is not c else 200)), col, lit, down)
        L.poly([(0, 0), (WIDE, 0), (WIDE, 130), *((x, 130 + 60 * np.sin(x / 170) + 34 * np.sin(x / 61)) for x in range(WIDE, -1, -40))], col)
    for L, n, k in ((a, 12, .7), (b, 8, 1.)):  # cụm tinh thể phát sáng
        for i in range(n):
            x = (i + q.uniform(.1, .9)) * WIDE / n
            for m in range(5):
                t, h0 = (m - 2) * .28 + q.uniform(-.1, .1), q.uniform(70, 190) * k
                tip = (x + (m - 2) * 24 * k + np.sin(t) * h0, BASE - 30 - np.cos(t) * h0)
                root = x + (m - 2) * 24 * k
                L.poly([(root - 15 * k, BASE), (tip[0] - 12 * k, tip[1] + 28 * k), tip, (tip[0] + 12 * k, tip[1] + 28 * k), (root + 15 * k, BASE)], (84, 206, 220))
                L.poly([(root, BASE), tip, (tip[0] + 12 * k, tip[1] + 28 * k), (root + 15 * k, BASE)], (44, 140, 180))
            L.lamps.append((x, BASE - 80 * k, 300 * k, (70, 200, 230)))
    return {"sky": (np.clip(far, 0, 255).astype(np.uint8), None, (1700, 1100), .06), "b1": a.done(.25, (58, 104, 122)), "b2": b.done(.5), "b3": c.done(.78),
            "gnd": ground(A, (58, 70, 86), (92, 108, 122), (30, 38, 54), (138, 190, 200)), "fg": None}, (a, b, c)


def _cloudbank(L, q, y, r, col, n):
    for i in range(n):
        x, k = q.uniform(0, WIDE), r * q.uniform(.6, 1.3)
        yy = y + q.uniform(-.3, .8) * r
        L.oval(x, yy + k * .24, k * 1.7, k * .62, mix(col, (150, 168, 206), .32))
        L.oval(x, yy, k * 1.6, k * .58, col)
        L.oval(x - k * .3, yy - k * .16, k * .95, k * .34, mix(col, (255, 255, 252), .7))


def pine(L, q, x, k, col=(58, 98, 86)):
    """Thông già vặn mình trên vách đá."""
    side = q.choice([-1, 1])
    P = [np.array([x, BASE]), np.array([x + side * 34 * k, BASE - 150 * k]), np.array([x - side * 22 * k, BASE - 300 * k]), np.array([x + side * 60 * k, BASE - 460 * k])]
    for n, (a, b) in enumerate(zip(P, P[1:])):
        L.line(a, b, (78, 58, 54), (44 - 11 * n) * k)
        L.line(a - [7 * k, 0], b - [6 * k, 0], (120, 92, 76), (11 - 2 * n) * k)
    for p, s in ((P[1], -side), (P[2], side), (P[2], -side), (P[3], side), (P[3], -side)):
        e = p + [s * 150 * k, -26 * k]
        L.line(p, e, (78, 58, 54), 13 * k)
        for t in (.45, .8, 1.1):
            c = p + (e - p) * t
            L.oval(c[0], c[1] - 10 * k, 82 * k, 26 * k, mix(col, (20, 32, 50), .35))
            L.oval(c[0], c[1] - 22 * k, 74 * k, 21 * k, col)
            L.oval(c[0] - 14 * k, c[1] - 31 * k, 46 * k, 11 * k, mix(col, (222, 236, 170), .4))


def _peak(A, q):
    a, b, c = Lay(), Lay(), Lay()
    ridge(a, q, 760, (134, 152, 190), (206, 206, 214), 9, 2.1)
    _cloudbank(a, q, BASE - 210, 150, (238, 236, 240), 34)
    ridge(b, q, 470, (92, 116, 144), (164, 176, 180), 6, 2.1)
    for i in range(9):
        pine(b, q, (i + q.uniform(.1, .9)) * WIDE / 9, .52, (84, 126, 116))
    _cloudbank(b, q, BASE - 70, 120, (246, 243, 242), 46)
    for i in range(5):
        pine(c, q, (i + .5 + q.uniform(-.2, .2)) * WIDE / 5, 1.12)
    return {"sky": _sky([(0, (74, 128, 200)), (.45, (146, 190, 226)), (.7, (250, 226, 200)), (1, (255, 240, 220))], DAY_CLOUDS, (2300, 760, 96, (255, 250, 226), (80, 60, 26)), 230),
            "b1": a.done(.16, (246, 240, 240)), "b2": b.done(.42, (244, 242, 242), tall=240), "b3": c.done(.78),
            "gnd": (tone(A["gnd"][0], (.90, 1.02, 1.02), .35, (10, 14, 18)),) + A["gnd"][1:], "fg": (tone(A["fg"][0], (1, 1, 1), 0, (14, 30, 24)),) + A["fg"][1:]}, (a, b, c)


def _river(A, q):
    a, b, c = Lay(), Lay(), Lay()
    ridge(a, q, 900, (112, 136, 132), (170, 184, 156), 6, 1.2)
    for i in range(3):  # thác đổ từ vách núi
        x, w, top = (i + .5 + q.uniform(-.15, .15)) * WIDE / 3, q.uniform(60, 105), q.uniform(520, 660)
        a.poly([(x - w, BASE), (x - w * .72, BASE - top), (x + w * .72, BASE - top), (x + w * 1.1, BASE)], (196, 224, 236))
        for k in range(46):
            u, v = q.uniform(-1, 1), q.uniform(0, .86)
            L0, y0 = x + u * w * .72, BASE - top * (1 - v)
            a.line((L0, y0), (L0 + u * 12, min(BASE, y0 + q.uniform(50, 190))), (255, 255, 255) if q.random() < .6 else (142, 186, 212), q.uniform(3, 9))
        for k in range(26):
            a.oval(x + q.uniform(-2.2, 2.2) * w, BASE - q.uniform(20, 90), q.uniform(24, 60), q.uniform(14, 34), (238, 246, 248))
    for i in range(16):
        x = (i + q.uniform(.1, .9)) * WIDE / 16
        tree(b, q, x, 44 * q.uniform(.7, 1.2), q.uniform(420, 820), (98, 88, 74), (92, 148, 96), 1.4)
    b.poly([(0, BASE - 74), (WIDE, BASE - 74), (WIDE, H), (0, H)], (96, 164, 184))
    for i in range(420):  # mặt nước lấp lánh
        x, y = q.uniform(0, WIDE), BASE - q.uniform(0, 70)
        b.line((x, y), (x + q.uniform(30, 130), y), (208, 238, 240) if q.random() < .5 else (66, 128, 156), q.uniform(2, 5))
    for i in range(30):
        x, r = q.uniform(0, WIDE), q.uniform(24, 70)
        for L in (c,):
            L.oval(x, BASE - r * .1, r * 1.3, r * .7, (84, 88, 98))
            L.oval(x - r * .15, BASE - r * .28, r * 1.02, r * .46, (150, 156, 154))
    for i in range(150):  # lau sậy
        x, h0, t = q.uniform(0, WIDE), q.uniform(90, 230), q.uniform(-.2, .2)
        c.line((x, BASE), (x + t * h0, BASE - h0), (112, 146, 84), 5)
        if i % 3 == 0:
            c.oval(x + t * h0, BASE - h0, 8, 28, (176, 140, 92), np.degrees(t))
    for i in range(3):
        tree(c, q, (i + q.uniform(.2, .8)) * WIDE / 3, 92, 1200, (92, 74, 62), (74, 126, 76), 1.)
    return {"sky": _sky(DAY, DAY_CLOUDS, None, 240), "b1": a.done(.2, (214, 232, 232)), "b2": b.done(.5), "b3": c.done(.78),
            "gnd": (tone(A["gnd"][0], (.88, 1.10, .84), .1, (4, 10, 4)),) + A["gnd"][1:], "fg": (tone(A["fg"][0], (1, 1, 1), 0, (6, 28, 12)),) + A["fg"][1:]}, (a, b, c)


def _desert(A, q):
    a, b, c = Lay(), Lay(), Lay()
    for i in range(8):  # núi đá mặt bàn
        x, w, h0 = (i + q.uniform(.2, .8)) * WIDE / 8, q.uniform(120, 300), q.uniform(180, 460)
        a.poly([(x - w * 1.3, BASE), (x - w, BASE - h0 * .6), (x - w * .9, BASE - h0), (x + w * .86, BASE - h0 * 1.03), (x + w, BASE - h0 * .55), (x + w * 1.4, BASE)], (204, 142, 108))
        a.poly([(x - w * .9, BASE - h0), (x - w * .2, BASE - h0 * 1.01), (x - w * .4, BASE), (x - w * 1.3, BASE), (x - w, BASE - h0 * .6)], (234, 178, 132))
        for v in (.35, .62, .84):
            a.line((x - w, BASE - h0 * v), (x + w * .95, BASE - h0 * v), (184, 120, 96), 7)
    for L, h0, col, lit, n in ((b, 230, (222, 172, 112), (248, 212, 150), 7), (c, 150, (204, 148, 92), (240, 196, 130), 5)):
        for i in range(n):  # đụn cát: một mặt sáng một mặt tối
            x, w, y = (i + q.uniform(0, 1)) * WIDE / n, WIDE / n * q.uniform(.8, 1.2), h0 * q.uniform(.6, 1)
            u = np.linspace(-1, 1, 30)
            top = BASE - y * np.where(u < .2, ((u + 1) / 1.2) ** 1.5, ((1 - u) / .8) ** 1.1)
            L.poly([(x - w, H), *zip(x + u * w, top), (x + w, H)], lit)
            k = int(np.argmin(top))
            L.poly([(x + u[k] * w, top[k]), *zip(x + u[k:] * w, top[k:]), (x + w, H), (x + u[k] * w - w * .12, H)], mix(col, (150, 92, 78), .25))
    for i in range(6):
        tree(c, q, (i + q.uniform(.1, .9)) * WIDE / 6, 40, q.uniform(260, 420), (116, 84, 66), (0, 0, 0), bare=True)
    return {"sky": _sky([(0, (112, 150, 188)), (.4, (196, 196, 176)), (.66, (250, 218, 160)), (.733, (255, 232, 184)), (1, (255, 232, 184))], [(.63, (232, 214, 190), (255, 242, 216))], (1300, 560, 84, (255, 252, 232), (80, 56, 20)), 250),
            "b1": a.done(.2, (250, 222, 172)), "b2": b.done(.45, None, .04), "b3": c.done(.75, None, .04), "gnd": ground(A, (212, 160, 102), (238, 192, 128), (164, 112, 78), (255, 224, 164), "sand"), "fg": None}, (a, b, c)


PAINT = {"forest": _forest, "village": _village, "street": _street, "camp": _camp, "hall": _hall, "cave": _cave, "peak": _peak, "river": _river, "desert": _desert}
HOURS = {"dusk": ((.84, .64, .62), .22, (12, 2, 12)), "night": ((.28, .36, .52), .55, (0, 4, 12))}


def _glow(layer, L, strong):
    """Đèn, đuốc, cửa sổ sáng lên khi trời tối."""
    c, a, o, p = layer
    f = c.astype(np.float32)
    h, w = a.shape
    for x, y, r, col in L.lamps:
        x0, x1, y0, y1 = int(max(0, x - r)), int(min(w, x + r)), int(max(0, y - r)), int(min(h, y + r))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        g = np.clip(1 - np.hypot(X - x, Y - y) / r, 0, 1)[..., None]
        own = L.c[y0:y1, x0:x1]  # màu thật của ngọn đèn, chưa bị trời tối làm sẫm
        bright = np.clip((own.max(2, keepdims=True) - 190) / 40, 0, 1) * np.clip(g * 2.2, 0, 1)
        f[y0:y1, x0:x1] = f[y0:y1, x0:x1] * (1 - bright * strong) + own * bright * strong + g ** 2 * rgb(*col) * .55 * strong
    return np.clip(f, 0, 255).astype(np.uint8), a, o, p


def paint(place: str, hour=None) -> dict:
    N, lays = PAINT[place](build(), np.random.default_rng(sum(map(ord, place))))
    if place in INSIDE:
        return {**N, **{k: _glow(N[k], L, .8) for k, L in zip(("b1", "b2", "b3"), lays)}}
    if hour not in HOURS:
        return N
    m = HOURS[hour]
    far = _night_sky() if hour == "night" else sky(
        [(0, (58, 54, 100)), (.4, (138, 92, 128)), (.62, (224, 130, 108)), (.733, (252, 188, 124)), (1, (252, 188, 124))],
        [(.52, (104, 74, 110), (214, 130, 120)), (.56, (160, 96, 112), (246, 174, 132))])
    if place == "forest":
        far = cv2.GaussianBlur(far, (0, 0), 30)
    out = {k: None if v is None else (tone(v[0], *m),) + v[1:] for k, v in N.items()}
    out["sky"] = (far,) + N["sky"][1:]
    for k, L in zip(("b1", "b2", "b3"), lays):
        out[k] = _glow(out[k], L, 1. if hour == "night" else .6)
    return out
