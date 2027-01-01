"""Sân khấu: nhân vật, vũ khí, đạn, va chạm và cách vẽ từng khung của một cảnh."""

from zlib import crc32

import cv2
import numpy as np

from .backgrounds import base as base_of
from . import draw as D
from . import acted, angles, arenas, arms, closing, elements, gear, genres, hands, pets, things, torn, weapon_art, weather, wounds
from .draw import OX, OY, RR, TALL, U, W, Ht, bgr, circ, limb, line, poly
from .motion import CHEST, EDGE, HEAD, HIP, IDLE, LE, LF, LH, LK, LT, NECK, RE, RF, RH, RK, RT, Actor, _reach, mix_limb, ss, swing
from .puppet import build, draw_fist, draw_head, draw_puppet, measure

FPS = 30


def last(L, t, d=None):
    return next((v for a, v in reversed(L) if a <= max(t, 0)), d)


V2 = D.View


# Thế cầm vũ khí lúc không đánh: khuỷu tay và bàn tay so với cổ (người quay sang phải, cao 1), hướng mũi vũ khí
BLADES = arms.SWING
HOLD = {
    "shoulder": ((20, -46), (46, -24), (-.90, .44)),   # vác ngang vai
    "back": ((-34, -40), (-18, -88), (-.42, .91)),     # giấu sau lưng, mũi chếch lên
    "guard": ((12, -50), (54, -66), (.66, .75)),       # thủ thế, mũi hướng về đối thủ
    "level": ((14, -46), (58, -52), (.93, .37)),       # đứng thẳng, mũi kiếm chỉ về phía đối thủ
    "point": ((50, -10), (102, -2), (1., .05)),        # chĩa thẳng vào mặt đối thủ
    "plant": ((26, -46), (66, -44), (.05, 1.)),        # gậy chống thẳng xuống đất
    "palm": ((16, -50), (60, -46), (.35, .94)),        # nâng pháp bảo trên lòng bàn tay
    "bow": ((16, -48), (50, -80), (.93, -.36)),        # xách cung bên hông
    "cover": ((22, -46), (38, -22), (-.22, .97)),      # che ô trên đầu
}


