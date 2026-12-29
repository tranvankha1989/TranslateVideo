"""Hiệu ứng cảnh: kịch bản ghi gì thì diễn đúng cái đó, trước câu thoại, đủ hình lẫn tiếng."""
import unittest
from pathlib import Path

import numpy as np

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmLook, FilmProject, FilmScene
from app.services.film import script_form
from app.services.film.engine import cues, noises
from app.services.film.engine.draw import Ht, W
from app.services.film.engine.director import Director


def film():
    p = FilmProject(name="Phim", genre="wuxia", characters=[FilmCharacter(id="a", name="An"), FilmCharacter(id="b", name="Bình")])
    p.episodes.append(FilmEpisode(title="Một"))
    return p


def beats(*lines):
    p = film()
    got = script_form.read("\n".join(["TÊN TẬP: X", "", "CẢNH 1: Bờ suối", "Nơi chốn: bờ sông", "Đứng từ trái sang phải: An, Bình", *lines]), p, p.episodes[0])
    return got["scenes"][0]["beats"], got


def stage_of(name, place="river"):
    s = FilmScene(background=place, beats=[FilmBeat(type="say", who="a", target="b", text="Đêm nay yên quá."), FilmBeat(type="wait", seconds=2, sound=name), FilmBeat(id="sau", type="say", who="a", target="b", text="Sao sấm vẫn vang?")])
    d = Director(s.model_dump(), [FilmCharacter(id=c, name=c, look=FilmLook()).model_dump() for c in "ab"], {}, {}, {}, Path("."), genre="wuxia")
    return d.build()


class Script(unittest.TestCase):
    def test_own_line(self):
        got, _ = beats("An nói với Bình: Đêm nay yên quá.", "[Hiệu ứng] tiếng sấm, 2 giây", "An nói với Bình (ngạc nhiên): Sao sấm vẫn vang?")
        self.assertEqual([(b["type"], b.get("sound")) for b in got], [("say", None), ("wait", "thunder"), ("say", None)])

    def test_inside_brackets(self):
        got, _ = beats("An nói với Bình (sợ hãi, kèm sấm chớp): Sao sấm vẫn vang?", "An nói với Bình (sợ hãi): Ta đi thôi.")
        self.assertEqual([(b["type"], b.get("sound")) for b in got], [("wait", "thunder"), ("say", None), ("say", None)])
        self.assertEqual(got[1]["emotion"], "scared")

    def test_every_name_reads_back(self):
        for k, name in script_form.NOISES.items():
            got, _ = beats(f"[Hiệu ứng] {name}, 2 giây", "An nói với Bình: Đi thôi.")
            self.assertEqual(got[0].get("sound"), k, name)

    def test_loose_names(self):
        for text, k in (("sấm chớp", "thunder"), ("gió lốc nổi lên", "gale"), ("động đất", "quake"), ("trời tối sầm lại", "dark"), ("ánh sáng chói lòa", "glow"), ("một vụ nổ lớn", "boom")):
            self.assertEqual(noises.named(text), k, text)

    def test_unknown_is_reported(self):
        got, full = beats("[Hiệu ứng] cá voi bay", "An nói với Bình: Đi thôi.")
        self.assertEqual([b["type"] for b in got], ["say"])
        self.assertTrue(any("hiệu ứng" in str(x) for x in full["skipped"]))

    def test_silence_still_works(self):
        got, _ = beats("[Im lặng] 1 giây", "[Im lặng] 2 giây, tiếng sấm", "An nói với Bình: Đi thôi.")
        self.assertEqual([b.get("sound") for b in got[:2]], [None, "thunder"])


class Stage(unittest.TestCase):
    def test_lightning_then_line(self):
        S = stage_of("thunder")
        self.assertEqual(len(S.bolts), 2)
        crack = [t for t, n, *_ in S.sfx if n == "thunder"][0]
        talk = max(t0 for c in S.nv for t0, _ in c.talk)
        self.assertLess(crack, talk - 25)

    def test_no_sky_inside_a_cave(self):
        S = stage_of("thunder", "cave")
        self.assertEqual(S.bolts, [])
        self.assertTrue(S.flash)

    def test_all_draw(self):
        for name in cues.SEEN:
            S = stage_of(name)
            blank = np.full((Ht, W, 3), 90, np.uint8)
            t0 = next(t for t, n, *_ in S.sfx if n == cues.SOUND.get(name, name))
            for h in S.post:
                f = h(blank.copy(), np.zeros((Ht // 2, W // 2, 3), np.float32), None, t0 + 24, 60)
                self.assertEqual(f.shape, blank.shape, name)
            self.assertTrue(S.post or S.bolts or S.flash or S.dim, name)


if __name__ == "__main__":
    unittest.main()
