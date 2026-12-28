"""Kho vũ khí: mỗi món một hình cố định, vẽ theo trục chuôi → mũi nên cảnh nào cũng giống hệt nhau.

use: blade = chém như kiếm | pole = vung như gậy | palm = pháp bảo bay trên tay | throw = ném, phóng | bow = giương cung bắn
"""
import re
import unicodedata
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from .draw import U, bgr, circ, line, poly


class Arm(NamedTuple):
    name: str
    group: str
    use: str
    tip: float        # từ bàn tay tới mũi
    back: float = 20  # phần nằm sau bàn tay
    dual: bool = False


GROUPS = {"kiem": "Kiếm", "dao": "Đao", "thuong": "Thương, kích", "con": "Côn, gậy", "amkhi": "Ám khí", "dacbiet": "Vũ khí đặc biệt", "cung": "Cung nỏ",
          "phapbao": "Pháp bảo", "phapsu": "Pháp khí của pháp sư", "khac": "Khác"}
ARMS = {
    "sword": Arm("Trường kiếm", "kiem", "blade", 172),
    "short_sword": Arm("Đoản kiếm", "kiem", "blade", 104),
    "great_sword": Arm("Cự kiếm", "kiem", "blade", 214, 40),
    "soft_sword": Arm("Nhuyễn kiếm", "kiem", "blade", 186),
    "twin_swords": Arm("Song kiếm", "kiem", "blade", 146, 20, True),
    "ancient_sword": Arm("Cổ kiếm", "kiem", "blade", 178, 30),
    "demon_sword": Arm("Ma kiếm", "kiem", "blade", 188, 28),
    "god_sword": Arm("Thần kiếm", "kiem", "blade", 188, 30),
    "jade_sword": Arm("Ngọc kiếm", "kiem", "blade", 172, 26),
    "broken": Arm("Kiếm gãy", "kiem", "blade", 78),
    "great_blade": Arm("Đại đao", "dao", "pole", 176, 150),
    "long_blade": Arm("Trường đao", "dao", "pole", 196, 110),
    "tang_blade": Arm("Đường đao", "dao", "blade", 178, 34),
    "twin_blades": Arm("Song đao", "dao", "blade", 118, 22, True),
    "heavy_blade": Arm("Đại khảm đao", "dao", "blade", 172, 36),
    "sickle": Arm("Liêm đao", "dao", "pole", 158, 120),
    "spear": Arm("Trường thương", "thuong", "pole", 210, 140),
    "fire_spear": Arm("Hỏa thương", "thuong", "pole", 212, 140),
    "thunder_spear": Arm("Lôi thương", "thuong", "pole", 212, 140),
    "dragon_spear": Arm("Long thương", "thuong", "pole", 216, 140),
    "halberd": Arm("Phương thiên họa kích", "thuong", "pole", 212, 140),
    "double_spear": Arm("Song đầu thương", "thuong", "pole", 190, 180),
    "staff": Arm("Trường côn", "con", "pole", 150, 165),
    "iron_staff": Arm("Thiết côn", "con", "pole", 150, 165),
    "ruyi_staff": Arm("Kim cô bổng", "con", "pole", 158, 165),
    "nunchaku": Arm("Song tiết côn", "con", "blade", 128, 14),
    "monk_staff": Arm("Thiền trượng", "con", "pole", 176, 160),
    "knives": Arm("Phi đao", "amkhi", "throw", 50),
    "stars": Arm("Phi tiêu", "amkhi", "throw", 34),
    "needles": Arm("Ngân châm", "amkhi", "throw", 46),
    "rings": Arm("Thiết hoàn", "amkhi", "throw", 40),
    "sleeve_arrows": Arm("Tụ tiễn", "amkhi", "throw", 60),
    "flying_sword": Arm("Phi kiếm", "amkhi", "palm", 110),
    "iron_fan": Arm("Thiết phiến", "dacbiet", "blade", 96, 10),
    "jade_flute": Arm("Ngọc tiêu", "dacbiet", "blade", 122, 40),
    "zither": Arm("Cổ cầm", "dacbiet", "palm", 90),
    "umbrella": Arm("Bảo tán", "dacbiet", "blade", 168, 34),
    "whip": Arm("Nhuyễn tiên", "dacbiet", "blade", 214, 26),
    "hook_swords": Arm("Song câu", "dacbiet", "blade", 146, 24, True),
    "judge_brush": Arm("Phán quan bút", "dacbiet", "blade", 124, 46),
    "gourd": Arm("Hồ lô pháp khí", "dacbiet", "palm", 60),
    "long_bow": Arm("Trường cung", "cung", "bow", 20),
    "short_bow": Arm("Đoản cung", "cung", "bow", 20),
    "god_bow": Arm("Thần cung", "cung", "bow", 20),
    "demon_bow": Arm("Ma cung", "cung", "bow", 20),
    "crossbow": Arm("Liên nỏ", "cung", "bow", 60),
    "dragon_orb": Arm("Long châu", "phapbao", "palm", 40),
    "spirit_orb": Arm("Linh châu", "phapbao", "palm", 40),
    "god_seal": Arm("Thần ấn", "phapbao", "palm", 50),
    "pagoda": Arm("Bảo tháp", "phapbao", "palm", 90),
    "mirror": Arm("Linh kính", "phapbao", "palm", 60),
    "sash": Arm("Hỗn thiên lăng", "phapbao", "palm", 40),
    "soul_bell": Arm("Trấn hồn chuông", "phapbao", "palm", 70),
    "magic_staff": Arm("Pháp trượng", "phapsu", "pole", 112, 150),
    "moon_staff": Arm("Nguyệt trượng", "phapsu", "pole", 116, 150),
    "wand": Arm("Đũa phép", "phapsu", "blade", 84, 14),
    "spell_book": Arm("Sách phép", "phapsu", "palm", 60),
    "great_axe": Arm("Rìu lớn", "dacbiet", "pole", 170, 130),  # món thêm sau để cuối, hình nhỏ trong vukhi.webp xếp theo thứ tự này
}
SWING = tuple(k for k, a in ARMS.items() if a.use in ("blade", "pole"))
# Kiếm một lưỡi cầm một tay thì mới gãy được thành "broken"
BREAKABLE = tuple(k for k, a in ARMS.items() if a.group == "kiem" and not a.dual)
LIMP = ("whip", "nunchaku", "soft_sword")
MAGIC = tuple(k for k, a in ARMS.items() if a.group == "phapsu")
SHOOTS = tuple(k for k, a in ARMS.items() if a.use in ("throw", "bow", "palm"))

STEEL, EDGE = bgr(214, 244, 255), bgr(130, 204, 244)
GOLD, GOLD2, WOOD, WOOD2 = bgr(236, 190, 84), bgr(172, 118, 40), bgr(92, 54, 40), bgr(150, 112, 60)
IRON, IRON2, RED, JADE, JADE2 = bgr(120, 128, 146), bgr(70, 76, 94), bgr(200, 44, 44), bgr(150, 232, 190), bgr(70, 176, 136)
VIOLET, NIGHT, WHITE = bgr(168, 84, 240), bgr(40, 24, 56), bgr(255, 255, 255)