class NV(Actor):
    def __init__(s, id, x, face, look, weapon=None):
        super().__init__(x, face)
        s.id = id
        s.k = look["scale"]
        s.beat = crc32(id.encode()) % 997 / 997
        s.c = look["color"]
        s.c2 = look["color2"]
        s.rim = look.get("rim")
        s.look = look
        s.hats = [(0, look.get("hat", False))]
        s.wpn = [(0, weapon)]
        s.eye = [(0, "normal")]
        s.mood = [(0, "normal")]  # cảm xúc câu đang nói, chỉ dùng cho nhân vật có bộ khuôn mặt
        s.hair = [(0, look.get("hair"))]
        s.aims = []
        s.sore = None  # từ lúc nào vết thương ở cánh tay toạc ra
        s.prone = False  # đang nằm sấp (True) hay nằm ngửa
        s.sever = None  # (lúc nào, văng về phía nào): đầu đã rời khỏi thân, xem deadly.py và loose()
        s.halve = None  # (lúc nào, văng về phía nào): thân đã đứt đôi ở thắt lưng, xem torn.py
        s.hole = None  # (lúc nào, rộng bao nhiêu, màu lúc còn nóng): ngực bị đâm thủng
        s.fade = None  # (từ, tới, màu): phân thân tan thành khói sáng
        s.iai = []  # (từ, tới, "set" hay "put"): vỏ kiếm đưa ra trước bụng, một tay giữ vỏ, một tay nắm cán (thủ thế, hay đang tra kiếm)
        s.blow = []  # (từ, tới): áo choàng bay ngược ra sau
        s.gale = []  # áo choàng đang tung bay tới mức nào, theo từng khung hình
        s.both = []  # (từ, tới): hai tay cùng nắm một cán kiếm
        s.stab = None  # (lúc kiếm vào, lúc rút ra, ai đâm, có máu không): xem torn.stabbed
        s.fore = []  # (từ, tới): vẽ đè lên người kia, để thân che khúc kiếm đâm qua
        s.ice = None  # [từ lúc nào, tới lúc nào] bị băng khoá chân
        s.reach = []  # (từ, tới, tay nào, chỗ cần với tới theo thời gian): cầm, đưa, chỉ trỏ
        s.looks = []  # (từ, tới, góc): cúi hay ngẩng đầu nhìn vật đang nói tới
        s.cross = []  # (vung từ, chạm lúc, buông lúc, điểm hai binh khí chạm nhau, góc lúc chạm, góc lúc vung, chạm cách tay bao xa)
        s.paths = []  # (từ, tới, tay nào, quay về phía nào, các mốc, có cầm hai tay không): đường đi của binh khí theo từng món, xem wield.py
        s.bloom = []  # (từ, tới): ô đang bung ra trong lúc đánh
        s.rides = []  # (từ, tới): đang đứng trên phi kiếm
        s.passing = []  # (từ, tới): đang bước vào hay bước ra khỏi cảnh, máy quay không phải lùi ra để thấy
        s.near = []  # (từ, tới, độ gần đầu, độ gần cuối): đi về phía người xem hay từ phía người xem đi vào, xem beside()
        s.hot = []
        s.limp = []  # lúc đang bị đánh bật: vũ khí văng theo tay, không phải đang chém
        s.hold = [(0, "guard")]
        s.drawn = []  # [lúc tuốt kiếm, lúc tra lại vào vỏ, True nếu có sẵn trên tay nên không diễn động tác rút]
        s.vis = [(0, 1)]
        s.lane = [(-99, 0)]  # (lúc, 0 hoặc 1): 1 là đứng gần máy quay hơn một hàng
        s.off = None
        s.mute = []  # (từ, tới): đang bay nhảy chứ không chém, lưỡi kiếm không để lại vệt
        s.air = []  # (từ, tới): đang ở trên không, hai chân co lại
        s.palms = []  # (từ, tới, tay nào, đặt lên đâu): bàn tay vẽ riêng từng ngón, xem hands.py
        s.flame = [(0, 1.0)]
        s.fists = [(0, 0)]
        s.glows = []  # (từ, tới, màu chiêu): dấu ấn trên trán đổi màu theo chiêu đang tung
        s.awake = [(0, None)]  # hình thái đang mang (xem elements.py), None là dạng thường
        s.P = None
        s.lifts = []  # (từ, tới): giơ trượng phép niệm chú
        s.upright = False  # đang quỳ để tỏ lòng kính trọng hoặc để chữa cho ai
        s.wound = [(0, 0)]  # (lúc bị thương, mức 0..3), xem wounds.py
        s.build = build(look)
        s.cape = None
        s.ribbons = {}  # dải bay của phụ kiện
        s.windy = False

    def passes(s, t):
        return any(a <= t < b for a, b in s.passing)

    def nearness(s, t):
        """1 là ngang chỗ mọi người đứng, lớn hơn 1 là gần người xem hơn."""
        q = 1.
        for t0, t1, q0, q1 in s.near:
            if t >= t0:
                q = q0 + (q1 - q0) * float(np.clip((t - t0) / max(1, t1 - t0), 0, 1))
        return q

    def aim(s, t0, t1, h, tgt):
        s.aims.append([t0, t1, h, tgt, []])
        return s.aims[-1]

    def goc(s, t):
        return s.at(t, False)

    def carried(s, t):
        """Vũ khí của người này, kể cả lúc đang cầm tạm khẩu súng."""
        return last([x for x in s.wpn if x[1] not in ("gun", "guns")], t)

    def out(s, t):
        """Vũ khí đang ở trên tay? Món có vỏ thì chỉ khi đã tuốt ra."""
        return s.carried(t) not in arms.KEPT or any(a <= t < b for a, b, _ in s.drawn)

    def front(s, t):
        """(vỏ kiếm đã đưa ra trước bụng tới mức nào, đang thủ thế hay đang tra kiếm, lưỡi hé ra bao nhiêu)."""
        for a, b, how in s.iai:
            if a < t < b + 6:
                w = float(ss((t - a) / 9) * (1 - ss((t - b) / 6)))
                return w, how, 24. * float(ss((t - a - 16) / 7)) if how == "set" else 0.
        return 0., "", 0.

    def hilt(s, t, p, n=0):
        """(chỗ tay nắm chuôi, hướng từ chuôi tới mũi) khi kiếm nằm trong vỏ; n = 1 là chiếc thứ hai của món đi đôi."""
        kd = s.carried(t)
        if kd in arms.STOW:
            return s.stow(t, p, kd, n)
        if kd not in arms.SHEATH:  # kiếm đã gãy thì vẫn đeo vỏ cũ
            kd = next((w for a, w in reversed(s.wpn) if w in arms.SHEATH), "sword")
        up = U(p[NECK] - p[HIP])
        fw = np.array([up[1], -up[0]]) * s.turn(t)
        if arms.ARMS[kd].dual:  # đôi kiếm đeo chéo sau lưng, hai chuôi ló lên hai bên vai
            mouth = p[NECK] + (up * 8 + fw * (-46 if n == 0 else 34)) * s.k
            d = U(fw * (.72 if n == 0 else -.72) - up * .70)
        elif arms.SHEATH[kd][0] == "back":
            mouth, d = p[NECK] + (up * 6 - fw * 26) * s.k, U(fw * .56 - up * .83)
        else:
            wide = 24 if s.look.get("body_image") else 13
            mouth, d = p[HIP] + (fw * (wide - 9 * n) + up * (16 + 5 * n)) * s.k, U(-fw * (.82 - .2 * n) - up * (.57 + .2 * n))
        ahead = s.front(t)[0] if s.iai else 0.
        if ahead > 0:
            f = s.f(t)
            mouth = mouth + (p[NECK] + np.array([16 * f, -51]) * s.k - mouth) * ahead
            d = U(d + (np.array([-.94 * f, -.34]) - d) * ahead)
        a, L = mouth - d * 14 * s.k, (arms.ARMS[kd].tip + 10) * s.k * (.4 + .6 * abs(s.turn(t)))  # đang xoay thì vỏ chĩa về phía người xem, trông ngắn lại
        low = (4 - a[1]) / L
        if d[1] < low:  # quỳ hay nằm thì vỏ tì xuống đất chứ không xuyên qua
            low = min(low, .95)
            d = np.array([np.sqrt(1 - low * low) * (1 if d[0] >= 0 else -1), low])
        return a, d

    def stow(s, t, p, kd, n=0):
        """Như hilt, cho món không có vỏ: (chỗ tay cầm, hướng) khi đang cất trên người."""
        way, k = arms.STOW[kd], s.k
        up = U(p[NECK] - p[HIP])
        fw = np.array([up[1], -up[0]]) * s.turn(t)
        if way == "sling":  # cánh cung ôm chéo sau lưng, dây quàng qua người
            return p[HIP] + (p[NECK] - p[HIP]) * .62 - fw * 14 * k, U(-fw * .86 + up * .5)
        if way == "shaft":
            a, d = p[NECK] - (up * 6 + fw * 20) * k, U(up * .9 - fw * .44)
            low = (a[1] - 5) / (arms.ARMS[kd].back * k)
            if d[1] > low > 0:  # quỳ hay ngồi thì cán nghiêng đi, không đâm xuống đất
                d = np.array([np.sqrt(1 - low * low) * (1 if d[0] >= 0 else -1), low])
            return a, d
        if way == "hide":
            return p[NECK] - (up * 36 - fw * 12) * k, U(fw * .7 - up * .7)
        if way == "cross":
            return p[NECK] + (up * 14 + fw * (-40 if n == 0 else 26)) * k, U(fw * (.6 if n == 0 else -.6) - up * .8)
        a, d = p[HIP] + (fw * 16 + up * 18) * k, U(-fw * .82 - up * .57)
        low = (4 - a[1]) / (arms.ARMS[kd].tip * k)
        if d[1] < low:
            low = min(low, .95)
            d = np.array([np.sqrt(1 - low * low) * (1 if d[0] >= 0 else -1), low])
        return a, d

    def pull(s, t):
        """(tay theo chuôi tới mức nào, lưỡi đã trượt ra bao nhiêu, lưỡi còn theo hướng vỏ tới mức nào) lúc đang rút hoặc tra kiếm."""
        for a, b, ready in s.drawn:
            if not ready and a - 7 < t < a + 10:
                return ss((t - a + 7) / 6) * (1 - ss((t - a - 3) / 7)), ss((t - a) / 5), 1 - ss((t - a - 3) / 7)
            if b - 14 < t < b + 9:
                return ss((t - b + 14) / 8) * (1 - ss((t - b - 1) / 8)), 1 - ss((t - b + 6) / 6), ss((t - b + 14) / 8)
        return 0., 0., 0.

    def riding(s, t):
        return any(a <= t < b for a, b in s.rides)

    def mount(s, t):
        """Món đang đạp dưới chân khi ngự kiếm: chính binh khí của mình; người không có món dài thì là một thanh kiếm ánh sáng (None)."""
        kd = s.carried(t)
        arm = arms.ARMS.get(kd)
        return kd if arm and arm.use in ("blade", "pole") and not arm.dual else None

    def calm(s, t):
        """1 = đang đứng yên cầm vũ khí theo thế riêng, 0 = để tay theo động tác."""
        if not s.out(t) or s.riding(t):
            return 0.0
        if last(s.wpn, t) not in arms.ARMS or any(a - 1 <= t < b + 1 for a, b in s.hot):
            return 0.0
        near = min([1.0] + [max(0, a - 1 - t) / 6 for a, _ in s.hot if a > t] + [max(0, t - b - 1) / 9 for _, b in s.hot if b <= t])
        i = max([k for k, g in enumerate(s.seg) if g[0] <= t] or [0])
        rest = lambda k: k < 0 or (s.seg[k][1], s.seg[k][2]) in IDLE
        now, old = rest(i), rest(i - 1)
        w = 1.0 if now and old else float(now) + (float(old) - float(now)) * (1 - ss((t - s.seg[i][0]) / (10 if now else 5)))
        return w * ss(near)

    def still(s, c, t):
        name = super().still(c, t)
        return "poise_blade" if name == "poise" and last(s.wpn, t) in BLADES and s.out(t) else name

    def lifted(s, t):
        """1 = đang giơ trượng phép lên trời niệm chú."""
        return max([min(1., max(0., (t - a) / 7), max(0., (b - t) / 7)) for a, b in s.lifts if a < t < b], default=0.)

    def act(s, t, *keys, bl=7):
        """Đang mang thương tích thì sụp xuống chứ không quỳ thẳng lưng; quỳ vì kính trọng hay để chữa cho người khác thì vẫn quỳ thẳng."""
        if not s.upright and last(s.wound, t) > 0:
            keys = [("slump" if k == "kneel" else k, n) for k, n in keys]
        return super().act(t, *keys, bl=bl)

    def weak(s, t):
        """1 = đang đứng hoặc quỳ ôm vết thương nặng, 0 = đang đánh, đang đi hay còn khoẻ."""
        if not any(v > 1 for _, v in s.wound) or last(s.wound, t) < 2 or any(a - 1 <= t < b + 1 for a, b in s.hot):
            return 0.0
        i = max([k for k, g in enumerate(s.seg) if g[0] <= t] or [0])
        rest = lambda k: k < 0 or (s.seg[k][1], s.seg[k][2]) in IDLE or s.seg[k][1] == "@" and s.seg[k][2][-1][0] in ("kneel", "slump", "seated", "stand")
        now, old = float(rest(i)), float(rest(i - 1))
        return now + (old - now) * (1 - ss((t - s.seg[i][0]) / 10))

    def grip(s, t):
        """Thế cầm lúc này, đang đổi thế thì trộn dần hai thế trong 10 nhịp."""
        i = max([k for k, h in enumerate(s.hold) if h[0] <= max(t, 0)])
        now = np.array(HOLD[s.hold[i][1]])
        if i and t - s.hold[i][0] < 10:
            now = np.array(HOLD[s.hold[i - 1][1]]) * (1 - ss((t - s.hold[i][0]) / 10)) + now * ss((t - s.hold[i][0]) / 10)
        return now

    def root(s, t, p, h, lift=0):
        """Bờ vai mà cánh tay mọc ra. lift = nhấc lên một chút với nhân vật không có hình vẽ."""
        if not s.build:
            return p[NECK] + [0, lift * s.k]
        a, d = s.build[2]["b" if h == "L" else "a"]
        up = U(p[NECK] - p[HIP])
        side = s.turn(t)
        return p[NECK] + (np.array([up[1], -up[0]]) * a * side - up * d) * s.k

    def at(s, t, tay=True):
        p = super().at(t)
        x = s.x(t)
        k = s.k
        if k != 1:
            p[:, 0] = (p[:, 0] - x) * k + x
            p[:, 1] *= k
        if s.off:
            p = p + np.array(s.off(t))
        for t0, t1 in s.air:
            if t0 < t < t1:
                w, f = float(ss((t - t0) / 6) * ss((t1 - t) / 6)), s.f(t)
                sway = 4 * np.sin(t / 5)
                for group, spots in (((LK, LF, LT), ((-22, -58), (-78, -84 + sway), (-104, -100 + sway))), ((RK, RF, RT), ((46, -34), (28, -92 - sway), (54, -104 - sway)))):
                    for j, (dx, dy) in zip(group, spots):
                        p[j] = p[j] * (1 - w) + (p[HIP] + np.array([dx * f, dy]) * k) * w
        hurt = s.weak(t)
        if hurt > 0:  # gập người về trước, thở nặng
            d = p - p[HIP]
            lean = hurt * (.20 if s.seg[max([k for k, g in enumerate(s.seg) if g[0] <= t] or [0])][1] != "@" else 0) + hurt * .035 * np.sin(t / 8)
            for j in (CHEST, NECK, HEAD, LE, LH, RE, RH):
                p[j] = p[j] + [s.f(t) * lean * max(0, d[j, 1]), -.5 * lean * lean * max(0, d[j, 1])]
        w = s.calm(t) if tay else 0
        if w > 0:
            side, sway = np.array([s.f(t), 1]) * k, np.array([0, 2.5 * np.sin(t / 13)])
            elbow, hand, _ = s.grip(t)
            o = s.root(t, p, "R")
            p[RE], p[RH] = mix_limb(o, p[RE], p[RH], o + (elbow + sway * .5) * side, o + (hand + sway) * side, w)
        if hurt > 0 and tay:  # tay kia ôm vết thương
            f = s.f(t)
            p[LE] = p[LE] * (1 - hurt) + (p[NECK] + (p[HIP] - p[NECK]) * .55 + [f * 44 * k, 0]) * hurt
            p[LH] = p[LH] * (1 - hurt) + (p[NECK] + (p[HIP] - p[NECK]) * .58 + [f * 7 * k, 0]) * hurt
        for t0, t1, h, tgt, rec in (s.aims if tay else []):
            if not t0 < t < t1 + 6:
                continue
            w = ss((t - t0) / 6) * (1 - ss((t - t1) / 6))
            e, j = (LE, LH) if h == "L" else (RE, RH)
            g = np.array(tgt(t) if callable(tgt) else tgt, float)
            sh, o = s.root(t, p, h, -10), s.root(t, p, h)
            d = U(g - sh)
            f = 1 if d[0] >= 0 else -1
            kk = sum(np.exp(-(t - r) / 3.2) for r in rec if t >= r)
            a = min(kk, 1.2) * 0.42 * f
            d = np.array([d[0] * np.cos(a) - d[1] * np.sin(a), d[0] * np.sin(a) + d[1] * np.cos(a)])
            la, lb = 52 * k, 54 * k
            E = sh + d * la * (1 - 0.18 * min(kk, 1)) + [0, -9 * k]
            H = E + U(d + [0, 0.12]) * lb * (1 - 0.14 * min(kk, 1))
            p[e], p[j] = mix_limb(o, p[e], p[j], E, H, w)
        for t0, t1, h, goal in (s.reach if tay else []):
            if t0 < t < t1 + 9:
                w = float(ss((t - t0) / 9) * (1 - ss((t - t1) / 9)))
                e, j = (LE, LH) if h == "L" else (RE, RH)
                E, H = _reach(s.root(t, p, h, -6), np.asarray(goal(t), float), 50 * k, 49 * k, -s.f(t))
                p[e], p[j] = mix_limb(s.root(t, p, h), p[e], p[j], E, H, w)
        for t0, t1, turn in (s.looks if tay else []):
            if t0 < t < t1 + 10:
                swing(p, HEAD, float(ss((t - t0) / 10) * (1 - ss((t - t1) / 10))) * turn * s.f(t))
        if tay and s.cross:
            w, H, _ = s.clash(t)
            if w > 0:
                E, H = _reach(s.root(t, p, "R", -8), H, 52 * k, 52 * k, -s.f(t))
                p[RE], p[RH] = mix_limb(s.root(t, p, "R"), p[RE], p[RH], E, H, w)
        for h in ("L", "R") if tay and s.paths else ():
            w, g = s.steer(t, h)
            if w <= 0:
                continue
            e, j = (LE, LH) if h == "L" else (RE, RH)
            E, H = _reach(s.root(t, p, h, -8), p[NECK] + np.array([g[1][0] * g[0], g[1][1]]) * k, 52 * k, 52 * k, -s.f(t))
            p[e], p[j] = mix_limb(s.root(t, p, h), p[e], p[j], E, H, w)
            if g[5]:  # tay kia nắm cùng cán
                E, H = _reach(s.root(t, p, "L", -8), p[RH] + g[2] * g[4] * k, 52 * k, 52 * k, -s.f(t))
                p[LE], p[LH] = mix_limb(s.root(t, p, "L"), p[LE], p[LH], E, H, w)
        if tay and s.drawn and s.carried(t) in arms.KEPT:
            w, slide, _ = s.pull(t)
            if w > 0:  # tay đặt lên chuôi, kéo lưỡi ra khỏi vỏ
                for n, (e, j) in enumerate(((RE, RH), (LE, LH))[:2 if arms.ARMS[s.carried(t)].dual else 1]):
                    a, d = s.hilt(t, p, n)
                    H = a - d * 62 * k * slide
                    sh = s.root(t, p, "RL"[n], -10)
                    long = np.linalg.norm(H - sh)
                    if long > 104 * k:
                        H = sh + (H - sh) * 104 * k / long
                    bend = np.array([-s.f(t) * .8, -.6]) * np.sqrt(max(0, 53 ** 2 - (min(long / k, 104) / 2) ** 2)) * k
                    p[e], p[j] = mix_limb(s.root(t, p, "RL"[n]), p[e], p[j], (sh + H) / 2 + bend, H, w)
        if tay and s.iai:
            w, how, peek = s.front(t)
            if w > 0:  # thủ thế: tay gần giữ vỏ, tay xa nắm cán; tra kiếm: tay xa giữ vỏ
                a, d = s.hilt(t, p)
                for h, e, j, H in (("R", RE, RH, a + d * 40 * k), ("L", LE, LH, a - d * peek * k)) if how == "set" else (("L", LE, LH, a + d * 34 * k),):
                    E, H = _reach(s.root(t, p, h, -8), H, 52 * k, 52 * k, -s.f(t))
                    p[e], p[j] = mix_limb(s.root(t, p, h), p[e], p[j], E, H, w)
        return p

    def clash(s, t):
        """Lúc binh khí chạm nhau: (mức theo thế này 0..1, chỗ tay cầm, hướng lưỡi). Hai người dùng chung một điểm chạm nên lưỡi gác lên nhau thật."""
        level, spot, way = 0., None, None
        for t0, tc, t1, M, at, wind, r, *pull in s.cross:
            if t0 < t < t1 + 6:
                f, u = s.f(t), min(1., (t - t0) / (tc - t0)) ** 2
                g = np.radians(wind + (at - wind) * u + (1.2 * np.sin(t * 5.1) if tc < t < t1 else 0))
                d = np.array([np.cos(g) * f, np.sin(g)])
                c = np.radians(at)
                hand = np.asarray(M, float) - np.array([np.cos(c) * f, np.sin(c)]) * r + (np.array([-26 * f, 34]) if not pull else np.array([pull[0][0] * f, pull[0][1]])) * (1 - u) * s.k
                w = float(ss((t - t0) / 5) * (1 - ss((t - t1) / 6)))
                if spot is None:
                    level, spot, way = w, hand, d
                else:  # đòn sau nối ngay vào đòn trước: tay đi thẳng từ chỗ chạm cũ sang chỗ chạm mới, không rút về thế thủ
                    m = float(ss((t - t0) / 5))
                    level, spot, way = 1 - (1 - level) * (1 - w), spot + (hand - spot) * m, U(way + (d - way) * m + [0, 1e-6])
        return level, spot, way

    def steer(s, t, h="R"):
        """Đường đi riêng của món đang cầm: (mức theo đường này 0..1, (phía, tay tính từ cổ, hướng binh khí, cán trượt bao nhiêu, tay kia nắm cách bao xa, hai tay, dài ngắn))."""
        for t0, t1, who, side, K, two in reversed(s.paths):
            if who != h or not t0 < t < t1 + 8:
                continue
            i = int(np.clip(np.searchsorted(K[:, 0], t, "right") - 1, 0, len(K) - 2))
            A, B = K[i], K[i + 1]
            u = float(np.clip((t - A[0]) / (B[0] - A[0]), 0, 1))
            u = u ** 1.8 if B[8] else 1 - (1 - u) ** 2 if A[8] else float(ss(u))  # dồn nhanh dần tới lúc chạm, chạm xong thì hãm
            _, g, x, y, slide, left, grow, flat, _ = A + (B - A) * u
            g = np.radians(g)
            o = np.array([np.cos(g) * side, np.sin(g) * (1 - .78 * flat)])
            n = max(.2, float(np.hypot(*o)))
            return float(ss((t - t0) / 5) * (1 - ss((t - t1) / 8))), (side, (x, y), o / np.hypot(*o), slide, left * n, two, grow * n, g, flat)
        return 0., None

    def dirh(s, t, h, p=None):
        p = s.at(t) if p is None else p
        e, j = (LE, LH) if h == "L" else (RE, RH)
        return U(p[j] - p[e])

    def muzzle(s, t, h):
        p = s.at(t)
        d = s.dirh(t, h, p)
        n = np.array([-d[1], d[0]]) * (1 if d[0] > 0 else -1)
        return p[LH if h == "L" else RH] + d * 66 * s.k + n * 13 * s.k, d

    def sword(s, t, p=None):
        p = s.at(t) if p is None else p
        q = s.at(t - 1.2)
        v = U(p[RH] - p[RE]) * 0.65 + U(q[RH] - q[RE]) * 0.35
        if not any(a <= t < b for a, b in s.hot):
            i = max([k for k, g in enumerate(s.seg) if g[0] <= t] or [0])
            walk = lambda k: k >= 0 and s.seg[k][5] == "loop"
            moving = walk(i) or (walk(i - 1) and t - s.seg[i][0] < 10)  # đi, chạy thì để vũ khí chếch về phía sau
            held = arms.ARMS.get(last(s.wpn, t))
            prop = held and held.use == "pole" and (p[NECK] - p[HIP])[1] > 40 * s.k  # quỳ mà cầm món dài thì chống nó xuống đất, đầu hướng lên
            fresh = any(b <= t < b + 25 for _, b in s.hot)  # vừa đánh xong thì mũi còn hướng về đối thủ, không chúi xuống đất
            v = np.array([-0.9, -0.42] if moving else [.66, .75] if fresh else [.3, .95] if prop else [0.5, -0.95]) * [s.f(t), 1]
            w = s.calm(t)
            if w > 0:
                g = s.grip(t)[2] * [s.f(t), 1]
                a, b = np.arctan2(v[1], v[0]), np.arctan2(g[1], g[0])
                a += ((b - a + np.pi) % (2 * np.pi) - np.pi) * w  # xoay dần sang thế cầm, không đổi hướng đột ngột
                v = np.array([np.cos(a), np.sin(a)])
        else:  # trong trận mà đang đứng thủ: mũi chếch về phía đối thủ chứ không thõng theo cẳng tay
            i = max([k for k, g in enumerate(s.seg) if g[0] <= t] or [0])
            still = lambda g: (g[1], g[2]) in IDLE or g[1] == "@" and g[2][-1][0] == "guard" and t > g[0] + sum(n for _, n in g[2]) - 4
            w = float(still(s.seg[i]))
            if i and t - s.seg[i][0] < 8:
                w = w * float(ss((t - s.seg[i][0]) / 8)) + float(still(s.seg[i - 1])) * (1 - float(ss((t - s.seg[i][0]) / 8)))
            if w > 0:
                x, y = np.arctan2(v[1], v[0]), np.arctan2(.75, .66 * s.f(t))
                x += ((y - x + np.pi) % (2 * np.pi) - np.pi) * w
                v = np.array([np.cos(x), np.sin(x)])
        arm = arms.ARMS.get(last(s.wpn, t)) or arms.ARMS["sword"]
        if arm.use in ("bow", "throw") and any(h == "R" and a < t < b for a, b, h, *_ in s.aims):  # đang giương cung, đang ném
            v = U(p[RH] - p[RE])
        up = s.lifted(t)
        if up > 0 and arm.group == "phapsu":
            v = U(U(v) * (1 - up) + np.array([.22 * s.f(t), 1.]) * (up + .2))
        if s.carried(t) in arms.KEPT:
            a, g = s.hilt(t, p)
            if not s.out(t):
                return a, a + g * arm.tip * s.k
            w = s.pull(t)[2]
            if w > 0:
                x, y = np.arctan2(v[1], v[0]), np.arctan2(g[1], g[0])
                x += ((y - x + np.pi) % (2 * np.pi) - np.pi) * w
                v = np.array([np.cos(x), np.sin(x)])
        w, _, g = s.clash(t) if s.cross else (0., None, None)
        if w > 0:
            x, y = np.arctan2(v[1], v[0]), np.arctan2(g[1], g[0])
            x += ((y - x + np.pi) % (2 * np.pi) - np.pi) * w
            v = np.array([np.cos(x), np.sin(x)])
        L = arm.tip * s.k
        w, g = s.steer(t) if s.paths else (0., None)
        if w > 0:
            x, y = np.arctan2(v[1], v[0]), np.arctan2(g[2][1], g[2][0])
            x += ((y - x + np.pi) % (2 * np.pi) - np.pi) * w
            v = np.array([np.cos(x), np.sin(x)])
            L *= 1 + (g[6] - 1) * w
            o = p[RH] + v * g[3] * s.k * w
            tip = o + v * L
            if tip[1] < 6 < o[1]:  # mũi chạm đất thì cán ngẩng lên, không đâm xuyên nền
                x = 6 - o[1]
                v = np.array([np.sqrt(max(0., L * L - x * x)) * (1 if v[0] >= 0 else -1), x]) / L
            return o, o + v * L
        tip = p[RH] + U(v) * L
        tip[1] = max(tip[1], min(6.0, p[RH][1]))
        return p[RH], p[RH] + U(tip - p[RH]) * L


