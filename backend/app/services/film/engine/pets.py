"""Thú cưng đi theo chủ: chạy dưới đất, bay bên cạnh hoặc đậu trên vai. Hình do người dùng nhờ AI vẽ, quay mặt sang phải."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .draw import bgr
from .motion import HEAD, NECK
from .puppet import decode, paste

TALL = {"run": .36, "fly": .30, "shoulder": .27}  # cao bằng mấy phần người chủ
BACK = {"run": 150, "fly": 105, "shoulder": 20}   # đứng sau lưng chủ bao xa


@lru_cache(maxsize=12)
def _load(path, _when):
    return decode(np.fromfile(path, np.uint8))


def setup(c, CLK):
    """Tính trước đường đi cho cả cảnh: thú theo sau chủ trễ một nhịp, chạy thì nhún, đứng yên thì thở."""
    pet = c.look.get("pet")
    c.pet = None
    if not pet or not len(CLK):
        return
    way, k = pet["way"], c.k
    size = float(np.median([c.at(q)[HEAD][1] for q in CLK[::max(1, len(CLK) // 12)]])) * TALL[way] * pet["size"]
    x = y = None
    face, run, rows = 1, 0., []
    for i, q in enumerate(CLK):
        p, f = c.at(q), c.f(q)
        tx = p[NECK][0] - f * BACK[way] * k
        ty = 0. if way == "run" else p[HEAD][1] + 42 * k if way == "fly" else p[NECK][1] - 14 * k
        if x is None or abs(tx - x) > 700 or way == "shoulder":  # chuyển chỗ đột ngột thì theo ngay, không trôi ngang màn hình
            nx, ny = tx, ty
        else:
            step = np.clip((tx - x) * .11, -26 * k, 26 * k)
            nx, ny = x + (step if abs(tx - x) > 14 * k else 0), y + (ty - y) * .12
        v = 0. if x is None else nx - x
        x, y = nx, ny
        face = (1 if v > 0 else -1) if way != "shoulder" and abs(v) > 3 * k else f
        run += abs(v)
        hop = abs(np.sin(run / (34 * k))) * min(1., abs(v) / (7 * k)) * 20 * k if way == "run" else 9 * k * np.sin(i / 11) if way == "fly" else 0
        lean = float(np.clip(v / (60 * k), -.3, .3)) * (1 if way == "fly" else .35)
        rows.append((x, y + hop, face, lean, 1 + .018 * np.sin(i / 14)))
    c.pet = (pet["image"], way, size, rows)


def draw(f, v, c, i, front):
    """Con đậu vai vẽ trước người (front) kẻo bị đầu chủ che mất; con chạy, con bay vẽ sau lưng."""
    if not getattr(c, "pet", None):
        return
    path, way, size, rows = c.pet
    if front != (way == "shoulder") or not Path(path).is_file():
        return
    img = _load(path, Path(path).stat().st_mtime)
    x, y, face, lean, breath = rows[min(i, len(rows) - 1)]
    h, w = img.shape[:2]
    k = size / h * v.z
    if w * k > size * 1.9 * v.z:  # con dài như rồng, rắn thì tính theo bề ngang
        k = size * 1.9 / w * v.z
    o = np.array(v.p(x, y))
    if way == "run":
        s = np.array(v.p(x, -2)).astype(int)
        r = (max(2, int(w * k * .42)), max(1, int(9 * v.z)))
        a, b = np.maximum(s - r, 0), s + r
        part = f[a[1]:max(a[1], b[1]), a[0]:max(a[0], b[0])]
        if part.size:
            dark = part.copy()
            cv2.ellipse(dark, tuple(int(n) for n in s - a), r, 0, 0, 360, bgr(24, 20, 44), -1, 16)
            cv2.addWeighted(dark, .38, part, .62, 0, part)
    while k < .5 and min(img.shape[:2]) > 16:
        img, k = cv2.resize(img, (img.shape[1] // 2, img.shape[0] // 2), interpolation=cv2.INTER_AREA), k * 2
    h, w = img.shape[:2]
    c0, s0 = np.cos(lean), np.sin(lean)
    ax, ay = np.array([c0 * face, s0]) * k, np.array([-s0, c0]) * k * breath
    foot = np.array([w * (.72 if way == "shoulder" else .5), h * (.5 if way == "fly" else 1)])  # đậu vai thì cả con nằm sau gáy, không che mặt chủ
    paste(f, img, np.column_stack([ax, ay, o - ax * foot[0] - ay * foot[1]]))
