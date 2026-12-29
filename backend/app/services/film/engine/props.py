"""Đồ vật trao tay, dấu vết trên mặt đất và cử chỉ tay theo đúng điều đang nói."""
import re
import unicodedata

import cv2
import numpy as np

from . import draw as D
from .draw import RR, bgr, circ, ip, line, poly
from .motion import CHEST, HEAD, HIP, LF, LH, NECK, RF, ss

# id: (tên hiện trong app, các cách gọi trong lời thoại). Thứ tự là thứ tự ưu tiên khi đọc
ITEMS = {
    "shard": ("Mảnh phong ấn", r"mảnh (phong ấn|đá|vỡ|ngọc)|phong ấn"),
    "letter": ("Bức thư", r"(bức |lá |phong )?thư\b"),
    "scroll": ("Cuộn giấy, bản đồ", r"cuộn|bản đồ|mật lệnh|chiếu chỉ|họa đồ|hoạ đồ"),
    "book": ("Cuốn sách", r"cuốn|quyển|sách|bí kíp|bí quyết"),
    "medicine": ("Lọ thuốc", r"thuốc|đan dược|viên đan|linh đan|giải dược"),
    "token": ("Lệnh bài, ngọc bội", r"lệnh bài|ngọc bội|tín vật|miếng ngọc|thẻ bài"),
    "stone": ("Viên ngọc", r"linh thạch|viên (đá|ngọc)|hạt châu|ngọc"),
    "key": ("Chìa khoá", r"chìa kho[áa]|chìa khóa"),
    "food": ("Bánh, lương khô", r"bánh|lương khô|cơm nắm|màn thầu|khoai"),
    "water": ("Bầu nước", r"bầu (nước|rượu)|bình (nước|rượu)|ngụm nước|uống"),
    "coin": ("Túi tiền", r"tiền|bạc\b|đồng xu"),
    "box": ("Chiếc hộp", r"hộp|rương"),
    "pouch": ("Túi vải", r"túi|gói|tay nải"),
}
NAMES = tuple(ITEMS)
EMBER = re.compile(r"(hỏa|hoả|xích|huyết|liệt diễm) (ngọc|châu|linh châu)|ngọc lửa")  # viên ngọc của lửa thì đỏ rực, không phải xanh
ember = [False]
TAKE = re.compile(r"^(này[, ]*)?(cậu |ngươi |huynh |đệ |muội |tỷ |con |sư \w+ )?(cầm|nhận|giữ) lấy\b|^(đây(?! là)|của (cậu|ngươi|huynh|đệ|muội|tỷ|con|ngài) đây|trả (lại )?(cho )?(cậu|ngươi|huynh|đệ|muội|tỷ|con|ngài))\b|\b(tặng|trao|gửi) (lại )?(cho )?(cậu|ngươi|huynh|đệ|muội|tỷ|con|ngài)\b")
NOT = re.compile(r"\b(đừng|không|chưa|chẳng|nếu|sẽ|từng|đã|ai|muốn)\b")
ARMED = re.compile(r"\b(kiếm|đao|thương|cung|gậy|trượng|côn)\b")


def norm(text) -> str:
    return unicodedata.normalize("NFC", text or "").lower().strip(" \"'“”.…-")


def item_in(text: str):
    text = norm(text)
    return next((k for k, (_, rule) in ITEMS.items() if re.search(rf"\b({rule})", text)), None)


def handing(beats: list) -> dict[int, str]:
    """Câu thoại nào chính là lúc đưa đồ tận tay mà kịch bản quên ghi hành động: vị trí câu -> món đồ."""
    out, given = {}, set()
    for k, b in enumerate(beats):
        who, to = b.get("who"), b.get("target")
        if b.get("type") == "give":
            given.add((who, to))
        if b.get("type") != "say" or not who or not to or who == to or (who, to) in given:
            continue
        head = re.split(r"[.!?;]", norm(b.get("text")))[0]
        m = TAKE.search(head)
        if not m or NOT.search(head):
            continue
        rows = [b.get("text")] + [x.get("text") for x in beats[max(0, k - 3):k][::-1] if x.get("type") == "say"]
        if ARMED.search(norm(rows[0])):  # trao vũ khí đã có bước nhận vũ khí
            continue
        thing = next((i for i in map(item_in, rows) if i), None)
        if thing or re.search(r"lấy\b", m.group(0)):
            out[k] = thing or "pouch"
            given.add((who, to))
    return out


