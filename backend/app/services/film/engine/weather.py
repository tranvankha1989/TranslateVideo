"""Không khí của cảnh: gió, mưa, tuyết, lá, sương, sấm... Đọc được từ lời tả ngữ cảnh."""
import re
import unicodedata
from functools import lru_cache

import cv2
import numpy as np

from . import draw as D
from .draw import RR, Ht, W, bgr, circ, line, poly

DARK = ("night", "harbor", "red", "abyss", "storm")
# hiệu ứng → tên cho người dùng, chữ trong lời tả làm hiện ra nó
AIR = {
    "wind": ("gió thổi", r"gió|phấp phới|phất phơ|tung bay|lồng lộng|bão"),
    "rain": ("mưa", r"mưa(?! (?:tên|kiếm|đạn|máu|gươm|ám khí|lửa))|giông bão"),
    "snow": ("tuyết rơi", r"tuyết"),
    "leaves": ("lá bay", r"lá (?:khô|vàng|rơi|bay|rụng|trúc|cây|úa|đỏ|phong)|lá.{0,12}(?:bay|rơi|rụng)"),
    "petals": ("cánh hoa rơi", r"cánh hoa|hoa (?:rơi|đào|anh đào|mai|bay|rụng)"),
    "fog": ("sương mù", r"sương|mù mịt|mờ ảo|khói mù|mây mù"),
    "thunder": ("sấm chớp", r"sấm|chớp(?! mắt| nhoáng)|sét đánh|giông"),
    "embers": ("tàn lửa bay", r"tàn lửa|tàn tro|tro (?:tàn|bụi|bay)|đốm lửa|biển lửa|bốc cháy|cháy rực"),
    "fireflies": ("đom đóm", r"đom đóm"),
    "dust": ("bụi cát", r"cát bụi|bụi (?:mù|cát|bay|đất)|bão cát|cát (?:bay|cuốn)|khói bụi"),
    "temple": ("ngôi chùa cháy", r"chùa.{0,14}(?:cháy|lửa)|(?:cháy|đốt|thiêu).{0,14}chùa"),
}
NOT = re.compile(r"(?:không (?:có |còn )?(?:một )?(?:chút |hạt |ngọn |cơn )?|lặng |ngừng |tạnh |ngớt |dứt |hết )(?:gió|mưa|tuyết|sương|bão|giông|sấm)|(?:gió|mưa|tuyết|sương|bão|giông|sấm) (?:đã )?(?:ngừng|tạnh|lặng|tan|ngớt|dứt)")


def guess(text: str) -> list[str]:
    """Các hiệu ứng mà lời tả nhắc tới."""
    low = NOT.sub(" ", unicodedata.normalize("NFC", text or "").lower())
    return [k for k, (_, words) in AIR.items() if re.search(rf"(?<!\w)(?:{words})(?!\w)", low)]


def of(scene) -> list[str]:
    """Mọi hiệu ứng đang có của một cảnh, kể cả hai mục cũ lưu riêng là mưa và chùa cháy."""
    return [k for k in AIR if k in scene.air or (k == "rain" and scene.rain) or (k == "temple" and scene.prop == "burning_temple")]


def give(scene, kinds):
    """Đặt hiệu ứng cho cảnh."""
    scene.rain, scene.prop = "rain" in kinds, "burning_temple" if "temple" in kinds else "none"
    scene.air = [k for k in AIR if k in kinds and k not in ("rain", "temple")]


def follow(scene, old=None):
    """Lời tả ngữ cảnh đổi thì hiệu ứng đổi theo, trừ khi người dùng đã tự chọn. Hiệu ứng có từ trước mà lời tả cũ không nhắc thì giữ."""
    if old and old.air_own and not scene.air_own:  # người dùng bảo chọn lại theo lời tả
        return give(scene, guess(scene.context))
    if scene.air_own or (old and old.context == scene.context):
        return
    kept = set(of(scene)) - set(guess(old.context)) if old else set(of(scene))
    give(scene, kept | set(guess(scene.context)))


