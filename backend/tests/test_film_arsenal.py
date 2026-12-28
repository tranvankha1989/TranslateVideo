"""Kho vũ khí riêng: thêm món mới thì đánh đúng kiểu món gốc, xóa món thì phim đang dùng không hỏng."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from app.schemas.film import FilmBeat, FilmCharacter, FilmProject, FilmScene
from app.services.film import arsenal, script_form, store
from app.services.film.engine import arms, weapon_art
from app.services.film.engine.director import next_weapons


def picture(w, h, points):
    img = np.full((h, w, 3), (0, 255, 0), np.uint8)
    cv2.polylines(img, [np.array(points, np.int32)], False, (200, 60, 230), 40)
    return cv2.imencode(".png", img)[1].tobytes()


BOW = picture(600, 900, [(150, 60), (400, 300), (450, 450), (400, 600), (150, 840)])
SPEAR = picture(1200, 400, [(60, 200), (1140, 200)])


class Arsenal(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.patch = patch.object(store, "FILMS_DIR", Path(self.dir.name))
        self.patch.start()
        arsenal.view()

    def tearDown(self):
        self.patch.stop()
        self.dir.cleanup()
        arsenal._use({"own": [], "hidden": []})

    def test_every_style_is_a_real_weapon(self):
        self.assertEqual([k for k in arsenal.STYLES if k not in arms.ARMS or k in arms.LIMP], [])

    def test_a_new_bow_is_found_by_name_and_shoots(self):
        kid = arsenal.add("Truy Nguyệt Thần Cung", "long_bow", BOW)["own"][0]["id"]
        self.assertEqual(arms.find("rút Truy Nguyệt Thần Cung ra"), kid)
        self.assertIn("Truy Nguyệt Thần Cung", arms.listing())
        c = FilmCharacter(id="aa", name="A", weapon=kid)
        s = FilmScene(beats=[FilmBeat(type="get_weapon", who="aa", weapon=kid)])
        out = arsenal.resolve({"kind": "x", "scene": s.model_dump(), "characters": [c.model_dump()], "weapons": {"aa": kid}})
        self.assertEqual((out["characters"][0]["weapon"], out["scene"]["beats"][0]["weapon"], out["weapons"]["aa"]), ("long_bow",) * 3)
        look = out["characters"][0]["look"]
        self.assertTrue(Path(look["arts"]["long_bow"]).is_file())
        im = np.zeros((400, 400, 3), np.uint8)
        weapon_art.show(look, im, None, "long_bow", (200, 200), (300, 200), 1., 1, 0, nock=(150, 200))
        self.assertTrue(im.any())

    def test_a_bow_drawn_the_wrong_way_round_is_turned(self):
        left = cv2.imencode(".png", cv2.imdecode(np.frombuffer(BOW, np.uint8), 1)[:, ::-1])[1].tobytes()
        a, b = weapon_art.intake(BOW, "long_bow")[1], weapon_art.intake(left, "long_bow")[1]
        self.assertLess(abs(a[..., 3].astype(int) - b[..., 3]).mean(), 3)

    def test_wrong_pictures_and_names_are_refused(self):
        for name, base, data in (("Cung", "long_bow", SPEAR), ("Kiếm", "sword", SPEAR), ("Thương", "spear", BOW), ("", "spear", SPEAR), ("Trường kiếm", "spear", SPEAR), ("Roi", "whip", SPEAR), ("Lạ", "spear", b"x")):
            with self.assertRaises(store.FilmError):
                arsenal.add(name, base, data)
        self.assertEqual(arsenal.view()["own"], [])

    def test_deleting_keeps_old_films_working(self):
        kid = arsenal.add("Phá Vân Thương", "spear", SPEAR)["own"][0]["id"]
        arsenal.hide([kid, "umbrella", "khong_co"])
        self.assertEqual(arsenal.view()["hidden"], [kid, "umbrella"])
        self.assertNotIn("Phá Vân Thương", arms.listing())
        self.assertNotIn("Bảo tán", arms.listing())
        FilmCharacter(id="aa", name="A", weapon=kid)  # phim cũ vẫn mở được
        FilmCharacter(id="aa", name="A", weapon="own-spear-00000000")  # kể cả khi chép sang máy khác không có hình
        self.assertEqual(arms.name("own-spear-00000000"), "Trường thương")
        arsenal.hide([])
        self.assertIn("Phá Vân Thương", arms.listing())

    def test_an_own_sword_can_break(self):
        self.assertEqual(next_weapons({"aa": "own-sword-00000000"}, {"beats": [{"type": "break_weapon", "who": "aa"}]})["aa"], "broken")

    def test_the_outside_writer_is_told_about_it(self):
        arsenal.add("Phá Vân Thương", "spear", SPEAR)
        import inspect
        self.assertIn("arms.OWN", inspect.getsource(script_form))


if __name__ == "__main__":
    unittest.main()
