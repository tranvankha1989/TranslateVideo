"""Lời tả nhắc gì thì hình phải có: đống lửa, người ngồi, đồ cầm trên tay; hình chụp không được trắng xoá. Chạy: python -m tests.test_film_sights"""
import unittest

import numpy as np

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmProject, FilmScene
from app.services.film import flow, logic, store
from app.services.film.engine import props, worker

NAMES = {"An": "a", "Bình": "b"}


def test_campfire():
    for text, want in (("An giữ một đống lửa nhỏ", True), ("Bốn người quanh đốm lửa", True), ("Đống lửa đã tắt từ lâu", False), ("Tàn lửa bay ngang", False), ("An nhóm chân hỏa", False)):
        assert props.campfire({"context": text}) == want, text


def test_sitting_is_not_kneeling():
    assert flow.seated("An giữ lửa, Bình ngồi bên cạnh.", NAMES) == ["b"]
    assert flow.seated("Bình quỳ trước mặt An.", NAMES) == []
    assert flow.postures("Bình ngồi bên suối.", NAMES) == {"b": "kneel"}, "sổ cũ giữ nguyên"


def test_held():
    for text, want in (("An đứng cuối hang, Hỏa Ngọc sáng trên tay.", {"a": "stone"}), ("Bình cầm bức thư đứng đối diện An.", {"b": "letter"}), ("An cầm trường kiếm đứng bên trái.", {}),
                       ("Hỏa Ngọc nằm trên bệ đá, An đứng trước bệ.", {}), ("An ôm sườn trái.", {}), ("Bình đứng yên.", {})):
        assert props.held(text, NAMES) == want, (text, props.held(text, NAMES))


def test_tells_what_cannot_be_drawn():
    p = FilmProject(name="Thử", characters=[FilmCharacter(id="a", name="An")], episodes=[FilmEpisode(id="t")])
    say = [FilmBeat(type="say", who="a", text="Ta đi đây.")]
    bad = logic.problems(p, [FilmScene(context="Hỏa Ngọc nằm trên bệ đá, An đứng trước bệ.", beats=say)], 60)
    good = logic.problems(p, [FilmScene(context="An cầm Hỏa Ngọc đứng một mình.", beats=say)], 60)
    assert any("không vẽ riêng" in x for x in bad) and not any("không vẽ riêng" in x for x in good)


def test_swordsman_waits_upright():
    from app.services.film.engine import motion
    for name in ("poise", "poise_blade"):
        hip, lean, _, _, _, left, right = motion.DANG[name]
        assert hip[1] > 158 and abs(lean) < 5 and left[0] - right[0] > 95, name


def test_washed_pictures_are_noticed():
    grey = np.full((320, 200, 3), 226, np.uint8)
    assert worker._clear_enough(grey) < 1 and worker._clear_enough(grey * 0) < 1
    pic = grey.copy()
    pic[150:] = 40
    assert worker._clear_enough(pic) >= 1


def test_only_scenes_with_new_sights_are_redrawn():
    p = FilmProject(name="Thử", characters=[FilmCharacter(id="a", name="An")], episodes=[FilmEpisode(id="t")])
    h = lambda text: store.panels_hash(p, FilmScene(id="c", context=text), {})
    assert h("An đứng một mình.") == h("Gió thổi.") != h("An ngồi bên đống lửa.")


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(f) for k, f in sorted(globals().items()) if k.startswith("test_"))


if __name__ == "__main__":
    unittest.main()