# ── Cử chỉ khi nói ──────────────────────────────────────────────────────────
GROUND = r"dấu chân|vết (kiếm|chém|máu|xe)|dưới (đất|chân)"
WOUNDED = r"(vết thương|tay|ngực|vai|chân|lưng)\b.{0,24}(rỉ máu|chảy máu|đau|rách|sưng|còn máu)|gân .{0,8}rách|vết thương"
AFAR = r"đằng (kia|ấy|đó)|phía (trước|bắc|nam|đông|tây|chân trời|chiến trường|núi|rừng|biển)|đi về phía|hướng (kia|đó|bắc|nam|đông|tây)|ở kia|nhìn kìa|kia kìa|chỉ đường"


def gesture(text: str):
    """Lời nói có chỉ vào thứ gì không: (kiểu, nói tới đó ở khoảng nào của câu 0..1)."""
    text = norm(text)
    for kind, rule in (("ground", GROUND), ("afar", AFAR), ("wound", WOUNDED)):
        if m := re.search(rf"\b({rule})", text):
            return kind, m.start() / max(1, len(text))
    return None


# ── Dấu vết trên đất ────────────────────────────────────────────────────────
TREE = re.compile(r"cây[^.;]{0,30}vết (kiếm|chém|đao)|vết (kiếm|chém|đao)[^.;]{0,30}(thân|gốc) (cây|trúc|tùng)")


def traces(scene: dict) -> list[str]:
    text = norm(" ".join([scene.get("context") or "", *(b.get("text") or "" for b in scene.get("beats") or [] if b.get("type") == "say")]))
    if TREE.search(text):
        return ["tree"]
    return [k for k, rule in (("feet", r"dấu chân"), ("scar", r"vết (kiếm|chém)[^.;]{0,30}(đất|nền|đá|mới)")) if re.search(rule, text)]


def held(text: str, names: dict[str, str]) -> dict[str, str]:
    """Lời tả nói ai đang cầm món gì trên tay lúc mở cảnh: mã nhân vật -> món đồ. Vũ khí có phần riêng."""
    out, text = {}, norm(text)
    names = {norm(n): i for n, i in names.items() if n.strip()}
    if not names:
        return out
    who = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    for line in re.split(r"[.;!?\n]+", text):
        for m in re.finditer(rf"\b({who})\b((?:(?!\b(?:{who})\b).)*)", line):
            rest = m.group(2)
            hold = re.search(r"\b(cầm|nâng|ôm|giơ)( chặt| theo| sẵn)? (?P<a>[^,]{2,24})", rest) or re.search(r",\s*(?P<a>[^,]{2,24}?) (sáng |rực |nằm )?(trên|trong) tay\b", rest)
            if hold and not re.search(r"\b(không|chưa|đã trao|sườn|ngực)\b", rest[:hold.end()]):
                item = None if ARMED.search(hold["a"]) else item_in(hold["a"])
                if item:
                    out[names[m.group(1)]] = item
    return out


def in_hand(a, item, t1):
    """Cầm món đồ trước ngực từ đầu cảnh tới lúc t1."""
    def fx_(f, fx, v, q, i):
        from .stage import last
        if q < t1 and last(a.vis, q):
            paint(f, fx, v, item, a.at(q)[LH] + [0, 6 * a.k], .9 * a.k * min(1, max(.05, (t1 - q) / 6)), q, a.f(q))
        return f
    a.reach.append((-20, t1, "L", lambda q: (lambda p: p[CHEST] * .8 + p[HIP] * .2 + [a.f(q) * 62 * a.k, 4 * a.k])(a.goc(q))))
    return fx_


def campfire(scene: dict) -> bool:
    """Lời tả có đống lửa đang cháy thì phải có đống lửa trong hình."""
    text = norm(scene.get("context") or "")
    return bool(re.search(r"(đống|đốm|bếp) lửa|lửa trại", text)) and not re.search(r"lửa[^.;,]{0,14}(tắt|tàn|nguội)|(tắt|tàn|nguội)[^.;,]{0,8}lửa", text)


