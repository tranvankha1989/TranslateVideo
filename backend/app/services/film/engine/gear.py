"""Phụ kiện 2D gắn lên nhân vật: mũ mão, mặt nạ, cánh, đai lưng... và các mẫu áo choàng.

Mỗi món là một hàm vẽ quanh một điểm neo (đầu, cổ, vai, lưng, hông) nên dùng chung cho cả ba cách làm nhân vật.
Đơn vị: phần đầu tính theo bán kính sọ, phần thân tính theo nửa bề ngang vai.
"""
from types import SimpleNamespace

import cv2
import numpy as np

from .draw import RR, U, bgr, circ, line, poly
from .motion import HEAD, HIP, NECK

MAX = 6
# món: (lớp vẽ, màu gốc). back: sau lưng, behind: sát sau đầu, body: trên thân, head: trên đầu, front: trước cả tay gần
GEAR = {
    "crown": ("head", "#f2c14e"), "jade_crown": ("head", "#9fe0c4"), "headband": ("head", "#c23a3a"), "hat": ("head", "#e2c484"),
    "horns": ("head", "#3a2430"), "halo": ("behind", "#ffd86a"), "flower": ("head", "#f28fb0"),
    "mask": ("head", "#f4f0e6"), "eyepatch": ("head", "#3a2a24"), "veil": ("head", "#2a2f45"),
    "scarf": ("front", "#c23a3a"), "beads": ("front", "#8a4b2a"), "fur": ("front", "#efeae0"), "pauldron": ("front", "#8d97ab"),
    "wings": ("back", "#f4f6ff"), "demon_wings": ("back", "#5a1420"), "back_sword": ("back", "#4a6a9a"), "banners": ("back", "#b8302c"), "pack": ("back", "#a8773f"),
    "sash": ("body", "#b8302c"), "gourd": ("front", "#c98b3c"), "jade": ("front", "#5fc79a"),
}
CAPES = ("plain", "royal", "feather", "split", "bat", "flame", "star", "short")
FLY = {"headband": (9, 7.5), "scarf": (11, 12.0), "sash": (8, 8.5)}  # món có dải bay: (số mắt, độ dài mỗi mắt)


def shade(col, k):
    return tuple(float(min(255, x * k)) for x in col)


class Pen:
    """Bút vẽ có viền mực; mono = bóng đặc một màu (tàn ảnh, khung va chạm)."""

    def __init__(s, im, w, mono=None, rim=None):
        s.im, s.w, s.mono, s.rim = im, max(1.2, w), mono, rim

    def fill(s, pts, col, ink=None):
        pts = np.asarray(pts, float)
        poly(s.im, pts, s.mono or col)
        if not s.mono and ink is not False:
            cv2.polylines(s.im, [np.round(pts * 16).astype(np.int32)], True, s.rim or ink or shade(col, .3), max(1, int(round(s.w))), cv2.LINE_AA, 4)

    def dot(s, c, r, col, ink=True):
        if ink and not s.mono:
            circ(s.im, c, r + s.w * .7, s.rim or shade(col, .3))
        circ(s.im, c, r, s.mono or col)

    def line(s, a, b, col, w):
        line(s.im, a, b, s.mono or col, w)

    def path(s, pts, col, w, ink=True):
        for c, wd in (((shade(col, .3), w + s.w * 1.6), (col, w)) if ink and not s.mono else ((col, w),)):
            for a, b in zip(pts, pts[1:]):
                s.line(a, b, c, wd)


def trail(c, CLK, wind, root, n, seg):
    """Dải vải bay: chuỗi mắt xích bay ngược hướng di chuyển, có quán tính."""
    seg, o, P, side = seg * c.k, [], None, None
    for i, q in enumerate(CLK):
        r, f = root(c.at(q)), c.f(q)
        side = f if side is None else side + (f - side) * .15
        if P is None or np.linalg.norm(P[0] - r) > 260:
            P = np.array([r + [-side * seg * .8 * k, -seg * .5 * k] for k in range(n)], float)
            Q = P.copy()
        for _ in range(3):
            w = np.array([-side * (1.0 + .5 * np.sin(i / 7)), .2 + .9 * np.sin(i / 4.3)]) + wind * np.array([-1.6 - np.sin(i / 5), .5 + 1.4 * np.sin(i / 2.7)])
            vel, Q = (P - Q) * .86, P.copy()
            P = P + vel + w * np.linspace(.3, 1, n)[:, None] * .42 + [0, -.34]
            for _ in range(6):
                P[0] = r
                d = P[1:] - P[:-1]
                e = d * (1 - seg / (np.linalg.norm(d, axis=1)[:, None] + 1e-6)) * .5
                P[1:] -= e
                P[:-1] += e
            P[0] = r
            P[:, 1] = np.maximum(P[:, 1], 5)
        o.append(P.copy())
    return o