# Món có vỏ: nơi đeo (bên hông hay sau lưng), nửa bề ngang vỏ, màu vỏ, màu kim loại bịt vỏ
SHEATH = {
    "sword": ("hip", 8.5, bgr(112, 48, 52), GOLD),
    "short_sword": ("hip", 9, bgr(74, 66, 112), bgr(200, 206, 220)),
    "great_sword": ("back", 27, bgr(98, 70, 54), IRON),
    "soft_sword": ("hip", 7.5, bgr(104, 78, 136), bgr(210, 214, 226)),
    "twin_swords": ("back", 8, bgr(140, 40, 50), GOLD),
    "ancient_sword": ("hip", 11, bgr(66, 96, 84), bgr(170, 186, 116)),
    "demon_sword": ("hip", 13, bgr(62, 34, 88), bgr(190, 60, 110)),
    "god_sword": ("hip", 11, bgr(236, 232, 240), GOLD),
    "jade_sword": ("hip", 10, bgr(56, 128, 102), bgr(214, 250, 230)),
    "tang_blade": ("hip", 10, bgr(48, 60, 92), GOLD),
    "twin_blades": ("back", 14, bgr(112, 66, 42), bgr(190, 196, 208)),
    "heavy_blade": ("back", 26, bgr(110, 60, 44), IRON),
}
# Món không có vỏ thì lúc thôi đánh cất ở đâu: sling = khoác chéo sau lưng, shaft = cài dọc sau lưng, cross = chuôi ló trên vai, hip = giắt hông, hide = giấu trong người
STOW = {k: "sling" if a.use == "bow" or k == "zither" else "shaft" if a.use == "pole" else "hip" if k == "gourd" else "hide" if a.use in ("throw", "palm") else
        "cross" if k in ("umbrella", "hook_swords") else "hip" for k, a in ARMS.items() if k not in SHEATH and k != "broken"}
KEPT = {*SHEATH, *STOW}


def stowed(im, fx, kind, a, b, z, side, q, edge=None):
    """Món không có vỏ đang cất trên người."""
    if STOW[kind] != "hide":
        draw(im, fx, kind, a, b, z, side, q, 0, True, edge)


class Pen:
    """Vẽ theo toạ độ của vũ khí: u dọc từ tay ra mũi, w ngang (dương là phía lưỡi)."""
    long = 1.  # quét ngang quanh người thì cán ngắn lại theo phối cảnh; gậy như ý thì dài ra
    lag = None  # phần mềm (roi, nhị khúc, kiếm mềm) đang trễ về hướng nào
    top = None  # đang nằm trong vỏ: không vẽ gì quá miệng vỏ

    def __init__(s, im, fx, a, d, z, flip, q, E):
        s.im, s.fx, s.a, s.d, s.z, s.q, s.E = im, fx, np.array(a, float), np.array(d, float), z, q, E
        s.n = np.array([-s.d[1], s.d[0]]) * flip

    def p(s, u, w=0.0):
        if s.top is not None and u > s.top:
            u, w = s.top, max(-6.0, min(6.0, w))
        return s.a + (s.d * u * s.long + s.n * w) * s.z

    def trailing(s, u0, u1, n, gain):
        """Đường cong của phần mềm: càng ra xa tay càng trễ lại phía sau."""
        pts, step = [(u0, 0.)], (u1 - u0) / (n - 1)
        for i in range(1, n):
            g = np.clip(s.lag * gain * (i / n) ** 1.3, -2.6, 2.6)
            pts.append((pts[-1][0] + step * np.cos(g), pts[-1][1] + step * np.sin(g)))
        return pts

    def rod(s, u0, u1, w, col, shine=None):
        line(s.im, s.p(u0), s.p(u1), col, w * s.z)
        if shine:
            line(s.im, s.p(u0, -w * .2), s.p(u1, -w * .2), shine, w * .3 * s.z)

    def shape(s, pts, col):
        poly(s.im, [s.p(*c) for c in pts], col)

    def ball(s, u, w, r, col, thick=-1):
        circ(s.im, s.p(u, w), r * s.z, col, thick if thick < 0 else max(1, thick * s.z))

    def stroke(s, pts, w, col):
        for x, y in zip(pts, pts[1:]):
            line(s.im, s.p(*x), s.p(*y), col, w * s.z)

    def glow(s, pts, w, col, k=1.0):
        if s.top is not None:
            return
        c = tuple(float(x) / 255 * k for x in col)
        for x, y in zip(pts, pts[1:]):
            line(s.fx, s.p(*x) / 2, s.p(*y) / 2, c, w * s.z / 2)

    def grip(s, back=20, col=WOOD, guard=GOLD, span=13, at=11):
        s.rod(-back, at - 1, 8, col)
        s.stroke([(at, -span), (at, span)], 6, guard)

    def straight(s, u0, L, w, c1=STEEL, c2=EDGE, point=22):
        s.shape([(u0, -w), (L - point, -w * .82), (L, 0), (L - point, w * .82), (u0, w)], c1)
        s.shape([(u0, 0), (L - point, 0), (L, 0), (L - point, w * .82), (u0, w)], c2)

    def tassel(s, u, w, col, n=3, size=26):
        for k in range(n):
            sway = 5 * np.sin(s.q / 6 + k)
            top = s.p(u, w)
            line(s.im, top, top + np.array([sway + (k - n / 2) * 4, size]) * s.z, col, 4 * s.z)


def _sword(p, edge=EDGE):
    p.grip()
    p.straight(12, 172, 5.5, STEEL, edge)


def _short(p):
    p.grip(16, bgr(60, 50, 90), bgr(200, 206, 220), 10)
    p.straight(12, 104, 6.5, STEEL, EDGE, 26)


def _great(p):
    p.rod(-40, 12, 11, bgr(60, 40, 44))
    p.ball(-42, 0, 8, IRON)
    p.shape([(8, -30), (20, -24), (20, 24), (8, 30)], IRON2)
    p.shape([(20, -20), (178, -23), (214, 0), (178, 23), (20, 20)], bgr(176, 190, 208))
    p.shape([(20, 0), (178, 0), (214, 0), (178, 23), (20, 20)], bgr(118, 134, 160))
    p.stroke([(28, 0), (160, 0)], 5, bgr(82, 92, 116))


def _soft(p):
    t = np.linspace(0, 1, 14)
    mid = [(12 + 174 * k, 17 * k * np.sin(k * 6.5 - p.q / 4)) for k in t] if p.lag is None else p.trailing(12, 186, 14, .8)
    p.grip(20, bgr(84, 60, 110), bgr(210, 214, 226), 9)
    for (a, b), k in zip(zip(mid, mid[1:]), t):
        line(p.im, p.p(*a), p.p(*b), STEEL, (7.5 - 5 * k) * p.z)
        line(p.im, p.p(a[0], a[1] + 1.6), p.p(b[0], b[1] + 1.6), EDGE, (3.2 - 2 * k) * p.z)


def _twin(p):
    p.grip(18, bgr(120, 30, 40), GOLD, 11)
    p.straight(12, 146, 5)
    p.tassel(-18, 0, RED, 2, 20)


def _ancient(p):
    p.rod(-30, 10, 9, bgr(60, 70, 60), bgr(120, 140, 110))
    p.ball(-32, 0, 7.5, bgr(150, 170, 110))
    p.shape([(8, -20), (18, -12), (18, 12), (8, 20), (12, 0)], bgr(170, 186, 116))
    p.straight(16, 178, 8, bgr(178, 214, 190), bgr(110, 160, 140), 30)
    for u in range(34, 140, 18):  # hoa văn
        p.shape([(u, 0), (u + 6, -4), (u + 12, 0), (u + 6, 4)], bgr(74, 110, 96))
    p.tassel(-32, 0, bgr(60, 140, 110), 3, 24)


