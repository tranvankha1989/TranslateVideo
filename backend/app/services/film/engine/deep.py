"""Bối cảnh vẽ sẵn (một bức tranh cho mỗi nơi trong phim) dựng thành cảnh có chiều sâu: máy quay đi thì vật gần trôi nhanh, vật xa trôi chậm.

Mỗi điểm trong tranh có một độ gần q: 0 là xa tít, 1 là ngang chỗ nhân vật đứng, lớn hơn 1 là gần người xem hơn.
Trong nhà: cả bức tranh là mặt trong của một căn phòng hộp nên đường thẳng luôn thẳng. Ngoài trời: tách thành vài lớp vật đứng, phần bị che thì vá lại.
"""
import os
import time
from pathlib import Path

import cv2
import numpy as np

from .draw import OX, OY, W, Ht

VERSION = "sau5"  # tăng khi đổi cách dựng chiều sâu
ROW = 1024        # phân tích ở cỡ này
SHARP = 3072      # hình cất lại cao chừng này để phóng gần vẫn nét
SCALE = 1.45      # mỗi hàng điểm (ở cỡ phân tích) bằng bao nhiêu đơn vị phim
STAND = .71       # người đứng ở hàng này của tranh: câu lệnh vẽ dặn chừa trống 40% phía dưới
PAD = .34         # khung phim dọc cao hơn tranh: nối thêm trời phía trên
CLOSE = 1.4 if Ht > W else 1.15  # máy quay gần ít nhất chừng này để không nhìn ra ngoài mép tranh
STAR = .75        # giống hình ngôi sao từ chừng này trở lên thì coi là có
LIFT = min(250., (Ht - OY) * .62)  # nâng máy nhiều nhất chừng này: chân nhân vật còn trong khung, và quá 250 thì cảnh chìm chậm hơn người (xem draw)
MODEL = "depth-anything/Depth-Anything-V2-Small-hf"


def is_place(name) -> bool:
    """Hình của một nơi trong phim (app dựng chiều sâu), khác ảnh nền người dùng tự kéo tự phóng."""
    return Path(str(name or "")).name.startswith("canh_")


def drawn_hour(name):
    """Bức này vẽ sẵn giờ nào; trống là không rõ."""
    part = Path(str(name)).stem.split("_")
    return part[1] if len(part) > 2 and part[1] in ("day", "dusk", "night") else None


def file_name(hour, inside: bool, code: str) -> str:
    """Tên hình mang sẵn giờ đã vẽ và trong nhà hay ngoài trời, nên tiến trình vẽ không cần hỏi thêm."""
    return f"canh_{hour or 'any'}_{'in' if inside else 'out'}_{code}.jpg"


