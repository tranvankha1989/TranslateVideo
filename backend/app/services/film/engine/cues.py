"""Hiệu ứng cảnh ghi trong kịch bản: mỗi cái có đủ hình lẫn tiếng, xảy ra trọn vẹn rồi nhân vật mới nói.

App không đoán câu nào cần hiệu ứng; dòng [Hiệu ứng] viết ở đâu thì diễn đúng ở đó."""
import cv2
import numpy as np

from . import weather
from .backgrounds import INSIDE, base
from .draw import RR, Ht, W, bgr, circ, poly

SOUND = {"gale": "gust", "quake": "rock", "dark": "gust", "glow": "wake:light"}  # tiếng dùng cho từng hiệu ứng; không có ở đây thì tiếng mang chính tên nó
LIKE = {"quake": "rock", "dark": "thunder", "glow": "thunder"}  # mọi người phản ứng giống như với tiếng nào
SEEN = ("thunder", "gale", "rock", "boom", "quake", "dark", "glow")  # những cái nhìn thấy được


def play(S, name, t, long, people):
    """Diễn một hiệu ứng bắt đầu ở t, kéo dài `long` khung."""
    end, roof = t + long, base(S.nen) in INSIDE
    put = lambda q, n, g, pan=0.: S.sfx.append((q, n, g, pan))
    if name == "thunder":
        S.dim.append((t, end + 6, .34))
        flash = (t + 8, t + 22)
        if roof:  # trong hang, trong nhà: chỉ thấy ánh chớp hắt vào, bụi rơi
            S.flash += [(q, 7, (150, 176, 226)) for q in flash]
            S.post.append(_crumbs(t + 14, end + 20, 9))
        else:
            S.cued += [(flash[0], .26), (flash[1], .74)]
        S.shk += [(t + 13, 9), (t + 27, 6)]
        put(t + 12, "thunder", 1., -.3)
        put(t + 26, "thunder", .7, .35)
        put(end + 14, "thunder", .3, .1)  # còn rền phía xa lúc câu nói bắt đầu
    elif name == "gale":
        S.gusts.append((t, end))
        S.post.append(_gale(t, end + 16, roof))
        put(t + 2, "gust", 1.)
    elif name in ("rock", "quake"):
        strong = name == "quake"
        S.shk += [(t + 6 + 9 * k, (15 if strong else 10) - 2 * k) for k in range(5 if strong else 3)]
        S.post.append(_crumbs(t + 6, end + 16, 26 if strong or roof else 14))
        S.dust += [(t + 8 + 3 * k, a.x(t), 12 if strong else 7, 130, 34, 0) for k, a in enumerate(people)]
        put(t + 5, "rock", 1.)
        if strong:
            put(t + 22, "rock", .7, .3)
            put(t + 38, "rock", .45, -.3)
    elif name == "boom":
        S.flash.append((t + 5, 11, (255, 176, 92)))
        S.shk += [(t + 6, 24), (t + 16, 10)]
        S.post.append(_crumbs(t + 12, end + 16, 18))
        put(t + 5, "boom", 1.)
    elif name == "dark":
        S.dim.append((t, end + 110, .62))  # tối thêm một lúc cho câu nói sau đó
        S.gusts.append((t, end))
        put(t + 2, "gust", .7)
        put(t + 14, "drum", .6)
    elif name == "glow":
        S.post.append(_glow(t + 4, end + 8))
        put(t + 4, "wake:light", .8)
    else:
        put(t + 5, name, .95)


def _fade(q, t0, t1, up=10, down=22):
    return float(np.clip(min((q - t0) / up, (t1 - q) / down), 0, 1))


def _gale(t0, t1, roof):
    """Cơn gió mạnh cuốn lá và bụi ngang qua khung hình."""
    def draw(f, fx, v, q, i):
        g = _fade(q, t0, t1)
        if g <= 0:
            return f
        n, z, over = 34 * g, Ht / 1080, f.copy()
        for k in range(int(n)):  # vệt gió
            r = RR[(k * 19 + 71) % 6000]
            x = (r[0] * (W + 500) + (q - t0) * (46 + 30 * r[1])) % (W + 500) - 250
            y = Ht * (.12 + .78 * r[2]) + 16 * np.sin(q / 7 + k)
            long, thin = 90 + 150 * r[3], (1.2 + 1.6 * r[1]) * z
            poly(over, [[x, y - thin], [x + long, y], [x, y + thin]], bgr(226, 232, 238))
        f = cv2.addWeighted(over, .34, f, .66, 0)
        if not roof:
            weather._fly(f, q - t0, 46 * g, 431, 30, 1.2, 60, 27, weather.LEAVES)
        return f
    return draw


def _glow(t0, t1):
    """Ánh sáng ấm lóe lên từ trên cao, tỏa xuống rồi dịu dần; vẫn nhìn thấy người."""
    Y, X = np.mgrid[0:Ht // 8, 0:W // 8].astype(np.float32) * 8
    far = np.hypot((X - W / 2) / W, (Y - Ht * .22) / Ht * 1.3)
    glow = cv2.resize(np.clip(1.05 - far * 1.5, .12, 1) ** 1.4, (W, Ht))[..., None] * np.float32(bgr(255, 226, 158))

    def draw(f, fx, v, q, i):
        g = _fade(q, t0, t1, 7, 44) * (.88 + .12 * np.sin(q * .5))
        return f if g <= 0 else cv2.add(f, cv2.convertScaleAbs(glow, alpha=.72 * float(g)))
    return draw


def _crumbs(t0, t1, n):
    """Đá vụn và bụi rơi từ trên xuống."""
    def draw(f, fx, v, q, i):
        if not t0 <= q < t1:
            return f
        for k in range(n):
            r, s = RR[(k * 29 + 13) % 6000], RR[(k * 29 + 20) % 6000]
            age = q - t0 - 26 * r[0]
            if age < 0:
                continue
            c = np.array([W * (.04 + .92 * r[1]) + 8 * np.sin(k), -30 + age * 9 + .75 * age * age])
            if c[1] > Ht + 40:
                continue
            size, turn = (9 + 24 * r[2] ** 2) * (Ht / 1080) ** .5, age * (.1 + .2 * s[0]) + k
            pts = [c + size * (.7 + .3 * s[j % 4]) * np.array([np.cos(turn + j * 1.257), np.sin(turn + j * 1.257)]) for j in range(5)]
            poly(f, pts, bgr(92, 82, 76))
            poly(f, [pts[0], pts[1], c], bgr(140, 128, 118))
            circ(f, c - [0, size * 2.4], size * .3, bgr(150, 138, 128))
        return f
    return draw