def setup(S, scene: dict):
    """Ghi hiệu ứng vào sân khấu kèm tiếng động; gọi khi đã biết cảnh dài bao nhiêu."""
    S.air = [k for k in scene.get("air") or [] if k in AIR]
    S.wind = 1.0 if {"wind", "dust"} & set(S.air) else 0.0
    S.bolts = []
    if S.wind:
        S.sfx.append((0, "gale", 1., 0))
    if "embers" in S.air:
        S.sfx.append((0, "fire", .35, .2))
    if "thunder" in S.air:
        t, k = 26., 0
        while t < S.end - 12:
            r = RR[(k * 37 + 11) % 6000]
            S.bolts.append((t, r[0]))
            S.sfx.append((t + 5 + 9 * r[1], "thunder", .75, r[0] - .5))
            t += 120 + 130 * r[2]
            k += 1


def _fly(f, i, n, seed, speed, fall, sway, size, shape):
    """Vật nhẹ bay ngang khung hình; shape(f, tâm, cỡ, góc, số ngẫu nhiên)."""
    for k in range(n):
        r = RR[(k * 23 + seed) % 6000]
        s = RR[(k * 23 + seed + 7) % 6000]
        near = .55 + .9 * r[2]
        x = W + 90 - (r[0] * (W + 180) + i * speed * near * (.8 + .4 * r[3])) % (W + 180)
        y = (r[1] * (Ht + 120) + i * fall * near) % (Ht + 120) - 60 + sway * near * np.sin(i / (9 + 10 * s[0]) + k)
        shape(f, np.array([x, y]), size * near * (Ht / 1080) ** .4, i / (7 + 9 * s[1]) + k * 2.1, s)


def _leaf(cols):
    def draw(f, c, z, a, s):
        d, flat = np.array([np.cos(a), np.sin(a)]), .25 + .75 * abs(np.sin(a * .7 + s[2] * 6))
        n = np.array([-d[1], d[0]]) * flat
        col = cols[int(s[3] * len(cols)) % len(cols)]
        poly(f, [c - d * z, c - d * z * .2 + n * z * .46, c + d * z * .5 + n * z * .3, c + d * z, c + d * z * .4 - n * z * .32, c - d * z * .3 - n * z * .42], col)
        line(f, c - d * z * 1.25, c + d * z * .8, tuple(v * .72 for v in col), max(1, z * .1))
    return draw


LEAVES = _leaf((bgr(196, 132, 44), bgr(168, 84, 36), bgr(142, 146, 58), bgr(214, 164, 70)))
PETALS = _leaf((bgr(255, 196, 214), bgr(250, 168, 194), bgr(255, 224, 232)))