# ── Đo độ sâu ───────────────────────────────────────────────────────────────
def _measure(img):
    """Bản đồ xa gần do mạng đo; không tải được mạng thì trả về None và dùng mặt phẳng sàn mặc định."""
    try:
        import torch
        from transformers import AutoModelForDepthEstimation

        net = AutoModelForDepthEstimation.from_pretrained(MODEL).eval()
        h, w = img.shape[:2]
        k = 770 / min(h, w)
        size = [int(round(x * k / 14)) * 14 for x in (h, w)]
        x = cv2.resize(img, size[::-1], interpolation=cv2.INTER_AREA)[..., ::-1].astype(np.float32) / 255
        x = ((x - np.float32([.485, .456, .406])) / np.float32([.229, .224, .225])).transpose(2, 0, 1)[None]
        with torch.no_grad():
            d = net(pixel_values=torch.from_numpy(x.copy())).predicted_depth[0].numpy()
        return cv2.resize(d.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    except Exception as exc:
        print("NOTE không đo được chiều sâu, dùng mặt sàn mặc định:", str(exc)[:160], flush=True)
        return None


def free(D, row: float) -> np.ndarray:
    """Ở hàng này của tranh, chỗ nào là mặt sàn trống: không phải bệ, lan can, tảng đá nhô lên, cũng không phải hố cầu thang."""
    h, w = D.shape
    lo, hi = np.percentile(D, (2, 98))
    band = (D[int((row - .015) * h):int((row + .015) * h)] - lo) / max(1e-6, hi - lo)
    off = np.abs(band - np.median(band[:, int(w * .3):int(w * .7)], 1, keepdims=True))
    return off.max(0) < .06


def standing(D) -> float:
    """Hàng đặt chân nhân vật: như câu lệnh vẽ dặn, còn vướng đồ vật thì bước lại gần người xem tới chỗ sàn trống đủ rộng."""
    if D is None:
        return STAND
    w, best = D.shape[1], (0., -STAND)
    for row in np.arange(STAND, .861, .01):
        room = float(free(D, row)[int(w * .14):int(w * .86)].mean())
        if room > .97:
            return float(row)
        best = max(best, (round(room, 2), -row))
    return abs(best[1])


def walkable(D, foot: float, w: int) -> tuple:
    """Từ cột nào tới cột nào của tranh là sàn trống liền một dải quanh giữa phòng: người chỉ đứng và đi trong khoảng này."""
    if D is None:
        return w * .16, w * .84
    ok = np.ones(w, bool)
    for row in np.arange(foot - .01, min(.93, foot + .07), .02):
        ok &= free(D, row)
    ok = cv2.morphologyEx(ok.astype(np.uint8)[None], cv2.MORPH_CLOSE, np.ones((1, max(3, w // 40)), np.uint8))[0] > 0
    edge = np.flatnonzero(np.diff(np.r_[0, ok.astype(np.int8), 0]))
    runs = [(b - a - .4 * abs((a + b) / 2 - w / 2), a, b) for a, b in zip(edge[::2], edge[1::2])]
    _, a, b = max(runs, default=(0, w * .16, w * .84))
    return (float(a), float(b)) if b - a > w * .36 else (w * .2, w * .8)


def _room(D):
    """Thử coi bức tranh là mặt trong của một căn phòng: sàn, hai vách, trần, vách cuối. Trả về thông số nếu khớp."""
    from scipy.optimize import least_squares

    h, w = D.shape
    ys, xs = np.mgrid[int(h * .02):int(h * .98):40j, int(w * .02):int(w * .98):40j]
    d = cv2.remap(cv2.GaussianBlur(D, (0, 0), 4), xs.astype(np.float32), ys.astype(np.float32), cv2.INTER_LINEAR)
    lo, hi = np.percentile(d, (2, 98))
    d = (d - lo) / max(1e-6, hi - lo)
    X, Y = xs / h, ys / h

    def model(p):
        xt, hz, a, l, r, u, wall, b = p
        return b + np.maximum.reduce([a * (Y - hz), l * (xt - X), r * (X - xt), u * (hz - Y), np.full_like(X, wall)])

    best = None
    for hz in (.48, .56):
        p0 = [w / h / 2, hz, 2.2, 1.6, 1.6, 1.2, .25, -.1]
        f = least_squares(lambda p: (model(p) - d).ravel(), p0, loss="soft_l1", f_scale=.05,
                          bounds=([w / h * .3, .36, .5, .2, .2, .05, .02, -1.5], [w / h * .7, .68, 9, 9, 9, 9, 2, .4]))
        if best is None or f.cost < best.cost:
            best = f
    off = np.abs(model(best.x) - d)
    return best.x, float(np.median(off)), float((off > .15).mean())


def _spread(v, ok):
    """Lấp chỗ trống bằng giá trị gần nhất."""
    _, lab = cv2.distanceTransformWithLabels((~ok).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    t = np.zeros(lab.max() + 1, np.float32)
    t[lab[ok]] = v[ok]
    f = t[lab]
    return np.where(ok, f, cv2.GaussianBlur(f, (0, 0), 9)).astype(np.float32)


def _even(v, ok, r=45):
    """Trong một lớp độ xa đổi thật êm, thân cây mới không uốn éo."""
    k = ok.astype(np.float32)
    return (cv2.GaussianBlur(np.where(ok, v, 0).astype(np.float32), (0, 0), r) + 1e-4 * _spread(v, ok)) / (cv2.GaussianBlur(k, (0, 0), r) + 1e-4)


def _patch(img, hole, sky=0):
    """Vá phần nền bị vật đứng trước che: nối nét ở cỡ nhỏ rồi rắc lại vân của vùng quanh đó.
    Phía trên hàng sky chỉ để màu êm: soi gương vân ở đó sẽ ra trăng và lá thứ hai lơ lửng giữa trời."""
    h, w = img.shape[:2]
    k = 320 / h
    small, m = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.resize(hole, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST)
    m = cv2.dilate((m > 0).astype(np.uint8), np.ones((3, 3), np.uint8))
    fill = cv2.inpaint(small, m, 7, cv2.INPAINT_TELEA)
    fill = cv2.resize(cv2.bilateralFilter(fill, 9, 40, 7), (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    near = cv2.dilate(hole, np.ones((61, 61), np.uint8)) & (1 - np.minimum(1, hole))
    grain = img.astype(np.float32) - cv2.GaussianBlur(img, (0, 0), 6).astype(np.float32)
    if near.any():  # vân lấy từ dải ngay cạnh, soi gương vào trong
        _, lab = cv2.distanceTransformWithLabels((hole > 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        at = np.zeros((lab.max() + 1, 2), np.int32)
        yy, xx = np.nonzero(hole == 0)
        at[lab[yy, xx]] = np.c_[yy, xx]
        gy, gx = np.mgrid[0:h, 0:w]
        ey, ex = at[lab][..., 0], at[lab][..., 1]
        fill += .8 * (np.arange(h) > sky)[:, None, None] * grain[np.clip(2 * ey - gy, 0, h - 1), np.clip(2 * ex - gx, 0, w - 1)] * (hole[np.clip(2 * ey - gy, 0, h - 1), np.clip(2 * ex - gx, 0, w - 1)] == 0)[..., None]
    g = np.maximum(cv2.GaussianBlur((hole > 0).astype(np.float32), (0, 0), 2), hole > 0)[..., None]
    return np.clip(fill * g + img * (1 - g), 0, 255).astype(np.uint8)


def _outdoor(img, D, foot=STAND):
    """Ngoài trời: mặt đất là mặt phẳng, vật đứng tách thành lớp. Trả về (chân trời, tầm mắt, các lớp từ xa tới gần)."""
    h, w = img.shape[:2]
    ys = np.arange(h)
    if D is None:
        hz, eye = .52, SCALE * ROW * (foot - .52)
        g = np.clip((ys - hz * h) * SCALE / eye, .1, 9)[:, None] * np.ones((1, w), np.float32)
        return hz, eye, [(img, None, cv2.GaussianBlur(g.astype(np.float32), (0, 0), 5))]
    base = np.percentile(D, 2)
    mid = np.array([np.median(D[y, int(w * .3):int(w * .7)]) for y in ys]) - base
    lo, hi = int(h * .72), int(h * .97)
    a, b = np.polyfit(ys[lo:hi], mid[lo:hi], 1)
    hz = float(np.clip(-b / a / h if a > 1e-6 else .52, .44, .58)) * h
    eye = SCALE * (foot * h - hz)
    slope = mid[lo:hi] @ (ys[lo:hi] - hz) / ((ys[lo:hi] - hz) ** 2).sum()
    calm = lambda p: np.where(p > 1, 1 + (p - 1) * .35, p)  # gần hơn chỗ người đứng thì dịu lại, khỏi trôi vụt
    p = calm(np.clip((D - base) / max(1e-6, slope * eye / SCALE), 0, 6))
    flat = np.clip((ys - hz) * SCALE / eye, 0, 9)
    g = calm(flat)
    ground = (np.abs(p - g[:, None]) < .22 + .25 * g[:, None]) & (ys[:, None] > hz)
    p = np.where(ground, g[:, None], p).astype(np.float32)
    stand = ~ground
    k = stand.astype(np.float32) * (p > .10)
    v = (7, int(h * .55) | 1)  # cả thân cây cùng một độ xa
    p = np.where(k > 0, .15 * p + .85 * cv2.blur(p * k, v) / np.maximum(1e-3, cv2.blur(k, v)), p).astype(np.float32)
    layers, cur, cp = [], img.copy(), p.copy()
    for c in (.55, .34):
        m = cv2.morphologyEx((stand & (p > c) & (cp > c)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        m = np.r_[False, st[1:, 4] > 2500][lab].astype(np.uint8)
        if m.mean() < .004:
            continue
        alpha = cv2.GaussianBlur(cv2.dilate(m, np.ones((3, 3), np.uint8)) * 255, (0, 0), .8)
        ok = cv2.erode(m, np.ones((5, 5), np.uint8)) > 0
        layers.append((cur, alpha, _even(cp, ok if ok.any() else m > 0)))
        hole = cv2.dilate(m, np.ones((13, 13), np.uint8))
        cur = _patch(cur, hole, hz)
        ok = hole == 0
        cp = np.minimum(_spread(cp, ok), np.maximum(g[:, None], c).astype(np.float32))
    far = cv2.GaussianBlur(np.minimum(cp, .3).astype(np.float32), (0, 0), 40)
    floor = np.where(ys[:, None] > hz, flat[:, None], 0.) * np.ones((1, w))
    layers.append((cur, None, cv2.GaussianBlur(np.where(ground | (floor > .3), floor, np.maximum(far, floor)).astype(np.float32), (0, 0), 5)))
    return hz / h, eye, layers[::-1]


def _star(img) -> int:
    """Gemini in một ngôi sao mờ ở góc phải dưới. Trả về bề rộng dải mép phải có ngôi sao, 0 là tranh không có."""
    h, w = img.shape[:2]
    k = 1024 / min(h, w)
    g = cv2.cvtColor(img[int(h - 200 / k):, int(w - 200 / k):], cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, (200, 200), interpolation=cv2.INTER_AREA).astype(np.float32)
    best = (0., 0)
    for r in range(12, 41, 2):
        y, x = np.abs(np.mgrid[-r - 3:r + 4, -r - 3:r + 4]) / r
        t = cv2.GaussianBlur((x ** .6 + y ** .6 < 1).astype(np.float32), (0, 0), .8)
        m = cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED)
        n = np.arange(len(m))
        m[np.abs(n[:, None] - n) > 5] = 0  # ngôi sao cách mép phải và mép dưới bằng nhau
        _, v, _, at = cv2.minMaxLoc(m)
        best = max(best, (v, 200 - at[0] + 1))
    return int(np.ceil(best[1] / k)) if best[0] > STAR else 0


def build(path: Path) -> dict:
    """Phân tích một bức tranh. Chậm (vài chục giây) nên kết quả được cất lại."""
    whole = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    if whole is None:
        raise ValueError("Không đọc được hình bối cảnh.")
    whole = whole[:, :whole.shape[1] - _star(whole)]
    ratio = whole.shape[1] / whole.shape[0]
    size = (round(ROW * ratio), ROW)
    img = cv2.resize(whole, size, interpolation=cv2.INTER_AREA if whole.shape[0] > ROW else cv2.INTER_CUBIC)
    D = _measure(img)
    foot = standing(D)
    room = _room(D) if D is not None and "_in_" in path.name else None
    if room and room[1] < .045 and room[2] < .16:
        xt, hz, a, l, r, u, wall, _ = room[0]
        eye = max(190., SCALE * ROW * (foot - hz))
        y, x = np.mgrid[0:size[1], 0:size[0]].astype(np.float32) / ROW
        near = lambda v: v / a * ROW * SCALE / eye  # độ gần của sàn là (y - hz)·cỡ / tầm mắt; các mặt khác quy theo cùng thước
        q = near(np.maximum.reduce([a * (y - hz), l * (xt - x), r * (x - xt), u * (hz - y), np.full_like(x, wall)]))
        layers, kind, xt = [(img, None, np.minimum(q, 3.5).astype(np.float32))], "room", xt / ratio
    else:
        hz, eye, layers = _outdoor(img, D, foot)
        kind, xt = "open", .5
    big = (round(SHARP * ratio), SHARP)
    sharp = cv2.resize(whole, big, interpolation=cv2.INTER_LANCZOS4 if whole.shape[0] < SHARP else cv2.INTER_AREA)
    if whole.shape[0] < SHARP:
        sharp = cv2.addWeighted(sharp, 1.6, cv2.GaussianBlur(sharp, (0, 0), 1.6), -.6, 0)
    out = {"measured": D is not None, "n": len(layers), "hz": hz, "eye": eye, "xt": xt, "kind": kind, "walk": np.array(walkable(D, foot, size[0])) / size[0]}
    for n, (c, alpha, p) in enumerate(layers):
        if c is not img:  # chỉ phần vá lại mới lấy từ hình nhỏ
            new = (np.abs(c.astype(np.int16) - img).max(2) > 3).astype(np.uint8)
            new = cv2.GaussianBlur(cv2.resize(cv2.dilate(new, np.ones((3, 3), np.uint8)), big).astype(np.float32), (0, 0), 2.5)[..., None]
            c = (sharp * (1 - new) + cv2.resize(c, big, interpolation=cv2.INTER_CUBIC) * new).astype(np.uint8)
        else:
            c = sharp
        if alpha is not None:
            alpha = np.clip((cv2.resize(alpha, big, interpolation=cv2.INTER_CUBIC).astype(np.float32) - 90) * 2.6, 0, 255).astype(np.uint8)
        if kind == "open":
            c, alpha, p = _taller(c, alpha, p, n == 0)
        out[f"c{n}"] = cv2.imencode(".jpg", c, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]
        if alpha is not None:
            out[f"a{n}"] = cv2.imencode(".png", alpha, [cv2.IMWRITE_PNG_COMPRESSION, 3])[1]
        out[f"p{n}"] = p.astype(np.float16)
    if kind == "open":
        out["hz"] = (hz + PAD) / (1 + PAD)
    return out


def _taller(c, a, p, far):
    """Nối thêm phía trên. Lớp xa nhất: màu trời kéo dài và vài ngôi sao (soi gương thì ra hai mặt trăng). Lớp gần: tán cây soi gương."""
    t, u = int(c.shape[0] * PAD), int(p.shape[0] * PAD)
    p = cv2.copyMakeBorder(p, u, 0, 0, 0, cv2.BORDER_REPLICATE)
    if not far:
        return cv2.copyMakeBorder(c, t, 0, 0, 0, cv2.BORDER_REFLECT_101), cv2.copyMakeBorder(a, t, 0, 0, 0, cv2.BORDER_REFLECT_101), p
    row = cv2.GaussianBlur(np.median(c[:max(8, c.shape[0] // 60)], 0, keepdims=True).astype(np.float32), (0, 0), c.shape[1] / 14)
    dark = row.mean() < 90
    top = np.repeat(row, t, 0) * np.linspace(.72 if dark else .9, 1, t, dtype=np.float32)[:, None, None]
    if dark:
        rng = np.random.default_rng(5)
        for x, y, r in zip(rng.uniform(0, c.shape[1], 70), rng.uniform(0, t, 70), rng.uniform(1.2, 3.4, 70)):
            cv2.circle(top, (int(x), int(y)), int(r) + 1, (235, 225, 205), -1, cv2.LINE_AA)
    v = int(t * .12)
    k = np.linspace(0, 1, v, dtype=np.float32)[:, None, None]
    c = c.copy()
    c[:v] = (top[-1:] * (1 - k) + c[:v] * k).astype(np.uint8)
    return np.vstack([top.astype(np.uint8), c]), None, p


# ── Cất và đọc ──────────────────────────────────────────────────────────────
def _file(image: Path, cache: Path) -> Path:
    return cache / f"{VERSION}_{image.stem}_{image.stat().st_size:x}.npz"


def prepare(image: Path, cache: Path) -> Path:
    """File đã dựng chiều sâu. Nhiều tiến trình cùng cần thì một tiến trình làm, các tiến trình khác đợi."""
    path = _file(image, cache)
    rough = path.with_suffix(".tam.npz")  # bản dựng lúc chưa tải được mạng đo chiều sâu: dùng tạm một ngày rồi thử lại
    ready = lambda: path if path.is_file() else rough if rough.is_file() and time.time() - rough.stat().st_mtime < 86400 else None
    if got := ready():
        return got
    cache.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(".khoa")
    for _ in range(600):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 240:  # tiến trình trước bị tắt giữa chừng
                    lock.unlink(missing_ok=True)
            except OSError:
                pass
            time.sleep(.5)
            if got := ready():
                return got
    try:
        if got := ready():
            return got
        out = build(image)
        to = path if out.pop("measured") else rough
        tmp = path.with_name(f"{path.stem}.{os.getpid()}.dang")
        with open(tmp, "wb") as f:
            np.savez(f, **out)
        os.replace(tmp, to)
        for old in cache.glob(f"sau*_{image.stem}_*.npz"):  # bản dựng theo cách cũ
            if not old.name.startswith(VERSION):
                old.unlink(missing_ok=True)
        return to
    finally:
        lock.unlink(missing_ok=True)


def load(image: Path, cache: Path, hour=None) -> dict:
    from .backgrounds import HOURS, tone

    z = np.load(prepare(image, cache))
    recolor = hour in HOURS and drawn_hour(image) not in (None, hour)  # tranh trong nhà, hang động không ghi giờ thì để nguyên
    layers = []
    for n in range(int(z["n"])):
        c = cv2.imdecode(z[f"c{n}"], cv2.IMREAD_COLOR)
        layers.append((tone(c, *HOURS[hour]) if recolor else c, cv2.imdecode(z[f"a{n}"], cv2.IMREAD_GRAYSCALE) if f"a{n}" in z.files else None, z[f"p{n}"].astype(np.float32)))
    return {"deep": Deep(layers, float(z["hz"]), float(z["eye"]), float(z["xt"]), str(z["kind"]), z["walk"]), "fg": None}


# ── Máy quay đi trong tranh ─────────────────────────────────────────────────
STEP = 8  # tính đường nhìn thưa rồi nội suy
_gx, _gy = np.meshgrid(np.arange(0, W + STEP, STEP, np.float32), np.arange(0, Ht + STEP, STEP, np.float32))


class Deep:
    def __init__(s, layers, hz, eye, xt, kind, walk=(.2, .8)):
        s.layers, s.eye, s.kind = layers, eye, kind
        s.h, s.w = layers[0][0].shape[:2]
        s.small = layers[0][2].shape[0] / s.h
        s.k = SCALE * s.small  # một điểm ảnh lớn bằng bao nhiêu đơn vị phim
        s.hz, s.ox, s.mid, s.sway = hz * s.h, xt * s.w, 0., 0.
        s.walk = [(float(x) - xt) * s.w * s.k for x in walk]  # mép trái, mép phải của sàn trống, theo đơn vị phim
        p = layers[0][2]
        s.rim = [float(np.percentile(r, 80)) for r in (p[:, :3], p[:, -3:], p[:3], p[-3:])]  # bốn mép tranh gần người xem cỡ nào
        grow = lambda z, q: max(.04, 1 - (1 - 1 / z) * q)
        fits = lambda z: OX * grow(z, s.rim[0]) / s.rim[0] + (W - OX) * grow(z, s.rim[1]) / s.rim[1] <= s.w * s.k * (1 / s.rim[0] + 1 / s.rim[1]) / 2
        s.near = next((z for z in np.arange(CLOSE, 1.8, .02) if fits(z)), 1.8)  # gần chừng này thì bề ngang tranh phủ kín khung hình

    def follow(s, S):
        """Đặt giữa tranh vào giữa đường máy quay đi, và giữ máy đủ gần để không nhìn ra ngoài mép tranh.
        Trong nhà thì người và tranh chung một không gian: tranh đứng yên một chỗ, máy dừng ở mép tranh thì người cũng dừng theo, không trượt trên sàn."""
        C = S.CAM
        if s.kind == "room":
            C[:, 2] = np.maximum(C[:, 2], s.near)
            C[:, 0] = [s.inside(z, x, y)[1] for x, y, z in C]
        else:
            s.mid = float(C[:, 0].min() + C[:, 0].max()) / 2
        # máy hạ thấp thì chân khung hình nhìn quá mép dưới của tranh: nâng máy lên vừa đủ
        z, q, low = C[:, 2], max(.5, float(np.median(s.layers[0][2][-3:]))), (s.h - s.hz) * s.k
        lens = np.ones(len(z)) if s.kind == "room" else np.maximum(1., z / 2)
        m = lens / np.maximum(.04, 1 - (1 - lens / z) * q) if s.kind == "room" else np.maximum(lens * np.minimum(1 / np.maximum(.25, 1 - (1 - lens / z) * q), z / lens * 1.5), np.minimum(z, 1.))
        C[:, 1] = np.maximum(C[:, 1], np.minimum(((Ht - OY) / m - low) / q + s.eye, LIFT / np.maximum(1., z)))
        C[:, 1] = [s.level(z, x, y) for x, y, z in C]

    def inside(s, z, cx, cy):
        """Trong nhà, hang động: máy lùi hay lia quá mép tranh thì phần thiếu bị soi gương, lộ vệt ráp và thấy cả nền trên trần.
        Nền giữ độ gần tối thiểu và dừng lia ở mép tranh; người vẫn theo máy quay thật."""
        cy, z = cy * z / max(z, s.near), max(z, s.near)  # nền phóng gần hơn người thì mặt sàn vẫn phải ngang chân người
        m = [1 / max(.04, 1 - (1 - 1 / z) * q) for q in s.rim]
        a, b, t, u = s.rim
        keep = lambda x, lo, hi: float(np.clip(x, lo, hi)) if lo <= hi else (lo + hi) / 2
        cx = keep(cx, (OX / m[0] - s.ox * s.k) / a, ((s.w - s.ox) * s.k - (W - OX) / m[1]) / b)
        low = ((Ht - OY) / m[3] - (s.h - s.hz) * s.k) / u + s.eye   # dưới mức này thì nhìn quá mép dưới
        return z, cx, max(low, min(cy, (s.hz * s.k - OY / m[2]) / t + s.eye))

    def level(s, z, cx, cy):
        """Độ cao máy để chân người đặt đúng mặt sàn trong tranh, kể cả khi nền phải dừng ở mép."""
        if s.kind != "room":
            return cy
        zoom, _, y = s.inside(z, cx - s.mid, cy)
        return y * zoom / z

    def draw(s, v):
        room = s.kind == "room"
        z = v.z
        lens = 1. if room else max(1., z / 2)  # ngoài trời: gần quá thì phóng ống kính thay vì đi tới, đất dưới chân khỏi kéo vệt
        d = 1 - lens / z
        cx, cy = v.cx - s.mid, v.cy if v.cy < 250 or room else 250 + (v.cy - 250) * .25  # bay lên cao thì cảnh dưới đất chìm chậm hơn
        if room:
            z, cx, cy = s.inside(z, cx, cy)
            d = 1 - 1 / z
        gx, gy, f = _gx - OX - v.dx, _gy - OY - v.dy, None
        for c, a, p in s.layers:
            def at(q):
                m = 1 / np.maximum(.04 if room else .25, 1 - d * q)
                m = m if room else np.maximum(m, z) if z < 1 else lens * np.minimum(m, z / lens * 1.5)
                return (gx / m + cx * q + s.sway * (1 - q)) / s.k + s.ox, (gy / m - (cy - s.eye) * q) / s.k + s.hz

            def over(q):
                x, y = at(q)
                return cv2.remap(p, (x * s.small).astype(np.float32), (y * s.small).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101) - q

            lo, hi = float(p.min()), float(p.max()) + .02
            q = np.full(gx.shape, lo, np.float32)
            if hi - lo > .03:  # dò từ gần ra xa, gặp vật đầu tiên thì dừng, rồi thu hẹp lại cho mịn
                Q = np.linspace(hi, lo, 24)
                done, q0 = np.zeros(q.shape, bool), np.full_like(q, Q[0])
                r0, near, far = over(q0), np.full_like(q, lo), np.full_like(q, lo)
                for t in Q[1:]:
                    q1 = np.full_like(q, t)
                    r1 = over(q1)
                    hit = ~done & (r1 >= 0)
                    near[hit], far[hit] = q0[hit], t
                    done |= hit
                    if done.all():
                        break
                    q0, r0 = q1, r1
                for _ in range(5):
                    m = (near + far) / 2
                    inside = over(m) >= 0
                    far, near = np.where(inside, m, far), np.where(inside, near, m)
                q = np.where(done, (near + far) / 2, lo).astype(np.float32)
            x, y = at(cv2.GaussianBlur(q, (0, 0), .6 if room else 1.2))
            x, y = (cv2.warpAffine(t.astype(np.float32), np.float32([[STEP, 0, 0], [0, STEP, 0]]), (W, Ht), flags=cv2.INTER_LINEAR) for t in (x, y))
            I = cv2.remap(c, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            if a is None:
                f = I
                continue
            al = cv2.remap(a, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101).astype(np.float32) / 255
            f = cv2.blendLinear(I, f, al, 1 - al)
        return f
