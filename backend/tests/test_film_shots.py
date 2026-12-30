"""Khung vẽ: lời tả từng hình cho máy vẽ đi theo kịch bản, không làm cảnh cũ phải dựng lại."""
import unittest

from app.schemas.film import FilmCharacter, FilmEpisode, FilmProject
from app.services.film import script_form, store, writer
from app.services.film.draw import shots

SCRIPT = """TÊN TẬP: Thử

CẢNH 1: Mở
Nơi chốn: rừng già
Khung vẽ: A: lạc chỗ
A (tức giận) nói với B: Trả lại cho ta thanh kiếm của sư phụ.
Khung vẽ: A: facing right, brows down | máy: cận mặt
[Đánh] A → B, trận dài
Khung vẽ: A: crouched low facing right | B: upright facing left
Khung vẽ: A: arm fully extended | B: folded at the waist | va chạm: dust bursts
[Bay lượn] A
Khung vẽ: A: không được gắn vào trận trên
[Bị thương] B
Khung: B: down on one knee"""


def film():
    people = [FilmCharacter(id="aa", name="A", role="main"), FilmCharacter(id="bb", name="B", role="villain")]
    return FilmProject(id="phim_1", name="Phim", characters=people, episodes=[FilmEpisode(id="t1")])


class Shots(unittest.TestCase):
    def setUp(self):
        self.p = film()
        self.out = script_form.read(SCRIPT, self.p, self.p.episodes[0])
        self.scene = script_form.FilmScene(**self.out["scenes"][0])

    def test_frames_stay_with_their_action(self):
        self.assertEqual([(b.type, len(b.frames)) for b in self.scene.beats], [("say", 1), ("fight", 2), ("hurt", 1)])
        self.assertIn("va chạm: dust bursts", self.scene.beats[1].frames[1])
        self.assertEqual(sum("Khung vẽ phải nằm" in x["why"] for x in self.out["skipped"]), 2)

    def test_written_out_and_read_back(self):
        again = script_form.read(script_form.scene_text(self.p, self.scene, 1), self.p, self.p.episodes[0])
        self.assertEqual([b["frames"] for b in again["scenes"][0]["beats"]], [b.frames for b in self.scene.beats])

    def test_too_many_frames_are_reported(self):
        text = SCRIPT + "\nKhung vẽ: B: x" * 9
        out = script_form.read(text, self.p, self.p.episodes[0])
        self.assertEqual(len(out["scenes"][0]["beats"][-1]["frames"]), shots.MOST)
        self.assertTrue(any("tối đa" in x["why"] for x in out["skipped"]))

    def test_frames_do_not_make_a_finished_scene_old(self):
        bare = self.scene.model_copy(deep=True)
        for b in bare.beats:
            b.frames = []
        self.assertEqual(store.approval_hash(bare), store.approval_hash(self.scene))
        self.assertNotIn("frames", store.scene_content(bare)["beats"][0])

    def test_the_writer_inside_the_app_keeps_them(self):
        self.assertIn("folded at the waist", writer._script([self.scene]))
        raw = {"title": "x", "background": "forest", "beats": [{"type": "fight", "who": "aa", "target": "bb", "frames": ["A: x " * 300, 5, ""]}]}
        self.assertEqual([len(x) for x in writer.clean_scene(raw, self.p).beats[0].frames], [shots.LONGEST])

    def test_the_order_asks_for_frames_with_real_names(self):
        order = script_form.build(self.p, self.p.episodes[0], "", 5)
        self.assertIn("Khung vẽ: A: crouched low facing right", order)
        self.assertIn("KHUNG VẼ", writer.FORMAT)


if __name__ == "__main__":
    unittest.main()