def _demon(p):
    p.glow([(10, 0), (188, 0)], 30, VIOLET, .8)
    p.rod(-28, 10, 9, NIGHT)
    p.shape([(6, -30), (22, -9), (22, 9), (6, 30), (14, 0)], bgr(90, 30, 130))
    p.shape([(18, -8), (60, -14), (72, -8), (112, -13), (124, -7), (160, -9), (188, 0), (150, 9), (138, 5), (98, 13), (86, 7), (46, 14), (18, 8)], bgr(50, 24, 72))
    p.stroke([(24, 0), (60, 3), (100, -3), (140, 2), (172, 0)], 3.4, bgr(206, 120, 255))
    p.ball(12, 0, 6, bgr(255, 70, 120))


def _god(p):
    p.glow([(10, 0), (188, 0)], 26, bgr(255, 214, 110), .75)
    p.rod(-30, 10, 9, bgr(240, 240, 250), GOLD)
    p.ball(-32, 0, 7, GOLD)
    p.shape([(6, 0), (2, -26), (20, -10), (20, 10), (2, 26)], GOLD)
    p.straight(18, 188, 8.5, bgr(255, 252, 230), bgr(255, 222, 130), 34)
    p.stroke([(26, 0), (150, 0)], 3, bgr(255, 255, 255))
    p.ball(12, 0, 5.5, bgr(90, 200, 255))


def _jade(p):
    p.glow([(12, 0), (172, 0)], 16, JADE, .45)
    p.rod(-26, 10, 8.5, bgr(240, 246, 240), JADE2)
    p.stroke([(11, -13), (11, 13)], 7, JADE2)
    p.straight(12, 172, 7, bgr(206, 255, 228), JADE, 28)


def _broken(p):
    p.grip()
    p.shape([(12, -5.5), (74, -5), (66, 0), (78, 5), (12, 5.5)], STEEL)
    p.shape([(12, 0), (66, 0), (78, 5), (12, 5.5)], EDGE)


def _shaft(p, back, u1, col, shine, w=8):
    p.rod(-back, u1, w, col, shine)


def _big_blade(p):  # đại đao: cán dài, lưỡi lớn như trăng khuyết
    _shaft(p, 150, 92, bgr(120, 34, 34), bgr(196, 84, 70))
    p.ball(-150, 0, 7, GOLD)
    p.stroke([(90, -14), (90, 14)], 9, GOLD)
    t = np.linspace(0, 1, 10)
    spine = [(92 + 84 * k, -8 - 8 * k * k) for k in t]
    edge = [(92 + 84 * k, 10 + 30 * np.sin(k * 2.5) * (1 - .25 * k)) for k in t]
    p.shape(spine + edge[::-1], bgr(206, 224, 238))
    p.shape([(u, w - 9) for u, w in edge] + edge[::-1], EDGE)
    p.shape([(140, -12), (150, -26), (160, -14)], bgr(206, 224, 238))
    p.tassel(88, 0, RED, 3, 26)


def _long_blade(p):
    _shaft(p, 110, 62, bgr(50, 56, 84), bgr(110, 120, 160))
    p.stroke([(62, -11), (62, 11)], 7, bgr(210, 214, 226))
    p.shape([(62, -6), (150, -11), (196, -20), (168, 7), (110, 13), (62, 9)], STEEL)
    p.shape([(196, -20), (168, 7), (110, 13), (62, 9), (110, 5), (160, -2)], EDGE)


def _tang(p):
    p.rod(-34, 10, 9, bgr(30, 30, 40), bgr(120, 100, 60))
    p.ball(-36, 0, 7, GOLD, 3)
    p.stroke([(11, -9), (11, 9)], 7, GOLD)
    p.shape([(12, -6), (178, -6), (160, 6), (12, 6)], bgr(196, 206, 220))
    p.shape([(12, 1), (166, 1), (160, 6), (12, 6)], bgr(244, 250, 255))


def _twin_blade(p):
    p.grip(22, bgr(50, 40, 40), bgr(200, 206, 220), 12)
    p.shape([(12, -5), (70, -8), (118, -17), (100, 8), (66, 14), (12, 7)], STEEL)
    p.shape([(118, -17), (100, 8), (66, 14), (12, 7), (66, 6)], EDGE)
    p.tassel(-22, 0, bgr(230, 170, 60), 2, 20)


def _heavy_blade(p):
    p.rod(-36, 12, 10, bgr(110, 40, 36))
    p.ball(-42, 0, 9, GOLD, 4)
    p.stroke([(13, -16), (13, 16)], 8, GOLD2)
    p.shape([(16, -10), (150, -16), (172, -26), (166, 16), (146, 30), (60, 26), (16, 12)], bgr(168, 180, 198))
    p.shape([(166, 16), (146, 30), (60, 26), (16, 12), (60, 16), (146, 18)], bgr(236, 244, 252))
    for u in (56, 84, 112, 140):  # khoen đồng dọc sống đao
        p.ball(u, -17, 6, GOLD, 3)


def _great_axe(p):  # rìu trận: cán gỗ bọc sắt, lưỡi lớn hình quạt một bên, gai ngắn bên kia
    _shaft(p, 130, 150, bgr(104, 66, 42), bgr(168, 118, 74), 10)
    p.ball(-132, 0, 8, IRON2)
    for u in (-26, -14, 26, 38):
        p.stroke([(u, -6), (u, 6)], 5, bgr(60, 38, 28))
    p.shape([(146, -6), (178, 0), (146, 6)], bgr(206, 216, 230))
    p.shape([(102, -6), (118, -52), (137, -6)], bgr(176, 188, 206))
    t = np.linspace(-1, 1, 13)
    rim = [(120 + 72 * k, 88 - 26 * k * k) for k in t]
    p.shape([(100, 4), *rim, (140, 4)], bgr(164, 176, 196))
    p.shape([*rim, *((120 + 62 * k, 73 - 23 * k * k) for k in t[::-1])], bgr(238, 246, 254))
    p.stroke([(108, 24), (102, 50)], 3, bgr(112, 124, 146))
    p.stroke([(132, 24), (138, 50)], 3, bgr(112, 124, 146))
    p.shape([(97, -11), (143, -11), (143, 11), (97, 11)], IRON2)
    p.ball(120, 0, 6, GOLD)
    p.tassel(92, 0, RED, 2, 24)


def _sickle(p):
    _shaft(p, 120, 150, bgr(54, 40, 60), bgr(120, 96, 130))
    t = np.linspace(0, 1, 9)
    out = [(158 + 16 * np.sin(k * 3.1), -10 + 118 * k) for k in t]
    ins = [(130 + 26 * np.sin(k * 3.1) - 34 * k, -4 + 108 * k) for k in t]
    p.shape(out + ins[::-1], bgr(190, 200, 222))
    p.stroke(ins, 4, WHITE)
    p.ball(150, 0, 8, bgr(150, 60, 190))


