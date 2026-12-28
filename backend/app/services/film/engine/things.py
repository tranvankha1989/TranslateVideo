"""Đồ đạc trong cảnh: bàn, ghế, vò rượu, thùng gỗ. Đứng yên một chỗ từ đầu cảnh, có người văng trúng thì gãy vỡ, mảnh vỡ nằm lại tới hết cảnh."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import draw as D
from .draw import Ht, W

STORE = Path(__file__).resolve().parent.parent / "assets" / "things"
TALL = {"table": 118, "jar": 104, "stool": 70, "crate": 104}  # cao bao nhiêu so với người cao chừng 250
# mỗi nơi có đồ gì để va vào; nơi không có tên ở đây là chỗ trống, không tự dưng mọc ra cái bàn
PLACES = {"hall": ("table", "jar", "stool"), "village": ("jar", "crate"), "street": ("crate", "jar"), "harbor": ("crate", "jar"), "camp": ("crate", "jar")}
FALL = 1.15  # gia tốc rơi, đơn vị phim mỗi khung bình phương
COUNT = {"table": 13, "jar": 17, "stool": 8, "crate": 13}


@lru_cache(maxsize=None)
def picture(kind):
    a = cv2.imdecode(np.fromfile(str(STORE / f"{kind}.png"), np.uint8), cv2.IMREAD_UNCHANGED)
    a = a.astype(np.float32)
    a[..., :3] *= a[..., 3:] / 255  # nhân sẵn độ đục để mép không viền trắng
    return a


@lru_cache(maxsize=32)
def shards(kind, seed):
    """Cắt món đồ thành từng mảnh theo điểm gần nhất: gỗ thì mảnh dài, sành thì mảnh tròn."""
    pic = picture(kind)
    h, w = pic.shape[:2]
    rng = np.random.default_rng(seed)
    P = rng.uniform((0, 0), (w, h), (COUNT[kind], 2))
    yy, xx = np.mgrid[0:h, 0:w]
    slant = .0 if kind == "jar" else .55
    owner = np.argmin([((xx - x) * (1 if kind == "jar" else .55) + slant * (yy - y)) ** 2 + (yy - y) ** 2 for x, y in P], 0)
    out = []
    for n in range(len(P)):
        m = (owner == n) & (pic[..., 3] > 20)
        if m.sum() < 60:
            continue
        ys, xs = np.nonzero(m)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        r = rng.uniform(-1, 1, 5)
        out.append((pic[y0:y1, x0:x1] * m[y0:y1, x0:x1, None], ((x0 + x1) / 2 - w / 2, h - (y0 + y1) / 2), r))
    return out


def _paste(f, pic, M, light):
    """Dán một mảnh đã nhân độ đục vào khung, chỉ đụng tới phần nó phủ lên."""
    h, w = pic.shape[:2]
    c = M @ np.array([[0, w, w, 0], [0, 0, h, h], [1, 1, 1, 1]], float)
    x0, y0 = (int(max(0, np.floor(c[k].min()))) for k in (0, 1))
    x1, y1 = int(min(W, np.ceil(c[0].max()))), int(min(Ht, np.ceil(c[1].max())))
    if x1 <= x0 or y1 <= y0:
        return
    M = M.copy()
    M[:, 2] -= (x0, y0)
    I = cv2.warpAffine(pic, M.astype(np.float32), (x1 - x0, y1 - y0), flags=cv2.INTER_AREA if abs(M[0, 0]) < .6 else cv2.INTER_LINEAR)
    part = f[y0:y1, x0:x1]
    part[:] = np.clip(part * (1 - I[..., 3:] / 255) + I[..., :3] * light, 0, 255).astype(np.uint8)


def _place(v, x, y, s, turn=0., half=(0, 0)):
    a, b = np.array(v.p(x, y)), v.z * s
    c, d = np.cos(turn) * b, np.sin(turn) * b
    return np.array([[c, -d, a[0] - c * half[0] + d * half[1]], [d, c, a[1] - d * half[0] - c * half[1]]])


def draw(S, f, v, q):
    from .backgrounds import is_dark

    light = np.float32((.72, .62, .58) if is_dark(str(S.nen)) else (1., 1., 1.))
    for o in S.props:
        kind = o["kind"]
        pic = picture(kind)
        h, w = pic.shape[:2]
        s = TALL[kind] / h
        ground = 14  # đứng lùi sau hai người nửa bước
        a = np.array(v.p(o["x"], ground))
        D.cv2.ellipse(f, (int(a[0]), int(a[1])), (int(w * s * .46 * v.z), int(9 * v.z)), 0, 0, 360, tuple(int(c) for c in f[int(np.clip(a[1], 0, Ht - 1)), int(np.clip(a[0], 0, W - 1))] * .45), -1, cv2.LINE_AA) if q < o["t"] and -300 < a[0] < W + 300 and 0 <= a[1] < Ht else None
        if q < o["t"]:
            _paste(f, pic, _place(v, o["x"], ground, s, 0, (w / 2, h)), light)
            continue
        for part, (px, py), r in shards(kind, o["seed"]):
            ph, pw = part.shape[:2]
            low = min(ph, pw) * s * .42
            t = q - o["t"]
            vx, vy = o["way"] * (5.5 + 5 * abs(r[0])) + 3.4 * r[1], 5 + 9 * abs(r[2]) + py * s * .035
            y0 = py * s
            land = (vy + np.sqrt(vy * vy + 2 * FALL * max(0., y0 - low))) / FALL
            u = min(t, land)
            slide = 0 if t < land else (1 - np.exp(-(t - land) / 5)) * vx * 3.2  # chạm đất còn trượt một chút rồi nằm yên
            y = max(low, y0 + vy * u - FALL * u * u / 2) + (0 if t < land else 7 * abs(np.sin((t - land) * .45)) * np.exp(-(t - land) / 4))
            flat = round((r[3] * .2 * land) / np.pi) * np.pi + (np.pi / 2 if ph > pw else 0)
            turn = r[3] * .2 * u if t < land else r[3] * .2 * land + (flat - r[3] * .2 * land) * (1 - np.exp(-(t - land) / 4))
            _paste(f, part, _place(v, o["x"] + px * s + vx * u + slide, ground + y + 10 * r[4], s, turn, (pw / 2, ph / 2)), light)
