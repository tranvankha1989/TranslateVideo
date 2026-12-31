import unittest

from app.schemas.film import CharacterMemory, EpisodeMemory, FilmBeat, FilmCharacter, FilmEpisode, FilmProject, FilmScene
from app.services.film import diction, script_form, store, unseen


def note(status, *threads):
    return EpisodeMemory(characters=[CharacterMemory(id="aa", status=status, condition="alive"), CharacterMemory(id="bb", status="ở nhà", condition="alive")], threads=list(threads))


def film(second):
    talk = lambda: [FilmScene(beats=[FilmBeat(type="say", who="aa", text="Ta đi tiếp.")])]
    return FilmProject(id="phim_1", name="Phim", threads=["ai lấy kiếm"], episodes=[
        FilmEpisode(id="t1", scenes=talk(), start=note("lên đường"), memory=note("ở làng", "ai lấy kiếm")),
        FilmEpisode(id="t2", scenes=talk(), start=second, memory=note("ở biển", "ai lấy kiếm")), FilmEpisode(id="t3")],
        characters=[FilmCharacter(id="aa", name="An", status="ở biển"), FilmCharacter(id="bb", name="Bình", status=second.characters[1].status)])


class Unseen(unittest.TestCase):
    def test_a_film_without_a_hole_says_nothing(self):
        p = film(note("ở làng", "ai lấy kiếm"))
        for e in p.episodes:
            self.assertEqual(unseen.guide(p, e), "", e.id)

    def test_what_no_episode_told_is_named_until_it_changes(self):
        hole = note("mất giọng nói", "ai lấy kiếm", "ai đốt cầu")
        hole.characters[1].status = "bị giam"
        p = film(hole)
        p.threads.append("ai đốt cầu")
        p.episodes[1].memory.threads.append("ai đốt cầu")
        second, third = unseen.guide(p, p.episodes[1]), unseen.guide(p, p.episodes[2])
        for x in ("mất giọng nói", "bị giam", "ai đốt cầu"):
            self.assertIn(x, second)
        self.assertNotIn("mất giọng nói", third)  # An đã đổi khác trong tập 2
        self.assertIn("bị giam", third)
        self.assertIn("ai đốt cầu", third)
        self.assertIn(third.strip(), script_form.build(p, p.episodes[2], "", 5))
        self.assertEqual(unseen.notes(p, p.episodes[2], p.episodes[0].scenes), [])
        spoken = [FilmScene(beats=[FilmBeat(type="say", who="aa", text="Bình đang ở đâu?")])]
        self.assertEqual(len(unseen.notes(p, p.episodes[2], spoken)), 1)

    def test_deleting_the_last_episode_takes_its_story_back(self):
        p = film(note("ở làng", "ai lấy kiếm", "ai đốt cầu"))
        p.episodes.pop()
        p.characters[1].status = "sửa tay"
        store.forget(p, p.episodes[1])
        self.assertEqual([c.status for c in p.characters], ["ở làng", "sửa tay"])
        self.assertEqual(p.threads, ["ai lấy kiếm"])

    def test_a_rewritten_episode_leaves_nothing_of_the_dropped_one(self):
        dirty = note("mất giọng nói", "ai lấy kiếm", "ai đốt cầu")
        dirty.characters[1].status = "bị giam"
        p = film(dirty)
        p.episodes.pop()
        p.episodes[1].memory = EpisodeMemory(characters=[CharacterMemory(id="aa", status="ở biển")])
        store.forget(p, p.episodes[1])
        p.episodes.pop()
        p.episodes.append(FilmEpisode(id="t9"))
        self.assertEqual([c.status for c in p.characters], ["ở làng", "ở nhà"])
        self.assertEqual(unseen.guide(p, p.episodes[1]), "")

    def test_a_status_the_user_just_changed_is_kept(self):
        p = film(note("ở làng", "ai lấy kiếm"))
        p.characters[0].status = "đã thành sư phụ"
        self.assertIn("theo đúng hồ sơ", unseen.guide(p, p.episodes[2]))

    def test_deleting_an_older_episode_changes_nothing(self):
        p = film(note("ở làng", "ai lấy kiếm"))
        store.forget(p, p.episodes[0])
        self.assertEqual(p.characters[0].status, "ở biển")

    def test_everyday_talk_keeps_the_wuxia_voice(self):
        for bad in ("Hèn gì cửa mở.", "Bây giờ cậu tính sao?", "Cậu giỏi lắm.", "Lỗi này là của tôi.", "Tóm lại, ta đi thôi."):
            self.assertTrue(diction.lapses("wuxia", bad), bad)
            self.assertFalse(diction.lapses("drama", bad), bad)
        for good in ("Thảo nào cửa mở.", "Giờ cậu định liệu thế nào?", "Giỏi lắm, tiểu tử!", "Chuyện này do tôi mà ra.", "Ngôi sao kia sáng quá.", *(x for x in diction.STYLES["wuxia"].split('"')[1::2] if x.startswith(("Thảo", "Cậu định", "Chuyện này", "Một mình", "Chớ", "Chút")))):
            self.assertFalse(diction.lapses("wuxia", good), good)


if __name__ == "__main__":
    unittest.main()