ROOT = {"headband": lambda p: p[HEAD], "scarf": lambda p: p[NECK], "sash": lambda p: p[HIP]}


def setup(c, CLK, wind=0.0):
    """Tính trước chuyển động của các dải bay cho cả cảnh."""
    c.ribbons = {g["kind"]: trail(c, CLK, wind, ROOT[g["kind"]], *FLY[g["kind"]]) for g in c.look.get("gear") or [] if g["kind"] in FLY}


def anchors(v, c, p, i, fx, head=None, radius=None, half=None):
    """Các điểm neo trên màn hình. head, radius, half: đo từ hình vẽ của người dùng; trống là nhân vật không có hình."""
    z = v.z * c.k
    q = [np.array(v.p(*a)) for a in p]
    hu = U(q[HEAD] - q[NECK])
    bu = U(q[NECK] - q[HIP])
    turn = lambda u: np.array([-u[1], u[0]]) * fx
    drawn = head is not None
    return SimpleNamespace(z=z, fx=fx, i=i, v=v, c=c, drawn=drawn, H=np.asarray(head if drawn else q[HEAD]), r=radius or 31 * z, hu=hu, ht=turn(hu),
                           N=q[NECK], B=q[HIP], bu=bu, bt=turn(bu), s=float(np.clip(half * 1.3 if half else 19 * z, 15 * z, 36 * z)))


def tail(A, kind):
    """Dải bay trên màn hình, dời gốc về đúng điểm neo."""
    return np.array([A.v.p(*a) for a in A.c.ribbons[kind][min(A.i, len(A.c.ribbons[kind]) - 1)]])