def _head(p, u, c1, c2, w=12, L=48):
    p.shape([(u, -5), (u + L * .34, -w), (u + L, 0), (u + L * .34, w), (u, 5)], c1)
    p.shape([(u, 0), (u + L, 0), (u + L * .34, w), (u, 5)], c2)


def _spear(p):
    _shaft(p, 140, 164, WOOD2, bgr(214, 176, 110))
    p.ball(-140, 0, 6, IRON)
    _head(p, 162, STEEL, EDGE)
    p.tassel(160, 0, RED, 5, 32)


def _fire_spear(p):
    p.glow([(150, 0), (212, 0)], 40, bgr(255, 110, 30), 1.)
    _shaft(p, 140, 164, bgr(110, 26, 20), bgr(230, 90, 40))
    f = 5 * np.sin(p.q / 3)
    p.shape([(150, -20 - f), (172, -13), (190, -24 + f), (198, -9), (222 + f, 0), (198, 9), (190, 24 - f), (172, 13), (150, 20 + f), (160, 0)], bgr(255, 120, 30))
    _head(p, 162, bgr(255, 240, 180), bgr(255, 200, 80), 9, 50)


def _thunder_spear(p):
    p.glow([(120, 0), (212, 0)], 26, bgr(110, 170, 255), 1.)
    _shaft(p, 140, 160, bgr(44, 50, 100), bgr(130, 160, 255))
    p.shape([(158, -6), (178, -17), (176, -5), (196, -10), (212, 0), (190, 6), (192, 14), (172, 8), (158, 7)], bgr(190, 220, 255))
    r = np.random.default_rng(int(p.q / 2))
    p.stroke([(120 + 11 * k, r.uniform(-17, 17)) for k in range(9)], 2.6, bgr(226, 240, 255))


def _dragon_spear(p):
    _shaft(p, 140, 146, bgr(20, 84, 74), bgr(90, 200, 160))
    p.stroke([(-90 + 15 * k, 7 * np.sin(k * 1.6)) for k in range(15)], 3.4, GOLD)  # rồng cuốn quanh cán
    p.shape([(138, -8), (146, -22), (152, -11), (176, -11), (184, -4), (170, 0), (184, 5), (172, 12), (146, 11), (138, 8)], GOLD)  # đầu rồng ngậm mũi thương
    p.shape([(146, -14), (128, -30), (152, -16)], GOLD2)
    p.ball(160, -5, 3, RED)
    _head(p, 170, STEEL, EDGE, 10, 46)


def _halberd(p):
    _shaft(p, 140, 160, bgr(70, 30, 36), bgr(170, 90, 80))
    p.stroke([(140, 0), (140, 26)], 6, GOLD)
    p.stroke([(166, 0), (166, 26)], 6, GOLD)
    t = np.linspace(-1, 1, 9)
    p.shape([(153 + 38 * k, 40 - 14 * k * k) for k in t] + [(153 + 30 * k, 24 + 3 * k * k) for k in t[::-1]], STEEL)  # lưỡi trăng một bên
    p.stroke([(153 + 38 * k, 40 - 14 * k * k) for k in t], 3, EDGE)
    _head(p, 160, STEEL, EDGE, 12, 52)
    p.tassel(136, 0, RED, 4, 30)


def _double_spear(p):
    _shaft(p, 134, 144, bgr(60, 62, 80), bgr(160, 166, 190))
    _head(p, 142, STEEL, EDGE)
    p.shape([(-132, -5), (-148, -12), (-180, 0), (-148, 12), (-132, 5)], STEEL)
    p.shape([(-132, 0), (-180, 0), (-148, 12), (-132, 5)], EDGE)
    for u in (-128, 138):
        p.stroke([(u, -8), (u, 8)], 6, RED)


def _staff(p, back=165):
    p.rod(-back, 150, 9, WOOD2, bgr(206, 166, 98))


def _iron_staff(p):
    p.rod(-165, 150, 11, IRON2, bgr(170, 180, 204))
    for u in (-158, -120, 105, 143):
        p.stroke([(u, -7), (u, 7)], 7, bgr(180, 188, 208))


def _ruyi(p):
    p.glow([(120, 0), (158, 0)], 16, bgr(255, 200, 80), .7)
    p.glow([(-165, 0), (-126, 0)], 16, bgr(255, 200, 80), .7)
    p.rod(-130, 124, 11, bgr(150, 30, 34), bgr(236, 90, 70))
    for a, b in ((-165, -126), (120, 158)):
        p.rod(a, b, 14, GOLD, bgr(255, 240, 180))
        p.stroke([(a + 8, -7), (a + 8, 7)], 3, GOLD2)
        p.stroke([(b - 8, -7), (b - 8, 7)], 3, GOLD2)


def _nunchaku(p):
    p.rod(-14, 52, 10, bgr(60, 34, 30), bgr(150, 90, 60))
    g = np.array([np.cos(p.lag or 0), np.sin(p.lag or 0)])  # khúc ngoài văng theo sau khúc trong tay
    n, w = np.array([-g[1], g[0]]), 0 if p.lag is not None else 10 * np.sin(p.q / 3)
    at = lambda u, y=0: tuple(np.array([54., 0]) + g * (u - 54) + n * (y + w * (u - 54) / 40))
    p.stroke([(54, 0), at(60), at(68)], 3, bgr(200, 206, 220))
    p.shape([at(68, -5), at(128, -5), at(128, 5), at(68, 5)], bgr(60, 34, 30))
    p.stroke([(50, -6), (50, 6)], 5, GOLD)
    p.stroke([at(72, -6), at(72, 6)], 5, GOLD)


def _monk(p):
    p.rod(-160, 130, 9, GOLD2, GOLD)
    a = np.linspace(-2.6, 2.6, 13)
    p.stroke([(154 - 22 * np.cos(k), 22 * np.sin(k)) for k in a], 6, GOLD)
    p.ball(154, 0, 5, RED)
    for k in (-1, 1):
        s = 3 * np.sin(p.q / 4 + k)
        p.ball(150 + s, 28 * k, 8, bgr(255, 226, 140), 3)
        p.ball(136 + s, 24 * k, 7, bgr(255, 226, 140), 3)
    p.shape([(-160, -4), (-176, -12), (-182, 0), (-176, 12), (-160, 4)], STEEL)


def _knives(p):
    missile(p, "knives", 32)  # ám khí chỉ kẹp một món, phóng đi rồi mới rút món khác


def _stars(p):
    missile(p, "stars", 14)


def _needles(p):
    missile(p, "needles", 34)


def _rings(p):
    for k in (0, 1):
        p.ball(12 + 8 * k, 14 * k, 19, bgr(80, 86, 106), 8)
        p.ball(12 + 8 * k, 14 * k, 20, bgr(196, 204, 224), 2)


def _sleeve(p):
    p.shape([(-34, -9), (10, -9), (14, 0), (10, 9), (-34, 9)], bgr(84, 56, 44))
    p.stroke([(-26, -9), (-26, 9)], 4, GOLD)
    p.stroke([(0, -9), (0, 9)], 4, GOLD)
    missile(p, "sleeve_arrows", 22)


def _flying(p):  # lơ lửng, mũi chếch lên
    b = 5 * np.sin(p.q / 9)
    f = Pen(p.im, p.fx, p.p(34 + b), U(p.d + p.n * .5), p.z * .8, 1, p.q, p.E)
    f.glow([(0, 0), (150, 0)], 22, bgr(120, 220, 255), .8)
    f.grip(16, bgr(230, 236, 250), bgr(120, 200, 255), 11)
    f.straight(12, 150, 6, WHITE, bgr(150, 226, 255))


