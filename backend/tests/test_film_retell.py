import unittest

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmProject, FilmScene
from app.services.film import retell, script_form

HEAD = "MỞ ĐẦU BẰNG TÓM TẮT TẬP TRƯỚC"


def film():
    done = FilmScene(beats=[FilmBeat(type="say", who="aa", text="Ta đi tìm sư phụ.")])
    return FilmProject(id="phim_1", name="Phim", characters=[FilmCharacter(id="aa", name="A")],
                       episodes=[FilmEpisode(id="t1", summary="A rời làng.", scenes=[done]), FilmEpisode(id="t2")])


class Retell(unittest.TestCase):
    def test_every_later_episode_opens_with_a_recap(self):
        p = film()
        self.assertNotIn(HEAD, script_form.build(p, p.episodes[0], "", 5))
        text = script_form.build(p, p.episodes[1], "", 5)
        self.assertEqual(text.count(HEAD), 1)
        self.assertIn("khoảng 30 giây", text)

    def test_the_user_can_refuse_it(self):
        p = film()
        for idea in ("Không cần tóm tắt tập trước", "bỏ phần tóm tắt"):
            self.assertNotIn(HEAD, script_form.build(p, p.episodes[1], idea, 5))
        for idea in ("Tóm tắt tập trước khoảng 1 phút", "đừng bỏ đoạn tóm tắt"):
            self.assertIn(HEAD, script_form.build(p, p.episodes[1], idea, 5))

    def test_left_out_when_revising_or_following_a_source(self):
        p = film()
        p.episodes[1].scenes = p.episodes[0].scenes
        self.assertNotIn(HEAD, script_form.build(p, p.episodes[1], "", 5, revise=True))
        p.episodes[1].source = "Kịch bản có sẵn"
        self.assertNotIn(HEAD, script_form.build(p, p.episodes[1], "", 5))

    def test_short_episodes_get_a_short_recap(self):
        self.assertEqual([retell.seconds(m) for m in (1, 2, 5, 10)], [15, 15, 30, 30])

    def test_retelling_the_whole_story_is_reported(self):
        tell = lambda n: FilmScene(beats=[FilmBeat(type="narrate", text="Chuyện cũ.")] * n)
        play = FilmScene(beats=[FilmBeat(type="say", who="aa", text="Đi thôi.")])
        self.assertEqual([retell.too_long(x) for x in ([tell(2), tell(2), play], [tell(6), play], [tell(4), play], [play, tell(6)])], [2, 1, 0, 0])


if __name__ == "__main__":
    unittest.main()
