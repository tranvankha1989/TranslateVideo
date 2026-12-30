"""Hình vẽ toàn thân của người dùng -> con rối: cắt theo khớp rồi gắn từng mảnh vào xương đang chuyển động."""
import copy
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import hands
from .draw import Ht, W
from .motion import HEAD, HIP, LE, LF, LH, LK, LT, NECK, RE, RF, RH, RK, RT
from .weather import blow

# Điểm khớp người dùng đánh dấu trên hình (toạ độ 0..1). "a" = tay/chân gần người xem, "b" = phía xa.
JOINTS = ["head", "neck", "waist", "hip", "shoulder_a", "elbow_a", "hand_a", "shoulder_b", "elbow_b", "hand_b",
          "hip_a", "knee_a", "foot_a", "hip_b", "knee_b", "foot_b"]
DEFAULT_JOINTS = {
    "head": (.5, .04), "neck": (.5, .22), "waist": (.5, .37), "hip": (.5, .52),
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


def _owners(img, J):
    """Mỗi điểm ảnh thuộc xương nào gần nhất: (số thứ tự xương, khoảng cách tới từng xương)."""
    h, w = img.shape[:2]
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = []
    for name, a, b in BONES:
        p, q = J[a], J[b]
        d = q - p
        t = np.clip(((X - p[0]) * d[0] + (Y - p[1]) * d[1]) / (d @ d + 1e-6), 0, 1)
        r = np.hypot(X - p[0] - t * d[0], Y - p[1] - t * d[1])
        dist.append(r * {"body": .55, "head": .5}.get(name, 1.0))  # thân và đầu rộng hơn tay chân
    own, top = np.stack(dist).argmin(0), len(BONES) - 3
    solid = img[..., 3] > 60
    for i, (name, a, b) in enumerate(BONES):  # dải băng, đuôi tóc bay sang vùng của tay: không dính vào xương tay thì trả về cho đầu
        if name == "head":
            continue
        n, lab = cv2.connectedComponents(((own == i) & solid).astype(np.uint8))
        bone = np.zeros((h, w), np.uint8)
        cv2.line(bone, tuple(int(k) for k in J[a]), tuple(int(k) for k in J[b]), 1, 5)
        keep = set(np.unique(lab[bone > 0]))
        near = set(np.unique(lab[cv2.dilate(((own == top) & solid).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0]))
        for k in (near - keep) - {0}:
            own[lab == k] = top
    return own


def settle(alpha: np.ndarray, joints: dict) -> dict:
    """Chỉnh lại các khớp do app tự đoán: vai về giữa gốc tay áo (đừng sát cổ), hông về đúng tầm khi áo dài che mất.

    Người dùng đã tự kéo hai vai thì hai vai không còn nằm đúng chỗ app đoán: giữ nguyên ý họ."""
    h, w = alpha.shape
    J = {k: np.array([x * w, y * h], float) for k, (x, y) in {**DEFAULT_JOINTS, **joints}.items()}
    N = J["neck"].copy()
    if any(abs(J[f"shoulder_{x}"][0] - N[0] - s * h * .055) > 2.5 or abs(J[f"shoulder_{x}"][1] - N[1] - h * .035) > 2.5 for x, s in (("a", -1), ("b", 1))):
        return joints
    solid = alpha > 110
    floor = (J["foot_a"][1] + J["foot_b"][1]) / 2
    L = max(floor - N[1], h * .3)
    wide = []  # mũ trùm che cằm thì app chấm cổ xuống tận ngực: cổ thật ở hàng hẹp nhất phía trên bờ vai
    for y in range(int(N[1] - .06 * L), int(N[1] + .02 * L)):
        on = solid[y, :int(N[0]) + 1][::-1], solid[y, int(N[0]):]
        wide.append((sum(int(np.argmin(np.append(o, False))) for o in on), y))
    if wide and min(wide)[1] < N[1] - .02 * L:
        N[1] = min(wide)[1]
        J["neck"] = N.copy()
        L = max(floor - N[1], h * .3)
    if not .46 < (J["hip"][1] - N[1]) / L < .60:
        J["hip"][1] = N[1] + .54 * L
        for x, s in (("a", -1), ("b", 1)):
            J[f"hip_{x}"] = J["hip"] + [s * h * .03, h * .015]
            y = int(N[1] + .78 * L)
            on = np.flatnonzero(solid[y])
            on = on[((on - N[0]) * s > 0) & (np.abs(on - J[f"foot_{x}"][0]) < h * .09)]
            J[f"knee_{x}"] = np.array([on.mean() if len(on) else J[f"foot_{x}"][0], y])
    for x, s in (("a", -1), ("b", 1)):
        E, H = J[f"elbow_{x}"], J[f"hand_{x}"]
        # tâm bắp tay: trên các hàng nằm dưới nách, tay là mảng ngoài cùng tách khỏi thân
        mid, thick = [], []
        for y in range(int(N[1] + .16 * L), int(min(E[1] + .08 * L, h - 1))):
            on = solid[y][::s]  # đi từ ngoài vào trong
            d = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(np.int8), [0]])))
            if s < 0:
                d = w - d
            runs = [sorted((d[i], d[i + 1])) for i in range(0, len(d), 2)]
            runs = [r for r in runs if r[1] - r[0] > h * .02]
            side = [r for r in runs if (sum(r) / 2 - N[0]) * s > 0]
            if len(runs) > 1 and side:
                r = max(side, key=lambda r: sum(r) * s)
                if r[1] - r[0] < .24 * L:
                    mid.append((sum(r) / 2, y))
                    thick.append(r[1] - r[0])
        def inner(y):
            """Giữa bắp tay khi tay áo dính vào thân: lùi từ mép ngoài vào nửa bề dày cánh tay."""
            on = np.flatnonzero(solid[int(np.clip(y, 0, h - 1))])
            on = on[(on - N[0]) * s > 0]
            return ((on * s).max() * s if len(on) else N[0] + s * .18 * L) - s * .05 * L

        low = .095
        far = (inner(N[1] + low * L) - N[0]) * s / L
        if len(mid) > 8:
            a, b = np.polyfit([m[1] for m in mid], [m[0] for m in mid], 1)
            low = .10
            far = ((a * (N[1] + low * L) + b) - N[0]) * s / L
        A = N + [s * float(np.clip(far, .10, .135)) * L, low * L]
        J[f"shoulder_{x}"] = A
        want = A + (H - A) * .47
        if len(mid) > 8:  # khuỷu nằm giữa bề dày cánh tay
            m = min(mid, key=lambda m: abs(m[1] - want[1]))
            if abs(m[1] - want[1]) < .03 * L:
                want = np.array(m, float)
        else:
            want[0] = inner(want[1])
        J[f"elbow_{x}"] = want
    return {k: (float(v[0] / w), float(v[1] / h)) for k, v in J.items()}


@lru_cache(maxsize=64)
def _settled(src, joints: tuple) -> tuple:
    img, J = _picture(src), dict(joints)
    if not J:  # chưa ai chấm khớp: đoán theo chính hình vẽ, thay cho một dáng mẫu chung
        from .sheet import guess_joints

        try:
            J = guess_joints(img)
        except Exception:  # hình không ra dáng người đứng: dùng dáng mẫu
            J = {}
    own_waist = J.pop("waist", None)
    J = {**DEFAULT_JOINTS, **settle(img[..., 3], J)}
    J["waist"] = own_waist or tuple((a + b) / 2 for a, b in zip(J["neck"], J["hip"]))
    return tuple(sorted((k, tuple(v)) for k, v in J.items()))


