"""Thức tỉnh: máy lia sát vào dấu ấn rồi lia ra; tung chiêu hệ nào dấu ấn mang màu hệ đó."""
import unittest
from pathlib import Path

import numpy as np

from app.schemas.film import FilmBeat, FilmCharacter, FilmForm, FilmLook, FilmScene
from app.services.film.engine import elements
from app.services.film.engine.director import Director
from app.services.film.engine.draw import W
from app.services.film.engine.motion import HEAD


def scene(*beats):
    look = FilmLook(forms=[FilmForm(id="set", element="lightning", color="#35e0ff"), FilmForm(id="lua", element="fire", color="#ff7a1e")])
    cast = [FilmCharacter(id="a", name="A", look=look), FilmCharacter(id="b", name="B", look=FilmLook())]
    d = Director(FilmScene(background="ruins", beats=[FilmBeat(**b) for b in beats]).model_dump(), [c.model_dump() for c in cast], {}, {}, {}, Path("."))
    S = d.build()
    return S, next(x for x in S.nv if x.id == "a")


class Awaken(unittest.TestCase):
    def test_camera_goes_to_the_forehead_then_back(self):
        S, a = scene({"type": "say", "who": "a", "target": "b", "text": "Ta không lùi nữa."}, {"type": "awaken", "who": "a", "form": "set"})
        born, form = a.awake[-1]
        free = form["free"]
        self.assertGreater(free, born + 20)
        near, wide = S.CAM[S.real(born + 14)], S.CAM[S.real(free + 45)]
        self.assertGreater(near[2], 3 * wide[2])
        self.assertLess(abs(near[0] - a.at(born + 14)[HEAD][0]) * near[2], W * .4)  # đầu nằm trong khung
        self.assertTrue(np.all(np.isfinite(S.CAM)))

    def test_mark_takes_the_colour_of_each_skill(self):
        S, a = scene(*({"type": "special", "who": "a", "target": "b", "form": f, "result": "block"} for f in ("set", "lua")))
        self.assertEqual(len(a.glows), 2)
        (s0, e0, c0), (s1, e1, c1) = a.glows
        self.assertNotEqual(c0, c1)
        self.assertLessEqual(e0, s1)
        self.assertIsNotNone(elements.casting(a, (s0 + e0) / 2))
        for q in (s0 - 5, e1 + 20):  # ngoài lúc tung chiêu thì trở lại như cũ
            now = elements.casting(a, q)
            self.assertTrue(now is None or now[1] == 0, now)


if __name__ == "__main__":
    unittest.main()
