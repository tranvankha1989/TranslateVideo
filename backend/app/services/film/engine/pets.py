"""Thú cưng đi theo chủ: chạy dưới đất, bay bên cạnh hoặc đậu trên vai. Hình do người dùng nhờ AI vẽ, quay mặt sang phải."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .draw import RR, bgr, circ, line
from .elements import _glow, _ribbon, tones
from .motion import CHEST, HEAD, HIP, NECK
from .puppet import decode, paste

TALL = {"run": .36, "fly": .30, "shoulder": .27}  # cao bằng mấy phần người chủ
BACK = {"run": 150, "fly": 105, "shoulder": 20}   # đứng sau lưng chủ bao xa


class Mate:
    """Con thú lúc tung chiêu, đóng vai người ra đòn: chiêu nào cũng bay ra từ miệng nó. Nó rời chủ, lao lên chỗ out rồi mới tung."""
    id, wpn = None, [(-1e9, None)]

    def __init__(self, c, out, face, t0, t1, t2, col):
        self.k, self.d, self.x0, self.way = c.k, face, out[0], (c.look.get("pet") or c.look.get("mate") or {}).get("way", "fly")
        self.t0, self.t1, self.t2, self.col, self.out_at = t0, t1, t2, col, out
        size = 300 * c.k * TALL[self.way] * (c.look.get("mate") or {}).get("size", 1)
        self.mouth = np.array([out[0] + face * size * .55, out[1] + (0 if self.way == "fly" else size * .75)])
        c.casts = [*getattr(c, "casts", []), self]

    def at(self, q, ground=True):
        p = np.tile(self.mouth.astype(float), (32, 1))
        p[NECK] += [0, 900]  # khí tụ ngay miệng, không phải trên lòng bàn tay
        p[HIP][1], p[CHEST][1] = 150, self.mouth[1] - 40
        return p

    goc = at

    def x(self, q):
        return self.x0

    def f(self, q):
        return self.d

    def out(self, q):
        return False

    def aim(self, *_):
        """Con thú không có tay để chỉ."""


def _away(c, q):
    """(con thú đang ở chỗ tung chiêu tới mức nào 0–1, lần tung chiêu đó)."""
    for m in getattr(c, "casts", []):
        if m.t0 <= q < m.t2 + 34:
            u = min(1., (q - m.t0) / 14, (m.t2 + 34 - q) / 24)
            return u * u * (3 - 2 * u), m
    return 0., None


@lru_cache(maxsize=12)
def _load(path, _when):
    return decode(np.fromfile(path, np.uint8))


def setup(c, CLK):
    """Tính trước đường đi cho cả cảnh: thú theo sau chủ trễ một nhịp, chạy thì nhún, đứng yên thì thở."""
    pet = c.look.get("pet")
    c.pet = None
    if not pet or not len(CLK):
        return
    way, k = pet["way"], c.k
    size = float(np.median([c.at(q)[HEAD][1] for q in CLK[::max(1, len(CLK) // 12)]])) * TALL[way] * pet["size"]
    x = y = None
    face, run, rows = 1, 0., []
    for i, q in enumerate(CLK):
        p, f = c.at(q), c.f(q)
        tx = p[NECK][0] - f * BACK[way] * k
        ty = 0. if way == "run" else p[HEAD][1] + 42 * k if way == "fly" else p[NECK][1] - 14 * k
        if x is None or abs(tx - x) > 700 or way == "shoulder":  # chuyển chỗ đột ngột thì theo ngay, không trôi ngang màn hình
            nx, ny = tx, ty
        else:
            step = np.clip((tx - x) * .11, -26 * k, 26 * k)
            nx, ny = x + (step if abs(tx - x) > 14 * k else 0), y + (ty - y) * .12
        v = 0. if x is None else nx - x
        x, y = nx, ny
        face = (1 if v > 0 else -1) if way != "shoulder" and abs(v) > 3 * k else f
        run += abs(v)
        hop = abs(np.sin(run / (34 * k))) * min(1., abs(v) / (7 * k)) * 20 * k if way == "run" else 9 * k * np.sin(i / 11) if way == "fly" else 0
        lean = float(np.clip(v / (60 * k), -.3, .3)) * (1 if way == "fly" else .35)
        u, m = _away(c, q)
        if not m:
            rows.append((x, y + hop, face, lean, 1 + .018 * np.sin(i / 14), 1., 0., None))
            continue
        kick = max(0., 1 - abs(q - m.t1 - 3) / 9)  # tung ra thì chồm tới trước
        gx = x + (m.out_at[0] - x) * u + m.d * 30 * k * kick
        gy = y + hop + (m.out_at[1] - y) * u + 90 * k * np.sin(np.pi * u) * (way != "fly") + 6 * k * np.sin(q / 5) * u * (way == "fly")
        rows.append((gx, gy, m.d if u > .1 else face, lean * (1 - u) + .12 * m.d * kick, 1 + .03 * np.sin(q / 3) * u, 1 + .45 * u + .12 * kick, u, m.col))
    c.pet = (pet["image"], way, size, rows)


def draw(f, fx, v, c, i, front):
    """Con đậu vai vẽ trước người (front) kẻo bị đầu chủ che mất; con chạy, con bay vẽ sau lưng."""
    if not getattr(c, "pet", None):
        return
    path, way, size, rows = c.pet
    x, y, face, lean, breath, grow, lit, col = rows[min(i, len(rows) - 1)]
    if front != (way == "shoulder" or lit > .05) or not Path(path).is_file():  # đang tung chiêu thì đứng trước mọi người
        return
    img = _load(path, Path(path).stat().st_mtime)
    h, w = img.shape[:2]
    size *= grow
    k = size / h * v.z
    if w * k > size * 1.9 * v.z:  # con dài như rồng, rắn thì tính theo bề ngang
        k = size * 1.9 / w * v.z
    o = np.array(v.p(x, y))
    if lit > .05:  # khí tỏa quanh mình lúc tung chiêu
        o_ = np.array(v.p(x, y + (0 if way == "fly" else size * .5)))
        for r, g in ((.95, .22), (.6, .34)):
            circ(fx, o_ / 2, size * r * v.z / 2, tuple(n * lit for n in _glow(col, g)))
        for n in range(12):
            r = RR[(n * 71 + 5) % 6000]
            u = (i * .03 * (.7 + r[1]) + r[0]) % 1
            p = o_ + np.array([np.cos(r[2] * 6.28), np.sin(r[2] * 6.28)]) * size * (.45 + .5 * u) * v.z
            circ(f, p, 5 * (1 - u) * lit * v.z, tones(col)[2])
    if way == "run":
        s = np.array(v.p(x, -2)).astype(int)
        r = (max(2, int(w * k * .42)), max(1, int(9 * v.z)))
        a, b = np.maximum(s - r, 0), s + r
        part = f[a[1]:max(a[1], b[1]), a[0]:max(a[0], b[0])]
        if part.size:
            dark = part.copy()
            cv2.ellipse(dark, tuple(int(n) for n in s - a), r, 0, 0, 360, bgr(24, 20, 44), -1, 16)
            cv2.addWeighted(dark, .38, part, .62, 0, part)
    while k < .5 and min(img.shape[:2]) > 16:
        img, k = cv2.resize(img, (img.shape[1] // 2, img.shape[0] // 2), interpolation=cv2.INTER_AREA), k * 2
    h, w = img.shape[:2]
    c0, s0 = np.cos(lean), np.sin(lean)
    ax, ay = np.array([c0 * face, s0]) * k, np.array([-s0, c0]) * k * breath
    foot = np.array([w * (.72 if way == "shoulder" else .5), h * (.5 if way == "fly" else 1)])  # đậu vai thì cả con nằm sau gáy, không che mặt chủ
    paste(f, img, np.column_stack([ax, ay, o - ax * foot[0] - ay * foot[1]]))


def ward(m, v, col):
    """Màn chắn con thú dựng trước mặt người được che, rung lên lúc đỡ trọn chiêu."""
    deep, mid, light = tones(col)
    d = m.d

    def run(f, fx, w, q, i):
        g = min(1., (q - m.t0 - 12) / 12, (m.t2 + 22 - q) / 14)
        if g <= 0:
            return f
        hit = max(0., 1 - abs(q - m.t2) / 12)
        x, shade = v.x(q) + d * 96, f.copy()
        put = lambda t, r: w.p(x + d * (74 * r * np.cos(t) - 30) * g, 170 + 236 * r * np.sin(t) * g)
        rim = [put(t, 1 + .05 * hit * np.sin(9 * t + q)) for t in np.linspace(-1.45, 1.45, 25)]
        back = [w.p(x - d * 30 * g, 170 + 236 * s * g) for s in (.98, -.98)]
        cv2.fillPoly(shade, [np.array([*rim, *back]).astype(np.int32)], mid, cv2.LINE_AA)
        cv2.addWeighted(shade, (.24 + .3 * hit) * g, f, 1 - (.24 + .3 * hit) * g, 0, f)
        _ribbon(f, fx, rim, light, (11 + 12 * hit) * g * w.z)
        for r in (.72, .42):  # vân sáng lăn trên màn chắn
            pts = [put(t, r) for t in np.linspace(-1.3, 1.3, 17)]
            for a, b in zip(pts, pts[1:]):
                line(f, a, b, light, 2.4 * g * w.z)
                line(fx, np.array(a) / 2, np.array(b) / 2, _glow(col, .4 * g), 5 * w.z)
        for n in range(int(18 * hit)):
            r = RR[(n * 37 + 11) % 6000]
            a = np.array(put((r[0] - .5) * 2.6, 1))
            line(f, a, a + np.array([d * (40 + 90 * r[1]), -60 * (r[2] - .5)]) * hit * w.z, light, 4 * hit * w.z)
        return f

    return run


def bless(m, a, col):
    """Dòng sáng từ con thú rót xuống người bị thương."""
    light = tones(col)[2]

    def run(f, fx, w, q, i):
        g = min(1., (q - m.t0 - 10) / 10, (m.t2 + 12 - q) / 12)
        if g <= 0:
            return f
        goal = a.at(q)[CHEST]
        for n in range(46):
            r = RR[(n * 43 + 3) % 6000]
            u = (q * .03 * (.7 + .6 * r[1]) + r[0]) % 1
            at = lambda s: w.p(*(m.mouth + (goal - m.mouth) * s + [70 * (r[2] - .5) * np.sin(np.pi * s) * 2, 60 * np.sin(np.pi * s) + 16 * np.sin(q * .15 + n)]))
            line(f, at(max(0, u - .05)), at(u), light, 5 * g * np.sin(np.pi * u) * w.z)
            circ(fx, np.array(at(u)) / 2, 11 * g * w.z, _glow(col, .3 * g))
        for r, s in ((110, .3), (70, .45)):
            circ(fx, np.array(w.p(*goal)) / 2, r * g * w.z / 2, _glow(col, s * g))
        return f

    return run