@lru_cache(maxsize=64)
def frame_of(src, joints: tuple) -> tuple:
    """(một điểm ảnh của hình bằng bao nhiêu đơn vị sân khấu, hệ số thân, hệ số chân, chỗ hai vai so với cổ: {"a"|"b": (ra trước, xuống dưới)}).

    Bộ xương dài bao nhiêu thì hình phóng đúng bấy nhiêu, để đầu, tay, chân giữ nguyên tỉ lệ của hình vẽ."""
    h, w = _picture(src).shape[:2]
    J = {k: np.array([x * w, y * h], float) for k, (x, y) in {**DEFAULT_JOINTS, **dict(_settled(src, joints))}.items()}
    body = np.linalg.norm(J["hip"] - J["neck"])
    leg = np.mean([np.linalg.norm(J[f"knee_{x}"] - J["hip"]) + np.linalg.norm(J[f"foot_{x}"] - J[f"knee_{x}"]) for x in "ab"])
    share = float(np.clip(body / (body + leg + 1e-6), .25, .55))
    d = (J["hip"] - J["neck"]) / (body + 1e-6)
    g = 214 / max(body + leg, h * .3)
    at = {x: (float((J[f"shoulder_{x}"] - J["neck"]) @ [d[1], -d[0]]) * g, float((J[f"shoulder_{x}"] - J["neck"]) @ d) * g) for x in "ab"}
    return g, 214 * share / 47, 214 * (1 - share) / 165, at


def key(joints) -> tuple:
    return tuple(sorted((a, tuple(b)) for a, b in (joints or {}).items()))


@lru_cache(maxsize=16)
def _pieces(src, joints: tuple, cape=None):
    """Cái đầu (cứng, không uốn): (hình, điểm cổ, điểm đỉnh đầu) và cỡ người trên hình."""
    img = _picture(src)
    h, w = img.shape[:2]
    J = {k: np.array([x * w, y * h]) for k, (x, y) in {**DEFAULT_JOINTS, **dict(_settled(src, joints))}.items()}
    size = max(np.linalg.norm(J["head"] - (J["foot_a"] + J["foot_b"]) / 2), h * .25)  # chấm khớp sai bét cũng không chia cho 0
    m = (_owners(img, J) == [n for n, *_ in BONES].index("head")).astype(np.uint8) * 255
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    for j in ("neck", "head"):  # chờm xuống cổ một chút để không hở khi nghiêng đầu
        m[np.hypot(X - J[j][0], Y - J[j][1]) < size * .02] = 255
    d = (J["hip"] - J["neck"]) / (np.linalg.norm(J["hip"] - J["neck"]) + 1e-6)
    m[((X - J["neck"][0]) * d[0] + (Y - J["neck"][1]) * d[1] > size * .004) & (np.abs((X - J["neck"][0]) * d[1] - (Y - J["neck"][1]) * d[0]) < size * (.15 if cape is None else 9))] = 0  # vai là của thân
    m = _whole(np.minimum(m, img[..., 3]))
    m = _no_shoulders(m, (X - J["neck"][0]) * d[0] + (Y - J["neck"][1]) * d[1], size)
    ys, xs = np.where(m > 0)
    if not len(xs):
        return {}, size
    x0, y0, x1, y1 = max(0, xs.min() - 2), max(0, ys.min() - 2), xs.max() + 3, ys.max() + 3
    piece = np.dstack([img[y0:y1, x0:x1, :3], cv2.GaussianBlur(m, (0, 0), .7)[y0:y1, x0:x1]])
    return {"head": (piece, J["neck"] - [x0, y0], J["head"] - [x0, y0])}, size


# ── Tay chân và thân: duỗi thẳng thành dải rồi uốn theo khớp ─────────────────
# Mỗi chi là MỘT dải liền (vai → khuỷu → bàn tay), nên gập kiểu gì nét viền cũng không đứt.
PALM = .74  # phần uốn dừng ở lòng bàn tay, các ngón giữ nguyên hình


def _curve(a, k, b, round_):
    """Đường gấp khúc bo tròn ở khớp: (các điểm, tham số t: 0 ở đầu, 1 ở khớp, 2 ở cuối)."""
    a, k, b = (np.asarray(q, float) for q in (a, k, b))
    l1, l2 = np.linalg.norm(k - a) + 1e-6, np.linalg.norm(b - k) + 1e-6
    r = min(round_, .42 * l1, .42 * l2)
    p, q = k + (a - k) * r / l1, k + (b - k) * r / l2
    s = np.linspace(0, 1, 6)[:, None]
    bend = (1 - s) ** 2 * p + 2 * s * (1 - s) * k + s ** 2 * q
    t = np.where(s < .5, 1 - (r / l1) * (1 - 2 * s), 1 + (r / l2) * (2 * s - 1))[:, 0]
    return np.vstack([a, bend, b]), np.concatenate([[0.], t, [2.]])


def _spine(neck, hip, up, ahead, legs, lean, flex, share):
    """Đường sống lưng có hai khớp mềm, một ở ngực và một ở eo: hông xoay theo chân, ngực theo vai nên thân uốn như chữ S chứ không cứng một khúc.
    legs = hướng hai đùi, lean = đang cúi tới đâu, flex = (ngực trễ lại, eo đưa tới) lúc đang vung người, tính theo phần chiều dài thân."""
    long = np.linalg.norm(neck - hip)
    tip = 0.
    if legs is not None:
        tip = float(np.clip(legs @ ahead / (np.linalg.norm(legs) + 1e-6), -.7, .7)) * .13  # đùi đưa ra trước thì hông cuộn theo
    base = up - ahead * float(np.clip(tip + .11 * lean - flex[1], -.24, .24))
    base = base / np.linalg.norm(base)
    top = hip + base * long * .26  # khúc hông đi thẳng để vạt áo không bị xén
    c1 = neck - up * long * .30 + ahead * long * (-.15 * lean + flex[0])
    c2 = top + base * long * .22
    s = np.linspace(0, 1, 13)[:, None]
    pts = np.vstack([(1 - s) ** 3 * neck + 3 * s * (1 - s) ** 2 * c1 + 3 * s * s * (1 - s) * c2 + s ** 3 * top, hip])
    d = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    d = d / (d[-1] + 1e-9)
    top = 1 - share  # phần thân nằm trên eo của hình vẽ
    return pts, np.where(d < top, d / top, 1 + (d - top) / share)


def _along(pts, ts, t):
    """Điểm và hướng trên đường cong tại các t (ngoài 0..2 thì kéo dài thẳng, tính theo điểm ảnh)."""
    t = np.asarray(t, float)
    c = np.clip(t, 0, 2)
    i = np.clip(np.searchsorted(ts, c, "right") - 1, 0, len(ts) - 2)
    w = ((c - ts[i]) / (ts[i + 1] - ts[i] + 1e-9))[:, None]
    at = pts[i] * (1 - w) + pts[i + 1] * w
    d = np.gradient(at, axis=0) if len(at) > 2 else np.tile(pts[-1] - pts[0], (len(at), 1))
    out = (t < 0) | (t > 2)
    if out.any():
        d[t < 0], d[t > 2] = pts[1] - pts[0], pts[-1] - pts[-2]
    return at, d / (np.linalg.norm(d, axis=1)[:, None] + 1e-9)