KIND = {"miss": 0, "punch": 1, "kick": 1, "slash": 1, "final": 2}  # khựng mấy khung hình lúc trúng đòn: lâu hơn là người xem tưởng phim bị giật


class Canh:
    def __init__(s, ten, nen, art=None):
        s.ten, s.nen, s.art = ten, nen, art
        s.vd = {}
        s.env = {}
        s.phude = True
        s.sub_size = 100
        s.sub_pos = 0
        s.subs = {}
        s.nv = []
        s.HIT = []
        s.acts = []  # những đoạn diễn bằng người có khớp, xem acted.py
        s.shots = []
        s.dust = []
        s.cams = []
        s.sfx = []
        s.gush = []  # (lúc, người trúng, hướng, màu): máu toé đúng lúc chiêu chạm vào người, vẽ đè lên ánh sáng của chiêu
        s.blood = []  # (lúc, x, y, hướng, số giọt, màu): máu bắn, xem wounds.py
        s.genre = genres.style(None)
        s.story = []  # hình minh hoạ lời kể: {t0, t1, place, sign, image, ...}, xem story.py
        s.rides = []  # (ai, từ, tới, lúc rời kiếm): ngự kiếm phi hành
        s.drops = []  # (từ, tới, sức): nhạc nền lặng đi trong khoảng này rồi bùng lên
        s.say = []
        s.txt = []
        s.inserts = []  # đoạn chen bằng hình góc khác: chính diện, sau lưng, máy thấp, máy cao; xem angles.py
        s.roll = []  # (từ, tới, độ): máy quay nghiêng
        s.stop = []
        s.shk = []
        s.flash = []
        s.gh = []
        s.pre = []
        s.props = []  # đồ đạc đứng yên trong cảnh, xem things.py
        s.mid = []
        s.post = []
        s.spells = []  # các chiêu trong cảnh, để vẽ bản 3D: xem fx3d.py
        s.bar = [(0, 1)]
        s.rain = 0
        s.air, s.wind, s.bolts = [], 0.0, []  # không khí của cảnh, xem weather.py
        s.dim = []
        s.arenas = []  # những đoạn đánh trên ngọn trúc, mặt nước, nóc nhà, xem arenas.py
        s.hill = None  # độ cao mặt đất theo x, xem terrain.py; None là đất phẳng
        s.thick = 0.  # chuyện nói về màn sương: sương phải dày thật
        s.veil = []  # (từ, tới, mức): sương tràn kín khung hình
        s.thin = []  # (lúc, còn mấy phần): sương bị đánh tan
        s.cued = []  # tia chớp do kịch bản ghi: (lúc nào, chỗ nào trên trời), xem cues.py
        s.gusts = []  # những đoạn cao trào: mưa gió mạnh lên
        s.fin = 8
        s.fout = 0
        s.fcol = 0
        s.nhac = []
        s.hatk = []
        s.end = 0
        s.closing = None  # (khung bắt đầu khép tập, chữ), xem closing.py

    def add(s, *a):
        s.nv += a

    def noi(s, t, k, who, sub):
        s.say.append((t, k, who, sub))
        return t + s.vd.get(k, 2.0) * 30

    def hit(s, t, kd, a, v, j, ang=24, dur=16):
        s.HIT.append((t, kd, a, v, j))
        if kd != "miss":
            s.stop.append((t, KIND[kd]))
            s.shk.append((t, {"punch": 11, "kick": 20, "slash": 13, "final": 36}[kd]))
            v.hits.append((t, ang, dur))

    def ban(s, ta, a, h, tgt, out, spd=70):
        """đạn phải tới đích lúc ta"""
        tgt = np.array(tgt, float)
        t = ta - 6
        for _ in range(4):
            mz, _d = a.muzzle(t, h)
            t = ta - np.linalg.norm(tgt - mz) / spd
        for am in a.aims:
            if am[2] == h and am[0] <= t <= am[1]:
                am[4].append(t)
        mz, _d = a.muzzle(t - 0.01, h)
        s.shots.append((t, ta, mz, tgt, out, a, h))
        pan = np.clip(mz[0] / 1500, -0.4, 0.4)
        if last(a.wpn, t) in arms.SHOOTS:
            s.sfx.append((t, "loose" if "bow" in str(last(a.wpn, t)) else "swoosh", 0.8, pan))
        else:
            s.shk.append((t, 7))
            s.sfx.append((t, "gun", 0.9, pan))
        return t

    def xong(s):
        out = []
        q = 0.0
        st = sorted(s.stop)
        done = set()
        while q < s.end:
            out.append(q)
            n = q + 1.
            for i, (h, k) in enumerate(st):
                if q < h <= n and i not in done:
                    done.add(i)
                    out += [h] * k
                    n = h + (1e-3 if k == 0 else 0.6)
            q = n
        s.CLK = np.array(out)
        s.N = len(out)
        s.cam()
        return s

    def real(s, q):
        return int(np.searchsorted(s.CLK, q))

    def cam(s):
        o, goc, way = [], [], 0
        c = None
        L = None
        go = np.zeros(3)  # đà của máy: lia sang hay lùi ra thì nhích dần rồi mới nhanh, không giật ngay từ khung đầu
        for q in s.CLK:
            i = max(k for k, g in enumerate(s.cams) if g[0] <= q)
            g = s.cams[i]
            v = np.array(
                g[2](q) if callable(g[2]) else [g[2][0], g[2][1], g[2][2] * (1 + (g[2][3] if len(g[2]) > 3 else 0) * (q - g[0]))], float
            )
            if c is None or (i != L and g[1] == "cat"):
                c, go = v.copy(), np.zeros(3)
                way = s.facing(q, c)
            else:
                k = g[1] if g[1] != "cat" else 0.17
                go = go + ((v - c) * k - go) * max(.25, 4 * k)
                c = c + go
            L = i
            o.append(c.copy())
            goc.append(way)
        s.CAM, s.GOC = np.array(o), goc
        s._sizes()

    def _sizes(s):
        """Cỡ người giữ trong một khoảng vừa mắt: cảnh rộng không để người bé tí, cảnh gần không dí sát mặt.
        Chỉ lùi xa hơn mức đó khi có người đang đứng trong cảnh mà không lọt khung; người còn đang bước vào hay bước ra thì không tính."""
        C, wide = s.CAM, (1.4 if TALL else 1.) if "deep" in (s.art or {}) else 1.25 if TALL else .9
        top = 2.6 if TALL else 2.8
        C[:, 2] = np.where(C[:, 2] > top, top + (C[:, 2] - top) * .4, C[:, 2])
        fit = np.full(len(C), wide)
        for i in range(0, len(C), 3):
            q = s.CLK[min(i, len(s.CLK) - 1)]
            off = [abs(c.x(q) - C[i, 0]) for c in s.nv if last(c.vis, q) and not c.passes(q)]
            fit[i:i + 3] = np.clip(.44 * W / max(1., *off, 1.), .8 * wide, wide)
        if len(C) > 3:
            fit = cv2.GaussianBlur(cv2.erode(fit[:, None], np.ones((41, 1), np.uint8)), (1, 0), 10)[:, 0]
        C[:, 2] = np.maximum(C[:, 2], fit)

    def facing(s, q, cam):
        """Máy đang chĩa về hướng nào: khung chỉ có một người thì máy đứng phía người đối diện, nên nền sau lưng là phía ngược hướng nhìn; khung nhiều người là góc chính diện (0)."""
        x, _, z = cam
        seen = [c for c in s.nv if last(c.vis, q) and abs(c.x(q) - x) < OX / z - 30]
        return seen[0].f(q) if len(seen) == 1 and z >= 1.6 else 0

    def shake(s, i):
        """Máy quay không rung nữa: sức nặng của đòn đánh đã có bụi, vòng khí và người trúng đòn lo."""
        return 0., 0.

    def talk(s, i):
        for t, k, w, _ in s.say:
            r = i - s.real(t)
            e = s.env.get(k)
            if e is not None and 0 <= r < len(e):
                return w, e[r]
        return None, 0


