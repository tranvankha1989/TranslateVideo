"""Đòn chí mạng chỉ dành cho người mà truyện định cho chết; chết rồi thì không quay lại. Chạy: python -m unittest tests.test_film_fate"""
import unittest
from pathlib import Path

import numpy as np

from app.schemas.film import FilmEpisode, FilmScene
from app.services.film import fate, logic, script_form, writer
from app.services.film.engine import craft, deadly
from app.services.film.engine.director import DEAD, FOE, WOUND, Director, next_weapons, rested
from app.services.film.engine.motion import HIP, NECK
from app.services.film.engine.stage import frame, loose
from tests.test_film_duels import project, staged

blow = lambda a, b, **k: {"type": "finish", "who": a, "target": b, **k}
say = lambda who, text: {"type": "say", "who": who, "text": text}


def cast(genre="wuxia"):
    p = project(genre)
    p.characters[0].role = "Nhân vật chính"
    for c in p.characters:
        c.weapon = "sword"
    return p


class WhoMayDie(unittest.TestCase):
    def test_the_ai_cannot_kill_the_lead_on_its_own(self):
        p = cast()
        kept = lambda **k: [b.death for b in writer.clean_scene({"beats": [blow("dich", "tro", death="pierce"), blow("tro", "dich", death="behead")]}, p, **k).beats]
        self.assertEqual(kept(), [None, "behead"])
        self.assertEqual(kept(strict=False), ["pierce", "behead"])  # người dùng tự ghi thì nghe theo
        p.episodes.append(FilmEpisode(idea="Cuối tập này Trò hy sinh để cứu làng."))
        self.assertEqual(kept(), ["pierce", "behead"])

    def test_nobody_dies_in_a_tale_for_children(self):
        self.assertIsNone(writer.clean_scene({"beats": [blow("tro", "dich", death="pierce")]}, cast("fairy")).beats[0].death)

    def test_who_is_minor(self):
        p = cast()
        for role, want in (("Phản diện chính", True), ("Nhân vật phụ", True), ("Sư phụ", False), ("Đồng đội", False)):
            p.characters[2].role = role
            self.assertEqual(fate.allowed(p, "dich"), want, role)

    def test_a_plain_finish_or_fight_never_kills(self):
        for beats in ([blow("tro", "dich")], [{"type": "fight", "who": "tro", "target": "dich", "mood": "fury"}]):
            self.assertNotIn("dich" + DEAD, next_weapons({"tro": "sword", "dich": "sword", "dich" + FOE: 1}, {"beats": beats}))

    def test_every_ending_says_when_not_to(self):
        self.assertEqual(set(deadly.PLAY) | {"slain"}, set(craft.ENDINGS))
        self.assertTrue(all(c.why and c.never for c in craft.ENDINGS.values()))
        self.assertFalse(set(craft.ENDINGS) & set(craft.CRAFTS))  # app không tự chọn đòn chí mạng cho trận thường


class Extras(unittest.TestCase):
    """Vai quần chúng: một hình nhân ra cả toán, chết bao nhiêu cũng không mất nhân vật."""

    def film(self, arms="sword", genre="wuxia"):
        p = cast(genre)
        p.characters[0].weapon = arms
        p.characters.append(p.characters[2].model_copy(deep=True, update={"id": "linh", "name": "Lính Đen", "role": "Quần chúng phe phản diện"}))
        return p

    def test_fighting_the_crowd_is_always_a_mob_and_the_named_are_never_copied(self):
        beats = writer.clean_scene({"beats": [{"type": "fight", "who": "tro", "target": "linh", "length": "long"}, blow("tro", "linh", death="behead"), {"type": "mob", "who": "tro", "target": "dich", "shots": 4}, {"type": "mob", "who": "tro", "target": "linh", "shots": "nhiều"}]}, self.film()).beats
        self.assertEqual([(b.type, b.shots) for b in beats][:2], [("mob", 5), ("mob", 1)])
        self.assertEqual((beats[2].type, beats[2].target), ("fight", "dich"))
        self.assertEqual(beats[3].shots, 3)
        self.assertEqual(fate.killed([FilmScene(beats=beats)]), set())

    @staticmethod
    def prompt(p):
        p.episodes = [FilmEpisode()]
        return script_form.build(p, p.episodes[0], "", 5)

    def test_script_form(self):
        p = self.film()
        b = script_form._action(script_form.Reader(p), "mob", "Dẹp toán", "Trò → Lính Đen, 5 người, hạ sát")
        self.assertEqual((b["who"], b["target"], b["shots"], b["death"]), ("tro", "linh", 5, "pierce"))
        s = writer.clean_scene({"beats": [b]}, p)
        self.assertIn("[Dẹp toán] Trò → Lính Đen, 5 người, hạ sát", script_form.scene_text(p, s, 1))
        self.assertIn("[Dẹp toán]", self.prompt(p))
        self.assertNotIn("[Dẹp toán]", self.prompt(cast()))

    def test_the_whole_group_falls_and_nobody_else_is_touched(self):
        for arms in ("sword", "none", "bow"):
            for death in ("pierce", None):
                for n in (1, 2, 6):
                    for ally in (False, True):
                        with self.subTest(arms=arms, death=death, n=n, ally=ally):
                            p = self.film(arms)
                            lead = [{"type": "say", "who": "thay", "text": "Bọn chúng tới rồi."}] * ally + [{"type": "say", "who": "linh", "text": "Bắt lấy hắn!"}] * (n == 2)
                            s = FilmScene(background="bamboo", beats=[*lead, {"type": "mob", "who": "tro", "target": "linh", "shots": n, "death": death}, say("tro", "Còn ai nữa không?")])
                            book = {c.id: c.weapon for c in p.characters} | {"dich" + FOE: 1, "linh" + FOE: 1}
                            d = Director(s.model_dump(), [c.model_dump() for c in p.characters], book, {}, {}, Path("."), genre=p.genre)
                            S = d.build()
                            crew = [c for c in S.nv if "#" in c.id]
                            self.assertEqual(len(crew), n)
                            self.assertTrue(all(c.at(S.end - 3)[HIP, 1] < 75 for c in crew))
                            self.assertEqual(set(d.on), {"tro"} | ({"thay"} if ally else set()))
                            self.assertGreater(d.on["tro"].at(S.end - 3)[HIP, 1], 100)
                            self.assertTrue(d.limit[0] - 1 <= d.on["tro"].x(S.end) <= d.limit[1] + 1)
                            out = next_weapons(book, s.model_dump())
                            self.assertFalse([k for k in out if k.startswith("linh") and k[-1] in (DEAD, WOUND)])


