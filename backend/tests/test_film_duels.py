"""Chào hỏi phải có lời, và các trận đánh không lặp lại nhau: bay lên rồi thì phân thắng bại ngay trên không."""
import unittest

import numpy as np

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmForm, FilmLook, FilmProject, FilmScene
from app.services.film import manners
from app.services.film.engine import duels, elements, moves, stances
from app.services.film.engine.director import FIGHTS, FOE, POSE, Director, next_weapons, plan
from app.services.film.engine.motion import HIP, LH, NECK, RH
from app.services.film.engine.draw import Ht, W
from app.services.film.store import start_weapons


def person(cid, name, role, weapon="sword"):
    return FilmCharacter(id=cid, name=name, role=role, weapon=weapon, look=FilmLook())


def project(genre="wuxia"):
    return FilmProject(name="Phim", genre=genre, characters=[person("tro", "Trò", "Đệ tử"), person("thay", "Thầy", "Sư phụ"), person("dich", "Địch", "Phản diện")])


def staged(p, beats, count=0, background="bamboo", log=()):
    s = FilmScene(background=background, beats=[FilmBeat(**b) for b in beats])
    weapons = {c.id: c.weapon for c in p.characters} | {"dich" + FOE: 1, FIGHTS: count, "fights_log": list(log)}
    d = Director(s.model_dump(), [c.model_dump() for c in p.characters], weapons, {}, {}, __import__("pathlib").Path("."), genre=p.genre)
    return d, d.build()


class Greeting(unittest.TestCase):
    MEET = [{"type": "enter", "who": "thay"}, {"type": "say", "who": "thay", "target": "tro", "text": "Ta về rồi đây."}, {"type": "kneel", "who": "tro"}]

    def test_kneeling_before_the_master_becomes_a_bow(self):
        out = plan([dict(b) for b in self.MEET])
        self.assertEqual((out[2]["type"], out[2]["doing"], out[2]["target"]), ("act", "bow", "thay"))
        self.assertNotIn("told", out[2])

    def test_a_silent_bow_gets_a_line_once(self):
        p = project()
        s = FilmScene(beats=[FilmBeat(**b) for b in self.MEET])
        self.assertEqual(len(manners.silent(p, s)), 1)
        manners.speak(p, s)
        self.assertEqual(s.beats[3].text, "Đệ tử bái kiến sư phụ.")
        self.assertEqual((s.beats[3].who, s.beats[3].target), ("tro", "thay"))
        self.assertEqual(manners.silent(p, s), [])
        self.assertEqual(len(manners.speak(p, s).beats), 4)

    def test_confessing_still_kneels(self):
        out = plan([*map(dict, self.MEET), {"type": "say", "who": "tro", "target": "thay", "text": "Đệ tử có tội, xin sư phụ trách phạt."}])
        self.assertEqual((out[2]["type"], out[2]["honor"]), ("kneel", "thay"))

    def test_beaten_people_kneel_and_say_nothing(self):
        p = project()
        s = FilmScene(beats=[FilmBeat(type="say", who="thay", target="tro", text="Cẩn thận!"), FilmBeat(type="special", who="dich", target="tro", result="hit"), FilmBeat(type="kneel", who="tro")])
        self.assertEqual(manners.silent(p, s), [])

    def test_other_genres_are_left_alone(self):
        s = FilmScene(beats=[FilmBeat(**b) for b in self.MEET])
        self.assertEqual(manners.silent(project("drama"), s), [])

    def test_the_bow_happens_during_the_line(self):
        p = project()
        d, S = staged(p, [*self.MEET, {"type": "say", "who": "tro", "target": "thay", "text": "Đệ tử bái kiến sư phụ."}])
        t0 = S.say[-1][0]
        keys = [k[0] for seg in d.on["tro"].seg if seg[1] == "@" and abs(seg[0] - t0) < 12 for k in seg[2]]
        self.assertIn("salute_low", keys)
        self.assertEqual(d.state["tro"], "stand")


    def test_the_next_scene_does_not_make_them_kneel_again(self):
        p = project()
        p.episodes = [FilmEpisode(number=1, scenes=[FilmScene(id="c1", beats=[FilmBeat(**b) for b in self.MEET]), FilmScene(id="c2", context="Trò quỳ một gối, cúi đầu.", beats=[FilmBeat(type="say", who="tro", target="thay", text="Con nghe đây.")])])]
        self.assertNotIn("tro" + POSE, start_weapons(p, p.episodes[0].id)["c2"])


