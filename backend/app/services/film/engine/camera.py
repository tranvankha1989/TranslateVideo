"""Người quay phim: chọn cỡ cảnh, góc máy và chuyển động cho từng câu thoại, mỗi lựa chọn đều có lý do.

Nguyên tắc tham khảo từ DenisHumen/cinema-skills (MIT), viết lại cho phim 2D: mở cảnh cho thấy nơi chốn rồi mới lại gần; càng căng càng gần,
cỡ gần nhất để dành cho câu then chốt; mắt nằm ở một phần ba phía trên; hai cỡ liền nhau của cùng một người phải khác hẳn nhau;
máy chỉ chạy khi có cớ (áp lực dồn lên thì tiến, kết chuyện thì lùi, hoảng loạn thì rung tay), không thì đứng yên."""
from typing import NamedTuple

import numpy as np

from .draw import TALL, Ht, W
from .motion import HEAD, ss

MEDIUM, CHEST_UP, CLOSE, EXTREME = 1.62, 2.05, 2.6, 3.3  # nửa người, ngang ngực, khuôn mặt, đôi mắt
STRONG = {"angry": 3, "scared": 3, "surprised": 2, "sad": 2}


class Shot(NamedTuple):
    kind: str  # establish, two, single, key, out
    size: float = CHEST_UP
    push: float = 1.  # nhanh gấp mấy lần nhịp tiến máy của thể loại
    rise: float = 0.  # máy thấp (dương: ngước lên, người trông mạnh), máy cao (âm: nhìn xuống, người trông yếu)
    shaky: float = 0.
    tilt: float = 0.
    react: bool = False  # cuối câu cắt sang mặt người nghe


def key_line(beats: list) -> int:
    """Câu then chốt của cảnh: cảm xúc mạnh, đến sau khoảng lặng, càng về cuối càng nặng."""
    best, at = -1., -1
    lines = [k for k, b in enumerate(beats) if b.get("type") == "say" and (b.get("text") or "").strip()]
    for n, k in enumerate(lines):
        score = STRONG.get(beats[k].get("emotion"), 0) + 1.6 * (k > 0 and beats[k - 1].get("type") == "wait") + 1.8 * (n + 1) / len(lines) + .5 * (len(beats[k]["text"].split()) <= 7)
        if n and score > best:
            best, at = score, k
    return at


def plan(beats: list, foes: set) -> dict[int, Shot]:
    """Vị trí câu thoại -> cách quay."""
    lines, key, out = [k for k, b in enumerate(beats) if b.get("type") == "say" and (b.get("text") or "").strip()], key_line(beats), {}
    last_who, last_size = None, 0.
    for n, k in enumerate(lines):
        b, tension = beats[k], n / max(1, len(lines) - 1)
        who, emo = b.get("who"), b.get("emotion") or "normal"
        after = next((x for x in beats[k + 1:] if x.get("type") != "narrate"), {})
        long = len(b["text"].split()) >= 9
        power = .55 if who in foes and emo in ("angry", "calm", "normal") else -.5 if emo in ("scared", "sad") else 0.
        shaky = 1. if emo == "scared" else .6 if emo == "angry" and tension > .4 else 0.
        if k == key:
            shot = Shot("key", CLOSE if emo in ("normal", "calm") else EXTREME, 2.2, power * .5, shaky, 4. if emo in ("surprised", "scared") else 0.)
        elif n == 0:
            shot = Shot("establish", MEDIUM, 0.)
        elif n == len(lines) - 1 and len(lines) > 3 and not after:
            shot = Shot("out", CHEST_UP, 0.)
        elif n % 4 == 2 and last_who != who:
            shot = Shot("two", MEDIUM, .6)
        else:
            size = MEDIUM + (CLOSE - MEDIUM) * (.25 + .6 * tension) * (1.12 if emo in STRONG else 1.)
            if last_who == who and .78 < size / last_size < 1.28:  # cùng một người mà cỡ cảnh na ná thì thành giật hình
                size = MEDIUM if last_size > CHEST_UP else CLOSE
            shot = Shot("single", size, .5 if emo == "calm" else 1.2, power, shaky)
        if long and shot.kind in ("single", "two") and after.get("type") == "say" and after.get("who") not in (b.get("target"),) or long and shot.kind == "single" and after.get("type") == "wait":
            shot = shot._replace(react=True)
        out[k] = shot
        last_who, last_size = who, shot.size
    return out


def face(a, t, size, push=0., rise=0., shaky=0.):
    """Khung hình một người: mắt ở một phần ba phía trên, chừa chỗ trống phía đang nhìn."""
    head, size = a.at(t + 8)[HEAD][1], size * (1.26 if TALL else 1) / a.k ** .5

    def view(q):
        z = size + push * min(q - t, 400)
        wave = shaky * np.array([2.6 * np.sin(q * .23) + 1.5 * np.sin(q * .61), 2.1 * np.sin(q * .31 + 1) + 1.2 * np.sin(q * .53)])
        return a.x(q) + a.f(q) * W * (.075 if TALL else .06) / z + wave[0], head - (.13 if TALL else .125) * Ht / z - rise * 46 + wave[1], z
    return view


def two(a, o, t, push=0.):
    """Hai người trong một khung: thấy ai đối diện ai, cách nhau bao xa."""
    head = (a.at(t + 8)[HEAD][1] + o.at(t + 8)[HEAD][1]) / 2

    def view(q):
        gap = abs(a.x(q) - o.x(q))
        z = float(np.clip(W * .86 / (gap + 230) if TALL else W * .66 / (gap + 260), .6, 2.1)) + push * min(q - t, 400)
        return (a.x(q) + o.x(q)) / 2, head - .11 * Ht / z, z
    return view


def glide(one, other, t0, t1):
    """Máy trôi từ khung này sang khung kia."""
    def view(q):
        u = float(ss((q - t0) / max(1, t1 - t0)))
        (x, y, z), (x1, y1, z1) = one(q), other(q)
        return x + (x1 - x) * u, y + (y1 - y) * u, z * (z1 / z) ** u
    return view