def fire(x):
    """Đống lửa trại: vòng đá, mấy khúc củi gác chéo, ngọn lửa và ánh sáng ấm hắt ra chung quanh."""
    y0 = 6

    def fx_(f, fx, v, q, i):
        from .stage import quang
        warm = .85 + .15 * np.sin(q * .55) * np.sin(q * .23 + 1)
        c, z = np.array(v.p(x, y0)), v.z
        cv2.ellipse(f, ip(c), (int(74 * z * 16), int(15 * z * 16)), 0, 0, 360, (26, 30, 44), -1, cv2.LINE_AA, 4)
        for back in (True, False):
            for n in range(11):
                a = n * 6.283 / 11 + .2
                if (np.sin(a) > 0) == back:
                    o, r = v.p(x + 66 * np.cos(a), y0 + 13 * np.sin(a) + 3), 11 + 4 * RR[n * 31 + 7][0]
                    cv2.ellipse(f, ip(o), (int(r * z * 16), int(r * .72 * z * 16)), 0, 0, 360, (38, 40, 50), -1, cv2.LINE_AA, 4)
                    cv2.ellipse(f, ip((o[0], o[1] - 2 * z)), (int(r * .78 * z * 16), int(r * .5 * z * 16)), 0, 0, 360, (92, 108, 138), -1, cv2.LINE_AA, 4)
            if back:
                for a, b in (((-46, 4), (24, 34)), ((46, 4), (-22, 36)), ((-14, 0), (10, 44)), ((-38, 8), (40, 12))):
                    p, k = v.p(x + a[0], y0 + a[1]), v.p(x + b[0], y0 + b[1])
                    line(f, p, k, (22, 28, 44), 17 * z)
                    line(f, p, k, (48, 76, 116), 11 * z)
                D.flame(f, fx, v, q, lambda t: (x, y0 + 22), 1.9, 40, 71, 13, (.4 * np.sin(q * .05), 0), glow=.16)
        quang(fx, np.array(v.p(x, y0 + 60)) / 2, 330 * z, tuple(.34 * warm * k for k in (.10, .42, 1.)))
        return f
    return fx_


SPOT = {"feet": -52, "scar": -49, "scorch": -46, "tree": 172}  # máy quay nhìn vào đâu khi cận cảnh


def feet(x0, x1):
    """Một hàng dấu chân in trên đất, kéo từ ngoài vào."""
    def fx_(f, fx, v, q, i):
        top = f.copy()
        for n, x in enumerate(np.arange(x0, x1, 78)):
            y = -44 - 24 * (n % 2) + 3 * RR[n * 17 % 6000][0]
            for dx, rx, ry in ((0, 19, 7.), (-28, 10, 5.4)):
                c = v.p(x + dx, y)
                cv2.ellipse(top, ip(c), (int(rx * v.z * 16), int(ry * v.z * 16)), 0, 0, 360, (18, 20, 26), -1, cv2.LINE_AA, 4)
                c = v.p(x + dx, y - ry * .7)
                cv2.ellipse(top, ip(c), (int(rx * v.z * 16), int(ry * .45 * v.z * 16)), 0, 0, 180, (120, 132, 140), max(1, int(1.2 * v.z)), cv2.LINE_AA, 4)
        return cv2.addWeighted(top, .62, f, .38, 0)
    return fx_


def tree(x, dark):
    """Thân cây lớn sau lưng nhân vật, trên thân có một vết kiếm mảnh, nhựa còn rỉ."""
    tone = lambda r, g, b: bgr(int(r * .38), int(g * .44), int(b * .66)) if dark else bgr(r, g, b)
    bark, lit, shade, ink = tone(112, 82, 60), tone(140, 106, 78), tone(82, 58, 44), tone(48, 34, 28)
    wide = lambda y: 58 + 34 * np.exp(-max(0, y + 20) / 46) - 10 * min(1, max(0, y) / 900)

    def fx_(f, fx, v, q, i):
        ys = np.array([-34, -20, 0, 24, 60, 120, 240, 500, 900, 1500.])
        edge = lambda s, k=1.: [v.p(x + s * wide(y) * k, y) for y in ys]
        poly(f, [*edge(-1), *edge(1)[::-1]], bark)
        poly(f, [*edge(-1, .98), *edge(-1, .52)[::-1]], lit)
        poly(f, [*edge(1, .98), *edge(1, .42)[::-1]], shade)
        for s in (-1, 1):
            for a, b in zip(edge(s), edge(s)[1:]):
                line(f, a, b, ink, 4 * v.z)
        for n in range(26):  # thớ vỏ cây
            r = RR[n * 23 + 41]
            y, dx, long = 20 + 900 * r[0], (r[1] - .5) * 88, 26 + 50 * r[2]
            if not 110 < y + long / 2 < 240:
                line(f, v.p(x + dx, y), v.p(x + dx + 5 * (r[3] - .5), y + long), shade if n % 3 else ink, 2.4 * v.z)
        a, b = np.array([x - 40, 200.]), np.array([x + 42, 150.])
        d = (b - a) / np.linalg.norm(b - a)
        n_ = np.array([-d[1], d[0]])
        us = np.linspace(0, 1, 9)
        blade = lambda w: [v.p(*(a + (b - a) * u + n_ * w * s * np.sin(np.pi * u))) for s, row in ((1, us), (-1, us[::-1])) for u in row]
        poly(f, blade(6.5), ink)
        poly(f, blade(3.6), bgr(150, 168, 176) if dark else bgr(244, 214, 160))
        for k, (u, long) in enumerate(((.3, 20), (.56, 30), (.78, 14))):  # nhựa rỉ thành giọt
            p = a + (b - a) * u - [0, 4]
            low = p - [0, long + 5 * np.sin(q * .03 + k)]
            line(f, v.p(*p), v.p(*low), tone(214, 150, 60), 3 * v.z)
            circ(f, v.p(*low), 3.6 * v.z, tone(236, 178, 84))
        return f
    return fx_


