"""Phần soát kịch bản: không báo nhầm tiếng động là im lặng, không chê câu hô gọi, báo khi thiếu đòn quyết định."""
import unittest

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmPlace, FilmProject, FilmScene
from app.services.film import logic, pace, places, script_form, store


def beat(k, kind, **more):
    return FilmBeat(id=f"b{k}", type=kind, **more)


def say(k, count):
    return beat(k, "say", who="ab"[k % 2] * 2, text=" ".join(f"chữ{k}x{i}" for i in range(count)) + ".")


def film(genre="wuxia"):
    return FilmProject(id="phim_1", name="Phim", genre=genre, characters=[FilmCharacter(id="aa", name="A"), FilmCharacter(id="bb", name="B")])


def scene(n, *beats):
    return FilmScene(id=f"c{n}", title="Cảnh", beats=list(beats))


class Checks(unittest.TestCase):
    def test_sound_is_not_silence(self):
        p = film()
        loud, still = (pace.scene_pace(p, scene(1, beat(1, "wait", seconds=2, sound=s))) for s in ("thunder", None))
        self.assertEqual((loud.lull, still.act), (0, 0))
        self.assertGreater(min(loud.act, still.lull, loud.run), 0)  # người vẫn đứng yên nên vẫn tính vào đoạn đứng nói

    def short(self, *counts):
        return any("bị cụt" in x for x in logic.problems(film(), [scene(1, *(say(k, c) for k, c in enumerate(counts)))], 60, None))

    def test_only_mostly_short_talk_is_clipped(self):
        self.assertFalse(self.short(15, 16, 4, 8))
        self.assertFalse(self.short(11, 11, 9, 12, 9, 10, 11))
        self.assertTrue(self.short(7, 13, 6, 10, 9, 8))

    def test_doing_what_the_prompt_says_is_never_scolded(self):
        """Câu lệnh dặn mức nào thì phần soát nhắc đúng mức đó: viết sát mức cho phép vẫn không bị nhắc."""
        p = film()
        p.episodes = [FilmEpisode(id="t")]
        full = scene(1, *(say(k, 26) for k in range(pace.TALK_LINES)), beat(7, "act", who="aa", doing="look"), *(say(k, 26) for k in range(8, 8 + pace.TALK_LINES)))
        self.assertFalse([x for x in logic.problems(p, [full], 60, None) if "chỉ đứng nói" in x or "quá dài" in x or "bị cụt" in x])
        self.assertLess(pace.scene_pace(p, full).run, pace.STILL_MAX)
        self.assertIn(f"quá {pace.TALK_LINES} dòng thoại", script_form.build(p, p.episodes[0], "", 5))

    def test_one_reminder_for_many_scenes(self):
        long = [scene(n, *(say(10 * n + k, 20) for k in range(9))) for n in (1, 2, 3)]
        found = [x for x in logic.problems(film(), long, 60, None) if "chỉ đứng nói, không ai làm gì" in x]
        self.assertEqual(len(found), 1)
        self.assertTrue(all(f"Cảnh {n}" in found[0] for n in (1, 2, 3)))

    def test_two_whole_sentences_are_not_one_long_line(self):
        line = lambda *n: beat(1, "say", who="aa", text=" ".join(" ".join(f"từ{i}{j}" for j in range(c)) + "." for i, c in enumerate(n)))
        found = lambda b: any("quá dài" in x for x in logic.problems(film(), [scene(1, b)], 60, None))
        self.assertFalse(found(line(10, 25)))
        self.assertTrue(found(line(40)))

    def test_a_late_fight_needs_a_decisive_move(self):
        fight, talk = beat(1, "fight", who="aa", target="bb"), say(2, 12)
        hit, held = (beat(3, "special", who="aa", target="bb", result=r) for r in ("hit", "block"))
        for scenes, want in (([scene(1, talk), scene(2, fight)], 1), ([scene(1, fight), scene(2, talk)], None),
                             ([scene(1, talk), scene(2, fight, held)], 1), ([scene(1, talk), scene(2, fight, hit)], None)):
            self.assertEqual(pace.unfinished(film(), scenes), want)
            if want is None and hit in scenes[-1].beats:
                self.assertTrue(store.finale(FilmEpisode(id="t", scenes=scenes)))
        self.assertIsNone(pace.unfinished(film("detective"), [scene(1, talk), scene(2, fight)]))

    def test_rooms_are_drawn_with_shut_windows(self):
        inn = FilmPlace(id="n_1", name="Quán", base="hall", inside=True, prompt="an inn")
        self.assertIn("no sky", places.drawing(inn, "any", "portrait"))
        self.assertNotIn("no sky", places.drawing(inn.model_copy(update={"inside": False}), "day", "portrait"))

    def test_the_length_is_only_a_wish(self):
        talk = [scene(1, say(1, 12), say(2, 12))]
        said = lambda seconds: any("mong muốn" in x for x in logic.problems(film(), talk, seconds, 10))
        self.assertEqual([said(s) for s in (200, 400, 600, 1200)], [True, False, False, False])

    def test_the_outside_writer_is_told(self):
        p = film()
        p.episodes.append(FilmEpisode(id="t1"))
        text = script_form.build(p, p.episodes[0], "", 10)
        for x in ("ĐÒN QUYẾT ĐỊNH:", "DẤU HIỆU ĐI KÈM", "cửa sổ đóng kín", "MONG MUỐN"):
            self.assertIn(x, text)


if __name__ == "__main__":
    unittest.main()
