"""Một tấm hình AI vẽ (dáng đứng, các khuôn mặt, biểu tượng kỹ năng trên nền trơn) -> cắt rời từng món."""
import cv2
import numpy as np

from .puppet import SIZE, _cut_out, decode, separate

MAX_PIECES = 30


def single(data: bytes) -> np.ndarray:
    """Hình một vật duy nhất (linh thú, thần binh): bỏ nền, bỏ ngôi sao và chữ lẻ ở góc, cắt sát."""
    img = _clear(decode(np.frombuffer(data, np.uint8)))
    n = max(3, int(max(img.shape[:2]) * .02)) | 1
    _, label, stat, _ = cv2.connectedComponentsWithStats(cv2.dilate((img[..., 3] > 110).astype(np.uint8), np.ones((n, n), np.uint8)))
    if len(stat) < 2 or stat[1:, 4].max() < img.shape[0] * img.shape[1] * .01:
        raise ValueError("Không tách được vật nào trong hình. Hãy dùng hình có nền một màu, vật nằm gọn trong khung.")
    keep = [i for i in range(1, len(stat)) if stat[i, 4] > stat[1:, 4].max() * .06]
    img = np.dstack([img[..., :3], np.where(np.isin(label, keep), img[..., 3], 0).astype(np.uint8)])
    ys, xs = np.where(img[..., 3] > 20)
    img = img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    k = 1000 / max(img.shape[:2])
    return cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img


