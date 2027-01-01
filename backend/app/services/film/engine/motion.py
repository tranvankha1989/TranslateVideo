"""Động tác người thật (CMU mocap, đã rút gọn) và diễn viên ghép các động tác lại."""

from functools import lru_cache
from pathlib import Path

import numpy as np

from .stances import SHAPES

HIP, CHEST, NECK, HEAD, LE, LH, RE, RH, LK, LF, LT, RK, RF, RT = range(14)
HEIGHT = 290.0  # chiều cao nhân vật người lớn
IDLE = {("02_09", 238), ("111_19", 120)}  # các đoạn đứng thở: hai chân trụ yên, chỉ thân trên và tay cử động
LEGS = (HIP, LK, LF, LT, RK, RF, RT)
UPPER = (CHEST, NECK, HEAD, LE, LH, RE, RH)
PARENT = np.array([-1, HIP, HIP, NECK, NECK, LE, NECK, RE, HIP, LK, LF, HIP, RK, RF])  # xương nào mọc từ khớp nào
WALK_CYCLE, RUN_CYCLE = ("02_01", 28.5, 61.5), ("49_04", 6.5, 27.0)  # đúng một vòng bước, đầu cuối khớp nhau
STRIDE = {"02_01": 6.7, "49_04": 10.75}  # người cao 1 đi được bao xa trong mỗi khung của đoạn gốc
ASSETS = Path(__file__).resolve().parent.parent / "assets"


def ss(x):
    return (lambda x: x * x * (3 - 2 * x))(np.clip(x, 0, 1))


def ramp(u, n, both):
    """Đi đều nhưng có lấy đà ở đầu, both = còn chậm dần ở cuối. n = số khung của cả quãng."""
    r = min(.4, 9 / max(n, 1))
    top = 1 / (1 - r * (1 if both else .5))  # tốc độ lúc đi đều
    if u < r:
        return top * u * u / (2 * r)
    if both and u > 1 - r:
        return 1 - top * (1 - u) ** 2 / (2 * r)
    return top * (u - r / 2)


@lru_cache(maxsize=1)
def _all():
    with np.load(ASSETS / "motions.npz") as z:
        return {k[1:]: z[k].astype(np.float64) for k in z.files}


def pose(c, f):
    """Tư thế của đoạn `c` tại khung `f` (30 khung/giây; dữ liệu lưu 60)."""
    o = _all()[c]
    f = np.clip(f * 2, 0, len(o) - 1.001)
    i = int(f)
    return o[i] * (1 - (f - i)) + o[i + 1] * (f - i)


def fit(p, build):
    """Đổi tỉ lệ thân, chân của bộ xương theo hình vẽ (build = hệ số thân, hệ số chân); bàn chân đang chống đất đứng nguyên chỗ."""
    torso, leg, arms = build
    o = p.copy()
    up = p[NECK] - p[HIP]
    long = np.linalg.norm(up) + 1e-6
    up = up / long * max(long, 40) * torso  # thân quay xiên về phía người xem cũng không bị bẹp
    neck = p[HIP] + up
    for j in (HEAD, LE, LH, RE, RH):
        o[j] = p[j] - p[NECK] + neck
    o[CHEST] = o[NECK] = neck
    low = up / (np.linalg.norm(up) + 1e-6) * -1
    fore = np.array([-low[1], low[0]])
    for e, h, x in ((LE, LH, "b"), (RE, RH, "a")):  # tay mọc từ bờ vai của hình vẽ chứ không từ cổ
        d = fore * arms[x][0] + low * arms[x][1]
        w = ss((o[h, 1] - 14) / 40)  # tay đang chống đất thì ở nguyên chỗ
        E, H = o[e] + d, o[h] + d * w
        if w < 1:
            root = neck + d
            la, lb = np.hypot(*(o[e] - neck)), np.hypot(*(o[h] - o[e]))
            a, b = o[e] - neck, o[h] - neck
            E, H = _reach(root, H, max(la, 1), max(lb, 1), 1 if b[0] * a[1] - b[1] * a[0] > 0 else -1)
        o[e], o[h] = E, H
    for a, b, c in ((LK, LF, LT), (RK, RF, RT)):
        o[a] = p[HIP] + (p[a] - p[HIP]) * leg
        o[b] = o[a] + (p[b] - p[a]) * leg
        o[c] = o[b] + p[c] - p[b]
    w = np.exp(-(p[[LF, RF], 1] - p[[LF, RF], 1].min()) / 30)
    o += (w[:, None] * (p[[LF, RF]] - o[[LF, RF]])).sum(0) / w.sum()
    o[:, 1] += max(0., min(p[:, 1].min(), 8) - o[:, 1].min())
    return o