class _Strip:
    """Dải đã duỗi thẳng: hàng = dọc theo xương, cột = ngang xương."""

    def __init__(s, img, pts, ts, n1, n2, top, tail, half):
        s.n1, s.n2, s.top, s.half = n1, n2, top, half
        u = np.arange(-top, n1 + n2 + tail, dtype=float)
        t = np.where(u < n1, u / n1, 1 + (u - n1) / n2)
        at, d = _along(pts, ts, t)
        at = at + d * np.where(u < 0, u, np.where(u > n1 + n2, u - n1 - n2, 0))[:, None]
        w = np.arange(-half, half + 1, dtype=float)
        nx, ny = -d[:, 1], d[:, 0]
        s.mx = (at[:, :1] + nx[:, None] * w).astype(np.float32)
        s.my = (at[:, 1:] + ny[:, None] * w).astype(np.float32)
        s.u, s.w = u, w
        s.tex = s.take(img)
        s.small = None

    def take(s, a):
        return cv2.remap(a, s.mx, s.my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    def mid(s, k):
        """Phần sát trục, chắc chắn là da hoặc vải của chính chi đó."""
        return s.tex[:, s.half - k:s.half + k + 1]

    def done(s):
        s.tex[..., 3] = _whole(s.tex[..., 3])
        used = np.where((s.tex[..., 3] > 0).any(0))[0]
        if len(used):  # bỏ lề trống hai bên cho nhẹ
            keep = int(min(s.half, max(abs(used[0] - s.half), abs(used[-1] - s.half)) + 2))
            s.tex, s.half = s.tex[:, s.half - keep:s.half + keep + 1].copy(), keep
        s.small = cv2.GaussianBlur(s.tex, (0, 0), .8)  # dùng khi vẽ nhỏ, để nét viền không răng cưa
        return s


def separate(solid: np.ndarray) -> list[np.ndarray]:
    """Hai, ba khuôn mặt vẽ chạm nhau thành một mảnh dài: tách ở chỗ dính mỏng nhất. Trả về mặt nạ từng phần, từ trên xuống."""
    ys, xs = np.where(solid)
    if not len(ys):
        return [solid]
    h, w = np.ptp(ys) + 1, np.ptp(xs) + 1
    if h < 1.3 * w and w < 1.75 * h:
        return [solid]
    small = min(h, w)
    for share in (.02, .035, .05, .07, .09, .11):
        k = max(3, int(small * share)) | 1
        n, lab, stat, _ = cv2.connectedComponentsWithStats(cv2.erode(solid.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))))
        if n <= 2:
            continue
        top = stat[1:, cv2.CC_STAT_AREA].max()
        parts = [i for i in range(1, n) if stat[i, 4] > top * .12 and min(stat[i, 2], stat[i, 3]) > small * .25]
        two = sorted(parts, key=lambda i: -stat[i, 4])[:2]
        # Hai cái đầu thì to ngang nhau; đầu với thân của một người đứng thì lệch hẳn, không được cắt
        if len(two) < 2 or stat[two[1], 4] <= top * .5 or any(min(stat[two, c]) < max(stat[two, c]) * .6 for c in (2, 3)):
            continue
        far = np.stack([cv2.distanceTransform((lab != i).astype(np.uint8), cv2.DIST_L2, 5) for i in parts])
        near = far.argmin(0)
        return [solid & (near == m) for m in sorted(range(len(parts)), key=lambda m: stat[parts[m], 1])]
    return [solid]


def _whole(alpha):
    """Bỏ các mảnh vụn rời khỏi mảng chính: gai giáp, vạt áo bị cắt đứt sẽ lơ lửng cạnh người."""
    n, lab, stat, _ = cv2.connectedComponentsWithStats((alpha > 60).astype(np.uint8))
    if n <= 2:
        return alpha
    area = stat[1:, cv2.CC_STAT_AREA]
    main = np.isin(lab, 1 + np.where(area >= area.max() * .25)[0]).astype(np.uint8)
    return np.where(cv2.dilate(main, np.ones((5, 5), np.uint8)) > 0, alpha, 0).astype(np.uint8)


def _no_shoulders(m, down, size):
    """Chỏm giáp vai nhô cao hơn cổ hay dính vào cái đầu ở một điểm nhỏ: tách ra bỏ đi. down: thấp hơn cổ bao nhiêu."""
    k = np.ones((max(3, int(size * .022)),) * 2, np.uint8)
    core = cv2.erode((m > 110).astype(np.uint8), k)
    n, lab, stat, _ = cv2.connectedComponentsWithStats(core)
    if n <= 2:
        return m
    main = 1 + stat[1:, cv2.CC_STAT_AREA].argmax()
    low = [i for i in range(1, n) if i != main and down[lab == i].min() > -size * .13]
    if not low:
        return m
    k = np.ones((k.shape[0] + 4,) * 2, np.uint8)
    keep = cv2.dilate(np.isin(lab, [i for i in range(1, n) if i not in low]).astype(np.uint8), k)
    drop = cv2.dilate(np.isin(lab, low).astype(np.uint8), k)
    return _whole(np.where((drop > 0) & (keep == 0), 0, m).astype(np.uint8))


def _runs(alpha, half):
    """Bề rộng liền mạch từ trục ra hai bên ở mỗi hàng."""
    solid = alpha > 110
    left = np.argmin(np.pad(solid[:, half::-1], ((0, 0), (0, 1))), axis=1)
    right = np.argmin(np.pad(solid[:, half:], ((0, 0), (0, 1))), axis=1)
    return left, right


def _trim(strip, rows, side, limit, ink):
    """Cắt bớt phần thừa ở một bên của dải tại các hàng, chỗ cắt vẽ lại nét viền cho liền."""
    pen = 3.2
    for r in rows:
        lim = limit(strip.u[r])
        d = strip.w * side
        a = strip.tex[r, :, 3].astype(float)
        if a[np.abs(d - lim - 2).argmin()] > 110:  # hình còn tiếp sang mảng khác: đây là vết cắt, cần viền
            k = np.clip((d - (lim - pen)) / 1.2, 0, 1)[:, None] * (d > 0)[:, None]
            strip.tex[r, :, :3] = (strip.tex[r, :, :3] * (1 - k) + ink * k).astype(np.uint8)
        strip.tex[r, :, 3] = (a * np.clip(lim + .5 - d, 0, 1)).astype(np.uint8)


def _long_coat(img, J) -> bool:
    """Áo dài phủ quá hông: dưới hông vẫn còn nhiều màu áo, và màu đó khác hẳn màu ống chân."""
    h, w = img.shape[:2]
    N, H = J["neck"], J["hip"]
    at = N + (H - N) * np.linspace(.3, .95, 30)[:, None]
    at = np.concatenate([at + [k * h * .02, 0] for k in (-2, -1, 1, 2)])
    shirt = np.median(img[np.clip(at[:, 1].astype(int), 0, h - 1), np.clip(at[:, 0].astype(int), 0, w - 1), :3], 0)
    shin = np.concatenate([J[f"knee_{x}"] + (J[f"foot_{x}"] - J[f"knee_{x}"]) * np.linspace(.35, .75, 15)[:, None] for x in "ab"])
    shin = np.median(img[np.clip(shin[:, 1].astype(int), 0, h - 1), np.clip(shin[:, 0].astype(int), 0, w - 1), :3], 0)
    long = (J["foot_a"][1] + J["foot_b"][1]) / 2 - H[1]
    band = img[int(np.clip(H[1] + long * .2, 0, h - 1)):int(np.clip(H[1] + long * .4, 1, h))]
    solid = band[..., 3] > 200
    like = np.linalg.norm(band[..., :3].astype(float) - shirt, axis=2) < 45
    return bool(np.linalg.norm(shirt - shin) > 70 and solid.any() and like[solid].mean() > .2)