class Afterwards(unittest.TestCase):
    def test_the_dead_stay_dead_in_later_scenes_and_episodes(self):
        book = next_weapons({"tro": "sword", "dich": "sword", "dich" + FOE: 1}, {"beats": [blow("tro", "dich", death="behead")]})
        self.assertEqual(rested(book)["dich" + DEAD], "behead")
        self.assertNotIn("dich" + DEAD, next_weapons(book, {"beats": [{"type": "heal", "who": "dich"}]}))

    def test_the_checker_catches_a_dead_man_talking(self):
        p = cast()
        s = writer.clean_scene({"beats": [blow("tro", "dich", death="pierce"), say("dich", "Ta vẫn còn ở đây với các ngươi.")]}, p)
        self.assertTrue(any("đã chết" in x for x in logic.problems(p, [s], 60)))
        self.assertEqual(fate.killed([s]), {"dich"})


class Acting(unittest.TestCase):
    def test_both_blows_end_with_a_body_that_never_rises(self):
        for death in set(craft.ENDINGS) - {"clone"}:
            for arms in ("sword", "none", "bow"):
                p = cast()
                p.characters[0].weapon = arms
                with self.subTest(death=death, arms=arms):
                    d, S = staged(p, [blow("tro", "dich", death=death), say("tro", "Mọi chuyện đã xong."), {"type": "act", "doing": "look", "who": "tro"}])
                    v = d.on["dich"]
                    self.assertEqual(d.state["dich"], "down")
                    self.assertLess(v.at(S.end - 3)[HIP, 1], 70)
                    self.assertGreater(d.on["tro"].at(S.end - 3)[HIP, 1], 100)
                    cut = death in deadly.HEADLESS and arms == "sword"
                    self.assertEqual(v.halve is not None, death in deadly.TORN and arms == "sword")
                    self.assertEqual(v.hole is not None, death == "pierce" and arms != "sword")  # lỗ thủng to chỉ dành cho bàn tay
                    self.assertEqual(v.stab is not None, death == "pierce" and arms == "sword")
                    self.assertEqual(v.sever is not None, cut)
                    if cut:
                        self.assertTrue(all(np.isfinite(loose(v, q)).all() for q in np.arange(v.sever[0], S.end, 3)))

    def test_the_body_lies_there_when_the_next_scene_opens(self):
        import app.services.film.engine.director as m
        p = cast()
        s = FilmScene(background="bamboo", beats=[{"type": "act", "doing": "tend", "who": "tro", "target": "dich"}, say("tro", "Yên nghỉ nhé.")])
        d = m.Director(s.model_dump(), [c.model_dump() for c in p.characters], {"tro": "sword", "dich": "sword", "thay": "none", "dich" + FOE: 1, "dich" + DEAD: "behead"}, {}, {}, __import__("pathlib").Path("."), genre=p.genre)
        S = d.build()
        self.assertEqual(d.state["dich"], "down")
        self.assertLess(d.on["dich"].at(S.end - 3)[HIP, 1], 70)


    def test_the_flash_ends_behind_the_loser_with_the_sword_put_away_before_anything_falls(self):
        d, S = staged(cast(), [blow("tro", "dich", death="flash"), {"type": "wait", "seconds": 1}])
        a, v = d.on["tro"], d.on["dich"]
        go = a.iai[0][1] + 1
        self.assertLess((a.x(go - 2) - v.x(go - 2)) * (a.x(go + 12) - v.x(go + 12)), 0)  # đã lướt sang phía bên kia
        self.assertFalse(a.out(v.sever[0]))  # kiếm đã nằm trong vỏ
        self.assertGreater(v.at(v.sever[0] - 1)[HIP, 1], 100)  # đối thủ vẫn còn đứng
        self.assertGreater(v.sever[0] - go, 30)

    def test_only_a_shadow_is_lost(self):
        for genre in ("wuxia", "fairy"):
            p = cast(genre)
            beats = [blow("tro", "dich", death="clone"), say("tro", "Chỉ là một phân thân!"), {"type": "enter", "who": "dich", "side": "right"}, say("dich", "Ngươi tìm ta sao?")]
            self.assertEqual(writer.clean_scene({"beats": beats}, p).beats[0].death, "clone")
            self.assertEqual(writer.clean_scene({"beats": [blow("dich", "tro", death="clone")]}, p).beats[0].death, "clone")  # nhân vật chính cũng được
            d, S = staged(p, beats)
            self.assertEqual(d.state["dich"], "stand")
            self.assertEqual(len([c for c in S.nv if c.id == "dich"]), 2)
            self.assertFalse(S.blood and genre == "fairy")
            book = {"tro": "sword", "dich": "sword", "dich" + FOE: 1}
            self.assertFalse([k for k in next_weapons(book, {"beats": beats[:2]}) if k in ("dich" + DEAD, "dich" + WOUND)])
            s = writer.clean_scene({"beats": beats}, p)
            self.assertEqual(fate.killed([s]), set())
            self.assertFalse(any("Địch" in x and ("đã chết" in x or "ngã gục" in x or "Rời đi" in x) for x in logic.problems(p, [s], 60)))
            self.assertTrue(any("Rời đi" in x for x in logic.problems(p, [writer.clean_scene({"beats": [beats[0], beats[3]]}, p)], 60)))

    def test_every_broken_body_can_be_drawn(self):
        for death in deadly.PLAY:
            d, S = staged(cast(), [blow("tro", "dich", death=death), {"type": "wait", "seconds": .5}])
            v = next(c for c in S.nv if c.id == "dich")
            S.nen = None
            t = next(x[0] for x in (v.sever, v.halve, v.fade, v.hole, v.stab) if x)
            for q in (t + 1, t + 12, t + 30):
                self.assertEqual(frame(S, S.real(min(q, S.end - 2))).ndim, 3)

    def test_a_blade_held_at_the_throat_stays_outside_the_body(self):
        d, S = staged(cast(), [{"type": "fight", "who": "tro", "target": "thay", "mood": "test"}])
        a, v = d.on["tro"], d.on["thay"]
        t0, t1 = a.fore[-1]
        for q in (t0 + 8, t1 - 8):
            tip, neck = a.sword(q)[1], v.at(q)[NECK]
            self.assertGreater(abs(tip[0] - neck[0]), 14)
            self.assertLess((tip[0] - neck[0]) * (a.sword(q)[0][0] - tip[0]) * -1, 0)