def scorch(x):
    """Vết cháy sém trên đất: dấu để nhận ra mình vừa đi vòng về chỗ cũ."""
    def fx_(f, fx, v, q, i):
        top = f.copy()
        for wide, high, col in ((96, 22, (30, 34, 44)), (66, 14, (16, 18, 24)), (30, 6, (54, 60, 76))):
            pts = [v.p(x + wide * np.cos(a) * (1 + .16 * np.sin(5 * a + wide)), -42 + high * np.sin(a) * (1 + .2 * np.sin(4 * a))) for a in np.linspace(0, 6.28, 30)[:-1]]
            poly(top, pts, col)
        f = cv2.addWeighted(top, .85, f, .15, 0)
        for n in range(9):  # tàn đỏ còn âm ỉ
            r = RR[n * 29 + 11]
            on = max(0., np.sin(q * .1 + n * 1.7))
            c = v.p(x + (r[0] - .5) * 120, -42 + (r[1] - .5) * 20)
            circ(f, c, 2.6 * v.z, bgr(255, int(90 + 90 * on), 40))
            circ(fx, np.array(c) / 2, 5 * v.z * on, (.04, .22, .7))
        return f
    return fx_


def scar(x0, x1):
    """Vết kiếm rạch dài trên nền đất, mép đất bị hất lên."""
    def fx_(f, fx, v, q, i):
        us = np.linspace(0, 1, 15)
        mid = [np.array([x0 + (x1 - x0) * u, -62 + 26 * u + 3 * (RR[int(u * 300) + 9][0] - .5)]) for u in us]
        wide = 9.5 * np.sin(np.pi * us ** .8) + .6
        up, low = [v.p(*(m + [0, w])) for m, w in zip(mid, wide)], [v.p(*(m - [0, w])) for m, w in zip(mid, wide)]
        poly(f, [*up, *low[::-1]], (20, 22, 30))
        for a, b in zip(low, low[1:]):
            line(f, a, b, (128, 142, 156), 2 * v.z)
        for n in range(26):
            r = RR[n * 31 + 70]
            p = mid[int(r[0] * 14)] + [30 * (r[1] - .5), (10 + 9 * r[2]) * (1 if n % 2 else -1)]
            circ(f, v.p(*p), (1.6 + 2.6 * r[2]) * v.z, (70, 80, 92))
        return f
    return fx_


# ── Hình vẽ món đồ (toạ độ riêng, khoảng 40 x 40, y hướng lên) ──────────────
INK = (22, 24, 30)


def _shape(f, P, pts, col, z, ink=1.8):
    q = [P(*p) for p in pts]
    poly(f, q, bgr(*col))
    for a, b in zip(q, q[1:] + q[:1]):
        line(f, a, b, INK, ink * z)


def _disc(f, P, x, y, r, col, z, ink=1.8):
    circ(f, P(x, y), (r + ink * .6) * z, INK)
    circ(f, P(x, y), r * z, bgr(*col))