def bones(p):
    """Toạ độ khớp -> (gốc hông, độ dài từng xương, góc từng xương)."""
    d = p[1:] - p[PARENT[1:]]
    return p[HIP].copy(), np.hypot(d[:, 0], d[:, 1]), np.arctan2(d[:, 1], d[:, 0])


def joints_of(hip, long, ang):
    p = np.zeros((14, 2))
    p[HIP] = hip
    d = np.stack([long * np.cos(ang), long * np.sin(ang)], 1)
    for j in range(1, 14):
        p[j] = p[PARENT[j]] + d[j - 1]
    return p


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def mix_limb(root, e, h, E, H, w):
    """Trộn hai thế tay theo góc khớp, để cánh tay xoay chứ không co ngắn lại giữa chừng."""
    out, at = [], np.asarray(root, float)
    for a, b in ((e - root, E - root), (h - e, H - E)):
        la, lb = np.hypot(*a), np.hypot(*b)
        g = np.arctan2(a[1], a[0])
        g += wrap(np.arctan2(b[1], b[0]) - g) * w
        at = at + (la + (lb - la) * w) * np.array([np.cos(g), np.sin(g)])
        out.append(at)
    return out


def swing(p, j, ang, *kids):
    """Xoay khớp j và các khớp con quanh khớp mẹ."""
    o = p[PARENT[j]].copy()
    r = np.array([[np.cos(ang), np.sin(ang)], [-np.sin(ang), np.cos(ang)]])
    for k in (j, *kids):
        p[k] = o + (p[k] - o) @ r


