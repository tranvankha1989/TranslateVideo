import unittest

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmProject, FilmScene
from app.services.film import fresh, reason, script_form, story_depth

HEAD = "TẬP NÀY PHẢI MỚI"


def scene(place, *beats):
    return FilmScene(background=place, beats=[FilmBeat(type="say", who="aa", text="Đi thôi."), *beats])


def film():
    soak = FilmBeat(type="act", who="aa", doing="soak")
    end = [FilmBeat(type="special", who="aa", target="bb", result="hit"), FilmBeat(type="leave", who="bb")]
    old = [scene("river", soak), scene("river"), scene("river"), scene("river", *end)]
    return FilmProject(id="phim_1", name="Phim", characters=[FilmCharacter(id="aa", name="An"), FilmCharacter(id="bb", name="Bá", role="phản diện")],
                       episodes=[FilmEpisode(id="t1", scenes=old), FilmEpisode(id="t2", scenes=old), FilmEpisode(id="t3")])


class Fresh(unittest.TestCase):
    def test_the_prompt_lists_what_was_already_used(self):
        p = film()
        self.assertNotIn(HEAD, script_form.build(p, p.episodes[0], "", 5))
        text = script_form.build(p, p.episodes[2], "", 5)
        self.assertEqual(text.count(HEAD), 1)
        for said in ("Tập 2: diễn ra ở bờ suối", "Không quay lại bờ suối", "An đã ra đòn quyết định 2 tập", "KHÔNG diễn lại: ngâm", "Bá thua rồi rút lui"):
            self.assertIn(said, text)
        p.episodes[2].source = "Kịch bản có sẵn"
        self.assertNotIn(HEAD, script_form.build(p, p.episodes[2], "", 5))

    def test_a_copy_of_the_last_episode_is_reported(self):
        p = film()
        found = " ".join(fresh.notes(p, p.episodes[2], p.episodes[1].scenes))
        for said in ("ngâm", "nơi các tập trước", "cao trào giống Tập 2"):
            self.assertIn(said, found)
        self.assertEqual(fresh.notes(p, p.episodes[2], [scene("desert"), scene("peak"), scene("hall"), scene("river")]), [])
        self.assertEqual(fresh.notes(p, p.episodes[0], p.episodes[0].scenes), [])

    def test_a_long_retelling_at_the_start_is_reported(self):
        p, tell = film(), FilmScene(beats=[FilmBeat(type="narrate", text="Chuyện cũ.")] * 2)
        new = [scene("desert"), scene("peak"), scene("hall")]
        self.assertIn("Cảnh 1 tới Cảnh 3", " ".join(fresh.notes(p, p.episodes[2], [tell] * 3 + new)))
        self.assertEqual(fresh.notes(p, p.episodes[0], [tell] * 3 + new), [])

    def test_examples_do_not_feed_the_story(self):
        self.assertIn(fresh.LEDGER, reason.LEDGER)
        for word in ("suối thuốc", "kinh mạch đã bị sấm", "Bạch Dao", "sư phụ là thật hay giả"):
            self.assertNotIn(word, story_depth.GUIDE)


if __name__ == "__main__":
    unittest.main()
