"""Thú cưng đi theo chủ, và hồ sơ nhân vật bổ sung cho phần truyện mới."""
import os
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from app.schemas.film import CharacterDraft, FilmBeat, FilmCharacter, FilmLook, FilmPet, FilmProject, FilmScene
from app.services.film import profiles, script_form, store
from app.services.film.engine import stage
from app.services.film.engine.director import Director
from app.services.film.engine.motion import NECK


class Pets(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        img = np.zeros((200, 300, 4), np.uint8)
        img[20:, 20:280] = (0, 0, 255, 255)
        (Path(self.dir.name) / "thu.png").write_bytes(cv2.imencode(".png", img)[1].tobytes())

    def tearDown(self):
        self.dir.cleanup()

    def scene(self, way):
        a = FilmCharacter(id="aa", name="A", look=FilmLook(pet=FilmPet(name="Bạch", way=way, image="thu.png")))
        s = FilmScene(beats=[FilmBeat(type="enter", who="aa"), FilmBeat(type="wait", seconds=2)])
        return Director(s.model_dump(), [a.model_dump()], {"aa": "none"}, {}, {}, Path(self.dir.name)).build()

    def test_the_pet_keeps_up_with_its_owner(self):
        for way in ("run", "fly", "shoulder"):
            S = self.scene(way)
            rows = S.nv[0].pet[3]
            self.assertEqual(len(rows), len(S.CLK))
            q = S.CLK[-1]
            self.assertLess(abs(rows[-1][0] - S.nv[0].at(q)[NECK][0]), 220, way)
            self.assertTrue(rows[-1][1] < 25 if way == "run" else rows[-1][1] > 100, way)

    def test_a_missing_picture_is_not_drawn(self):
        a = FilmCharacter(id="aa", name="A", look=FilmLook(pet=FilmPet(name="Bạch", image="mat.png")))
        S = Director(FilmScene(beats=[FilmBeat(type="enter", who="aa")]).model_dump(), [a.model_dump()], {"aa": "none"}, {}, {}, Path(self.dir.name)).build()
        self.assertIsNone(S.nv[0].pet)

    @unittest.skipIf(os.environ.get("FILM_TALL") == "1", "app luôn vẽ hình xem thử ở khổ ngang")
    def test_the_preview_shows_the_pet(self):
        from app.services.film import store as st
        from app.services.film.engine import worker
        st.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        red = []
        for image in ("thu.png", None):
            c = FilmCharacter(id="aa", name="A", look=FilmLook(pet=FilmPet(name="Bạch", image=image)))
            out = Path(self.dir.name) / "xem.jpg"
            worker.render_character({"character": c.model_dump(), "files_dir": self.dir.name, "cache_dir": str(st.CACHE_DIR), "out": str(out)})
            img = cv2.imread(str(out)).astype(int)
            red.append(int(((img[..., 2] > 200) & (img[..., 0] < 60) & (img[..., 1] < 60)).sum()))
        self.assertGreater(red[0], red[1] + 1500)

    def test_finished_scenes_stay_finished(self):
        plain, named = FilmCharacter(id="aa", name="A"), FilmCharacter(id="aa", name="A", look=FilmLook(pet=FilmPet(name="Bạch")))
        rows = [store._cast(FilmProject(name="P", characters=[c]), ["aa"], False) for c in (plain, named)]
        self.assertEqual(rows[0], rows[1])
        self.assertNotIn("pet", rows[0][0]["look"])


class NewPeople(unittest.TestCase):
    def test_a_block_may_only_add_a_pet_to_someone(self):
        people, clear = profiles.parse("Tên: Tiểu Lôi\nThú cưng: Tiểu Bạch - Bay theo - Hạc trắng nhỏ, mỏ đỏ\n")
        self.assertTrue(clear)
        d = profiles._clean(people[0])
        self.assertEqual((d.pet.name, d.pet.way, d.pet.describe), ("Tiểu Bạch", "fly", "Hạc trắng nhỏ, mỏ đỏ"))
        self.assertIsNone(profiles._clean(profiles.parse("Tên: Lão Cửu\nVai trò: Cướp\nThú cưng: Không\n")[0][0]).pet)

    def test_other_ways_of_writing_a_pet(self):
        self.assertEqual(profiles._pet("Hắc Vũ - Quạ đen mắt đỏ - Đậu vai"), {"name": "Hắc Vũ", "way": "shoulder", "describe": "Quạ đen mắt đỏ"})
        self.assertEqual(profiles._pet("Đại Hoàng - Chó vàng to")["way"], "run")

    def test_the_same_pet_keeps_its_picture(self):
        old = FilmCharacter(name="Tiểu Lôi", personality="Lì", look=FilmLook(pet=FilmPet(name="Bạch", image="thu.png")))
        profiles.merge(old, CharacterDraft(name="Tiểu Lôi", pet=FilmPet(name="bạch", way="fly", describe="hạc")))
        self.assertEqual((old.look.pet.image, old.look.pet.way, old.personality), ("thu.png", "fly", "Lì"))
        profiles.merge(old, CharacterDraft(name="Tiểu Lôi", pet=FilmPet(name="Hắc Vũ")))
        self.assertIsNone(old.look.pet.image)

    def test_the_script_writer_knows_the_pet(self):
        p = store.FilmProject(name="P", characters=[FilmCharacter(name="A", look=FilmLook(pet=FilmPet(name="Tiểu Bạch", describe="cáo trắng")))])
        from app.schemas.film import FilmEpisode
        e = FilmEpisode()
        p.episodes = [e]
        self.assertIn("Tiểu Bạch, cáo trắng", script_form._people(p, e))

    def test_a_film_holds_sixty_people_everywhere(self):
        from app.schemas import film as S
        sixty = [{"character_id": f"c{i}", "voice_id": "v", "weapon": "sword", "name": f"N{i}"} for i in range(60)]
        self.assertEqual(len(S.CharacterDraftsRequest(characters=[{"name": p["name"]} for p in sixty]).characters), 60)
        for model, key in ((S.EpisodeMemory, "characters"),):
            self.assertEqual(next(m.max_length for m in model.model_fields[key].metadata if hasattr(m, "max_length")), 60)
        limits = [m.max_length for model in vars(S).values() if isinstance(model, type) and hasattr(model, "model_fields")
                  for key in ("voices", "weapons") if key in model.model_fields and "list" in str(model.model_fields[key].annotation)
                  for m in model.model_fields[key].metadata if hasattr(m, "max_length")]
        self.assertTrue(limits and min(limits) >= 60, limits)


if __name__ == "__main__":
    unittest.main()
