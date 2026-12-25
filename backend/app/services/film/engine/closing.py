"""Khép tập: câu cuối vừa dứt thì máy còn ở lại với nhân vật một nhịp, tiến lại gần, rồi hình mới tối dần."""
import cv2
import numpy as np

from .draw import TALL, Ht, text
from .motion import ss

HOLD, DIM, FADE = 50, 34, 26  # khung: ở lại, tối xuống, tắt hẳn
CREAM = (255, 232, 190)
OLD = ("kiếm hiệp, tiên hiệp", "cổ tích, thiếu nhi")


def setup(S, start: int, words: str):
    """Gọi sau khi đã có khung hình và máy quay của cả cảnh."""
    S.closing = (start, words.strip())
    n = S.N - start
    if n > 0:
        S.CAM[start:, 2] *= 1 + .07 * ss(np.arange(n) / n)
    if words.strip():
        at = S.CLK[min(S.N - 1, start + HOLD + 14)]
        S.sfx.append((at, "drum", .45, 0))
        if S.genre.name in OLD:
            S.sfx.append((at + 6, "zither", .7, 0))


def draw(S, f, i):
    start, words = S.closing
    k, left = i - start, S.N - 1 - i
    if not words:
        return cv2.convertScaleAbs(f, alpha=float(1 - ss(np.clip((k - HOLD) / max(1, S.N - 1 - start - HOLD), 0, 1))))
    f = cv2.convertScaleAbs(f, alpha=float(1 - .84 * ss(np.clip((k - HOLD) / DIM, 0, 1))))
    show = float(np.clip((k - HOLD - 14) / 20, 0, 1))
    if show > 0:
        text(f, words, show, int(Ht * (.47 if TALL else .5)), 92 if TALL else 84, CREAM)
    return cv2.convertScaleAbs(f, alpha=min(1., left / FADE))