# ── vẽ nhân vật ──
def hat(im, v, b, u, t, z, cl=1.0, mono=None):
    a = np.array
    b = a(b)
    C = lambda *q: tuple(k * cl for k in bgr(*q))
    if mono:
        poly(
            im,
            [
                b - t * (64 * z + mono[1]),
                b + u * (48 * z + mono[1]),
                b + t * (64 * z + mono[1]),
                b + t * 30 * z - u * (5 * z + mono[1]),
                b - t * 30 * z - u * (5 * z + mono[1]),
            ],
            mono[0],
        )
        return
    poly(im, [b - t * 64 * z, b + u * 48 * z, b + t * 64 * z, b + t * 30 * z - u * 5 * z, b - t * 30 * z - u * 5 * z], C(226, 196, 132))
    poly(im, [b - t * 64 * z, b + u * 48 * z, b - t * 8 * z - u * 5 * z, b - t * 30 * z - u * 5 * z], C(186, 150, 94))
    for k in (0.33, 0.66):
        line(im, b - t * 64 * (1 - k) * z + u * 48 * k * z, b + t * 64 * (1 - k) * z + u * 48 * k * z, C(150, 114, 70), 2 * z)


def gun(im, h, d, z):
    h = np.array(h)
    d = U(d)
    n = np.array([d[1], -d[0]]) * (1 if d[0] > 0 else -1)

    def q(a, b):
        return h + d * a * z + n * b * z

    poly(im, [q(-7, 2), q(7, 3), q(1, -24), q(-13, -22)], bgr(74, 44, 34))
    poly(im, [q(-12, 18), q(66, 18), q(66, 8), q(16, 5), q(-10, 2)], bgr(38, 36, 48))
    poly(im, [q(-8, 18), q(60, 18), q(60, 14), q(-8, 14)], bgr(128, 124, 146))
    line(im, q(20, 6), q(38, 6), bgr(214, 120, 50), 3 * z)
    circ(im, q(66, 13), 3 * z, bgr(255, 150, 60))


def scarf(c, CLK, wind=0.0):
    n = 11
    seg = 15.0 * c.k
    o = []
    P = None
    for i, q in enumerate(CLK):
        p = c.at(q)
        r = p[NECK] + (p[HEAD] - p[NECK]) * 0.18
        if P is None:
            P = np.array([r + [-seg * k, -3 * k] for k in range(n)], float)
            Q = P.copy()
        if np.linalg.norm(P[0] - r) > 260:
            P = P + (r - P[0])
            Q = P.copy()
        for _ in range(3):
            w = np.array([-2.1 - 1.1 * np.sin(i / 7.0), 0.35 + 1.25 * np.sin(i / 4.3)]) + wind * np.array([-1.6 - np.sin(i / 5.0), .5 + 1.4 * np.sin(i / 2.7)])
            vel = (P - Q) * 0.86
            Q = P.copy()
            P = P + vel + w * np.linspace(0.3, 1, n)[:, None] * 0.42 + [0, -0.22]
            for _ in range(7):
                P[0] = r
                d = P[1:] - P[:-1]
                l = np.linalg.norm(d, axis=1)[:, None] + 1e-6
                e = d * (1 - seg / l) * 0.5
                P[1:] -= e
                P[:-1] += e
            P[0] = r
            P[:, 1] = np.maximum(P[:, 1], 6)
        o.append(P.copy())
    return o


def cape(c, CLK, wind=0.0):
    """Áo choàng: chuỗi mắt xích treo ở vai, có trọng lượng, bay ngược hướng di chuyển."""
    n, seg = 9, 16.5 * c.k * gear.LONG.get(c.look.get("cape_style"), 1)
    o, P, side = [], None, None
    c.gale = [max([0., *(float(ss((q - t0) / 14) * (1 - ss((q - t1) / 12))) for t0, t1 in c.blow)]) for q in CLK]
    for i, q in enumerate(CLK):
        p = c.at(q)
        r = p[NECK] + (p[HIP] - p[NECK]) * 0.04
        f = c.f(q)
        side = f if side is None else side + (f - side) * 0.12
        if P is None or np.linalg.norm(P[0] - r) > 260:
            P = np.array([r + [-side * 3.5 * k, -seg * k] for k in range(n)], float)
            Q = P.copy()
        jump = r - P[0]
        far = np.linalg.norm(jump)
        if far > 45:  # rơi, lao đi quá nhanh: cả tấm áo đi theo người, chỉ trễ lại một đoạn chứ không bị kéo dài ra
            P, Q = P + jump * (1 - 45 / far), Q + jump * (1 - 45 / far)
        up = 1.0 if last(c.awake, q) else 0.0
        for _ in range(3):
            w = np.array([-side * (0.62 + 0.30 * np.sin(i / 9.0) + 0.55 * up), 0.16 * np.sin(i / 4.6) + 0.42 * up * (1 + np.sin(i / 3.1)) / 2])
            for t0, t1 in c.blow:
                if t0 < q < t1 + 12:
                    w = w + np.array([-side * (1.7 + .5 * np.sin(i / 5.)), .28 + .4 * np.sin(i / 3.4)]) * float(ss((q - t0) / 14) * (1 - ss((q - t1) / 12)))
            w = w + wind * np.array([-1.25 - 0.5 * np.sin(i / 8.0), 0.55 + 0.75 * np.sin(i / 3.2)])  # gió luôn thổi sang trái màn hình
            vel = (P - Q) * 0.88
            Q = P.copy()
            P = P + vel + w * np.linspace(0.2, 1, n)[:, None] * 0.5 + [0, -0.62]
            for _ in range(8):
                P[0] = r
                d = P[1:] - P[:-1]
                l = np.linalg.norm(d, axis=1)[:, None] + 1e-6
                e = d * (1 - seg / l) * 0.5
                P[1:] -= e
                P[:-1] += e
            P[0] = r
            P[:, 1] = np.maximum(P[:, 1], 5)
        o.append(P.copy())
    return o