@lru_cache(maxsize=1)
def _cloud():
    """Mảng sương nối liền hai mép để trôi mãi không thấy chỗ nối."""
    rng = np.random.default_rng(5)
    out = np.zeros((90, 320), np.float32)
    for cell, amp in ((40, 1.), (16, .5), (8, .22)):
        a = rng.random((max(2, 90 // cell + 2), 320 // cell), np.float32)
        a = np.hstack([a, a[:, :1]])
        out += amp * cv2.resize(a, (321 + cell, 90), interpolation=cv2.INTER_CUBIC)[:, :320]
    out = (out - out.min()) / (np.ptp(out) + 1e-6)
    edge = np.linspace(0, 1, 60, dtype=np.float32)[None]  # trộn mép phải vào mép trái
    out[:, -60:] = out[:, -60:] * (1 - edge) + out[:, :60][:, ::-1] * edge
    return np.hstack([out, out[:, ::-1]])


def _band(shift, high, flip=False):
    M = np.roll(_cloud()[::-1] if flip else _cloud(), int(shift), 1)[:, :320]
    return cv2.resize(M, (W, high), interpolation=cv2.INTER_LINEAR)


def _haze(f, i, col, strong, speed, low):
    """Màn sương hoặc bụi, đặc dần về phía mặt đất."""
    a = _band(i * speed, Ht) * .65 + _band(-i * speed * .6 + 90, Ht, True) * .35
    y = np.linspace(0, 1, Ht, dtype=np.float32)[:, None]
    a = np.clip(a * 1.5 - .25, 0, 1) * np.clip((y - low) / (.95 - low), 0, 1) ** .8 * strong
    return D.over(f, col, (a * 255).astype(np.uint8))


def _gust(f, i):
    """Vệt gió mảnh lướt qua, cong nhẹ ở cuối."""
    M = np.zeros((Ht // 2, W // 2), np.uint8)
    for k in range(7):
        r = RR[(k * 41 + 90) % 6000]
        life = 46 + 40 * r[1]
        u = ((i + r[0] * 200) % (life * 2.1)) / life
        if u >= 1:
            continue
        turn = int((i + r[0] * 200) // (life * 2.1))
        s = RR[(k * 41 + turn * 13 + 200) % 6000]
        y0, long = (.12 + .72 * s[0]) * Ht / 2, (.34 + .3 * s[1]) * W / 2
        x0 = W / 2 * (1.25 - 1.55 * u)
        pts = [(x0 + long * t, y0 + 9 * np.sin(t * 5 + s[2] * 6) + 7 * np.sin(u * 5 + t * 2)) for t in np.linspace(0, 1, 16)]
        for a in range(15):
            cv2.line(M, tuple(map(int, pts[a])), tuple(map(int, pts[a + 1])), int(150 * np.sin(np.pi * u) * np.sin(np.pi * (a + 1) / 17)), 1, 16)
    return D.over(f, (255, 250, 240), cv2.resize(M, (W, Ht)))


def draw(S, f, i, v):
    """Phủ hiệu ứng lên trên nhân vật."""
    dark = S.nen in DARK or S.rain
    push = 1 + 2.2 * S.wind
    if "fog" in S.air:
        f = _haze(f, i, (112, 98, 92) if dark else (238, 232, 226), .66 if dark else .9, .28 * push, .12)
    if "dust" in S.air:
        f = _haze(f, i, bgr(120, 92, 66) if dark else bgr(206, 170, 122), .62, 1.5, .2)
        _fly(f, i, 46, 900, 30, 1.2, 14, 3.4, lambda f, c, z, a, s: circ(f, c, z * .8, bgr(150, 116, 82) if dark else bgr(188, 148, 102)))
    if S.wind:
        f = _gust(f, i)
    if "leaves" in S.air or (S.wind and not {"snow", "petals", "dust"} & set(S.air) and S.nen not in ("abyss", "harbor")):
        _fly(f, i, 26 if "leaves" in S.air else 7, 100, 3.4 * push + 1, 2.6 - 1.2 * S.wind, 26, 15, LEAVES)
    if "petals" in S.air:
        _fly(f, i, 40, 300, 2.6 * push + 1, 2.4 - S.wind, 22, 11, PETALS)
    if "snow" in S.air:
        M = np.zeros((Ht // 2, W // 2), np.uint8)
        for k in range(190):
            r = RR[(k * 11 + 50) % 6000]
            near = .4 + r[2] ** 2
            x = (W / 2 + 40 - (r[0] * (W / 2 + 40) + i * (.8 + 3.8 * S.wind) * near)) % (W / 2 + 40) - 20 + 7 * np.sin(i / 17 + k)
            cv2.circle(M, (int(x * 8), int(((r[1] * Ht / 2 + i * 2.5 * near) % (Ht / 2)) * 8)), int((1 + 3 * near ** 2) * 8), int(110 + 130 * near), -1, 16, 3)
        f = D.over(f, (255, 252, 248), cv2.GaussianBlur(cv2.resize(M, (W, Ht)), (0, 0), 1.3))
    if "embers" in S.air or "fireflies" in S.air:
        fx = np.zeros((Ht // 4, W // 4, 3), np.float32)
        ember = "embers" in S.air
        for k in range(44 if ember else 20):
            r, s = RR[(k * 31 + 5) % 6000], RR[(k * 31 + 9) % 6000]
            if ember:
                ph = (i * .006 * (.6 + r[1]) + r[0]) % 1
                c = ((r[2] * 1.3 * W - (240 + 900 * S.wind) * ph + 24 * np.sin(ph * 14 + k)) % W, Ht * (1.02 - ph * (.5 + .6 * s[0])))
                g, size, col = 1 - ph, 3.6 - 2 * ph, bgr(255, 178, 80)
            else:
                c = (W * ((r[0] + .05 * np.sin(i / 47 + k)) % 1), Ht * (.42 + .5 * r[1] + .025 * np.sin(i / 23 + k * 2)))
                g, size, col = max(0, np.sin(i / (15 + 12 * s[0]) + k * 1.7)) ** 1.5, 3.2, bgr(226, 255, 130)
            if g > .08:
                circ(f, c, size * (.5 + .5 * g), tuple(min(255, a * (.5 + .5 * g)) for a in col))
                circ(fx, np.array(c) / 4, 5 if ember else 7, tuple(a / 255 * g for a in col))
        f = cv2.addWeighted(f, 1, cv2.convertScaleAbs(cv2.resize(cv2.GaussianBlur(fx, (0, 0), 4), (W, Ht)), alpha=150), 1, 0)
    for t, x in S.bolts:
        r = i - S.real(t)
        if 0 <= r < 16:
            g = (.55, .2, .5, .42, .36, .3, .25, .2, .16, .13, .1, .08, .06, .04, .02, .01)[r]
            f = cv2.addWeighted(f, 1, np.full_like(f, (255, 236, 220)), g * .55, 0)
    return f


def strike(S, f, fx, i):
    """Tia sét phía sau nhân vật."""
    for t, x in S.bolts:
        r = i - S.real(t)
        if 0 <= r < 9:
            a = np.array([W * (.12 + .76 * x), -20.])
            b = a + [W * .1 * (.5 - x), Ht * (.34 + .1 * x)]
            D.bolt(f, fx, a, b, bgr(236, 242, 255), 9 * (1 - r / 11), int(t) + r // 3, .2, .7)
            D.bolt(f, fx, a + (b - a) * .45, a + (b - a) * .45 + [W * .13 * (1 if x < .5 else -1), Ht * .13], bgr(220, 232, 255), 4.5 * (1 - r / 11), int(t) + 5 + r // 3, .22, .5)


@lru_cache(maxsize=64)
def _hair_field(high, wide, cx, cy, r):
    """Chỗ nào của hình đầu được bay: mặt đứng yên, tóc càng xa mặt càng bay mạnh."""
    Y, X = np.mgrid[0:high, 0:wide].astype(np.float32)
    dist = np.hypot(X - cx, Y - cy) / r
    w = np.clip((dist - .92) / .9, 0, 1.25) ** 1.25
    w = w * np.clip(1 + (Y - cy) / r * .9, .12, 1)  # phía trên trán là nón, mũ, tóc búi: gần như đứng yên
    return X, Y, dist, w


def blow(img, centre, r, toward, i):
    """Bẻ cong phần tóc trong hình đầu theo gió. toward: gió thổi về phía x dương (1) hay âm (-1) của hình."""
    X, Y, dist, w = _hair_field(*img.shape[:2], round(float(centre[0]), 1), round(float(centre[1]), 1), round(float(r), 1))
    wave = .42 + .14 * np.sin(i / 11) + .20 * np.sin(i / 3.4 - dist * 3)
    mx = (X - w * r * wave * toward).astype(np.float32)
    my = (Y - w * r * .16 * np.sin(i / 2.8 - dist * 4)).astype(np.float32)
    return cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