def _fan(p):
    on = np.linspace(-1.0, 1.0, 10)
    at = lambda r, t: (r * np.cos(t), r * np.sin(t))
    p.shape([at(92, t) for t in on] + [at(34, t) for t in on[::-1]], bgr(60, 34, 50))
    p.shape([at(86, t) for t in on] + [at(60, t) for t in on[::-1]], bgr(206, 60, 60))
    for t in on:
        p.stroke([at(0, t), at(96, t)], 3.4, bgr(206, 212, 228))
    p.ball(0, 0, 6, GOLD)


def _flute(p):
    p.glow([(-30, 0), (122, 0)], 14, JADE, .4)
    p.rod(-40, 122, 10, JADE2, bgr(214, 255, 234))
    for u in (24, 42, 60, 78, 100):
        p.ball(u, 0, 2.8, bgr(24, 80, 62))
    p.stroke([(-32, -6), (-32, 6)], 4, GOLD)
    p.stroke([(114, -6), (114, 6)], 4, GOLD)
    p.tassel(-40, 0, RED, 3, 26)


def _zither(p):  # đàn nằm ngang, lơ lửng trước người
    c = p.p(36 + 4 * np.sin(p.q / 10))
    f = Pen(p.im, p.fx, c, (1, 0), p.z, 1, p.q, p.E)
    f.glow([(-80, -10), (80, -10)], 14, bgr(150, 220, 255), .5)
    f.shape([(-98, -9), (92, -12), (100, 0), (92, 9), (-98, 10), (-104, 0)], bgr(74, 38, 30))
    f.shape([(-98, -9), (92, -12), (96, -5), (-100, -2)], bgr(140, 78, 50))
    for k in range(5):
        f.stroke([(-90, -8 + 1.6 * k), (88, -10 + 1.8 * k)], 1.2, bgr(255, 240, 210))
    f.ball(-72, 4, 3, GOLD)
    f.ball(70, 4, 3, GOLD)


def _umbrella(p, open_=False):
    p.rod(-34, 160, 6, bgr(110, 66, 44), bgr(200, 150, 96))
    if not open_:
        p.shape([(34, -4), (60, -12), (150, -5), (168, 0), (150, 5), (60, 12), (34, 4)], RED)
        p.stroke([(60, 0), (160, 0)], 2.4, bgr(120, 20, 28))
        return
    t = np.linspace(-1, 1, 17)
    dome = lambda k: (168 - 50 * abs(k) ** 1.8, 94 * k)
    rim = lambda k: (118 + 9 * abs(np.sin(k * 4 * np.pi / 2)), 94 * k)
    p.shape([dome(k) for k in t] + [rim(k) for k in t[::-1]], RED)
    p.shape([dome(k) for k in t[10:]] + [rim(k) for k in t[:9:-1]], bgr(160, 26, 36))
    for k in (-1, -.5, 0, .5, 1):
        p.stroke([(168, 0), dome(k * .55), rim(k)], 2.6, GOLD)
    p.ball(164, 0, 5, GOLD)


def _whip(p, calm=False):
    p.rod(-26, 14, 10, bgr(80, 40, 34), bgr(180, 110, 70))
    if calm:  # cuộn lại trong tay
        for r in (20, 26, 32):
            p.ball(16, 14, r, bgr(120, 60, 40), 5)
        return
    t = np.linspace(0, 1, 20)
    pts = [(14 + 200 * k, 26 * k * np.sin(k * 8 - p.q / 2.2)) for k in t] if p.lag is None else p.trailing(14, 214, 20, 1.6)
    for (a, b), k in zip(zip(pts, pts[1:]), t):
        line(p.im, p.p(*a), p.p(*b), bgr(120, 60, 40), (8 - 5 * k) * p.z)
    for a in pts[1:-2:2]:
        p.ball(*a, 2.4, GOLD)


def _hook(p):
    p.rod(-24, 118, 7, bgr(190, 200, 220), WHITE)
    a = np.linspace(-.4, 3.5, 11)
    p.stroke([(122 + 22 * np.sin(k), 20 - 20 * np.cos(k)) for k in a], 6.5, bgr(214, 226, 240))
    t = np.linspace(-1, 1, 7)
    p.stroke([(4 + 22 * k, 30 - 9 * k * k) for k in t], 7, bgr(214, 226, 240))  # lưỡi trăng che tay
    p.stroke([(-8, 0), (-8, 24)], 4, GOLD)
    p.stroke([(18, 0), (18, 24)], 4, GOLD)
    p.shape([(-24, -4), (-44, 0), (-24, 4)], STEEL)


def _brush(p):
    p.rod(-46, 86, 10, bgr(40, 42, 54), bgr(150, 156, 178))
    for u in (-40, 20, 78):
        p.stroke([(u, -6), (u, 6)], 5, GOLD)
    p.shape([(86, -8), (102, -10), (124, 0), (102, 10), (86, 8)], bgr(236, 236, 240))
    p.shape([(104, -8), (124, 0), (104, 8)], bgr(24, 20, 30))


def _gourd(p):
    f = _float(p, 26)
    f.glow([(0, -30), (0, -20)], 34, bgr(255, 210, 120), .5)
    f.ball(0, 0, 27, bgr(206, 124, 50))
    f.ball(0, -34, 17, bgr(206, 124, 50))
    f.ball(-8, -7, 9, bgr(244, 184, 100))
    f.shape([(-5, -48), (5, -48), (4, -62), (-4, -62)], bgr(110, 60, 34))
    f.stroke([(-15, -20), (15, -20)], 5, RED)
    line(f.im, f.p(14, -20), f.p(24, 4 + 3 * np.sin(p.q / 6)), RED, 4 * f.z)


def _string(p, ends, string, glow=None):
    """Dây cung: thẳng khi nghỉ, kéo về tay và gài sẵn mũi tên khi giương."""
    nock = p.nock if getattr(p, "nock", None) is not None else None
    if nock is None:
        line(p.im, ends[0], ends[1], string, 2 * p.z)
        return
    for e in ends:
        line(p.im, e, nock, string, 2 * p.z)
    d = U(p.p(14) - nock)
    f = Pen(p.im, p.fx, nock, d, p.z, 1, p.q, p.E)
    f.nock = None
    missile(f, "god_bow" if glow is not None else "long_bow", np.linalg.norm(p.p(14) - nock) / p.z + 20, glow)


def _bow(p, R, c1, c2, w, string, glow=None):
    a = np.linspace(-1, 1, 15)
    limb = [(14 - R * .36 * k * k + (R * .10 if abs(k) > .9 else 0), R * k) for k in a]
    if glow is not None:
        p.glow(limb, 26, glow, .8)
    p.stroke(limb, w, c1)
    p.stroke(limb, w * .35, c2)
    p.stroke(limb[6:9], w + 3, WOOD)
    _string(p, [p.p(*limb[0]), p.p(*limb[-1])], string, glow)


