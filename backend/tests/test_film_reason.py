import unittest

from app.schemas.film import FilmCharacter, FilmEpisode, FilmProject
from app.services.film import diction, reason, script_form

SCRIPT = """TÊN TẬP: Thử

CẢNH 1: Mở
Nơi chốn: rừng già
Thời gian: ban ngày
A (bình thường): Ta phải đi trước khi trời tối."""
LEDGER = """SỔ LÝ LẼ:
- Ai biết gì nhờ đâu:
CẢNH 1: A nghe được tin
- Kỳ hạn: trước khi trời tối
- A: chưa biết gì
"""


def film():
    return FilmProject(id="phim_1", name="Phim", characters=[FilmCharacter(id="aa", name="A")], episodes=[FilmEpisode(id="t1")])


class Reason(unittest.TestCase):
    def read(self, text):
        p = film()
        return script_form.read(text, p, p.episodes[0])

    def test_every_genre_is_asked_for_the_ledger(self):
        for genre in ("wuxia", "detective", "comedy"):
            p = film()
            p.genre = genre
            text = script_form.build(p, p.episodes[0], "", 5)
            self.assertIn(reason.GUIDE, text)
            self.assertLess(text.index(reason.LEDGER), text.index("TÊN TẬP: tên ngắn"))

    def test_the_ledger_never_becomes_part_of_the_film(self):
        plain = self.read(SCRIPT)
        for head in ("", "**", "## "):
            got = self.read(head + LEDGER + "\n" + SCRIPT)
            self.assertEqual((got["title"], len(got["scenes"]), got["skipped"]), (plain["title"], 1, plain["skipped"]))
            self.assertEqual([b["text"] for b in got["scenes"][0]["beats"]], [b["text"] for b in plain["scenes"][0]["beats"]])

    def test_places_after_the_ledger_are_kept(self):
        got = reason.drop((LEDGER + "BỐI CẢNH:\nNƠI 1: Quán").split("\n"))
        self.assertEqual(got, (["BỐI CẢNH:", "NƠI 1: Quán"], True))

    def test_no_talk_like_a_clinic_in_wuxia(self):
        for bad in ("Cậu còn thấy lạnh chỗ nào không?", "Hết lạnh rồi, tôi đi lại được như thường."):
            self.assertTrue(diction.lapses("wuxia", bad), bad)
            self.assertFalse(diction.lapses("drama", bad), bad)
        for good in ("Suối này lạnh quá.", "Cậu có thấy ấm không?", "Cậu có thấy đau không?", "Hàn khí đã tan, cậu nhớ vận công."):
            self.assertFalse(diction.lapses("wuxia", good), good)

    def test_nothing_is_lost_when_the_end_is_unclear(self):
        rows = ["SỔ LÝ LẼ:", "- gì đó"]
        self.assertEqual(reason.drop(rows), (rows, False))


if __name__ == "__main__":
    unittest.main()