# ── Dáng thiết kế riêng: hai chân đặt vững trên đất, chuyển từ dáng này sang dáng kia mà bàn chân chống đất không trượt ──
# hông; thân, đầu nghiêng về trước bao nhiêu độ; tay L, tay R (tính từ cổ); chân L, chân R (x, cao, mũi chân ngẩng bao nhiêu độ). L ở xa người xem, R ở gần
DANG = {
    "stand": ((0, 167), 1, 4, (30, -88), (-24, -90), (29, 13, 0), (-29, 5, 0)),
    "guard": ((-2, 149), 7, 2, (62, -12), (34, -52), (46, 13, 0), (-42, 5, 0)),
    # đứng chờ giao đấu: lưng thẳng, ngực mở, chân sau duỗi thẳng, chân trước hơi chùng. Có kiếm thì tay kia chắp sau lưng
    "poise": ((-4, 165), 1, 1, (54, -30), (34, -50), (52, 13, 0), (-54, 5, 0)),
    "poise_blade": ((-4, 165), -3, 0, (-30, -58), (34, -50), (56, 13, 0), (-58, 5, 0)),
    "sag": ((2, 122), 24, 34, (36, -70), (18, -82), (34, 13, 0), (-36, 6, 0)),  # khuỵu
    "cower": ((-14, 140), 18, 24, (52, 14), (40, 2), (56, 14, 0), (-14, 10, -4)),  # sợ: co người, hai tay thu trước ngực, gối chùng
    "fists": ((0, 165), 5, 20, (10, -72), (-10, -78), (30, 13, 0), (-29, 5, 0)),  # cúi đầu, siết hai nắm tay
    "droop": ((-4, 161), 16, 36, (14, -82), (6, -86), (26, 13, 0), (-20, 5, 0)),  # vai chùng, tay buông, cúi gằm
    "kneel": ((-10, 88), 3, 6, (54, -54), (26, -74), (44, 11, 0), (-84, 14, -62)),  # một gối chạm đất, lưng thẳng, tay đặt lên gối kia
    "seated": ((-26, 26), 14, 6, (70, -14), (30, -70), (62, 12, 0), (40, 6, 0)),  # ngồi co gối, hai tay đưa ra trước như hơ lửa
    "slump": ((-26, 48), 52, 30, (46, -30), (26, -98), (-88, 14, -62), (-104, 14, -62)),  # bị thương: hai gối sụp xuống, gập người, một tay chống đất, tay kia ôm ngực
    "push": ((4, 122), 34, 20, (40, -62), (30, -64), (38, 12, 0), (-46, 22, -38)),  # tì gối đẩy người lên
    "rise": ((2, 152), 13, 10, (30, -80), (-12, -86), (32, 13, 0), (-32, 5, 0)),
    # đứng trên phi kiếm: hai chân trước sau trên lưỡi, gối chùng, một tay chắp sau lưng, tay kia bắt kiếm chỉ đưa ra trước
    "ride": ((-4, 141), 9, 3, (72, -14), (-20, -56), (48, 7, 0), (-44, 7, 0)),
    "ride_low": ((2, 131), 15, 6, (74, -20), (-24, -54), (50, 7, 0), (-44, 7, 0)),
    "kneel_salute": ((-10, 86), 18, 28, (54, -32), (50, -36), (44, 11, 0), (-84, 14, -62)),  # quỳ một gối, ôm quyền, cúi đầu
    "nod": ((-2, 163), 5, 17, (30, -88), (-20, -90), (29, 13, 0), (-29, 5, 0)),  # gật đầu đáp lễ
    "salute": ((0, 169), 2, 5, (47, -27), (43, -31), (17, 12, 0), (-15, 5, 0)),  # ôm quyền trước ngực
    "salute_low": ((-9, 168), 23, 30, (56, -34), (52, -38), (17, 12, 0), (-15, 5, 0)),  # cúi chào
    "search": ((-4, 84), 34, 26, (58, -74), (34, -54), (48, 11, 0), (-78, 14, -62)),  # một gối chạm đất, chúi xuống nhìn sát mặt đất
    "dip": ((4, 70), 52, 30, (60, -74), (34, -54), (48, 11, 0), (-78, 14, -62)),  # một gối chạm đất, chúi hẳn người để tay chạm mặt nước
    "press": ((16, 134), 19, 4, (58, -30), (52, -40), (62, 12, 0), (-62, 8, -10)),  # ghì binh khí, dồn cả người tới trước
    "lunge": ((30, 112), 26, 6, (60, -34), (56, -36), (98, 12, 0), (-84, 10, -20)),  # cung bộ: chân trước gập, chân sau đạp thẳng
    "coil": ((-28, 126), -4, 6, (54, -34), (10, -50), (44, 13, 0), (-66, 5, 0)),  # hư bộ: dồn sức vào chân sau
    # rút kiếm chém lướt: hạ thấp người, chân dang rộng, tay kia giữ miệng vỏ; lướt qua rồi lưỡi kiếm còn duỗi thẳng ra trước; tra kiếm
    "iai": ((-14, 102), 32, 12, (52, -40), (18, -56), (88, 12, 0), (-146, 10, -12)),
    "iai_end": ((24, 98), 30, 2, (-44, -34), (82, -10), (100, 12, 0), (-92, 10, -20)),
    "iai_put": ((-4, 132), 10, 16, (4, -56), (22, -46), (52, 13, 0), (-54, 6, -8)),
    # đâm xuyên: hai tay cầm kiếm trước ngực, chân trước gập, chân sau duỗi; người bị đâm ngửa ra, một tay chới với
    "thrust": ((20, 112), 24, 4, (46, -44), (52, -40), (98, 12, 0), (-128, 10, -14)),
    "skewered": ((-4, 142), -20, -24, (38, 44), (26, -52), (42, 13, 10), (-46, 6, -4)),
    "low": ((-8, 78), 38, 14, (56, -36), (50, -46), (104, 10, 0), (-62, 10, -24)),  # phốc bộ: hạ thấp, một chân duỗi dài
    "halt": ((-6, 160), -3, -2, (-26, -84), (90, -6), (40, 13, 0), (-46, 5, 0)),  # đứng vững, một tay đưa thẳng ra chặn
    "tall": ((-4, 164), -4, 4, (26, 52), (6, 60), (40, 74, -24), (-14, 5, 0)),  # rướn người, co gối trước
    "crane": ((0, 156), 5, 3, (-64, 26), (62, -14), (34, 96, -52), (2, 5, 0)),  # kim kê độc lập: đứng một chân trên ngọn trúc, mỏm đá
    "perch": ((-4, 106), 26, 10, (54, -28), (40, -46), (24, 8, 0), (-18, 5, 0)),  # hai chân chụm, nhún người lấy đà
    "kick": ((8, 158), -26, 0, (58, -4), (30, -46), (-8, 5, 0), (132, 178, 74)),  # đạp thẳng vào ngực
    "hit": ((-14, 148), -26, -34, (62, 22), (40, -40), (44, 18, 12), (-20, 8, 6)),  # trúng đòn, ngửa người
    "thrown": ((0, 112), -74, -52, (52, 44), (30, 62), (118, 176, 60), (134, 128, 48)),  # văng ngửa trên không, tay chân kéo theo sau
    "land": ((0, 20), -84, -58, (-10, 74), (30, 58), (138, 78, 66), (150, 40, 60)),
    "back": ((0, 14), -88, -86, (-22, -16), (52, 2), (112, 7, 34), (160, 6, 62)),  # nằm ngửa, một gối hơi co
    "sit": ((0, 16), -30, 4, (30, -46), (-52, -44), (92, 8, 8), (134, 6, 40)),  # chống tay ngồi dậy
    "crouch": ((22, 50), 30, 20, (44, -58), (40, -76), (66, 11, 0), (-30, 14, -50)),  # thu chân, chống tay lên một gối
    "front": ((0, 15), 86, 78, (40, 20), (56, -8), (-150, 8, -70), (-158, 6, -80)),  # nằm sấp
    "elbow": ((-6, 26), 56, 30, (44, -26), (40, -52), (-116, 12, -60), (-140, 8, -76)),  # chống khuỷu tay nâng ngực
    "drop": ((22, 60), 58, 56, (56, -36), (46, -56), (-70, 14, -60), (-78, 12, -66)),  # hai gối đã chạm đất, người đổ tới
    **SHAPES,
}
STILL = {"111_19": "stand", "02_09": "guard"}  # hai đoạn đứng thở cũ của người thật có mũi chân quay ngược: thay bằng dáng thiết kế
TORSO, SKULL, ARM, LEG = 48., 45., (50., 49.), (83., 81.)


