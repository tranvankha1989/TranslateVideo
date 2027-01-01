"""Tiếng sấm dựng theo cách sấm thật sinh ra: tia sét là một đường gãy khúc dài mấy cây số, mỗi khúc nổ một tiếng nhỏ,
khúc gần tới tai trước nghe chát, khúc xa tới sau nghe trầm, nên có tiếng xé rồi rền kéo dài và vọng lại từ mây.

Bản thu có sẵn gần như chỉ có tiếng trầm dưới 150 Hz, loa điện thoại và máy tính xách tay không phát ra được; ở đây tiếng trải đều hơn."""
from functools import lru_cache

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
SOUND = 340.


def _low(x, f):
    return sosfilt(butter(1, f, "low", fs=SR, output="sos"), x)


def _channel(rng, away: float, step=2.):
    """Các khúc của tia sét: cách tai bao xa, nổ to bao nhiêu."""
    n = 1500
    turn = np.cumsum(rng.normal(0, .28, (n, 2)), 0)
    turn -= .97 * np.stack([np.convolve(turn[:, k], np.ones(60) / 60, "same") for k in (0, 1)], 1)
    way = np.stack([np.sin(turn[:, 0]) + .35, np.sin(turn[:, 1]), np.full(n, .8)], 1)
    p = np.cumsum(way / np.linalg.norm(way, axis=1, keepdims=True) * step, 0) + [away, 0, 0]
    far = np.linalg.norm(p, axis=1)
    side = np.abs((p * way).sum(1)) / (far * np.linalg.norm(way, axis=1))
    return far, (1 - side ** 2) ** 1.5 * (away / far) ** .9 * rng.uniform(.3, 1.7, n) ** 2


@lru_cache(maxsize=8)
def clap(seed: int, near: bool = True) -> np.ndarray:
    """Một tiếng sấm. near: sét đánh ngay gần, có tiếng xé; không thì rền phía xa."""
    rng, long = np.random.default_rng(seed + 100), int(SR * 6.5)
    out, away = np.zeros(long), 90. if near else 900.
    for strike in range(4 if near else 3):  # một tia sét đánh nhiều lượt liền nhau theo gần cùng một đường
        far, loud = _channel(rng, away * rng.uniform(1, 1.25))
        late = strike * rng.uniform(.10, .32) + (strike > 1) * .25
        at = ((far - far.min()) / SOUND * 1.35 + late) * SR
        for a, b, cut in ((0, 140, 9000), (140, 320, 3600), (320, 800, 1500), (800, 1e9, 800)):
            some = (far >= a) & (far < b) & (at < long - 1)
            if some.any():
                x = np.zeros(long)
                np.add.at(x, at[some].astype(int), loud[some] * (1, .7, .85, .5)[strike])
                w = int(SR * (.0028 if b < 400 else .006))
                out += _low(fftconvolve(x, np.linspace(1, -1, w) * np.minimum(1, np.arange(w)[::-1] / 6 + .1))[:long], cut)
    t = np.arange(long) / SR
    echo = rng.standard_normal(int(SR * 3.2)) * np.exp(-np.arange(int(SR * 3.2)) / SR * 1.5)
    tail = fftconvolve(_low(out, 700), _low(_low(echo, 420), 420))[:long]  # vọng qua mây và núi
    roll = 1 + .55 * np.interp(t, np.arange(0, 7, .22), rng.uniform(-1, 1, len(np.arange(0, 7, .22))))
    body = np.interp(t, [0, .05, .8, 2.5, 6.5], [0, .7, 1, .62, 0])
    x = out / (np.abs(out).max() + 1e-9) * (1.5 if near else .5) + tail / (np.abs(tail).max() + 1e-9) * body * roll * 1.15
    if near:  # tiếng xé: vô số tia lửa nhỏ nổ lách tách rồi vỡ ra thành một tiếng chát
        w = int(SR * .5)
        k = np.arange(w) / SR
        sparks = np.zeros(w)
        at = np.sort(rng.beta(2., 2.6, 260) * .42 * SR).astype(int)
        np.add.at(sparks, at, rng.uniform(.2, 1, 260) ** 2 * rng.choice([-1, 1], 260))
        tear = sosfilt(butter(1, [420, 5200], "band", fs=SR, output="sos"), fftconvolve(sparks, np.exp(-np.arange(900) / 130.) * rng.standard_normal(900))[:w])
        burst = sosfilt(butter(1, [300, 3800], "band", fs=SR, output="sos"), rng.standard_normal(w)) * np.exp(-(k - .06).clip(0) * 11) * np.minimum(1, k / .05) ** 2
        x[:w] += (tear / np.abs(tear).max() * .8 + burst / np.abs(burst).max() * .9) * np.interp(k, [0, .32, .5], [1, .8, 0])
    x = np.tanh(x * 1.7) * np.interp(t, [0, 5, 6.5], [1, .6, 0])
    return (x * .95 / np.abs(x).max()).astype(np.float32)
