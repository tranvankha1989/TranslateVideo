"""Đoạn nối hai cảnh khác bối cảnh: trời đất chuyển dần từ nơi này sang nơi kia, không có nhân vật."""
import cv2
import numpy as np

from . import genres, weather
from .backgrounds import base
from .deep import CLOSE
from .draw import RR, Ht, W
from .motion import ss
from .stage import V2, Canh, nen

BRIGHT = {"dawn": 5, "snow": 5, "sunset": 4, "bamboo": 4, "ruins": 3, "harbor": 1, "night": 1, "storm": 1, "red": 1, "abyss": 0, "cave": 1, "hall": 3}
GATHER = ("red", "abyss", "storm")  # tới những nơi này thì mây đen kéo tới trước
CLOUD = {  # ba lớp mây từ xa tới gần (lam, lục, đỏ)
    "red": ((44, 30, 92), (34, 20, 62), (26, 14, 38)),
    "abyss": ((36, 24, 84), (28, 16, 54), (20, 10, 32)),
    "storm": ((92, 76, 66), (68, 54, 46), (46, 36, 30)),
}


def gathers(a: str, b: str) -> bool:
    return base(b) in GATHER and (1 if a.endswith("@night") else BRIGHT.get(base(a), 4)) > BRIGHT[base(b)] + 1


def seconds(a: str, b: str) -> float:
    return 3.6 if gathers(a, b) else 2.4


def _clouds(f, i, u, cols, al=1.0):
    """Mây đen cuộn từ hai bên vào che kín trời; u: 0 = còn ở ngoài khung hình, 1 = đã khép lại."""
    top, wide = f.copy(), max(W, Ht * .62)
    for layer, col in enumerate(cols):
        go = float(np.clip(u * 1.25 - layer * .10, 0, 1))
        for side in (-1, 1):
            for k in range(46):
                r = RR[(layer * 211 + k * 17 + (side > 0) * 977) % 6000]
                x = W / 2 + side * ((r[0] * .62 - .04) * wide + (1 - go) * wide * (.95 + .3 * r[1]))
                y = Ht * (-.02 + .40 * r[2] ** 1.2 - .05 * layer) + 10 * np.sin(i / 13 + k)
                size = wide * (.05 + .06 * r[3]) * (1 + .05 * np.sin(i / 9 + k * 2))
                cv2.ellipse(top, (int(x), int(y)), (int(size * 1.35), int(size * .78)), 0, 0, 360, col, -1, cv2.LINE_AA)
    return cv2.addWeighted(top, al, f, 1 - al, 0)


def build(a: dict, b: dict, genre) -> Canh:
    """a, b: {"key": tên bối cảnh, "art": các lớp nền, "air": hiệu ứng của cảnh}."""
    S = Canh("noi", None)
    S.genre = genres.style(genre)
    dark = gathers(a["key"], b["key"])
    n = round(seconds(a["key"], b["key"]) * 30)
    S.end, S.bar, S.fin = n, [(0, 0)], 0
    S.cams = [(0, "cat", (0, 160, 1.0))]
    mid = (.42, .80) if dark else (.18, .82)

    painted = any("deep" in x["art"] for x in (a, b))

    def draw(f, fx, v, q, i):
        t = i / n
        up = np.sin(np.pi * ss(t)) if dark else 0  # ngước nhìn trời rồi hạ xuống
        cam = V2(-90 + 180 * ss(t), 160 + 130 * up, (CLOSE if painted else 1.0) + .06 * t)
        g = float(ss((t - mid[0]) / (mid[1] - mid[0])))
        clouds = None
        if dark:
            away = 1 - float(ss((t - .72) / .26))  # trời mới hiện ra thì mây lẫn vào nền trời
            clouds = lambda im: _clouds(im, i, float(ss(t / .52)), CLOUD[b["key"]], away) if away > 0 else im
        f = None
        if g < 1:
            f = nen(a["key"], cam, a["art"], clouds)
            if dark:  # mây che mặt trời nên cảnh vật tối lại
                f = cv2.convertScaleAbs(f, alpha=1 - .5 * float(ss((t - .12) / .4)))
        if g > 0:
            to = nen(b["key"], cam, b["art"], clouds)
            f = to if f is None else cv2.addWeighted(f, 1 - g, to, g, 0)
        if dark:
            weather.strike(S, f, fx, i)
        S.nen, S.air = (a if g < .5 else b)["key"], air if t > .25 else []
        f = weather.draw(S, f, i, cam)
        S.nen = None
        return f

    air = [k for k in dict.fromkeys([*b["air"], *(["wind"] if dark else [])]) if k not in ("temple", "rain", "thunder")]
    S.wind = 1.0 if dark or {"wind", "dust"} & set(air) else 0.0
    S.sfx.append((0, "gale" if S.wind else "wind", .9, 0))
    if dark:
        S.bolts = [(n * .46, .3), (n * .72, .75)]
        S.sfx += [(n * .46 + 3, "thunder", .9, -.3), (n * .74, "thunder", .6, .3)]
    S.pre = [draw]
    S.xong()
    return S
