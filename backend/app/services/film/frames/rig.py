"""Dáng đánh nhau dựng từ hình nhân vật của người dùng: bộ xương gập tay chân, cầm đúng vũ khí của người đó. Không cần máy vẽ."""
import math
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from ..engine import arms, gear, weapon_art
from ..engine.motion import HIP, NECK, RH, _key, fit, shape
from ..engine.puppet import build, draw_fist, draw_puppet
from ..engine.stage import draw_cape

# hông; thân, đầu nghiêng; tay L (xa), tay R (gần, cầm vũ khí); chân L, chân R; hướng vũ khí (độ, 0 là chĩa tới trước, 90 là dựng đứng); nét mặt
POSES = {
    "guard": (((-4, 148), 6, 0, (58, -26), (44, -44), (56, 13, 0), (-54, 5, 0)), 48, "angry"),
    "windup": (((-24, 138), -9, 4, (40, 14), (-14, 62), (52, 15, 6), (-72, 5, 0)), 118, "angry"),
    "strike": (((30, 114), 25, 2, (-52, -20), (90, -14), (100, 12, 0), (-92, 10, -20)), -4, "angry_talk"),
    "block": (((-20, 136), -8, 6, (50, -14), (52, -20), (46, 13, 0), (-72, 5, 0)), 84, "angry"),
    "hurt": (((-14, 140), -32, -20, (62, 26), (46, -46), (52, 30, 26), (-16, 10, 8)), 20, "scared"),
    "shock": (((-16, 158), -12, -10, (46, 14), (22, -72), (40, 13, 0), (-44, 5, 0)), -40, "surprised"),
    "fly": (((0, 112), -74, -52, (52, 44), (30, 62), (118, 176, 60), (134, 128, 48)), 60, "scared"),
    "land": (((0, 20), -84, -58, (-10, 74), (30, 58), (138, 78, 66), (150, 40, 60)), 20, "closed"),
    "down": (((0, 14), -88, -86, (-22, -16), (52, 2), (112, 7, 34), (160, 6, 62)), 4, "closed"),
    "kneel": (((-10, 88), 20, 30, (30, -52), (52, -58), (44, 11, 0), (-84, 14, -62)), -62, "sad"),
}
MIX = (.3, .26, .2, .14, .1)
SIZE, ROOT = 780, (390, 560)   # khung vẽ một người và chỗ đặt bàn chân


class _View:
    z = 1.3

    def p(self, x, y):
        return x * self.z + ROOT[0], ROOT[1] - y * self.z


class _Who:
    """Vừa đủ những gì phần vẽ nắm tay cần biết."""
    k = 1.


@lru_cache(maxsize=1)
def _vectors() -> dict:
    from ..engine import motion

    out = {}
    for name, (body, angle, _) in POSES.items():
        motion.DANG["_thu"] = body
        out[name] = np.array([*_key("_thu"), angle], float)
    motion.DANG.pop("_thu", None)
    return out


def held(weapon):
    """Món cầm trên tay lúc giao đấu; phi tiêu, pháp bảo thì để tay không."""
    return weapon if weapon in arms.ARMS and arms.ARMS[weapon].use in ("blade", "pole", "bow") else None


def _cape(look: dict, p, wave: int):
    """Áo choàng buông sau vai, phất nhẹ theo gió; nằm xuống thì trải dọc thân."""
    n, seg = 9, 16.5 * gear.LONG.get(look.get("cape_style"), 1)
    root = p[NECK] + (p[HIP] - p[NECK]) * .04
    spine = (p[HIP] - p[NECK]) / (np.linalg.norm(p[HIP] - p[NECK]) + 1e-6)
    line, a = [root], wave / 24 * 2 * math.pi
    for k in range(1, n):
        way = spine * .55 + [-.24 - .05 * k - .10 * math.sin(a - k * .6), -.75]
        line.append(line[-1] + way / np.linalg.norm(way) * seg)
    line = np.array(line)
    line[:, 1] = np.maximum(line[:, 1], 5)
    return SimpleNamespace(cape=[line], k=1., look=look, rim=None, blow=[], gale=[0.])


