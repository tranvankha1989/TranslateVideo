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
KINDS = tuple(k for k in arms.SHEATH if k not in arms.LIMP)  # món có chuôi, chắn tay và vỏ; nhuyễn kiếm phải uốn được nên app tự vẽ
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
    # chắn tay: chỗ nhô hẳn lên đầu tiên sau chuôi. Đao bản rộng thì lưỡi còn cao hơn chắn tay, nên không lấy chỗ cao nhất cả món
    thin = np.median(up[int(w * .06):int(w * .16)])
    out = np.flatnonzero(up[int(w * .1):int(w * .6)] > 1.5 * thin + 2)
    first = int(w * .1) + int(out[0]) if len(out) else 0
    guard = first + int(up[first:first + max(2, int(w * .05))].argmax()) if first else int(up[:int(w * .6)].argmax())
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


def shape(kind) -> str:
    """Món này cần loại hình nào: sheet = năm góc nhìn, bow = cánh cung dựng đứng, float = món lơ lửng, long = một hình nằm ngang."""
    use = arms.ARMS[kind].use
    return "sheet" if kind in KINDS else "bow" if use == "bow" and kind != "crossbow" else "float" if use == "palm" else "long"


def intake(data: bytes, kind) -> tuple[bytes, np.ndarray]:
    """Hình vừa thả vào -> (file để vẽ phim, hình nhỏ cho kho). Hình không dùng được thì báo ValueError bằng lời dễ hiểu."""
    from .sheet import _clear, encode, single
    how = shape(kind)
    if how != "sheet":
        img = single(data)
        h, w = img.shape[:2]
        if how == "bow":
            if h < w * 1.4:
                raise ValueError("Cây cung phải dựng đứng, bụng cung ở bên phải. Hãy nhờ AI vẽ lại đúng câu lệnh.")
            m = img[..., 3] > 110
            ends, mid = np.flatnonzero(np.vstack([m[:h // 12], m[-h // 12:]]).any(0)).mean(), np.flatnonzero(m[int(h * .42):int(h * .58)].any(0)).mean()
            img = img if mid >= ends else img[:, ::-1].copy()  # AI vẽ ngược bên thì tự lật lại
        elif how == "long" and arms.ARMS[kind].group != "amkhi" and kind != "iron_fan" and w < h * 1.5:
            raise ValueError("Vũ khí phải nằm ngang, đầu cầm bên trái, đầu đánh bên phải. Hãy nhờ AI vẽ lại đúng câu lệnh.")
        return encode(img), img
    full, icon = decode(np.frombuffer(data, np.uint8)), None
    for name, piece in zip(VIEWS, split(_clear(full))):
        if piece.shape[1] < piece.shape[0] * 1.3:
            raise ValueError("Vũ khí phải nằm ngang, chuôi bên trái, mũi bên phải. Hãy nhờ AI vẽ lại đúng câu lệnh.")
        _view(piece, name)
        icon = piece if icon is None else icon
    return encode(full), icon


@lru_cache(maxsize=24)
def _one(path, _when):
    img = decode(np.fromfile(path, np.uint8))
    rows = np.flatnonzero((img[..., 3] > 110).any(1))
    tip = lambda r: np.array([np.flatnonzero(img[r, :, 3] > 110).mean(), r], float)
    return img, tip(rows[0]), tip(rows[-1])


def _path(look, kind):
    path = (look.get("arts") or {}).get(kind) or (look.get("arm_image") if look.get("arm_kind") == kind else None)
    return path if path and Path(path).exists() else None


def of(look, kind):
    """Bộ hình năm góc của người này cho món `kind`, không có thì None."""
    path = _path(look, kind) if kind in KINDS else None
    if not path:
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
    _lay(im, v.img if img is None else img, a, v.grip, d * along, n * wide)


def _lay(im, img, a, at, x, y):
    """Điểm `at` của hình nằm ở a; x, y là hướng và độ dài của một điểm ảnh ngang, dọc."""
    M = np.array([[x[0], y[0], 0], [x[1], y[1], 0]], float)
    M[:, 2] = np.asarray(a, float) - M[:, :2] @ at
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


def _own(look, kind):
    path = _path(look, kind) if kind in arms.ARMS and shape(kind) != "sheet" else None
    return _one(str(path), Path(path).stat().st_mtime) if path else None


def show(look, im, fx, kind, a, b, z, side, q, E=0., calm=False, edge=None, back=None, nock=None, top=None, long=1., lag=None):
    """Vẽ món đang cầm: có hình riêng thì dùng hình riêng, không thì mẫu của app. Cách cầm và chuyển động luôn theo món gốc."""
    art = of(look, kind)
    if art:
        return draw(im, fx, art, kind, a, b, z, side, q, top=None if top is None else top - 14 + lip(art, kind), reach=long)
    one = _own(look, kind)
    if one is None:
        return arms.draw(im, fx, kind, a, b, z, side, q, E, calm, edge, back, nock, top, long, lag)
    img, up, low = one
    h, w = img.shape[:2]
    a, arm, how = np.array(a, float), arms.ARMS[kind], shape(kind)
    d = U(np.array(b, float) - a)
    n = np.array([-d[1], d[0]]) * side
    if how == "bow":
        k = {"short_bow": 136}.get(kind, 210) / h * z
        at, o = np.array([w - 1., h / 2]), a + d * 20 * z
        _lay(im, img, o, at, d * k, n * k)
        p = arms.Pen(im, fx, a, d, z, side, q, E)
        p.nock = None if nock is None else np.array(nock, float)
        arms._string(p, [o + d * (e[0] - at[0]) * k + n * (e[1] - at[1]) * k for e in (up, low)], arms.WHITE)
    elif how == "float":
        k = 76 / max(h, w) * z
        _lay(im, img, a - [0, (44 + 4 * np.sin(q / 10)) * z], np.array([w / 2, h / 2]), np.array([k * (side or 1), 0.]), np.array([0., k]))
    elif arm.group == "amkhi":
        _fly(im, img, a + d * 14 * z, d, n, z, q, kind)
    else:
        k = (arm.tip + arm.back) * z / w
        grip = w * arm.back / (arm.tip + arm.back)
        cut = int(max(0, grip - back * z / k)) if back and back < arm.back else 0  # chạm đất thì phần cán dưới tay khuất đi
        _lay(im, img[:, cut:], a, np.array([grip - cut, h / 2]), d * k * long, n * k)


def _fly(im, img, o, d, n, z, q, kind):
    h, w = img.shape[:2]
    k = (52 if kind == "stars" else 78) / max(h, w) * z
    if kind == "stars":  # phi tiêu xoay tròn
        t = q * .9
        d, n = d * np.cos(t) + n * np.sin(t), n * np.cos(t) - d * np.sin(t)
    _lay(im, img, o, np.array([w / 2, h / 2]), d * k, n * k)


def missile(look, pen, kind):
    """Món đang bay: ám khí có hình riêng thì đúng hình đó bay đi, còn tên và luồng sáng thì theo mẫu của app."""
    one = _own(look, kind) if arms.ARMS[kind].group == "amkhi" else None
    if one is None:
        return arms.missile(pen, kind)
    _fly(pen.im, one[0], pen.p(-20 if kind != "stars" else 0), pen.d, pen.n, pen.z, pen.q, kind)