def ribbon(pen, pts, wide, col, beat, taper=.35):
    d = np.gradient(pts, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-6
    s = np.linspace(0, 1, len(pts))  # sóng chạy dọc dải vải
    pts = pts + np.stack([-d[:, 1], d[:, 0]], 1) * (s * np.sin(beat - s * 6.5))[:, None] * wide * 1.1
    d = np.gradient(pts, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-6
    n = np.stack([-d[:, 1], d[:, 0]], 1) * np.linspace(1 - taper, 1, len(pts))[:, None] * wide
    pen.fill([*(pts + n), pts[-1] - d[-1] * wide * 1.2, *(pts - n)[::-1]], col)


# ── Đầu ─────────────────────────────────────────────────────────────────────
def _head(A, g):
    """Hệ toạ độ của đầu: (ngang về phía mặt, lên đỉnh), 1 = bán kính sọ."""
    o = A.H + (A.ht * g["x"] + A.hu * g["y"]) * A.r
    k = A.r * g["size"]
    return lambda a, b: o + A.ht * a * k + A.hu * b * k, k


def _brow(P, y, lift, a=1.0, n=9):
    """Đường cong ôm quanh trán."""
    return [P(np.sin(t) * a, y - lift * np.cos(t)) for t in np.linspace(-np.pi / 2, np.pi / 2, n)]


def crown(pen, A, g):
    P, k = _head(A, g)
    top = [P(x, y) for x, y in ((-.86, 1.5), (-.52, 1.12), (-.36, 1.68), (-.14, 1.16), (0, 1.86), (.14, 1.16), (.36, 1.68), (.52, 1.12), (.86, 1.5))]
    pen.fill([*top, *_brow(P, .78, .16, .74)[::-1]], g["col"])
    pen.path(_brow(P, .92, .16, .74), shade(g["col"], .72), k * .09, False)
    for x, y, r in ((0, 1.86, .1), (-.36, 1.68, .08), (.36, 1.68, .08), (-.86, 1.5, .07), (.86, 1.5, .07)):
        pen.dot(P(x, y), r * k, shade(g["col"], 1.25))
    pen.dot(P(0, .98), .13 * k, bgr(216, 48, 60))


def jade_crown(pen, A, g):
    P, k = _head(A, g)
    pen.path([P(-.85, 1.26), P(.85, 1.36)], bgr(236, 200, 110), k * .09)
    pen.dot(P(.88, 1.36), .1 * k, bgr(236, 200, 110))
    pen.fill([P(x, y) for x, y in ((-.34, .92), (-.44, 1.3), (-.26, 1.72), (0, 1.86), (.26, 1.72), (.44, 1.3), (.34, .92), (0, .84))], g["col"])
    pen.fill([P(x, y) for x, y in ((-.14, 1.08), (-.16, 1.4), (0, 1.62), (.16, 1.4), (.14, 1.08))], shade(g["col"], .7), False)


def headband(pen, A, g):
    P, k = _head(A, g)
    knot = P(-.93, .34)
    if A.c.ribbons.get("headband"):
        pts = tail(A, "headband")
        for m, turn in ((1., .12), (.8, -.1)):
            d = (pts - pts[0]) * m * max(1, k / (32 * A.z))
            d = d @ np.array([[np.cos(turn), np.sin(turn)], [-np.sin(turn), np.cos(turn)]])
            ribbon(pen, knot + d, .12 * k, shade(g["col"], .9 if turn > 0 else .75), A.i / 5 + turn * 9, .2)
    lo, hi = _brow(P, .34, .2, .98), _brow(P, .62, .2, .84)
    pen.fill([*lo, *hi[::-1]], g["col"])
    pen.dot(knot, .13 * k, shade(g["col"], .85))


def hat(pen, A, g):
    P, k = _head(A, g)
    col = g["col"]
    pen.fill([P(-1.75, .5), P(-.1, 1.75), P(.1, 1.75), P(1.75, .5), P(.85, .36), P(-.85, .36)], col)
    pen.fill([P(-1.68, .5), P(-.1, 1.7), P(-.25, .42), P(-.85, .38)], shade(col, .82), False)
    for f in (.35, .68):
        pen.line(P(-1.7 * f, 1.75 - 1.22 * f), P(1.7 * f, 1.75 - 1.22 * f), shade(col, .62), max(1, k * .05))


def horns(pen, A, g):
    P, k = _head(A, g)
    for s, col in ((-1, shade(g["col"], .8)), (1, g["col"])):
        out = [(.34, .78), (.86, 1.02), (1.14, 1.42), (1.02, 1.98), (.86, 1.56), (.62, 1.3), (.18, .98)]
        pen.fill([P(s * x, y) for x, y in out], col)
        for a, b in (((.62, .92), (.5, 1.2)), ((.92, 1.12), (.76, 1.42))):
            pen.line(P(s * a[0], a[1]), P(s * b[0], b[1]), shade(col, 1.7), max(1, k * .05))


def halo(pen, A, g):
    P, k = _head(A, g)
    beat = 1 + .03 * np.sin(A.i / 6)
    ring = [P(np.cos(t) * 1.62 * beat, .15 + np.sin(t) * 1.62 * beat) for t in np.linspace(0, 2 * np.pi, 49)]
    pen.path(ring, g["col"], k * .13, False)
    pen.path(ring, shade(g["col"], 1.5), k * .05, False)
    for n in range(12):
        t = n * np.pi / 6 + A.i / 90
        d = np.array([np.cos(t), np.sin(t)])
        e = np.array([-d[1], d[0]]) * .1
        a, b = d * 1.78 * beat, d * (2.14 if n % 2 else 2.42) * beat
        pen.fill([P(*(a + e + [0, .15])), P(*(b + [0, .15])), P(*(a - e + [0, .15]))], g["col"], False)


def flower(pen, A, g):
    P, k = _head(A, g)
    pen.path([P(-1.05, .5), P(-.4, 1.12)], bgr(236, 200, 110), k * .07)
    for n in range(3):
        pen.dot(P(-1.02, .32 - .2 * n + .03 * np.sin(A.i / 5 + n)), .065 * k, shade(g["col"], 1.2))
    o = P(-.5, .98)
    for n in range(5):
        t = n * 2 * np.pi / 5
        pen.dot(o + np.array([np.cos(t), np.sin(t)]) * .22 * k, .2 * k, g["col"])
    for n in range(5):
        t = n * 2 * np.pi / 5
        circ(pen.im, o + np.array([np.cos(t), np.sin(t)]) * .18 * k, .15 * k, pen.mono or shade(g["col"], 1.12))
    pen.dot(o, .11 * k, bgr(250, 214, 90), False)


def _face(A, g):
    """Như _head nhưng gốc ở giữa hai mắt: hình vẽ nhìn gần thẳng và mắt thấp, nhân vật không có hình nhìn nghiêng."""
    return _head(A, {**g, "x": g["x"] + (.12 if A.drawn else .3), "y": g["y"] - (.3 if A.drawn else -.02)})


def mask(pen, A, g):
    P, k = _face(A, g)
    x = 0
    edge = [(-.74, .3), (-.5, .5), (0, .42), (.5, .5), (.74, .3), (.66, -.1), (.36, -.3), (.1, -.16), (0, -.02), (-.1, -.16), (-.36, -.3), (-.66, -.1)]
    pen.fill([P(x + a, b) for a, b in edge], g["col"])
    if pen.mono:
        return
    for s in (-1, 1):
        pen.fill([P(x + s * a, b) for a, b in ((.16, .06), (.34, .2), (.58, .22), (.42, .02))], bgr(18, 14, 22), False)
        pen.line(P(x + s * .5, -.08), P(x + s * .34, -.24), bgr(200, 44, 50), max(1, k * .07))
    pen.fill([P(x, .4), P(x + .09, .24), P(x, .1), P(x - .09, .24)], bgr(200, 44, 50), False)


def eyepatch(pen, A, g):
    P, k = _face(A, g)
    x = -.3 if A.drawn else .12
    pen.path([P(-1.02 - (0 if A.drawn else .18), .62), P(x, .22), P(.8, .3)], g["col"], k * .09, False)
    pen.fill([P(x + np.cos(t) * .32, .08 + np.sin(t) * (.24 if np.sin(t) > 0 else .36)) for t in np.linspace(0, 2 * np.pi, 17)[:-1]], g["col"], shade(g["col"], 2.4))


def veil(pen, A, g):
    P, k = _head(A, g)
    w = .05 * np.sin(A.i / 6)
    pen.fill([*_brow(P, -.06, .1, .95), P(.72, -.6), P(.4 + w, -1.12), P(.12, -1.0), P(-.16 + w, -1.18), P(-.44, -.96), P(-.72, -.6)], g["col"])
    for a in (-.4, 0, .4):
        pen.line(P(a, -.3), P(a * .7 + w, -.88), shade(g["col"], .72), max(1, k * .05))


# ── Thân ────────────────────────────────────────────────────────────────────
def _torso(A, g, hip=False):
    """Hệ toạ độ của thân, gốc ở cổ (hoặc ở hông), 1 = nửa bề ngang vai."""
    k = A.s * g["size"]
    low = 0 if hip or not A.drawn else -.3  # hình vẽ đầu to: cằm che mất cổ
    o = (A.B if hip else A.N) + (A.bt * g["x"] + A.bu * (g["y"] + low)) * A.s
    return lambda a, b: o + A.bt * a * k + A.bu * b * k, k


def scarf(pen, A, g):
    P, k = _torso(A, g)
    if A.c.ribbons.get("scarf"):
        pts = tail(A, "scarf")
        ribbon(pen, pts + P(-.5, 0) - pts[0], .34 * k, shade(g["col"], .85), A.i / 5, .4)
    pen.fill([P(np.cos(t) * 1.0, .1 + np.sin(t) * .4) for t in np.linspace(0, 2 * np.pi, 15)[:-1]], g["col"])
    for a in (-.45, .1, .6):
        pen.line(P(a - .12, .36), P(a + .12, -.16), shade(g["col"], .68), max(1, k * .09))


def beads(pen, A, g):
    P, k = _torso(A, g)
    sway = .06 * np.sin(A.i / 7)
    for t in np.linspace(-.12, np.pi + .12, 13):
        big = abs(t - np.pi / 2) < .1
        pen.dot(P(np.cos(t) * .82 + sway * np.sin(t), .05 - np.sin(t) * 1.5), (.24 if big else .165) * k, bgr(236, 196, 96) if big else g["col"])


def fur(pen, A, g):
    P, k = _torso(A, g)
    puffs = [P(np.cos(t) * 1.15, np.sin(t) * .34) for t in np.linspace(.3, 2 * np.pi + .3, 13)[:-1]]
    for o in puffs:
        pen.dot(o, .4 * k, g["col"])
    for o in puffs:  # che nét viền bên trong cho thành một khối lông
        circ(pen.im, o, .38 * k, pen.mono or g["col"])
    pen.fill([P(np.cos(t) * 1.1, np.sin(t) * .3) for t in np.linspace(0, 2 * np.pi, 17)[:-1]], g["col"], False)
    for a in (-.95, -.5, 0, .5, .95):
        pen.line(P(a, .12), P(a * 1.08, -.22), shade(g["col"], .8), max(1, k * .07))


def pauldron(pen, A, g):
    P, k = _torso(A, g)
    for s, m in ((-1, .82), (1, 1.)):
        for y, w in ((-.72, .42), (-.4, .52), (0, .62)):  # ba lớp giáp chồng nhau
            pen.fill([P(s * 1.12 + np.cos(t) * w, y - .1 + np.sin(t) * .52) for t in np.linspace(0, np.pi, 9)], shade(g["col"], m * (.8 if y else 1)))
        pen.fill([P(s * .98, .36), P(s * 1.34, .98), P(s * 1.42, .28)], shade(g["col"], m * 1.2))


def sash(pen, A, g):
    P, k = _torso(A, g, True)
    if A.c.ribbons.get("sash"):
        pts = tail(A, "sash")
        for m, turn in ((1., .1), (.78, -.16)):
            d = (pts - pts[0]) * m @ np.array([[np.cos(turn), np.sin(turn)], [-np.sin(turn), np.cos(turn)]])
            ribbon(pen, P(.55, .3) + d, .22 * k, shade(g["col"], .92 if turn > 0 else .76), A.i / 5 + turn * 9, .3)
    pen.fill([P(-.98, .14), P(-.98, .6), P(0, .5), P(.98, .6), P(.98, .14), P(0, .02)], g["col"])
    pen.dot(P(.55, .32), .2 * k, shade(g["col"], 1.15))


def _hang(A, P, k, n):
    """Vật treo ở hông đung đưa: điểm treo và hướng rủ (luôn xuống dưới)."""
    a = .22 * np.sin(A.i / 6 + n) - .1 * A.fx
    return P(.72, .3), np.array([np.sin(a), np.cos(a)]) * k, np.array([np.cos(a), -np.sin(a)]) * k


def gourd(pen, A, g):
    P, k = _torso(A, g, True)
    o, d, e = _hang(A, P, k, 0)
    pen.line(o, o + d * .5, shade(bgr(180, 40, 40), 1), max(1.5, k * .1))
    pen.dot(o + d * 1.36, .56 * k, g["col"])
    pen.dot(o + d * .72, .34 * k, g["col"])
    circ(pen.im, o + d * 1.2, .34 * k, pen.mono or g["col"])
    pen.path([o + d * .98 - e * .26, o + d * .98 + e * .26], bgr(200, 44, 44), .15 * k, False)
    pen.fill([o + d * .26 - e * .12, o + d * .26 + e * .12, o + d * .46 + e * .12, o + d * .46 - e * .12], shade(g["col"], .55))
    circ(pen.im, o + d * 1.2 - e * .2, .11 * k, pen.mono or shade(g["col"], 1.5))


def jade(pen, A, g):
    P, k = _torso(A, g, True)
    o, d, e = _hang(A, P, k, 2)
    pen.line(o, o + d * .5, bgr(200, 44, 44), max(1.5, k * .1))
    for n in (-.16, -.05, .05, .16):  # tua rua
        pen.line(o + d * 1.05, o + d * 1.9 + e * n * 1.6, bgr(200, 44, 44), max(1, k * .09))
    pen.dot(o + d * .82, .36 * k, g["col"])
    pen.dot(o + d * .82, .12 * k, shade(g["col"], .4), False)


# ── Lưng ────────────────────────────────────────────────────────────────────
def _spread(A, P, s, beat):
    """Hệ toạ độ của một bên cánh: (xoè ra, lên cao). Cánh phía trước ngực hẹp hơn vì người đang nghiêng."""
    wide, c, d = (.62 if s > 0 else 1.0), np.cos(beat), np.sin(beat)
    return lambda a, b: P(s * (.25 + (a * c - b * d) * wide), -.5 + a * d + b * c)


def wings(pen, A, g):
    P, k = _torso(A, g)
    beat = .13 * np.sin(A.i / 7)
    lead = np.array([(0, 0), (.5, 1.2), (1.2, 2.2), (2.1, 2.8), (3.1, 2.9), (4.0, 2.5)])  # xương cánh, từ vai ra đầu cánh
    along = lambda t: np.array([np.interp(t * 5, range(6), lead[:, m]) for m in (0, 1)])
    for s in (1, -1):
        W, col = _spread(A, P, s, beat), shade(g["col"], .84 if s > 0 else 1)
        for row, (count, long, tone) in enumerate(((10, 1., .9), (8, .56, .97))):  # lông dài rồi tới lớp lông ngắn phủ trên
            for n in range(count):
                t = (n + .6) / count
                o = along(t)
                a = -1.75 + 1.35 * t ** 1.4  # sát vai lông rủ xuống, đầu cánh lông vươn ra
                d = np.array([np.cos(a), np.sin(a)])
                m, L, w = np.array([-d[1], d[0]]), (2.0 + 1.5 * t) * long, .30
                pts = [(0, -.7), (.55, -1), (.85, -.8), (1, -.1), (.93, .55), (.6, 1), (0, .7)]
                pen.fill([W(*(o + d * L * x + m * w * y)) for x, y in pts], shade(col, tone), shade(col, .45))
        bone = [W(*along(t)) for t in np.linspace(0, 1, 12)]
        pen.path(bone, col, .42 * k)


def demon_wings(pen, A, g):
    P, k = _torso(A, g)
    beat = .14 * np.sin(A.i / 7)
    for s, dim in ((1, .72), (-1, 1.)):
        W, col = _spread(A, P, s, beat), shade(g["col"], dim)
        root = W(0, 0)
        at = lambda t, L: W(np.cos(t) * L, np.sin(t) * L)
        elbow = at(1.05, 3.3)
        tips = [at(.62, 5.4), at(.16, 5.0), at(-.3, 4.2), at(-.78, 2.9)]
        edge = [root, elbow, tips[0]]
        for a, b in zip(tips, tips[1:]):  # màng da võng giữa các xương
            edge += [(a + b) / 2 + (root - (a + b) / 2) * .26, b]
        pen.fill(edge, col)
        for q in tips:
            pen.path([elbow, q], shade(col, 1.55), max(1.5, .1 * k), False)
        pen.path([root, elbow, tips[0]], shade(col, .62), .24 * k)
        pen.fill([elbow + A.bt * .16 * k, elbow + A.bu * .8 * k, elbow - A.bt * .16 * k], shade(g["col"], 1.9))


def back_sword(pen, A, g):
    P, k = _torso(A, g)
    d, o = U(A.bt * -.62 + A.bu * .78), P(0, -1.2)
    m = np.array([-d[1], d[0]]) * k
    bar = lambda a, b, w, col: pen.fill([o + d * a * k + m * w, o + d * b * k + m * w, o + d * b * k - m * w, o + d * a * k - m * w], col)
    gold = bgr(226, 182, 88)
    bar(-3.6, 2.1, .25, g["col"])
    bar(-3.7, -3.2, .3, gold)
    bar(1.7, 2.1, .3, gold)
    bar(2.2, 3.5, .15, bgr(70, 44, 38))
    bar(2.1, 2.36, .58, gold)
    pen.dot(o + d * 3.62 * k, .2 * k, gold)
    sway = np.array([np.sin(A.i / 6) * .3 - A.fx * .3, 1]) * k
    pen.path([o + d * 3.7 * k, o + d * 3.7 * k + sway * .7, o + d * 3.7 * k + sway * 1.5 - A.bt * .2 * k], bgr(200, 44, 44), .13 * k, False)


def banners(pen, A, g):
    P, k = _torso(A, g)
    for a in (-.86, .86, -.36, .36):  # bốn lá cờ xoè sau lưng như võ tướng
        d = A.bt * np.sin(a) + A.bu * np.cos(a)
        side = A.bt * np.sign(a)
        o, top = P(0, -.9), P(0, -.9) + d * 5.0 * k
        pen.path([o, top], bgr(120, 84, 52), .1 * k)
        low = o + d * 2.7 * k
        wave = lambda t: A.bu * .16 * k * np.sin(A.i / 4 + t * 4 + a * 5)
        pen.fill([top, top + side * .9 * k + wave(.5), low + (top - low) * .42 + side * 1.9 * k + wave(1), low + side * .8 * k + wave(.5), low], shade(g["col"], 1 if abs(a) < .5 else .82))
        pen.dot(low + (top - low) * .5 + side * .55 * k, .22 * k, bgr(244, 206, 104), False)
        pen.fill([top + d * .7 * k, top + side * .16 * k, top - side * .16 * k], bgr(230, 230, 236))


def pack(pen, A, g):
    P, k = _torso(A, g)
    x = -1.35
    pen.fill([P(x + a, b) for a, b in ((-.9, .5), (.8, .5), (.8, -2.6), (-.9, -2.6))], g["col"])
    for b in (0, -.55, -1.1, -1.65, -2.2):
        pen.line(P(x - .86, b), P(x + .76, b), shade(g["col"], .68), max(1, .08 * k))
    pen.path([P(x + np.cos(t) * 1.05, .5 + np.sin(t) * .5) for t in np.linspace(0, np.pi, 9)], shade(g["col"], 1.2), .22 * k)
    pen.fill([P(x + a, b) for a, b in ((-1.02, .72), (.92, .72), (.92, .42), (-1.02, .42))], shade(g["col"], .7))


DRAW = {k: globals()[k] for k in GEAR}


def draw(im, A, layer, mono=None, rim=None):
    pen = Pen(im, 2 * A.z, mono, rim)
    for g in A.c.look.get("gear") or []:
        if GEAR[g["kind"]][0] == layer:
            DRAW[g["kind"]](pen, A, g)
    if layer == "front" and A.c.cape is not None and A.c.look.get("cape_style") == "royal":
        fur(pen, A, {"size": .95, "x": 0, "y": 0, "col": bgr(240, 234, 222)})


# ── Áo choàng ───────────────────────────────────────────────────────────────
LONG = {"short": .56, "royal": 1.14, "plain": 1.08, "star": 1.1, "split": 1.12}
WIDE = {"short": .8, "bat": 1.3, "royal": 1.12, "star": 1.1}


def _hem(style, L, R, d, z, i):
    """Các điểm dọc gấu áo từ mép trái sang mép phải."""
    if style == "feather":
        n = 7
        return [q for k in range(n) for q in (L + (R - L) * (k + .5) / n + d * z * (20 + 8 * RR[40 + k][0]), L + (R - L) * (k + 1) / n - d * z * 4)][:-1]
    if style == "bat":
        n = 4  # vòm cong giữa các xương
        return [L + (R - L) * (k + m / 5) / n - d * z * (30 * 4 * m / 5 * (1 - m / 5) - 10) for k in range(n) for m in range(6)][1:-1]
    if style == "split":
        return [L + (R - L) * .22 + d * z * 34, L + (R - L) * .5 - d * z * 82, L + (R - L) * .78 + d * z * 34]
    if style == "flame":
        return [L + (R - L) * k / 8 for k in range(1, 8)]
    return [L + (R - L) * k / 8 + d * z * 9 * np.sin(np.pi * k / 8) for k in range(1, 8)]


def draw_cape(im, pt, z, i, col, style, trim, mono=None, rim=None, gale=0.):
    """pt: đường sống lưng của áo trên màn hình, từ cổ xuống gấu."""
    n = len(pt)
    d = np.gradient(pt, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-6
    nn = np.stack([-d[:, 1], d[:, 0]], 1)
    s = np.arange(n) / (n - 1)
    wd = ((11 + 37 * s ** .75) * WIDE.get(style, 1))[:, None] * z
    if gale > 0:  # gió lớn: cả tấm vải uốn thành sóng, hai mép không song song, gấu xoè nhọn ra
        w = lambda a, lag: (np.sin(s * a - i / 4.2 + lag) * s ** .8)[:, None] * gale * z
        t = np.linspace(0, n - 1, 26)
        more = lambda A: np.stack([np.interp(t, np.arange(n), A[:, k]) for k in (0, 1)], 1)
        base_, d, nn, wd, s = more(pt), more(d), more(nn), np.interp(t, np.arange(n), wd[:, 0])[:, None], t / (n - 1)
        n = len(t)
        pt = base_ + nn * w(5.2, 0) * 13
        flare = 1 - gale * (.30 - .18 * s[:, None] ** 2)
        L, R = pt + nn * (wd * flare + w(7.5, .9) * 10), pt - nn * (wd * flare + w(6.4, 2.6) * 11)
        L, R = L - d * (s ** 4)[:, None] * 22 * z * gale, R + d * (s ** 4)[:, None] * 30 * z * gale  # một góc áo vểnh dài ra như đuôi cờ
    else:
        L, R = pt + nn * wd, pt - nn * wd
    hem = [np.asarray(h) for h in _hem(style, L[-1], R[-1], d[-1], z, i)]
    if gale > 0 and style in ("royal", "plain"):
        a, b = L[-1], R[-1]
        t = np.linspace(0, 1, 12)[1:-1]
        hem = [a + (b - a) * u + d[-1] * z * gale * 13 * np.sin(u * 3 * np.pi + i / 4.) * np.sin(np.pi * u) ** .5 for u in t]
    edge = np.array([*L, *hem, *R[::-1]])
    if mono:
        poly(im, edge, mono)
        return
    pen = Pen(im, 2.4 * z, None, rim)
    pen.fill(edge, col, shade(col, .4))
    at = lambda a, b: np.array([np.interp(a, s, pt[:, k] + nn[:, k] * wd[:, 0] * b) for k in (0, 1)])
    if style == "feather":
        for row in range(5):
            for m in range(5 + row % 2):
                b, a = -.8 + 1.6 * m / (4 + row % 2), .24 + .16 * row
                o, w = at(a, b), .2 * np.interp(a, s, wd[:, 0])
                q = at(min(1, a + .16), b)
                t = U(q - o)
                e = np.array([-t[1], t[0]]) * w
                pen.fill([o - e, o + e, q + e * .7, q + t * w * .7, q - e * .7], shade(col, 1.5 - .13 * row), shade(col, .55))
    elif style == "bat":
        for b in (-.5, 0, .5):
            pen.path([at(a, b) for a in np.linspace(0, 1, 7)], shade(col, 1.6), 3 * z, False)
    elif style == "star":
        for m in range(22):
            r = RR[300 + m]
            tw = .55 + .45 * np.sin(i / 5 + m * 1.7)
            o, w = at(.15 + .82 * r[0], -.85 + 1.7 * r[1]), (1.4 + 3.4 * r[2]) * z * tw
            poly(im, [o + [0, -2.4 * w], o + [.5 * w, 0], o + [0, 2.4 * w], o - [.5 * w, 0]], shade(trim, 1.3))
            poly(im, [o + [-2.4 * w, 0], o + [0, .5 * w], o + [2.4 * w, 0], o - [0, .5 * w]], shade(trim, 1.3))
    else:
        for b, w in ((-.55, 5), (.05, 7), (.6, 4)):
            pen.path([at(a, b) for a in np.linspace(.14, .96 - .18 * gale, 7)], shade(col, .74), w * z, False)
    if style == "flame":
        side, w = R[-1] - L[-1], np.linalg.norm(R[-1] - L[-1]) / 7
        e = side / (np.linalg.norm(side) + 1e-6)
        for m, c in ((1., bgr(214, 58, 24)), (.68, bgr(255, 142, 34)), (.38, bgr(255, 226, 110))):
            for k in range(8):
                o = L[-1] + side * k / 7 - d[-1] * 8 * z
                h = (24 + 16 * np.sin(i / 2.3 + k * 2.1)) * z * m
                lean = e * w * .5 * np.sin(i / 3.1 + k) * m
                poly(im, [o - e * w * .85 * m, o - d[-1] * w * m, o + e * w * .85 * m, o + e * w * .5 * m + d[-1] * h * .5 + lean * .4, o + d[-1] * h + lean, o - e * w * .5 * m + d[-1] * h * .5 + lean * .4], c)
    elif style != "feather":
        border = [L[k] for k in range(1, n)] + hem + [R[k] for k in range(n - 1, 0, -1)]
        pen.path([q + (at(.6, 0) - q) * .035 for q in border], trim, (7 if style == "royal" else 4) * z, False)
    if style == "royal":
        o, w = at(.62, 0), 15 * z  # huy hiệu giữa lưng
        t = U(at(.7, 0) - o)
        e = np.array([-t[1], t[0]])
        pen.fill([o - t * w * 1.3, o + e * w, o + t * w * 1.3, o - e * w], trim)
        pen.fill([o - t * w * .6, o + e * w * .45, o + t * w * .6, o - e * w * .45], col, False)