class Rig:
    """Một người có khớp: figure() cho ra hình đã cắt của một dáng, hoặc của lúc đang chuyển giữa các dáng."""
    feet, mid = ROOT[1], ROOT[0]

    def __init__(self, look: dict, weapon: str, height: float):
        self.look, self.weapon = look, held(weapon)
        self.size, self.made = build(look), OrderedDict()
        stand = self._draw(np.array([*_key("stand"), 0.]), None, armed=False)
        rows = np.where((stand[..., 3] > .5).any(1))[0]
        self.scale = height / (rows[-1] - rows[0])

    def vector(self, recent, breath=0.):
        """recent: dáng ở nhịp này và mấy nhịp vừa qua. Trộn lại thì tay chân đi liền mạch chứ không nhảy cóc."""
        book, share = _vectors(), MIX[:len(recent)]
        v = sum(book[name] * k for name, k in zip(recent, share)) / sum(share)
        v = np.round(v * 2) / 2
        v[1] += breath
        return v

    def figure(self, recent, breath=0., wave=0):
        v, face = self.vector(recent, breath), POSES[recent[0]][2]
        wave = wave if self.look.get("cape") else 0
        mark = (v.tobytes(), face, wave)
        if mark not in self.made:
            while len(self.made) > 24:
                try:
                    self.made.popitem(last=False)
                except KeyError:  # tiến trình song song vừa dọn trước
                    break
            self.made[mark] = self._draw(v, face, wave=wave)
        return self.made[mark] if mark in self.made else self._draw(v, face, wave=wave)

    def tip(self, name: str) -> tuple[float, float]:
        """Mũi vũ khí (hoặc bàn tay) ở dáng này, tính từ bàn chân, y hướng xuống."""
        v = _vectors()[name]
        x, y = fit(shape(v[:-1]), self.size)[RH]
        if self.weapon and arms.ARMS[self.weapon].use != "bow":
            g = math.radians(v[-1])
            x, y = x + math.cos(g) * arms.ARMS[self.weapon].tip, y + math.sin(g) * arms.ARMS[self.weapon].tip
        return x * _View.z * self.scale, -y * _View.z * self.scale

    def _draw(self, v, face, armed=True, wave=0):
        """Vẽ trên nền đen rồi nền trắng, so hai hình ra phần trong suốt."""
        view, look, src = _View(), self.look, self.look["body_image"]
        p = shape(v[:-1])
        p = fit(p, self.size)
        layers = []
        for ground in (0, 255):
            im = np.full((SIZE, SIZE, 3), ground, np.uint8)
            tool = armed and self.weapon
            if armed and look.get("cape"):
                draw_cape(im, view, _cape(look, p, wave), 0)
            draw_puppet(im, view, p, 1., 1, src, look.get("joints"), None, None, (look.get("faces") or {}).get(face) if face else None, None, "a" if tool and arms.ARMS[self.weapon].use != "bow" else "")
            if tool:
                g = math.radians(v[-1])
                d, a = np.array([math.cos(g), -math.sin(g)]), np.array(view.p(*p[RH]))
                weapon_art.show(look, im, np.zeros_like(im), self.weapon, a, a + d * arms.ARMS[self.weapon].tip * view.z, view.z, 1, 0, 0.)
                if arms.ARMS[self.weapon].use != "bow":
                    draw_fist(im, view, _Who, p[RH], d, look)
            layers.append(im.astype(np.float32))
        black, white = layers
        a = np.clip(1 - (white - black).mean(2) / 255, 0, 1)
        return np.dstack([black, a])


def of(person: dict, height: float) -> Rig:
    """person: {look, weapon, arts, files} của một nhân vật, xem plan.py."""
    from ..engine.director import actor_look

    return Rig(actor_look({"look": person["look"] | {"arts": person["arts"]}}, Path(person["files"]), False), person["weapon"], height)