def _reach(root, goal, la, lb, side):
    """Khớp giữa (khuỷu, gối) và đầu mút khi với từ root tới goal."""
    d = goal - root
    L = np.clip(np.hypot(*d), abs(la - lb) + 1, la + lb - .5)
    g = np.arctan2(d[1], d[0])
    bend = np.arccos(np.clip((la * la + L * L - lb * lb) / (2 * la * L), -1, 1)) * side
    return root + la * np.array([np.cos(g + bend), np.sin(g + bend)]), root + L * np.array([np.cos(g), np.sin(g)])


def _key(name):
    hip, body, head, lh, rh, lf, rf = DANG[name]
    return np.array([*hip, np.radians(body), np.radians(head), *lh, *rh, *lf[:2], np.radians(lf[2]), *rf[:2], np.radians(rf[2])], float)


def shape(v):
    """Thông số dáng -> 14 khớp."""
    p = np.zeros((14, 2))
    p[HIP] = v[:2]
    p[NECK] = p[CHEST] = p[HIP] + TORSO * np.array([np.sin(v[2]), np.cos(v[2])])
    p[HEAD] = p[NECK] + SKULL * np.array([np.sin(v[3]), np.cos(v[3])])
    p[LE], p[LH] = _reach(p[NECK], p[NECK] + v[4:6], *ARM, -1)
    p[RE], p[RH] = _reach(p[NECK], p[NECK] + v[6:8], *ARM, -1)
    for k, f, t, i in ((LK, LF, LT, 8), (RK, RF, RT, 11)):
        p[k], p[f] = _reach(p[HIP], v[i:i + 2], *LEG, 1)
        p[k, 1] = max(p[k, 1], 6)
        p[t] = p[f] + 30 * np.array([np.cos(v[i + 2]), np.sin(v[i + 2])]) + [0, -6]
    return p