class Script(unittest.TestCase):
    def test_written_and_read_back(self):
        p = cast()
        r = script_form.Reader(p)
        for k, name in fate.NAMES.items():
            self.assertEqual(script_form._action(r, "finish", "Đòn quyết định", f"Trò → Địch, {name}")["death"], k)
        self.assertIsNone(script_form._action(r, "finish", "Đòn quyết định", "Trò → Địch")["death"])

    def test_the_rule_is_in_both_prompts(self):
        self.assertIn(fate.rules(), writer.RULES)

    def test_ending_note_and_blow_agree(self):
        text = "TÊN TẬP: Thử\n\nCẢNH 1: Rừng trúc\nNơi chốn: Rừng trúc\nTrò: Món nợ này hôm nay phải trả.\n[Đòn quyết định] Trò → Địch{}\nTrò: Vậy là xong rồi.\n\nTÌNH TRẠNG:\nTrò: còn sống, khoẻ\nĐịch: {}\n"
        for extra, state, want in (("", "đã chết", "pierce"), (", chém đứt đầu", "còn sống", "behead"), ("", "còn sống", None)):
            with self.subTest(extra=extra, state=state):
                out = script_form.read(text.format(extra, state), cast(), FilmEpisode())
                b = next(b for s in out["scenes"] for b in s["beats"] if b["type"] == "finish")
                self.assertEqual(b["death"], want)
                now = {c["id"]: c["condition"] for c in out["memory"]["characters"]}
                self.assertEqual(now["dich"], "dead" if want else "alive")


if __name__ == "__main__":
    unittest.main()