def _crossbow(p):
    p.shape([(-40, -6), (54, -7), (60, 0), (54, 7), (-6, 8), (-14, 26), (-26, 26), (-24, 8), (-40, 8)], bgr(96, 60, 42))
    p.shape([(-22, -26), (24, -26), (24, -7), (-22, -7)], bgr(134, 86, 54))  # hộp tên
    p.stroke([(-22, -17), (24, -17)], 3, GOLD)
    p.stroke([(40, -9), (58, 0), (40, 9)], 6, IRON)
    a = np.linspace(-1, 1, 9)
    p.stroke([(56 - 24 * k * k, 44 * k * .55) for k in a], 6, bgr(180, 188, 208))
    p.stroke([(32, -24), (8, 0), (32, 24)], 1.8, WHITE)
    p.rod(20, 74, 3.4, bgr(230, 232, 240))


def _float(p, up):
    """Bút vẽ thẳng đứng cho món đồ lơ lửng trên tay; trục w đi xuống."""
    f = Pen(p.im, p.fx, p.a + np.array([0, -(up + 4 * np.sin(p.q / 10))]) * p.z, (1, 0), p.z, 1, p.q, p.E)
    return f


def _orb(p, c1, c2, r):
    f = _float(p, 40)
    f.glow([(-1, 0), (1, 0)], r * 3.4, c1, .9)
    f.ball(0, 0, r, c1)
    f.ball(0, 0, r * .72, c2)
    f.ball(-r * .34, -r * .36, r * .24, WHITE)
    return f


def _dragon_orb(p):
    f = _orb(p, bgr(255, 170, 50), bgr(255, 220, 120), 22)
    t = np.linspace(0, 5.2, 16)
    body = [((31 + 3 * np.sin(k * 3)) * np.cos(k + p.q / 18), (31 + 3 * np.sin(k * 3)) * .62 * np.sin(k + p.q / 18)) for k in t]
    f.stroke(body, 5, bgr(210, 60, 40))
    f.ball(*body[-1], 6, bgr(240, 90, 50))


def _spirit_orb(p):
    f = _orb(p, bgr(80, 190, 255), bgr(180, 236, 255), 19)
    for k, c in enumerate(((255, 110, 50), (120, 230, 120), (190, 140, 255))):
        a = p.q / 12 + k * 2.09
        f.ball(33 * np.cos(a), 13 * np.sin(a), 5, bgr(*c))


def _seal(p):
    f = _float(p, 34)
    f.glow([(-10, 0), (10, 0)], 46, bgr(255, 210, 110), .7)
    f.shape([(-26, -8), (26, -8), (26, 24), (-26, 24)], GOLD2)
    f.shape([(-26, -8), (26, -8), (22, -16), (-22, -16)], bgr(255, 230, 150))
    f.shape([(-22, 24), (22, 24), (22, 30), (-22, 30)], RED)
    f.stroke([(-14, -16), (-10, -34), (4, -38), (14, -28), (8, -16)], 7, GOLD)  # tay cầm hình kỳ lân
    f.ball(6, -34, 6, GOLD)
    for y in (0, 8, 16):
        f.stroke([(-14, y), (14, y)], 2.4, bgr(110, 66, 20))


def _pagoda(p):
    f = _float(p, 26)
    f.glow([(0, 0), (0, -80)], 40, bgr(255, 214, 120), .6)
    for k in range(4):
        w, y = 30 - 5.5 * k, -20 * k
        f.shape([(-w * .72, y), (w * .72, y), (w * .66, y - 14), (-w * .66, y - 14)], bgr(200, 70, 50))
        f.shape([(-w - 5, y - 11), (0, y - 21), (w + 5, y - 11), (w * .7, y - 15), (-w * .7, y - 15)], GOLD)
        f.shape([(-4, y - 1), (4, y - 1), (4, y - 10), (-4, y - 10)], bgr(255, 240, 180))
    f.stroke([(0, -78), (0, -96)], 4, GOLD)
    f.ball(0, -98, 5, bgr(255, 240, 170))


def _mirror(p):
    f = _float(p, 46)
    f.glow([(-2, 0), (2, 0)], 80, bgr(150, 230, 255), .6)
    f.ball(0, 0, 31, GOLD2)
    f.ball(0, 0, 26, bgr(170, 226, 245))
    f.shape([(-16, 6), (6, -20), (13, -16), (-10, 13)], WHITE)
    for k in range(8):
        a = k * np.pi / 4
        f.ball(29 * np.cos(a), 29 * np.sin(a), 3.4, GOLD)
    f.stroke([(0, 30), (0, 46)], 7, GOLD2)


def _sash(p):
    t = np.linspace(0, 1, 22)
    for s in (0, 1):  # hai dải lụa bay lượn quanh người
        q = [(-150 * k - 10, -30 + 34 * s + (20 + 34 * k) * np.sin(k * 6 - p.q / 7 + s * 2)) for k in t]
        f = Pen(p.im, p.fx, p.a, (p.side, 0), p.z, 1, p.q, p.E)
        f.glow(q, 14, bgr(255, 70, 60), .35)
        for (a, b), k in zip(zip(q, q[1:]), t):
            line(f.im, f.p(*a), f.p(*b), bgr(224, 44, 50), (15 - 6 * k) * f.z)
            line(f.im, f.p(a[0], a[1] - 3), f.p(b[0], b[1] - 3), bgr(255, 130, 110), 3 * f.z)


def _bell(p):
    f = _float(p, 40)
    f.glow([(0, -10), (0, 14)], 46, bgr(130, 255, 200), .5)
    f.stroke([(-7, -36), (0, -44), (7, -36)], 5, GOLD2)
    f.shape([(-14, -34), (14, -34), (22, -8), (27, 22), (-27, 22), (-22, -8)], bgr(124, 104, 50))
    f.shape([(-14, -34), (-2, -34), (-6, 22), (-27, 22), (-22, -8)], bgr(186, 160, 84))
    f.stroke([(-23, -6), (23, -6)], 3, bgr(70, 56, 26))
    f.stroke([(-29, 23), (29, 23)], 6, GOLD)
    f.ball(6 * np.sin(p.q / 5), 31, 6, GOLD2)

def _crystal(p, u, r):
    """Tinh thể phép đổi màu theo hệ của người cầm; đang niệm chú thì rực lên."""
    c = p.edge or VIOLET
    lite = tuple(int(x + (255 - x) * .6) for x in c)
    beat = .5 + .5 * np.sin(p.q / 9)
    p.glow([(u - 1, 0), (u + 1, 0)], r * (4.4 if p.calm else 7.5), c, .55 + .25 * beat if p.calm else 1.)
    p.shape([(u - r, 0), (u - r * .1, -r * .74), (u + r * 1.25, 0), (u - r * .1, r * .74)], c)
    p.shape([(u - r, 0), (u - r * .1, -r * .74), (u + r * 1.25, 0), (u, 0)], lite)
    p.ball(u + r * .1, -r * .22, r * .2, WHITE)
    for k in range(3 if p.calm else 6):  # đốm phép bay quanh
        a = p.q / 13 + k * 6.283 / (3 if p.calm else 6)
        p.ball(u + 1.75 * r * np.cos(a), 1.75 * r * np.sin(a), 2.1 + beat, lite)


