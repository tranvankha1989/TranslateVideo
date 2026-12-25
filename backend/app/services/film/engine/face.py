"""Khuôn mặt cử động được: ghép mắt và miệng từ các nét mặt đã vẽ, khép mở dần, xoay nhẹ như khối cầu."""
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np

R = 120          # bán kính sọ trên khung vẽ chung
EYES, MOUTH = (-.62, .30), (.30, .84)  # dải cao của mắt và miệng, tính theo bán kính sọ từ tâm


class Look(NamedTuple):
    """Một nét mặt cần vẽ. lid: 1 mắt mở hẳn, 0 khép; lips: (rộng, cao) của miệng;
    turn: mặt quay (ngang, dọc); shut: hình nhắm mắt, dùng lúc mí đang hạ."""
    eyes: str
    mouth: str
    lid: float = 1.0
    lips: tuple = (1.0, 1.0)
    turn: tuple = (0.0, 0.0)
    shut: str = ""


def _soft(img):
    """Nhân sẵn độ trong suốt để nội suy không lem viền."""
    f = img.astype(np.float32)
    f[..., :3] *= f[..., 3:] / 255
    return f


class Rig:
    """Các nét mặt của một nhân vật đặt chồng khít lên nhau trên cùng một khung."""

    def __init__(s, faces: tuple, load, skull):
        first = load(faces[0])
        (c, r), h, w = skull(first), *first.shape[:2]
        g = R / r
        s.size = (int(w * g) + 40, int(h * g) + 40)
        s.c = c * g + 20
        s.back = np.array([[1 / g, 0, -20 / g], [0, 1 / g, -20 / g], [0, 0, 1]])  # khung chung -> hình nét mặt đầu tiên
        s.img, base = {}, None
        for path in faces:
            pic = load(path)
            c2, r2 = skull(pic)
            k = R / r2
            M = np.float32([[k, 0, s.c[0] - k * c2[0]], [0, k, s.c[1] - k * c2[1]]])
            f = cv2.warpAffine(_soft(pic), M, s.size, flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)
            if base is None:
                base = f
            else:
                f = s._settle(base, f)
            s.img[path] = f
        s.x0, s.y0 = max(0, int(s.c[0] - R * 1.05)), max(0, int(s.c[1] - R * 1.05))
        s.x1, s.y1 = int(s.c[0] + R * 1.05), int(s.c[1] + R * 1.05)  # chỉ vùng mặt mới cử động, tóc và nón để nguyên
        s.roi = {k: f[s.y0:s.y1, s.x0:s.x1] for k, f in s.img.items()}
        base = s.roi[faces[0]]
        h, w = base.shape[:2]
        s.Y, s.X = np.mgrid[0:h, 0:w].astype(np.float32)
        s.u, s.v = (s.X + s.x0 - s.c[0]) / R, (s.Y + s.y0 - s.c[1]) / R
        rho = np.hypot(s.u, s.v)
        s.disc = np.clip((.95 - rho) / .08, 0, 1)
        s.ball = np.clip(1 - (rho / .94) ** 2, 0, 1)
        hits = {"eyes": {}, "mouth": {}}
        for path, f in s.roi.items():
            d = np.abs(f[..., :3] - base[..., :3]).max(2) * (rho < .88)
            for name, (lo, hi) in (("eyes", EYES), ("mouth", MOUTH)):
                m = ((d > 40) & (s.v > lo) & (s.v < hi)).astype(np.uint8)
                hits[name][path] = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        s.eyes = s._zone(sum(hits["eyes"].values()), False)
        lips = s._zone(sum(hits["mouth"].values()), True)
        s.mouth, s.lip = lips, {}
        if lips is None:
            return
        # da trơn chỗ miệng, để miệng co giãn mà không kéo theo da
        gap = cv2.dilate((lips[1] > 0).astype(np.uint8), np.ones((9, 9), np.uint8))
        s.gap = cv2.GaussianBlur(gap.astype(np.float32), (0, 0), 1.6)[..., None]
        for path, f in s.roi.items():
            skin = f.copy()
            skin[..., :3] = cv2.inpaint(np.clip(f[..., :3], 0, 255).astype(np.uint8), gap, 5, cv2.INPAINT_TELEA)
            d = np.abs(f[..., :3] - skin[..., :3]).max(2)
            ink = cv2.dilate((d > 30).astype(np.uint8), np.ones((3, 3), np.uint8)) * gap
            ys, xs = np.where((d > 30) & (gap > 0))
            box = tuple(float(np.percentile(q, p)) for q in (xs, ys) for p in (1, 99)) if len(xs) > 20 else None
            ink = cv2.GaussianBlur(ink.astype(np.float32), (0, 0), .9)[..., None]
            s.lip[path] = skin, np.dstack([f[..., :3] * ink, ink * 255]), box

    def _zone(s, count, one):
        """(khung x0,x1,y0,y1, mặt nạ) của chỗ hay đổi giữa các nét mặt; one = chỉ lấy mảng lớn nhất."""
        m = cv2.morphologyEx((count > 0).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        if n < 2:
            return None
        big = 1 + st[1:, 4].argmax()
        if one:
            m = (lab == big).astype(np.uint8)
        else:
            m = (np.isin(lab, [k for k in range(1, n) if st[k, 4] > st[big, 4] * .12])).astype(np.uint8)
        x, y, w, h = cv2.boundingRect(m)
        return ((x, x + w, y, y + h), m) if w > 6 and h > 3 else None

    def _settle(s, base, f):
        """Dịch cho khít hẳn: tâm sọ đo từ bóng hình còn lệch vài điểm ảnh."""
        a, b = (cv2.resize(cv2.cvtColor(x[..., :3], cv2.COLOR_BGR2GRAY), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) for x in (base, f))
        M = np.eye(2, 3, dtype=np.float32)
        try:
            _, M = cv2.findTransformECC(a, b, M, cv2.MOTION_EUCLIDEAN, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 1e-4), None, 5)
        except cv2.error:
            return f
        if abs(M[0, 2]) + abs(M[1, 2]) > 24 or abs(M[1, 0]) > .12:
            return f
        M = M.copy()
        M[:, 2] *= 2
        return cv2.warpAffine(f, M, s.size, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)

    def _over(s, zone, a, b, line=None):
        """Đặt vùng `zone` của hình b lên hình a; line = chỉ phần nằm trên vạch này."""
        (x0, x1, y0, y1), m = zone
        w = cv2.GaussianBlur(cv2.dilate(m, np.ones((11, 11), np.uint8)).astype(np.float32), (0, 0), 2.5) * s.disc
        if line is not None:
            w = w * np.clip((line - s.Y) / 3 + .5, 0, 1)
        w = w[..., None]
        return a * (1 - w) + b * w

    def draw(s, look: Look) -> np.ndarray:
        """Hình BGRA trên khung chung."""
        out = s.roi[look.eyes]
        if look.lid < 1 and look.shut and s.eyes:  # mí mắt hạ từ trên xuống: phần trên lấy của hình nhắm mắt
            x0, x1, y0, y1 = s.eyes[0]
            out = s._over(s.eyes, out, s.roi[look.shut], None if look.lid <= .02 else y0 + (y1 - y0) * (1.05 - .8 * look.lid))
        if s.mouth and (look.mouth != look.eyes or look.lips != (1.0, 1.0)):
            skin, ink, box = s.lip[look.mouth]
            plate = s.lip[look.eyes][0]
            out = out * (1 - s.gap) + plate * s.gap
            if box:
                (x0, x1, y0, y1), (sx, sy) = box, look.lips
                cx, cy = (x0 + x1) / 2, y0 + (y1 - y0) * .3
                M = np.float32([[sx, 0, cx * (1 - sx)], [0, sy, cy * (1 - sy)]])
                ink = cv2.warpAffine(ink, M, ink.shape[1::-1], flags=cv2.INTER_AREA if min(sx, sy) < .5 else cv2.INTER_LINEAR)
            w = ink[..., 3:] / 255
            out = np.dstack([out[..., :3] * (1 - w) + ink[..., :3], out[..., 3]])
        if any(look.turn):  # mặt tròn như quả cầu: điểm giữa mặt trôi nhiều, viền đứng yên
            b = s.ball * R
            out = cv2.remap(np.asarray(out, np.float32), (s.X - look.turn[0] * b).astype(np.float32), (s.Y - look.turn[1] * b).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        full = s.img[look.eyes].copy()
        full[s.y0:s.y1, s.x0:s.x1] = out
        a = full[..., 3:]
        full[..., :3] = full[..., :3] * 255 / np.maximum(a, 1)
        return np.clip(full, 0, 255).astype(np.uint8)


@lru_cache(maxsize=24)
def rig(faces: tuple) -> Rig:
    from .puppet import _skull, clean_face

    return Rig(faces, lambda p: clean_face(Path(p)), _skull)
