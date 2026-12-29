"""Thương tích: toé máu đúng lúc trúng chiêu, dáng khác dáng quỳ, được chữa là lành, cửa nằm đúng phía sẽ đi qua."""
import unittest
from pathlib import Path

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmLook, FilmProject, FilmScene
from app.services.film import diction, logic, script_form, store
from app.services.film.engine import moves
from app.services.film.engine.director import Director


def play(*beats, weapons=None, **scene):
    s = FilmScene(background=scene.pop("background", "river"), beats=[FilmBeat(**b) for b in beats], **scene)
    d = Director(s.model_dump(), [FilmCharacter(id=c, name=c, look=FilmLook()).model_dump() for c in "abc"], weapons or {}, {}, {}, Path("."), genre="wuxia")
    return d, d.build()


def poses(d, who):
    return [k[0] for g in d.on[who].seg if g[1] == "@" for k in g[2]]


HIT = dict(type="special", who="a", target="b", result="hit")


class FilmInjuryTests(unittest.TestCase):
    def test_blood_bursts_when_the_skill_lands(self):
        d, s = play(HIT, weapons={"b~": 1})
        times = [g[0] for g in s.gush]
        self.assertGreaterEqual(len(times), 2)
        self.assertEqual(times[0], moves.touches("beam", s.spells[0]["c1"])[0])
        self.assertEqual(times[-1], s.spells[0]["c2"])
        self.assertFalse(play(HIT | {"result": "block"}, weapons={"b~": 1})[1].gush)

    def test_the_wounded_slump_and_the_respectful_kneel(self):
        d, _ = play(HIT, dict(type="kneel", who="b"), weapons={"b~": 1})
        self.assertIn("slump", poses(d, "b"))
        self.assertNotIn("kneel", poses(d, "b"))
        d, _ = play(dict(type="kneel", who="a"), dict(type="say", who="a", target="b", text="Xin sư phụ nhận con làm đồ đệ."))
        self.assertNotIn("slump", poses(d, "a"))

    def test_care_heals_ordinary_wounds(self):
        d, _ = play(dict(type="act", who="a", target="b", doing="tend"), weapons={"b!": 2, "b^": "kneel"})
        self.assertEqual(d.on["b"].wound[-1][1], 0)
        self.assertIn("kneel", poses(d, "b"))
        p = FilmProject(name="P", characters=[FilmCharacter(id="a", name="A"), FilmCharacter(id="b", name="B"), FilmCharacter(id="c", name="C", role="phản diện")])
        care = [FilmBeat(type="act", who="a", target="b", doing="tend")]
        hurt = [FilmBeat(type="special", who="c", target="b", result="hit")]
        talk = [FilmBeat(type="say", who="b", target="a", text="Đi thôi.")]
        p.episodes = [FilmEpisode(id="t", scenes=[FilmScene(id=f"c_{k}", background="river", beats=b) for k, b in enumerate((hurt, care, talk))])]
        w = store.start_weapons(p, "t")
        self.assertEqual(w["c_1"].get("b!"), 2)
        self.assertNotIn("b!", w["c_2"])
        self.assertEqual(w["c_2"][store.UNHEALED].get("b!"), 2)  # để vẫn nhận ra video, tranh đã làm từ bản trước
        self.assertNotEqual(store.video_hash(p, p.episodes[0], p.episodes[0].scenes[2], w["c_2"], "13"), store.video_hash(p, p.episodes[0], p.episodes[0].scenes[2], w["c_2"]))
        self.assertFalse([x for x in logic.problems(p, p.episodes[0].scenes, 60) if "không ai chữa" in x])
        self.assertTrue([x for x in logic.problems(p, [p.episodes[0].scenes[0], p.episodes[0].scenes[2]], 60) if "B trúng đòn bị thương" in x])

    def test_the_door_stands_where_the_hero_goes(self):
        smash = dict(type="train", who="a", result="hit", obstacle="door")
        for way, want in (("left", -1), ("right", 1)):
            d, _ = play(smash, dict(type="act", who="a", doing="walk", way=way), background="hall")
            self.assertEqual(d.gate, want)
            self.assertEqual(d.on["a"].f(d.S.N * 0 + 1), want)
            self.assertGreater((d.on["a"].x(1e6) - d.on["a"].x(0)) * want, 0)
        self.assertEqual(play(smash, background="hall", context="Cửa đá bên trái đã khép kín.")[0].gate, -1)
        self.assertEqual(play(smash, background="hall")[0].gate, 0)

    def test_words_that_sound_wrong(self):
        bad = lambda t: bool(diction.lapses("wuxia", t))
        self.assertTrue(bad("Muốn lấy thì phải bước qua ta trước!"))
        self.assertFalse(bad("Muốn lấy thì bước qua xác ta trước đã!"))
        self.assertTrue(bad("Ba kẻ bên suối đều mang thương."))
        self.assertFalse(bad("Huynh ấy đang mang thương tích."))
        p = FilmProject(name="P", characters=[FilmCharacter(id="a", name="A"), FilmCharacter(id="b", name="B")], episodes=[FilmEpisode()])
        self.assertIn("THƯƠNG TÍCH PHẢI CÓ ĐẦU CÓ CUỐI", script_form.build(p, p.episodes[0], "", 5))


if __name__ == "__main__":
    unittest.main()
