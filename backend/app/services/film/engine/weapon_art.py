"""Hình vũ khí do AI vẽ: một tấm năm hàng (mặt lưỡi, cạnh lưỡi, chĩa về người xem, chĩa ra xa, vỏ) -> chọn hình theo hướng món đó đang quay và đặt đúng vào tay."""
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np

from . import arms
from .draw import U
from .puppet import decode, paste

VIEWS = ("flat", "edge", "near", "far", "sheath")
THICK = 1.4  # dày hơn tỉ lệ thật một chút cho hợp với nét đậm của người que
WIDE = 1000  # bề ngang giữ lại của mỗi hình, đủ nét cho cận cảnh


class View(NamedTuple):
    img: np.ndarray
    grip: np.ndarray   # chỗ tay nắm
    tip: np.ndarray    # mũi
    guard: float       # chắn tay nằm ở cột nào
    tassel: tuple | None
    k: float           # hình đã thu nhỏ bao nhiêu so với tấm gốc


def _axis(m):
    """Trục dọc của món: giữa phần lưỡi, tính ở nửa bên phải."""
    w = m.shape[1]
    ys = [np.flatnonzero(m[:, x]).mean() for x in range(int(w * .6), int(w * .9), 5) if m[:, x].any()]
    return float(np.median(ys))


def _view(img, name):
    k = WIDE / img.shape[1]
    img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    m = img[..., 3] > 110
    y, w = _axis(m), m.shape[1]
    if name == "sheath":
        return View(img, np.array([0., y]), np.array([w - 1., y]), 0, None, k)
    up = np.array([y - np.flatnonzero(m[:, x])[0] if m[:, x].any() else 0 for x in range(w)])  # chỉ xét nửa trên: tua treo ở nửa dưới
    guard = int(up[:int(w * .6)].argmax())
    wide = up[:guard]
    grip = guard * .56
    # tua treo cứng trong hình thì cắt đi, lúc vẽ cho nó tự buông xuống
    low = int(y + np.max(wide[:int(guard * .45)], initial=8) + 3)
    part = img[low:, :int(guard * .5)]
    hang = part[..., 3] > 110
    tassel = None
    if hang.sum() > 60:
        tassel = tuple(float(x) for x in np.median(part[hang][:, :3], 0))
        part[...] = 0
    return View(img, np.array([grip, y]), np.array([w - 1., y]), guard, tassel, k)


def split(sheet: np.ndarray) -> list[np.ndarray]:
    """Tấm hình đã bỏ nền -> từng món, trên xuống dưới."""
    solid = (sheet[..., 3] > 110).astype(np.uint8)
    n, _, stat, _ = cv2.connectedComponentsWithStats(cv2.dilate(solid, np.ones((7, 7), np.uint8)))
    big = sorted((i for i in range(1, n) if stat[i, 2] > sheet.shape[1] * .3), key=lambda i: stat[i, 1] + stat[i, 3] / 2)
    if len(big) != len(VIEWS):
        raise ValueError(f"Cần đúng 5 hình vũ khí nằm ngang, rời nhau. Trong ảnh thấy {len(big)} hình.")
    out = []
    for i in big:
        x, y, w, h = stat[i][:4]
        ys, xs = np.nonzero(solid[y:y + h, x:x + w])
        out.append(sheet[y + ys.min():y + ys.max() + 1, x + xs.min():x + xs.max() + 1].copy())
    return out


@lru_cache(maxsize=16)
def _load(path, _when):
    from .sheet import _clear
    return {n: _view(p, n) for n, p in zip(VIEWS, split(_clear(decode(np.fromfile(path, np.uint8)))))}


def of(look, kind):
    """Bộ hình của người này cho món `kind`, không có thì None."""
    path = look.get("arm_image")
    if not path or look.get("arm_kind") != kind or not Path(path).exists():
        return None
    return _load(str(path), Path(path).stat().st_mtime)


def pick(yaw, flat):
    """Đang quét ngang quanh người thì thấy cạnh lưỡi; chĩa về phía người xem hay ra xa thì dùng hình phối cảnh."""
    if flat < .5:
        return "flat"
    s = np.sin(yaw)
    return "far" if s > .5 else "near" if s < -.5 else "edge"


def _put(im, v, a, d, n, along, wide, img=None):
    """Đặt hình sao cho chỗ tay nắm nằm đúng ở a, trục hình theo d."""
    x, y = d * along, n * wide
    M = np.array([[x[0], y[0], 0], [x[1], y[1], 0]], float)
    M[:, 2] = np.asarray(a, float) - M[:, :2] @ v.grip
    img = v.img if img is None else img
    while abs(np.linalg.det(M[:, :2])) < .3 and min(img.shape[:2]) > 8:  # thu nhỏ nhiều thì hạ dần từng nửa cho khỏi răng cưa
        img = cv2.resize(img, (max(2, img.shape[1] // 2), max(2, img.shape[0] // 2)), interpolation=cv2.INTER_AREA)
        M[:, :2] *= 2
    paste(im, img, M)


def draw(im, fx, art, kind, a, b, z, side, q, view="flat", top=None, reach=None):
    """a = bàn tay, b = mũi. top = phần từ đây trở ra còn nằm trong vỏ; reach = dài thật lúc này (ngắn lại theo phối cảnh)."""
    v, main = art[view], art["flat"]
    a = np.array(a, float)
    d = U(np.array(b, float) - a)
    n = np.array([-d[1], d[0]]) * side
    unit = THICK * arms.ARMS[kind].tip * z / (main.tip[0] - main.grip[0]) * main.k / v.k
    along = arms.ARMS[kind].tip * z * (reach or 1) / (v.tip[0] - v.grip[0])
    img = v.img
    if top is not None:
        cut = int(v.grip[0] + top * z / along)
        img = img[:, :max(2, cut)]
    if v.tassel is not None:  # tua luôn buông xuống, đong đưa nhẹ
        p = arms.Pen(im, fx, a, d, z, side, q, 0)
        u = -v.grip[0] * along / z
        end = np.array([5 * np.sin(q / 6), 24.]) * z
        o = p.p(u + 2)
        for w, c in ((7, tuple(x * .35 for x in v.tassel)), (4.4, v.tassel)):
            arms.line(im, o, o + end * .3, c, w * .5 * z)
            arms.line(im, o + end * .3, o + end, c, w * z)
    _put(im, v, a, d, n, along, unit, img)


def lip(art, kind):
    """Miệng vỏ ôm sát chắn tay ở cách tay bao xa."""
    v = art["flat"]
    return (v.guard - v.grip[0]) * arms.ARMS[kind].tip / (v.tip[0] - v.grip[0]) + 6


def sheath(im, fx, art, kind, a, b, z, side, q, inside, mono=None):
    a = np.array(a, float)
    d = U(np.array(b, float) - a)
    n = np.array([-d[1], d[0]]) * side
    v, main, u = art["sheath"], art["flat"], lip(art, kind)
    unit = THICK * arms.ARMS[kind].tip * z / (main.tip[0] - main.grip[0]) * main.k / v.k
    if inside and mono is None:
        draw(im, fx, art, kind, a, b, z, side, q, top=u)
    img = v.img
    if mono is not None:
        img = img.copy()
        img[..., :3] = mono
    _put(im, v, a + d * (u - 4) * z, d, n, (arms.ARMS[kind].tip - u + 14) * z / v.tip[0], unit, img)