def _magic_staff(p):
    dark = bgr(66, 40, 34)
    p.rod(-p.back, 84, 9.5, dark, bgr(150, 100, 66))  # cán gỗ thẳng
    for s in (-1, 1):  # hai nhánh rễ ôm lấy viên tinh thể
        p.stroke([(80, 0), (90, 15 * s), (108, 21 * s), (126, 14 * s), (133, 6 * s)], 6, dark)
    p.stroke([(76, -7), (76, 7)], 6, GOLD)
    p.stroke([(8, -6), (8, 6)], 4, GOLD)
    _crystal(p, 108, 13)


def _moon_staff(p):
    p.rod(-p.back, 84, 7.5, bgr(70, 78, 120), bgr(168, 180, 226))
    p.stroke([(82, -8), (82, 8)], 6, GOLD)
    a = np.linspace(.75, 5.53, 15)
    out = [(114 - 31 * np.cos(k), 31 * np.sin(k)) for k in a]
    inn = [(122 - 24 * np.cos(k), 24 * np.sin(k)) for k in a[::-1]]
    p.shape([(230 - u, w) for u, w in out] + [(230 - u, w) for u, w in inn], bgr(255, 232, 160))
    _crystal(p, 118, 10)


def _wand(p):
    p.rod(-16, 16, 8, bgr(60, 34, 40), bgr(150, 96, 84))
    p.ball(-17, 0, 5, GOLD)
    p.stroke([(16, -5), (16, 5)], 5, GOLD)
    p.shape([(16, -4), (74, -1.6), (74, 1.6), (16, 4)], bgr(116, 72, 48))
    _crystal(p, 82, 7)


def _spell_book(p):
    f = _float(p, 30)
    c = p.edge or VIOLET
    f.glow([(-14, 0), (14, 0)], 60, c, .8)
    f.shape([(-42, -20), (0, -10), (42, -20), (42, 18), (0, 28), (-42, 18)], bgr(96, 34, 50))
    flip = np.sin(p.q / 10)
    for s in (-1, 1):
        f.shape([(0, -14), (38 * s, -24), (38 * s, 12), (0, 22)], bgr(250, 240, 214))
        for y in (-12, -4, 4):
            f.stroke([(8 * s, y - 2), (31 * s, y - 8)], 2.2, c)
    f.shape([(0, -14), (24 * flip, -34), (24 * flip, 2), (0, 22)], bgr(255, 250, 232))  # trang đang lật
    for k in range(3):
        u = (p.q / 40 + k / 3) % 1
        f.ball((k - 1) * 20 + 5 * np.sin(p.q / 8 + k), -26 - 34 * u, 3 * (1 - u) + 1, c)


DRAW = {
    "short_sword": _short, "great_sword": _great, "soft_sword": _soft, "twin_swords": _twin, "ancient_sword": _ancient, "demon_sword": _demon,
    "god_sword": _god, "jade_sword": _jade, "broken": _broken, "great_blade": _big_blade, "long_blade": _long_blade, "tang_blade": _tang,
    "twin_blades": _twin_blade, "heavy_blade": _heavy_blade, "sickle": _sickle, "spear": _spear, "fire_spear": _fire_spear, "thunder_spear": _thunder_spear,
    "dragon_spear": _dragon_spear, "halberd": _halberd, "double_spear": _double_spear, "iron_staff": _iron_staff, "ruyi_staff": _ruyi,
    "nunchaku": _nunchaku, "monk_staff": _monk, "knives": _knives, "stars": _stars, "needles": _needles, "rings": _rings, "sleeve_arrows": _sleeve,
    "flying_sword": _flying, "iron_fan": _fan, "jade_flute": _flute, "zither": _zither, "hook_swords": _hook, "judge_brush": _brush, "gourd": _gourd,
    "long_bow": lambda p: _bow(p, 104, bgr(122, 70, 42), bgr(206, 140, 84), 8, WHITE),
    "short_bow": lambda p: _bow(p, 68, bgr(70, 60, 56), bgr(180, 150, 110), 8, WHITE),
    "god_bow": lambda p: _bow(p, 108, GOLD, bgr(255, 250, 214), 9, bgr(255, 240, 170), bgr(255, 210, 100)),
    "demon_bow": lambda p: _bow(p, 106, bgr(56, 26, 80), bgr(196, 110, 255), 9, bgr(220, 150, 255), VIOLET),
    "crossbow": _crossbow, "dragon_orb": _dragon_orb, "spirit_orb": _spirit_orb, "god_seal": _seal, "pagoda": _pagoda, "mirror": _mirror,
    "sash": _sash, "soul_bell": _bell, "magic_staff": _magic_staff, "moon_staff": _moon_staff, "wand": _wand, "spell_book": _spell_book, "great_axe": _great_axe,
}


def draw(im, fx, kind, a, b, z, side, q, E=0.0, calm=False, edge=None, back=None, nock=None, top=None, long=1., lag=None):
    """a = bàn tay, b = mũi (điểm trên màn hình); side = 1 khi người cầm quay sang phải."""
    p = Pen(im, fx, a, U(np.array(b, float) - np.array(a, float)), z, side, q, E)
    p.calm, p.edge, p.back = calm, edge, back or 150
    p.top, p.long = top, long
    if lag is not None:
        p.lag = float(np.clip(np.arctan2(lag @ p.n, lag @ p.d), -1.9, 1.9))
    p.side, p.nock = side, None if nock is None else np.array(nock, float)
    if kind == "sword":
        _sword(p, edge or EDGE)
    elif kind == "staff":
        _staff(p, back or 165)
    elif kind == "umbrella":
        _umbrella(p, calm)
    elif kind == "whip":
        _whip(p, calm)
    else:
        DRAW[kind](p)


def scabbard(im, fx, kind, a, b, z, side, q, inside, mono=None):
    """Vỏ của một món; inside = lưỡi đang nằm trong vỏ nên thấy chuôi ló ra."""
    _, w, col, metal = SHEATH[kind]
    L = ARMS[kind].tip + 8
    if inside and mono is None:
        draw(im, fx, kind, a, b, z, side, q, top=14)
    p = Pen(im, fx, a, U(np.array(b, float) - np.array(a, float)), z, side, q, 0)
    tone = lambda c: mono or c
    dark = tuple(x * .62 for x in col)
    if mono is None:  # viền sẫm để tách khỏi áo và khỏi nền
        p.shape([(12, -w - 2.5), (L - 6, -w * .86 - 2.5), (L + 3, 0), (L - 6, w * .86 + 2.5), (12, w + 2.5)], tuple(x * .3 for x in col))
    p.shape([(13, -w), (L - 7, -w * .84), (L, 0), (L - 7, w * .84), (13, w)], tone(col))
    if mono is not None:
        return
    p.shape([(13, w * .25), (L - 7, w * .2), (L - 7, w * .84), (13, w)], dark)
    for u0, u1 in ((12, 22), (42, 48), (L * .62, L * .62 + 6)):
        p.shape([(u0, -w - 1), (u1, -w - 1), (u1, w + 1), (u0, w + 1)], metal)
    p.shape([(L - 24, -w * .9), (L - 7, -w * .84), (L + 1, 0), (L - 7, w * .84), (L - 24, w * .9)], metal)
    p.tassel(45, w, RED, 2, 24)


# ── Thứ bay ra khi bắn, ném ─────────────────────────────────────────────────
ORB = {"dragon_orb": (255, 170, 50), "spirit_orb": (90, 200, 255), "god_seal": (255, 214, 110), "pagoda": (255, 200, 110), "mirror": (170, 236, 255),
       "sash": (255, 80, 70), "soul_bell": (130, 255, 200), "gourd": (255, 180, 80), "zither": (150, 220, 255), "spell_book": (190, 120, 255)}


