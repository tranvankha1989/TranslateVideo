"""Hình thái của nhân vật: mỗi hệ (lôi, hoả, phong, thuỷ, thổ) có hiệu ứng quanh người, trên vũ khí và trong chưởng riêng."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import draw as D
from .draw import RR, U, bgr, circ, line, poly
from .motion import CHEST, HEAD, HIP, LE, LF, LH, LK, NECK, RE, RF, RH, RK
from .puppet import brow, paste, read_rgba

# hệ: (kiểu chuyển động, mảnh bay kèm, dấu ấn, màu gốc, tiếng)
KINDS = {
    "lightning": ("lightning", None, "lightning", (53, 224, 255), "thunder"),
    "fire": ("fire", None, "fire", (255, 122, 30), "blaze"),
    "wind": ("wind", None, "wind", (140, 240, 180), "swoosh"),
    "water": ("water", None, "water", (60, 140, 255), "splash"),
    "earth": ("earth", "rock", "earth", (208, 150, 74), "rock"),
    "ice": ("earth", "crystal", "ice", (150, 226, 255), "break"),
    "poison": ("water", None, "poison", (124, 214, 60), "splash"),
    "light": ("wind", "star", "star", (255, 214, 90), "swoosh"),
    "dark": ("fire", None, "moon", (138, 77, 255), "blaze"),
    "custom": ("lightning", None, "star", (255, 213, 74), "thunder"),
}
# cách tung chiêu (vẽ trong moves.py)
MOVES = ("beam", "bolt", "ball", "bind", "sky", "rain", "spikes", "tornado", "wave", "slash", "summon", "drop", "clone", "array")
BY_ELEMENT = {"lightning": "bolt", "fire": "ball", "wind": "tornado", "water": "wave", "earth": "bind",
              "ice": "spikes", "poison": "rain", "light": "sky", "dark": "slash"}
BY_STYLE = {"lightning": "bolt", "fire": "ball", "wind": "tornado", "water": "wave", "earth": "rain"}
STYLES = ("lightning", "fire", "wind", "water", "earth")
COLORS = {k: v[3] for k, v in KINDS.items()}
# Dấu ấn trên trán, vẽ trong khung -1..1 (x hướng ra trước mặt, y hướng lên)
MARKS = {
    "lightning": [[(.25, 1.1), (-.6, -.05), (-.08, -.02), (-.3, -1.1), (.62, .22), (.1, .2)]],
    "fire": [[(0, 1.2), (.34, .5), (.72, .62), (.7, -.35), (.36, -.95), (-.36, -.95), (-.7, -.35), (-.62, .3), (-.3, .12)]],
    "wind": [[(-1, .62), (.35, .95), (.95, .5), (.5, .2), (.3, .52), (-.2, .5)], [(-.7, -.02), (.6, .02), (.98, -.45), (.5, -.95), (.12, -.62), (.45, -.55), (.4, -.28)]],
    "water": [[(0, 1.2), (.42, .35), (.66, -.25), (.45, -.8), (0, -1), (-.45, -.8), (-.66, -.25), (-.42, .35)]],
    "earth": [[(0, 1.05), (.4, .3), (0, -.1), (-.4, .3)], [(-.55, .1), (-.12, -.38), (-.55, -1), (-1, -.4)], [(.55, .1), (1, -.4), (.55, -1), (.12, -.38)]],
    "poison": [[(0, .2), (.5, .62), (.62, 1.05), (.2, .85), (-.2, .85), (-.62, 1.05), (-.5, .62)], [(-.75, .1), (.75, .1), (.5, -.55), (.22, -.6), (.2, -1), (-.2, -1), (-.22, -.6), (-.5, -.55)]],
    "star": [[(np.sin(k * np.pi / 4) * (1.15 if k % 2 == 0 else .34), np.cos(k * np.pi / 4) * (1.15 if k % 2 == 0 else .34)) for k in range(8)]],
    "moon": [[(.35, 1.05), (-.35, .85), (-.8, .25), (-.8, -.35), (-.35, -.9), (.4, -1.05), (.75, -.8), (.15, -.6), (-.15, -.1), (-.05, .5)]],
}
MARKS["ice"] = [[(np.sin(t) * r + np.cos(t) * w, np.cos(t) * r - np.sin(t) * w) for r, w in ((0, .13), (1.15, .13), (1.15, -.13), (0, -.13))]
                for t in np.arange(6) * np.pi / 3]
BONES = ((NECK, LE), (LE, LH), (NECK, RE), (RE, RH), (HIP, LK), (LK, LF), (HIP, RK), (RK, RF), (NECK, HIP))


def move_of(element, style, move) -> str:
    """Cách tung chiêu người dùng chọn; chưa chọn thì theo hệ."""
    return move if move in MOVES else BY_ELEMENT.get(element) or BY_STYLE.get(style, "beam")


def make(element: str, col=None, image=None, style=None, icon=None, move=None, thing=None) -> dict:
    """Thông số vẽ của một hình thái. style đổi kiểu chuyển động của hệ; icon là đường dẫn biểu tượng người dùng tải lên."""
    move = move_of(element, style, move)
    motion, chip, sign, base, sound = KINDS.get(element) or KINDS["lightning"]
    if style in STYLES and style != motion:
        motion = style
        chip = chip if chip != "rock" else None
        if element == "custom":
            sound = KINDS[style][4]
    if motion == "earth":
        chip = chip or "rock"
    return {"el": motion, "kind": element if element in KINDS else "lightning", "chip": chip, "mark": sign, "col": col or bgr(*base), "sound": sound, "image": image, "icon": icon, "move": move, "thing": thing,
            "extra": motion != "earth" and bool(chip or icon)}  # mảnh hay biểu tượng bay thêm bên cạnh hiệu ứng chính


DEFAULT = make("lightning")


@lru_cache(maxsize=32)
def _sprite(path: str):
    img = read_rgba(Path(path))
    k = 160 / max(img.shape[:2])
    return cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img


def _icon(f, c, r, path, spin=0.):
    """Vẽ biểu tượng vừa trong vòng tròn bán kính r."""
    img = _sprite(path)
    h, w = img.shape[:2]
    k = 2 * r / max(h, w)
    if k * max(h, w) < 2:
        return
    L = np.array([[np.cos(spin), -np.sin(spin)], [np.sin(spin), np.cos(spin)]]) * k
    paste(f, img, np.column_stack([L, np.asarray(c, float) - L @ np.array([w / 2, h / 2])]))


def _chip(f, c, r, form, seed, spin):
    """Một mảnh bay: biểu tượng của người dùng, tinh thể, ngôi sao hoặc viên đá."""
    c = np.array(c, float)
    if form["icon"]:
        _icon(f, c, r * 1.5, form["icon"], .5 * np.sin(spin))
    elif form["chip"] == "crystal":
        deep, mid, light = tones(form["col"])
        a = spin * .4 + seed
        d, n = np.array([np.sin(a), -np.cos(a)]) * r * 1.5, np.array([np.cos(a), np.sin(a)]) * r * .55
        poly(f, [c + d * 1.12, c + n * 1.3, c - d * 1.12, c - n * 1.3], deep)
        poly(f, [c + d, c + n, c - d, c - n], mid)
        poly(f, [c + d, c, c - d, c - n], light)
    elif form["chip"] == "star":
        g = r * (.75 + .25 * np.sin(spin * 3 + seed))
        for k, col in ((1.25, form["col"]), (.8, (255, 255, 255))):
            poly(f, [c + np.array([x, -y]) * g * k for x, y in MARKS["star"][0]], col)
    else:
        _rock(f, c, r, form["col"], seed, spin)


def tones(col):
    """Ba sắc đậm, chính, sáng của một màu."""
    return tuple(k * .62 for k in col), tuple(col), tuple(k + (255 - k) * .68 for k in col)


def _glow(col, g):
    return tuple(g * k / 255 for k in col)


def _rock(f, c, r, col, seed, spin):
    deep, mid, light = tones(tuple(k * .72 for k in col))
    n = 6
    pts = [np.array(c) + r * (.72 + .45 * RR[(seed * 17 + k) % 6000][0]) * np.array([np.cos(a), np.sin(a)])
           for k, a in enumerate(np.linspace(0, 2 * np.pi, n + 1)[:-1] + spin)]
    poly(f, pts, tuple(k * .5 for k in deep))
    poly(f, [np.array(c) + (p - c) * .82 for p in pts], mid)
    up = sorted(pts, key=lambda p: p[1])[:3]
    poly(f, [*(np.array(c) + (p - c) * .82 for p in up), c], light)


def _ribbon(f, fx, pts, col, w, glow=.35):
    """Dải cong thon hai đầu (gió, nước)."""
    n = len(pts) - 1
    deep, mid, light = tones(col)
    for sc, cl in ((1.7, mid), (.7, light)):
        for k in range(n):
            line(f, pts[k], pts[k + 1], cl, w * sc * np.sin(np.pi * (k + .7) / (n + .4)))
    for k in range(0, n, 2):
        line(fx, np.array(pts[k]) / 2, np.array(pts[min(n, k + 2)]) / 2, _glow(col, glow), w * 1.5)


def _swirl(f, fx, v, x, y, rx, ry, a0, arc, col, w, rise=0.):
    """Một đoạn vòng xoáy quanh người, chỉ vẽ nửa phía trước."""
    run = []
    for t in np.linspace(a0, a0 + arc, 15):
        if np.sin(t) < .12:
            run.append(v.p(x + rx * np.cos(t), y - ry * np.sin(t) + rise * (t - a0)))
        elif len(run) > 2:
            _ribbon(f, fx, run, col, w)
            run = []
        else:
            run = []
    if len(run) > 2:
        _ribbon(f, fx, run, col, w)


def lit(form, q) -> float:
    """Dấu ấn vừa bừng lên thì loé mạnh rồi đập nhịp như tim, sau đó sáng đều. Trả về độ loé 0..1."""
    s = q - form.get("born", -1e9)
    return 0. if s < 0 or s > 200 else float(np.exp(-s / 6) + .55 * np.exp(-((s - 14) / 4) ** 2) + .55 * np.exp(-((s - 27) / 4) ** 2))


def casting(c, q):
    """Chiêu đang tung: (màu của chiêu, đã ngả sang màu đó bao nhiêu 0..1); không tung chiêu thì None."""
    for t0, t1, col in reversed(c.glows):
        if t0 - 3 <= q < t1 + 14:
            return col, float(min(1., (q - t0 + 3) / 7, (t1 + 14 - q) / 14))
    return None


def where(v, c, p, q, i=0, mouth=0):
    """(tâm dấu ấn trên màn hình, nửa bề cao, hướng lên, hướng trước mặt, dấu ấn vẽ sẵn hoặc None)."""
    z = v.z * c.k
    up = U(p[HEAD] - p[NECK])
    up = np.array([up[0], -up[1]])
    side = np.array([-up[1], up[0]])
    side = side if side[0] * c.f(q) > 0 else -side
    body = bool(c.look.get("body_image"))
    if body:
        from .stage import expression

        own = brow(v, p, c.k, c.f(q), c.look, expression(c, i, q, mouth))
        if own:
            return np.array(own[0], float), own[1], up, side, own if own[2] is not None else None
    return np.array(v.p(*p[HEAD])) + (side * (0 if body else 13) + up * (24 if body else 22)) * z, 14 * z, up, side, None


def rays(f, fx, v, c, q, form, much=1.):
    """Tia sáng mảnh và một vòng sáng toả ra từ dấu ấn lúc nó bừng lên."""
    s = q - form["born"]
    if s < 0:
        return
    o, r, *_ = where(v, c, c.at(q), q)
    col = form["col"]
    light = tones(col)[2]
    g = much * min(1., s / 3) * (.5 + .5 * lit(form, q))
    layer = f.copy()
    for n in range(12):
        a = n * np.pi / 6 + .012 * q
        long = r * (1.6 + 1.6 * RR[n * 17 + 3][0]) * min(1., s / 7) * (1 + .12 * np.sin(q * .3 + n * 2))
        d, e = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        wide = r * (.10 if n % 2 else .06)
        poly(layer, [o + d * r * 1.25 - e * wide, o + d * (r * 1.25 + long), o + d * r * 1.25 + e * wide], light)
    cv2.addWeighted(layer, .42 * g, f, 1 - .42 * g, 0, f)
    if s < 16:
        w = 1 - s / 16
        ring = f.copy()
        cv2.circle(ring, tuple(int(k) for k in o), int(r * (1.2 + .42 * s)), light, max(1, int(r * .16 * w)), cv2.LINE_AA)
        cv2.addWeighted(ring, w, f, 1 - w, 0, f)
    circ(fx, o / 2, r * 1.5, _glow(col, .45 * g))


def mark(f, fx, v, c, p, q, form=None, i=0, mouth=0):
    """Dấu ấn phát sáng trên trán. Hình nhân vật có dấu ấn vẽ sẵn thì chính nó sáng lên.
    Đang tung chiêu thì dấu ấn ngả sang màu của chiêu; form None là chưa thức tỉnh, chỉ dấu ấn vẽ sẵn mới sáng."""
    z = v.z * c.k
    o, r, up, side, own = where(v, c, p, q, i, mouth)
    if form is None and not own:
        return
    flash, cast = lit(form, q) if form else 0., casting(c, q)
    base = form["col"] if form else own[4]
    col = tuple(a + (b - a) * cast[1] for a, b in zip(base, cast[0])) if cast else base
    on = 1. if form else cast[1] if cast else 0.
    if cast:
        flash = max(flash, .45 * cast[1])
    if own:
        crop, M, was = own[2:]
        g = (.18 + .08 * np.sin(q * .22) + .32 * min(1., flash)) * on
        big = 1 + .30 * min(1., flash)
        N = M.copy()
        N[:, :2] *= big
        N[:, 2] = o - N[:, :2] @ [crop.shape[1] / 2, crop.shape[0] / 2]
        hot = crop.copy()
        light = crop[..., :3].max(2, keepdims=True).astype(float) / max(was)  # giữ nét đậm nhạt của hình gốc, chỉ đổi màu
        hue = crop[..., :3] * (1 - on) + np.clip(light, 0, 1) * np.array(col) * on
        hot[..., :3] = np.clip(hue * (1 - g) + 255 * g, 0, 255)
        circ(fx, o / 2, r * (.75 + .5 * min(1., flash)), _glow(col, (.30 + .35 * min(1., flash)) * on))
        paste(f, hot, N)
        return
    deep, mid, light = tones(col)
    pulse = 1 + .08 * np.sin(q * .22) + .8 * min(1., flash)
    k = r / 14
    if form["icon"]:
        circ(fx, o / 2, 13 * k, _glow(col, .5))
        _icon(f, o, 17 * k * pulse, form["icon"])
        return
    for r, tone in ((14, deep), (11.5, mid), (7.5, light)):
        for shape in MARKS[form["mark"]]:
            poly(f, [o + (side * x * .85 + up * y) * r * k * pulse for x, y in shape], tone)
    circ(fx, o / 2, 11 * k, _glow(col, .55))


def around(f, fx, v, c, p, i, q, form, mouth=0):
    """Hiệu ứng thường trực quanh người khi đang ở một hình thái."""
    from .stage import quang
    el, col, k = form["el"], form["col"], c.k
    z = v.z * k
    quang(fx, np.array(v.p(*p[CHEST])) / 2, 210 * z, _glow(col, .16))
    if not form["image"] or c.look.get("body_image") and (lit(form, q) > .02 or casting(c, q)):
        mark(f, fx, v, c, p, q, form, i, mouth)
    if q < form.get("free", -1e9):  # dấu ấn mới sáng, sức mạnh chưa bung ra
        return
    if el == "lightning":
        s = [np.array(v.p(*a)) for a in p]
        for n in range(3):  # tia nhỏ chạy sát người, không trùm lên người như bị sét đánh
            seed = (i // 3) * 6 + n * 97
            r = RR[seed % 6000]
            if r[5] < .5:
                continue
            a, b = BONES[int(r[0] * len(BONES)) % len(BONES)]
            a, b = s[a], s[b]
            e = U(b - a)
            side = np.array([-e[1], e[0]]) * (1 if r[1] < .5 else -1) * z
            D.bolt(f, fx, a + (b - a) * .3 * r[2] + side * (9 + 6 * r[3]), b + side * (10 + 8 * r[4]), col, 1.5 * z, seed, .20)
    elif el == "fire":
        if c.wpn[-1][1] is None or not c.out(q) or c.riding(q):  # lửa chỉ ở vũ khí; tay không thì ở nắm đấm
            D.flame(f, fx, v, q, lambda t: c.at(t)[RH], 1.1, 15 * k, 60, 8, glow=.3, cols=tones(col))
        for n in range(9):
            r = RR[(n * 29) % 6000]
            a = (q * .02 * (.7 + r[1]) + r[0]) % 1
            circ(f, v.p(p[HIP][0] + (r[2] - .5) * 150 * k + 10 * np.sin(a * 9 + n), 20 + 300 * a * k), 4.2 * (1 - a) * z, tones(col)[2])
    elif el == "wind":
        x = p[HIP][0]
        for n in range(4):
            r = RR[n * 31 + 7]
            _swirl(f, fx, v, x, (30 + 78 * n + 14 * np.sin(q * .07 + n)) * k, (62 + 13 * n) * k, (17 + 3 * n) * k, -q * (.17 + .03 * r[0]) + n * 1.9, 2.5, col, 3.4 * z)
    elif el == "water":
        x = p[HIP][0]
        for n in range(2):
            _swirl(f, fx, v, x, (62 + 120 * n) * k, (86 - 10 * n) * k, 26 * k, -q * .10 + n * 2.6, 3.6, col, 7.5 * z, 9 * k)
        for n in range(8):
            r = RR[(n * 23 + 5) % 6000]
            a = (q * .013 * (.7 + r[1]) + r[0]) % 1
            o = v.p(x + (r[2] - .5) * 190 * k, 20 + 290 * a * k)
            g = (2.5 + 4.5 * r[3]) * np.sin(np.pi * a) * z
            circ(f, o, g, tones(col)[1])
            circ(f, (o[0] - g * .3, o[1] - g * .3), g * .4, (255, 255, 255))
    if el == "earth" or form["extra"]:
        x = p[HIP][0]
        for n in range(7):
            r = RR[(n * 41 + 3) % 6000]
            t = q * .045 + n * .9
            if np.sin(t) > .25:
                continue
            o = v.p(x + (92 + 34 * r[0]) * k * np.cos(t), (40 + 250 * r[1] + 9 * np.sin(q * .09 + n)) * k - 22 * np.sin(t) * k)
            _chip(f, np.array(o), (9 + 9 * r[2]) * z, form, n, q * .03 * (1 if n % 2 else -1))


def blade(f, fx, v, c, a, b, z, q, form):
    """Vũ khí phát sáng theo hệ; a, b là chuôi và mũi trên màn hình."""
    el, col = form["el"], form["col"]
    d = U(b - a)
    n = np.array([-d[1], d[0]])
    line(fx, a / 2 + d * 6 * z, b / 2, _glow(col, .85), 9 * z)
    if el == "lightning":
        D.bolt(f, fx, a + d * 16 * z, b, col, 2.2 * z, int(q / 2) + 11, .10)
    elif el == "fire":
        for j, s in enumerate((.35, .65, .95)):
            D.flame(f, fx, v, q, lambda t, s=s: (lambda e: e[0] + (e[1] - e[0]) * s)(c.sword(t)), .9, 13 * c.k, 80 + j, 6, glow=.3, cols=tones(col))
    elif el in ("wind", "water"):
        turns, amp = (2.2, 13) if el == "wind" else (1.3, 11)
        for s in ((0, np.pi) if el == "wind" else (0,)):
            t = np.linspace(.1, 1, 14)
            _ribbon(f, fx, [a + (b - a) * u + n * amp * z * np.sin(u * turns * 6.28 - q * .5 + s) for u in t], col, (2.2 if el == "wind" else 4) * z)
    else:
        for k in range(5):
            u = .22 + .17 * k
            _chip(f, a + (b - a) * u + n * (8 if k % 2 else -8) * z, (7 - .6 * k) * z, form, k + 20, k)


def motes(f, fx, v, c, q, g, form):
    """Đốm sáng nhỏ bay chậm về phía dấu ấn trước khi nó bừng lên; g chạy từ 0 tới 1."""
    o, r, *_ = where(v, c, c.at(q), q)
    col = form["col"]
    for n in range(26):
        k = RR[(n * 43 + 9) % 6000]
        a = (q * .022 * (.7 + .6 * k[1]) + k[0]) % 1
        t = k[2] * 6.28 + .8 * a
        at = o + np.array([np.cos(t), np.sin(t)]) * r * (1 + 7 * (1 - a) ** 1.4)
        s = r * (.05 + .09 * k[3]) * np.sin(np.pi * a) * min(1., g * 2)
        circ(f, at, s, tones(col)[2])
        circ(fx, at / 2, s * 1.6, _glow(col, .5))


def erupt(f, fx, v, o, s, i, q, c1, form):
    """Khoảnh khắc bung sức mạnh, s = số nhịp từ lúc bung (0..20)."""
    el, col, z = form["el"], form["col"], v.z
    g = 1 - s / 20
    x, y = v.p(*o)
    if el == "lightning":  # điện từ trong người toả ra ngoài rồi tan, không giáng từ trời xuống
        for k in range(8 if s < 15 else 0):
            r = RR[(k * 37 + 11) % 6000]
            a = (-.22, .06, .34, .66)[k // 2]
            d = np.array([np.cos(a) * (1 if k % 2 else -1), -np.sin(a)])  # chỉ toả sang hai bên
            near = (70 + 15 * s) * z
            D.bolt(f, fx, (x, y) + d * near, (x, y) + d * (near + (70 + 90 * r[0]) * z * g), col, 3.2 * z * g, (i // 2) * 5 + k, .20, .5)
    elif el == "fire":
        D.flame(f, fx, v, q, lambda t: (o[0] + 130 * np.sin(t * 5.1), 10), 9, 64, 7, 12, t0=c1 - 1, t1=c1 + 9, glow=.4, cols=tones(col))
    elif el == "wind":
        for k in range(9):
            _swirl(f, fx, v, o[0], 14 + 52 * k, (60 + 20 * k) * (.5 + s / 14), 12 + 4 * k, -q * .5 + k, 4.4, col, 7 * g * z)
    elif el == "water":
        h = 560 * np.sin(np.pi * min(1, (s + 2) / 21))
        deep, mid, light = tones(col)
        for sc, cl in ((1, mid), (.62, light), (.28, (255, 255, 255))):
            w = 105 * sc * (.5 + .5 * g)
            ys = np.linspace(0, h * (.86 + .14 * sc), 9)
            wave = lambda u, sd: sd * w * (1.15 - .5 * u / (h + 1)) + 11 * np.sin(u / 40 - q * 1.1 + sd)
            poly(f, [v.p(o[0] + wave(u, -1), u) for u in ys] + [v.p(o[0], ys[-1] + 60 * sc)] + [v.p(o[0] + wave(u, 1), u) for u in ys[::-1]], cl)
        for k in range(26):
            r = RR[(k * 19) % 6000]
            circ(f, v.p(o[0] + (r[0] - .5) * 46 * s, h * r[1] + 26 * s * r[2] - 1.1 * s * s), (4 + 9 * r[3]) * g * z, light)
    else:
        up = min(1., s / 4) * min(1., g * 2.4)
        for k in range(7):
            r = RR[(k * 37 + 2) % 6000]
            e = (k - 3) * 78 + 24 * (r[0] - .5)
            h = (110 + 130 * r[1] + 26 * abs(k - 3)) * up
            deep, mid, light = tones(tuple(a * .75 for a in col))
            tip = v.p(o[0] + e * 1.45, h)
            poly(f, [v.p(o[0] + e - 34, -8), tip, v.p(o[0] + e + 34, -8)], mid)
            poly(f, [v.p(o[0] + e + 4, -8), tip, v.p(o[0] + e + 34, -8)], deep)
            line(f, v.p(o[0] + e - 34, -8), tip, light, 3 * z)
        for k in range(16):
            r = RR[(k * 23 + 8) % 6000]
            _chip(f, np.array(v.p(o[0] + (r[0] - .5) * 52 * s, 30 + (18 + 24 * r[1]) * s - 1.6 * s * s)), (7 + 11 * r[2]) * z * min(1, g * 2), form, k, s * .3)
    if form["extra"]:
        for k in range(14):
            r = RR[(k * 23 + 8) % 6000]
            _chip(f, v.p(o[0] + (r[0] - .5) * 56 * s, 30 + (18 + 24 * r[1]) * s - 1.6 * s * s), (10 + 12 * r[2]) * z * min(1, g * 2), form, k, s * .3)


def along(f, fx, v, a, b, i, q, form):
    """Chi tiết riêng của hệ bay dọc theo luồng chưởng từ a tới b (toạ độ cảnh)."""
    el, col, z = form["el"], form["col"], v.z
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    L = np.linalg.norm(d)
    if L < 40:
        return
    n = np.array([-d[1], d[0]]) / L
    if el == "lightning":
        for k in range(4):
            sd = n * (k - 1.5) * 46
            D.bolt(f, fx, v.p(*(a + sd * .3)), v.p(*(b + sd)), col, 4 * z, (i // 2) * 7 + k, .06)
    elif el == "fire":
        for k in range(int(L / 90)):
            r = RR[(k * 7 + 3) % 6000]
            D.flame(f, fx, v, q, lambda t, k=k, r=r: a + d * ((k * 90 + 16 * t) % L) / L + n * 50 * (r[0] - .3), .7, 34, 100 + k, 8, glow=.25, cols=tones(col))
    elif el in ("wind", "water"):
        for s in range(3 if el == "wind" else 2):
            u = np.linspace(0, 1, max(10, int(L / 22)))
            _ribbon(f, fx, [v.p(*(a + d * t + n * (74 if el == "wind" else 62) * min(1, t * 5 + .1) * np.sin(t * L / 70 - q * .75 + s * 6.28 / 3))) for t in u], col, (7 if el == "wind" else 11) * z)
    for k in range(int(L / (55 if el == "earth" else 80))):
        r = RR[(k * 13 + 4) % 6000]
        u = (r[0] + q * .035 * (.8 + .5 * r[1])) % 1
        o = np.array(v.p(*(a + d * u + n * 150 * (r[2] - .5))))
        if el == "earth" or form["extra"]:
            _chip(f, o, (13 + 20 * r[3]) * z, form, k, q * .25 + k)
        elif el == "water":
            circ(f, o, (4 + 8 * r[3]) * z, tones(col)[2])