def paint(f, fx, v, item, at, k, q, turn=1):
    """at: chỗ bàn tay đang cầm. Vẽ to hơn thật một chút để người xem nhận ra ngay."""
    z = v.z * k * 1.12
    bob = .06 * np.sin(q / 9)
    c, s = np.cos(bob), np.sin(bob)
    base = np.array(v.p(*at), float)
    P = lambda x, y: base + np.array([(x * c - y * s) * turn, -(x * s + y * c)]) * z
    if item == "shard":
        glow = .75 + .25 * np.sin(q / 7)
        for r, a in ((46, .10), (27, .20)):
            circ(fx, P(0, 13) / 2, r * z / 2, (a * glow, a * .80 * glow, a * .30 * glow))
        _shape(f, P, [(-13, 0), (-17, 15), (-5, 33), (5, 24), (16, 27), (13, 6), (3, -5)], (58, 84, 112), z)
        _shape(f, P, [(-13, 0), (-17, 15), (-5, 33), (-2, 12)], (96, 134, 164), z, .8)
        for a, b in (((-9, 8), (-4, 24)), ((-4, 16), (8, 19)), ((1, 4), (6, 19)), ((-1, 9), (9, 9))):
            line(f, P(*a), P(*b), bgr(150, 236, 255), 2.4 * z)
            line(fx, P(*a) / 2, P(*b) / 2, (.5 * glow, .42 * glow, .16 * glow), 2.6 * z)
    elif item == "letter":
        _shape(f, P, [(-21, 0), (21, 0), (21, 27), (-21, 27)], (238, 222, 184), z)
        line(f, P(-21, 27), P(0, 11), INK, 1.4 * z)
        line(f, P(21, 27), P(0, 11), INK, 1.4 * z)
        _disc(f, P, 0, 12, 5, (186, 40, 38), z, 1)
    elif item == "scroll":
        _shape(f, P, [(-24, 2), (24, 2), (24, 17), (-24, 17)], (232, 212, 164), z)
        for x in (-27, 27):
            _shape(f, P, [(x - 4, -1), (x + 4, -1), (x + 4, 20), (x - 4, 20)], (124, 72, 40), z)
        _shape(f, P, [(-4, 1), (4, 1), (4, 18), (-4, 18)], (184, 42, 40), z, 1)
    elif item == "book":
        _shape(f, P, [(-15, -2), (17, -2), (17, 35), (-15, 35)], (244, 236, 212), z)
        _shape(f, P, [(-18, 0), (13, 0), (13, 37), (-18, 37)], (40, 72, 118), z)
        _shape(f, P, [(-4, 12), (6, 12), (6, 32), (-4, 32)], (240, 230, 200), z, .8)
        for y in (6, 15, 24, 32):
            line(f, P(-18, y), P(-12, y), bgr(240, 230, 200), 1.4 * z)
    elif item == "medicine":
        _shape(f, P, [(-6, 22), (6, 22), (6, 29), (-6, 29)], (236, 240, 240), z)
        _disc(f, P, 0, 11, 13, (232, 238, 240), z)
        _shape(f, P, [(-5, 28), (5, 28), (7, 36), (-7, 36)], (196, 44, 42), z, 1.4)
        _shape(f, P, [(-6, 6), (6, 6), (6, 17), (-6, 17)], (208, 60, 52), z, .8)
    elif item == "token":
        line(f, P(0, 34), P(0, 42), bgr(190, 40, 40), 2.4 * z)
        _shape(f, P, [(-12, 4), (12, 4), (14, 26), (7, 34), (-7, 34), (-14, 26)], (112, 186, 140), z)
        _disc(f, P, 0, 19, 6, (212, 240, 214), z, 1)
        for x in (-3, 0, 3):
            line(f, P(x * .5, 4), P(x + 2 * np.sin(q / 8), -14), bgr(190, 40, 40), 1.6 * z)
    elif item == "stone":
        for r, a in ((36, .10), (22, .18)):
            circ(fx, P(0, 12) / 2, r * z / 2, (a * .3, a, a * 2) if ember[0] else (a, a * .9, a * .4))
        _disc(f, P, 0, 12, 13, (236, 78, 36) if ember[0] else (92, 196, 214), z)
        circ(f, P(-4, 17), 4 * z, bgr(230, 252, 255))
    elif item == "key":
        _disc(f, P, 0, 30, 9, (206, 164, 70), z)
        circ(f, P(0, 30), 4 * z, INK)
        _shape(f, P, [(-2.5, -8), (2.5, -8), (2.5, 21), (-2.5, 21)], (206, 164, 70), z, 1.4)
        _shape(f, P, [(2, -7), (11, -7), (11, -2), (2, -2)], (206, 164, 70), z, 1.4)
    elif item == "food":
        _disc(f, P, 0, 11, 15, (234, 198, 132), z)
        circ(f, P(-3, 15), 8 * z, bgr(248, 224, 172))
        _shape(f, P, [(-17, 6), (17, 6), (10, -6), (-10, -6)], (92, 132, 66), z, 1.4)
    elif item == "water":
        _disc(f, P, 0, 24, 8.5, (178, 118, 56), z)
        _disc(f, P, 0, 6, 13, (178, 118, 56), z)
        circ(f, P(-4, 9), 4.5 * z, bgr(222, 168, 98))
        line(f, P(-8, 16), P(8, 16), bgr(178, 42, 40), 3 * z)
        _shape(f, P, [(-3, 32), (3, 32), (3, 38), (-3, 38)], (92, 56, 30), z, 1.2)
    elif item == "box":
        _shape(f, P, [(-22, 0), (22, 0), (22, 19), (-22, 19)], (128, 68, 36), z)
        _shape(f, P, [(-24, 18), (24, 18), (20, 29), (-20, 29)], (156, 88, 46), z)
        _shape(f, P, [(-4, 11), (4, 11), (4, 22), (-4, 22)], (220, 180, 84), z, 1)
    else:  # túi vải, túi tiền
        col = (150, 40, 44) if item == "coin" else (150, 112, 70)
        _shape(f, P, [(-15, 0), (-18, 11), (-6, 25), (6, 25), (18, 11), (15, 0), (0, -5)], col, z)
        _shape(f, P, [(-5, 25), (5, 25), (11, 36), (0, 32), (-11, 36)], col, z)
        line(f, P(-7, 25), P(7, 25), bgr(232, 200, 110), 3 * z)
        if item == "coin":
            _disc(f, P, 0, 11, 5.5, (232, 194, 92), z, 1)


