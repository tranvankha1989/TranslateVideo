import unittest
from pathlib import Path

from app.schemas.film import FilmBeat, FilmCharacter, FilmProject, FilmScene, Picture
from app.services.film import pictures, store
from app.services.film.engine import flashback
from app.services.film.engine.director import FOE

CHARS = {k: {"id": k, "look": {"mode": "design", "color": "#334455"}} for k in ("aa", "bb")}
STATE = {"aa": "sword", "bb": "sword", "bb" + FOE: 1}


def cast(sign, who, target, told=(), state=STATE):
    made = flashback.make(sign, who, target, "river", "k", CHARS, state, Path("."), None, "wuxia", 90, told)
    return None if made is None else {c.id for c in made[0].nv}


class NoStrangers(unittest.TestCase):
    def test_only_people_of_the_film_act(self):
        self.assertEqual(cast("spell", "aa", None, ["bb"]), {"aa", "bb"})
        self.assertEqual(cast("spell", "aa", None), {"aa"})
        self.assertEqual(cast("duel", None, "bb"), {"bb"})
        self.assertEqual(cast("faceoff", "aa", "nguoi_la"), {"aa"})
        for sign in flashback.ACTS:
            self.assertIsNone(cast(sign, None, None))
            self.assertLessEqual(cast(sign, "aa", None), set(CHARS))

    def test_the_missing_side_is_the_last_foe_mentioned(self):
        p = FilmProject(id="phim_1", name="P", characters=[FilmCharacter(id="aa", name="An"), FilmCharacter(id="bb", name="Bá", role="phản diện"), FilmCharacter(id="cc", name="Cơ", role="phản diện")])
        tell = lambda text, **k: FilmScene(beats=[FilmBeat(type="narrate", text=text, pics=[Picture(sign="spell", **k)])])
        scenes = [tell("Bá tới.", who="bb", target="aa"), tell("An đánh lui được hắn.", who="aa"), tell("An gặp Cơ.", who="aa")]
        pictures.fill(p, scenes)
        self.assertEqual([s.beats[0].pics[0].target for s in scenes], ["aa", "bb", "cc"])

    def test_only_pictures_that_had_strangers_are_redrawn(self):
        beat = lambda **k: FilmBeat(type="narrate", text="Kể.", pics=[Picture(**k)])
        self.assertTrue(store.strange(beat(sign="spell", who="aa"), {}))
        self.assertTrue(store.strange(beat(sign="heroes"), {}))
        self.assertFalse(store.strange(beat(sign="duel", who="aa", target="bb"), {}))
        self.assertFalse(store.strange(beat(sign="journey", who="aa"), {}))


if __name__ == "__main__":
    unittest.main()
