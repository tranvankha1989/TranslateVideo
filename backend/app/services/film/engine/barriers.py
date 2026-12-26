"""Thứ bị đánh vỡ trong bước luyện tập, mở đường: tảng đá, cửa đá bịt lối, cây đổ chắn đường, màn sương trận."""
import cv2
import numpy as np

from .draw import RR, bgr, circ, line, poly
from .motion import HIP

KINDS = {"rock": "Tảng đá (luyện tập)", "door": "Cửa đá, đá lấp lối vào", "trees": "Cây đổ chắn đường", "fog": "Màn sương trận"}
FRONT = {"door": 95, "trees": 115}  # mặt trước cách tâm bao xa: người ra đòn đứng ngoài, không lấn vào vật
LEFTOVER = {"door": .55, "trees": .62, "rock": .5, "fog": 1.}


class Barrier:
    """Đóng vai người bị đánh với các hàm vẽ chiêu: có chỗ đứng, có điểm trúng đòn."""
    k = 1.0  # không có id: các hàm ra đòn dựa vào đó để biết đây là vật, không phải người

    def __init__(self, kind, place, side, x):
        self.kind, self.place, self.side, self.pos = kind if kind in KINDS else "rock", place, side, x
        self.hits, self.yk = [], []

    def x(self, q):
        return self.pos - self.side * FRONT.get(self.kind, 0)

    def f(self, q):
        return 1

    def at(self, q, hand=True):
        return np.array([[self.x(q), 110. if j != HIP else 70.] for j in range(14)])

    goc = at

    def draw(self, broke, hits):
        """Vẽ vật chắn; bị chém trúng thì có vết, tới lúc `broke` thì vỡ hoặc tan."""
        return {"rock": self._rock, "door": self._door, "trees": self._trees, "fog": self._fog}[self.kind](broke, hits)

    def _chips(self, f, at, s, cols, n=15, wide=150, high=150, size=(15, 25), seed=7):
        for k in range(n):
            r = RR[(k * 61 + seed) % 6000]
            vx, vy = (r[0] - .5) * 17, 5 + 12 * r[1]
            x0, y0, z = (r[2] - .5) * wide, 20 + high * r[3], size[0] + size[1] * r[4]
            fall = (vy + np.sqrt(vy * vy + 3.6 * max(1, y0 - z * .5))) / 1.8
            u = min(s, fall)
            o, w = np.array([x0 + vx * u, y0 + vy * u - .9 * u * u]), k + u * .3 * (1 if k % 2 else -1)
            pts = [o + z * (.65 + .5 * RR[k * 7 + m][0]) * np.array([np.cos(w + m * 1.05), np.sin(w + m * 1.05)]) for m in range(6)]
            poly(f, [at(p) for p in pts], cols[0])
            poly(f, [at(p) for p in pts[:4]], cols[1 if k % 2 else 2])

    def _rock(self, broke, hits):
        body = [(-104, -6), (-96, 74), (-60, 132), (-8, 168), (52, 150), (92, 92), (104, -6)]
        lit = [(-60, 132), (-8, 168), (52, 150), (22, 104), (-34, 92)]
        side = [(52, 150), (92, 92), (104, -6), (40, -6), (22, 104)]
        cols = bgr(120, 116, 124), bgr(164, 160, 164), bgr(82, 78, 92)

        def fx_(f, fx, v, q, i):
            at = lambda p: v.p(self.pos + p[0], p[1])
            if q < broke:
                for pts, c in ((body, cols[0]), (lit, cols[1]), (side, cols[2])):
                    poly(f, [at(p) for p in pts], c)
                for n, h in enumerate(hits):
                    if q >= h:
                        a, b = (((-70, 104), (-14, 86)), ((-52, 62), (8, 82)), ((-66, 34), (-4, 50)))[n % 3]
                        line(f, at(a), at(b), cols[2], 4 * v.z)
                return f
            self._chips(f, at, q - broke, cols)
            return f
        return fx_

    def _door(self, broke, hits):
        """Cửa hang có khung đá, bên trong tối; tấm đá bịt kín lối vào."""
        stone, lit, dark, ink = bgr(112, 108, 118), bgr(150, 146, 154), bgr(74, 70, 84), bgr(40, 38, 48)

        def fx_(f, fx, v, q, i):
            at = lambda p: v.p(self.pos + p[0] * self.side, p[1])
            arch = [(-150, -10), (-150, 250), (-96, 330), (20, 362), (150, 330), (210, 230), (210, -10)]
            hole = [(-92, 0), (-92, 214), (-50, 268), (22, 286), (92, 262), (128, 204), (128, 0)]
            poly(f, [at(p) for p in arch], stone)
            poly(f, [at(p) for p in ((-150, 250), (-96, 330), (20, 362), (150, 330), (92, 262), (22, 286), (-50, 268), (-92, 214))], lit)
            for a, b in zip(arch, arch[1:]):
                line(f, at(a), at(b), ink, 5 * v.z)
            for a, b in (((-150, 120), (-92, 110)), ((-96, 330), (-50, 268)), ((20, 362), (22, 286)), ((150, 330), (92, 262)), ((210, 120), (128, 112))):
                line(f, at(a), at(b), dark, 4 * v.z)
            poly(f, [at(p) for p in hole], bgr(16, 14, 22))
            if q < broke:
                slab = [(-88, 0), (-88, 210), (-48, 262), (22, 280), (88, 256), (122, 200), (122, 0)]
                poly(f, [at(p) for p in slab], bgr(132, 126, 132))
                poly(f, [at(p) for p in ((-88, 210), (-48, 262), (22, 280), (30, 240), (-40, 226))], lit)
                for a, b in (((-60, 40), (96, 52)), ((-70, 128), (100, 138)), ((10, 52), (4, 130))):
                    line(f, at(a), at(b), dark, 4 * v.z)
                for n, h in enumerate(hits):
                    if q >= h:
                        a, b, c = (((-60, 170), (-10, 150), (30, 176)), ((-50, 90), (0, 108), (46, 84)), ((-64, 40), (-14, 60), (20, 30)))[n % 3]
                        line(f, at(a), at(b), ink, 5 * v.z)
                        line(f, at(b), at(c), ink, 4 * v.z)
            else:
                self._chips(f, at, q - broke, (bgr(132, 126, 132), lit, dark), 24, 190, 230, (14, 26), 19)
            return f
        return fx_

    def _trees(self, broke, hits):
        """Mấy thân cây (rừng trúc thì là trúc) đổ chéo chắn ngang đường; trúng đòn thì đứt đôi văng ra hai bên."""
        bamboo = self.place == "bamboo"
        cols = (bgr(120, 150, 62), bgr(176, 196, 96), bgr(74, 100, 40)) if bamboo else (bgr(112, 76, 50), bgr(156, 112, 74), bgr(70, 46, 34))
        logs = [((-210, 6), (170, 214)), ((190, 4), (-160, 236)), ((-190, 70), (220, 96)), ((-120, 4), (96, 300)), ((-230, 24), (210, 34)), ((150, 8), (-40, 290))]

        def trunk(f, v, a, b, w, cut):
            d = (b - a) / (np.linalg.norm(b - a) + 1e-6)
            n = np.array([-d[1], d[0]])
            P = lambda o: v.p(*o)
            poly(f, [P(a + n * (w + 3)), P(b + n * (w + 3)), P(b - n * (w + 3)), P(a - n * (w + 3))], bgr(38, 40, 28))
            poly(f, [P(a + n * w), P(b + n * w), P(b - n * w), P(a - n * w)], cols[0])
            poly(f, [P(a + n * w), P(b + n * w), P(b + n * w * .3), P(a + n * w * .3)], cols[1])
            long = np.linalg.norm(b - a)
            for s in np.arange(34, long, 58 if bamboo else 90):
                o = a + d * s
                line(f, P(o + n * w), P(o - n * w), cols[2], (5 if bamboo else 3) * v.z)
            if cut:
                circ(f, P(b), w * .9 * v.z, bgr(228, 220, 160) if bamboo else bgr(214, 172, 118))
            elif bamboo:
                for k in range(5):  # chùm lá ở ngọn
                    g = np.arctan2(d[1], d[0]) + (k - 2) * .42
                    e = b + 74 * np.array([np.cos(g), np.sin(g)])
                    m = (b + e) / 2 + 9 * np.array([-np.sin(g), np.cos(g)])
                    poly(f, [P(b), P(m), P(e), P((b + e) / 2 - 9 * np.array([-np.sin(g), np.cos(g)]))], bgr(104, 142, 58))

        def fx_(f, fx, v, q, i):
            for n, (a, b) in enumerate(logs):
                a, b = (np.array([self.pos + p[0], float(p[1])]) for p in (a, b))
                w = 13 + 3 * (n % 2) + (0 if bamboo else 8)
                if q < broke:
                    shake = sum(np.exp(-(q - h) / 4) for h in hits if q >= h) * 4 * np.sin(q * 3 + n)
                    trunk(f, v, a + [shake, 0], b + [shake, 0], w, False)
                    continue
                s = min(q - broke, 26)
                m = (a + b) / 2
                for half, (p, o) in enumerate(((a, m), (b, m))):  # mỗi nửa văng về phía của nó, xoay rồi nằm xuống đất
                    way = 1 if p[0] > self.pos else -1
                    c = (p + o) / 2
                    g = way * (.045 + .02 * RR[n * 9 + half][0]) * s
                    r = np.array([[np.cos(g), np.sin(g)], [-np.sin(g), np.cos(g)]])
                    c2 = c + [way * (5 + 5 * RR[n * 5 + half][1]) * s, 0]
                    long = np.linalg.norm(o - p) / 2
                    rest_ = w + 4 + 8 * (n % 3)
                    c2[1] = max(rest_, c[1] + (7 + 5 * RR[n * 3 + half][2]) * s - .9 * s * s)
                    flat = min(1., s / 20)
                    e = r @ ((o - p) / 2)
                    e = e * (1 - flat) + np.array([-way * long, 0]) * flat
                    trunk(f, v, c2 - e, c2 + e, w, True)
            if q >= broke:
                self._chips(f, lambda p: v.p(self.pos + p[0], p[1]), q - broke, cols, 16, 220, 170, (5, 10), 31)
            return f
        return fx_

    def _fog(self, broke, hits):
        """Bức tường sương cuộn; trúng chiêu thì bị xé đôi, dạt sang hai bên, lộ ra lối đi sáng."""
        def fx_(f, fx, v, q, i):
            s = max(0., q - broke)
            if s > 46:
                return f
            ov = np.zeros(f.shape[:2], np.uint8)
            gone = 1 - s / 46
            for k in range(58):
                r = RR[(k * 37 + 5) % 6000]
                x, y = (r[0] - .5) * 380, 430 * r[1] ** 1.1
                x += 16 * np.sin(q * .05 + k) + (1 if x >= 0 else -1) * 15 * s * (1 - s / 110) * (.6 + r[2])
                y += 10 * np.sin(q * .07 + 2 * k) + 1.2 * s
                size = (46 + 52 * r[3]) * (1 + s * .012) * v.z
                c = v.p(self.pos + x, y)
                cv2.circle(ov, (int(c[0]), int(c[1])), int(size), int((150 + 80 * r[4]) * gone), -1, cv2.LINE_AA)
            small = cv2.GaussianBlur(cv2.resize(ov, (f.shape[1] // 4, f.shape[0] // 4), interpolation=cv2.INTER_AREA), (0, 0), 9 * max(.6, v.z))
            from .draw import over
            f = over(f, (238, 236, 230), cv2.resize(small, (f.shape[1], f.shape[0])))
            if q >= broke:
                c = np.array(v.p(self.pos, 150)) / 2
                from .stage import quang
                quang(fx, c, 330 * v.z, (.5 * gone, .62 * gone, .7 * gone))
            return f
        return fx_
