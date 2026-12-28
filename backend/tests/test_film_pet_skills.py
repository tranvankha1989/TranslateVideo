"""Thú cưng có chiêu riêng: đánh địch, che chắn, chữa thương."""
import tempfile
import unittest
from pathlib import Path

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmForm, FilmLook, FilmPet, FilmProject, FilmScene, PetSkill
from app.services.film import profiles, script_form, store, writer
from app.services.film.engine.director import POSE, WOUND, Director, next_weapons

SKILLS = [PetSkill(id="k1", name="Kim Quang Pháo", does="attack", move="beam"), PetSkill(id="k2", name="Hộ Chủ", does="guard"), PetSkill(id="k3", name="Linh Lộ", does="heal")]


def film():
    a = FilmCharacter(id="aa", name="Tiểu Lôi", look=FilmLook(pet=FilmPet(name="Tiểu Bạch", way="fly", skills=SKILLS)))
    b = FilmCharacter(id="bb", name="Tàn Phong", role="Phản diện", look=FilmLook(forms=[FilmForm(id="h1", element="fire")]))
    return FilmProject(name="P", characters=[a, b], episodes=[FilmEpisode()])


def build(*beats, state=None):
    p = film()
    s = FilmScene(beats=[FilmBeat(**b) for b in beats])
    with tempfile.TemporaryDirectory() as d:
        return Director(s.model_dump(), [c.model_dump() for c in p.characters], {"aa": "sword", "bb": "sword", **(state or {})}, {}, {}, Path(d)).build()


class PetSkills(unittest.TestCase):
    def test_the_pet_strikes_while_its_owner_is_down(self):
        S = build({"type": "enter", "who": "bb"}, {"type": "fall", "who": "aa"}, {"type": "pet", "who": "aa", "target": "bb", "form": "k1", "result": "hit"})
        self.assertEqual([(s["move"], s["blocked"]) for s in S.spells], [("beam", False)])
        a, b = (next(x for x in S.nv if x.id == i) for i in ("aa", "bb"))
        self.assertGreater(b.wound[-1][1], 1)
        c1 = S.spells[0]["c1"]
        self.assertLess(a.at(c1)[3][1], 150)  # chủ vẫn nằm

    def test_every_move_can_come_from_a_pet(self):
        from typing import get_args
        from app.schemas.film import Move
        for move in get_args(Move):
            SKILLS[0].move = move
            S = build({"type": "enter", "who": "bb"}, {"type": "pet", "who": "aa", "target": "bb", "form": "k1", "result": "hit"})
            self.assertEqual(len(S.spells), 1, move)
        SKILLS[0].move = "beam"

    def test_the_shield_keeps_the_owner_unhurt(self):
        S = build({"type": "enter", "who": "bb"}, {"type": "pet", "who": "aa", "target": "bb", "form": "k2", "result": "block"})
        self.assertTrue(S.spells[0]["blocked"])
        self.assertEqual(S.spells[0]["a"].id, "bb")
        self.assertEqual(next(x for x in S.nv if x.id == "aa").wound[-1][1], 0)

    def test_the_next_scene_remembers_what_the_pet_did(self):
        now = {"aa": "sword", "bb": "sword", "aa" + WOUND: 2, "aa" + POSE: "down"}
        hit = next_weapons(now, {"beats": [{"type": "pet", "who": "aa", "target": "bb", "result": "hit"}]})
        self.assertEqual((hit["aa" + POSE], hit["bb" + WOUND]), ("down", 2))
        healed = next_weapons(now, {"beats": [{"type": "pet", "who": "aa", "result": None}]})
        self.assertNotIn("aa" + WOUND, healed)
        self.assertNotIn("aa" + POSE, healed)

    def test_reading_the_script_form(self):
        p = film()
        text = "CẢNH 1: Bến sông\nTàn Phong (tức giận): Chết đi!\n[Thú cưng] Tiểu Lôi → Tàn Phong, chiêu Kim Quang Pháo\n[Thú cưng] Tiểu Bạch → Tàn Phong, chiêu Hộ Chủ\n[Thú cưng] Tiểu Lôi, chiêu Linh Lộ\n"
        beats = [b for s in script_form.read(text, p, p.episodes[0])["scenes"] for b in s["beats"] if b["type"] == "pet"]
        self.assertEqual([(b["who"], b["target"], b["form"], b["result"]) for b in beats], [("aa", "bb", "k1", "hit"), ("aa", "bb", "k2", "block"), ("aa", None, "k3", None)])
        said = script_form.beat_text(FilmBeat(**beats[0]), {"aa": "Tiểu Lôi", "bb": "Tàn Phong"}.get, lambda b: "Kim Quang Pháo")
        self.assertEqual(said, ["[Thú cưng] Tiểu Lôi → Tàn Phong, chiêu Kim Quang Pháo"])
        self.assertIn("Kim Quang Pháo (đánh địch)", script_form.build(p, p.episodes[0], "", 3))

    def test_an_ai_step_is_settled(self):
        s = writer.clean_scene({"beats": [{"type": "pet", "who": "aa", "target": "bb", "form": "k1"}, {"type": "pet", "who": "bb", "target": "aa", "form": "zz"}]}, film())
        self.assertEqual([(b.who, b.target, b.result) for b in s.beats][:1], [("aa", "bb", "hit")])

    def test_only_scenes_using_a_skill_depend_on_it(self):
        p, plain = film(), film()
        plain.characters[0].look.pet.skills = []
        quiet, busy = FilmScene(beats=[FilmBeat(type="wait")]), FilmScene(beats=[FilmBeat(type="pet", who="aa", target="bb", form="k1", result="hit")])
        for x in (p, plain):
            x.episodes[0].scenes = [quiet, busy]
        key = lambda x, s: store.panels_hash(x, s, {"aa": "sword", "bb": "sword"})
        self.assertEqual(key(p, quiet), key(plain, quiet))
        self.assertNotEqual(key(p, busy), key(plain, busy))

    def test_reading_skills_from_a_profile(self):
        d = profiles._clean(profiles.parse("Tên: Tiểu Lôi\nThú cưng: Tiểu Bạch - Bay theo - Hạc nhỏ\nKỹ năng thú cưng:\nQuang - Kim Quang Pháo - Luồng chưởng - Bốc cháy - #ffd633 - Há miệng phun luồng sáng.\n"
                                           "Phong - Vũ Thuẫn - Che chắn - Vòng xoáy - #66ffcc - Xòe cánh thành màn gió.\nThủy - Linh Lộ - Chữa thương - Dòng chảy - #35e0ff - Nhỏ giọt sương.\n")[0][0])
        self.assertEqual([(s.name, s.does, s.element) for s in d.pet.skills], [("Kim Quang Pháo", "attack", "light"), ("Vũ Thuẫn", "guard", "wind"), ("Linh Lộ", "heal", "water")])
        self.assertEqual(d.pet.skills[1].describe, "Xòe cánh thành màn gió")
        self.assertEqual(d.forms, [])


if __name__ == "__main__":
    unittest.main()