def between(keys, d):
    """keys: ((tên dáng, số khung đi tới đó), ...). Vào chậm ra chậm, bàn tay đi theo cung tròn, bàn chân đổi chỗ thì nhấc lên."""
    a = _key(keys[0][0])
    d -= keys[0][1]
    if d <= 0:
        return shape(a)
    for name, n in keys[1:]:
        b = _key(name)
        if d < n:
            u = float(ss(d / n))
            v = a + (b - a) * u
            for i in (4, 6):  # tay xoay quanh vai
                (r0, g0), (r1, g1) = ((np.hypot(*x[i:i + 2]), np.arctan2(x[i + 1], x[i])) for x in (a, b))
                r, g = r0 + (r1 - r0) * u, g0 + wrap(g1 - g0) * u
                v[i:i + 2] = r * np.cos(g), r * np.sin(g)
            for i in (8, 11):
                if a[i + 1] < 26 and b[i + 1] < 26:
                    v[i + 1] += min(20., .3 * abs(a[i] - b[i])) * 4 * u * (1 - u)
            return shape(v)
        d -= n
        a = b
    return shape(a)


SPIN = 8.5  # nửa số khung để xoay người sang phía kia
EDGE = .1  # lúc quay thẳng mặt ra trước, tay chân còn dang tới lui bao nhiêu


