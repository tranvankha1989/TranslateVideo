"""Vết thương: vết chém, máu rỉ ở miệng, máu bắn ra rồi rơi xuống đất. Mức 1 xây xát, 2 bị thương nặng, 3 nguy kịch."""
import cv2
import numpy as np

from .draw import RR, U, bgr, circ, line, poly
from .motion import CHEST, HEAD, HIP, NECK, RE, RK

RED = (bgr(196, 16, 34), bgr(92, 0, 16))
DEEP = (bgr(84, 0, 14), bgr(40, 0, 8))  # người màu đỏ tươi thì máu phải sẫm mới nhìn ra


def color(look) -> tuple:
    return DEEP if np.hypot(*(np.array(look["color"][1:], float) - RED[0][1:])) < 70 and look["color"][0] < 110 else RED


def _cut(f, a, b, w, cols, drip=0., z=1.):
    """Vết chém hai đầu nhọn, có giọt chảy xuống."""
    a, b = np.array(a, float), np.array(b, float)
    d = U(b - a)
    n = np.array([-d[1], d[0]])
    m = (a + b) / 2
    for k, c in ((1.9, cols[1]), (1, cols[0])):
        poly(f, [a - d * w * k * .6, m + n * w * k * .5, b + d * w * k * .6, m - n * w * k * .5], c)
    if drip > 0:
        for u, long in ((.35, .7), (.62, 1.)):
            p = a + (b - a) * u
            q = p + [0, 26 * z * drip * long]
            line(f, p, q, cols[0], w * .42)
            circ(f, q, w * .3, cols[0])


def paint(f, v, c, p, q, level, since):
    """Vẽ lên người đang mang vết thương: ít nét mà rõ, vì người que nhỏ nên nhiều vết là thành bê bết.

    1 = một vết xước ở tay | 2 = một vết chém ở ngực, máu rỉ khoé miệng | 3 = thêm vết ở chân, vết ngực dài hơn.
    `since` là lúc bị thương gần nhất, để máu chảy dài dần."""
    cols, z = color(c.look), v.z * c.k
    side = c.f(q)
    old = q - since
    drip = min(1., max(0., old / 30)) * min(1., max(0., (110 - old) / 30)) if since > 0 else 0.  # máu chỉ chảy một lúc sau khi trúng đòn, rồi khô
    pt = lambda o: np.array(v.p(*o))
    along = lambda a, b, u, off: pt(p[a] + (p[b] - p[a]) * u) + np.array(off) * z
    if level < 2:
        arm = along(NECK, RE, .6, (0, 0))
        _cut(f, arm + [-7 * z, -4 * z], arm + [7 * z, 4 * z], 2.6 * z, cols)
        return
    end = .6 if level > 2 else .5
    _cut(f, along(NECK, HIP, .2, (-9 * side, 0)), along(NECK, HIP, end, (9 * side, 0)), 3 * z, cols, drip * .5, z)
    if level > 2:
        leg = along(HIP, RK, .55, (0, 0))
        _cut(f, leg + [-7 * z, 4 * z], leg + [7 * z, -3 * z], 2.8 * z, cols)
    if drip <= 0:
        return
    up = pt(p[HEAD]) - pt(p[NECK])
    up = up / max(1e-6, np.hypot(*up))
    fore = np.array([-up[1], up[0]]) * side
    mouth = pt(p[HEAD]) + fore * 13 * z - up * 21 * z
    tip = mouth + np.array([-1.5 * side, 6 + 9 * drip]) * z
    line(f, mouth, tip, cols[0], 2.4 * z)
    circ(f, tip, 1.7 * z, cols[0])


def spray(f, v, q, bursts, ground: bool):
    """Máu bắn: ground=True vẽ vệt đã rơi xuống đất (nằm sau người), False vẽ giọt đang bay."""
    for n, (t0, x, y, way, count, cols) in enumerate(bursts):
        s = q - t0
        if s < 0:
            continue
        for k in range(count):
            r = RR[(k * 43 + n * 311 + 17) % 6000]
            vx, vy = way * (2 + 13 * r[0]) + (r[1] - .5) * 7, 3 + 15 * r[2]
            fall = (vy + np.sqrt(vy * vy + 3.6 * max(1., y - 4))) / 1.8  # y + vy.t - 0,9.t² = 4
            size = 1.6 + 2.6 * r[3]
            if s >= fall and ground:
                grow = min(1., (s - fall) / 5)
                o = v.p(x + vx * fall, 1 - 22 * r[4])
                axes = (max(1, int(size * 2.1 * grow * v.z)), max(1, int(size * .7 * grow * v.z)))
                cv2.ellipse(f, [int(i) for i in o], axes, 0, 0, 360, cols[1], -1, cv2.LINE_AA)
            elif s < fall and not ground:
                at = lambda t: v.p(x + vx * t, y + vy * t - .9 * t * t)
                line(f, at(max(0, s - 1.3)), at(s), cols[0], size * v.z)


def gush(f, v, q, bursts):
    """Máu toé thành chùm nhọn ngay chỗ trúng đòn, nở nhanh rồi rút trong chưa tới nửa giây."""
    for n, (t0, who, way, cols) in enumerate(bursts):
        s = q - t0
        if not 0 <= s < 13:
            continue
        grow, z = min(1., (s + 1.5) / 4), v.z * who.k
        thin = 1 - max(0., (s - 4) / 9)
        o = np.array(v.p(*who.at(t0)[CHEST]))  # toé ở chỗ trúng đòn, không dính theo người đang văng đi
        for col, wide, long in ((cols[1], 1.35, 1.06), (cols[0], 1., 1.)):
            for k in range(9):
                r = RR[(k * 29 + n * 173 + 5) % 6000]
                g = (r[0] - .5) * 2.5 + .25
                d = np.array([way * np.cos(g), -np.sin(g)])
                side = np.array([-d[1], d[0]])
                near, far = max(0., s - 5) * 9 * z, (36 + 72 * r[1]) * grow * long * z
                w = (3 + 4 * r[2]) * wide * thin * z
                m = o + d * (near + far * .3)
                poly(f, [o + d * near, m + side * w, o + d * (near + far), m - side * w], col)
                for m, gap in ((0, 1.14), (1, 1.42)):  # giọt văng ra trước đầu tia
                    circ(f, o + (d + side * (r[3 + m] - .5) * .3) * (near + far * gap), max(1., (5 - 1.6 * m) * r[4 - m] * wide * thin * z), col)


def dizzy(f, v, p, q, k):
    """Phim hài, phim thiếu nhi: không máu, chỉ có sao xoay trên đầu."""
    from .elements import MARKS

    for n in range(3):
        t = q * .16 + n * 2.09
        o = np.array(v.p(p[HEAD, 0] + 44 * k * np.cos(t), p[HEAD, 1] + (52 + 9 * np.sin(t)) * k))
        poly(f, [o + np.array([a, -b]) * 9 * k * v.z for a, b in MARKS["star"][0]], bgr(255, 214, 70))