def missile(p, kind, u=0.0, glow=None):
    """Mũi nhọn nằm ở vị trí u trên trục của p."""
    if kind == "knives":
        p.shape([(u - 40, -5), (u - 14, -7), (u + 18, 0), (u - 14, 7), (u - 40, 5)], STEEL)
        p.shape([(u - 40, 0), (u + 18, 0), (u - 14, 7), (u - 40, 5)], EDGE)
        p.rod(u - 60, u - 40, 6, bgr(130, 34, 40))
    elif kind == "stars":
        t = p.q * .9
        pts = [((26 if k % 2 == 0 else 8) * np.cos(t + k * np.pi / 4), (26 if k % 2 == 0 else 8) * np.sin(t + k * np.pi / 4)) for k in range(8)]
        p.shape([(u + x, y) for x, y in pts], bgr(170, 182, 206))
        p.ball(u, 0, 5, bgr(40, 44, 60))
    elif kind == "needles":
        p.rod(u - 46, u + 10, 2.6, bgr(236, 242, 255))
        p.ball(u - 46, 0, 2.6, GOLD)
    elif kind == "rings":
        p.ball(u, 0, 19, bgr(80, 86, 106), 8)
        p.ball(u, 0, 20, bgr(196, 204, 224), 2)
    elif kind == "flying_sword":
        p.glow([(u - 120, 0), (u, 0)], 26, bgr(120, 220, 255), .9)
        f = Pen(p.im, p.fx, p.p(u - 110), p.d, p.z * .8, 1, p.q, p.E)
        f.grip(16, bgr(230, 236, 250), bgr(120, 200, 255), 11)
        f.straight(12, 150, 6, WHITE, bgr(150, 226, 255))
    elif kind in ORB:
        c = bgr(*ORB[kind])
        p.glow([(u - 50, 0), (u, 0)], 40, c, 1.)
        for k in range(4):
            p.ball(u - 17 * k, 0, 17 - 4 * k, c)
        p.ball(u, 0, 9, WHITE)
    else:  # tên
        c = glow or (bgr(255, 214, 110) if kind == "god_bow" else VIOLET if kind == "demon_bow" else None)
        if c:
            p.glow([(u - 96, 0), (u, 0)], 18, c, 1.)
        L = 58 if kind in ("sleeve_arrows", "crossbow") else 92
        p.rod(u - L, u - 6, 3.6, c or bgr(150, 106, 66))
        p.shape([(u - 16, -6), (u + 6, 0), (u - 16, 6), (u - 11, 0)], bgr(236, 244, 255))
        for s in (-1, 1):
            p.shape([(u - L, 0), (u - L - 10, 8 * s), (u - L + 8, 8 * s), (u - L + 18, 0)], c or RED)


# ── Nhận tên vũ khí trong kịch bản, hồ sơ ───────────────────────────────────
MORE = {"sword": "kiếm", "staff": "gậy|côn|trượng", "ruyi_staff": "gậy như ý|như ý kim cô bổng", "spear": "thương|giáo", "tang_blade": "đao", "halberd": "kích|họa kích|phương thiên hoạ kích",
        "long_bow": "cung", "crossbow": "nỏ", "whip": "roi", "iron_fan": "quạt|quạt sắt", "jade_flute": "sáo|tiêu|sáo ngọc", "zither": "đàn|đàn cổ|cổ tranh", "umbrella": "ô|dù|tán",
        "sickle": "lưỡi hái|liềm", "judge_brush": "bút", "gourd": "hồ lô|bầu hồ lô", "sash": "dải lụa|lăng|hỗn thiên lăng", "soul_bell": "chuông", "mirror": "gương|gương thần", "pagoda": "tháp",
        "god_seal": "ấn", "knives": "dao|phi dao", "stars": "tiêu sao", "needles": "kim|kim châm", "fire_spear": "hoả thương", "twin_swords": "hai thanh kiếm", "twin_blades": "hai thanh đao",
        "nunchaku": "côn nhị khúc", "magic_staff": "gậy phép|gậy phép thuật|trượng phép|quyền trượng|gậy pháp sư", "wand": "đũa thần|đũa phép thuật",
        "spell_book": "sách phép thuật|sách ma pháp|ma thư|quyển sách phép", "moon_staff": "trượng mặt trăng|gậy mặt trăng", "great_axe": "rìu|búa rìu|rìu chiến|rìu khổng lồ|đại phủ|cự phủ|chiến phủ"}


def _words(text) -> str:
    return " " + " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", str(text or "").lower()))) + " "


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.replace("đ", "d")) if not unicodedata.combining(c))


# Món người dùng tự thêm: mã "own-<món gốc>-<8 số>" nói luôn cách đánh theo món nào, nên có mất hình thì phim vẫn dựng được.
OWN: dict[str, str] = {}   # mã -> tên, do arsenal.py nạp
HIDDEN: set[str] = set()   # món đã xóa khỏi kho: không chọn, không gợi ý nữa, phim đang dùng thì vẫn dùng


def base(kind):
    """Món gốc quyết định cách cầm, cách đánh, cách tung chiêu."""
    m = re.fullmatch(r"own-([a-z_]+)-[0-9a-f]{8}", str(kind or ""))
    return m[1] if m and m[1] in ARMS else kind


def name(kind) -> str:
    return OWN.get(kind) or (ARMS[base(kind)].name if base(kind) in ARMS else {"none": "Tay không", "guns": "Hai súng"}.get(kind, kind))


@lru_cache(maxsize=1)
def _names() -> list[tuple[str, str]]:
    out = [(_words(n), k) for k, n in OWN.items() if k not in HIDDEN] + [(_words(n), k) for k, a in ARMS.items() for n in (a.name, *MORE.get(k, "").split("|")) if n]
    return sorted(out, key=lambda x: -len(x[0]))  # tên dài xét trước: "ma kiếm" không bị nhận thành "kiếm"


def find(text) -> str | None:
    """Id của vũ khí được nhắc tới (nhận cả id lẫn tên, tên không dấu thì phải đủ hai tiếng). Không thấy thì None."""
    key = str(text or "").strip().lower()
    if base(key) in ARMS or key in ("none", "guns"):
        return key
    v = _words(text)
    hit = None
    if v == _plain(v):  # gõ không dấu
        hit = next((k for n, k in _names() if (" " in n.strip() or n.strip() in ("kiếm", "gậy")) and _plain(n) in v), None)
    hit = hit or next((k for n, k in _names() if n in v), None)
    return hit or ("guns" if " súng " in v or " sung " in v else "none" if " tay không " in v or " tay khong " in v else None)


def listing() -> str:
    """Bảng vũ khí cho biên kịch AI."""
    own = ", ".join(f"{k} = {n} (đánh như {ARMS[base(k)].name})" for k, n in OWN.items() if k not in HIDDEN)
    rows = [(g, ", ".join(f"{k} = {a.name}" for k, a in ARMS.items() if a.group == i and k not in HIDDEN)) for i, g in GROUPS.items() if i != "khac"]
    return "\n".join(f"  {g}: {r}" for g, r in [("Vũ khí riêng của phim, ưu tiên khi hợp", own), *rows] if r)