class Duels(unittest.TestCase):
    FIGHT = [{"type": "fight", "who": "tro", "target": "dich"}]

    def test_neighbouring_fights_differ(self):
        for lofty in (True, False):
            for n in range(9):
                self.assertNotEqual(duels.shape(n, lofty, False), duels.shape(n + 1, lofty, False))

    def test_the_count_goes_on_to_the_next_scene(self):
        self.assertEqual(next_weapons({"tro": "sword", "dich": "sword"}, {"beats": self.FIGHT * 2})[FIGHTS], 2)

    def test_a_fight_in_the_air_ends_in_the_air(self):
        for n, way in enumerate(duels.SKYWARD):
            d, S = staged(project(), self.FIGHT, n)
            if way == "ground":
                self.assertFalse(S.spells)
                continue
            self.assertEqual(len(S.spells), 1, way)
            c1, c2 = S.spells[0]["c1"], S.spells[0]["c2"]
            for t in (c1, c2 - 1):
                self.assertGreater(d.on["tro"].at(t, False)[HIP, 1], 300, way)
            self.assertFalse([h for h in S.HIT if h[0] > c2 + 1], way)  # rơi xuống rồi thì không đánh lại nữa
            end = d.t + 40
            for who in ("tro", "dich"):
                self.assertLess(d.on[who].at(end, False)[HIP, 1], 200, way)
            self.assertLess(d.t / 30, 16, way)

    def test_the_named_skill_is_kept_for_its_own_step(self):
        out = plan([*map(dict, self.FIGHT), {"type": "special", "who": "tro", "target": "dich"}])
        self.assertTrue(out[0]["again"])

    def test_the_loser_stays_down_when_the_script_makes_them_kneel(self):
        d, _ = staged(project(), [*self.FIGHT, {"type": "kneel", "who": "dich"}])
        self.assertEqual(d.state["dich"], "kneel")
        d, _ = staged(project(), self.FIGHT)
        self.assertEqual(d.state["dich"], "stand")

    def test_nobody_fights_through_a_kneeling_friend(self):
        for n in range(4):
            d, S = staged(project(), [{"type": "special", "who": "dich", "target": "thay", "result": "hit"}, {"type": "kneel", "who": "thay"}, {"type": "fight", "who": "dich", "target": "tro", "length": "long"}], n)
            weak = d.on["thay"]
            sides = set()
            for t in np.arange(d.t - 200, d.t, 4):
                if not any(r["t0"] <= t < r["t1"] for r in S.arenas):
                    for w in ("tro", "dich"):
                        gap = d.on[w].x(t) - weak.x(t)
                        self.assertGreater(abs(gap), 90, (n, w))
                        sides.add(gap > 0)
            self.assertEqual(len(sides), 1, n)

    def test_every_shape_with_and_without_blades_near_and_far(self):
        for weapon in ("sword", "none", "bow"):
            for n in range(4):
                for length in ("short", "long"):
                    for place in ("bamboo", "hall", "river"):
                        p = project()
                        p.characters[2].weapon = weapon
                        d, S = staged(p, [self.FIGHT[0] | {"length": length}], n, place)
                        with self.subTest(weapon=weapon, n=n, length=length, place=place):
                            self.assertTrue(S.HIT)
                            self.assertLess(d.t / 30, 19)

    def test_nothing_freezes_or_waits(self):
        for n in range(4):
            d, S = staged(project(), self.FIGHT, n)
            self.assertLess(S.N - S.end, 30, n)  # cả trận cộng lại khựng chưa tới một giây
            run = [k for k in d.on["tro"].xk if k[2:] == ("g",)][1][0]
            blow = min(h[0] for h in S.HIT)
            leap = min((f[0] for f in d.on["tro"].fly), default=1e9)
            self.assertLess(min(blow, leap) - run, 14, n)  # chạy tới nơi là ra đòn hoặc nhún người bay lên ngay

    def test_a_skill_hurts_the_moment_it_touches(self):
        for move in elements.MOVES:
            d, S = staged(project(), [{"type": "special", "who": "dich", "target": "tro", "result": "hit"}])
            a, v, form = d.on["dich"], d.on["tro"], elements.make("fire", (200, 90, 40), move=move)
            v.wound[:] = [(0, 0)]
            c1, c2 = moves.times(move, 400)
            d.state["tro"] = "stand"
            d._cast_spell(a, v, form, False, elements.tones(form["col"]), 400, c1, c2, False)
            marks = [t for t, level in v.wound if level]
            self.assertEqual(marks, moves.touches(move, c1), move)
            self.assertTrue(all(c1 < t < c2 for t in marks), move)
            self.assertTrue(S.sfx and any(k.endswith(f":{c1 - 400}:{c2 - 400}") for _, k, *_ in S.sfx), move)  # tiếng chiêu theo đúng mốc của hình

    def test_every_move_has_its_own_stances(self):
        self.assertEqual(set(stances.CASTS), set(elements.MOVES))
        for move, pair in stances.CASTS.items():
            c1, c2 = moves.times(move, 0)
            for cast in pair:
                keys = stances.keys(cast, 0, c1)
                self.assertTrue(all(n >= 0 for _, n in keys), (move, keys))
                self.assertLessEqual(sum(n for _, n in keys), c2, move)  # dáng cuối xong trước cú nổ
        firsts = [cast[0][-1][0] for pair in stances.CASTS.values() for cast in pair]
        self.assertEqual(len(firsts), len(set(firsts)))  # nhìn dáng tụ lực là biết chiêu nào

    def test_earth_skills_are_cast_standing_on_the_ground(self):
        for move, up in (("spikes", False), ("wave", False), ("bolt", True)):
            p = project()
            p.characters[2].look.forms = [FilmForm(id="c", name="Chiêu", element="lightning", move=move)]
            d, S = staged(p, [{"type": "special", "who": "dich", "target": "tro", "form": "c", "result": "hit"}])
            self.assertEqual(S.spells[0]["move"], move)
            self.assertEqual(any(f[3] > 50 for f in d.on["dich"].fly), up, move)

    def test_summoned_things_clones_and_arrays(self):
        from app.services.film.engine import conjure, stage
        for move in conjure.KINDS:
            for result in ("hit", "block"):
                p = project()
                p.characters[2].look.forms = [FilmForm(id="c", name="Chiêu", element="fire", move=move)]
                d, S = staged(p, [{"type": "special", "who": "dich", "target": "tro", "form": "c", "result": result}])
                s = S.spells[0]
                self.assertEqual(s["move"], move)
                self.assertIsNotNone(s["middle"], move)  # vẫn hiện khi phần còn lại đã có bản 3D
                self.assertFalse([f for f in d.on["dich"].fly if f[3] > 50], move)
                crew = len(S.nv)
                with self.subTest(move=move, result=result):
                    i = S.real((s["c1"] + s["c2"]) / 2)
                    f, fx = np.zeros((Ht, W, 3), np.uint8), np.zeros((Ht // 2, W // 2, 3), np.float32)
                    f = s["middle"](f, fx, stage.view(S, i), S.CLK[i], i)
                    self.assertGreater((f.max(2) > 60).sum(), 3000)
                self.assertEqual(len(S.nv), crew)  # phân thân không lẫn vào dàn nhân vật thật

    def test_words_for_the_new_skills_are_understood(self):
        from app.services.film.profiles import GUESS
        import re
        guess = lambda text: next((m for m, words in GUESS if re.search(words, text)), None)
        self.assertEqual([guess(t) for t in ("triệu hồi rồng lửa lao vào địch", "phân thân thành năm người", "bày kiếm trận vây địch", "cự kiếm giáng xuống", "ném quả cầu lửa", "sét giáng xuống")],
                         ["summon", "clone", "array", "drop", "ball", "sky"])

    def test_two_skills_of_one_person_never_share_a_stance(self):
        forms = {k: elements.make(k2, (200, 90, 40), move="ball") for k, k2 in (("x", "fire"), ("y", "ice"))}
        got = [stances.pick({"forms": forms}, "tro", f, "ball") for f in forms.values()]
        self.assertIsNot(*got)
        self.assertIs(got[0], stances.pick({"forms": forms}, "tro", forms["x"], "ball"))

    def test_the_shielding_arm_points_at_the_enemy(self):
        p = project()
        d, S = staged(p, [{"type": "enter", "who": "dich"}, {"type": "act", "doing": "shield", "who": "tro", "target": "thay"}])
        a, foe = d.on["tro"], d.on["dich"]
        t0, t1, _, goal = a.reach[-1]
        q = (t0 + t1) / 2
        self.assertGreater((goal(q)[0] - a.x(q)) * (foe.x(q) - a.x(q)), 0)

    def test_both_hands_meet_in_a_bow(self):
        d, S = staged(project(), Greeting.MEET + [{"type": "say", "who": "tro", "target": "thay", "text": "Đệ tử bái kiến sư phụ."}])
        a = d.on["tro"]
        t0, t1, hand, _ = a.palms[-1]
        p = a.at((t0 + t1) / 2)
        self.assertEqual(hand, "LR")
        self.assertLess(np.linalg.norm(p[LH] - p[RH]), 26)
        self.assertLess(max(p[LH][1], p[RH][1]), p[NECK][1])  # không che mặt


if __name__ == "__main__":
    unittest.main()