def draw_cape(im, v, c, i, mono=None):
    P = c.cape[i]
    n = len(P)
    z = v.z * c.k
    pt = np.array([v.p(*a) for a in P])
    if c.look.get("cape_style"):
        gear.draw_cape(im, pt, z, i, c.look["cape"], c.look["cape_style"], c.look["cape_trim"], mono, c.rim, c.gale[i] if c.blow else 0.)
        return
    d = np.gradient(pt, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-6
    nn = np.stack([-d[:, 1], d[:, 0]], 1)
    wd = (11 + 37 * (np.arange(n) / (n - 1)) ** 0.75)[:, None] * z
    L, R = pt + nn * wd, pt - nn * wd
    teeth = []
    for k in range(9):  # gấu áo rách: mỏm dài ngắn xen kẽ
        a = L[-1] + (R[-1] - L[-1]) * k / 8
        teeth.append(a + d[-1] * z * ((8 + 26 * RR[40 + k][0]) if k % 2 == 0 else -22 * RR[60 + k][1] - 4))
    edge = np.array([*L, *teeth, *R[::-1]])
    if mono:
        poly(im, edge, mono)
        return
    col = c.look["cape"]
    if c.rim:
        cv2.polylines(im, [np.round(edge * 16).astype(np.int32)], True, c.rim, max(1, int(6 * z)), cv2.LINE_AA, 4)
    poly(im, edge, col)
    dark = tuple(k * 0.72 for k in col)
    for s, w in ((-0.55, 5), (0.05, 7), (0.6, 4)):  # nếp gấp
        q = pt + nn * wd * s
        for a, b in zip(q[1:-1], q[2:]):
            line(im, a, b, dark, w * z)
    cv2.polylines(im, [np.round(edge * 16).astype(np.int32)], True, tuple(k * 0.45 for k in col), max(1, int(2.4 * z)), cv2.LINE_AA, 4)


def body(im, v, c, p, q, w, col, col2, k, ghost=False, extra=0):
    z = v.z * k
    far, near = ((LE, LH), (LK, LF, LT)), ((RE, RH), (RK, RF, RT))

    def leg(g, cl):
        limb(im, q[HIP], q[g[0]], q[g[1]], cl, w + extra)
        line(im, q[g[1]], q[g[2]], cl, w * 0.8 + extra)

    limb(im, q[NECK], q[far[0][0]], q[far[0][1]], col2, w * 0.92 + extra)
    leg(far[1], col2)
    return leg, near


INSTEAD = {"angry_talk": ("talk", "angry"), "sad_talk": ("talk", "sad"), "scared": ("surprised",), "surprised": ("scared",)}


def expression(c, i, q0, mouth):
    """Hình nét mặt hợp với lúc này; thiếu nét nào thì lấy nét gần nhất, không có thì giữ khuôn mặt trong hình toàn thân."""
    faces = c.look.get("faces")
    if not faces:
        return None
    ey, mood = last(c.eye, q0), last(c.mood, q0)
    since = max((t for t, _ in c.eye if t <= q0), default=0)
    if ey == "closed":
        want = "closed"
    elif mood in ("scared", "surprised") or ey == "wide" and q0 - since < 26:
        want = "scared" if mood == "scared" else "surprised"
    elif mood in ("sad", "uneasy") or ey == "angry":
        want = ("sad" if mood in ("sad", "uneasy") else "angry") + ("_talk" if mouth > .15 else "")
    elif mouth > .15:
        want = "talk"
    else:
        want = "closed" if (i % 97) < 4 else "normal"
    return next((faces[k] for k in (want, *INSTEAD.get(want, ()), "normal") if k in faces), None)


def gripping(c, q):
    """Tay nào đang nắm chuôi vũ khí ("a" tay thuận, "b" tay kia); pháp bảo, cung và ám khí thì tay vẫn xoè."""
    kd, busy = last(c.wpn, q), hands.busy(c, q) if c.look.get("body_image") else ""
    if c.look.get("body_image") and (c.iai and c.front(q)[0] > .5 or any(a <= q < b for a, b in c.both)):
        return "ab"
    arm = arms.ARMS.get(kd)
    if arm and arm.use in ("blade", "pole") and c.look.get("body_image") and c.paths and c.steer(q)[0] > .5 and c.steer(q)[1][5]:
        return "ab"  # hai tay cùng cầm cán
    if c.riding(q) or not arm or arm.use not in ("blade", "pole") or not c.out(q) or not c.look.get("body_image") or (c.calm(q) > .5 and last(c.hold, q) == "back"):
        return busy  # giấu sau lưng thì vũ khí nằm sau người, không thấy nắm tay
    return "ab" if arm.dual else "a" + busy


def scabbards(im, v, c, p, q0, mono=None):
    """Vỏ kiếm đeo trên người; kiếm chưa tuốt thì chuôi ló ra ở miệng vỏ."""
    kd = c.carried(q0)
    if mono is None and c.iai and c.front(q0)[0] > .3:  # đang ở trước bụng, vẽ sau cùng: xem held_front
        return
    if kd in arms.STOW:
        if mono is None and not c.out(q0) and not (c.riding(q0) and c.mount(q0)):
            for n in (1, 0) if arms.ARMS[kd].dual else (0,):
                a, d = c.hilt(q0, p, n)
                if arms.STOW[kd] != "hide":
                    weapon_art.show(c.look, im, None, kd, v.p(*a), v.p(*(a + d * 100)), v.z * c.k, c.f(q0), q0, 0, True, gem(c) if kd in arms.MAGIC else None)
        return
    broken = kd == "broken"
    if broken:
        kd = next((w for a, w in reversed(c.wpn) if w in arms.SHEATH), "sword")
    if kd not in arms.SHEATH:
        return
    inside = not broken and not (c.riding(q0) and c.mount(q0)) and (not c.out(q0) or last(c.wpn, q0) != kd)
    for n in (1, 0) if arms.ARMS[kd].dual else (0,):
        a, d = c.hilt(q0, p, n)
        art, size = weapon_art.of(c.look, kd), v.z * c.k * (.4 + .6 * abs(c.turn(q0)))
        if art:
            weapon_art.sheath(im, None, art, kd, v.p(*a), v.p(*(a + d * 100)), size, c.f(q0), q0, inside, mono)
        else:
            arms.scabbard(im, None, kd, v.p(*a), v.p(*(a + d * 100)), size, c.f(q0), q0, inside, mono)


def held_front(im, fx, v, c, p, q):
    """Thanh kiếm đưa ra trước bụng: vỏ, đoạn lưỡi hé ra, cán, rồi hai nắm tay ôm bên ngoài."""
    how, peek = c.front(q)[1:]
    kd, z, side = c.carried(q), v.z * c.k, c.f(q)
    if kd not in arms.SHEATH:
        return
    a, d = c.hilt(q, p)
    art = weapon_art.of(c.look, kd)
    at = lambda u: np.array(v.p(*(a + d * u * c.k)))
    if not c.out(q):
        weapon_art.show(c.look, im, None, kd, at(-peek), at(100 - peek), z, side, q, top=14 + peek)
    if art:
        weapon_art.sheath(im, None, art, kd, at(0), at(100), z, side, q, False)
    else:
        arms.scabbard(im, None, kd, at(0), at(100), z, side, q, False)
    if c.look.get("body_image"):
        way = d * [1, -1]
        if how == "set":
            draw_fist(im, v, c, p[LH], way, c.look, True)
            draw_fist(im, v, c, p[RH], way, c.look)
        else:
            draw_fist(im, v, c, p[LH], way, c.look, True)
            if not c.out(q):
                draw_fist(im, v, c, p[RH], way, c.look)


def flexing(c, p, q):
    """(ngực, eo) lệch khỏi trục thân bao nhiêu lúc đang vung người: vai lao tới thì ngực trễ lại một nhịp, hông bật đi thì eo dẫn trước; đứng yên thì thở nhẹ."""
    a, b = c.at(q - 3.5, False), c.at(q - 7, False)
    f, k = c.f(q), 48 * c.k
    whip = ((p[NECK, 0] - p[HIP, 0]) - (a[NECK, 0] - a[HIP, 0])) * f / k
    push = (p[HIP, 0] - 2 * a[HIP, 0] + b[HIP, 0]) * f / k
    if abs(p[HIP, 0] - a[HIP, 0]) > 160 * c.k or c.f(q - 7) * f < 0:  # vừa đổi chỗ hoặc đang quay người
        whip = push = 0
    return -.17 * np.tanh(whip * 1.3) + .012 * np.sin(q / 15), .16 * np.tanh(push * .9) - .010 * np.sin(q / 15 + .9)


def loose(c, q):
    """Cái đầu đã rời khỏi thân đang ở đâu: (cổ, đỉnh) trong thế giới, None là vẫn liền."""
    if c.sever is None or q < c.sever[0]:
        return None
    t0, way = c.sever
    if t0 < -900:  # đã nằm đó từ cảnh trước
        x, half = c.x(q) + way * 120 * c.k, np.array([way * 22 * c.k, 4])
        return np.array([x, 22 * c.k]) - half, np.array([x, 22 * c.k]) + half
    p = c.at(t0, False)
    axis, mid = p[HEAD] - p[NECK], (p[HEAD] + p[NECK]) / 2
    long, rest = float(np.linalg.norm(axis)), 22 * c.k
    drop = max(0, min(q - t0, 34) - 7)  # lặng một thoáng rồi mới trượt xuống
    y = max(rest, mid[1] + 6.5 * drop - .62 * drop * drop)
    x = mid[0] + way * (3 * min(q - t0, 7) / 7 + 14 * drop * (1 - drop / 70))
    lean = np.arctan2(axis[0], axis[1]) + way * 1.9 * float(ss(drop / 22))
    half = np.array([np.sin(lean), np.cos(lean)]) * long / 2
    return np.array([x, y]) - half, np.array([x, y]) + half


def person(im, v, c, p, i, q, mono=None, mouth=0):
    """Vẽ một người, kể cả lúc thân đã đứt đôi."""
    if c.halve is None or q < c.halve[0]:
        return man(im, v, c, p, i, q, mono, mouth)
    cape, scarf_ = c.cape, c.P

    def half(ov, pose):
        go = pose[NECK] - p[NECK]
        moved = lambda P: None if P is None or pose[NECK, 1] == p[NECK, 1] else {i: np.maximum(np.asarray(P[i]) + go, [-1e9, 3])}
        c.cape, c.P = moved(cape), moved(scarf_)
        try:
            man(ov, v, c, pose, i, q, mono, mouth)
        finally:
            c.cape, c.P = cape, scarf_

    torn.cut(im, v, c, p, q, half, bool(c.look.get("blood", True)))


def man(im, v, c, p, i, q0, mono=None, mouth=0):
    k = c.k
    z = v.z * k
    w = 19 * z
    q = [v.p(*a) for a in p]
    fx = c.f(q0)
    off = loose(c, q0) if c.sever else None
    if off:  # đầu đã rời khỏi thân: đầu vẽ theo đường rơi riêng, thân vẽ theo dáng
        head = p.copy()
        head[NECK], head[HEAD] = off
    H = last(c.hats, q0)
    worn = bool(c.look.get("gear")) or c.look.get("cape_style") == "royal"
    yaw = min(1., (abs(c.turn(q0)) - EDGE) / (1 - EDGE))  # 1 = nhìn nghiêng, 0 = đang xoay ngang qua, quay thẳng mặt ra trước
    A = None
    if worn:
        A = gear.anchors(v, c, p, i, fx, *(measure(v, head if off else p, k, fx, c.look) if c.look.get("body_image") else ()))
        A.ht = A.ht * (.86 + .14 * yaw)
        gear.draw(im, A, "back", mono, c.rim)
    if c.cape is not None:
        draw_cape(im, v, c, i, mono)
    scabbards(im, v, c, p, q0, mono)
    if worn:
        gear.draw(im, A, "behind", mono, c.rim)
    wear = (lambda layer: gear.draw(im, A, layer, mono, c.rim)) if worn else (lambda layer: None)
    form = (last(c.awake, q0) or {}).get("image")  # hình riêng của hình thái
    if c.look.get("body_image"):
        face = None if form or mono else expression(c, i, q0, mouth)
        draw_puppet(im, v, p, k, fx, form or c.look["body_image"], c.look.get("joints"), mono, c.look.get("cape"), face, i if c.windy and not mono else None, "" if mono else gripping(c, q0), wear, yaw, flexing(c, p, q0), [v.p(*a) for a in off] if off else None)
        return
    u = U(p[HEAD] - p[NECK])
    u = np.array([u[0], -u[1]])
    t = np.array([-u[1], u[0]]) * fx
    if t @ np.array([fx, 0]) < 0 and u[1] < 0:
        t = -t
    h = np.array(q[HEAD])
    if off:
        h = np.array(v.p(*off[1]))
        u = U(off[1] - off[0]) * [1, -1]
        t = np.array([-u[1], u[0]]) * fx
    r = 31 * z
    b = h + u * 9 * z
    ln = last(c.hair, q0)
    for ps in ((0,) if mono else (1, 0) if c.rim else (0,)):
        ex = 6.5 * v.z if ps else 0
        C, C2 = (mono, mono) if mono else (c.rim, c.rim) if ps else (c.c, c.c2)
        leg, near = body(im, v, c, p, q, w, C, C2, k, extra=ex)
        if c.P is not None and not mono and not ps:
            P = c.P[i]
            n = len(P)
            pt = [np.array(v.p(*a)) for a in P]
            L, Rr = [], []
            for j in range(n):
                d = U(pt[min(j + 1, n - 1)] - pt[max(j - 1, 0)])
                nn = np.array([-d[1], d[0]]) * z * (7 + 7 * j / n)
                L.append(pt[j] + nn)
                Rr.append(pt[j] - nn)
            for j in range(n - 1):
                poly(im, [L[j], L[j + 1], Rr[j + 1], Rr[j]], c.look["scarf"] if j % 3 else tuple(k_ * 0.85 for k_ in c.look["scarf"]))
        limb(im, q[NECK], q[CHEST], q[HIP], C, w * 1.12 + ex)
        leg(near[1], C)
        if not off:
            line(im, q[NECK], h, C, w + ex)
        circ(im, h, r + ex / 2, C)
        if c.cape is not None and not mono and not ps:  # cổ áo choàng
            nk = np.array(q[NECK]) + u * 3 * z
            line(im, nk - t * 15 * z - u * 5 * z, nk + t * 15 * z - u * 7 * z, c.look["cape"], 17 * z)
        if H and ps:
            hat(im, v, b, u, t, z, mono=(c.rim, ex / 2))
        limb(im, q[NECK], q[near[0][0]], q[near[0][1]], C, w * 0.95 + ex)
    wear("body")
    if mono:
        if H:
            hat(im, v, b, u, t, z, mono=(mono, 0))
        wear("head")
        wear("front")
        return
    if c.windy and ln in ("white", "spiky", "top"):  # lọn tóc bay theo gió
        for n in range(6):
            a0, long = h + u * r * (.95 - n * .27) + np.array([-r * .55, 0]), r * (1.9 + .75 * RR[70 + n][0])
            pt = [a0 + np.array([-long * s, r * (.10 + .42 * s) * np.sin(i / 3.3 - s * 4.2 + n * .8) + r * .25 * s * s]) for s in np.linspace(0, 1, 9)]
            wd = [r * .20 * (1 - s) ** .7 for s in np.linspace(0, 1, 9)]
            poly(im, [a - [0, b] for a, b in zip(pt, wd)] + [a + [0, b] for a, b in zip(pt[::-1], wd[::-1])], c.look["hair_color"])
    if ln in ("white", "spiky", "top") and not H:  # tóc trắng xoã
        for a in np.linspace(-1.1, 1.5, 9):
            d = u * np.cos(a) - t * np.sin(a)
            poly(
                im,
                [
                    h + d * (r * 1.0) + np.array([-d[1], d[0]]) * 9 * z,
                    h + d * r * 1.55 - t * 14 * z,
                    h + d * r * 1.0 - np.array([-d[1], d[0]]) * 9 * z,
                ],
                c.look["hair_color"],
            )
        if ln == "top":
            circ(im, h + u * r * 1.5, r * 0.42, c.look["hair_color"])
    if c.look.get("head_image"):
        draw_head(im, form or c.look["head_image"], h, r, u, fx)
        if H:
            hat(im, v, b, u, t, z)
        wear("head")
        limb(im, q[NECK], q[near[0][0]], q[near[0][1]], c.c, w * 0.95)
        wear("front")
        return
    e = h + t * 13 * yaw * z + u * (1 if H else 4) * z
    ey = last(c.eye, q0)
    bl = (i % 97) < 3 or ey == "closed"
    wt = (255, 255, 255)
    if c.look.get("eyes") == "fire" and ln == "fire":
        poly(im, [e + t * 10 * z - u * 5 * z, e - t * 8 * z + u * 7 * z, e - t * 4 * z - u * 5 * z], bgr(255, 214, 60))
    elif bl:
        line(im, e - t * 8 * z, e + t * 9 * z, wt, 3 * z)
    elif ey == "angry":
        poly(im, [e + t * 10 * z - u * 4 * z, e - t * 8 * z + u * 7 * z, e - t * 6 * z - u * 4 * z], wt)
    elif ey == "wide":
        circ(im, e + t * 2 * z, 8.5 * z, wt)
        circ(im, e + t * 4 * z, 3.4 * z, (30, 20, 20))
    else:
        poly(im, [e + t * 9 * z - u * 5 * z, e - t * 7 * z - u * 2 * z, e - t * 7 * z + u * 3 * z, e + t * 9 * z + u * 3 * z], wt)
    if mouth > 0.08:
        o = h + t * 17 * z - u * 15 * z
        a = np.array([t * 7 * z, u * (1.5 + 8 * mouth) * z])
        poly(
            im,
            [o + a[0] * np.cos(k_) + a[1] * np.sin(k_) for k_ in np.linspace(0, 6.28, 11)[:-1]],
            bgr(250, 236, 230) if sum(c.c) < 420 else bgr(120, 50, 50),
        )
    if c.look.get("beard"):
        bt = h + t * 12 * z - u * 20 * z
        poly(
            im,
            [bt - t * 16 * z, bt + t * 13 * z, bt + t * 6 * z - u * 30 * z, bt - t * 2 * z - u * 52 * z, bt - t * 10 * z - u * 26 * z],
            bgr(244, 244, 248),
        )
    if H:
        hat(im, v, b, u, t, z)
    wear("head")
    limb(im, q[NECK], q[near[0][0]], q[near[0][1]], c.c, w * 0.95)
    wear("front")


def gem(c):
    """Màu tinh thể phép: theo hệ đầu tiên của người cầm."""
    return next((x["col"] for x in c.look.get("forms", {}).values()), None)


def weapon(im, fx, v, c, p, q0, E):
    form = last(c.awake, q0)
    kd = last(c.wpn, q0)
    z = v.z * c.k
    if kd in arms.KEPT and not c.out(q0) or c.riding(q0):  # ngự kiếm thì binh khí ở dưới chân, hai tay để không
        return
    if kd == "guns":
        for h in ("L", "R"):
            d = c.dirh(q0, h, p)
            gun(im, v.p(*p[LH if h == "L" else RH]), (d[0], -d[1]), z)
    elif kd == "gun":
        d = c.dirh(q0, "R", p)
        gun(im, v.p(*p[RH]), (d[0], -d[1]), z)
    elif kd in arms.ARMS:
        arm, side, calm = arms.ARMS[kd], c.f(q0), c.calm(q0)
        a, b = (np.array(v.p(*o)) for o in c.sword(q0, p))
        d = U(b - a)
        _, slide, turn = c.pull(q0) if kd in arms.KEPT else (0, 0, 0)
        top = 14 + 62 * slide if turn > .97 and kd in arms.SHEATH else None  # phần lưỡi chưa ra khỏi vỏ thì khuất trong vỏ
        if arm.dual:  # tay kia một món giống hệt, vẽ trước cho nằm phía sau
            hot = any(x <= q0 < y for x, y in c.hot)
            g = c.hilt(q0, p, 1)[1] if turn > .4 else U(U(c.dirh(q0, "L", p)) * .35 + np.array([.92 * side, -.12])) if hot else np.array([.4 * side, -.95])
            sw, sg = c.steer(q0, "L") if c.paths else (0, None)
            if sw > 0:
                g = U(g * (1 - sw) + sg[2] * sw)
            o = np.array(v.p(*p[LH]))
            weapon_art.show(c.look, im, fx, kd, o, o + np.array([g[0], -g[1]]) * 100 * z, z, side, q0, E, top=top)
        if arm.use == "palm" and calm < 1:  # tay không đánh thì pháp bảo tự bay bên vai
            float_ = np.array(v.p(*(p[NECK] + np.array([-74 * side, 34 + 8 * np.sin(q0 / 8)]) * c.k)))
            a = float_ * (1 - calm) + a * calm
            b = a + U(np.array([.35 * side, -.94])) * 40 * z
        floor = v.p(p[RH][0], 0)[1]
        back = max(16.0, (floor - a[1]) / (-d[1] * z)) if kd in ("staff", "magic_staff", "moon_staff") and d[1] < -.1 and a[1] - d[1] * 165 * z > floor else None
        nock = v.p(*p[LH]) if arm.use == "bow" and kd != "crossbow" and any(h == "L" and x + 4 < q0 < y for x, y, h, *_ in c.aims) else None
        sw, sg = c.steer(q0) if c.paths else (0, None)
        long = 1 + (sg[6] - 1) * sw if sw > 0 else 1.
        old = c.sword(q0 - 1.6) if kd in arms.LIMP and any(x <= q0 < y for x, y in c.hot) else None  # phần mềm trễ lại sau tay
        lag = None if old is None else U((old[1] - old[0]) * [1, -1])
        art = weapon_art.of(c.look, kd)
        if art:
            view = weapon_art.pick(sg[7], sg[8]) if sw > .5 else "flat"
            weapon_art.draw(im, fx, art, kd, a, b, z, side, q0, view, None if top is None else top - 14 + weapon_art.lip(art, kd), long)
        else:
            weapon_art.show(c.look, im, fx, kd, a, b, z, side, q0, E, calm > .5 or any(x <= q0 < y for x, y in c.bloom), form["col"] if form else gem(c) if kd in arms.MAGIC else None, back, nock, top, long, lag)
        if gripping(c, q0) and not (hands.busy(c, q0) and "a" in hands.busy(c, q0)):
            draw_fist(im, v, c, p[RH], d, c.look)
            if sw > .5 and sg[5]:
                draw_fist(im, v, c, p[LH], d, c.look, True)
            elif arm.dual:
                draw_fist(im, v, c, p[LH], [g[0], -g[1]], c.look, True)
            elif any(x <= q0 < y for x, y in c.both):
                draw_fist(im, v, c, p[LH], d, c.look, True)
        if form and arm.use in ("blade", "pole") and top is None:
            elements.blade(im, fx, v, c, a, b, z, q0, form)
        elif E > 0 and kd == "sword" and top is None:
            line(fx, a / 2 + d * 6 * z, b / 2, (E, E * 0.55, E * 0.12), (8 + 9 * E) * z / 2)


def trail(im, fx, v, c, q0, E):
    K = 14
    P = [c.sword(q0 - 0.32 * k) for k in range(K)]
    if np.linalg.norm(P[0][1] - P[4][1]) / 1.28 < 17:
        return
    ov = im.copy()
    go = arms.ARMS[last(c.wpn, q0)].group == "con"
    for k in range(K - 1):
        a0, b0 = P[k]
        a1, b1 = P[k + 1]
        w = 1 - k / (K - 1)
        q = [v.p(*(a0 + (b0 - a0) * (1 - 0.75 * w))), v.p(*b0), v.p(*b1), v.p(*(a1 + (b1 - a1) * (1 - 0.75 * (w - 1 / (K - 1)))))]
        poly(ov, q, bgr(255, 250, 226) if go else bgr(236, 252, 255) if k < 5 else bgr(140, 214, 250))
        if not go:
            poly(fx, np.array(q) / 2, (0.75 * w * E, 0.42 * w * E, 0.1 * w * E))
    al = 0.4 if go else 0.8
    cv2.addWeighted(ov, al, im, 1 - al, 0, im)


def arc(im, v, q0, act, j, t0):
    if not t0 - 3.5 < q0 < t0 + 2.2:
        return
    K = 12
    P = [act.at(q0 - 0.3 * k)[j] for k in range(K)]
    ov = im.copy()
    for k in range(K - 1):
        line(ov, v.p(*P[k]), v.p(*P[k + 1]), (255, 255, 255), (26 * (1 - k / K) + 2) * v.z)
    cv2.addWeighted(ov, 0.72, im, 0.28, 0, im)


# ── nền ──
SWING = {"sky": 1., "mt1": 1., "b1": 1., "sea": 1., "b2": .85, "mt2": .85, "b3": .7, "gnd": .5}


def swung(key, A, way):
    """Nền khi máy xoay sang hướng khác: vật càng xa trôi càng nhiều, để cắt cảnh qua lại giữa hai người thì sau lưng mỗi người là một khoảng rừng khác."""
    if not way or "image" in A or "deep" in A or base_of(key) == "harbor":
        return A
    return {k: (v[0], v[1], (v[2][0] + way * 340 * SWING[k], v[2][1]), v[3]) if k in SWING and v is not None else v for k, v in A.items()}


def beside(v, c, q):
    """Máy quay riêng cho người đứng gần máy hơn một hàng: to hơn một chút, chân thấp hơn một chút."""
    if c.near and (g := c.nearness(q)) > 1.001:  # đúng phối cảnh của căn phòng: độ gần g thì to lên chừng này, chân chạm sàn ở hàng thấp hơn
        v = V2(v.cx, v.cy, min(6., v.z * g / max(.08, 1 - (v.z - 1) * (g - 1))), v.dx, v.dy, v.hill)
    (t0, a), (t1, b) = ([(-99, 0)] + [k for k in c.lane if k[0] <= q])[-2:]
    n = a + (b - a) * float(ss((q - t1) / 14))
    if n < .01:
        return v
    x, k = c.x(q), 1 + .07 * n
    h = v.hill(x) if v.hill else 0
    return V2(x - (x - v.cx) / k, h - (h - v.cy) / k + 30 * n / k, v.z * k, v.dx, v.dy, v.hill)


def nen(key, v, A, sky=None):
    """sky: hàm vẽ thêm lên nền trời, nằm sau núi."""
    if "deep" in A:
        f = A["deep"].draw(v)
        return sky(f) if sky else f
    if "image" in A:
        c, _, (ox, oy), p = A["image"]
        zl = 1 + (v.z - 1) * p**0.5
        if TALL:  # khổ dọc cao hơn: phóng ảnh lên và nhấc mặt đất để phủ kín
            zl, oy = zl * 1.28, int(c.shape[0] * 0.66)
        M = np.float32([[zl, 0, OX - (ox + v.cx * p) * zl + v.dx * p**0.5], [0, zl, OY + v.cy * v.z + v.dy - oy * zl]])
        f = cv2.warpAffine(c, M, (W, Ht), borderMode=cv2.BORDER_REFLECT_101)
        return sky(f) if sky else f
    if "b1" not in A:
        f = D.bg(v, A)
        return sky(f) if sky else f
    f = None
    for k in ("sky", "b1", "b2", "b3", "gnd"):
        c, a, (ox, oy), p = A[k]
        zl = 1 + (v.z - 1) * p**0.5
        base = OY - (22 * (k != "gnd") - v.cy) * v.z + v.dy  # chân cảnh vật chìm sau mép đất
        if k == "sky":
            base = OY + 270
        M = np.float32([[zl, 0, OX - (ox + v.cx * p) * zl + v.dx * p**0.5], [0, zl, base - oy * zl]])
        if k in ("b1", "b2", "b3"):  # hết lớp thì soi gương nối tiếp sang hai bên; dưới chân cảnh vật thì trống
            I, al = (cv2.warpAffine(m, M, (W, Ht), borderMode=cv2.BORDER_REFLECT_101) for m in (c, a))
            al[max(0, int(np.ceil(M[1, 2] + a.shape[0] * zl))):] = 0
            top = int(np.clip(np.ceil(M[1, 2]), 0, Ht - 1))
            if base_of(key) in ("hall", "cave"):  # trần nhà, nóc hang: kéo dài lên
                I[:top], al[:top] = I[top], al[top]
            elif base_of(key) not in ("bamboo", "forest"):  # chỉ rừng mới có tán lá che kín phía trên
                al[:top] = 0
            f = D.over(f, I, al)
            continue
        I = cv2.warpAffine(c, M, (W, Ht), borderMode=cv2.BORDER_REFLECT_101 if k == "gnd" else cv2.BORDER_REPLICATE)
        if a is None:
            f = sky(I) if sky else I
            continue
        if k == "gnd" and v.hill:
            f = D.over(f, *D.rolling(v, c, a, M))
            continue
        # Nhìn ra ngoài hết lớp đất: kéo dài mép đất, không để lộ lớp nền phía sau
        f = D.over(f, I, cv2.warpAffine(a, M, (W, Ht), borderMode=cv2.BORDER_REPLICATE))
    return f


def ride(f, fx, v, c, p, q, t0, off):
    """Thanh phi kiếm phát sáng dưới chân người đang ngự kiếm; sau lúc `off` kiếm tự bay đi."""
    side, k, z = c.f(q), c.k, v.z * c.k
    x, y = c.x(q), min(p[LF][1], p[RF][1]) - 16 * k
    if q > off:
        x, y = x + side * 60 * (q - off), y + 1.6 * (q - off) ** 1.5
    tilt = float(np.clip((c.at(q + 1, False)[HIP, 1] - c.at(q - 1, False)[HIP, 1]) / 90, -.13, .13)) + .03 * np.sin(q / 11)
    a, b = np.array(v.p(x - side * 150 * k, y - 150 * k * tilt)), np.array(v.p(x + side * 150 * k, y + 150 * k * tilt))
    kd = c.mount(q)
    if kd and q > off:  # xuống đất thì binh khí bay ngược về tay hoặc về vỏ
        u = float(ss((q - off) / 13))
        if u >= 1:
            return
        x, y = c.x(q), c.at(off - .01, False)[[LF, RF], 1].min() - 16 * k
        h, tip = c.sword(q, p)
        lift = np.array([-side * 90 * k, 60 * k]) * np.sin(np.pi * u)
        a = np.array(v.p(*(np.array([x - side * 150 * k, y]) * (1 - u) + h * u + lift)))
        b = np.array(v.p(*(np.array([x + side * 150 * k, y]) * (1 - u) + tip * u + lift)))
    for n in range(7):  # vệt sáng kéo theo sau
        r = RR[(n * 19 + 3) % 6000]
        o = np.array([-side * (40 + 300 * r[0]) * z, (r[1] - .5) * 60 * z])
        e = np.array([-side * (90 + 130 * r[2]) * z, 0])
        line(f, a + o, a + o + e, bgr(196, 236, 255), (1.5 + 3 * r[3]) * z)
        line(fx, (a + o) / 2, (a + o + e) / 2, (.5, .36, .12), 4 * z)
    if kd:
        arm = arms.ARMS[kd]
        tail = 150 if arm.use == "pole" else 0  # gậy, thương còn phần cán phía sau tay cầm
        size = z * (1 + (max(1., 285 / (arm.tip + tail)) - 1) * (1 - (float(ss((q - off) / 13)) if q > off else 0)))
        d = U(b - a)
        base = (a + b) / 2 - d * (arm.tip - tail) * .47 * size if q <= off else a
        glow = arms.Pen(f, fx, base, d, z, side, q, 0)
        glow.glow([(-tail * size / z, 0), (arm.tip * size / z, 0)], 34, bgr(120, 220, 255), .75)
        weapon_art.show(c.look, f, fx, kd, base, base + d * 100 * size, size, side, q, .3)
        return
    pen = arms.Pen(f, fx, a + U(b - a) * 40 * z, U(b - a), z * 1.45, 1, q, 0)
    pen.glow([(-10, 0), (175, 0)], 30, bgr(120, 220, 255), .9)
    pen.grip(22, bgr(230, 236, 250), bgr(120, 200, 255), 12)
    pen.straight(12, 175, 8, (255, 255, 255), bgr(150, 226, 255), 30)


def rain(f, i, den, wind=-0.22):
    M = np.zeros((Ht // 2, W // 2), np.uint8)
    for k in range(int(240 * den)):
        r = RR[(k * 7) % 6000]
        sp = 34 + 34 * r[2]
        high, wide = Ht // 2 + 360, W // 2 + 140
        y = (r[0] * high + i * sp) % high - 150
        x = (r[1] * (wide + 100) + y * wind) % wide - 60
        L = 20 + 42 * r[2]
        cv2.line(M, (int(x), int(y)), (int(x + L * wind), int(y + L)), int(70 + 110 * r[3]), 1, 16)
    return D.over(f, (255, 236, 214), cv2.convertScaleAbs(cv2.resize(M, (W, Ht)), alpha=150 / 255))


def quang(fx, c, r, col):
    x, y = c
    x0, x1, y0, y1 = [int(k) for k in (max(0, x - r), min(W // 2, x + r), max(0, y - r), min(Ht // 2, y + r))]
    if x1 <= x0 or y1 <= y0:
        return
    Y, X = np.mgrid[y0:y1, x0:x1]
    g = np.clip(1 - np.hypot(X - x, Y - y) / r, 0, 1) ** 2
    fx[y0:y1, x0:x1] += (g[..., None] * np.array(col)).astype(np.float32)


def blend(f, col, al):
    return cv2.addWeighted(f, 1 - al, np.full_like(f, np.array(col, np.uint8)), al, 0)


def bloom(f, fx):
    """Cộng ánh sáng toả của lớp phát sáng vào hình."""
    if fx.max() <= 0.01:
        return f
    g1 = cv2.GaussianBlur(fx, (0, 0), 7)
    sm = cv2.resize(fx, (W // 8, Ht // 8), interpolation=cv2.INTER_AREA)
    g2 = cv2.GaussianBlur(sm, (0, 0), 9)
    G = cv2.resize(g1 * 0.75, (W, Ht)) + cv2.resize(g2 * 1.1, (W, Ht))
    return cv2.addWeighted(f, 1, G, 165, 0, dtype=cv2.CV_8U)


def _shot(S, q):
    """(số thứ tự hình minh hoạ đang chiếu hoặc None, lúc bắt đầu)."""
    start = -99
    for k, s in enumerate(S.story):
        if s["t0"] <= q < s["t1"]:
            return k, s["t0"]
        if s["t1"] <= q:
            start = s["t1"]
    return None, start


def _picture(S, i):
    """Hình trước khi thêm chữ: sân khấu hoặc hình minh hoạ, đổi qua lại thì mờ chồng trong 8 nhịp."""
    if not S.story:
        return _world(S, i)
    from .story import picture

    q = S.CLK[i]
    show = lambda k: _world(S, i) if k is None else picture(S.story[k], i - S.real(S.story[k]["t0"]), q)
    k, start = _shot(S, q)
    f = show(k)
    if start > 1 and q - start < 8:
        old = _shot(S, start - .5)[0]
        g = (q - start + 1) / 9
        f = cv2.addWeighted(f, g, show(old), 1 - g, 0)
    return f


def view(S, i):
    """Máy quay ở khung i; đất nhấp nhô thì máy cũng lên xuống theo."""
    cx, cy, z = S.CAM[i]
    if arenas.active(S, S.CLK[i]):  # rời khỏi mặt đất rồi thì không còn gò cao gò thấp
        return V2(cx, cy, z, *S.shake(i))
    return V2(cx, cy + (S.hill(cx) if S.hill else 0), z, *S.shake(i), S.hill)


def _world(S, i):
    if now := acted.active(S, S.CLK[i]):
        f = acted.picture(S, i, now)
        if S.rain:
            f = rain(f, i, S.rain * (.35 + .5 * weather.level(S, S.CLK[i])), -0.18 - 0.3 * S.wind)
        return weather.draw(S, f, i, view(S, i)) if S.air else f
    cut = angles.active(S, S.CLK[i])
    if not cut:
        return _stage(S, i)

    def world(i, cam, without):
        """Sân khấu như thường nhưng quay từ máy khác và bớt một người."""
        kept, crew, way = S.CAM[i].copy(), S.nv, S.GOC[i]
        S.CAM[i], S.nv, S.GOC[i] = cam, [c for c in crew if c is not without], 0
        try:
            return _stage(S, i)
        finally:
            S.CAM[i], S.nv, S.GOC[i] = kept, crew, way

    f = angles.shot(S, i, cut, world)
    if cut["kind"] == "high" and "fog" in S.air:  # sương phủ đều, để không trong veo giữa hai khung mờ sương
        f = blend(f, (150, 142, 132) if S.thick or weather.is_dark(S.nen) or S.rain else (238, 234, 228), .3)
    if cut["kind"] != "back":  # khung qua vai đã có mưa gió của sân khấu
        if S.rain:
            f = rain(f, i, S.rain * (.35 + .5 * weather.level(S, S.CLK[i])), -0.18 - 0.3 * S.wind)
        if S.air and cut["kind"] != "high":  # nhìn từ trên xuống thì không có màn sương ngang chân trời
            f = weather.draw(S, f, i, view(S, i))
    return f


def _stage(S, i):
    q = S.CLK[i]
    z = S.CAM[i][2]
    v = view(S, i)
    who, amp = S.talk(i)
    ring = arenas.active(S, q)
    if ring:
        f = arenas.back(S, v, q, ring, nen)
    elif S.nen:
        f = nen(S.nen, v, swung(S.nen, S.art, S.GOC[i]))
    else:
        f = np.zeros((Ht, W, 3), np.uint8)
    fx = np.zeros((Ht // 2, W // 2, 3), np.float32)
    for a, b, k in S.dim:
        g = k * min(1, (q - a) / 8) * (1 if q < b else max(0, 1 - (q - b) / 20))
        if q > a and g > 0:
            f = blend(f, bgr(26, 18, 60), g)
    if S.bolts:
        weather.strike(S, f, fx, i)
    for h in S.pre if not ring else ():
        f = h(f, fx, v, q, i) if True else f
    f = weather.behind(S, f, i)
    if S.props and not ring:
        things.draw(S, f, v, q)
    vis = sorted((c for c in S.nv if last(c.vis, q)), key=lambda c: (any(t0 <= q < t1 and h != "own" for t0, t1, h, _ in c.palms) - any(t0 <= q < t1 and h == "own" for t0, t1, h, _ in c.palms), any(t0 <= q < t1 for t0, t1 in c.fore), c.nearness(q) if c.near else 1., last(c.lane, q)))  # người đặt tay lên vai bạn thì vẽ sau
    if ring:
        vis = [c for c in vis if c in ring["who"]]
    Ps = {id(c): c.at(q) for c in vis}
    for c in vis:
        if c.off is None and not (c.fade and q > (c.fade[0] + c.fade[1]) / 2) and not (ring and ring["kind"] != "roof"):
            D.shadow(f, beside(v, c, q), Ps[id(c)], 0)
    for c, t0, t1, col in S.gh:
        if t0 < q < t1:
            for k in (3, 2, 1):
                ov = f.copy()
                man(ov, v, c, c.at(q - 1.7 * k), i, q, mono=bgr(*col))
                al = 0.34 - 0.08 * k
                cv2.addWeighted(ov, al, f, 1 - al, 0, f)
    for h in S.mid if not ring else ():
        f = h(f, fx, v, q, i)
    if not ring:
        wounds.spray(f, v, q, S.blood, True)
    for c, t0, t1, end in S.rides:
        if t0 <= q < t1 and any(c is x for x in vis):
            ride(f, fx, v, c, Ps[id(c)], q, t0, end)
    if not ring:
        for c in vis:
            pets.draw(f, fx, beside(v, c, q), c, i, False)
    for c in vis:
        p, u = Ps[id(c)], beside(v, c, q)
        hr = last(c.hair, q)
        if hr == "fire":

            def hd(t, c=c):
                return (lambda p: p[HEAD] + (p[HEAD] - p[NECK]) * 0.34)(c.at(t))

            lv = last(c.flame, q)
            D.flame(f, fx, u, q, hd, 2.6, 37 * c.k * lv, 1, 10 * lv + 1, (c.f(q) * -1.6, 0), glow=0.2)
        kd = last(c.wpn, q)
        behind = c.calm(q) > .5 and last(c.hold, q) == "back"
        if behind:
            weapon(f, fx, u, c, p, q, 0.22 if kd == "sword" else 0)
        if kd in BLADES and c.out(q) and any(a <= q < b + 5 for a, b in c.hot) and not any(a <= q < b for a, b in (*c.limp, *c.mute)):  # đổi thế cầm thì không để lại vệt chém
            trail(f, fx, u, c, q, 0.7)
        before = f.copy() if c.hole or c.fade else None
        person(f, u, c, p, i, q, mouth=amp if who == c.id else 0)
        level = last(c.wound, q)
        if c.halve and q >= c.halve[0]:  # vũ khí còn nằm trong tay của nửa trên
            p, level = torn.upper(c, q), 0
        if c.sore is not None and q >= c.sore and level < 3:
            pass  # vết thương nằm ở cánh tay, vfx.bleed đã vẽ
        elif c.stab and q >= c.stab[0]:
            pass  # vết đâm vẽ ở torn.stabbed
        elif level and S.genre.blood:
            wounds.paint(f, u, c, p, q, level, max(t for t, n in c.wound if t <= max(q, 0)))
        elif level > 1:
            wounds.dizzy(f, u, p, q, c.k)
        if not behind:
            weapon(f, fx, u, c, p, q, 0.22 if kd == "sword" else 0)
        if c.iai and c.front(q)[0] > .3:
            held_front(f, fx, u, c, p, q)
        if c.stab and q >= c.stab[0]:
            by = c.stab[2]
            torn.stabbed(f, u, c, p, q, by, lambda ov: weapon(ov, fx, v, by, by.at(q), q, 0))
        if c.hole:
            torn.pierce_hole(f, fx, before, u, c, p, q)
        if c.fade and q >= c.fade[0]:
            torn.dissolve(f, fx, before, u, c, p, q)
        form = last(c.awake, q)
        if form:
            elements.around(f, fx, u, c, p, i, q, form, amp if who == c.id else 0)
        elif c.glows and c.look.get("body_image") and elements.casting(c, q):
            elements.mark(f, fx, u, c, p, q, None, i, amp if who == c.id else 0)
        if last(c.fists, q):
            for j, sd in ((LH, 4), (RH, 5)):
                D.flame(f, fx, u, q, lambda t, j=j, c=c: c.at(t)[j], 1.6, 25, sd, 7, glow=0.22)
    for c in vis:
        hands.draw(f, beside(v, c, q), c, Ps[id(c)], q)
        if not ring:
            pets.draw(f, fx, beside(v, c, q), c, i, True)
    if ring:
        arenas.front(S, f, v, q, ring)
    for h in S.post:
        f = h(f, fx, v, q, i)
    wounds.spray(f, v, q, S.blood, False)
    wounds.gush(f, v, q, S.gush)
    # súng đạn
    for n, (t, ta, mz, tg, out, a, h) in enumerate(S.shots):
        d = U(tg - mz)
        r = i - S.real(t)
        kind = last(a.wpn, t)
        own = kind in arms.SHOOTS  # tên, ám khí, pháp bảo: không có lửa đầu nòng và vỏ đạn
        if 0 <= r < 4 and not own:
            mz2, d2 = a.muzzle(q, h)
            g = 1 - r / 4
            c0 = np.array(v.p(*mz2))
            dd = np.array([d2[0], -d2[1]])
            nn = np.array([-dd[1], dd[0]])
            L = 150 * z * g
            for sc, cl in ((1, bgr(255, 120, 30)), (0.7, bgr(255, 214, 90)), (0.4, (255, 255, 255))):
                poly(
                    f,
                    [
                        c0,
                        c0 + dd * L * 0.3 * sc + nn * 34 * z * sc * g,
                        c0 + dd * L * sc * 1.1,
                        c0 + dd * L * 0.3 * sc - nn * 34 * z * sc * g,
                    ],
                    cl,
                )
            D.star(f, fx, v, mz2[0], mz2[1], 62 * g + 12, bgr(255, 190, 90), n * 1.1)
            quang(fx, c0 / 2, 230 * z, (0.10 * g, 0.40 * g, 0.85 * g))
        sa = q - t
        if 0 <= sa < 26 and not own:  # vỏ đạn
            rr = RR[(n * 37) % 6000]
            x = mz[0] - d[0] * 50 * 1 - d[0] * (3 + 3 * rr[0]) * sa
            y = mz[1] + (9 + 4 * rr[1]) * sa - 0.9 * sa * sa
            if y < 4:
                y = 4 + abs(np.sin(sa * 0.9)) * 14 * max(0, 1 - sa / 26)
            c0 = np.array(v.p(x, y))
            an = sa * 1.1 + n
            e = np.array([np.cos(an), np.sin(an)]) * 8 * z
            line(f, c0 - e, c0 + e, bgr(240, 190, 80), 5.5 * z)
        if t <= q < ta:
            hd = mz + d * (np.linalg.norm(tg - mz) * (q - t) / (ta - t))
            if own:
                p0, p1 = np.array(v.p(*hd)), np.array(v.p(*(hd + d * 10)))
                small = arms.ARMS[kind].group == "amkhi"
                if small:  # món nhỏ bay một mình: có vệt sáng theo sau thì mắt mới kịp thấy
                    tl = np.array(v.p(*(hd - d * min(190, np.linalg.norm(hd - mz)))))
                    line(f, tl, p0, bgr(190, 224, 250), 2.6 * z)
                    line(fx, tl / 2, p0 / 2, (.5, .36, .14), 7 * z)
                weapon_art.missile(a.look, arms.Pen(f, fx, p0, U(p1 - p0), z * (1.3 if small else 1), 1, q, 0), kind)
                continue
            tl = hd - d * min(230, np.linalg.norm(hd - mz))
            line(f, v.p(*tl), v.p(*hd), bgr(255, 120, 40), 5 * z)
            line(f, v.p(*(hd - (hd - tl) * 0.5)), v.p(*hd), bgr(255, 230, 140), 7 * z)
            circ(f, v.p(*hd), 9 * z, (255, 255, 255))
            line(fx, np.array(v.p(*tl)) / 2, np.array(v.p(*hd)) / 2, (0.12, 0.5, 1.1), 9 * z)
        b = q - ta
        if 0 <= b < 26:
            if out in ("cat", "bat", "gay"):
                g = max(0, 1 - b / 7)
                if g > 0:
                    D.star(f, fx, v, tg[0], tg[1], (150 if out == "gay" else 88) * g + 8, bgr(170, 230, 255), n * 1.7)
                D.sparks(
                    f, fx, v, q, tg[0], tg[1], ta, 34 if out == "gay" else 16, bgr(255, 210, 110), 20 if out == "gay" else 15, n + 60, 16
                )
            if out == "cat":
                for sg in (1, -1):
                    e = U(d + np.array([0, sg * 0.42]))
                    o = tg + e * 46 * b
                    line(f, v.p(*(o - e * 60)), v.p(*o), bgr(255, 170, 70), max(1, 6 * z * (1 - b / 12))) if b < 12 else 0
            if out == "bat":
                e = U(np.array([-d[0] * (0.4 if n % 2 else -0.5), 1.0]))
                o = tg + e * 60 * b
                (line(f, v.p(*(o - e * 120)), v.p(*o), bgr(255, 214, 120), 5 * z * (1 - b / 10)) if b < 10 else 0)
        if out == "dat" and 0 <= b < 24:
            f = D.puffs(f, v, q, ta, tg[0], 12, 46, 34, 24, n + 9, bgr(196, 160, 126), 2.4, d[0] * 50)
            D.sparks(f, fx, v, q, tg[0], 6, ta, 14, bgr(150, 120, 100), 13, n + 40, 14)
    for n, (t0, kd, a, vc, j) in enumerate(S.HIT):
        if kd == "miss":
            continue
        px = a.at(t0)[j] if kd in ("punch", "kick") else vc.at(t0)[CHEST] * 0.6 + vc.at(t0)[NECK] * 0.4
        blow = a.steer(t0) if a.paths else (0, None)
        if blow[0] > .3:  # đánh bằng binh khí: tia nổ ở đầu nào của món đó chạm vào người
            o, b = a.sword(t0)
            arm = arms.ARMS[last(a.wpn, t0)]
            ends = [b] + ([o - U(b - o) * arm.back * a.k] if arm.back > 100 else [])
            px = min(ends, key=lambda e: abs(e[0] - vc.x(t0)))
        elif kd in ("punch", "kick"):
            arc(f, v, q, a, j, t0)
        ra = i - S.real(t0)
        if 0 <= ra < 9:
            Rr = {"punch": 95, "kick": 150, "slash": 120, "final": 240}[kd]
            g = 1 - ra / 9
            D.star(
                f,
                fx,
                v,
                px[0],
                px[1],
                Rr * (0.55 + 0.9 * g) * g**0.3,
                bgr(255, 220, 150) if kd in ("punch", "kick") else bgr(150, 224, 255),
                n * 1.3,
            )
            ov = f.copy()
            circ(ov, v.p(*px), Rr * (0.7 + ra * 0.28) * z, (255, 255, 255), int(10 * g * z) + 1)
            cv2.addWeighted(ov, g, f, 1 - g, 0, f)
            if kd in ("slash", "final"):
                dd = np.array([1, 0.55 if n % 2 else -0.5]) * 300
                line(f, v.p(*(px - dd * (0.4 + ra * 0.08))), v.p(*(px + dd * (0.4 + ra * 0.08))), (255, 255, 255), 15 * g * z)
                line(fx, np.array(v.p(*(px - dd * 0.6))) / 2, np.array(v.p(*(px + dd * 0.6))) / 2, (1.0, 0.6, 0.15), 16 * g * z)
        D.sparks(
            f,
            fx,
            v,
            q,
            px[0],
            px[1],
            t0,
            {"punch": 16, "kick": 26, "slash": 34, "final": 80}[kd],
            bgr(255, 200, 90) if kd in ("punch", "kick") else bgr(120, 214, 255),
            {"punch": 15, "kick": 21, "slash": 24, "final": 40}[kd],
            n + 20,
            18,
        )
    for d in S.dust:
        f = D.puffs(
            f,
            v,
            q,
            d[0],
            d[1],
            d[2],
            d[3],
            d[4],
            24,
            int(d[0]) % 50,
            bgr(190, 150, 120) if S.nen not in ("night", "harbor", "snow") and not str(S.nen).endswith("@night") else bgr(86, 96, 124) if not str(S.nen).startswith("snow") else bgr(214, 222, 234),
            0.7,
            d[5],
        )
    f = bloom(f, fx)
    if S.nen and S.art.get("fg") is not None and not ring:
        f = D.fg(f, v, S.art)
    if S.rain:
        f = rain(f, i, S.rain * (.35 + .5 * weather.level(S, q)), -0.18 - 0.3 * S.wind)
    if S.air:
        f = weather.draw(S, f, i, v)
    for n, (t0, kd, a, vc, j) in enumerate(S.HIT):
        ra = i - S.real(t0)
        p = a.at(t0)[j]
        if kd in ("kick", "final") and 0 <= ra < 5:
            f = D.speed(f, v, p[0], p[1], ra // 2 + 3, 0.55 * (1 - ra / 6))
        if kd == "final" and 0 <= ra < 9 and ra in (1, 2, 5, 6):
            wh = ra in (1, 2)
            col = (12, 10, 16) if wh else (255, 255, 255)
            b = np.full_like(f, 255 if wh else 14)
            p = vc.at(t0)[CHEST]
            b = D.speed(b, v, p[0], p[1], ra + 9, 1.0, wh)
            for c in vis:
                person(b, v, c, Ps[id(c)], i, q, mono=col)
            line(b, v.p(p[0] - 520, p[1] - 150), v.p(p[0] + 520, p[1] + 150), (0, 0, 0) if wh else (60, 60, 255), 16 * z)
            f = b
    for t0, n, col in S.flash:
        ra = i - S.real(t0)
        if 0 <= ra < n:
            f = blend(f, bgr(*col), max(0, 1 - ra / n) ** 1.3)
    return f


def frame(S, i):
    q = S.CLK[i]
    pic = _picture(S, i)
    f = cv2.multiply(genres.grade(pic, S.genre), D.VG, dtype=cv2.CV_8U)
    b = 0
    for k, (t, o) in enumerate(S.bar):
        if t <= q:
            p0 = S.bar[k - 1][1] if k else o
            b = p0 + (o - p0) * min(1, (q - t) / 14)
    b = 0 if TALL else int(84 * b)  # phim dọc xem trên điện thoại: dùng hết khung hình
    if b:
        f[:b] = 0
        f[-b:] = 0
    for t, k, w, sb in S.say:
        r0 = S.real(t)
        n = S.vd.get(k, 2.0) * 30 + 8
        if 0 <= i - r0 + 2 < n + 2 and sb and S.phude:
            y = Ht * S.sub_pos // 100 if S.sub_pos else 1540 if TALL else 962
            D.text(f, S.subs.get(k) or sb, min(1, (i - r0 + 2) / 5, (n - i + r0) / 6), y, round((56 if TALL else 48) * S.sub_size / 100), centred=TALL or S.sub_pos > 0)
    for t0, t1, tx, y, sz, col in S.txt:
        if t0 <= q < t1:
            D.text(f, tx, min(1, (q - t0) / 14, (t1 - q) / 12), y, sz, col)
    if S.closing and i >= S.closing[0]:
        f = closing.draw(S, f, i)
    if i < S.fin:
        f = blend(f, (S.fcol,) * 3, 1 - i / S.fin)
    if S.fout and S.N - i <= S.fout:
        f = blend(f, (S.fo_col if hasattr(S, "fo_col") else 0,) * 3, 1 - (S.N - i - 1) / S.fout)
    return f
