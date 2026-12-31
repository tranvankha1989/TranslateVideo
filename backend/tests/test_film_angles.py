"""Các góc quay của nhân vật: cắt tấm bốn hình, dựng đoạn chen, và nhớ chỗ đứng qua các cảnh."""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("FILM_TALL", "1")

import cv2
import numpy as np

from app.schemas.film import FilmCharacter, FilmLook
from app.services.film import store
from app.services.film.engine import angles, sheet
from app.services.film.engine.director import ORDER, _after, actor_look, line_up


def drawn(back=(0, 255, 0), n=4) -> bytes:
    """Tấm hình giả: n người đứng thành hàng ngang."""
    im = np.full((900, 1600, 3), back, np.uint8)
    for k in range(n):
        x, ink = 200 + k * 400, (90, 50, 40)
        cv2.circle(im, (x, 160), 90, ink, -1)
        cv2.rectangle(im, (x - 60, 240), (x + 60, 540), ink, -1)
        for s in (-1, 1):
            cv2.line(im, (x + s * 50, 280), (x + s * 120, 500), ink, 36)
            cv2.line(im, (x + s * 30, 530), (x + s * 60, 840), ink, 50)
    cv2.line(im, (182, 215), (218, 215), (10, 10, 10), 6)  # miệng người đầu tiên
    return cv2.imencode(".png", im)[1].tobytes()


class Angles(unittest.TestCase):
    def test_cuts_four_figures_on_any_plain_background(self):
        for back in ((0, 255, 0), (255, 0, 255), (255, 255, 255)):
            got = angles.cut(drawn(back))
            self.assertEqual(len(got), 4)
            for p in got:
                self.assertEqual(p[0, 0, 3], 0)
                self.assertGreater(p.shape[0], 700)

    def test_refuses_a_wrong_sheet(self):
        with self.assertRaises(ValueError):
            angles.cut(drawn(n=3))

    def test_finds_mouth_and_ignores_stale_angles(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for k, p in zip(angles.KINDS, angles.cut(drawn())):
                (folder / f"goc_{k}.png").write_bytes(sheet.encode(p))
            self.assertIsNotNone(angles.figure(str(folder / "goc_front.png"))[3])
            self.assertIsNone(angles.figure(str(folder / "goc_high.png"))[3])
            (folder / "than.png").write_bytes(b"x")
            look = FilmLook(mode="body", body_image="than.png", angles={k: f"goc_{k}.png" for k in angles.KINDS}, angles_of="than.png")
            self.assertEqual(set(actor_look({"look": look.model_dump()}, folder, False)["angles"]), set(angles.KINDS))
            look.angles_of = "cu.png"
            self.assertEqual(actor_look({"look": look.model_dump()}, folder, False)["angles"], {})

    def test_angles_in_other_clothes_are_left_out(self):
        import cv2
        import numpy as np
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            def person(name, coat):
                im = np.zeros((300, 120, 4), np.uint8)
                im[20:80, 40:80] = (40, 60, 220, 255)
                im[80:200, 30:90] = (*coat, 255)
                im[200:290, 40:80] = (30, 30, 40, 255)
                cv2.imencode(".png", im)[1].tofile(str(Path(d) / name))
                return str(Path(d) / name)
            body, same, other = person("a.png", (40, 60, 200)), person("b.png", (44, 64, 206)), person("c.png", (40, 200, 230))
            self.assertTrue(angles.same_clothes(body, (same, same)))
            self.assertFalse(angles.same_clothes(body, (other, other)))
            self.assertTrue(angles.same_clothes(body, ()))

    def test_old_characters_keep_their_pictures(self):
        """Nhân vật chưa có góc quay thì mã nhận dạng cảnh không được đổi, kẻo app vẽ lại hết."""
        c = FilmCharacter(id="a", name="An")
        kept = store._cast(type("P", (), {"characters": [c]})(), ["a"], False)[0]["look"]
        self.assertFalse({"angles", "angles_of"} & set(kept))


class Places(unittest.TestCase):
    def test_script_cannot_swap_sides(self):
        self.assertEqual(line_up(["a", "b"], [], {ORDER: ["a", "b"]}, set(), {"a", "b"}, ["b", "a"]), ["a", "b"])

    def test_first_meeting_follows_the_script(self):
        self.assertEqual(line_up(["a", "b"], [], {}, set(), {"a", "b"}, ["b", "a"]), ["b", "a"])

    def test_enemies_stay_on_their_side(self):
        got = line_up(["a", "x", "b"], [], {ORDER: ["x", "a"]}, {"x"}, {"a", "b", "x"}, ["a", "b", "x"])
        self.assertEqual(got[0], "x")

    def test_far_shots_do_not_move_anyone(self):
        state = {"a": None, "b": None, "x": None, "x!": 1, ORDER: ["b", "a", "x"]}
        beats = [{"type": "shoot", "who": "b", "target": "x"}, {"type": "say", "who": "a", "target": "x", "text": "ừ"}]
        self.assertEqual(_after(state, {"cast": ["a", "b", "x"]}, beats), ["b", "a", "x"])


if __name__ == "__main__":
    unittest.main()
