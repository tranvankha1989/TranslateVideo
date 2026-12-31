"""Các góc quay của một nhân vật: chính diện, sau lưng, máy thấp, máy cao. Mỗi góc là một hình đứng yên AI vẽ, chỉ dùng cho đoạn chen ngắn;
đi lại, đánh nhau và nói dài vẫn quay góc nghiêng bằng con rối. Áo choàng và vũ khí do app gắn thêm, không nằm trong hình."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import arms, weapon_art
from .draw import OX, OY, TALL, Ht, W

KINDS = ("front", "back", "low", "high")
GAP = {"front": 30, "low": 240, "back": 180, "high": 210}  # cách đoạn chen trước ít nhất bấy nhiêu nhịp để không thành trình chiếu ảnh; câu then chốt và cái trừng mắt được ưu tiên
STARE = 34      # khoảng lặng thêm vào sau câu nói để cho xem góc thấp, góc cao


# ── cắt tấm hình ──
def _white(img):
    """Nền trắng: tô loang từ viền, mép tính độ trong theo nét mực để không còn viền trắng."""
    c = img[..., :3].astype(np.float32)
    n, label = cv2.connectedComponents((c.min(2) > 236).astype(np.uint8), connectivity=4)
    edge = np.unique(np.r_[label[0], label[-1], label[:, 0], label[:, -1]])
    m = (~np.isin(label, edge[edge > 0])).astype(np.uint8)
    core = cv2.erode(m, np.ones((3, 3), np.uint8), iterations=2)
    a = np.where(core > 0, 1., np.where(m > 0, np.clip((255 - c.min(2)) / 200, 0, 1), 0))[..., None]
    col = np.where(a > .02, (c - 255 * (1 - a)) / np.maximum(a, .02), 0).clip(0, 255)
    return np.dstack([col, a * 255]).astype(np.uint8)


def cut(data: bytes) -> list[np.ndarray]:
    """Tấm bốn hình toàn thân xếp ngang -> bốn hình rời, từ trái sang phải."""
    from .puppet import decode
    from .sheet import _clear

    img = decode(np.frombuffer(data, np.uint8))
    k = min(1, 2800 / max(img.shape[:2]))
    if k < 1:
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    rim = np.concatenate([img[:4, :, :3].reshape(-1, 3), img[-4:, :, :3].reshape(-1, 3)])
    solid_back = img.shape[2] == 3 or (img[..., 3] > 250).all()
    img = _white(img) if solid_back and np.median(rim, 0).min() > 236 else _clear(img)
    h, w = img.shape[:2]
    n = max(3, int(max(h, w) * .003)) | 1
    count, label, stat, _ = cv2.connectedComponentsWithStats(cv2.dilate((img[..., 3] > 110).astype(np.uint8), np.ones((n, n), np.uint8)))
    big = [i for i in range(1, count) if stat[i, 3] > h * .4]
    big = sorted(big, key=lambda i: stat[i, 0])
    if len(big) != len(KINDS) or max(stat[i, 2] for i in big) > w * .45:
        raise ValueError(f"Câu lệnh góc quay cần bốn hình toàn thân đứng rời nhau, tấm này tách được {len(big)}. Hãy dán đúng tấm hình góc quay, hoặc bảo AI vẽ lại, chừa khoảng trống rộng giữa các hình.")
    out = []
    for i in big:
        x, y, bw, bh = stat[i, :4]
        p = img[y:y + bh, x:x + bw].copy()
        p[label[y:y + bh, x:x + bw] != i, 3] = 0
        ys, xs = np.where(p[..., 3] > 20)
        out.append(p[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
    return out


# ── đo hình ──
def _palette(path: str) -> np.ndarray:
    im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None or im.ndim < 3 or im.shape[2] < 4:
        raise ValueError(path)
    lab = cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2LAB)[im[..., 3] > 128]
    h = cv2.GaussianBlur(np.histogramdd(lab, bins=(4, 16, 16), range=((0, 256),) * 3)[0].astype(np.float32), (3, 3), 0)
    return h / max(1., h.sum())


@lru_cache(maxsize=64)
def same_clothes(body: str, views: tuple) -> bool:
    """Bốn góc quay có cùng màu áo quần với hình chính không. AI vẽ góc quay theo bộ đồ khác thì bỏ, kẻo đang nói bỗng đổi áo."""
    try:
        main = _palette(body)
        return not views or float(np.mean([np.minimum(main, _palette(v)).sum() for v in views])) > .68
    except (ValueError, OSError, cv2.error):
        return True


@lru_cache(maxsize=24)
def _figure(path, stamp):
    from .sheet import guess_joints

    im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    if im.shape[2] == 3:
        im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
    h, w = im.shape[:2]
    J = {k: np.array([x * w, y * h]) for k, (x, y) in guess_joints(im).items()}
    r = max(20., (J["neck"][1] - J["head"][1]) / 2)
    y = int(min(h - 1, J["neck"][1] + .062 * h))  # bề ngang hai vai
    row, cx = im[y, :, 3] > 110, int(J["neck"][0])
    a = b = cx
    while a > 0 and row[a - 1]:
        a -= 1
    while b < w - 1 and row[b + 1]:
        b += 1
    a, b = max(a, cx - 1.5 * r), min(b, cx + 1.5 * r)
    if b - a < r:
        a, b = cx - r * .9, cx + r * .9
    J.update(shoulder_a=np.array([a, y], float), shoulder_b=np.array([b, y], float))
    return im, J, r, _mouth(im, J, r)


def figure(path):
    return _figure(path, Path(path).stat().st_mtime_ns)


def _mouth(im, J, r):
    """Miệng trên hình chính diện: nét ngang nằm giữa trục mặt, trên cằm. Không thấy chắc chắn (râu, mặt nạ) thì thôi."""
    cx, cy = J["neck"][0], J["neck"][1] - r
    x0, x1, y0, y1 = int(cx - .4 * r), int(cx + .4 * r), int(cy + .3 * r), int(cy + .93 * r)
    box = im[max(0, y0):y1, max(0, x0):x1]
    if box.size == 0 or (box[..., 3] < 200).mean() > .1:
        return None
    px = cv2.GaussianBlur(box[..., :3], (0, 0), max(.6, r / 150)).astype(np.float32)
    skin = np.median(px.reshape(-1, 3), 0)
    if (np.abs(px - skin).max(2) < 26).mean() < .55:  # vùng này không phải da trơn
        return None
    m = (np.linalg.norm(px - skin, axis=2) > 20).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    best = None
    for x, y, bw, bh, _ in st[1:]:
        mid = x + bw / 2 + x0
        if .07 * r < bw < .6 * r and bh < bw * .9 and abs(mid - cx) < .12 * r and y > 2 and y + bh < m.shape[0] - 1 and (best is None or bw > best[2]):
            best = (mid, y + bh / 2 + y0, bw)
    return None if best is None else (*best, tuple(float(k) for k in skin))


# ── vẽ một hình ──
def _speak(im, mouth, r, amp):
    if not mouth or amp < .1:
        return im
    im = im.copy()
    x, y, wide, skin = mouth
    at = lambda px, py: (int(px * 16), int(py * 16))
    size = lambda a, b: (int(a * 16), int(b * 16))
    ink, wd = (26, 14, 12, 255), max(2, int(r * .028))
    cv2.ellipse(im, at(x, y), size(max(wide * .75, r * .16), r * .075), 0, 0, 360, (*skin, 255), -1, 16, 4)
    a, b = r * (.10 + .035 * amp), r * (.03 + .11 * amp)
    c = at(x, y + b * .25)
    cv2.ellipse(im, c, size(a, b), 0, 0, 360, (70, 40, 120, 255), -1, 16, 4)
    if b > r * .07:
        cv2.ellipse(im, at(x, y + b * .75), size(a * .62, b * .36), 0, 0, 360, (120, 110, 225, 255), -1, 16, 4)
    cv2.ellipse(im, c, size(a, b), 0, 0, 360, ink, wd, 16, 4)
    return im


def _sway(im, J, r, i, gain):
    """Tóc, dải buộc nằm ngoài vòng đầu bay nhẹ; mặt và thân đứng yên."""
    h, cx, top = int(min(im.shape[0], J["neck"][1] + .8 * r)), J["neck"][0], J["neck"][1] - r
    y, x = np.mgrid[0:h, 0:im.shape[1]].astype(np.float32)
    far = np.clip((np.abs(x - cx) - 1.02 * r) / r, 0, 1) * np.clip((h - y) / (.3 * r), 0, 1) * np.clip((y - top + 1.2 * r) / (.4 * r), 0, 1)
    if not far.any():
        return im
    dy = far ** 1.3 * r * gain * (.10 * np.sin(i / 6.5 - far * 3.2) + .04 * np.sin(i / 3.7 - far * 5))
    out = im.copy()
    out[:h] = cv2.remap(im, x, y + dy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return out


HEM = {None: (14, -52), "plain": (2, 2), "royal": (2, 2), "star": (2, 2), "split": (2, 2), "short": (2, 2), "feather": (40, -26), "bat": (46, -40), "flame": (52, -46)}


def _cape(im, J, r, look, i, back):
    """Áo choàng phủ từ hai vai xuống; nhìn từ trước thì xoè ra sau lưng."""
    h, w = im.shape[:2]
    pad, u, style = int(2.1 * r), h / 1362, look.get("cape_style")
    col, trim = np.array(look["cape"], float), look.get("cape_trim")
    out = np.zeros((h, w + 2 * pad, 4), np.uint8)
    top = [J["shoulder_a"] + [pad + .07 * r, -.16 * r], J["shoulder_b"] + [pad - .07 * r, -.16 * r]]
    neck = J["neck"] + [pad, .18 * r]
    long, n = (560 if back else 520) * u * (.62 if style == "short" else 1), 26
    out_l, out_r = (95 * u, 60 * u) if back else (150 * u, 40 * u)
    wave = lambda s, t: np.sin(i / 9 + s * 3 + t) * 18 * u
    L = [top[0] + [-out_l * s ** .8 + wave(s, 0) * s, long * s] for s in np.linspace(0, 1, n)]
    R = [top[1] + [out_r * s ** .8 + wave(s, .8) * s, long * s] for s in np.linspace(0, 1, n)]
    lo, hi = HEM.get(style, HEM["plain"])
    hem = [L[-1] * (1 - j / 14) + R[-1] * j / 14 + [wave(1, j / 7) * .4, (hi if j % 2 else lo + (10 * np.sin(j * 2.3) if lo > 5 else 0)) * u] for j in range(1, 14)]
    if style == "split":
        hem[6] = hem[6] - [0, long * .5]
    slope = lambda s: [neck * (1 - t) ** 2 + 2 * t * (1 - t) * (neck * .45 + s * .55 + [0, -.05 * r]) + s * t * t for t in np.linspace(0, 1, 9)]
    P = np.array(slope(top[0]) + L[1:] + hem + R[:0:-1] + slope(top[1])[::-1])
    q = np.round(P * 16).astype(np.int32)
    m = np.zeros(out.shape[:2], np.uint8)
    cv2.fillPoly(m, [q], 255, 16, 4)
    shade = np.ones(out.shape[:2], np.float32)
    for s, dark in ((.18, .72), (.42, .78), (.66, .72), (.86, .8)):  # nếp vải
        a, b = top[0] * (1 - s) + top[1] * s, L[-1] * (1 - s) + R[-1] * s
        t = np.linspace(.06, 1, 14)
        c = [a * (1 - v) + b * v + [wave(v, s * 2) * v, 0] for v in t]
        wd = [(3 + 17 * v) * u for v in t]
        fold = np.array([p - [d, 0] for p, d in zip(c, wd)] + [p + [d * .5, 0] for p, d in zip(c[::-1], wd[::-1])])
        one = np.zeros_like(m)
        cv2.fillPoly(one, [np.round(fold * 16).astype(np.int32)], 255, 16, 4)
        shade *= 1 - one / 255. * (1 - dark)
    out[..., :3] = np.clip(col * shade[..., None], 0, 255)
    if style not in (None, "short") and trim:
        cv2.polylines(out, [np.round(np.array([L[-1], *hem, R[-1]]) * 16).astype(np.int32)], False, (*trim, 255), max(2, int(16 * u)), 16, 4)
    out[..., 3] = m
    cv2.polylines(out, [q], True, (*(float(k) for k in col * .3), 255), max(2, int(7 * u)), 16, 4)
    return out, pad


def _over(f, im, M):
    small = np.hypot(M[0, 0], M[0, 1]) < .7
    a = im[..., 3:].astype(np.float32) / 255
    q = cv2.warpAffine(np.dstack([im[..., :3] * a, a]).astype(np.float32), M, (W, Ht), flags=cv2.INTER_AREA if small else cv2.INTER_LINEAR)
    return np.clip(f * (1 - q[..., 3:]) + q[..., :3], 0, 255).astype(np.uint8)


def _weapon(f, c, J, r, s, M, side, q, back):
    """Món đang đeo thì đeo, đang cầm thì cán nằm sau bàn tay."""
    from .stage import gem, last

    kd = c.carried(q) if not c.out(q) else last(c.wpn, q)
    if kd not in arms.ARMS:
        return
    to = lambda p: M[:, :2] @ np.asarray(p, float) + M[:, 2]
    z, neck, hip = s * r / 62, J["neck"], J["hip"]
    art = weapon_art.of(c.look, kd) if kd in arms.SHEATH else None
    if c.out(q):
        if arms.ARMS[kd].use not in ("blade", "pole"):
            return
        for n in (0, 1) if arms.ARMS[kd].dual else (0,):
            hand = J["hand_b" if n else "hand_a"]
            way = np.array([.42 if n else -.42, 1.])
            a, b = to(hand), to(hand + way * 100)
            weapon_art.show(c.look, f, None, kd, a, b, z, side, q)
        return
    hung = arms.STOW.get(kd)
    if hung == "hide":
        return
    pole = arms.ARMS[kd].use == "pole" or hung in ("sling", "shaft", "cross")
    for n in (1, 0) if arms.ARMS[kd].dual else (0,):
        flip = -1 if n else 1
        if pole:  # chéo sau lưng, đầu cán ló trên vai
            a, b = neck + [-flip * .2 * r, 1.6 * r], neck + [flip * .75 * r, -.1 * r]
        else:     # bên hông, đuôi vỏ chếch ra sau
            a, b = hip + [-flip * .62 * r, -.75 * r], hip + [-flip * 2.1 * r, .95 * r]
        if kd in arms.SHEATH:
            if art:
                weapon_art.sheath(f, None, art, kd, to(a), to(b), z, side, q, True, None)
            else:
                arms.scabbard(f, None, kd, to(a), to(b), z, side, q, True, None)
        else:
            weapon_art.show(c.look, f, None, kd, to(a), to(b), z, side, q, 0, True, gem(c) if kd in arms.MAGIC else None)


def _person(f, S, c, kind, i, q, at, px, s, flip=False, mouth=0., blur=0.):
    """Điểm `at` (tính theo đầu: x, y theo bán kính đầu từ tâm đầu) nằm ở px trên khung; s = bán kính đầu trên khung."""
    im, J, r, lips = figure(c.look["angles"][kind])
    k, d = s / r, -1 if flip else 1
    o = J["neck"] + [at[0] * r, (at[1] - 1) * r]
    A = np.array([[k * d, 0.], [0., k * (1 + .0035 * np.sin(i / 13))]])
    M = np.column_stack([A, np.array(px, float) - A @ o])
    im = _speak(im, lips, r, mouth) if kind == "front" else im
    im = _sway(im, J, r, i, 1.6 if S.wind else 1.)
    g = f.copy() if blur else f
    base = g.copy() if blur else None
    back = kind == "back"
    cp = None
    if c.look.get("cape"):
        cp, pad = _cape(im, J, r, c.look, i, back)
        B = np.column_stack([A, M[:, 2] - A @ [pad, 0.]])
    if cp is not None and not back:
        g = _over(g, cp, B)
    if not back or c.out(q):
        _weapon(g, c, J, r, k, M, d, q, back)
    g = _over(g, im, M)
    if back and cp is not None:
        g = _over(g, cp, B)
        head = im.copy()  # đầu, tóc, khăn nằm trên áo choàng
        y, x = np.mgrid[0:im.shape[0], 0:im.shape[1]]
        n = J["neck"]
        keep = np.clip((n[1] + .22 * r - y) / 3, 0, 1) * ((np.abs(x - n[0]) < .85 * r) | (y < n[1] - .25 * r))
        head[..., 3] = (head[..., 3] * keep).astype(np.uint8)
        g = _over(g, head, M)
    if back and not c.out(q):
        _weapon(g, c, J, r, k, M, d, q, back)
    if blur:  # chỉ làm mờ người, không làm mờ cảnh phía sau
        m = (np.abs(g.astype(np.int16) - base).max(2) > 0).astype(np.float32)
        m = cv2.GaussianBlur(m, (0, 0), blur)[..., None]
        g = np.clip(base * (1 - m) + cv2.GaussianBlur(g, (0, 0), blur) * m, 0, 255).astype(np.uint8)
    return g


# ── dựng khung ──
def _back(S, i, cam, way=0):
    """Chỉ riêng bối cảnh, nhìn từ máy quay cam."""
    from .stage import V2, nen, swung

    if not S.nen:
        return np.full((Ht, W, 3), 14, np.uint8)
    return nen(S.nen, V2(*cam, 0, 0), swung(S.nen, S.art, way))


def _level(S, i, z):
    """Độ cao máy: không thấp hơn mức máy chính đã tính cho tranh này."""
    return max(215., float(S.CAM[i][1]))


def _ground(S, i):
    """Mặt đất nhìn từ trên xuống, lấy từ phần đất của bối cảnh."""
    if getattr(S, "soil", None) is None:
        f = _back(S, i, (float(S.CAM[i][0]), _level(S, i, 1.), 1.))
        y0, y1 = int(OY + .06 * (Ht - OY)), int(OY + .52 * (Ht - OY))
        g = cv2.resize(f[y0:y1, int(W * .13):int(W * .87)], (W, Ht), interpolation=cv2.INTER_CUBIC)
        a = np.float32([[0, 0], [W, 0], [W * .80, Ht], [W * .20, Ht]])
        b = np.float32([[0, 0], [W, 0], [W, Ht], [0, Ht]])
        S.soil = cv2.warpPerspective(g, cv2.getPerspectiveTransform(a, b), (W, Ht), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    return S.soil


def _look_up(f, k=.3):
    """Nhìn từ dưới lên: cảnh vật chụm dần về phía trên."""
    a = np.float32([[-W * k, 0], [W * (1 + k), 0], [W * .92, Ht], [W * .08, Ht]])
    b = np.float32([[0, 0], [W, 0], [W, Ht], [0, Ht]])
    return cv2.warpPerspective(f, cv2.getPerspectiveTransform(a, b), (W, Ht), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REFLECT)


def active(S, q):
    return next((x for x in getattr(S, "inserts", ()) if x["t0"] <= q < x["t1"]), None)


def shot(S, i, x, world):
    """Vẽ một đoạn chen. world(i, cam, bỏ ai) vẽ sân khấu bình thường bằng máy quay khác."""
    q, c, kind = S.CLK[i], x["who"], x["kind"]
    u = float(np.clip((q - x["t0"]) / max(1., x["t1"] - x["t0"]), 0, 1))
    who, amp = S.talk(i)
    unit = W / 1080 if TALL else Ht / 1080
    ax, side = float(c.x(q)), 1 if c.f(q) >= 0 else -1
    if kind == "back":  # qua vai người nghe, nhìn sang người nói
        o = x["other"]
        way = 1 if c.x(q) > o.x(q) else -1  # người quay lưng đứng bên phải khung hay bên trái
        z = (1.95 if TALL else 1.75) / o.k ** .5 * (1 + .05 * u)
        cam = (o.x(q) + way * (.15 if TALL else .12) * W / z, max(float(S.CAM[i][1]), 188 * o.k), z)
        f = world(i, cam, c)
        r = 178 * unit
        return _person(f, S, c, "back", i, q, (0, 0), (W / 2 + way * ((.33 if TALL else .27) * W + 10 * u), Ht * (.42 if TALL else .46)), r, way > 0, blur=2.2)
    if kind == "front":
        r = (205 + 16 * u) * unit
        f = cv2.GaussianBlur(_back(S, i, (ax, _level(S, i, 2.4), 2.4), side), (0, 0), 6)
        return _person(f, S, c, "front", i, q, (0, 0), (W / 2, Ht * (.37 if TALL else .40)), r, mouth=amp if who == c.id else 0)
    if kind == "low":
        f = _look_up(_back(S, i, (ax, _level(S, i, 1.4) + 110, 1.4), side))
        return _person(f, S, c, "low", i, q, (0, 1), (W * .5, Ht * (.36 if TALL else .42)), (172 + 12 * u) * unit, side < 0)
    f = _ground(S, i)
    f = cv2.warpAffine(f, cv2.getRotationMatrix2D((W / 2, Ht / 2), -3 * side, 1.14 - .03 * u), (W, Ht), borderMode=cv2.BORDER_REFLECT)
    r = (128 if TALL else 78) * unit * (1 - .06 * u)
    ov, foot = f.copy(), (W * .5, Ht * (.74 if TALL else .88))
    cv2.ellipse(ov, (int(foot[0]), int(foot[1] - .1 * r)), (int(2.2 * r), int(.55 * r)), 0, 0, 360, (40, 44, 48), -1, 16)
    f = cv2.addWeighted(cv2.GaussianBlur(ov, (0, 0), 14), .5, f, .5, 0)
    im, J, r0, _ = figure(c.look["angles"]["high"])
    return _person(f, S, c, "high", i, q, (0, (im.shape[0] - J["neck"][1]) / r0 + 1), foot, r, side < 0)


def heads(S, q, x):
    """Đầu người trong đoạn chen nằm ở đâu trên khung (0..1), để đặt bong bóng thoại; None là vẫn như máy chính."""
    if x["kind"] == "back":
        o = x["other"]
        way = 1 if x["who"].x(q) > o.x(q) else -1
        return {o.id: [.5 - way * (.15 if TALL else .12), .34]}
    return {x["who"].id: [.5, {"front": .37 if TALL else .40, "low": .28, "high": .3}[x["kind"]]]}


# ── chọn góc ──
def has(c, kind):
    return kind in (c.look.get("angles") or {})


def add(S, kind, who, t0, t1, other=None):
    """Thêm một đoạn chen nếu đoạn trước đã đủ xa; trả về có thêm hay không. other = người đang nói, khi quay qua vai người nghe."""
    if not has(who, kind) or t1 - t0 < 16 or any(t0 < x["t1"] + GAP[kind] for x in S.inserts):
        return False
    S.inserts.append({"kind": kind, "who": who, "t0": t0, "t1": t1, "other": other})
    return True
