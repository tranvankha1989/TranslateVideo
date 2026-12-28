"""Đường đánh riêng của từng món cầm tay, dựa trên cách dùng ngoài đời: kiếm đâm và gẩy cổ tay, đao bổ và cuốn, thương khoanh vòng nhỏ rồi trượt cán đâm dài, kích đâm xong móc về, côn đánh cả hai đầu...

Mỗi đòn là một chuỗi mốc K (lấy đà, vòng qua) và C (chạm đích). Góc: 0 chĩa vào đối thủ, 90 dựng đứng, 180 ngả ra sau; đi quá 360 là xoay trọn vòng.
Tay tính từ cổ (trước, lên). `flat` = quét ngang quanh người (góc là hướng nhìn từ trên xuống) chứ không quay trong mặt tranh."""
from typing import NamedTuple

import numpy as np

from . import arms
from .motion import CHEST, NECK


class K(NamedTuple):
    dt: float
    ang: float
    x: float
    y: float
    slide: float = 0      # cán trượt ra trước trong tay
    left: float = 0       # tay kia nắm cách tay thuận bao xa trên cán (đòn có two=True)
    grow: float = 1
    flat: float = 0


class C(NamedTuple):
    dt: float
    ang: float
    x: float
    high: float           # chạm đích ở độ cao nào: 215 đầu, 180 ngực, 130 bụng, 45 chân
    slide: float = 0
    left: float = 0
    grow: float = 1
    flat: float = 0
    end: int = 1          # -1: đánh bằng đầu kia của cán
    hand: str = "R"


class Move(NamedTuple):
    name: str
    keys: tuple
    body: tuple
    two: bool = False     # hai tay cùng cầm
    off: tuple = ()       # đường đi của tay trái với món đi đôi
    drag: bool = False    # móc kéo đối thủ về phía mình
    heavy: bool = False
    blunt: bool = False   # đánh dập chứ không cắt
    open: tuple = ()      # ô bung ra từ lúc nào tới lúc nào
    hop: float = 0        # nhún người lên trước khi giáng
    turn: tuple = ()      # xoay lưng lại rồi quay về


def _b(*a):
    return a


THRUST = _b(("guard", 0), ("coil", 9), ("lunge", 9), ("lunge", 5), ("guard", 9))
CHOP = _b(("guard", 0), ("tall", 11), ("lunge", 9), ("lunge", 6), ("guard", 9))
LOW = _b(("guard", 0), ("coil", 8), ("low", 10), ("low", 5), ("guard", 9))
FIRM = _b(("guard", 0), ("coil", 8), ("press", 10), ("press", 5), ("guard", 9))