# ── Trao tay ────────────────────────────────────────────────────────────────
def hand_over(a, b, item, t0, t1):
    """a lấy món đồ ở thắt lưng ra, chìa tới; b đưa tay đón, tay chạm tay ở t1, nhìn món đồ rồi cất vào ngực áo. Trả về (hàm vẽ, chỗ hai tay gặp nhau)."""
    shoulder = lambda p, k: p[NECK] + [0, -10 * k]

    def spot(q):
        p, r = a.goc(q), b.goc(q)
        s, e = shoulder(p, a.k), shoulder(r, b.k)
        return (s * b.k + e * a.k) / (a.k + b.k) + [0, -26 * min(a.k, b.k)]

    waist = lambda c, q: (lambda p: p[HIP] + [c.f(q) * 15 * c.k, 16 * c.k])(c.goc(q))
    chest = lambda c, q: (lambda p: p[CHEST] * .62 + p[HIP] * .38 + [c.f(q) * 44 * c.k, 12 * c.k])(c.goc(q))
    inside = lambda c, q: (lambda p: p[CHEST] * .72 + p[HIP] * .28 + [c.f(q) * 10 * c.k, 0])(c.goc(q))

    def path(q, *keys):
        """keys: (lúc, chỗ); đi giữa hai mốc thì vào chậm ra chậm."""
        for (x, p), (y, r) in zip(keys, keys[1:]):
            if q < y:
                u = float(ss((q - x) / (y - x)))
                return p(q) * (1 - u) + r(q) * u
        return keys[-1][1](q)

    own = lambda q: waist(a, q)
    a.reach.append((t0, t1 + 9, "L", lambda q: path(q, (t0 + 9, own), (t0 + 21, spot))))
    b.reach.append((t1 - 13, t1 + 44, "L", lambda q: path(q, (t1 - 1, spot), (t1 + 4, spot), (t1 + 16, lambda q: chest(b, q)), (t1 + 32, lambda q: chest(b, q)), (t1 + 43, lambda q: inside(b, q)))))
    a.looks.append((t0 + 8, t1 + 6, -.16))
    b.looks.append((t1 - 8, t1 + 34, -.24))

    def fx_(f, fx, v, q, i):
        if t0 + 9 <= q < t1 + 42:
            c = a if q < t1 + 1 else b
            grow = min(1, (q - t0 - 8) / 5, (t1 + 43 - q) / 5)
            paint(f, fx, v, item, c.at(q)[LH] + [0, 3 * c.k], .5 * (a.k + b.k) * max(.05, grow), q, c.f(q))
        return f

    return fx_, spot
