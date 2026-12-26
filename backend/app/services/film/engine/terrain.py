"""Mặt đất nhấp nhô: đường rừng, đường núi có chỗ cao chỗ thấp thay vì phẳng lì."""
from zlib import crc32

import numpy as np

from .backgrounds import base

# nơi chốn -> (cao thấp chênh nhau, gò nhỏ); nơi không có trong bảng thì phẳng: sân, phố, bến, đại điện, hang
ROLL = {"forest": (74, 12), "bamboo": (62, 10), "snow": (78, 10), "peak": (84, 14), "desert": (90, 8), "ruins": (56, 14), "storm": (62, 12), "red": (56, 12),
        "abyss": (50, 14), "village": (30, 6), "camp": (26, 6), "sunset": (36, 8), "dawn": (36, 8), "night": (36, 8), "river": (20, 4)}


def make(place, seed: str):
    """Hàm độ cao của mặt đất theo x, luôn từ 0 trở lên. Cùng một nơi thì cùng một địa thế."""
    big, small = ROLL.get(base(place), (0, 0))
    if not big:
        return None
    r = crc32(seed.encode()) % 6283 / 1000
    return lambda x: big * (.5 + .5 * np.sin(np.asarray(x) / 290 + r)) + small * (.5 + .5 * np.sin(np.asarray(x) / 97 + 2.3 * r))