MOVES = {
    # ── Kiếm: mũi nhọn, hai lưỡi. Đâm, gẩy cổ tay, điểm ──
    "sword": (Move("đâm rồi gẩy cổ tay", (K(-20, 40, 14, -40), C(-9, 2, 88, 184), K(-5, -46, 60, -34), C(0, 34, 84, 206), K(6, 70, 62, 10)), THRUST),
              Move("xoay lưng quét ngang một vòng", (K(-26, 30, 40, -20, 0, 0, 1, .8), K(-16, -150, -20, -24, 0, 0, 1, 1), K(-8, -260, -10, -20, 0, 0, 1, 1), C(0, -360, 78, 186, 0, 0, 1, 1), K(8, -430, 40, -30, 0, 0, 1, 1)),
                   _b(("guard", 0), ("coil", 9), ("coil", 8), ("lunge", 9), ("press", 6), ("guard", 9)), turn=(-23, -12)),
              None),  # None: chém theo động tác người thật
    "short_sword": (Move("áp sát đâm ba nhát", (K(-19, 14, 10, -46), C(-12, 0, 82, 150), K(-9, 10, 26, -40), C(-6, 4, 86, 190), K(-3, 6, 26, -30), C(0, -2, 90, 176), K(4, 0, 78, -14)), FIRM),),
    "great_sword": (Move("xoay hai vòng theo đà rồi bổ", (K(-26, 150, -30, -10, 0, -26, 1, 1), K(-17, 0, 60, -26, 0, -26, 1, 1), K(-10, -200, -20, 6, 0, -26, 1, .6), C(0, -345, 64, 176, 0, -26), K(8, -392, 54, -60, 0, -26)),
                         _b(("guard", 0), ("coil", 8), ("press", 9), ("tall", 6), ("lunge", 8), ("lunge", 8), ("guard", 10)), True, heavy=True, turn=(-20, -10)),),
    "soft_sword": (Move("vảy cho lưỡi uốn qua thế đỡ", (K(-21, 120, 0, 10), K(-13, -30, 66, -30), K(-7, 80, 40, 10), C(0, -8, 84, 192), K(7, -60, 60, -40)), FIRM),),
    "twin_swords": (Move("hai kiếm thay nhau rồi cắt kéo", (K(-22, 110, 0, 16), C(-13, -6, 84, 196), K(-8, 120, 20, 20), C(0, 14, 78, 190), K(6, -40, 60, -40)), FIRM,
                         off=(K(-22, 60, 30, -30), K(-14, 130, -4, 10), C(-6, 0, 80, 160), K(-3, -50, 40, -40), C(0, -14, 78, 176), K(6, 40, 60, 10))),),
    "ancient_sword": (Move("gạt nặng rồi đâm chìm người", (K(-22, 96, 26, -14), K(-12, 20, 66, -36), K(-8, 14, 26, -40), C(0, -4, 90, 172), K(7, -4, 84, -20)), THRUST),),
    "demon_sword": (Move("kéo lê rồi hất ngược lên", (K(-22, -150, -46, -56), K(-10, -118, -20, -70), C(0, 18, 82, 188), K(8, 100, 44, 40)), _b(("guard", 0), ("low", 12), ("lunge", 9), ("press", 8), ("guard", 9)), heavy=True),),
    "god_sword": (Move("vẽ trọn một vòng rồi bổ thẳng", (K(-26, 0, 60, -20), K(-15, 200, -20, 0), K(-8, 128, 10, 62), C(0, -8, 80, 196), K(8, -44, 66, -50)), CHOP, hop=26),),
    "jade_sword": (Move("ba điểm nhẹ cổ tay", (K(-20, 60, 30, -20), C(-13, 12, 84, 210), K(-10, 44, 58, -10), C(-6, -14, 86, 140), K(-3, 30, 56, -20), C(0, 4, 92, 186), K(6, 40, 60, -10)), _b(("guard", 0), ("rise", 7), ("press", 11), ("press", 5), ("guard", 9))),),
    "broken": (Move("lao vào đâm liều", (K(-17, 60, -6, 0), C(-8, 0, 88, 170), K(-4, 30, 24, -10), C(0, -10, 90, 190), K(5, -20, 70, -30)), FIRM),),
    # ── Đao: một lưỡi, sống dày. Bổ, cuốn quanh người ──
    "tang_blade": (Move("hai tay bổ thẳng rồi cắt ngang", (K(-24, 120, 6, 56, 0, -20), C(-12, -4, 74, 200, 0, -20), K(-7, 110, 10, -26, 0, -20, 1, .9), C(0, 0, 70, 160, 0, -20, 1, .9), K(8, -70, 40, -40, 0, -20, 1, .9)),
                        _b(("guard", 0), ("tall", 8), ("press", 6), ("coil", 4), ("lunge", 7), ("lunge", 5), ("guard", 9)), True),),
    "twin_blades": (Move("song đao cuốn như bánh xe", (K(-26, 60, 30, 10), K(-19, -70, 40, -50), K(-14, -220, -20, 0), C(-8, -352, 74, 200), K(-3, -540, -10, -10), C(0, -704, 76, 190), K(7, -790, 40, -56)), FIRM,
                         off=(K(-26, 180, -20, 0), K(-20, 60, 30, 20), K(-14, -60, 44, -46), K(-9, -200, -10, 0), C(-3, -352, 74, 150), K(4, -440, 40, -50))),),
    "heavy_blade": (Move("vác vai rồi bổ sập", (K(-28, 152, -10, 12, 0, -24), K(-12, 170, -6, 44, 0, -24), C(0, -16, 72, 180, 0, -24), K(8, -40, 60, -62, 0, -24)), CHOP, True, heavy=True, hop=34),),
    "great_blade": (Move("xoay lưng quét ngang trọn vòng", (K(-28, 40, 30, -30, 0, 58, 1, .9), K(-16, -160, -34, -30, 0, 58, 1, 1), K(-7, -270, 0, -26, 0, 58, 1, 1), C(0, -360, 46, 168, 26, 40, 1, 1), K(9, -440, 36, -34, 0, 50, 1, 1)),
                         _b(("guard", 0), ("coil", 10), ("coil", 8), ("lunge", 9), ("press", 8), ("guard", 10)), True, heavy=True, turn=(-24, -12)),
                    Move("vung cả cán bổ từ trên cao", (K(-26, 60, 24, -20, 0, 50), K(-12, 158, -14, 30, 0, 50), C(0, -14, 56, 184, 20, 40), K(8, -34, 48, -56, 0, 50)), CHOP, True, heavy=True, hop=20)),
    "long_blade": (Move("cắt chân ngựa rồi hất lên", (K(-28, 170, -30, -34, 0, 52, 1, .8), C(-13, 0, 52, 42, 16, 40, 1, .5), K(-7, -36, 46, -66, 0, 46), C(0, 16, 56, 190, 16, 40), K(8, 74, 40, 10, 0, 50)),
                        _b(("guard", 0), ("coil", 8), ("low", 8), ("low", 3), ("lunge", 8), ("press", 6), ("guard", 9)), True),),
    "sickle": (Move("vòng ra sau chân rồi giật về", (K(-24, 130, 0, 0, 0, 54), K(-9, 14, 74, -60, 20, 44), C(0, -10, 50, 40, 0, 54), K(9, -34, -14, -56, -10, 60)), LOW, True, drag=True),
               Move("gặt ngang cổ", (K(-24, 176, -30, -10, 0, 54, 1, .9), C(0, 0, 54, 200, 10, 44, 1, .9), K(9, -90, 10, -30, 0, 54, 1, .9)), FIRM, True, heavy=True)),
    # ── Thương: lan, na, trát ──
    "spear": (Move("khoanh vòng gạt rồi đâm dài", (K(-26, 4, -30, -52, 0, 84), K(-20, 12, -26, -44, 0, 84), K(-15, -4, -26, -58, 0, 84), K(-9, 2, -44, -52, -20, 90), C(0, 3, 76, 184, 10, 14), K(6, 2, -10, -50, 0, 74)), THRUST, True),
              Move("đâm chân rồi đâm mặt", (K(-24, -8, -34, -50, 0, 84), C(-12, -10, 70, 60, 0, 16), K(-6, 2, -36, -48, 0, 84), C(0, 6, 76, 208, 10, 14), K(6, 4, -6, -46, 0, 74)), THRUST, True)),
    "fire_spear": (Move("vẽ vòng lửa lớn rồi đâm", (K(-28, 60, 10, -20, 0, 50), K(-19, -150, -10, -30, 0, 50), K(-10, -350, -36, -50, 0, 84), C(0, -358, 76, 180, 10, 14), K(7, -350, 0, -46, 0, 70)), THRUST, True),),
    "thunder_spear": (Move("bốn mũi liên hoàn như sét", (K(-24, 2, -36, -50, 0, 86), C(-15, 6, 70, 206, 0, 16), K(-12, 0, -16, -48, 0, 66), C(-10, -6, 70, 130, 0, 16), K(-7, 0, -16, -48, 0, 66), C(-5, 4, 72, 194, 0, 16), K(-3, 0, -10, -48, 0, 60), C(0, 0, 78, 176, 14, 12), K(6, 2, 0, -48, 0, 70)), THRUST, True),),
    "dragon_spear": (Move("múa hoa thương, nhún người đâm chúc xuống", (K(-30, 90, 30, -10, 0, -40), K(-21, -90, 34, -20, 0, -40), K(-12, -300, 0, 40, 0, 60), C(0, -380, 74, 186, 14, 14), K(8, -384, 20, -30, 0, 60)), CHOP, True, hop=60),),
    "double_spear": (Move("đâm mũi trước, lật cán đâm mũi sau", (K(-24, 6, -24, -46, 0, 70), C(-12, 2, 66, 182, 0, 18), K(-6, 100, 30, -20, 0, -30), C(0, 184, 40, 170, 0, -40, 1, 0, -1), K(8, 230, 30, -20, 0, -40)), FIRM, True),),
    "halberd": (Move("đâm, móc ngạnh giật về, rồi bổ", (K(-34, 2, -30, -50, 0, 84), C(-23, 2, 72, 186, 10, 16), K(-16, -8, -24, -56, 0, 80), K(-8, 140, -8, 24, 0, 50), C(0, -10, 58, 182, 14, 40), K(8, -30, 50, -56, 0, 50)),
                     _b(("guard", 0), ("lunge", 11), ("coil", 8), ("tall", 7), ("lunge", 8), ("lunge", 6), ("guard", 10)), True, heavy=True),),
    # ── Côn, trượng ──
    "staff": (Move("đánh cả hai đầu gậy", (K(-24, 110, 24, -10, 0, -46), C(-14, 4, 62, 206, 0, -46), K(-10, 90, 40, -20, 0, -46), C(-7, 176, 44, 130, 0, -46, 1, 0, -1), K(-3, 90, 30, -4, 0, -46), C(0, -4, 64, 190, 0, -46), K(7, -30, 56, -46, 0, -46)), FIRM, True, blunt=True),
              Move("ngồi thấp quét chân", (K(-22, 170, -30, -50, 0, 40, 1, .8), C(0, 0, 60, 34, 0, 30, 1, .6), K(8, -80, 20, -60, 0, 40, 1, .8)), LOW, True, blunt=True)),
    "iron_staff": (Move("giơ quá đầu nện xuống", (K(-28, 60, 30, -20, -40, 40), K(-13, 160, -10, 60, 0, 40), C(0, -18, 62, 176, 30, -40), K(9, -30, 56, -62, 20, -40)), CHOP, True, blunt=True, heavy=True, hop=16),),
    "ruyi_staff": (Move("xoay tít rồi gậy dài ra thọc tới", (K(-34, 40, 40, 0, 0, -40), K(-25, 400, 36, 10, 0, -40), K(-16, 720, 30, -20, 0, -40), K(-8, 724, -30, -48, 0, 70, .8), C(0, 722, 60, 184, 0, 20, 1.75), K(5, 722, 56, -20, 0, 20, 1.75), K(13, 724, 0, -46, 0, 60, 1)), THRUST, True, blunt=True, heavy=True),),
    "nunchaku": (Move("múa hình số tám rồi quật", (K(-32, 60, 40, 0), K(-26, -140, 30, -30), K(-20, -300, 20, 20), K(-14, -480, 44, -30), K(-7, -590, 6, 30), C(0, -724, 82, 206), K(5, -800, 50, -40), K(12, -850, 20, -30)), FIRM, blunt=True),),
    "monk_staff": (Move("xúc lưỡi xẻng, lật đầu trăng khoá cổ đẩy", (K(-28, -10, -26, -56, 0, 70), C(-14, -4, 62, 120, 0, 20), K(-7, 96, 24, -14, 0, -40), C(0, 178, 54, 200, 0, -46, 1, 0, -1), K(9, 176, 66, 0, 0, -46)), FIRM, True, blunt=True, heavy=True),),
    "great_axe": (Move("móc chân giật lại rồi bổ củi", (K(-36, 90, 20, -20, 0, 50), C(-23, -16, 50, 44, 0, 44), K(-16, -40, -10, -50, 0, 56), K(-8, 165, -10, 46, 0, 40), C(0, -18, 62, 178, 20, -36), K(10, -36, 54, -66, 10, -36)),
                       _b(("guard", 0), ("low", 12), ("coil", 8), ("tall", 8), ("lunge", 8), ("lunge", 8), ("guard", 10)), True, heavy=True, hop=30),),
    # ── Món lạ ──
    "hook_swords": (Move("một câu móc binh khí kéo xuống, câu kia chém", (K(-24, 100, 10, 20), K(-10, 130, 0, 30), C(0, 0, 80, 194), K(7, -50, 60, -40)), FIRM, off=(K(-24, 60, 40, 0), C(-12, 10, 80, 190), K(-3, -40, 30, -60), K(6, -46, 24, -60)), drag=True),),
    "whip": (Move("quay trên đầu rồi quất", (K(-30, 20, 30, 50, 0, 0, 1, .9), K(-20, -180, 0, 60, 0, 0, 1, .9), K(-11, -340, 20, 60, 0, 0, 1, .9), K(-7, -232, -20, 40), C(0, -358, 86, 194), K(6, -390, 60, -30)), _b(("guard", 0), ("rise", 12), ("rise", 10), ("press", 8), ("press", 4), ("guard", 10))),
             Move("quấn người rồi giật", (K(-24, 200, -20, 10), C(-6, 0, 84, 150), K(-3, 2, 80, -16), C(0, 4, 40, 150), K(8, 24, -30, -30)), _b(("guard", 0), ("press", 18), ("coil", 8), ("guard", 9)), drag=True)),
    "judge_brush": (Move("điểm ba huyệt vai, bụng, cổ", (K(-20, 20, 14, -40), C(-13, 8, 84, 196), K(-10, 0, 40, -40), C(-7, -12, 86, 130), K(-4, 10, 44, -30), C(0, 12, 92, 204), K(6, 10, 60, -20)), FIRM, blunt=True),),
    "umbrella": (Move("bung ô che, gập ô đâm", (K(-28, 40, 20, -30), K(-20, 4, 62, -24), K(-10, 2, 66, -22), K(-6, 0, 10, -36), C(0, 2, 90, 184), K(6, 4, 64, -24)), THRUST, open=(-23, -8)),),
}


