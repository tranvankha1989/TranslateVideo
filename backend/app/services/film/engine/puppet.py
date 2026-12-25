"""Hình vẽ toàn thân của người dùng -> con rối: cắt theo khớp rồi gắn từng mảnh vào xương đang chuyển động."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .draw import Ht, W
from .motion import HEAD, HIP, LE, LF, LH, LK, NECK, RE, RF, RH, RK
from .weather import blow

# Điểm khớp người dùng đánh dấu trên hình (toạ độ 0..1). "a" = tay/chân gần người xem, "b" = phía xa.
JOINTS = ["head", "neck", "hip", "shoulder_a", "elbow_a", "hand_a", "shoulder_b", "elbow_b", "hand_b",
          "hip_a", "knee_a", "foot_a", "hip_b", "knee_b", "foot_b"]
DEFAULT_JOINTS = {
    "head": (.5, .04), "neck": (.5, .22), "hip": (.5, .52),
    "shoulder_a": (.40, .25), "elbow_a": (.28, .38), "hand_a": (.18, .51),
    "shoulder_b": (.60, .25), "elbow_b": (.72, .38), "hand_b": (.82, .51),
    "hip_a": (.45, .54), "knee_a": (.42, .74), "foot_a": (.40, .96),
    "hip_b": (.55, .54), "knee_b": (.58, .74), "foot_b": (.60, .96),
}
# (tên, khớp đầu, khớp cuối trên hình) theo thứ tự vẽ: xa trước, gần sau
BONES = [
    ("arm_b1", "shoulder_b", "elbow_b"), ("arm_b2", "elbow_b", "hand_b"),
    ("leg_b1", "hip_b", "knee_b"), ("leg_b2", "knee_b", "foot_b"),
    ("leg_a1", "hip_a", "knee_a"), ("leg_a2", "knee_a", "foot_a"),
    ("body", "neck", "hip"), ("head", "neck", "head"),
    ("arm_a1", "shoulder_a", "elbow_a"), ("arm_a2", "elbow_a", "hand_a"),
]
SIZE = 900


def decode(data: np.ndarray) -> np.ndarray:
    img = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError("Không đọc được hình.")
    if img.dtype != np.uint8:
        img = (img / 257).astype(np.uint8)
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    return img


def read_rgba(path: Path, keep=False) -> np.ndarray:
    img = decode(np.fromfile(str(path), np.uint8))
    if img.shape[2] == 4 and (img[..., 3] < 250).any():  # ảnh chụp màn hình có kênh trong suốt nhưng nền vẫn đặc
        return img
    img = img[..., :3].copy()
    return np.dstack([img, np.full(img.shape[:2], 255, np.uint8) if keep else _cut_out(img)])


def _cut_out(img: np.ndarray) -> np.ndarray:
    """Hình không có nền trong suốt: tô loang từ viền để bỏ nền đơn sắc (giấy trắng, xanh…)."""
    h, w = img.shape[:2]
    mask = np.zeros((h + 2, w + 2), np.uint8)
    src = img.copy()
    seeds = [(x, y) for x in range(0, w, max(1, w // 24)) for y in (0, h - 1)] + [(x, y) for y in range(0, h, max(1, h // 24)) for x in (0, w - 1)]
    for s in seeds:
        if not mask[s[1] + 1, s[0] + 1]:
            # so với màu nền tại điểm bắt đầu, không so với điểm kề, để không loang dần vào trong hình
            cv2.floodFill(src, mask, s, 0, (28,) * 3, (28,) * 3, 4 | (255 << 8) | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE)
    alpha = 255 - mask[1:-1, 1:-1]
    alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8))
    return cv2.GaussianBlur(alpha, (0, 0), .8)


def _picture(src) -> np.ndarray:
    """src là đường dẫn hình, hoặc (hình thức tỉnh, hình thường, màu): đổi phần khác nhau giữa hai hình sang màu đó."""
    if isinstance(src, str):
        return read_rgba(Path(src))
    awake, normal, col = src
    img, old = read_rgba(Path(awake)), read_rgba(Path(normal))
    if old.shape != img.shape:
        old = cv2.resize(old, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_AREA)
    px = img[..., :3].astype(np.float32)
    diff = np.abs(px - old[..., :3]).max(2) * (img[..., 3] > 0)
    w = np.clip((cv2.GaussianBlur(diff, (0, 0), 1.2) - 10) / 30, 0, 1)[..., None]
    top = px.max(2, keepdims=True)
    sat = 1 - px.min(2, keepdims=True) / (top + 1e-6)
    tint = np.array(col, np.float32) / max(col)
    img[..., :3] = np.clip(px * (1 - w) + top * (1 - sat * (1 - tint)) * w, 0, 255).astype(np.uint8)
    return img


def save_clean_png(src: bytes, dest: Path, keep=False) -> tuple[int, int]:
    """Chuẩn hoá hình tải lên: bỏ nền (trừ khi keep), cắt sát, thu nhỏ, lưu PNG trong suốt."""
    tmp = dest.with_suffix(".src")
    tmp.write_bytes(src)
    try:
        img = read_rgba(tmp, keep)
    finally:
        tmp.unlink(missing_ok=True)
    ys, xs = np.where(img[..., 3] > 20)
    if len(xs) < 50:
        raise ValueError("Hình trống hoặc nền không tách được. Hãy dùng hình PNG nền trong suốt.")
    img = img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    k = SIZE / max(img.shape[:2])
    if k < 1:
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise ValueError("Không lưu được hình.")
    dest.write_bytes(buf.tobytes())
    return img.shape[1], img.shape[0]


@lru_cache(maxsize=16)
def _pieces(src, joints: tuple, cape=None):
    img = _picture(src)
    h, w = img.shape[:2]
    J = {k: np.array([x * w, y * h]) for k, (x, y) in {**DEFAULT_JOINTS, **dict(joints)}.items()}
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = []
    for name, a, b in BONES:
        p, q = J[a], J[b]
        d = q - p
        t = np.clip(((X - p[0]) * d[0] + (Y - p[1]) * d[1]) / (d @ d + 1e-6), 0, 1)
        r = np.hypot(X - p[0] - t * d[0], Y - p[1] - t * d[1])
        dist.append(r * {"body": .55, "head": .5}.get(name, 1.0))  # thân và đầu rộng hơn tay chân
    dist = np.stack(dist)
    owner = dist.argmin(0)
    size = np.linalg.norm(J["head"] - (J["foot_a"] + J["foot_b"]) / 2)
    out = {}
    for i, (name, a, b) in enumerate(BONES):
        m = (owner == i).astype(np.uint8) * 255
        if cape is not None and name != "head":
            m[_is_cape(img, dist[i], J[a], J[b], name, size, cape)] = 0
        # chờm qua mảnh kề một chút quanh khớp để không hở khi gập
        for j in (a, b):
            near = np.hypot(X - J[j][0], Y - J[j][1]) < size * (.030 if name not in ("body", "head") else .02)
            m[near] = 255
        if cape is not None and name != "head":  # vụn áo choàng còn sót: chỉ giữ mảng lớn nhất
            _, lab, stat, _ = cv2.connectedComponentsWithStats((np.minimum(m, img[..., 3]) > 60).astype(np.uint8))
            if len(stat) > 2:
                m[(lab > 0) & (lab != 1 + stat[1:, cv2.CC_STAT_AREA].argmax())] = 0
        m = np.minimum(m, img[..., 3])
        ys, xs = np.where(m > 0)
        if not len(xs):
            continue
        x0, y0, x1, y1 = max(0, xs.min() - 2), max(0, ys.min() - 2), xs.max() + 3, ys.max() + 3
        piece = np.dstack([img[y0:y1, x0:x1, :3], cv2.GaussianBlur(m, (0, 0), .7)[y0:y1, x0:x1]])
        out[name] = (piece, J[a] - [x0, y0], J[b] - [x0, y0])
    return out, size


def _is_cape(img, r, p, q, name, size, cape):
    """Điểm ảnh thuộc áo choàng vẽ sẵn trong hình (app tự vẽ áo choàng khác, bay theo chuyển động)."""
    limit = size * {"body": .060, "arm": .045, "leg": .060}[name[:3] if name != "body" else name]
    line = np.zeros(img.shape[:2], np.uint8)
    u, v = p + (q - p) * .25, p + (q - p) * .8
    cv2.line(line, tuple(int(k) for k in u), tuple(int(k) for k in v), 255, max(2, int(size * .015)))
    core = img[(line > 0) & (img[..., 3] > 200)][:, :3].astype(np.float32)
    far = r > limit
    if not len(core):
        return far
    px = img[..., :3].astype(np.float32)
    skin = np.linalg.norm(px - np.median(core, 0), axis=2)
    cloth = np.linalg.norm(px - np.array(cape, np.float32), axis=2)
    collar = np.hypot(*(np.mgrid[0:img.shape[0], 0:img.shape[1]] - p[::-1, None, None])) < size * .11 if name == "body" else False
    return (far | ((cloth < skin) & (r > limit * .4))) & ~np.asarray(collar)


def paste(im, piece, M):
    h, w = piece.shape[:2]
    c = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], float) @ M.T
    x0, y0 = np.floor(c.min(0)).astype(int) - 1
    x1, y1 = np.ceil(c.max(0)).astype(int) + 1
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(Ht, y1)
    if x1 <= x0 or y1 <= y0:
        return
    N = M.copy()
    N[:, 2] -= [x0, y0]
    q = cv2.warpAffine(piece, N, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = q[..., 3:].astype(np.float32) / 255
    im[y0:y1, x0:x1] = (im[y0:y1, x0:x1] * (1 - a) + q[..., :3] * a).astype(np.uint8)


def _skull(piece) -> tuple[np.ndarray, float]:
    """Tâm và bán kính vòng tròn lớn nhất nằm trọn trong hình cái đầu, để khớp hai cái đầu với nhau."""
    m = cv2.copyMakeBorder((piece[..., 3] > 110).astype(np.uint8), 1, 1, 1, 1, cv2.BORDER_CONSTANT)
    _, r, _, at = cv2.minMaxLoc(cv2.distanceTransform(m, cv2.DIST_L2, 5))
    return np.array(at, float) - 1, r


@lru_cache(maxsize=64)
def _face(path, src, joints, cape):
    """(khuôn mặt, phép đặt nó vào chỗ cái đầu của hình toàn thân, phần dưới cằm giữ lại của đầu cũ)."""
    head = _pieces(src, joints, cape)[0]["head"][0]
    face = read_rgba(Path(path))
    (c, r), (c2, r2) = _skull(head), _skull(face)
    g = r / max(r2, 1)
    under = head.copy()
    under[:max(0, int(c[1] + r * .7)), :, 3] = 0  # cổ, tóc dài xoã dưới cằm
    return face, np.array([[g, 0, c[0] - g * c2[0]], [0, g, c[1] - g * c2[1]], [0, 0, 1]]), under


@lru_cache(maxsize=48)
def _roomy(which, face, path, joints, cape):
    """Hình đầu (head), khuôn mặt (face) hay phần dưới cằm (under) thêm lề trống cho tóc bay ra: (hình, tâm sọ, bán kính, bề rộng lề)."""
    head = _pieces(path, joints, cape)[0]["head"][0]
    img = head if which == "head" else _face(face, path, joints, cape)[0 if which == "face" else 2]
    c, r = _skull(head if which == "under" else img)
    m = int(r * .9)
    return cv2.copyMakeBorder(img, m, m, m, m, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0)), c + m, r, m


def _windy(which, face, path, joints, cape, facing, i):
    img, c, r, m = _roomy(which, face, path, joints, cape)
    return blow(img, c, r, -facing, i), np.array([[1, 0, -m], [0, 1, -m], [0, 0, 1.]])


def draw_puppet(im, v, p, k, facing, path, joints, flat=None, cape=None, face=None, wind=None):
    """Vẽ con rối theo tư thế p. flat = màu đặc (khung va chạm, tàn ảnh). face = hình nét mặt thay cho cái đầu. wind = số khung hình khi trời có gió."""
    joints = tuple(sorted((a, tuple(b)) for a, b in (joints or {}).items()))
    pieces, size = _pieces(path, joints, cape)
    q = np.array([v.p(*a) for a in p])
    up = q[NECK] - q[HIP]
    sh = q[NECK] - up * .10
    top = q[HEAD] + (q[HEAD] - q[NECK]) * .85
    D = {
        "arm_b1": (sh, q[LE]), "arm_b2": (q[LE], q[LH]), "leg_b1": (q[HIP], q[LK]), "leg_b2": (q[LK], q[LF]),
        "leg_a1": (q[HIP], q[RK]), "leg_a2": (q[RK], q[RF]), "body": (q[NECK], q[HIP]), "head": (q[NECK], top),
        "arm_a1": (sh, q[RE]), "arm_a2": (q[RE], q[RH]),
    }
    g = 335 * k * v.z / size
    for name, *_ in BONES:
        if name not in pieces:
            continue
        piece, a, b = pieces[name]
        A, B = D[name]
        e, f = b - a, B - A
        le, lf = np.linalg.norm(e) + 1e-6, np.linalg.norm(f) + 1e-6
        ue, uf = e / le, f / lf
        ne, nf = np.array([-ue[1], ue[0]]), np.array([-uf[1], uf[0]]) * facing
        L = np.outer(uf, ue) * (lf / le if name != "head" else (g * .5 + lf / le * .5)) + np.outer(nf, ne) * g
        M = np.column_stack([L, A - L @ a])
        if flat is not None:
            piece = piece.copy()
            piece[..., :3] = flat
        elif face and name == "head":
            img, put, piece = _face(face, path, joints, cape)
            if wind is not None:
                under, room = _windy("under", face, path, joints, cape, facing, wind)
                paste(im, under, M @ room)
                piece, room = _windy("face", face, path, joints, cape, facing, wind)
                M = M @ put @ room
            else:
                paste(im, piece, M)
                piece, M = img, M @ put
        elif wind is not None and name == "head":
            piece, room = _windy("head", None, path, joints, cape, facing, wind)
            M = M @ room
        paste(im, piece, M)


@lru_cache(maxsize=16)
def head_image(src):
    return _picture(src)


def draw_head(im, path, centre, radius, up, facing):
    """Gắn ảnh khuôn mặt vào đầu; up = hướng lên của đầu trên màn hình."""
    img = head_image(path)
    h, w = img.shape[:2]
    g = 2.5 * radius / max(h, w)
    u = np.asarray(up, float) / (np.linalg.norm(up) + 1e-6)
    right = np.array([-u[1], u[0]])
    L = np.column_stack([right * g * facing, -u * g])
    paste(im, img, np.column_stack([L, np.asarray(centre, float) - L @ np.array([w / 2, h / 2])]))