@lru_cache(maxsize=16)
def _strips(src, joints: tuple, cape=None):
    """Cắt hình thành các dải tay, chân, thân và hai bàn chân."""
    img = _picture(src)
    h, w = img.shape[:2]
    J = {k: np.array([x * w, y * h]) for k, (x, y) in {**DEFAULT_JOINTS, **dict(_settled(src, joints))}.items()}
    size = max(np.linalg.norm(J["head"] - (J["foot_a"] + J["foot_b"]) / 2), h * .25)
    img = img.copy()
    img[img[..., 3] == 0] = 0
    if cape is not None and (np.abs(img[..., :3].astype(int) - np.array(cape, int)).max(2)[img[..., 3] > 200] < 26).mean() < .01:
        cape = None  # hình vẽ không có áo choàng, áo choàng do app vẽ thêm
    own = _owners(img, J)
    names = [n for n, *_ in BONES]
    px = img[img[..., 3] > 240][:, :3]
    lum = px.astype(float).sum(1)
    ink = np.median(px[lum <= np.percentile(lum, 4)], 0) if len(px) else np.zeros(3)
    out, fists, hands_ = {}, {}, {}
    coat = _long_coat(img, J)
    half = int(size * .16)
    for kind, x in (("arm", "a"), ("arm", "b"), ("leg", "a"), ("leg", "b")):
        A, K, F = J[f"{'shoulder' if kind == 'arm' else 'hip'}_{x}"], J[f"{'elbow' if kind == 'arm' else 'knee'}_{x}"], J[f"{'hand' if kind == 'arm' else 'foot'}_{x}"]
        F = K + (F - K) * PALM if kind == "arm" else F - (F - K) / (np.linalg.norm(F - K) + 1e-6) * size * .075
        for _ in range(2):  # khớp chấm hơi lệch thì kéo xương về đúng giữa tay, chân
            n1, n2 = max(8, int(np.linalg.norm(K - A))), max(8, int(np.linalg.norm(F - K)))
            L, R = _runs((S := _Strip(img, *_curve(A, K, F, size * .04), n1, n2, 0, 0, half)).tex[..., 3], half)
            off, fits = np.clip((R - L) / 2, -size * .05, size * .05), []
            for a, b in ((n1 * .5, n1 * .95), (n1 * 1.05, n1 + n2 * (.6 if kind == "arm" else .95))):
                m = (S.u > a) & (S.u < b) & (L + R > 3) & (L + R < size * .16)
                fits.append(np.polyfit(S.u[m], off[m], 1) if m.sum() > 12 else (0., 0.))
            nor = lambda a, b: np.array([-(b - a)[1], (b - a)[0]]) / (np.linalg.norm(b - a) + 1e-6)
            at = lambda f, u: float(np.clip(np.polyval(f, u), -size * .05, size * .05))
            A, K, F = A + nor(A, K) * at(fits[0], n1 * .5), K + nor(A, F) * (at(fits[0], n1) + at(fits[1], n1)) / 2, F + nor(K, F) * at(fits[1], n1 + n2)
        n1, n2 = max(8, int(np.linalg.norm(K - A))), max(8, int(np.linalg.norm(F - K)))
        pts, ts = _curve(A, K, F, size * .04)
        S = _Strip(img, pts, ts, n1, n2, int(size * .06), int(size * (.12 if kind == "arm" else .05)), half)
        mine = np.isin(own, [names.index(f"{kind}_{x}1"), names.index(f"{kind}_{x}2")])
        mine = cv2.dilate(mine.astype(np.uint8) * 255, np.ones((3, 3), np.uint8))
        L, R = _runs(S.tex[..., 3], half)
        band = (S.u > n1 * .55) & (S.u < n1 * .9)
        wl, wr = float(np.median(L[band])), float(np.median(R[band]))
        thick = max(4., min(wl, wr))
        wl, wr = min(wl, thick * 1.5), min(wr, thick * 1.5)
        S.tex[..., 3] = np.minimum(S.tex[..., 3], np.maximum(S.take(mine), 255 * ((np.abs(S.w)[None] <= thick) & (S.u < n1 * (.6 if kind == "arm" else .45))[:, None]).astype(np.uint8)))
        if kind == "leg" and coat:  # áo dài phủ quá gối: lấy khúc chân sạch dưới gấu áo lật lên
            tone = np.median(S.mid(3)[(S.u > n1 + n2 * .45) & (S.u < n1 + n2 * .8)][..., :3].reshape(-1, 3), 0)
            off_ = np.linalg.norm(np.median(S.mid(4)[..., :3], 1) - tone, axis=1) > 55
            bad = np.where(off_ & (S.u < n1 + n2 * .45))[0]
            c, k = (int(bad[-1]) + 8 if len(bad) else int(S.top + n1 * .8)), max(8, int(n2 * .25))
            for r in range(c):
                S.tex[r] = S.tex[min(len(S.tex) - 1, c + k - abs((c - r) % (2 * k) - k))]
        elif kind == "leg" or cape is not None:  # đùi dính chân kia hoặc váy, bắp tay dính áo choàng: lấy khúc sạch bên dưới lật lên
            c, k = int(np.argmin(np.abs(S.u - n1 * .5))), max(4, int(n1 * .35))
            for r in range(c):
                S.tex[r] = S.tex[min(len(S.tex) - 1, c + k - abs((c - r) % (2 * k) - k))]
        if kind == "arm":
            inner = np.sign((J["hip"] - A) @ np.array([-(K - A)[1], (K - A)[0]])) or 1
            lim = wr if inner > 0 else wl
            _trim(S, np.where((S.u >= 0) & (S.u < n1 * .95))[0], inner, lambda u: lim + 1.5, ink)
        r0 = (wl + wr) / 2 + 1
        for r in np.where(S.u < 0)[0]:  # đầu trên bo tròn
            reach = max(0., r0 * r0 - S.u[r] ** 2) ** .5
            S.tex[r, :, 3] = (S.tex[r, :, 3] * np.clip(reach + (.5 if reach else 0) - np.abs(S.w - (wr - wl) / 2), 0, 1)).astype(np.uint8)
        if kind == "leg":  # cổ chân cũng bo tròn, xoay bàn chân kiểu gì cũng khít
            e = S.u - n1 - n2
            row = int(np.argmin(np.abs(e)))
            bl, br = (float(k[row]) for k in _runs(S.tex[..., 3], half))
            r1 = (bl + br) / 2 + .5
            for r in np.where(e > 0)[0]:
                S.tex[r, :, 3] = (S.tex[r, :, 3] * np.clip(max(0., r1 * r1 - e[r] ** 2) ** .5 + (.5 if e[r] < r1 else 0) - np.abs(S.w - (br - bl) / 2), 0, 1)).astype(np.uint8)
        out[f"{kind}_{x}"] = S.done()
        if kind == "arm":
            span = sum(_runs(S.tex[..., 3], S.half))[(S.u > n1 + n2 * .85) & (S.u < n1 + n2 * 1.15)]
            palm = float(np.percentile(span, 60)) / 2 if len(span) else thick
            tone = np.median(S.mid(3)[(S.u > n1 * .4) & (S.u < n1 + n2 * .6)][..., :3].reshape(-1, 3), 0)
            fists[x] = (float(np.clip(palm, thick * 1.05, thick * 1.7)), tone, ink)
            skin = S.tex[S.u > n1 + n2 * .97]  # màu ngón tay, không phải màu tay áo hay băng quấn cổ tay
            skin = skin[skin[..., 3] > 200][:, :3].astype(float)
            skin = skin[np.linalg.norm(skin - ink, axis=1) > 40]
            hands_[x] = np.median(skin, 0) if len(skin) > 40 else tone
        if kind == "leg":
            d = (F - K) / (np.linalg.norm(F - K) + 1e-6)
            Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
            past = (X - F[0]) * d[0] + (Y - F[1]) * d[1]
            m = np.minimum(cv2.bitwise_and(img[..., 3], mine), (np.clip(past + 1.5, 0, 1) * 255).astype(np.uint8))
            m = _whole(m)
            ys, xs = np.where(m > 0)
            if len(xs):
                x0, y0, x1, y1 = max(0, xs.min() - 2), max(0, ys.min() - 2), xs.max() + 3, ys.max() + 3
                at = F - [x0, y0]
                piece = np.dstack([img[y0:y1, x0:x1, :3], m[y0:y1, x0:x1]])
                toe = (np.where(piece[..., 3] > 110)[1] - at[0])
                out[f"foot_{x}"] = (piece, at, 1 if not len(toe) or toe.max() >= -toe.min() else -1, float(ys.max() - F[1]))
    if np.linalg.norm(hands_["a"] - hands_["b"]) < 70:  # hai tay cùng màu, chỉ khác bóng đổ
        hands_["b"] = hands_["a"]
    out["fist"], out["hand"] = fists, hands_
    if cape is not None:  # áo choàng vẽ sẵn che mất một tay, một chân: lấy tay, chân bên kia lật sang
        tone = np.median(np.vstack([out[f"leg_{x}"].mid(3)[-int(size * .15):, :, :3].reshape(-1, 3) for x in "ab"]), 0)
        for kind in ("arm", "leg"):
            two = [out[f"{kind}_{x}"] for x in "ab"]
            bad = [(np.linalg.norm(S.tex[S.tex[..., 3] > 200][:, :3] - tone, axis=1) > 60).mean() for S in two]
            if max(bad) > min(bad) + .08:
                good = int(np.argmin(bad))
                new = copy.copy(two[good])
                new.tex = new.tex[:, ::-1].copy()
                out[f"{kind}_{'ab'[1 - good]}"] = new.done()
    if cape is not None:
        r1 = min(fists.values(), key=lambda f: np.linalg.norm(f[1] - tone))[0]
        fists.update(dict.fromkeys("ab", (r1, tone, ink)))
    t = (J["hip"] - J["neck"])[None] * np.linspace(.3, .8, 25)[:, None] + J["neck"]
    shirt = np.median(img[np.clip(t[:, 1].astype(int), 0, h - 1), np.clip(t[:, 0].astype(int), 0, w - 1), :3], 0)
    for x in "ab":  # áo khác màu tay: vạt áo dính vào bắp tay thì thay bằng khúc tay sạch bên dưới
        S = out[f"arm_{x}"]
        if np.linalg.norm(shirt - fists[x][1]) < 45:
            continue
        solid = S.tex[..., 3] > 110
        on = (np.linalg.norm(S.tex[..., :3].astype(float) - shirt, axis=2) < 30) & solid
        part = on.sum(1) / np.maximum(1, solid.sum(1))
        rows = np.where((part > .08) & (part < .7) & (S.u < S.n1))[0]
        if len(rows) and S.u[rows[-1]] < S.n1 * .85:
            c, end = rows[-1] + 3, int(S.top + S.n1 * 1.05)
            k = max(4, end - c)
            for r in range(int(S.top), c):
                S.tex[r] = S.tex[min(len(S.tex) - 1, c + k - abs((c - r) % (2 * k) - k))]
            S.done()
    for x in "ab":  # tay cầm vũ khí: bỏ các ngón xoè, nắm tay vẽ sau vũ khí (draw_fist)
        S = copy.copy(out[f"arm_{x}"])
        S.tex = S.tex.copy()
        e = S.u - S.n1 - S.n2
        S.tex[..., 3] = (S.tex[..., 3] * np.clip(1 - e / 2, 0, 1)[:, None]).astype(np.uint8)
        L, R = _runs(S.tex[..., 3], S.half)
        calm, tip = (e > -S.n2 * .55) & (e < -S.n2 * .25), e > -S.n2 * .25
        if calm.any():  # ngón cái chìa ra cạnh cổ tay cũng bỏ
            across = np.arange(-S.half, S.half + 1)
            lo, hi = float(np.median(L[calm])) * 1.12 + 1, float(np.median(R[calm])) * 1.12 + 1
            S.tex[tip, :, 3] = (S.tex[tip, :, 3] * np.clip(np.minimum(across + lo, hi - across) + .5, 0, 1)[None]).astype(np.uint8)
        out[f"arm_{x}_nam"] = S.done()
    # Thân: bỏ tay, giữ váy và áo
    N, H = J["neck"], J["hip"]
    n1, n2 = (max(5, int(np.linalg.norm(q))) for q in (J["waist"] - N, H - J["waist"]))
    n = n1 + n2
    S = _Strip(img, *_curve(N, J["waist"], H, size * .08), n1, n2, int(size * .05), int(size * .27), int(size * .22))
    L, R = _runs(S.tex[..., 3], S.half)
    band = (S.u > n * .4) & (S.u < n * .85)
    wl, wr = float(np.percentile(L[band], 25)), float(np.percentile(R[band], 25))
    wide = 1.5 if cape is not None else 1.  # khăn quấn cổ rộng hơn thân
    if cape is None:  # vạt áo xoè đều từ eo xuống, tay nằm ngoài đường xoè đó
        for side, lim in ((-1, wl), (1, wr)):
            _trim(S, np.where(S.u >= n * .6)[0], side, lambda u, lim=lim: lim * 1.06 + 2 + .46 * (u - n * .6), ink)
    for side, lim in ((-1, wl), (1, wr)):
        _trim(S, np.where(S.u < n * (.6 if cape is None else 1.2))[0], side, lambda u, lim=lim: (lim + 1.5) * (1 + (wide - 1) * float(np.clip((.55 - u / n) / .2, 0, 1))) * (1 if u > n * .16 else .55 + .45 * max(0., 1 - (1 - max(0., u) / (n * .16)) ** 2) ** .5), ink)
    legs = np.vstack([out[f"leg_{x}"].tex[out[f"leg_{x}"].tex[..., 3] > 240][:, :3] for x in "ab"]) // 6 * 6 + 3
    palette, often = np.unique(legs, axis=0, return_counts=True)
    palette = palette[often > len(legs) * .008].astype(float)  # màu có thật trên chân, không tính viền nhoè
    skin = np.ones(S.tex.shape[:2], np.float32) * 999
    for t in palette:  # mọi sắc độ của chân, cả phần tô bóng
        skin = np.minimum(skin, np.linalg.norm(S.tex[..., :3] - t, axis=2))
    solid = S.tex[..., 3] > 110
    # có vải khác màu chân ngay dưới háng là mặc váy; nét viền tối không tính
    lit = S.tex[..., :3].max(2) > ink.max() + .4 * (palette.max() - ink.max()) if len(palette) else solid
    low = ((S.u > n * .97) & (S.u < n * 1.04))[:, None] & solid & lit
    share = float((skin[low] > 16).mean()) if low.any() else 0.
    skirt = share > .35
    if not skirt and cape is not None:  # hông thon dần vào đùi
        for side, lim in ((-1, wl), (1, wr)):
            _trim(S, np.where((S.u > n * .78) & (S.u < n * 1.15))[0], side, lambda u, lim=lim: lim * (1 - .30 * min(1., (u - n * .78) / (n * .26)) ** 1.6) + 1.5, ink)
    cloth = solid & lit & (skin > 16) & (S.u > n * .9)[:, None]
    hem = 0.
    if skirt:
        full = [u for u, c, a in zip(S.u, cloth, solid) if u > n and c.sum() > .3 * max(1, a.sum())]
        cutoff = next((a for a, b in zip(full, full[1:]) if b - a > 6), full[-1] if full else n)
        ends = [(w, S.u[np.where(c & (S.u <= cutoff))[0][-1]]) for w, c in zip(S.w, cloth.T) if (c & (S.u <= cutoff)).sum() > 3]
        if len(ends) > 12:  # gấu váy là một đường cong đều
            x, y = np.array(ends, float).T
            hem = np.polyfit(x, y, 2)
            for _ in range(3):
                good = y > np.polyval(hem, x) - size * .006
                hem = np.polyfit(x[good], y[good], 2) if good.sum() > 8 else hem
    for j in range(len(S.w)):
        end = n * 1.01 + .22 * wl * max(0., 1 - (S.w[j] / (max(wl, wr) + 1)) ** 2) ** .5
        if cape is None and not skirt:  # gấu áo hai bên cao hơn ở giữa
            end -= n * .07 * float(np.clip((abs(S.w[j]) / (max(wl, wr) + 1) - .6) / .8, 0, 1))
        if np.ndim(hem):
            end = max(end, float(np.polyval(hem, S.w[j])) + size * .006)
        S.tex[:, j, 3] = (S.tex[:, j, 3] * np.clip(end + .5 - S.u, 0, 1)).astype(np.uint8)
    if skirt and coat:  # áo dài xẻ tà: phần quần lộ giữa hai vạt là của chân, không vẽ dính vào áo
        near = cv2.morphologyEx(cv2.morphologyEx(cloth.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)), cv2.MORPH_CLOSE, np.ones((13, 13), np.uint8)) > 0
        for side in (-1, 1):  # mép trong của mỗi vạt là một đường trơn, từ đó ra ngoài đều là áo
            rows = np.where(S.u > n * 1.03)[0]
            edge = np.array([np.min((S.w * side)[near[r] & (S.w * side > 0)], initial=999.) for r in rows])
            good = edge < 900
            if good.sum() < 8:
                continue
            line = np.poly1d(np.polyfit(S.u[rows][good], edge[good], 2))
            low = S.u[rows][good].max()
            for r in rows:
                on = side * S.w > 0
                keep = np.clip(side * S.w - max(0., float(line(min(S.u[r], low)))) + 4, 0, 1)
                S.tex[r, on, 3] = (S.tex[r, on, 3] * keep[on]).astype(np.uint8)
        last_ = np.array([S.u[r[-1]] if len(r) else -1. for r in (np.where(near[:, j])[0] for j in range(len(S.w)))])
        for j in np.where(last_ > n)[0]:  # gấu áo: hết vải là hết, không kéo theo mẩu ủng, mẩu quần bên dưới
            end = float(np.median(last_[max(0, j - 4):j + 5])) + 4
            S.tex[:, j, 3] = (S.tex[:, j, 3] * np.clip(end + .5 - S.u, 0, 1)).astype(np.uint8)
        S.tex[:, last_ < 0, 3] = np.where(S.u[:, None] > n * 1.1, 0, S.tex[:, last_ < 0, 3])
    n_, lab, stat, _ = cv2.connectedComponentsWithStats((S.tex[..., 3] > 60).astype(np.uint8))
    if n_ > 2:  # vụn tay áo còn sót
        S.tex[(lab > 0) & (lab != 1 + stat[1:, cv2.CC_STAT_AREA].argmax()), 3] = 0
    out["body"] = S.done()
    return out, size


