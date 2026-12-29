"""Bối cảnh riêng của phim: đọc từ kịch bản, soát logic, gắn tranh vào cảnh."""
import unittest

from app.schemas.film import FilmCharacter, FilmEpisode, FilmProject, FilmScene
from app.services.film import places, script_form, store
from app.services.film.engine import deep

SCRIPT = """TÊN TẬP: Đêm ở quán

BỐI CẢNH:
NƠI 1: Quán trọ Gió Lạnh
Giống nơi: đại điện
Không gian: trong nhà
Mặt sàn: đất
Đồ vỡ được: bàn, vò
Tả: Quán gỗ hai tầng, quầy rượu bên trái.
Lệnh vẽ: inside a two-storey wooden inn, wine counter on the left
**NƠI 2: Hồ Gương**
Giống nơi: bờ suối
Không gian: ngoài trời
Mặt sàn: mặt nước
Đồ vỡ được: không
Tả: Mặt hồ phẳng lặng giữa núi.
Lệnh vẽ: a mirror-like mountain lake,
pine shores at both sides

CẢNH 1: Gặp nhau
Nơi chốn: Quán trọ Gió Lạnh
Thời gian: ban đêm
Không khí: tuyết rơi
Ngữ cảnh: An và Bình ngồi trong quán.
An (điềm tĩnh) nói với Bình: Huynh đi suốt đêm tới đây chỉ để hỏi ta một câu thôi sao?
[Đánh] An → Bình
Kể: Chiếc bàn gãy đôi, thùng gỗ vỡ tung ra khắp sàn nhà.

CẢNH 2: Trên hồ
Nơi chốn: Hồ Gương
Thời gian: ban ngày
Ngữ cảnh: An đứng trên mặt hồ.
An (buồn): Ta không muốn đánh với huynh thêm một lần nào nữa đâu.

CẢNH 3: Nơi lạ
Nơi chốn: Thung lũng Bướm
Ngữ cảnh: Bình ngồi một mình.
Bình (buồn): Ta đi lạc mất rồi, chẳng còn biết đường nào để về.
"""


def film() -> FilmProject:
    return FilmProject(name="Thử", characters=[FilmCharacter(id="a", name="An"), FilmCharacter(id="b", name="Bình")], episodes=[FilmEpisode(id="t")])


def read(text=SCRIPT, p=None):
    p = p or film()
    return p, script_form.read(text, p, p.episodes[0])


def test_reads_places_and_uses_them():
    p, d = read()
    inn, lake = d["places"]
    assert (inn["name"], inn["base"], inn["inside"], inn["things"]) == ("Quán trọ Gió Lạnh", "hall", True, ["table", "jar"])
    assert lake["water"] and lake["prompt"].endswith("pine shores at both sides") and lake["base"] == "river"
    assert [s["place"] for s in d["scenes"][:2]] == [inn["id"], lake["id"]] and d["scenes"][0]["background"] == "hall"
    assert not p.places, "đọc thử không được sửa phim"


def test_logic_problems():
    text = "\n".join(read()[1]["problems"])
    assert "Thung lũng Bướm" in text and "chưa được khai" in text
    assert "bỗng thành ban ngày" in text
    assert "thùng gỗ bị vỡ" in text and "bàn bị vỡ" not in text
    assert "trong nhà mà Không khí" in text


def test_told_morning_is_fine():
    text = "\n".join(read(SCRIPT.replace("Thời gian: ban ngày\n", "Thời gian: ban ngày\nChữ hiện: Sáng hôm sau\n"))[1]["problems"])
    assert "bỗng thành" not in text


def saved():
    p, d = read()
    places.merge(p, [places.FilmPlace(**x) for x in d["places"]])
    p.episodes[0].scenes = [FilmScene(**s) for s in d["scenes"]]
    return p


def test_tells_which_places_need_a_picture():
    p, d = read()
    want = [(x["name"], x["scenes"], x["new"]) for x in d["unpainted"]]
    assert want == [("Quán trọ Gió Lạnh", [1], True), ("Hồ Gương", [2], True)], want
    p = saved()
    p.episodes.append(FilmEpisode(id="t2", scenes=[s.model_copy(deep=True) for s in p.episodes[0].scenes[:2]]))
    assert [x["new"] for x in places.unpainted(p, p.episodes[1])] == [False, False]
    inn = p.places[0]
    places.put_image(p, inn.id, "any", deep.file_name(None, True, inn.id + "_1"))
    places.sync(p)
    assert [x["name"] for x in places.unpainted(p, p.episodes[1])] == ["Hồ Gương"]


def test_picture_goes_to_every_scene_there_and_keeps_approval():
    p = saved()
    inn = p.places[0]
    s = p.episodes[0].scenes[0]
    s.approved_hash = store.approval_hash(s)
    name = deep.file_name(None, True, inn.id + "_1")
    places.put_image(p, inn.id, "any", name)
    places.sync(p)
    assert s.background_image == name and s.spot["things"] == ["table", "jar"]
    assert s.approved_hash == store.approval_hash(s)
    s.background = "river"  # người dùng chọn nơi khác
    places.sync(p)
    assert s.place is None and s.background_image is None and s.spot is None


def test_old_film_can_use_pictures_and_own_photo_stays():
    p = film()
    p.episodes[0].scenes = [FilmScene(background="river", hour="night"), FilmScene(background="river", hour="day"), FilmScene(background="river", background_image="nen_1.jpg")]
    before = [store.digest(store.scene_content(s)) for s in p.episodes[0].scenes]
    places.sync(p)
    assert before == [store.digest(store.scene_content(s)) for s in p.episodes[0].scenes]
    night = deep.file_name("night", False, "noi_river_1")
    places.put_image(p, "noi_river", "night", night)
    places.sync(p)
    assert [s.background_image for s in p.episodes[0].scenes] == [night, None, "nen_1.jpg"], "tranh đêm không giả làm ngày"
    day = deep.file_name("day", False, "noi_river_2")
    places.put_image(p, "noi_river", "day", day)
    places.sync(p)
    assert [s.background_image for s in p.episodes[0].scenes] == [night, day, "nen_1.jpg"]
    row = places.table(p)[0]
    assert {x["hour"] for x in row["slots"]} == {"day", "night"} and all(x["prompt"] for x in row["slots"])


def test_form_round_trip():
    p = saved()
    text = script_form.build(p, p.episodes[0], "", 5, True)
    assert "Nơi chốn: Hồ Gương" in text and "- Quán trọ Gió Lạnh: trong nhà" in text and "BỐI CẢNH DO BẠN THIẾT KẾ" in text
    again = script_form.read(script_form.scene_text(p, p.episodes[0].scenes[1], 1), p, p.episodes[0])
    assert again["scenes"][0]["place"] == p.places[1].id


def test_star_in_the_corner_is_found():
    import cv2
    import numpy as np

    img = cv2.GaussianBlur(np.random.default_rng(1).integers(0, 160, (1024, 1024, 3), np.uint8), (0, 0), 3)
    assert deep._star(img) == 0
    y, x = np.abs(np.mgrid[:1024, :1024] - (1024 - 56)) / 24
    img[x ** .6 + y ** .6 < 1] = 200
    assert 78 <= deep._star(img) <= 95


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(f) for k, f in sorted(globals().items()) if k.startswith("test_"))


if __name__ == "__main__":
    unittest.main()
