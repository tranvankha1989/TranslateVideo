"""Cách dàn dựng phải đi theo câu chuyện: tình thế nào diễn kiểu nấy, không hợp thì không dùng. Chạy: python -m unittest tests.test_film_craft"""
import unittest

import numpy as np

from app.schemas.film import FilmBeat, FilmScene
from app.services.film import script_form, writer
from app.services.film.engine import craft, situation
from app.services.film.engine.director import FOE, WOUND, next_weapons, plan
from app.services.film.engine.motion import HIP
from tests.test_film_duels import project, staged

FOES = {"dich" + FOE: 1}
say = lambda who, text, target=None: {"type": "say", "who": who, "target": target, "text": text}
fight = lambda a, b, **k: {"type": "fight", "who": a, "target": b, **k}
mood = lambda beats, book=FOES, scene=None: next(b["mood"] for b in reversed(plan(beats, book, scene or {})) if b["type"] == "fight")


class Reading(unittest.TestCase):
    CASES = [
        ("test", [say("thay", "Để ta xem kiếm pháp của con tới đâu."), fight("thay", "tro")], {}),
        ("test", [say("dich", "Hôm nay ta lên đài tỉ thí với ngươi."), fight("tro", "dich")], {}),
        ("fury", [say("tro", "Món nợ máu này, hôm nay ta bắt ngươi phải trả."), fight("tro", "dich")], {}),
        ("guard", [say("tro", "Sư phụ lùi lại phía sau con."), fight("tro", "dich")], {}),
        ("guard", [fight("tro", "dich")], {"thay" + WOUND: 2}),
        ("comeback", [{"type": "special", "who": "dich", "target": "tro", "result": "hit"}, say("tro", "Ta vẫn còn đứng được."), fight("tro", "dich")], {}),
        ("crush", [say("dich", "Ngươi chưa phải đối thủ của ta."), fight("dich", "tro")], {}),
        ("crush", [fight("tro", "dich")], {"dich" + WOUND: 2}),
        ("mercy", [say("tro", "Ta không muốn đánh với ngươi."), fight("tro", "dich")], {}),
        ("even", [say("tro", "Trả lại bức thư đây."), fight("tro", "dich")], {}),
    ]

    def test_story_decides(self):
        for want, beats, book in self.CASES:
            with self.subTest(want=want, beats=beats):
                self.assertEqual(mood(beats, FOES | book), want)

    def test_the_scene_itself_tells(self):
        self.assertEqual(mood([fight("tro", "dich")], scene={"title": "Một mình chặn cửa"}), "guard")
        self.assertEqual(mood([fight("dich", "tro")], scene={"context": "Trò đứng chắn trước Thầy."}), "even")
        self.assertEqual(mood([fight("dich", "tro"), {"type": "kneel", "who": "tro"}]), "crush")

    def test_writer_has_the_last_word(self):
        self.assertEqual(mood([say("tro", "Món nợ máu này phải trả."), fight("tro", "dich", mood="mercy")]), "mercy")

    def test_old_talk_does_not_leak_into_the_next_fight(self):
        beats = [say("tro", "Món nợ máu này phải trả."), fight("tro", "dich"), say("dich", "Khá lắm."), fight("tro", "dich")]
        self.assertEqual([b["mood"] for b in plan(beats, FOES) if b["type"] == "fight"], ["fury", "even"])


class Choosing(unittest.TestCase):
    def test_every_skill_says_when_and_when_not(self):
        from app.services.film.engine.staging import PLAY
        self.assertEqual(set(PLAY), set(craft.CRAFTS))
        for k, c in craft.CRAFTS.items():
            self.assertTrue(c.fits and c.why and c.never and c.rest >= 1 and set(c.fits) <= set(situation.SITUATIONS), k)

    def test_never_outside_its_situation_and_never_twice_running(self):
        for m in situation.SITUATIONS:
            log = []
            for _ in range(8):
                k = craft.choose(m, log)
                if k:
                    self.assertIn(m, craft.CRAFTS[k].fits)
                    self.assertTrue(m in situation.GENTLE or k not in log[-craft.CRAFTS[k].rest:])
                log.append(k)
        self.assertEqual(craft.choose("even", []), "")

    def test_the_film_remembers(self):
        s = {"beats": [say("dich", "Ngươi chưa phải đối thủ của ta."), fight("dich", "tro")]}
        book = {"tro": "sword", "dich": "sword"} | FOES
        one = next_weapons(book, s)
        two = next_weapons(one | {"tro" + WOUND: 0}, s)
        self.assertEqual(two[craft.LOG], ["catch", "sidestep"])

    def test_sparring_hurts_nobody(self):
        book = {"tro": "sword", "thay": "sword"} | FOES
        self.assertNotIn("tro" + WOUND, next_weapons(book, {"beats": [fight("thay", "tro", mood="test")]}))
        self.assertIn("tro" + WOUND, next_weapons(book, {"beats": [fight("dich", "tro", mood="crush")]}))


class Acting(unittest.TestCase):
    def test_every_way_plays_to_the_end(self):
        for arms in ("sword", "none"):
            for m in situation.SITUATIONS:
                for log in ([], [craft.choose(m, [])]):
                    for length in ("short", "long"):
                        for place in ("bamboo", "hall"):
                            p = project()
                            for c in p.characters:
                                c.weapon = arms
                            with self.subTest(arms=arms, mood=m, log=log, length=length, place=place):
                                d, S = staged(p, [fight("tro", "dich", mood=m, length=length), say("tro", "Xong rồi.")], background=place, log=log)
                                self.assertLess(d.t, 30 * (26 if length == "long" else 19))
                                a, v = d.on["tro"], d.on["dich"]
                                for q in np.arange(0, S.end, 7):
                                    for c in (a, v):
                                        self.assertTrue(np.isfinite(c.at(q)).all())
                                        self.assertTrue(d.limit[0] - 400 < c.x(q) < d.limit[1] + 400)
                                self.assertGreater(a.at(S.end - 2)[HIP, 1], 100)
                                if m in situation.GENTLE:
                                    self.assertGreater(min(v.at(q)[HIP, 1] for q in np.arange(20, S.end, 5)), 60)


class Script(unittest.TestCase):
    def test_form_round_trip(self):
        p = project()
        for k, (name, _) in situation.SITUATIONS.items():
            r = script_form.Reader(p) if hasattr(script_form, "Reader") else None
            b = script_form._action(r, "fight", "Đánh", f"Trò → Địch, trận dài, {name}")
            self.assertEqual((b["mood"], b["length"]), (k, "long"))

    def test_prompt_lists_the_situations(self):
        self.assertNotIn("@", writer.RULES.split('"mood" của "fight"')[1][:400])
        s = writer.clean_scene({"beats": [fight("tro", "dich", mood="linh tinh"), fight("tro", "dich", mood="fury")]}, project())
        self.assertEqual([b.mood for b in s.beats], [None, "fury"])
        self.assertIsInstance(FilmScene(beats=[FilmBeat(type="wait")]), FilmScene)


if __name__ == "__main__":
    unittest.main()