def _bend(im, S: _Strip, a, k, b, g, facing, flat, shade=1., halves=True, round_=13, path=None):
    """Vẽ một dải theo đường a → k → b trên màn hình, hoặc theo đường cong có sẵn `path`. g = tỉ lệ hình → màn hình."""
    pts, ts = path or _curve(a, k, b, round_ * g / .5)
    tex = S.small if g < .8 else S.tex
    m = S.half * g + 2
    seg, d = pts[:-1], np.diff(pts, axis=0)
    ll = (d * d).sum(1) + 1e-9
    last_ = len(d) - 1
    for part in ((slice(0, last_), slice(1, last_ + 1)) if halves else (slice(0, last_ + 1),)):
        ids = np.arange(last_ + 1)[part]
        q = np.vstack([pts[ids], pts[ids[-1] + 1:ids[-1] + 2]])
        if ids[0] == 0:  # phần dải thò ra ngoài hai đầu (đầu vai, ngón tay, váy)
            q = np.vstack([q, pts[0] - d[0] / ll[0] ** .5 * S.top * g])
        if ids[-1] == last_:
            q = np.vstack([q, pts[-1] + d[-1] / ll[-1] ** .5 * (len(S.tex) - S.top - S.n1 - S.n2) * g])
        x0, y0 = np.maximum(0, np.floor(q.min(0) - m)).astype(int)
        x1, y1 = np.minimum([im.shape[1], im.shape[0]], np.ceil(q.max(0) + m)).astype(int)
        if x1 <= x0 or y1 <= y0:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
        best = np.full(X.shape, 1e12, np.float32)
        U_, V_ = np.zeros_like(best), np.full_like(best, 1e6)
        for i in ids:
            dx, dy, l2 = float(d[i, 0]), float(d[i, 1]), float(ll[i])  # số thường để mảng giữ float32
            px, py = X - float(seg[i, 0]), Y - float(seg[i, 1])
            raw = (px * dx + py * dy) / l2
            t = np.clip(raw, 0, 1)
            over = raw - t if i in (0, last_) else 0.  # kéo dài thẳng ở hai đầu dải
            if i == 0 and last_:
                over = np.minimum(over, 0)
            elif i == last_ and last_:
                over = np.maximum(over, 0)
            ex, ey = px - (t + over) * dx, py - (t + over) * dy
            r2 = ex * ex + ey * ey
            near = r2 < best
            tt = float(ts[i]) + float(ts[i + 1] - ts[i]) * t
            u = np.where(tt < 1, tt * S.n1, S.n1 + (tt - 1) * S.n2) + over * (l2 ** .5 / float(g))
            v = np.sqrt(r2) * np.sign(dx * py - dy * px) * float(facing / g)
            if halves and ((i == ids[-1] and i != last_) or (i == ids[0] and i != 0)):  # đầu cắt giữa khớp: nửa kia lo phần còn lại
                v = np.where((raw > 1.0001) if i == ids[-1] else (raw < -.0001), 1e6, v)
            best = np.where(near, r2, best)
            U_, V_ = np.where(near, u, U_), np.where(near, v, V_)
        ok = np.abs(V_) <= S.half
        got = cv2.remap(tex, np.where(ok, V_ + S.half, -9).astype(np.float32), (U_ + S.top).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        al = got[..., 3:].astype(np.float32) / 255
        col = np.array(flat, np.float32) if flat is not None else got[..., :3].astype(np.float32) * shade
        im[y0:y1, x0:x1] = (im[y0:y1, x0:x1] * (1 - al) + col * al).astype(np.uint8)


def build(look) -> tuple | None:
    """Tỉ lệ thân, chân và chỗ hai vai của hình vẽ so với bộ xương động tác, để người giữ đúng dáng đã vẽ."""
    if not look.get("body_image"):
        return None
    _, torso, leg, at = frame_of(look["body_image"], key(look.get("joints")))
    return torso, leg, at


def paste(im, piece, M):
    h, w = piece.shape[:2]
    c = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], float) @ M.T
    x0, y0 = np.floor(c.min(0)).astype(int) - 1
    x1, y1 = np.ceil(c.max(0)).astype(int) + 1
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(im.shape[1], x1), min(im.shape[0], y1)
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