class Actor:
    k = 1.0
    beat = 0.0  # mỗi người lệch nhịp nhau, xem NV
    build = None  # (hệ số thân, hệ số chân) khi nhân vật có hình vẽ riêng, xem puppet.build

    def __init__(s, x, face):
        s.seg = []
        s.xk = [(0, x)]
        s.yk = []
        s.fly = []  # (t0, t1, cao lúc đầu, cao lúc cuối, kiểu nhanh dần/chậm dần): bay lên, hạ xuống
        s.hits = []
        s.face = [(0, face)]
        s.jit = []
        s.talk = []  # (từ, tới): đang nói thì gật đầu, đưa tay theo lời
        s._offs = {}

    def play(s, t, c, a, b, v=1.0, mode="hold", bl=4):
        s.seg.append((t, c, a, b, v, mode, bl))

    def act(s, t, *keys, bl=7):
        """Diễn qua một chuỗi dáng thiết kế. Trả về lúc xong."""
        s.seg.append((t, "@", tuple(keys), 0, 1, "keys", bl))
        return t + sum(n for _, n in keys)

    def move(s, t0, t1, x, ease="s"):
        s.xk += [(t0, s.x(t0), ease), (t1, x, ease)]

    def x(s, t):
        k = s.xk
        if t <= k[0][0]:
            return k[0][1]
        for p, q in zip(k, k[1:]):
            if p[0] <= t < q[0]:
                u = (t - p[0]) / (q[0] - p[0])
                e = q[2] if len(q) > 2 else "s"
                u = ss(u) if e == "s" else 1 - (1 - u) ** 3 if e == "out" else u**2 if e == "in" else ramp(u, q[0] - p[0], e == "w") if e in ("w", "g") else u
                return p[1] + (q[1] - p[1]) * u
        return k[-1][1]

    def f(s, t):
        return [f for (a, f) in s.face if a <= max(t, 0)][-1]

    def src(s, g, t):
        T, c, a, b, v, mode, _ = g
        d = (t - T) * v
        if (c, a) in IDLE:
            return s.stand(c, a, b, v, t)
        if mode == "keys":
            p = between(a, d)
            if d > sum(n for _, n in a):  # giữ dáng thì vẫn thở
                sway = 1.5 * np.sin((t - T) / 12) * min(1, (d - sum(n for _, n in a)) / 20) * (1 if p[HIP, 1] > 40 else .45)
                p[[CHEST, NECK, HEAD, LE, RE], 1] += sway
            return p
        over = 0.0
        if mode == "pp":
            L = b - a
            d = d % (2 * L)
            d = L - abs(L - d)
            d = L * ss(d / L)
        elif mode == "loop":
            d = abs(s.x(t) - s.x(T)) / (STRIDE[c] * s.k)  # chân bước theo quãng đường nên không trượt trên đất
            d = (d + s.beat * (b - a)) % (b - a)
            return pose(c, a + d) + (pose(c, a) - pose(c, b)) * (d / (b - a))
        elif mode == "back":  # chạy ngược: từ b lùi về a
            d = max(0, b - a - d)
        elif d > b - a and v > .3:  # hết đòn còn theo đà thêm một chút rồi mới dừng hẳn
            over = 3 * (1 - np.exp(-(d - b + a) / 3))
        p = pose(c, a + min(d, b - a) + over)
        if over and p[HIP, 1] > 120:
            p[list(UPPER), 1] += 1.6 * np.sin((t - T) / 11) * min(1, over / 3)
        return p

    def still(s, c, t):
        """Tên dáng đứng yên."""
        return "poise" if STILL[c] == "guard" else STILL[c]

    def stand(s, c, a, b, v, t):
        """Đứng: thở, dồn trọng tâm từ chân này sang chân kia; đang nói thì gật đầu và đưa tay."""
        r, key = s.beat * 2 * np.pi, _key(s.still(c, t))
        slow = .85 + .3 * ((s.beat * 7) % 1)
        swell = np.sin(t * slow / 17 + r)
        key[4:8] += [2.5 * swell, 2 * swell, -2 * np.sin(t * slow / 29 + r), 2 * swell]
        p = shape(key)
        side = 5 * np.sin(t * slow / 41 + r) + 2.5 * np.sin(t * slow / 23 + 2 * r)
        low = -2.2 - 1.6 * np.cos(t * slow / 20.5 + 2 * r)
        p[HIP] += [side, low]
        for j in (LK, RK):
            p[j] += [side * .55 - low * .8, low * .5]
        for j in UPPER:
            p[j] += [side * (.55 if j != HEAD else .35), low + 2.4 * np.sin(t * slow / 13 + r)]
        swing(p, HEAD, .07 * np.sin(t * slow / 31 + 3 * r))
        for t0, t1 in s.talk:
            if t0 < t < t1:
                on = ss((t - t0) / 8) * ss((t1 - t) / 8)
                swing(p, HEAD, on * (.075 * np.sin(t * .37 + r) + .05 * np.sin(t * .21 + 2 * r)))
                n, u = divmod((t - t0) / (30 + 8 * s.beat) + s.beat, 1)
                w = (n * .618 + s.beat * 3.7) % 1  # mỗi nhịp một kiểu đưa tay khác nhau, có nhịp để yên
                g = on * np.sin(np.pi * u) ** 2 * (0 if w < .25 else .5 + .6 * w)
                e, h = (RE, RH) if w > .55 else (LE, LH)
                swing(p, e, .30 * g, h)
                fore = p[h] - p[e]
                turn = wrap(.25 - np.arctan2(fore[1], fore[0]))
                swing(p, h, (turn if abs(turn) < 2.4 else 1.) * .55 * g)
        return p

    def carry(s, i):
        """Lúc đổi sang động tác thứ i, dáng cũ lệch dáng mới bao nhiêu và đang trôi nhanh cỡ nào."""
        key = (i, len(s.seg), len(s.xk), s.seg[i], s.seg[i - 1])
        if key not in s._offs:
            T = s.seg[i][0]
            old, new = s.state(i - 1, T), s.src(s.seg[i], T)
            (h0, l0, a0), (h1, l1, a1) = bones(old), bones(new)
            (h2, l2, a2), (h3, l3, a3) = bones(s.state(i - 1, T - 1)), bones(s.src(s.seg[i], T + 1))
            turn = wrap(a0 - a1)
            step = [np.where((old[f, 1] < 26) & (new[f, 1] < 26), min(16., .22 * abs(old[f, 0] - new[f, 0])), 0.) for f in (LF, RF)]
            s._offs[key] = (h0 - h1, l0 - l1, turn), (np.clip(h0 - h2 - h3 + h1, -8, 8), np.clip(l0 - l2 - l3 + l1, -4, 4), np.clip(wrap(a0 - a2) - wrap(a3 - a1), -.22, .22)), step
        return s._offs[key]

    def state(s, i, t):
        """Dáng của động tác thứ i, còn mang theo dáng và đà của động tác trước rồi tắt dần."""
        g = s.seg[i]
        p = s.src(g, t)
        n = g[6] * (1.8 if g[5] != "hold" else 1.4) + 1
        if not i or g[6] <= 1 or t - g[0] >= n:
            return p
        u = max(0., (t - g[0]) / n)
        a, b = (1 - u) ** 2 * (1 + 2 * u), u * (1 - u) ** 2 * n
        gap, speed, step = s.carry(i)
        hip, long, ang = (x + y * a + z * b for x, y, z in zip(bones(p), gap, speed))
        p = joints_of(hip, np.maximum(long, 0), ang)
        for up, (k, f, toe) in zip(step, ((LK, LF, LT), (RK, RF, RT))):  # đổi chỗ đứng thì nhấc chân bước, không lê chân
            y = up * 4 * u * (1 - u)
            p[k, 1] += y * .5
            p[[f, toe], 1] += y
        return p

    def turn(s, t):
        """1 hoặc -1 khi nhìn hẳn một phía; ở giữa là đang xoay người."""
        for T, f in s.face:
            if T > 1 and abs(t - T) < SPIN and s.f(T - .01) != f:
                u = (t - T) / SPIN
                c = (.45 * u + .55 * np.sin(np.pi / 2 * u)) * f  # đi đều qua hướng chính diện, không giật ở giữa
                return c if abs(c) > EDGE else EDGE * s.f(t)
        return s.f(t)

    def at(s, t):
        i = max([k for k, g in enumerate(s.seg) if g[0] <= t] or [0])
        p = s.state(i, t).copy()
        for T, ang, dur in s.hits:  # trúng đòn: gập người ra sau rồi bật lại
            if T <= t < T + dur:
                u = (t - T) / dur
                th = np.radians(ang) * min(1, u * 7) * (1 - ss(u))
                r = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
                for j in (CHEST, NECK, HEAD, LE, LH, RE, RH):
                    w = 0.6 if j == CHEST else 1.0
                    q = p[HIP] + (p[j] - p[HIP]) @ r.T
                    p[j] = p[j] * (1 - w) + q * w
        if s.build:
            p = fit(p, s.build)
        for T0, T1, h in s.yk:
            if T0 < t < T1:
                u = (t - T0) / (T1 - T0)
                p[:, 1] += 4 * h * u * (1 - u)
        for T0, T1, y0, y1, ease in s.fly:
            if T0 <= t < T1:
                u = (t - T0) / (T1 - T0)
                p[:, 1] += y0 + (y1 - y0) * (u * u if ease == "in" else 1 - (1 - u) ** 2 if ease == "out" else ss(u))
        p[:, 0] = p[:, 0] * s.turn(t) + s.x(t)
        return p

    def ext(s, c, f, j):
        return pose(c, f)[j]