def lead(kd) -> float:
    return max((-m.keys[0].dt for m in MOVES[kd] if m), default=17)


def pick(D, kd):
    """Đòn sẽ ra lần này; món có nhiều đòn thì lần lượt thay nhau để không lặp."""
    if not hasattr(D, "_turns"):
        D._turns = {}
    n = D._turns.get(kd, 0)
    D._turns[kd] = n + 1
    return MOVES[kd][n % len(MOVES[kd])]


def _solve(a, kd, c, t, goal, d):
    """Từ điểm cần chạm tính ra chỗ đứng, tay và góc để đúng mũi (hoặc đầu kia) tới đó."""
    arm, k = arms.ARMS[kd], a.k
    L = ((arm.tip - 14 + c.slide) * c.grow if c.end > 0 else arm.back - 10 - c.slide) * k
    neck = a.at(t, False)[NECK]
    tilt, g = 1 - .78 * c.flat, np.radians(c.ang)
    up = np.sin(g) * tilt * L * c.end
    y = float(np.clip((goal[1] - up - neck[1]) / k, -92, 66))
    room = float(np.sqrt(max(0., 98 ** 2 - y * y)))
    x = min(c.x, room)
    s = float(np.clip((goal[1] - neck[1] - y * k) / L * c.end / tilt, -.9, .9))
    turns = round((c.ang - np.degrees(np.arcsin(s)) * (1 if np.cos(g) >= 0 else -1) - (0 if np.cos(g) >= 0 else 180)) / 360) * 360
    ang = turns + (np.degrees(np.arcsin(s)) if np.cos(g) >= 0 else 180 - np.degrees(np.arcsin(s)))
    go = np.cos(np.radians(ang)) * L * c.end + x * k
    return ang, x, y, goal[0] - d * go - (neck[0] - a.x(t))


