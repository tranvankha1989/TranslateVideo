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
    kind: str  # establish, hold, single, key, out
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
    """Vị trí câu thoại -> cách quay. Nói chuyện bình thường thì giữ nguyên một khung hai người ("hold"); chỉ cắt lại gần khi có cớ:
    câu then chốt, hoặc cảm xúc mạnh bật lên sau ít nhất hai câu máy đứng yên."""
    lines, key, out = [k for k, b in enumerate(beats) if b.get("type") == "say" and (b.get("text") or "").strip()], key_line(beats), {}
    calm, last_who, last_emo = 0, None, "normal"  # đã mấy câu liền không cắt máy
    for n, k in enumerate(lines):
        b, tension = beats[k], n / max(1, len(lines) - 1)
        who, emo = b.get("who"), b.get("emotion") or "normal"
        after = next((x for x in beats[k + 1:] if x.get("type") != "narrate"), {})
        power = .55 if who in foes and emo in ("angry", "calm", "normal") else -.5 if emo in ("scared", "sad") else 0.
        shaky = 1. if emo == "scared" else .6 if emo == "angry" and tension > .4 else 0.
        bursts = emo in STRONG and (who, emo) != (last_who, last_emo) and calm >= 2 and key not in lines[n + 1:n + 2]
        if k == key and (emo in STRONG and len(lines) > 2 or len(lines) > 4):
            shot = Shot("key", CLOSE if emo in ("normal", "calm") else EXTREME, 2.2, power * .5, shaky, 4. if emo in ("surprised", "scared") else 0.,
                        len(b["text"].split()) >= 9 and after.get("type") in ("say", "wait"))
        elif n == 0:
            shot = Shot("establish", MEDIUM, 0.)
        elif n == len(lines) - 1 and len(lines) > 3 and not after:
            shot = Shot("out", CHEST_UP, 0.)
        elif bursts:
            shot = Shot("single", CHEST_UP + (CLOSE - CHEST_UP) * tension, 1.2, power, shaky)
        else:
            shot = Shot("hold", MEDIUM, .4)
        out[k] = shot
        calm = 0 if shot.kind in ("key", "single") else calm + 1
        last_who, last_emo = who, emo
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
        z = float(np.clip(W * .86 / (gap + 150) if TALL else W * .66 / (gap + 260), .6, 2.15 if TALL else 2.1)) + push * min(q - t, 400)
        return (a.x(q) + o.x(q)) / 2, head - .11 * Ht / z, z
    return view


def loose(view, k=.84):
    """Cùng khung ấy nhưng lùi ra một chút: giữ lâu quá thì máy thở nhẹ chứ không cắt."""
    def wider(q):
        x, y, z = view(q)
        return x, y - .11 * Ht * (1 / (z * k) - 1 / z), z * k
    return wider


def glide(one, other, t0, t1):
    """Máy trôi từ khung này sang khung kia."""
    def view(q):
        u = float(ss((q - t0) / max(1, t1 - t0)))
        (x, y, z), (x1, y1, z1) = one(q), other(q)
        return x + (x1 - x) * u, y + (y1 - y) * u, z * (z1 / z) ** u
    return view


