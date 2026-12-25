"""Tranh động cho lời kể: làng quê, làng cháy, tông môn, rồng, chiến trận, vết nứt trời đất, thần binh, điềm báo.

Mỗi hàm nhận (f, fx, v, u, q, key): u chạy 0 → 1 trong lúc tranh hiện, q là nhịp phim; trả về khung đã vẽ.
"""
import cv2
import numpy as np

from . import arms
from . import draw as D
from .draw import RR, TALL, Ht, W, bgr, bolt, circ, line, poly

DARK = ("night", "harbor", "red", "abyss", "storm")


def glow(fx, c, r, col):
    from .stage import quang

    quang(fx, (c[0] / 2, c[1] / 2), max(8, r / 2), col)


def haze(f, v, puffs, col):
    """Khói, mây mềm: puffs là (x, y, bán kính, độ đậm 0..1)."""
    M = np.zeros((Ht // 8, W // 8), np.float32)
    for x, y, r, a in puffs:
        c, R = np.array(v.p(x, y)) / 8, r * v.z / 8
        if a > .02 and -R < c[0] < W / 8 + R and -R < c[1] < Ht / 8 + R:
            L = np.zeros_like(M)
            circ(L, c, max(R, .8), float(a))
            M = M + L * (1 - M)
    M = cv2.GaussianBlur(M, (0, 0), 2.2)
    return D.over(f, col, cv2.resize(M * 255, (W, Ht)).clip(0, 255).astype(np.uint8))


def figure(f, v, x, y, k, side, q, seed, col, run=False, arm="spear", cloak=None):
    """Bóng một người đang đứng hoặc chạy, giơ vũ khí."""
    r = RR[(seed * 37 + 11) % 6000]
    ph = q * (.42 if run else .08) + r[0] * 6
    s, bob = np.sin(ph), abs(np.cos(ph)) * (9 if run else 2)
    p = lambda a, b: v.p(x + a * k * side, y + (b + bob) * k)
    if not -140 < p(0, 0)[0] < W + 140:
        return
    w, lean = 15 * k * v.z, 24 if run else 4
    if cloak:
        poly(f, [p(lean, 172), p(lean - 26, 168), p(-54 - 22 * run + 8 * np.sin(ph * .7), 40), p(-14, 52)], cloak)
    for g in (s, -s):
        knee = (26 * g + 12 * run, 48) if run else (9 * np.sign(g or 1), 48)
        foot = (62 * g - 6, 10 + 26 * max(0, -g)) if run else (16 * np.sign(g or 1), -bob)
        line(f, p(0, 96), p(*knee), col, w)
        line(f, p(*knee), p(*foot), col, w)
    line(f, p(0, 94), p(lean, 172), col, w * 1.2)
    circ(f, p(lean + 6, 206), 26 * k * v.z, col)
    hand = (lean + 44, 158 + 10 * s) if run else (lean + 32, 124)
    line(f, p(lean, 164), p(*hand), col, w * .85)
    line(f, p(lean, 164), p(lean - 30, 124 - 8 * s), col, w * .85)
    if arm == "spear":
        a, b = ((hand[0] - 90, hand[1] - 16), (hand[0] + 130, hand[1] + 26)) if run else ((hand[0], 4), (hand[0] + 4, 300))
        line(f, p(*a), p(*b), col, 6 * k * v.z)
        d = np.array(b, float) - a
        d /= np.linalg.norm(d)
        n = np.array([-d[1], d[0]])
        poly(f, [p(*(b + n * 9)), p(*(b + d * 42)), p(*(b - n * 9))], col)
    elif arm == "sword":
        tip = (hand[0] + 60, hand[1] + 104) if run else (hand[0] + 34, 26)
        line(f, p(*hand), p(*tip), col, 9 * k * v.z)


def _house(f, fx, v, x, y, k, col, roof, lit, q, seed):
    p = lambda a, b: v.p(x + a * k, y + b * k)
    if not -300 < p(0, 0)[0] < W + 300:
        return
    poly(f, [p(-120, 0), p(120, 0), p(112, 118), p(-112, 118)], col)
    poly(f, [p(-186, 104), p(-150, 122), p(-86, 196), p(86, 196), p(150, 122), p(186, 104), p(140, 104), p(-140, 104)], roof)
    line(f, p(-92, 198), p(92, 198), col, 9 * k * v.z)
    g = .82 + .18 * np.sin(q * .13 + seed)
    for a, w in ((-66, 26), (58, 26)):
        c = bgr(int(255 * g), int(196 * g), int(96 * g)) if lit else roof
        poly(f, [p(a - w, 44), p(a + w, 44), p(a + w, 86), p(a - w, 86)], c)
        line(f, p(a, 44), p(a, 86), col, 4 * k * v.z)
        if lit:
            glow(fx, p(a, 64), 90 * k * v.z, (.05 * g, .16 * g, .34 * g))
    poly(f, [p(-20, 0), p(20, 0), p(20, 76), p(-20, 76)], roof)


HOUSES = ((-660, 66, .72), (690, 70, .74), (-330, 74, .8), (330, 78, .82), (0, 84, .7), (-520, 6, 1.12), (500, 2, 1.16))
if TALL:
    HOUSES = ((-300, 78, .74), (290, 82, .76), (0, 90, .66), (-250, 14, 1.0), (262, 8, 1.06))


def village(f, fx, v, u, q, key):
    """Ngôi làng yên bình, khói bếp bay lên."""
    dark = key in DARK
    wall, roof = (bgr(58, 44, 58), bgr(28, 22, 36)) if dark else (bgr(196, 160, 124), bgr(94, 58, 58))
    smoke = []
    for n, (x, y, k) in enumerate(HOUSES):
        if n % 2 == 0:
            smoke += [(x + 60 * k + 50 * h + 14 * np.sin(h * 8 + n), y + (205 + 340 * h) * k, (12 + 34 * h) * k, .75 * (1 - h) * min(1, h * 6))
                      for h in ((q * .006 + m / 12 + RR[n][0]) % 1 for m in range(12))]
        _house(f, fx, v, x, y, k, wall, roof, dark, q, n)
    f = haze(f, v, smoke, bgr(120, 120, 140) if dark else bgr(238, 238, 242))
    for n in range(4):
        figure(f, v, (-170 + n * 130) * (.75 if TALL else 1.4), -8 - 10 * (n % 2), .56 if n % 3 else .4, 1 if n % 2 else -1, q, n, bgr(36, 30, 44), arm=None)
    return f


def burning(f, fx, v, u, q, key):
    """Ngôi làng bốc cháy, người dân bỏ chạy."""
    pulse = .82 + .18 * np.sin(q * .31) * np.sin(q * .17)
    glow(fx, v.p(0, 150), (900 if TALL else 1300) * v.z, (.03 * pulse, .12 * pulse, .34 * pulse))
    smoke = []
    for n in range(34):  # khói đen cuồn cuộn
        r = RR[(n * 23 + 4) % 6000]
        h = (q * .0045 * (.6 + r[1]) + r[0]) % 1
        smoke.append(((r[2] - .5) * (800 if TALL else 1700) + 240 * h, 190 + 800 * h, 60 + 120 * h, .8 * (1 - h) * min(1, h * 5)))
    f = haze(f, v, smoke, bgr(30, 18, 24))
    for n, (x, y, k) in enumerate(HOUSES):
        _house(f, fx, v, x, y, k, bgr(66, 30, 30), bgr(24, 14, 22), True, q * 3, n)
        for m, (a, b, sz) in enumerate(((-96, 150, 40), (0, 196, 54), (92, 150, 42), (-60, 60, 26), (60, 60, 26))):
            D.flame(f, fx, v, q + n * 40, lambda t, a=a, b=b, x=x, y=y, k=k: (x + a * k, y + b * k), .75, sz * k, 30 + n * 5 + m, 15, wind=(.9, 0), glow=.22)
    span = 760 if TALL else 1500
    for n in range(7):
        r = RR[(n * 41 + 7) % 6000]
        x = ((r[0] * span + q * 5.2) % span) - span / 2
        figure(f, v, x, -34 - 46 * r[1], .6 + .16 * r[1], 1, q, n, bgr(22, 12, 20), True, None)
    return f


def sect(f, fx, v, u, q, key):
    """Tông môn trên đỉnh núi: bậc đá dẫn lên cổng và đại điện ba tầng mái, mây trôi ngang."""
    dark = key in DARK
    rock, wall, roof, trim = (bgr(30, 28, 48), bgr(70, 48, 62), bgr(26, 22, 40), bgr(224, 170, 90)) if dark else (bgr(92, 104, 132), bgr(176, 72, 58), bgr(52, 62, 86), bgr(240, 200, 120))
    K = .92 if TALL else 1.
    p = lambda a, b: v.p(a * K, b * K)
    poly(f, [p(-640, -20), p(-500, 90), p(-420, 230), p(-300, 330), p(300, 330), p(430, 220), p(520, 80), p(640, -20)], rock)
    poly(f, [p(-640, -20), p(-500, 90), p(-420, 230), p(-300, 330), p(-250, 330), p(-330, 180), p(-420, -20)], bgr(*(int(c * .8) for c in rock[::-1])))
    glow(fx, p(0, 520), 620 * K * v.z, (.10, .20, .30))
    for n in range(16):  # bậc đá
        a, b = n / 16, (n + 1) / 16
        c = 214 - 6 * (n % 2) * 4 if not dark else 104 - 5 * (n % 2) * 4
        w0, w1 = 150 - 92 * a, 150 - 92 * b
        poly(f, [p(-w0, -20 + 350 * a), p(w0, -20 + 350 * a), p(w1, -20 + 350 * b), p(-w1, -20 + 350 * b)], bgr(c, c, min(255, c + 12)))
    y = 330
    for wd, h in ((230, 84), (166, 66), (104, 52)):
        poly(f, [p(-wd, y), p(wd, y), p(wd, y + h), p(-wd, y + h)], wall)
        for n in np.linspace(-.8, .8, 7):
            line(f, p(n * wd, y), p(n * wd, y + h), trim, 5 * v.z)
        if dark:
            glow(fx, p(0, y + h / 2), wd * 1.2 * v.z, (.04, .14, .30))
        y += h
        poly(f, [p(-wd * 1.42, y + 30), p(-wd * 1.12, y - 6), p(wd * 1.12, y - 6), p(wd * 1.42, y + 30), p(wd * .82, y + 34), p(wd * .5, y + 58), p(-wd * .5, y + 58), p(-wd * .82, y + 34)], roof)
        line(f, p(-wd * 1.12, y - 6), p(wd * 1.12, y - 6), trim, 5 * v.z)
        y += 46
    line(f, p(0, y), p(0, y + 54), trim, 8 * v.z)
    for s in (-1, 1):  # đèn lồng hai bên cổng
        line(f, p(s * 176, -20), p(s * 176, 150), roof, 13 * v.z)
        circ(f, p(s * 176, 160), 21 * v.z, bgr(236, 70, 50))
        glow(fx, p(s * 176, 160), 120 * v.z, (.05, .12, .45))
    line(f, p(-222, 146), p(222, 146), roof, 17 * v.z)
    mist = []
    for n in range(8):  # mây vắt ngang hai bên sườn núi
        r = RR[(n * 53 + 9) % 6000]
        x, y = ((r[0] * 1700 + q * (1.1 + r[1])) % 1700) - 850, 40 + 360 * r[2]
        mist += [((x + (m - 2) * 70) * K, (y + 10 * np.sin(m * 2 + n)) * K, 46 - 8 * abs(m - 2), .6 * np.clip((abs(x) - 190) / 160, 0, 1)) for m in range(5)]
    return haze(f, v, mist, bgr(150, 150, 190) if dark else bgr(255, 252, 246))


def dragon(f, fx, v, u, q, key):
    """Rồng thần uốn mình bay ngang trời."""
    body, belly, mane, lit = bgr(38, 150, 170), bgr(210, 240, 200), bgr(255, 210, 110), (.42, .36, .10)
    if key in ("red", "abyss", "ruins"):
        body, belly, mane, lit = bgr(150, 26, 34), bgr(255, 150, 70), bgr(255, 196, 80), (.06, .18, .62)
    reach = 620 if TALL else 1100
    head = -reach * .75 + reach * 1.35 * u

    def at(s):  # s = khoảng cách tính từ đầu về đuôi
        x = head - s * (.62 if TALL else .8)
        return np.array(v.p(x, (600 if TALL else 415) + (150 if TALL else 95) * np.sin((s - q * 7) / (105 if TALL else 150)) + 40 * np.sin(q / 30)))

    size = lambda s: (46 * (1 - s / 1180) ** .7 + 3) * v.z * (.8 if TALL else 1)
    S = np.arange(0, 1170, 13)
    P = [at(s) for s in S]
    for s, c in zip(S[::9], P[::9]):
        glow(fx, c, size(s) * 5, tuple(.45 * k for k in lit))
    for s, a, b in zip(S[::-1], P[::-1], P[-2::-1]):
        line(f, a, b, body, size(s) * 1.7)
    for n, (s, a, b) in enumerate(zip(S, P, P[1:])):
        d = b - a
        nn = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-6)
        nn = nn if nn[1] < 0 else -nn
        line(f, a - nn * size(s) * .45, b - nn * size(s) * .45, belly, size(s) * .5)
        if n % 3 == 0:
            poly(f, [a + nn * size(s) * .7 - d * .8, a + nn * size(s) * 1.7 + d * 1.2, a + nn * size(s) * .7 + d], mane)
    for s in (230, 620):  # chân có vuốt
        a, r = at(s), size(s)
        k = a + np.array([-r * .6, r * 2.2])
        line(f, a, k, body, r * .7)
        for m in (-.6, 0, .6):
            line(f, k, k + np.array([r * .9 * np.cos(m) , r * (.7 + m)]), mane, r * .2)
    h, r = P[0], size(0)
    d = np.array([1.0, .12 * np.sin(q / 9)])
    n = np.array([0, -1.0])
    g = lambda a, b: h + d * a * r + n * b * r
    for m in range(7):  # bờm
        t = m / 6
        line(f, g(-.2, .9 - 1.7 * t), g(-2.4 - .5 * np.sin(q / 7 + m), 1.9 - 2.9 * t), mane, r * .42)
    poly(f, [g(-1, 1), g(.4, 1.25), g(1.3, .7), g(2.7, .55), g(2.9, .1), g(1.2, -.1), g(-.6, -.9), g(-1.2, -.2)], body)
    jaw = .35 + .25 * np.sin(q / 11)
    poly(f, [g(.1, -.35), g(1.2, -.25), g(2.4, -.2 - jaw), g(2.3, -.5 - jaw), g(.6, -1.0)], body)
    poly(f, [g(1.3, -.05), g(2.6, .1), g(2.2, -.2 - jaw * .8), g(1.1, -.3)], bgr(120, 20, 30))
    for a in (1.6, 2.1, 2.5):
        poly(f, [g(a, .08), g(a + .22, .08), g(a + .1, -.28)], (255, 255, 255))
    for b in (0, .45):
        line(f, g(-.2 - b, 1.0), g(-1.5 - b, 2.5), mane, r * .22)
        line(f, g(-.9 - b, 1.75), g(-.8 - b, 2.7), mane, r * .16)
    for s_ in (1, -1):
        w = [g(2.6 - .5 * m * .9, .2 + s_ * (.35 * m) + .3 * np.sin(q / 6 + m)) for m in range(6)]
        for a, b in zip(w, w[1:]):
            line(f, a, b, mane, r * .12)
    circ(f, g(.75, .55), r * .24, (255, 255, 255))
    circ(f, g(.82, .52), r * .12, bgr(200, 30, 20))
    glow(fx, g(.75, .55), r * 3, (.2, .5, .9))
    return f


def rift(f, fx, v, u, q, key):
    """Trời đất nứt toác, ma khí tràn ra."""
    on = min(1, u * 1.7)
    top, foot = v.p(30, 1000 if TALL else 760), v.p(-20, -10)
    a = np.linspace(0, 1, 15)
    C = [np.array(top) * (1 - t) + np.array(foot) * t + [(RR[n * 7 + 3][0] - .5) * 130 * v.z * (0 < n < 14), 0] for n, t in enumerate(a)]
    width = lambda n: (12 + 74 * np.sin(np.pi * min(1, a[n] * 1.05)) * on * (.93 + .07 * np.sin(q / 4 + n))) * v.z
    n_show = max(3, int(15 * min(1, u * 3 + .2)))
    left = [C[n] - [width(n) * (.7 + .5 * RR[n + 40][1]), 0] for n in range(n_show)]
    right = [C[n] + [width(n) * (.7 + .5 * RR[n + 70][1]), 0] for n in range(n_show)]
    for grow, col in ((26, bgr(120, 20, 120)), (11, bgr(255, 70, 90))):
        poly(f, [p - [grow * v.z * on, 0] for p in left] + [p + [grow * v.z * on, 0] for p in right[::-1]], col)
    poly(f, left + right[::-1], bgr(14, 4, 20))
    for n in range(0, n_show, 2):
        glow(fx, C[n], 330 * v.z, (.10 * on, .02, .13 * on))
    for n in range(7):  # vết nứt chạy trên mặt đất
        ang = (n - 3) * .42
        p0 = np.array(foot)
        for m in range(5):
            p1 = p0 + np.array([np.sin(ang) * 96 + (RR[n * 11 + m][2] - .5) * 70, 20 + 10 * m]) * v.z * on
            line(f, p0, p1, bgr(255, 80, 90), (8 - m) * v.z)
            line(fx, p0 / 2, p1 / 2, (.25, .06, .45), 7 * v.z)
            p0 = p1
    if int(q) % 14 < 6:
        s = int(q) // 14
        bolt(f, fx, C[min(n_show - 1, 3)], v.p((RR[s][0] - .5) * 900, 200 + 300 * RR[s][1]), bgr(255, 170, 230), 6 * v.z, s, .28, .6)
    for n in range(46):  # ma khí và đất đá bị hút lên
        r = RR[(n * 31 + 8) % 6000]
        h = (q * .009 * (.5 + r[1]) + r[0]) % 1
        c = v.p((r[2] - .5) * 760 * (1 - .75 * h), -10 + 760 * h)
        if n % 3:
            circ(f, c, (5 - 3 * h) * v.z * 1.3, bgr(220, 60, 150))
            circ(fx, np.array(c) / 2, 5 * v.z, (.35, .05, .4))
        else:
            w = (16 + 16 * r[3]) * (1 - h * .6) * v.z
            poly(f, [(c[0] + np.cos(t + q * .05 + n) * w, c[1] + np.sin(t + q * .05 + n) * w * .8) for t in (0, 1.4, 2.7, 4.2)], bgr(40, 26, 40))
    return f


def relic(f, fx, v, u, q, key):
    """Thần binh lơ lửng giữa hào quang."""
    on, c = min(1, u * 2.2 + .15), np.array(v.p(0, 330 + 14 * np.sin(q / 12)))
    gold, light, z = bgr(255, 206, 110), bgr(255, 246, 214), v.z * (1.5 if TALL else 1.75)
    ov = f.copy()
    for n in range(14):  # tia hào quang xoay
        t = q / 95 + n * np.pi / 7
        L, w = 2300, .085 if n % 2 else .05
        poly(ov, [c, c + np.array([np.cos(t - w), np.sin(t - w)]) * L, c + np.array([np.cos(t + w), np.sin(t + w)]) * L], bgr(255, 226, 150))
    f = cv2.addWeighted(ov, .30 * on, f, 1 - .30 * on, 0)
    glow(fx, c, 640 * v.z, (.22 * on, .44 * on, .66 * on))
    for r, w, d in ((205, 5, 1), (168, 2.6, -1)):
        R = r * z * .8
        P = [c + np.array([np.cos(t), np.sin(t)]) * R for t in np.linspace(0, 2 * np.pi, 65)]
        for a, b in zip(P, P[1:]):
            line(f, a, b, gold, w * v.z)
        for n in range(12):
            t = d * q / 50 + n * np.pi / 6
            e = np.array([np.cos(t), np.sin(t)])
            line(f, c + e * R * .93, c + e * R * 1.07, light, w * 1.4 * v.z)
    hilt = c + np.array([0, -112 * z])
    arms.draw(f, fx, "god_sword", hilt, hilt + [0, 180 * z], z * 1.35, 1, q, .5 * on)
    for n in range(40):
        r = RR[(n * 17 + 2) % 6000]
        h = (q * .008 * (.5 + r[1]) + r[0]) % 1
        p = v.p((r[2] - .5) * 620, 20 + 760 * h)
        circ(f, p, (4.4 - 3 * h) * v.z, light)
        circ(fx, np.array(p) / 2, 4 * v.z, (.12, .38, .62))
    return f


def war(f, fx, v, u, q, key):
    """Hai đạo quân lao vào nhau."""
    gap = 520 * (1 - min(1, u * 1.5)) ** 1.2 + 30
    for row, (y, k) in enumerate(((66, .62), (24, .82), (-36, 1.04))):
        for side in (-1, 1):
            col = (bgr(60, 22, 34), bgr(40, 12, 24), bgr(22, 6, 14))[row] if side > 0 else (bgr(74, 84, 116), bgr(48, 56, 84), bgr(24, 28, 48))[row]
            cloak = bgr(120, 24, 34) if side > 0 else bgr(206, 164, 84)
            for n in range(8 if TALL else 12):
                r = RR[(n * 19 + row * 90 + (side + 1) * 300) % 6000]
                x = side * (gap * .5 + (n + .55 * r[0] - .2) * 96 * k - 26 * (n == 0))
                figure(f, v, x, y, k, -side, q + 9 * r[1], n + row * 20 + 200 * (side > 0), col, True, "sword" if r[2] > .5 else "spear", cloak if n % 3 == 0 else None)
        if u > .42:  # hai bên chạm nhau: toé lửa liên hồi
            t = int(q) // 5
            for m in range(3):
                r = RR[(t * 7 + m * 31 + row * 5) % 6000]
                D.star(f, fx, v, (r[0] - .5) * 240, y + (110 + 80 * r[1]) * k, (34 + 38 * r[2]) * k, bgr(255, 214, 130), q)
                D.sparks(f, fx, v, q, (r[0] - .5) * 240, y + 140 * k, t * 5, 10, bgr(255, 200, 110), 13, t + m, 12)
    for n in range(16):  # mưa tên
        r = RR[(n * 43 + 6) % 6000]
        h, side = (q * .021 + r[0]) % 1, 1 if n % 2 else -1
        g = lambda t: v.p(side * (820 - 1500 * t) * (.55 if TALL else 1), 180 + 90 * r[1] + 1500 * t * (1 - t) * (.8 + .4 * r[2]))
        a, b = np.array(g(h)), np.array(g(h + .025))
        line(f, a, b, bgr(30, 20, 28), 4 * v.z)
    return f


def omen(f, fx, v, u, q, key):
    """Sao băng rạch ngang trời rồi rơi xuống sau núi."""
    hit = .68
    a, b = np.array((W * 1.02, Ht * .06)), np.array(v.p(-150, 118))
    s = min(1, u / hit) ** 1.5
    h = a + (b - a) * s
    if u < hit + .02:
        d = (b - a) / np.linalg.norm(b - a)
        for n in range(26):
            t = n / 26
            p = h - d * 700 * t * v.z * min(1, s * 3 + .15)
            circ(f, p, 32 * (1 - t) ** 1.1 * v.z + 1, bgr(255, int(228 - 120 * t), int(150 - 110 * t)))
            circ(fx, p / 2, 28 * (1 - t) * v.z + 1, (.10, .36 * (1 - t) + .05, .7))
        circ(f, h, 19 * v.z, (255, 255, 255))
        glow(fx, h, 520 * v.z, (.2, .42, .75))
    else:
        k = (u - hit) / (1 - hit)
        R = (180 + 900 * k) * v.z
        g = max(0, 1 - k) ** .8 * .9
        for r, c in ((1, bgr(255, 130, 70)), (.7, bgr(255, 206, 130)), (.42, bgr(255, 250, 226))):
            M = np.zeros((Ht // 8, W // 8), np.float32)
            circ(M, b / 8, R * r / 8, 255.0)
            f = D.over(f, c, cv2.resize(cv2.GaussianBlur(M, (0, 0), 3 + R * r / 40) * g, (W, Ht)).clip(0, 255).astype(np.uint8))
        glow(fx, b, R * 2, (.3 * g, .55 * g, .9 * g))
        D.sparks(f, fx, v, k * 40, -150, 118, 0, 50, bgr(255, 200, 110), 26, 5, 40)
    return f


ART = {"village": village, "burning": burning, "sect": sect, "dragon": dragon, "rift": rift, "relic": relic, "war": war, "omen": omen}
SOUND = {"burning": ("blaze", .8), "war": ("clang", .5), "rift": ("rock", .7), "dragon": ("thunder", .5), "omen": ("swoosh", .8), "relic": ("wake:light", .3),
         "seal": ("wake:light", .3), "demon": ("thunder", .6), "army": ("drum", .7)}
