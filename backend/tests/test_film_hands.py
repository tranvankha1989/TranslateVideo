import unittest
from types import SimpleNamespace

import numpy as np

from app.services.film.engine import hands
from app.services.film.engine.motion import LE, LH


class Hands(unittest.TestCase):
    def drawn(self, far):
        """Bề ngang của bàn tay vẽ ra khi vai cách cổ tay `far` điểm ảnh."""
        im = np.zeros((200, 600, 3), np.uint8)
        c = SimpleNamespace(look={}, k=1., c=(200, 200, 200), c2=(200, 200, 200))
        v = SimpleNamespace(z=1., p=lambda x, y: (x, y))
        p = np.zeros((14, 2))
        p[LE], p[LH] = (60, 100), (100, 100)
        hands.rest(im, v, c, p, "L", (100 + far, 100), 30, 0)
        x = np.where(im.any((0, 2)))[0]
        return x.max() - x.min()

    def test_the_wrist_is_never_stretched_to_reach_the_shoulder(self):
        self.assertLess(self.drawn(300), 60)
        self.assertLessEqual(self.drawn(300), self.drawn(20) + 8)


if __name__ == "__main__":
    unittest.main()