def clean_face(path: Path) -> np.ndarray:
    face = read_rgba(path)
    heads = separate(face[..., 3] > 110)
    if len(heads) > 1:  # mảnh cắt từ bản cũ dính hai khuôn mặt: chỉ lấy cái trên cùng
        face = face.copy()
        face[cv2.dilate(heads[0].astype(np.uint8), np.ones((3, 3), np.uint8)) == 0, 3] = 0
    return face


@lru_cache(maxsize=64)
def _face(path, src, joints, cape):
    """(khuôn mặt, phép đặt nó vào chỗ cái đầu của hình toàn thân, phần dưới cằm giữ lại của đầu cũ)."""
    head = _pieces(src, joints, cape)[0]["head"][0]
    face = clean_face(Path(path))
    (c, r), (c2, r2) = _skull(head), _skull(face)
    g = r / max(r2, 1)
    under = head.copy()
    under[:max(0, int(c[1] + r * .7)), :, 3] = 0  # cổ, tóc dài xoã dưới cằm
    if cape is not None:  # khăn quấn cổ là của thân
        under[..., 3] = 0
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


def draw_puppet(im, v, p, k, facing, path, joints, flat=None, cape=None, face=None, wind=None, grips=(), wear=None, yaw=1., flex=(0., 0.), loose=None):
    """Vẽ con rối theo tư thế p. loose = (cổ, đỉnh đầu) trên màn hình khi đầu đã rời khỏi thân. flat = màu đặc (khung va chạm, tàn ảnh). face = hình nét mặt thay cho cái đầu. wind = số khung hình khi trời có gió. grips = tay đang nắm vũ khí ("a" gần, "b" xa). wear(lớp) vẽ phụ kiện xen giữa các phần thân. yaw < 1 = đang xoay người: mặt và ngực trượt về phía người xem, hai vai dang ra."""
    turned = 1 - yaw
    joints = key(joints)
    pieces = _pieces(path, joints, cape)[0]
    unit, _, _, at = frame_of(path, joints)
    S = _strips(path, joints, cape)[0]
    q = np.array([v.p(*a) for a in p])
    z = k * v.z
    g = unit * z
    up = q[NECK] - q[HIP]
    up = up / (np.linalg.norm(up) + 1e-6)
    ahead = np.array([-up[1], up[0]]) * facing  # hướng ngực
    hip = q[HIP] - up * 2 * z
    FAR = .84  # tay chân phía xa sẫm hơn để tách khỏi phía gần

    def arm(x, e, h, side, shade):
        q_, (fore, low) = q, at[x]
        if turned > .02:  # quay mặt ra trước thì hai vai và hai tay dang sang hai bên thân
            out = ahead * (side * 1.7 * turned) * z
            q_ = q.copy()
            q_[e] = q[e] + out * 1.25
            if x not in grips:
                q_[h] = q[h] + out * 1.35
        _bend(im, S[f"arm_{x}" + ("_nam" if x in grips else "")], q[NECK] + (ahead * fore - up * low) * z, q_[e], q_[h], g, facing, flat, shade=shade)

    # hông mỗi chân nằm về phía bàn chân của nó, để đứng yên hai chân không bắt chéo nhau
    apart = 5 * np.tanh((p[LF, 0] - p[RF, 0]) * facing / (12 * k)) + 3 * turned

    def leg(x, kn, an, toe, side, shade):
        knee = q[kn]
        shin = (q[an] - knee) / (np.linalg.norm(q[an] - knee) + 1e-6)
        way = (p[toe] - p[an]) * [1, -1] + [0, -6 * k]  # mocap: mũi chân thấp hơn cổ chân khi đứng yên
        long = np.linalg.norm(way)
        way = way / (long + 1e-6) + np.array([facing, 0]) * max(0., 1 - long / (14 * k))
        turn = abs(np.arctan2(shin[0] * way[1] - shin[1] * way[0], shin @ way))
        turn = -np.clip(turn, .8, 2.5) * facing
        c, s_ = np.cos(turn), np.sin(turn)
        fore = np.array([shin[0] * c - shin[1] * s_, shin[0] * s_ + shin[1] * c])  # hướng mũi chân
        down = np.array([-fore[1], fore[0]]) * facing
        foot = S.get(f"foot_{x}")
        ankle = q[an] + down * (8 * z - (foot[3] * g if foot else 0))
        if foot:
            piece, at, toe_, _ = foot
            piece = piece.copy()
            piece[..., :3] = flat if flat is not None else (piece[..., :3] * shade).astype(np.uint8)
            L = np.column_stack([fore * toe_, down]) * g
            paste(im, piece, np.column_stack([L, ankle - L @ at]))
        _bend(im, S[f"leg_{x}"], hip + ahead * side * z, knee, ankle, g, facing, flat, shade=shade)

    arm("b", LE, LH, 7, FAR)
    leg("b", LK, LF, LT, apart, FAR)
    leg("a", RK, RF, RT, -apart, 1.)
    chest = S["body"]
    if turned > .02:
        chest = copy.copy(chest)
        chest.tex = _fold(rounded(chest.tex, chest.half, max(4., chest.half * .62), turned * .8), chest.half, yaw)
        chest.small = cv2.GaussianBlur(chest.tex, (0, 0), .8)
    # lưng cong theo thế người: cúi thì khum ra sau, ngửa thì ưỡn ra trước
    share = float(np.clip(chest.n2 / (chest.n1 + chest.n2), .2, .8))
    spine = _spine(q[NECK], q[HIP], up, ahead, (q[LK] + q[RK]) / 2 - q[HIP], float(np.clip(up[0] * facing, -.9, .9)) * yaw, [x * yaw for x in flex], share)
    _bend(im, chest, None, None, None, g, facing, flat, halves=False, path=spine)
    if wear:
        wear("body")
    if "head" in pieces:
        piece, a, b = pieces["head"]
        ue = (b - a) / (np.linalg.norm(b - a) + 1e-6)
        root, top = (np.array(x, float) for x in loose) if loose else (q[NECK], q[HEAD])
        uf = top - root
        uf = uf / (np.linalg.norm(uf) + 1e-6)
        ne, nf = np.array([-ue[1], ue[0]]), np.array([-uf[1], uf[0]]) * facing
        L = (np.outer(uf, ue) + np.outer(nf, ne)) * g
        M = np.column_stack([L, root - L @ a])
        def spin(img, c, r):
            """(hình cái đầu đang quay, phép dời lại chỗ cũ sau khi thêm lề cho hai bên cân nhau)."""
            if turned <= .02:
                return img, np.eye(3)
            x = int(round(float(c[0])))
            wide = max(x, img.shape[1] - 1 - x)
            img = cv2.copyMakeBorder(img, 0, 0, wide - x, wide - (img.shape[1] - 1 - x), cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
            img = rounded(img, float(wide), float(r), turned, float(c[1]), _slide(img, wide, float(r), float(c[1])))
            return _fold(img, wide, yaw), np.array([[1, 0, x - wide], [0, 1, 0], [0, 0, 1.]])

        if flat is not None:
            piece = piece.copy()
            piece[..., :3] = flat
        elif face:
            img, put, piece = _face(face, path, joints, cape)
            if wind is not None:
                under, room = _windy("under", face, path, joints, cape, facing, wind)
                paste(im, under, M @ room)
                piece, room = _windy("face", face, path, joints, cape, facing, wind)
                M = M @ put @ room
            else:
                under, room = spin(piece, *_skull_of(path, joints, cape))
                paste(im, under, M @ room)
                piece, room = spin(img, *_skull(img))
                M = M @ put @ room
        elif wind is not None:
            piece, room = _windy("head", None, path, joints, cape, facing, wind)
            M = M @ room
        if turned > .02 and not (face and wind is None and flat is None):
            piece, room = spin(piece, *_skull(piece))
            M = M @ room
        paste(im, piece, M)
    if wear:
        wear("head")
    arm("a", RE, RH, -7, 1.)
    if wear:
        wear("front")


def measure(v, p, k, facing, look):
    """(tâm sọ, bán kính sọ, nửa bề ngang vai) của hình vẽ trên màn hình, để đặt phụ kiện."""
    joints = key(look.get("joints"))
    cape = look.get("cape")
    pieces = _pieces(look["body_image"], joints, cape)[0]
    g = frame_of(look["body_image"], joints)[0] * k * v.z
    J = {**DEFAULT_JOINTS, **dict(_settled(look["body_image"], joints))}
    half = abs(J["shoulder_a"][0] - J["shoulder_b"][0]) * _picture(look["body_image"]).shape[1] / 2 * g
    if "head" not in pieces:
        return None, None, half
    piece, a, b = pieces["head"]
    c, r = _skull_of(look["body_image"], joints, cape)
    ne, hd = np.array(v.p(*p[NECK])), np.array(v.p(*p[HEAD]))
    ue, uf = (b - a) / (np.linalg.norm(b - a) + 1e-6), (hd - ne) / (np.linalg.norm(hd - ne) + 1e-6)
    d = c - a
    n = np.array([-uf[1], uf[0]]) * facing
    return ne + (uf * (d @ ue) + n * (d @ np.array([-ue[1], ue[0]]))) * g, r * g, half


@lru_cache(maxsize=16)
def _skull_of(path, joints, cape):
    return _skull(_pieces(path, joints, cape)[0]["head"][0])


@lru_cache(maxsize=64)
def own_mark(face, path, joints, cape):
    """Dấu ấn hoạ sĩ đã vẽ sẵn trên trán: (hình dấu ấn viền mềm, chỗ đặt trong hình đầu), không có thì None."""
    if face:
        img, put, _ = _face(face, path, joints, cape)
    else:
        img, put = _pieces(path, joints, cape)[0]["head"][0], np.eye(3)
    c, r = _skull(img)
    hsv = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2HSV)
    vivid = ((hsv[..., 1] > 110) & (hsv[..., 2] > 170) & (img[..., 3] > 200)).astype(np.uint8)
    n, lab, st, mid = cv2.connectedComponentsWithStats(vivid)
    best = 0
    for k in range(1, n):
        x, y = (mid[k] - c) / r
        size = st[k, cv2.CC_STAT_AREA] / (np.pi * r * r)
        long = max(st[k, cv2.CC_STAT_WIDTH], st[k, cv2.CC_STAT_HEIGHT]) / r
        if -.75 < y < .12 and abs(x) < .8 and .004 < size < .08 and long < .6 and (not best or size > best[0]):
            best = (size, k)
    if not best:
        return None
    x, y, w, h = st[best[1]][:4]
    m = int(.12 * r) + 2
    big = cv2.copyMakeBorder(np.dstack([img[..., :3], (lab == best[1]).astype(np.uint8) * 255]), m, m, m, m, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    crop = big[y:y + h + 2 * m, x:x + w + 2 * m].copy()
    col = np.median(img[lab == best[1]][:, :3], 0)
    crop[..., 3] = cv2.GaussianBlur(cv2.dilate(crop[..., 3], np.ones((3, 3), np.uint8)), (0, 0), .8)
    return crop, put @ np.array([[1, 0, x - m], [0, 1, y - m], [0, 0, 1.]]), tuple(float(k) for k in col)


def brow(v, p, k, facing, look, face=None):
    """Dấu ấn vẽ sẵn đang nằm đâu trên màn hình: (tâm, nửa bề cao, hình, phép đặt hình, màu); hình là None khi nhân vật chưa có dấu ấn vẽ sẵn."""
    path, joints, cape = look["body_image"], key(look.get("joints")), look.get("cape")
    pieces = _pieces(path, joints, cape)[0]
    if "head" not in pieces:
        return None
    found = own_mark(face, path, joints, cape)
    if found:
        crop, put, col = found
    else:  # chưa vẽ sẵn: chỗ giữa trán, dưới chân tóc
        c, r = _skull(pieces["head"][0])
        m = .24 * r
        crop, put, col = None, np.array([[1, 0, c[0] + .26 * r - m], [0, 1, c[1] - .30 * r - m], [0, 0, 1.]]), None
    _, a, b = pieces["head"]
    neck, head = np.array(v.p(*p[NECK])), np.array(v.p(*p[HEAD]))
    ue, uf = ((y - x) / (np.linalg.norm(y - x) + 1e-6) for x, y in ((a, b), (neck, head)))
    ne, nf = np.array([-ue[1], ue[0]]), np.array([-uf[1], uf[0]]) * facing
    L = (np.outer(uf, ue) + np.outer(nf, ne)) * frame_of(path, joints)[0] * k * v.z
    M = np.column_stack([L, neck - L @ a]) @ put
    h, w = crop.shape[:2] if found else (2 * m, 2 * m)
    return M @ [w / 2, h / 2, 1], h / 2 * np.linalg.norm(M[:, 1]), crop, M, col


def draw_fist(im, v, c, hand, grip, look, far=False):
    """Nắm tay ôm quanh chuôi vũ khí, vẽ sau vũ khí. grip = hướng chuôi trên màn hình."""
    joints = key(look.get("joints"))
    S = _strips(look["body_image"], joints, look.get("cape"))[0]
    r, _, ink = S["fist"]["b" if far else "a"]
    tone = S["hand"]["b" if far else "a"]
    g = frame_of(look["body_image"], joints)[0] * c.k * v.z
    r, tone = r * g, tone * (.84 if far else 1)
    o, d = np.array(v.p(*hand)), np.asarray(grip, float) / (np.linalg.norm(grip) + 1e-6)
    hands.fist(im, o, d, r, np.asarray(tone, float), np.asarray(ink, float), max(1.2, 3.4 * g))


def _fold(img, cx, yaw):
    """Quanh lúc quay thẳng mặt thì hoà dần với hình soi gương của chính nó, để chuyển sang phía kia không bị giật như lật tấm ảnh."""
    m = .5 * max(0., 1 - yaw / .14)
    if m <= .02:
        return img
    a, b = img.astype(np.float32), img[:, ::-1].astype(np.float32)
    al = a[..., 3:] * (1 - m) + b[..., 3:] * m
    px = (a[..., :3] * a[..., 3:] * (1 - m) + b[..., :3] * b[..., 3:] * m) / np.maximum(al, 1)
    return np.dstack([px, al]).clip(0, 255).astype(np.uint8)


def _slide(img, cx, r, cy):
    """Mặt trên hình lệch khỏi giữa đầu bao nhiêu: chọn mức trượt để lúc quay thẳng ra trước, hai mắt cân hai bên."""
    k = 24 / max(r, 1)
    y0, y1, reach = max(0, int(cy - r * .5)), int(cy + r * .7), int(r * .62)
    best = (1e9, .34)
    for s in np.linspace(.1, .5, 9):
        q = rounded(img[y0:y1], cx, r, 1., cy - y0, s)[:, max(0, cx - reach):cx + reach + 1, :3]
        q = cv2.GaussianBlur(cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), (0, 0), 1.2).astype(np.float32)
        best = min(best, (float(np.abs(q - q[:, ::-1]).mean()), float(s)))
    return best[1]


def rounded(img, cx, r, turned, cy=None, slide=.34):
    """Xoay hình quanh trục đứng như xoay một khối tròn: nét ở mặt trước trượt dần vào giữa, phần nhô ra ngoài (tóc, vạt áo) khuất dần sau lưng.

    turned: 0 = nhìn nghiêng như hình gốc, 1 = quay thẳng mặt về phía người xem. cy: tâm hộp sọ, để phần cằm thon dần thì trượt ít dần."""
    h, w = img.shape[:2]
    y = np.arange(h, dtype=np.float32)[:, None]
    d = np.arange(w, dtype=np.float32)[None] - cx
    if cy is not None:
        r = r * np.sqrt(np.clip(1 - (np.maximum(0, y - cy) / r) ** 2, .09, 1))
    u = np.clip(d / r, -1, 1)
    inner = d + slide * r * turned * (1 - u * u) ** 2  # sát mép thì giữ nguyên để nét viền không bị kéo dày
    outer = np.sign(d) * (r + (np.abs(d) - r) / (1 - .45 * turned))
    mx = np.broadcast_to(np.where(np.abs(d) <= r, inner, outer) + cx, (h, w)).astype(np.float32)
    return cv2.remap(img, mx, np.broadcast_to(y, (h, w)).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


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
