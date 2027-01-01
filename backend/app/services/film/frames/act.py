"""Diễn trận đánh và chiêu thức: người có khớp (rig.py) đặt trên tranh nơi đó, hiệu ứng vẽ bằng brush.py. Không cần GPU.

Trong file này người ra đòn luôn đứng bên trái; nếu trong phim người đó đứng bên phải thì cả hình được lật lại ở bước cuối.
"""
import copy
import math
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from ..engine.deep import _star
from . import moves, rig
from .brush import ORANGE, WHITE, Brush, arc, debris, dust, mix, vivid

ease = lambda t: (lambda t: t * t * (3 - 2 * t))(min(1., max(0., t)))
out = lambda t: 1 - (1 - min(1., max(0., t))) ** 3


def _read(path: str):
    image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"Không đọc được hình {Path(path).name}")
    return image


# ── Sân khấu ────────────────────────────────────────────────────────────────
class Stage:
    def __init__(self, act: dict, wide: bool, me=None, foe=None, place=None, foot=None):
        """me, foe, place: đã có sẵn người và hình nền (BGR) thì đưa vào, không thì đọc theo act."""
        self.act = act
        self.W, self.H = (1280, 720) if wide else (720, 1280)
        W, H = self.W, self.H
        many = act["kind"] in ("mob", "clash")
        self.tall = H * ((.5 if wide else .325) if many else .62 if wide else .39)       # chiều cao người; đông người thì lùi máy ra
        self.edge = .18, .82                         # không ai lùi quá mép này
        self.size = 1.                               # hàng phía sau nhỏ hơn, xem row()
        self.k = self.tall / 540
        self.G = H * (min(foot, .95) if foot else .93 if wide else .86)  # mặt đất
        self.L, self.R = (W * .30, W * .70) if wide else (W * .20, W * .79) if act["kind"] == "special" and not act["final"] else (W * .25, W * .72)  # tung chiêu từ xa thì mũi vũ khí không được chạm vào người
        self.col, self.foe_col = vivid(act["colour"]), vivid(act["foe_colour"])
        self.me = rig.Rig(*me, self.tall) if me else rig.of(act["me"], self.tall)
        self.foe = rig.Rig(*foe, self.tall) if foe else rig.of(act["foe"], self.tall)
        self.flip = not act["left"]
        # đứng xa nhau vừa tầm vũ khí: mũi kiếm chỉ chạm tới người chứ không đâm lút qua
        self.near = [min(max(236 * self.k, f.tip("strike")[0] - 70 * self.k), W * (.42 if wide else .5)) for f in (self.me, self.foe)]
        image = place if place is not None else _read(act["place"])
        if place is None:
            image = image[:, :image.shape[1] - _star(image)]  # dấu của Gemini
        s = max(W / image.shape[1], H / image.shape[0])
        image = cv2.resize(image, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        x, y = (image.shape[1] - W) // 2, (image.shape[0] - H) // 2
        image = image[y:y + H, x:x + W]
        self.place = (image[:, ::-1] if self.flip else image).astype(np.float32)
        rnd, cloud = np.random.RandomState(act["seed"] % 9973), np.zeros((160, 180), np.float32)
        for q in range(5):
            cloud += cv2.resize(rnd.rand(4 * 2 ** q, 3 * 2 ** q + 1).astype(np.float32), (180, 160), interpolation=cv2.INTER_CUBIC) / 2 ** q
        cloud = (cloud - cloud.min()) / (cloud.max() - cloud.min())
        self.cloud = cv2.resize(cloud, (W * 2, H), interpolation=cv2.INTER_CUBIC)
        self.down = np.linspace(0, 1, H)[:, None].astype(np.float32)

    def row(self, up: float, size: float):
        """Cùng sân khấu nhưng ở hàng phía sau: chân đứng cao hơn trên tranh, người nhỏ lại."""
        st = copy.copy(self)
        st.G, st.size, st.k, st.tall = self.G - up * (.35 if self.W > self.H else 1), size, self.k * size, self.tall * size
        st.near = [x * size for x in self.near]
        return st

    def pen(self) -> Brush:
        return Brush(self.W, self.H)

    def ground(self, t: float, dark: float, flash=0.):
        """Tranh nơi đó, tối dần khi gom lực; ngoài trời thì mây giông kéo tới."""
        o = self.place * (1 - dark + dark * np.array([.72, .52, .44], np.float32))
        if dark > .5 and not self.act["inside"]:
            x = int(t * 1.6) % self.W
            m = self.cloud[:, x:x + self.W]
            k = (np.clip((m - .38) * 2.1, 0, 1) * np.clip(1.25 - self.down * 2.3, 0, 1) * (dark - .5) * 1.5)[..., None]
            o = o * (1 - k) + (np.array([74, 52, 44], np.float32) + (m[..., None] - .5) * 70 + flash * np.array([120, 95, 60], np.float32)) * k
        return o

    def person(self, o, who, pose, x: float, S: Brush | None = None, *, left=True, lift=0., tilt=0., alpha=1., glow=0., col=None, ghost=0., blur=0., shadow=True, clock=None):
        """Đặt một người. pose: tên dáng, hoặc dáng của mấy nhịp vừa qua để chuyển cho mượt. left: đứng bên trái, mặt quay sang phải. lift: nhấc khỏi đất."""
        sprite = who.figure((pose,) if isinstance(pose, str) else pose, *_alive(clock))
        z, side = who.scale * self.size, 1 if left else -1
        c, s = math.cos(tilt) * z, math.sin(tilt) * z
        y = self.G - lift
        M = np.float32([[c * side, -s * side, x - side * (c * who.mid - s * who.feet)], [s, c, y - s * who.mid - c * who.feet]])
        if shadow and alpha > .3:
            m = np.zeros((self.H, self.W), np.float32)
            thin = max(.35, 1 - lift / (self.tall * .8))
            cv2.ellipse(m, (int(x), int(self.G) - 2), (int(76 * self.k * thin), int(11 * self.k)), 0, 0, 360, 1, -1, cv2.LINE_AA)
            m = cv2.GaussianBlur(m, (0, 0), 5)[..., None] * .42 * alpha * thin
            o = o * (1 - m)
        q = cv2.warpAffine(sprite, M, (self.W, self.H), flags=cv2.INTER_LINEAR)
        if blur > 1:
            q = cv2.blur(q, (int(blur), 1))
        whole, col = o, np.array(col or self.col, np.float32)
        if not glow:  # không có quầng sáng thì chỉ cần tính đúng khung chữ nhật quanh người
            bx, by, bw, bh = cv2.boundingRect((q[..., 3] > .002).astype(np.uint8))
            if not bw:
                return o
            box = slice(by, by + bh), slice(bx, bx + bw)
            q, o = q[box], o[box]
        a, rgb = np.clip(q[..., 3:], 0, 1), q[..., :3]
        if ghost:
            rgb = rgb * (1 - ghost) + (rgb.mean(2, keepdims=True) * (col / 255 * .8 + .35) + a * col * .35) * ghost
        if glow:
            d = cv2.resize(a[..., 0], (self.W // 4, self.H // 4), interpolation=cv2.INTER_AREA)
            e = cv2.resize(cv2.GaussianBlur(d, (0, 0), 2.2) * .9 + cv2.GaussianBlur(d, (0, 0), 7) * .7, (self.W, self.H))[..., None] * glow * alpha
            o = o * (1 - np.clip(e, 0, 1) * .35)
            o = 255 - (255 - np.clip(o, 0, 255)) * (255 - np.clip(e * col, 0, 255)) / 255
            rim = np.clip(a - cv2.erode(a[..., 0], np.ones((5, 5)))[..., None], 0, 1) * .5 * glow
            rgb = rgb * (1 - rim) + rim * a * (col * .5 + 127)
        o = o * (1 - a * alpha) + rgb * alpha
        if glow:
            return o
        whole = whole.copy()
        whole[box] = o
        return whole

    def spirit(self, o, S: Brush, pose: str, x: float, k: float, rise: float):
        """Linh ảnh khổng lồ sau lưng: chỉ có đường nét phát sáng, thân trong suốt."""
        who = self.me
        z = who.scale * (1.42 if self.W > self.H else 1.9)
        M = np.float32([[z, 0, x - z * who.mid], [0, z, self.G + 14 + rise - z * who.feet]])
        q = cv2.warpAffine(who.figure((pose,) if isinstance(pose, str) else pose), M, (self.W, self.H))
        a = np.clip(q[..., 3], 0, 1)
        g = cv2.GaussianBlur(q[..., :3].mean(2), (0, 0), 1.6)
        e = np.clip(np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)) / 110 - .12, 0, 1) * a
        e = np.clip(e * 1.1 + cv2.morphologyEx(a, cv2.MORPH_GRADIENT, np.ones((5, 5))) * .9, 0, 1)
        fade, col = np.clip(1.08 - (self.down - .6) * 2.4, .12, 1) * k, np.array(self.col, np.float32)
        body, l = (a[..., None] * fade[..., None]), (e * fade)[..., None]
        o = o * (1 - body * .3) + body * col * .3
        d = cv2.resize(l, (self.W // 4, self.H // 4), interpolation=cv2.INTER_AREA)[..., None]
        S.glow, S.used = np.maximum(S.glow, np.clip(d * 1.6, 0, 1) * col), True
        return o * (1 - l) + l * np.array(mix(self.col, WHITE, .7), np.float32)

    # ── Chất liệu của hệ ────────────────────────────────────────────────────
    def spray(self, S: Brush, x, y, t, seed, col, R, k=1.):
        """Hạt văng theo hệ: tàn lửa, mảnh băng, giọt nước, tia điện, gió, đá."""
        if not 0 <= t < 18:
            return
        el, r, f = self.act["element"], random.Random(seed), (1 - t / 18) * k
        for q in range(4 if el in ("lightning", "light") else 13):
            g, v = r.uniform(0, 6.283), R * r.uniform(.4, 1.3) * out((t + 1) / 9)
            px, py = x + math.cos(g) * v, y + math.sin(g) * v
            if el in ("lightning", "light"):
                S.bolt((x + math.cos(g) * R * .3, y + math.sin(g) * R * .3), (px, py), seed * 31 + q + int(t) // 2, col, 3.2 * f + .6, f, 2)
            elif el == "ice":
                l, h = r.uniform(10, 24) * f, r.uniform(0, 6)
                e, n = np.array([math.cos(h), math.sin(h)]) * l, np.array([-math.sin(h), math.cos(h)]) * l * .3
                S.shard([(px, py) + e, (px, py) + n, (px, py) - e, (px, py) - n], col, f)
            elif el in ("fire", "dark"):  # lưỡi lửa liếm lên
                h = r.uniform(26, 70) * f
                S.slash(np.stack([px + 9 * np.sin(np.linspace(0, 3.4, 14) + q), np.linspace(py, py - h - 6, 14)], 1), 13 * f + 2, col, f, q, 0, 1.2)
            elif el in ("water", "poison"):
                py += t * t * .5
                S.fill(arc(px, py, 5 * f + 1.5, 7 * f + 2, 0, 6.283, 0, 14), mix(col, WHITE, .35), f)
                S.halo(px, py, 16, col, f * .5)
            else:
                S.line(arc(px, py, 26 * f + 4, 12 * f + 2, g, g + 2.4, g, 14), col, 2.4 * f + .6, f)

    def aura(self, back: Brush, front: Brush, x, t, k, col, big=1.):
        """Dải sáng xoáy quanh người: nửa sau lưng, nửa trước mặt."""
        if k <= .04:
            return
        for q in range(3):
            a, y = t * .42 + q * 2.1, self.G - (45 + 110 * q) * self.k
            rx, ry = (150 - 22 * q) * self.k * big, (40 - 6 * q) * self.k * big
            back.slash(arc(x, y, rx, ry, a, a + 2.4, -.05), 17 * self.k, col, .75 * k, q, 4)
            front.slash(arc(x, y, rx, ry, (a + math.pi) % math.pi, (a + math.pi) % math.pi + 1.4, -.05), 14 * self.k, col, .7 * k, q + 4, 3)


# ── Chiêu thức ──────────────────────────────────────────────────────────────
def _guard(st: Stage, S: Brush, x, y, u, col, go=1):
    """Đỡ được chiêu: màn chắn cong trước người và tia lửa cam."""
    if 0 <= u < 14:
        f = 1 - u / 14
        S.slash((arc(26 * st.k, 0, 95 * st.k, 190 * st.k, math.pi * .62, math.pi * 1.38)) * [go, 1] + [x, y], 26 * f * st.k + 2, col, f, 4, 6)
        S.burst(x - go * 62 * st.k, y, u, 11, ORANGE, 95 * st.k, 5, core=(150, 225, 255))


def _path(st, S, back, t, m, x0, xf, o):
    """Vẽ chính chiêu thức từ lúc tung tới lúc tan. S vẽ trước mọi người, back vẽ sau lưng."""
    act, k, col, G = st.act, st.k, st.col, st.G
    move, hit, rel = act["move"], m["hit"], m["release"]
    q, u, y = (t - rel) / (hit - rel), t - hit, G - 260 * k
    r = random.Random(int(t) // 2)
    lasts = moves.LASTS.get(move, 0)
    left = 1 - ease((u - lasts) / 7) if lasts else 1 - max(0, u) / 6  # chiêu tan dần sau khi hết
    if q < 0 or left <= 0:
        return o
    hx = x0 + 110 * k  # chỗ chiêu rời tay
    if move == "slash":
        for tail, w, f in ((0, 62, 1), (48, 27, .75), (92, 14, .5)):
            if q <= 1.05:
                x = hx + (xf - 50 * k - hx) * min(1, q) - tail * k
                S.slash(arc(x - 115 * k, y, 120 * k, (232 - tail * .8) * k, -1.3, 1.3), w * k, col, f, int(t) + tail, 8 if not tail else 3, .75)
    elif move == "beam":
        x1 = hx + (xf - hx) * out(q * 1.3)
        wide = (46 + 7 * math.sin(t * 1.9)) * k * left
        for f, c in ((1.25, mix(col, (0, 0, 0), .3)), (1, col), (.66, mix(col, WHITE, .5)), (.34, WHITE)):
            S.fill([(hx, y - wide * f * .35), (hx + 60 * k, y - wide * f), (x1, y - wide * f), (x1 + 26 * k * f, y), (x1, y + wide * f), (hx + 60 * k, y + wide * f), (hx, y + wide * f * .35)], c, left * (.5 if f > 1 else .9))
        S.shine([(hx, y), (x1, y)], col, left, 44)
        S.halo((hx + x1) / 2, y, abs(x1 - hx) * .7, col, .55 * left)
        for j in range(9):
            yy, xx = y + r.uniform(-1.5, 1.5) * wide, r.uniform(hx, max(hx + 1, x1))
            S.line([(xx, yy), (min(x1, xx + r.uniform(50, 130) * k), yy)], col, 2.4, .8 * left)
        S.burst(hx, y, int(t) % 3, 6, col, 50 * k * left + 2, int(t) // 3, ring=False)
    elif move == "bolt":
        for j in range(4):
            if q >= 1 or j < 2:
                S.bolt((hx, y - 30 * k), (hx + (xf - hx) * min(1, out(q * 1.4)), y + r.uniform(-90, 90) * k), int(t) // 2 * 9 + j, col, (6 - j) * k, left, 4, .13)
    elif move == "ball":
        if q <= 1:
            x, yy, R = hx + (xf - hx) * q ** 1.4, G - (430 - 170 * q ** 1.2) * k, 62 * k
            S.halo(x, yy, R * 2.6, col, .95)
            for f, c in ((1.18, mix(col, (0, 0, 0), .3)), (1, col), (.72, mix(col, WHITE, .45)), (.42, WHITE)):
                S.fill(arc(x + (1 - f) * R * .3, yy - (1 - f) * R * .2, R * f * (1 + .05 * math.sin(t * 2)), R * f, 0, 6.283), c, 1 if f <= 1 else .5)
            for j in range(3):
                S.slash(arc(x, yy, R * 1.35, R * .5, t * .9 + j * 2, t * .9 + j * 2 + 2.2, j - .8), 11 * k, col, .85, j, 2)
            for j in range(6):
                a = r.uniform(-.5, .5)
                S.slash(np.stack([np.linspace(x - R * .5, x - R * (2 + r.random() * 1.6), 16), yy + a * R + np.sin(np.linspace(0, 3, 16) + j) * 8], 1), 14 * k, col, .7, j, 1)
    elif move == "sky":
        top = st.H * -.05
        w = 70 * k * (out(q) if q < 1 else left)
        yy = G * min(1, out(q * 1.2))
        S.halo(xf, yy * .6, st.H * .35, col, .5 * left)
        for f, c in ((1, col), (.68, mix(col, WHITE, .5)), (.36, WHITE)):
            S.fill([(xf - w * f * .7, top), (xf + w * f * .7, top), (xf + w * f * .5, yy - 90 * k), (xf + w * f, yy), (xf - w * f, yy), (xf - w * f * .5, yy - 90 * k)], c, .55 if f == 1 else .9)
        for j in range(3):
            S.bolt((xf + r.uniform(-160, 160) * k, 0), (xf + r.uniform(-20, 20) * k, yy), int(t) // 2 * 5 + j, col, 4 * k, .8 * left, 3)
    elif move == "rain":
        for j in range(64):
            g = random.Random(j)
            life = (t - rel - g.uniform(0, 16)) / 9
            life = life % 1.25 if life > 0 and u < lasts - 7 else life
            if not 0 < life < 1:
                continue
            x1, y1 = xf + g.uniform(-190, 170) * k, G - g.uniform(-14, 30) * k
            hit_him = abs(x1 - xf) < 62 * k
            y1 = G - g.uniform(270, 420) * k if hit_him else y1
            y0 = -60 - g.uniform(0, 260)
            yy, slope = y0 + (y1 - y0) * life ** 1.1, .16
            xx, l = x1 - (y1 - yy) * slope, g.uniform(46, 110) * k
            S.slash(np.stack([np.linspace(xx - l * slope, xx, 10), np.linspace(yy - l, yy, 10)], 1), g.uniform(7, 13) * k, col, .95, j, 0, .7, 2)
            if life > .86:
                S.ring(x1, y1, 26 * k * (life - .8) * 5, 8 * k * (life - .8) * 5, col, 2.2, .8)
        S.halo(xf, -40, 420 * k, col, .5 * left)
    elif move == "spikes":
        n = 9
        for j in range(n):
            x, up = hx + (xf + 26 * k - hx) * j / (n - 1), out((q * 1.1 - j / n) * 4.5) * left
            if up > .02:
                h, lean = (70 + 190 * (j / (n - 1)) ** 1.5) * k * up, 22 * k
                for s, hh in ((-17, .62), (15, .74), (0, 1)):
                    bx = x + s * k
                    tri = [(bx - 17 * k, G + 8), (bx + lean * hh, G - h * hh), (bx + 17 * k, G + 8)]
                    S.shine([*tri, tri[0]], col, .8, 8)
                    S.fill(tri, mix(col, (20, 20, 20), .45), 1)
                    S.fill([tri[0], tri[1], (bx - 3 * k, G + 8)], mix(col, WHITE, .5), 1)
                    S.fill([tri[1], (bx - 3 * k, G + 8), (bx + 4 * k, G + 8)], WHITE, .9)
                if not j % 2:
                    o = dust(o, x, G + 4, (q * 1.1 - j / n) * (hit - rel), j, 1, 5, .8 * k)
    elif move == "tornado":
        x = hx + (xf - hx) * min(1, q) ** .8
        for j in range(12):
            h, w = j / 11, (46 + 120 * (j / 11) ** 1.3) * k
            a = t * (.95 - .3 * h) + j * .8
            xx, yy = x + math.sin(t * .35 + h * 3) * 16 * k * h, G - 10 - 470 * k * h
            (back if j % 2 else S).slash(arc(xx, yy, w, w * .27, a % 6.283, a % 6.283 + 3.5, .05), (15 + 9 * h) * k, col, .85 * left, j, 4)
        for j in range(8):
            a, h = t * .6 + j * .785, r.random()
            S.line(arc(x, G - 460 * k * h, (90 + 110 * h) * k, 30 * k, a, a + .5), col, 2.4, .8 * left)
        o = dust(o, x, G + 4, t % 8, int(t) // 8, 0, 8, 1.1 * k)
    elif move == "wave":
        if q <= 1.2:
            x, g = hx + (xf - hx) * min(1.1, q), .55 + .6 * min(1, q)
            for tail, w, f in ((0, 54, 1), (62, 40, .85), (120, 26, .6)):
                xx, hh = x - tail * k, (400 - tail * .9) * k * g
                p = np.linspace(0, 1, 40)
                S.slash(np.stack([xx - 190 * k * g + 250 * k * g * p ** .6 + 170 * k * g * np.maximum(0, p - .7), G + 8 - hh * np.sin(p * 2.35) ** 1.1], 1), w * 1.7 * k * g, col, f, tail + int(t), 7 if not tail else 3, .7)
            for j in range(7):
                S.fill(arc(x + r.uniform(-60, 120) * k, G - r.uniform(20, 290) * k * g, 5 * k, 6 * k, 0, 6.283, 0, 12), mix(col, WHITE, .5), .9)
            o = dust(o, x - 40 * k, G + 4, t % 5, int(t) // 5, -1, 8, k)
    elif move == "bind":
        up = min(1, q) * left
        for j in range(4):
            a = j * 1.5708 + .6
            x, yy = xf + math.cos(a) * 118 * k, G + math.sin(a) * 20 * k
            h = (330 + 40 * (j % 2)) * k * out(q * 1.3 - j * .08) * left
            pen = S if math.sin(a) > 0 else back
            tip = (xf + math.cos(a) * 58 * k, yy - h)
            pen.shine([(x, yy), tip], col, .9, 18)
            pen.fill([(x - 20 * k, yy), tip, (x + 20 * k, yy)], mix(col, (25, 25, 25), .4), 1)
            pen.fill([(x - 20 * k, yy), tip, (x - 4 * k, yy)], mix(col, WHITE, .5), 1)
        for j in range(3):
            S.ring(xf, G - (90 + 100 * j) * k, 88 * k, 24 * k, col, 6 * k, up * .95, .08 * (-1) ** j)
        S.ring(xf, G + 3, 165 * k, 34 * k, col, 6 * k, up)
    elif move == "array":
        spin, R = t * .06, 210 * k * out((t - rel + 8) / 12)
        for f, w in ((1, 7), (.84, 3), (.5, 4)):
            back.ring(xf, G + 4, R * f, R * f * .24, col, w * k, left)
        for j in range(6):
            a, b = spin + j * 1.0472, spin + j * 1.0472 + 2.0944
            back.line([(xf + math.cos(a) * R * .84, G + 4 + math.sin(a) * R * .2), (xf + math.cos(b) * R * .84, G + 4 + math.sin(b) * R * .2)], col, 2.6, left)
        for j in range(8):
            wait = (t - rel - 4 - j * 1.6) / 6
            fly = (t - hit - (j % 3) * 7) / 4
            if wait <= 0 or fly >= 1:
                continue
            a = j * .785 + .4
            x, yy = xf + math.cos(a) * 140 * k, G - (330 + 130 * abs(math.sin(j * 2.1))) * k - 60 * k * (1 - out(wait))
            tx, ty = xf + math.cos(a) * 12 * k, G - 240 * k
            f = max(0, fly) ** 1.5
            _sword(S, x + (tx - x) * f, yy + (ty - yy) * f, math.atan2(ty - yy, tx - x), 60 * k, col, min(1, wait), trail=fly > 0)
    elif move == "drop":
        yy = -300 * k + (G + 300 * k) * min(1, q) ** 1.8 if q < 1 else G
        _sword(S, xf, yy - 230 * k, math.pi / 2, 260 * k, col, left, trail=q < 1)
        back.ring(xf, G + 3, 170 * k * min(1, q + .2), 36 * k * min(1, q + .2), col, 5 * k, left)
    elif move == "summon":
        f = min(1, q)
        o = st.spirit(o, back, "strike" if q > .35 else "windup", x0 - 10 * k + (xf - x0 - 60 * k) * out(q) * .55, left * .95, 0)
        if q > .45:
            z = -1.9 + 3 * min(1, (q - .45) / .55)
            S.slash(arc((x0 + xf) / 2 - 30 * k, G - 300 * k, 300 * k, 330 * k, max(-1.9, z - 1.6), z, n=70), 70 * k, col, left, 3, 9, .9, .9)
    return o


def _sword(S: Brush, x, y, g, l, col, k, trail=False):
    """Kiếm ánh sáng, mũi chỉ theo hướng g."""
    d = np.array([math.cos(g), math.sin(g)])
    n, c = np.array([-d[1], d[0]]), np.array([x, y])
    at = lambda a, b: c + d * a * l + n * b * l
    if trail:
        S.slash([at(-3.8 * z, 0) for z in np.linspace(1, .1, 20)], .34 * l, col, .85 * k, 1, 4)
    S.shine([at(-1, 0), at(1.1, 0)], col, k, 16)
    S.fill([at(-.75, -.12), at(.7, -.12), at(1.15, 0), at(.7, .12), at(-.75, .12)], col, k)
    S.fill([at(-.72, -.07), at(.7, -.07), at(1.05, 0), at(.7, .07), at(-.72, .07)], mix(col, WHITE, .7), k)
    S.fill([at(-.82, -.32), at(-.72, -.32), at(-.66, 0), at(-.72, .32), at(-.82, .32)], mix(col, WHITE, .4), k)
    S.fill([at(-.8, -.05), at(-1.22, -.05), at(-1.22, .05), at(-.8, .05)], mix(col, (0, 0, 0), .4), k)


def _clones(st, S, o, t, m, x0, xf):
    """Phân ảnh: toả ra sau lưng rồi lần lượt xông tới, số lẻ nhảy qua đầu chém từ phía sau."""
    k, col, G = st.k, st.col, st.G
    for j, dx in enumerate((110, 45, -40, -100, 0)):
        go = m["hit"] + 8 * j - 5
        if t < 12 or t > go + 15:
            continue
        x, u, alpha, pose, lift, left, blur = x0 + dx * k * out((t - 12) / 12), t - go, .72, "windup" if t > go - 7 else "guard", 0, True, 1
        if u >= 0:
            p, x1, pose, alpha, blur = out(u / 5), x, "strike", .9 if u < 8 else .9 * (1 - (u - 8) / 8), 12 if u < 4 else 1
            goal = xf + 120 * k if j % 2 else xf - 150 * k
            x = x1 + (goal - x1) * p
            path = np.linspace(max(0, u - 4.5), min(u, 5.5), 30) / 5.5
            if j % 2:
                lift, left = 330 * k * math.sin(math.pi * min(1, u / 5.5)), u < 3
            if u < 10:
                xs = x1 + (goal - x1) * (1 - (1 - np.minimum(1, path * 1.1)) ** 3)
                S.slash(np.stack([xs, G - 240 * k - (330 * k * np.sin(np.pi * path) if j % 2 else 30 * np.sin(path * 3))], 1), 24 * k, col, 1 - max(0, u - 5) / 5, j, 5)
        o = st.person(o, st.me, pose, x, S, left=left, lift=lift, alpha=alpha, ghost=.5, glow=.6, blur=blur, shadow=False)
        v = u - 5
        if 0 <= v < 10:
            _cross(st, S, xf - 20 * k, G - (300 - 16 * (j % 3)) * k, v, (-.75, .7, -.12, 1.15, -1.05)[j], j, col)
    return o


def _cross(st, S, x, y, u, g, seed, col, R=235):
    """Hai nhát chém chéo nhau và tia nổ ở giữa."""
    f = max(0, 1 - u / 10) ** .7
    for q, (a, late, w) in enumerate(((g, 0, 34), (g + 1.75, 2, 22))):
        v = u - late
        if v < 0:
            continue
        s = np.maximum(np.linspace(-1, -1 + 2 * out((v + 1) / 3), 44), -1 + 1.2 * max(0, v - 3) / 7)
        d = np.array([math.cos(a), math.sin(a)])
        S.slash(np.array([x, y]) + (d * s[:, None] * R + np.array([-d[1], d[0]]) * ((1 - s * s) * 44 - 20)[:, None]) * st.k, w * f * st.k, col, f, seed * 3 + q, 6)
    S.burst(x, y, u, 8, col, 78 * st.k, 60 + seed, ring=False, core=mix(ORANGE, WHITE, .55))


def _alive(clock) -> tuple[float, int]:
    """Nhịp thở, và áo choàng đang phất tới đâu."""
    return (0., 0) if clock is None else (round(1.6 * math.sin(clock / 7) * 2) / 2, int(clock / 2) % 24)


def _thrown(st, u, x, push=70.):
    """Người trúng đòn: (dáng, chỗ đứng, độ cao, độ nghiêng)."""
    if u < 16:
        return "hurt" if u < 4 else "fly" if u < 11 else "land", min(st.W * .82, x + push * st.k * out(u / 12)), 70 * st.k * math.sin(math.pi * min(1, u / 13)), 0.
    return "down", min(st.W * .82, x + push * st.k), 0., 0.


def _skill_state(st: Stage, t: float, m: dict, last: float):
    """Hai người đang ở đâu, dáng gì ở nhịp t."""
    act, k, hit, rel, result = st.act, st.k, m["hit"], m["release"], st.act["result"]
    lasts = last - hit
    power = ease((t - 3) / 14) * (1 - ease((t - hit - lasts) / 10))
    # người tung chiêu
    x0, pose, tilt, blur = st.L, "guard" if t < 4 or t > hit + lasts + 14 else "windup" if t < rel - 3 else "strike", 0., 1
    lunge = min(40 * k, max(st.W * .13, st.R - 60 * k - st.me.tip("strike")[0]) - st.L)  # vũ khí dài thì không bước tới, tránh chọc vào người
    x0 += -14 * k * ease((t - 4) / 10) + lunge * out((t - rel + 3) / 4) + (14 * k - lunge) * ease((t - hit - lasts - 12) / 8)
    if act["move"] == "clone":
        pose = "guard" if t < 4 or t > hit + lasts + 14 else "windup"
    # người nhận chiêu
    u, xf, foe, lift, lean = t - hit, st.R, "guard" if t < rel - 12 else "shock", 0., 0.
    if u >= 0:
        for j, at in enumerate(m["hits"]):
            if t >= at and result != "miss":
                xf += (10 if at != last else 0) * k * math.exp(-(t - at) / 3) * (1 if j % 2 == 0 else -1)
        if result == "block":
            foe, xf, lean = ("block" if u < lasts + 16 else "guard"), xf + 34 * k * out(u / 9), .05 * math.exp(-u / 6)
        elif result == "miss":
            pass
        elif t >= last:
            foe, xf, lift, lean = _thrown(st, t - last, xf)
        else:
            foe, lean = "hurt", .04 * math.sin(t * 1.7)
            lift = 26 * k * ease(u / 4) if act["move"] != "tornado" else (70 + 40 * math.sin(t * .6)) * k * ease(u / 5)
    if result == "miss" and t > hit - 5:
        s = out((t - hit + 5) / 7)
        xf, lift, foe = min(st.W * .82, xf + 118 * k * s), 46 * k * math.sin(math.pi * min(1, (t - hit + 5) / 9)), "guard" if s > .97 else "shock"
    if act.get("down"):
        foe, xf, lift, lean = act["down"], st.R + (14 * k * out(u / 6) if u >= 0 else 0), 0., 0.
    return x0, pose, tilt, blur, xf, foe, lift, lean, power


def skill(st: Stage, t: float):
    act, k, col, G = st.act, st.k, st.col, st.G
    m = moves.skill(act["move"], False, act["result"])
    hit, rel, end, result, last = m["hit"], m["release"], m["end"], act["result"], max(m["hits"][-1], m["hit"] + moves.LASTS.get(act["move"], 4) - 4)
    back, S, o = st.pen(), st.pen(), None
    lasts = last - hit
    dark = .62 * ease(t / 14) * (1 - ease((t - hit - lasts - 6) / 14))
    o = st.ground(t, dark)
    x0, pose, tilt, blur, xf, foe, lift, lean, power = _skill_state(st, t, m, last)
    back_in_time = [_skill_state(st, max(0, t - n), m, last) for n in range(1, 5)]
    poses, foes = (pose, *(x[1] for x in back_in_time)), (foe, *(x[5] for x in back_in_time))
    u = t - hit
    aim = st.R
    st.aura(back, S, x0, t, power * (1 if t < rel + 4 else .45), col, 1.15)
    if act["element"] in ("lightning", "light") and power > .3:
        r = random.Random(int(t) // 2)
        for q in range(3):
            x, y = x0 + r.uniform(-70, 70) * k, G - r.uniform(30, 420) * k
            S.bolt((x, y), (x + r.uniform(-90, 90) * k, y - r.uniform(60, 150) * k), int(t) // 2 * 10 + q, col, 2, .8 * power, 1)
    if act["move"] != "clone":
        o = _path(st, S, back, t, m, x0, aim, o)
    o = back.over(o, .3)
    if act["move"] == "clone":
        o = _clones(st, S, o, t, m, x0, xf)
    o = st.person(o, st.me, poses, x0, S, tilt=tilt, blur=blur, glow=.25 + .75 * power, clock=t)
    o = st.person(o, st.foe, foes, xf, S, left=False, lift=lift, tilt=lean, clock=t + 14)
    # gom lực: ánh sáng hút về đầu vũ khí
    if 5 < t < rel:
        dx, dy = st.me.tip("windup")
        px, py = x0 + dx, G + dy
        f = ease((t - 5) / 10)
        for q in range(12):
            a = q * .5236 + .2
            l = ((1 - ((t - 5) / 9 + q * .13) % 1) * 170 + 24) * k
            S.ray(px + math.cos(a) * l, py + math.sin(a) * l, a, 0, 46 * k, 4, col, .7 * f)
        S.burst(px, py, t % 4, 6, col, (26 + 26 * f) * k, int(t) // 4, ring=False)
    # trúng
    y = G - 260 * k
    if result == "block":
        for at in m["hits"]:
            _guard(st, S, xf, y, t - at, st.foe_col)
    if result != "miss" or act["move"] in ("ball", "sky", "drop", "summon", "wave"):
        yy = y if result != "miss" else G - 20 * k
        big = {"ball": 185, "sky": 170, "drop": 180, "summon": 190, "wave": 165, "clone": 60}.get(act["move"], 125) * k * (.7 if result == "block" else 1.3)
        S.burst(aim - 20 * k, yy, u, 16, col, big, 9, core=mix(col, WHITE, .45))
        for j, at in enumerate(m["hits"]):
            st.spray(S, aim - 10 * k, yy, t - at, 7 + j, col, big * 1.2)
        for j, at in enumerate(m["hits"][1:]):
            if act["move"] != "clone":
                S.burst(aim - 15 * k, yy, t - at, 9, col, 80 * k, 20 + j, ring=False)
        if result == "hit":
            o = _shock(st, S, o, aim, u, col, 1.05)
            for q in range(5):  # tia kình lực toả ra quanh người trúng chiêu
                if 0 <= u < 12:
                    a = q * 1.2566 + .5
                    S.ray(aim - 20 * k + math.cos(a) * 70 * k, yy + math.sin(a) * 70 * k, a, 0, (120 + 260 * out(u / 8)) * k * (1 - u / 12), 8, col, 1 - u / 12)
        o = dust(o, aim + 20 * k, G + 4, u, 11, 1, 16, 1.3 * k)
        o = dust(o, aim - 30 * k, G + 4, u - 1, 12, -1, 9, k)
        o = debris(o, aim, G - 60 * k, u, 3, 12 if act["element"] != "earth" else 30, big=k)
    o = dust(o, x0 - 30 * k, G + 4, t - rel, 13, -1, 8, .9 * k)
    o = S.over(o)
    flash = {0: .5, 1: .22}.get(int(u), 0) if 0 <= u < 2 and result == "hit" else 0
    return o * (1 - flash) + 255 * flash


def final(st: Stage, t: float):
    """Đòn quyết định: trời tối, sét đánh xuống vũ khí, linh ảnh khổng lồ hiện sau lưng, lặng một nhịp rồi cùng chém xuống."""
    k, col, G, W, H = st.k, st.col, st.G, st.W, st.H
    SP, HU, B, C = moves.SPIRIT, moves.HUSH, moves.BLOW, moves.CALM
    r, u, hush = random.Random(int(t) // 2), t - B, HU <= t < B - 5
    dark = ease((t + 4) / 12) if t < B else 1 - ease((t - C + 6) / 26)
    flash = max((max(0, 1 - abs(t - a) / 3) * .8 for a in (2, SP, SP + 9, SP + 19)), default=0)
    o, S, back = st.ground(t, dark, flash), st.pen(), st.pen()
    big, near = ease((t - SP) / 16) * (1 - ease((u - 7) / 9)), ease((t - SP + 2) / 4) * (1 - ease((u - 10) / 10))
    mine = lambda t: "windup" if 4 < t < B - 4 else "strike" if 4 < t < B + 26 else "guard"
    his = lambda t: st.act.get("down") or ("guard" if t < SP + 4 else "shock" if t < B else _thrown(st, t - B, st.R)[0])
    pose, foes = ([f(max(0, t - n)) for n in range(5)] for f in (mine, his))
    x0, xf = st.L + 30 * k * out((t - B + 4) / 4), st.R
    dx, dy = st.me.tip("windup")
    px, py = st.L + dx, G + dy
    if SP - 3 <= t < B - 4:
        for q in range(1 if hush else 3):
            back.bolt((px + (-60, 30, 120)[q] * k + r.uniform(-40, 40), -20), (px, py), int(t) // 2 * 11 + q, col, (6.5 if q == 1 else 4) * k, .35 if hush else 1, 4)
    o = st.spirit(o, back, pose, st.L + 90 * k, big, 60 * (1 - ease((t - SP) / 18))) if big > 0 else o
    st.aura(back, S, x0, t, near * (.5 if hush else 1), col, 1.1)
    if big > .1 and u < 8:  # vết nứt sáng chạy tới chân kẻ địch
        g, x, crack = random.Random(2), st.L + 30 * k, []
        while x < xf + 90 * k:
            crack.append((x, G + 14 + g.uniform(-9, 9)))
            x += g.uniform(22, 46) * k
        back.line(crack[:max(2, int(len(crack) * min(1, (t - SP - 4) / 20)))], col, 6 * k, .95)
    o = back.over(o, .3)
    lift = lean = 0.
    if u >= 0 and not st.act.get("down"):
        _, xf, lift, lean = _thrown(st, u, xf)
    o = st.person(o, st.foe, foes, xf, S, left=False, lift=lift, tilt=lean, clock=t + 7 * (2))
    glow = .25 + .75 * near
    o = st.person(o, st.me, pose, x0, S, glow=glow)
    if t < B - 5 and near > 0:
        S.burst(px, py, t % 3, 5, col, (30 if hush else 50) * k, int(t) // 3, ring=False)
    if hush:
        for q in range(16):
            a = q * .3927 + .2
            l = ((1 - ((t - HU) / 7 + q * .13) % 1) * 330 + 30) * k
            S.ray(px + math.cos(a) * l, py + math.sin(a) * l, a, 0, 70 * k, 5, col, .7)
    v = t - B + 4
    if 0 <= v < 9:
        z, f = -1.75 + min(v, 4) * .6, 1 - max(0, v - 4) / 5
        S.slash(arc(st.L + 90 * k, G - 470 * k, 500 * k, 500 * k, max(-1.9, z - 1.75), z, n=80), 115 * k, col, f, 3, 14, .9, .7)
        S.slash(arc(st.L + 90 * k, G - 470 * k, 410 * k, 420 * k, max(-1.9, z - 1.4), z - .1, n=80), 40 * k, col, .8 * f, 5, 6)
    if 0 <= u < 30:
        cx, cy, f, grow = st.R - 10 * k, G - 215 * k, max(0, 1 - u / 24), out((u + 1) / 5)
        w = 140 * k * grow * f ** 1.4
        if w > 3:
            S.halo(cx, H * .4, H * .4, col, .55 * f)
            for g, c in ((1, col), (.68, mix(col, WHITE, .5)), (.38, WHITE)):
                S.fill([(cx - w * g * .62, -5), (cx + w * g * .62, -5), (cx + w * g * .4, G - 120 * k), (cx + w * g * .85, G + 16), (cx - w * g * .85, G + 16), (cx - w * g * .4, G - 120 * k)], c, (.55 if g == 1 else .85) * min(1, f * 1.6))
        S.burst(cx, cy, u, 18, col, 220 * k, 3, core=mix(col, WHITE, .6))
        for late, R in ((0, 500), (3, 410)):
            if 0 <= u - late < 16:
                g, R = 1 - (u - late) / 16, R * k * out((u - late + 1) / 12)
                S.ring(cx, cy, R, R, col, 9 * g + 1, g)
                S.ring(cx, G + 4, R * 1.15, R * .17, col, 7 * g + 1, g)
        for q in range(9):
            a, l = q * .698 + r.uniform(-.25, .25), r.uniform(240, 440) * grow * k
            S.bolt((cx + math.cos(a) * 50 * k, cy + math.sin(a) * 50 * k), (cx + math.cos(a) * l, cy + math.sin(a) * l), int(t) // 2 * 31 + q, col, (4.6 if q % 2 else 3) * k, f, 4)
    for q, (x, way, late) in enumerate(((st.R - 30 * k, -1, 0), (st.R + 30 * k, 1, 0), (x0 + 90 * k, 1, 1), (st.R, 1, 4))):
        o = dust(o, x, G + 4, u - late, 20 + q, way, 20, (2 if q < 2 else 1.4) * k)
    o = S.over(debris(o, st.R - 20 * k, G - 120 * k, u, 8, 40, big=k * 1.2))
    white = (.85, .6, .3, .1)[int(u)] if 0 <= u < 4 else 0
    return o * (1 - white) + 255 * white


# ── Giao đấu ────────────────────────────────────────────────────────────────
def _swing(st, S, x, go, v, way, col, near, seed):
    """Vệt vũ khí của một nhát, v là mấy nhịp từ lúc bắt đầu vung."""
    if 0 <= v < 9:
        k, wide = st.k, near / 218 / st.k
        f, p = 1 - max(0, v - 4) / 5, min(1, (v + 1) / 3.2)
        a0, a1 = {"down": (-2.2, .75), "leap": (-2.3, .9), "cross": (-.55, .55), "rise": (1.25, -1.35)}[way]
        pts = arc(0, 0, 205 * k * wide, 225 * k * wide ** .4, a0 + (a1 - a0) * max(0, p - .85), a0 + (a1 - a0) * p) if way != "cross" else arc(0, 0, 215 * k * wide, 80 * k, 2.6 - 3.1 * p, 2.6)[::-1]
        S.slash(pts * [go, 1] + [x + go * 24 * k, st.G - 280 * k], 38 * k, col, f, seed, 7)


def _fight_state(st: Stage, plan: dict, t: float):
    """(hai người: dáng, độ cao, độ nghiêng; chỗ đứng; các đòn đã ra) ở nhịp t."""
    k = st.k
    x = [st.L + 24 * k, st.R - 24 * k]
    side = (1, -1)
    who = [{"pose": "guard", "lift": 0., "tilt": 0., "blur": 1.} for _ in range(2)]
    effects = []
    for n, r in enumerate(plan["rounds"]):
        s, a, d = t - r["at"], r["by"], 1 - r["by"]
        if s < 0:
            break
        go, u, way, near = side[a], s - moves.CONTACT, r["way"], st.near[a]
        push = {"block": 46, "hit": 100, "dodge": 84}[r["end"]] * k
        wall = lambda v: min(max(v, st.W * st.edge[0]), st.W * st.edge[1])
        move = out((s - 5) / 5)
        start, goal = x[a], wall(x[d] - go * near)  # gần mép khung quá thì người đỡ lùi thêm, không ai ra khỏi hình
        x[d] += (wall(goal + go * near) - x[d]) * ease((s - 2) / 7)
        now = start - go * 16 * k * ease(s / 5) * (1 - move) + (goal - start) * move
        me, he = who[a], who[d]
        if s < r["long"] or n == len(plan["rounds"]) - 1:
            me["pose"] = "guard" if s < 1.5 else "windup" if s < 8 else "strike" if u < 8 else "guard"
            me["tilt"], me["blur"] = .10 * ease((s - 5) / 3) * (1 - ease((u - 1) / 4)), 14 if 6 <= s < 9.5 else 1
            me["lift"] = 190 * k * math.sin(math.pi * min(1, max(0, s - 3) / 7)) if way == "leap" else 0
            if u >= 0:
                he["pose"] = {"block": "block", "hit": "hurt", "dodge": "guard"}[r["end"]] if u < 8 else "guard"
                he["tilt"] = -.06 * math.exp(-u / 5)
                if r["end"] == "dodge":
                    he["lift"], he["tilt"] = 40 * k * math.sin(math.pi * min(1, u / 7)), -.16 * math.sin(math.pi * min(1, u / 8))
            if r["end"] == "hit" and u >= 0:
                he["pose"], _, he["lift"], he["tilt"] = _thrown(st, u, 0, 100)
                he["pose"] = he["pose"] if u < 26 else "down" if plan.get("stay") and n == len(plan["rounds"]) - 1 else "kneel" if u < (40 if r["long"] == moves.ROUND else 32) or st.act.get("kneels") and n == len(plan["rounds"]) - 1 else "guard"
            effects.append((r, s, u, a, goal, x[d]))
        back = r["back"] * k * ease((u - 4) / 5) if n < len(plan["rounds"]) - 1 else 30 * k * ease((u - 4) / 5)
        x[a] = wall(now - go * back)
        first = max(0, u + 3) if r["end"] == "dodge" else max(0, u)  # né thì phải nhích đi trước khi đòn tới
        x[d] = wall(x[d] + go * push * out(first / 8)) if first else x[d]
    return who, x, effects


def fight(st: Stage, t: float):
    S = st.pen()
    o, hurt = _exchange(st, S, st.ground(t, 0.), moves.rounds_of(st.act), t)
    o = S.over(o)
    white = {0: .4, 1: .18}.get(int(hurt), 0) if hurt is not None and hurt < 2 else 0
    return o * (1 - white) + 255 * white


def _exchange(st: Stage, S: Brush, o, plan: dict, t: float, enter=0.):
    """Một cặp giao đấu ở nhịp t của kế hoạch này. enter: còn cách chỗ đứng chừng nào khi đang lao vào trận. Trả về hình và mấy nhịp từ lúc có người trúng đòn."""
    k, G, side, cols = st.k, st.G, (1, -1), (st.col, st.foe_col)
    who, x, effects = _fight_state(st, plan, t)
    if enter:
        x = [x[0] - enter, x[1] + enter]
        for w in who:
            w["pose"], w["tilt"], w["blur"] = "windup", .1, 6
    recent = [who, *(_fight_state(st, plan, max(0, t - n))[0] for n in range(1, 5))]
    hurt = None
    r, *_, a, _, _ = effects[-1] if effects else ({"end": ""}, 0, 0, 1, 0, 0)
    order = (1 - a, a) if r["end"] == "hit" else (a, 1 - a)  # chỉ đòn trúng thì lưỡi kiếm mới nằm đè lên người kia
    for i in order:
        w = who[i]
        o = st.person(o, (st.me, st.foe)[i], [r[i]["pose"] for r in recent], x[i], S, left=i == 0, lift=w["lift"], tilt=w["tilt"], blur=w["blur"], clock=t + 7 * (2 * i))
    for r, s, u, a, goal, xd in effects:
        go, col, way, near = side[a], cols[a], r["way"], st.near[a]
        cx, cy = goal + go * (near - 85 * k), G - 285 * k
        if 6 <= s < 10 and way != "leap":
            for q in range(7):
                y, x1 = G - (60 + 55 * q) * k, goal - go * (70 + 30 * random.Random(q + int(s)).random()) * k
                S.line([(x1, y), (x1 - go * 170 * k, y)], col, 2.2, .55)
        _swing(st, S, goal, go, s - 8, way, col, near, 3 + int(r["at"]))
        if u >= 0 and r["end"] != "dodge":
            if r["end"] == "block" and not st.act["armed"][1 - a]:  # tay không thì vận khí che trước người
                _guard(st, S, xd, G - 260 * k, u, cols[1 - a], go)
            elif r["end"] == "block":
                S.burst(cx, cy, u, 11, ORANGE, 92 * k, int(r["at"]), core=(150, 225, 255))
            else:
                _cross(st, S, cx + go * 24 * k, cy + 10 * k, u, -.7 * go, 5, col) if u < 10 else None
                S.burst(cx + go * 20 * k, cy, u, 13, col, 118 * k, 9, core=mix(ORANGE, WHITE, .6))
                o = debris(o, cx, G - 80 * k, u, 4, 14, big=k)
                hurt = u
            o = dust(o, xd + go * 20 * k, G + 4, u, int(r["at"]), go, 11, k)
        o = dust(o, goal - go * 60 * k, G + 4, s - 7, 40 + int(r["at"]), -go, 8, .9 * k)
    return o, hurt


# ── Đánh cả toán ────────────────────────────────────────────────────────────
def clash(st: Stage, t: float):
    """Hai toán lính lao vào nhau, mỗi cặp một hàng; hàng xa vẽ trước."""
    S, o = st.pen(), st.ground(t, .12)
    pairs = moves.crowd_of(st.act)["pairs"]
    for n in range(len(pairs) - 1, -1, -1):
        back = st.row(n * 74 * st.k, 1 - .1 * n)
        off = (0, .13, .04)[n]
        back.L, back.R, back.edge = st.L + off * st.W, st.R + off * st.W, (.18 + off, .82 + off * .6)
        s = t - pairs[n]["from"]
        far = st.W * .75 * (1 - out((s + moves.MOB_IN) / moves.MOB_IN)) if s < 0 else 0.
        o, _ = _exchange(back, S, o, pairs[n], max(0., s), far)
        if s < 4:
            for go in (-1, 1):
                o = dust(o, st.W / 2 + go * (60 * st.k + far), back.G + 4, (t + 3 * n) % 9, n + int(t) // 9, go, 7, st.k)
    return S.over(o)


def _slot(st: Stage, n: int, act: dict, m: dict):
    """Người thứ n của toán đứng chờ ở đâu: (x, hàng phía sau cao bao nhiêu, cỡ người, bên nào)."""
    first = len(m["solos"])
    if n >= first and act["move"]:  # tốp cuối dồn về một phía để ăn trọn chiêu
        return ((.70, 0, 1.), (.84, 62, .92), (.6, 104, .86), (.9, 118, .84), (.76, 138, .8), (.66, 156, .77))[n - first] + (1,)
    way = 1 if n % 2 == 0 else -1
    x, up, size = ((.40, 0, 1.), (.30, 70, .91), (.43, 112, .84))[(n if n < first else n - first + (first % 2)) // 2 % 3]
    return .5 + way * x, up, size, way


def _toss(u: float, x: float, way: int, st: Stage, push: float):
    """Văng ra phía way: (dáng, chỗ, độ cao)."""
    pose, _, lift, _ = _thrown(st, u, 0)
    return pose, min(max(x + way * push * st.k * out(u / 12), st.W * .1), st.W * .9), lift


def _mob_man(st: Stage, n: int, t: float, m: dict, hero: float):
    """Người thứ n của toán ở nhịp t: (dáng, x, độ cao, bên nào, mấy nhịp từ lúc trúng đòn)."""
    act, W = st.act, st.W
    x0, up, size, way = _slot(st, n, act, m)
    x0, first, k = x0 * W, len(m["solos"]), st.k
    come = out((t - 2 * (n % 3)) / 18)
    x, pose, lift = x0 + way * W * .7 * (1 - come), "windup" if come < .9 else "guard", 26 * k * abs(math.sin(come * 7)) * (come < .95)
    near = st.near[1]
    if n < first:
        s = t - m["solos"][n]
        if s <= 0:
            return pose, x, lift, way, -1.
        hit = moves.SOLO[1] if n % 3 != 2 else moves.SOLO[0]
        goal = hero + way * near
        p = ease((s - 1) / 7)
        x, lift = x0 + (goal - x0) * p, (90 if n % 2 else 26) * k * math.sin(math.pi * p)
        pose = "windup" if s < 7 else "strike" if s < 13 else "shock"
        if s >= hit:
            pose, x, lift = _toss(s - hit, goal, way, st, 150 if way > 0 else 160)
        return pose, x, lift, way, s - hit
    s, u = t - m["cast"], t - m["blow"]
    if s <= 0:
        return pose, x, lift, way, -1.
    if act["move"]:
        last = t - max(m["hits"])
        pose = "guard" if s < 14 else "shock"
        if u >= 0:
            pose, x, lift = _toss(max(0, last), x0, 1, st, 120) if last >= 0 else ("hurt", x0 + 8 * k * math.sin(t * 1.9 + n), 14 * k)
        return pose, x, lift, way, u
    late = n - first
    goal = hero + way * (near + 26 * late * k)
    p = ease((s - 5 - late) / 13)
    x, lift, pose = x0 + (goal - x0) * p, 120 * k * math.sin(math.pi * min(1, p * .82)), "windup"
    if u >= 0:
        pose, x, lift0 = _toss(u, goal, way, st, 190 - 40 * late)
        lift = max(lift0, lift * (1 - u / 7))
    return pose, x, lift, way, u


def _hero(st: Stage, t: float, m: dict):
    """Người đánh cả toán: (dáng, x, quay sang phải không, độ cao, mờ vì lao nhanh)."""
    act, W, k = st.act, st.W, st.k
    x, pose, right, lift, blur = W * .5, "guard", True, 0., 1
    for n, at in enumerate(m["solos"]):
        s, way = t - at, 1 if n % 2 == 0 else -1
        if s < -5:
            break
        right, hit = way > 0, moves.SOLO[1] if n % 3 != 2 else moves.SOLO[0]
        if s >= hit + 8:
            pose = "guard"
        elif n % 3 == 0:   # đỡ rồi trả đòn
            pose = "guard" if s < 6 else "block" if s < 11 else "windup" if s < hit - 3 else "strike"
        elif n % 3 == 1:   # nhún người tránh, vòng lại chém
            pose, lift = "guard" if s < 11 else "windup" if s < hit - 3 else "strike", 60 * k * math.sin(math.pi * min(1, max(0, s - 6) / 7))
        else:              # ra tay trước
            pose = "windup" if s < hit - 3 else "strike"
        x = W * .5 + (24 * k * way * ease((s - hit + 4) / 4) * (1 - ease((s - hit - 5) / 6)) if s > 0 else 0)
    s, u = t - m["cast"], t - m["blow"]
    if s > 0 and act["move"]:
        k2 = moves.skill(act["move"])
        x = W * (.5 - .29 * ease(s / 12))
        right, pose, blur = True, "guard" if s < 5 else "windup" if s < k2["release"] - 3 else "strike" if t < max(m["hits"]) + 14 else "guard", 8 if 1 < s < 9 else 1
        x += 30 * k * out((s - k2["release"] + 3) / 4) * (1 - ease((t - max(m["hits"]) - 12) / 8))
    elif s > 0:
        pose = "guard" if s < 3 else "windup" if u < -4 else "strike" if u < 18 else "guard"
        lift, right = 105 * k * math.sin(math.pi * min(1, max(0, s - 8) / (moves.SWEEP - 6))), True
    return pose, x, right, lift, blur


def mob(st: Stage, t: float):
    """Một người đánh cả toán: hạ từng người xông lên, rồi quét văng tốp cuối bằng một vòng kình lực hoặc bằng chiêu có tên."""
    act, k, col, G, W = st.act, st.k, st.col, st.G, st.W
    m, count = moves.crowd_of(act), act["rounds"]
    first, s, u, last = len(m["solos"]), t - m["cast"], t - m["blow"], max(m["hits"])
    power = ease(s / 12) * (1 - ease((t - last - 6) / 14))
    S, back, o = st.pen(), st.pen(), st.ground(t, .1 + .4 * power)
    pose, x, right, lift, blur = _hero(st, t, m)
    st.aura(back, S, x, t, power, col, 1.05)
    if act["move"]:
        if s > 0 and act["move"] != "clone":  # phân ảnh thì vẽ sau, đè lên tốp địch
            o = _path(st, S, back, s, moves.skill(act["move"]), x, W * .72, o)
    o = back.over(o, .3)
    men = []
    for n in range(count):
        _, up, size, _ = _slot(st, n, act, m)
        men.append((up, n, st.row(up * k, size)))
    waiting = lambda n: t < (m["solos"][n] if n < first else m["cast"])
    for up, n, st_n in sorted(men, key=lambda x: (-x[0], x[1])):
        now = _mob_man(st_n, n, t, m, x)
        if now[4] < 0 and not waiting(n) and up:  # đang xông lên thì bước ra hàng trước
            p = ease((t - (m["solos"][n] if n < first else m["cast"])) / 8) if n < first or not act["move"] else 0
            st_n = st.row(up * k * (1 - p), st_n.size + (1 - st_n.size) * p)
        elif now[4] >= 0 and up and (n < first or not act["move"]):  # ngã xuống ở hàng của mình để xác không chồng lên nhau
            p = 1 - out(now[4] / 14)
            st_n = st.row(up * k * (1 - p), st_n.size + (1 - st_n.size) * p)
        poses = [now[0], *(_mob_man(st_n, n, max(0, t - q), m, x)[0] for q in range(1, 5))]
        o = st_n.person(o, st.foe, poses, now[1], S, left=now[3] < 0, lift=now[2], alpha=1., clock=t + 9 * (n % 2) if now[4] < 0 else None)
        men[[x[1] for x in men].index(n)] = (up, n, st_n, now)
    if act["move"] == "clone" and s > 0:
        o = _clones(st, S, o, s, moves.skill("clone"), x, W * .74)
    poses = [pose, *(_hero(st, max(0, t - q), m)[0] for q in range(1, 5))]
    o = st.person(o, st.me, poses, x, S, left=right, lift=lift, blur=blur, glow=power and .25 + .75 * power, clock=t)
    if power > .1 and t < m["blow"] - 3:  # gom lực về đầu vũ khí
        dx, dy = st.me.tip("windup")
        px, py = x + dx * (1 if right else -1), G + dy - lift
        for q in range(12):
            a = q * .5236 + .2
            l = ((1 - (s / 9 + q * .13) % 1) * 170 + 24) * k
            S.ray(px + math.cos(a) * l, py + math.sin(a) * l, a, 0, 46 * k, 4, col, .7 * power)
    white = 0.
    for up, n, st_n, now in men:
        if n >= first:
            continue
        v, way = t - m["solos"][n], now[3]
        hit, goal = moves.SOLO[1] if n % 3 != 2 else moves.SOLO[0], x + way * st.near[1]
        if v < 0:
            continue
        if n % 3 != 2:
            _swing(st, S, goal, -way, v - 6, "leap" if n % 2 else "down", st.foe_col, st.near[1], 40 + n)
        if n % 3 == 0:
            S.burst(x + way * 82 * k, G - 290 * k, v - moves.SOLO[0], 10, ORANGE, 86 * k, n, core=(150, 225, 255))
        _swing(st, S, x, way, v - hit + 3, ("cross", "rise", "down")[n % 3], col, st.near[0], 70 + n)
        w, cx, cy = v - hit, goal - way * 20 * k, G - 270 * k
        if 0 <= w < 14:
            _cross(st, S, cx, cy, w, (-.7, .6, -.2)[n % 3] * way, n, col, 200)
            S.burst(cx, cy, w, 12, col, 105 * k, n, core=mix(ORANGE, WHITE, .6))
            o = debris(o, cx, G - 80 * k, w, n, 10, big=k)
            white = max(white, {0: .22}.get(int(w), 0))
        o = dust(o, now[1], st_n.G + 4, w - 11, 60 + n, way, 12, k)
        o = dust(o, x + way * 60 * k, G + 4, v - 6, 80 + n, way, 7, .9 * k)
    if act["move"] and u >= -1:
        cx, cy = W * .72, G - 200 * k
        for j, at in enumerate(m["hits"]):
            S.burst(cx + (0, -70, 80, 30, -30)[j % 5] * k, cy, t - at, 14, col, 190 * k, 9 + j, ring=not j, core=mix(col, WHITE, .45))
            st.spray(S, cx, cy, t - at, 7 + j, col, 230 * k)
        o = _shock(st, S, o, cx, u, col, 1.)
        white = max(white, {0: .5, 1: .22}.get(int(u), 0) if u >= 0 else 0)
    elif not act["move"] and u > -5:
        v = u + 4  # vòng kình lực quét quanh người
        if v < 13:
            f, R = 1 - max(0, v - 5) / 8, (150 + 210 * out(v / 8)) * k
            z = -2.6 + 6.6 * min(1, v / 6)
            y = G - 170 * k
            S.slash(arc(x, y, R, R * .3, max(-2.6, z - 4.2), z, -.05, n=90), 62 * k, col, f, 3, 12, .9)
            S.slash(arc(x, y - 34 * k, R * .8, R * .24, max(-2.6, z - 3.4), z - .2, -.05, n=80), 26 * k, col, .85 * f, 5, 6)
        if u >= 0:
            for up, n, st_n, now in men:
                if n >= first:
                    S.burst(x + now[3] * st.near[1] * .8, G - 230 * k, u, 12, col, 110 * k, n, ring=False, core=mix(ORANGE, WHITE, .6))
            o = _shock(st, S, o, x, u, col, 1.)
            white = max(white, {0: .42, 1: .18}.get(int(u), 0))
    o = S.over(o)
    return o * (1 - white) + 255 * white


def _shock(st, S, o, x, u, col, big):
    """Sóng xung kích lan trên mặt đất và bụi cuộn hai bên."""
    k, G = st.k * big, st.G
    for late, R in ((0, 430), (3, 340)):
        if 0 <= u - late < 16:
            g, r = 1 - (u - late) / 16, R * k * out((u - late + 1) / 12)
            S.ring(x, G + 4, r, r * .17, col, 7 * g + 1, g)
    for way in (-1, 1):
        o = dust(o, x + way * 40 * k, G + 4, u, 31 + way, way, 18, 1.6 * k)
    return debris(o, x, G - 60 * k, u, 8, 26, big=k)


PLAY = {"fight": fight, "mob": mob, "clash": clash}


def frame(st: Stage, t: float, w: int, h: int):
    act = st.act
    end = seconds(act) * moves.BEAT
    o = np.clip((PLAY[act["kind"]] if act["kind"] in PLAY else final if act["final"] else skill)(st, t), 0, 255)
    o = np.clip(o + (o - cv2.GaussianBlur(o, (0, 0), 1.3)) * .15, 0, 255).astype(np.uint8)
    z = 1.03 + .04 * ease(t / end * 1.2)  # máy quay chỉ tiến lại thật chậm
    if st.flip:
        o = o[:, ::-1].copy()
    fx, fy, k = st.W / 2, st.H * .72, w / st.W
    return cv2.warpAffine(o, np.float32([[z * k, 0, k * (fx - fx * z)], [0, z * k, k * (fy - fy * z)]]), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def seconds(act: dict) -> float:
    return moves.length(act) / moves.BEAT


def frames(act: dict, n: int, w: int, h: int, fps: int = 30, threads: int = 3):
    """Lần lượt n khung hình của đoạn này."""
    st, end = Stage(act, w > h), seconds(act) * moves.BEAT - .01
    with ThreadPoolExecutor(threads) as pool:
        ahead, i = [], 0
        while i < n or ahead:
            while i < n and len(ahead) < threads * 2:
                ahead.append(pool.submit(frame, st, min(end, i * moves.BEAT / fps), w, h))
                i += 1
            yield ahead.pop(0).result()