def run(D, t, a, v, m, kd, result, big):
    """Diễn trọn đòn `m`, đòn cuối chạm đúng lúc `t`."""
    from .director import _spark
    S, d, live = D.S, a.f(t), hasattr(v, "id")
    D._face(a, v, t - 14)
    if live:
        D._face(v, a, t - 11)
    d = a.f(t)
    t0, t1 = t + m.keys[0].dt, t + m.keys[-1].dt
    a.act(t0 - 2, *m.body, bl=5)
    armed = live and D.weapons.get(v.id) in arms.SWING and D._armed(v.id)
    if m.hop:
        a.yk.append((t - 13, t, m.hop * (1.5 if big else 1)))
    if m.turn:
        a.face += [(t + m.turn[0], -d), (t + m.turn[1], d)]
        a.face.sort(key=lambda k: k[0])
    marks = sorted([(k.dt, "R", k) for k in m.keys if isinstance(k, C)] + [(k.dt, "L", k) for k in m.off if isinstance(k, C)], key=lambda x: x[0])
    found, stand, before = {}, None, t0
    for dt, h, c in marks:
        tk, final = t + dt, dt == 0
        front = 24 if final and result != "block" else 66 if armed or final else 44
        goal = np.array([v.x(tk) - d * front, c.high * getattr(v, "k", 1.)])
        ang, x, y, at = _solve(a, kd, c, tk, goal, d)
        found[h, dt] = (ang, x, y)
        if h == "R" or stand is None:
            if stand is None or abs(at - stand) > 14:
                a.move(before, tk - 1, at, "in" if abs(at - a.x(before)) > 60 else "s")
                stand = at
        before = tk
        S.sfx.append((tk - 5, "swoosh", .95 if m.heavy else .55, 0))
        if not live or final and result != "block":
            continue
        if armed:  # mũi chạm đúng vào binh khí đang đỡ
            up = 62 if c.high > 110 else -34
            v.cross.append((tk - 7, tk, tk + 3, goal, up, up + 46, 88 * v.k))
            if not final:
                S.sfx.append((tk, "clang", .5, 0))
                S.shk.append((tk, 5))
                S.post.append(_spark(tk, goal[0], goal[1], (170, 230, 255), 16))
        elif not final:
            v.move(tk - 4, tk + 3, D._held(v, tk, max(D.limit[0], min(D.limit[1], v.x(tk) + d * 26))), "out")
    for h, keys in (("R", m.keys), ("L", m.off)):
        if not keys:
            continue
        rows = []
        for k in keys:
            ang, x, y = found[h, k.dt] if isinstance(k, C) else (k.ang, k.x, k.y)
            rows.append((t + k.dt, ang, x, y, k.slide, k.left, k.grow, k.flat, 1. if isinstance(k, C) else 0.))
        a.paths.append((t0 - 3, t1, h, d, np.array(rows, float), m.two))
    if m.open:
        a.bloom.append((t + m.open[0], t + m.open[1]))
        S.sfx.append((t + m.open[0], "cloth", .9, 0))
    a.hot.append((t0 - 4, t1 + 5))
    if m.heavy:
        S.dust.append((t + 1, v.x(t), 10, 130 if big else 80, 26, 0))
        S.shk.append((t, 22 if big else 12))
        S.sfx.append((t + 1, "rock" if big else "fall", .6, 0))
    if kd == "whip" and live:
        from .tactics import _crack
        S.post.append(_crack(a, v, t))
        S.sfx.append((t, "crack", 1., 0))