def _clear(img: np.ndarray) -> np.ndarray:
    """Bỏ nền. Nền xanh hoặc hồng rực thì lọc theo màu (sạch cả khe hở giữa tay chân), nền khác thì tô loang từ viền."""
    if img.shape[2] == 4 and (img[..., 3] < 128).mean() > .2:
        return img
    px = img[..., :3].astype(np.float32)
    edge = np.concatenate([px[:4].reshape(-1, 3), px[-4:].reshape(-1, 3), px[:, :4].reshape(-1, 3), px[:, -4:].reshape(-1, 3)])
    back = np.median(edge, 0)
    if back.max() - back.min() < 110:
        return np.dstack([img[..., :3], _cut_out(img[..., :3].copy())])
    a = np.clip((np.linalg.norm(px - back, axis=2) - 60) / 80, 0, 1)
    out = np.where(a[..., None] > .05, (px - back * (1 - a[..., None])) / np.maximum(a[..., None], .05), 0)
    # viền còn ám màu nền: ghìm các kênh của màu nền xuống bằng kênh còn lại, chỉ ở sát mép
    rim = cv2.dilate((a < .5).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    strong = back > 128
    if 0 < strong.sum() < 3:
        cap = out[..., ~strong].max(2)
        for k in np.where(strong)[0]:
            out[..., k] = np.where(rim, np.minimum(out[..., k], cap), out[..., k])
    return np.dstack([np.clip(out, 0, 255), a * 255]).astype(np.uint8)


def cut(data: bytes) -> tuple[list[np.ndarray], dict]:
    """(các mảnh, khớp xương của mảnh đầu). Mảnh đầu là hình toàn thân, sau đó từ trái sang phải, trên xuống dưới."""
    img = decode(np.frombuffer(data, np.uint8))
    k = min(1, 2400 / max(img.shape[:2]))
    if k < 1:
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    img = _clear(img)
    h, w = img.shape[:2]
    solid = (img[..., 3] > 110).astype(np.uint8)
    n = max(3, int(max(h, w) * .006)) | 1  # nối lại dây buộc, sợi tóc rời
    count, label, stat, _ = cv2.connectedComponentsWithStats(cv2.dilate(solid, np.ones((n, n), np.uint8)))
    big = [i for i in range(1, count) if stat[i, 4] > h * w * .0008]
    if not big:
        raise ValueError("Không tách được hình khỏi nền. Hãy bảo AI vẽ lại trên nền một màu trơn.")
    body = max(big, key=lambda i: stat[i, 3])
    rest = [i for i in big if i != body]
    stat = list(stat)
    for i in list(rest):  # khuôn mặt vẽ sát nhau dính thành một mảnh
        x, y, bw, bh = stat[i][:4]
        box = label[y:y + bh, x:x + bw]
        parts = separate((box == i) & (solid[y:y + bh, x:x + bw] > 0))
        if len(parts) < 2:
            continue
        rest.remove(i)
        box[box == i] = 0
        for m in parts:
            m = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            ys, xs = np.where(m)
            box[m & (box == 0)] = len(stat)
            rest.append(len(stat))
            stat.append(np.array([x + xs.min(), y + ys.min(), np.ptp(xs) + 1, np.ptp(ys) + 1, m.sum()]))
    stat = np.array(stat)
    tall = {i: int(stat[i, 3]) for i in [body, *rest]}
    if rest:
        usual = float(np.median([tall[i] for i in rest]))
        rest = [i for i in rest if min(tall[i], stat[i, 2]) > usual * .35]  # chữ, số, chấm nhỏ
    if not rest or tall[body] < 1.3 * max(tall[i] for i in rest):
        raise ValueError("Không thấy một dáng đứng toàn thân cao hơn hẳn và các khuôn mặt nằm rời nhau. Hãy dán đúng tấm hình AI vẽ theo câu lệnh, hoặc bảo AI vẽ lại.")
    if len(rest) > MAX_PIECES:
        raise ValueError("Hình có quá nhiều mảnh rời. Hãy bảo AI vẽ lại trên nền một màu trơn.")

    mid = {i: stat[i, 1] + stat[i, 3] / 2 for i in rest}
    rows: list[list[int]] = []
    for i in sorted(rest, key=mid.get):
        if rows and mid[i] - np.mean([mid[j] for j in rows[-1]]) < usual * .5:
            rows[-1].append(i)
        else:
            rows.append([i])
    order = [body] + [i for row in rows for i in sorted(row, key=lambda i: stat[i, 0])]

    pieces = []
    for i in order:
        x, y, bw, bh = stat[i, :4]
        p = img[y:y + bh, x:x + bw].copy()
        p[label[y:y + bh, x:x + bw] != i, 3] = 0
        ys, xs = np.where(p[..., 3] > 20)
        p = p[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        g = (SIZE if i == body else 420) / max(p.shape[:2])
        pieces.append(cv2.resize(p, None, fx=g, fy=g, interpolation=cv2.INTER_AREA) if g < 1 else p)
    return pieces, guess_joints(pieces[0])


def guess_joints(img: np.ndarray) -> dict:
    """Đoán khớp xương từ bóng của người đứng thẳng, tay chân dang ra; người dùng kéo lại được nếu lệch."""
    m = (img[..., 3] > 110).astype(np.uint8)
    h, w = m.shape
    deep = cv2.distanceTransform(cv2.copyMakeBorder(m, 1, 1, 1, 1, cv2.BORDER_CONSTANT), cv2.DIST_L2, 5)[1:-1, 1:-1]
    top = deep[:int(h * .42)]
    top = np.where(np.arange(len(top))[:, None] - top < h * .1, top, 0)  # vòng tròn phải sát đỉnh, để không nhầm thân áo rộng là đầu
    cy, cx = np.unravel_index(top.argmax(), top.shape)
    r = float(top.max())
    J = {"head": (cx, max(0, cy - r)), "neck": (cx, min(cy + r * 1.02, h * .45))}
    neck = J["neck"][1]

    def runs(y):
        d = np.flatnonzero(np.diff(np.concatenate([[0], m[y], [0]])))
        return [(a, b) for a, b in zip(d[::2], d[1::2]) if b - a > w * .02]

    fork = None  # chỗ hai chân tách nhau
    for y in range(int(h * .93), int(neck + (h - neck) * .3), -1):
        inner = [q for q in runs(y) if abs((q[0] + q[1]) / 2 - cx) < w * .33]
        if len(inner) >= 2:
            fork = y
        elif fork and fork - y > h * .02:
            break
    hip = (fork if fork and fork < h * .8 else neck + (h - neck) * .45) - h * .02
    J["hip"] = (cx, hip)

    def middle(p, q):
        """Điểm giữa đoạn p–q, kéo về giữa bề dày của tay hoặc chân."""
        p, q = np.array(p, float), np.array(q, float)
        d = (q - p) / (np.linalg.norm(q - p) + 1e-6)
        best = max(np.linspace(-.05, .05, 21) * h, key=lambda s: (_at(deep, (p + q) / 2 + s * np.array([-d[1], d[0]])), -abs(s)))
        return tuple((p + q) / 2 + best * np.array([-d[1], d[0]]))

    ys, xs = np.where(m[int(neck):int(min(h, hip + h * .12))] > 0)
    ys = ys + int(neck)
    fy, fx = np.where(m[int(h * .95):] > 0)
    for side, s in (("a", -1), ("b", 1)):
        end = (xs * s).max()
        near = xs * s > end - w * .05
        hand = (float(xs[near].mean()), float(ys[near].mean()))
        shoulder = (cx + s * h * .055, neck + h * .035)
        own = (fx - cx) * s > 0
        foot = (float(fx[own].mean()) if own.any() else cx + s * h * .08, h * .965)
        thigh = (cx + s * h * .03, hip + h * .015)
        J.update({f"shoulder_{side}": shoulder, f"hand_{side}": hand, f"elbow_{side}": middle(shoulder, hand),
                  f"hip_{side}": thigh, f"foot_{side}": foot, f"knee_{side}": middle(thigh, foot)})
    return {k: (round(float(np.clip(x / w, 0, 1)), 3), round(float(np.clip(y / h, 0, 1)), 3)) for k, (x, y) in J.items()}


def _at(a, p):
    x, y = int(round(p[0])), int(round(p[1]))
    return float(a[y, x]) if 0 <= y < a.shape[0] and 0 <= x < a.shape[1] else -1.0


def encode(piece: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", piece)
    if not ok:
        raise ValueError("Không lưu được hình.")
    return buf.tobytes()
