"""Không khí của cảnh: gió, mưa, tuyết, lá, sương, sấm... Đọc được từ lời tả ngữ cảnh."""
import re
import unicodedata
from functools import lru_cache

import cv2
import numpy as np

from . import draw as D
from .backgrounds import INSIDE, base, is_dark
from .draw import RR, Ht, W, bgr, circ, line, poly

# hiệu ứng → tên cho người dùng, chữ trong lời tả làm hiện ra nó
AIR = {
    "wind": ("gió thổi", r"gió(?! (?:từ|do|của|kiếm|chưởng))|lồng lộng|bão"),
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


RANK = ("temple", "rain", "snow", "embers", "thunder", "fog", "petals", "fireflies", "leaves", "dust", "wind")
MOST = 2  # nhiều hơn thì rối mắt, lấn át nhân vật


def pick(kinds) -> list[str]:
    """Giữ lại những thứ nói rõ nhất đang ở đâu, bỏ bớt phần còn lại."""
    return sorted(set(kinds), key=RANK.index)[:MOST]


def level(S, q) -> float:
    """Hiệu ứng mạnh tới đâu lúc này: mở cảnh cho thấy rõ, lúc chuyện trò thì dịu xuống nhường nhân vật, giao đấu hay có tiếng gió, tiếng sấm thì dâng lên."""
    low, up = .32, lambda x: float(np.clip(x, 0, 1))
    k = 1 - up((q - 50) / 40)
    for a, b in S.gusts:
        k = max(k, .85 * min(up((q - a + 14) / 14), 1 - up((q - b) / 36)))
    return low + (1 - low) * k * k * (3 - 2 * k)


def mist(S, q) -> float:
    """Sương dày tới đâu lúc này; chuyện đang nói về màn sương thì không loãng đi khi có người nói."""
    k = max(.9, level(S, q)) * S.thick
    for t, left in S.thin:
        k *= 1 - (1 - left) * float(np.clip((q - t) / 40, 0, 1))
    return k


def behind(S, f, i):
    """Lớp sương sau lưng nhân vật: cảnh vật phía xa chìm hẳn, người vẫn rõ."""
    if "fog" not in S.air or not S.thick:
        return f
    dark = is_dark(S.nen) or S.rain
    return _haze(f, i, (118, 104, 98) if dark else (240, 236, 230), (.72 if dark else .92) * mist(S, S.CLK[min(i, len(S.CLK) - 1)]), .22 * (1 + 2.2 * S.wind), -.55, .55)


def _veil(S, f, i, q, dark):
    """Sương tràn kín khung hình rồi rút đi."""
    k = max([min(1., max(0., (q - a) / 22), max(0., (b - q) / 26)) * n for a, b, n in S.veil if a < q < b], default=0.)
    if k <= 0:
        return f
    a = np.clip(_band(i * 1.6, Ht) * .55 - .30 + 1.05 * k * k * (3 - 2 * k), 0, 1)
    return D.over(f, (112, 98, 92) if dark else (238, 234, 228), (a * 244).astype(np.uint8))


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
    if not scene.get("air_own"):  # người dùng tự chọn thì vẽ đủ như họ muốn
        S.air = [k for k in pick([*S.air, *(["rain"] if scene.get("rain") else [])]) if k != "rain"]
    if base(S.nen) in INSIDE:  # trong nhà, trong hang thì trời mưa gió cũng không tới
        S.air, S.rain = [k for k in S.air if k in ("embers", "fireflies", "fog")], 0
    told = " ".join([scene.get("context") or "", scene.get("title") or "", *(b.get("text") or "" for b in scene.get("beats") or [])])
    S.thick = "fog" in S.air and .72 + .28 * bool(re.search(r"sương|mê trận|khói mù|mù mịt|lạc (?:đường|lối)", unicodedata.normalize("NFC", told).lower()))
    S.wind = .5 if {"wind", "dust"} & set(S.air) else 0.0
    S.bolts = list(S.cued)
    if S.wind:
        S.sfx.append((0, "gale", .4, 0))
    if "embers" in S.air:
        S.sfx.append((0, "fire", .35, .2))
    if "thunder" in S.air:
        marks = [26.] + [a + 4 for a, b in S.gusts if a > 150]  # một tia mở cảnh, sau đó chỉ vào lúc cao trào
        for k, t in enumerate(marks):
            if k and t - marks[k - 1] < 60 or any(abs(t - c) < 60 for c, _ in S.cued):
                continue
            r = RR[(k * 37 + 11) % 6000]
            S.bolts.append((t, r[0]))
            S.sfx.append((t + 5 + 9 * r[1], "thunder", .75, r[0] - .5))


def _fly(f, i, n, seed, speed, fall, sway, size, shape):
    """Vật nhẹ bay ngang khung hình; shape(f, tâm, cỡ, góc, số ngẫu nhiên)."""
    for k in range(int(np.ceil(n))):
        r = RR[(k * 23 + seed) % 6000]
        s = RR[(k * 23 + seed + 7) % 6000]
        near = .55 + .9 * r[2]
        x = W + 90 - (r[0] * (W + 180) + i * speed * near * (.8 + .4 * r[3])) % (W + 180)
        y = (r[1] * (Ht + 120) + i * fall * near) % (Ht + 120) - 60 + sway * near * np.sin(i / (9 + 10 * s[0]) + k)
        shape(f, np.array([x, y]), size * near * (Ht / 1080) ** .4 * min(1, n - k), i / (7 + 9 * s[1]) + k * 2.1, s)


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


def _band(shift, high, flip=False, wide=W):
    M = np.roll(_cloud()[::-1] if flip else _cloud(), int(shift), 1)[:, :320]
    return cv2.resize(M, (wide, high), interpolation=cv2.INTER_LINEAR)


def _haze(f, i, col, strong, speed, low, solid=0.):
    """Màn sương hoặc bụi, đặc dần về phía mặt đất. solid: phần sương đều khắp, không theo mảng."""
    h, w = Ht // 4, W // 4  # sương mềm sẵn nên tính ở khổ nhỏ rồi phóng lên, nhanh gấp nhiều lần
    a = _band(i * speed, h, wide=w) * .65 + _band(-i * speed * .6 + 90, h, True, w) * .35
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    a = (np.clip(a * 1.5 - .25, 0, 1) * (1 - solid) + solid) * np.clip((y - low) / (.95 - low), 0, 1) ** .8 * strong
    return D.over(f, col, cv2.resize((a * 255).astype(np.uint8), (W, Ht), interpolation=cv2.INTER_LINEAR))


def _gust(f, i, al):
    """Vệt gió mảnh lướt qua, cong nhẹ ở cuối."""
    M = np.zeros((Ht // 2, W // 2), np.uint8)
    for k in range(4):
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
            cv2.line(M, tuple(map(int, pts[a])), tuple(map(int, pts[a + 1])), int(120 * al * np.sin(np.pi * u) * np.sin(np.pi * (a + 1) / 17)), 1, 16)
    return D.over(f, (255, 250, 240), cv2.resize(M, (W, Ht)))


def draw(S, f, i, v):
    """Phủ hiệu ứng lên trên nhân vật."""
    dark = is_dark(S.nen) or S.rain
    push = 1 + 2.2 * S.wind
    L = level(S, S.CLK[min(i, len(S.CLK) - 1)])
    if "fog" in S.air:
        f = _haze(f, i, (112, 98, 92) if dark else (238, 232, 226), (.42 if dark else .56) * mist(S, S.CLK[min(i, len(S.CLK) - 1)]), .28 * push, .12)
        f = _veil(S, f, i, S.CLK[min(i, len(S.CLK) - 1)], dark)
    if "dust" in S.air:
        f = _haze(f, i, bgr(120, 92, 66) if dark else bgr(206, 170, 122), .5 * L, 1.5, .2)
        _fly(f, i, 34 * L, 900, 18, 1.2, 14, 3.4, lambda f, c, z, a, s: circ(f, c, z * .8, bgr(150, 116, 82) if dark else bgr(188, 148, 102)))
    if S.wind and L > .5:
        f = _gust(f, i, (L - .5) * 2)
    if "leaves" in S.air:
        _fly(f, i, 16 * L, 100, 3.4 * push + 1, 2.6 - 1.2 * S.wind, 26, 15, LEAVES)
    if "petals" in S.air:
        _fly(f, i, 30 * L, 300, 2.6 * push + 1, 2.4 - S.wind, 22, 11, PETALS)
    if "snow" in S.air:
        M = np.zeros((Ht // 2, W // 2), np.uint8)
        for k in range(190):
            r = RR[(k * 11 + 50) % 6000]
            near = .4 + r[2] ** 2
            x = (W / 2 + 40 - (r[0] * (W / 2 + 40) + i * (.8 + 3.8 * S.wind) * near)) % (W / 2 + 40) - 20 + 7 * np.sin(i / 17 + k)
            cv2.circle(M, (int(x * 8), int(((r[1] * Ht / 2 + i * 2.5 * near) % (Ht / 2)) * 8)), int((1 + 3 * near ** 2) * 8), int(110 + 130 * near), -1, 16, 3)
        f = D.over(f, (255, 252, 248), cv2.convertScaleAbs(cv2.GaussianBlur(cv2.resize(M, (W, Ht)), (0, 0), 1.3), alpha=.45 + .55 * L))
    if "embers" in S.air or "fireflies" in S.air:
        fx = np.zeros((Ht // 4, W // 4, 3), np.float32)
        ember = "embers" in S.air
        for k in range(int(12 + 26 * L) if ember else 16):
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
    wave = .24 + .09 * np.sin(i / 13) + .10 * np.sin(i / 4.6 - dist * 3)
    mx = (X - w * r * wave * toward).astype(np.float32)
    my = (Y - w * r * .08 * np.sin(i / 4 - dist * 4)).astype(np.float32)
    return cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
