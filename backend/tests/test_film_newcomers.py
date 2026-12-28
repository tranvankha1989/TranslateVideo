"""Người mới và thú cưng ra mắt giữa phim: AI được dặn đúng, tập cũ không bị đụng tới."""
import unittest

from app.schemas.film import CharacterDraft, FilmBeat, FilmCharacter, FilmEpisode, FilmLook, FilmPet, FilmProject, FilmScene
from app.services.film import newcomers, profiles, script_form, store, writer


def scene(*beats):
    return FilmScene(beats=[FilmBeat(**b) for b in beats])


def film(pet=None):
    a = FilmCharacter(id="aa", name="Tiểu Lôi", look=FilmLook(pet=pet))
    b = FilmCharacter(id="bb", name="Thủy Quỷ", role="Phản diện")
    one = FilmEpisode(scenes=[scene({"type": "enter", "who": "aa"}, {"type": "say", "who": "aa", "text": "Ta đi tìm sư phụ."})])
    return FilmProject(name="P", characters=[a, b], episodes=[one, FilmEpisode()])


PET = {"name": "Tiểu Bạch", "describe": "cáo trắng", "image": "thu.png"}


class Newcomers(unittest.TestCase):
    def test_the_first_episode_needs_no_introduction_rules(self):
        p = film()
        self.assertEqual(newcomers.guide(p, p.episodes[0]), "")

    def test_only_people_never_seen_are_listed(self):
        p = film(FilmPet(**PET, since=2))
        text = newcomers.guide(p, p.episodes[1])
        self.assertIn("- Thủy Quỷ:", text)
        self.assertNotIn("- Tiểu Lôi:", text)
        self.assertIn("- Tiểu Bạch: thú cưng của Tiểu Lôi", text)
        self.assertIn(text, script_form.build(p, p.episodes[1], "gặp cướp", 3))
        self.assertEqual(newcomers.cards(p, p.episodes[1]), [{"name": "Thủy Quỷ", "owner": None}, {"name": "Tiểu Bạch", "owner": "Tiểu Lôi"}])

    def test_a_finished_episode_does_not_change_when_a_pet_joins_later(self):
        plain, late, early = film(), film(FilmPet(**PET, since=2)), film(FilmPet(**PET, since=1))
        s = plain.episodes[0].scenes[0]
        for p in (late, early):
            p.episodes[0] = plain.episodes[0]
        keys = [(store.panels_hash(p, s, {}), store.video_hash(p, p.episodes[0], s, {})) for p in (plain, late, early)]
        self.assertEqual(keys[0], keys[1])
        self.assertNotEqual(keys[0], keys[2])
        self.assertIsNone(store.people_at(late, 1)[0].look.pet)
        self.assertIsNotNone(store.people_at(late, 2)[0].look.pet)
        self.assertIsNotNone(late.characters[0].look.pet)

    def test_earlier_episodes_do_not_mention_the_later_pet(self):
        p = film(FilmPet(**PET, since=2))
        self.assertNotIn("Tiểu Bạch", script_form.build(p, p.episodes[0], "", 3).split("TRẢ LỜI ĐÚNG MẪU")[0])
        self.assertNotIn("Tiểu Bạch", writer._story(p, p.episodes[0]))
        self.assertIn("Tiểu Bạch", writer._story(p, p.episodes[1]))

    def test_an_imported_pet_starts_at_the_next_episode(self):
        p = film()
        profiles.merge(p.characters[0], CharacterDraft(name="Tiểu Lôi", pet=FilmPet(name="Hắc Vũ")), store.next_number(p))
        self.assertEqual(p.characters[0].look.pet.since, 2)
        p.episodes[1].scenes = [scene({"type": "wait"})]
        profiles.merge(p.characters[0], CharacterDraft(name="Tiểu Lôi", pet=FilmPet(name="Hắc Vũ", describe="quạ")), store.next_number(p))
        self.assertEqual(p.characters[0].look.pet.since, 2)

    def test_the_reviewer_catches_a_bad_debut(self):
        p = film(FilmPet(**PET, since=2))
        e = p.episodes[1]
        e.idea = "Gặp cướp sông. " + newcomers.wish("Thủy Quỷ")
        e.scenes = [scene({"type": "enter", "who": "aa"}, {"type": "say", "who": "aa", "text": "Trời tối rồi."})]
        self.assertEqual([n.severity for n in newcomers.notes(p, e)], ["high", "low"])
        e.scenes = [scene({"type": "enter", "who": "bb"}, {"type": "say", "who": "aa", "text": "Tiểu Bạch, lại đây!"})]
        self.assertEqual(len(newcomers.notes(p, e)), 1)
        e.scenes[0].beats.append(FilmBeat(type="say", who="bb", text="Ta là Thủy Quỷ, chủ bến sông này."))
        self.assertEqual(newcomers.notes(p, e), [])


if __name__ == "__main__":
    unittest.main()
