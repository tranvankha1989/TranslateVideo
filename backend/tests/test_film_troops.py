"""Đánh nhau có quân hai phe, tâm trạng diễn bằng người, người bí ẩn phải nói rõ là ai, tiếng sấm nghe được trên loa nhỏ.

python -m tests.test_film_troops
"""
import numpy as np

from app.schemas.film import FilmBeat, FilmScene
from app.services.film import fate, pace, script_form, unseen
from app.services.film.engine import thunder
from app.services.film.engine.stage import frame
from tests.test_film_acted import staged
from tests.test_film_frames import beat, film


def crowd(p):
    p.characters[2].role = "Quần chúng phe phản diện"


def both(p):
    crowd(p)
    p.characters[0].role = "Quần chúng phe chính"


def test_mob():
    """Cả toán ngã, người thắng còn đứng, hình đoạn đánh đúng là kiểu mới; đông ít, giết hay không đều được."""
    for change, n, more, kind in ((crowd, 1, {}, "mob"), (crowd, 6, {}, "mob"), (crowd, 4, {"death": "pierce"}, "mob"), (both, 3, {}, "clash")):
        _, S, _ = staged([beat(5, "mob", who="nv0", target="nv2", shots=n, **more), beat(7, "say", who="nv1", target="nv0", text="Còn ai nữa không?")], change)
        a = S.acts[0]
        assert a["spec"]["kind"] == kind and a["spec"]["rounds"] == n - bool(more), (kind, n)
        fallen = [c for c in S.nv if c.id.startswith("nv2#")]
        assert len(fallen) == n and all(c.at(S.end - 3)[0][1] < 90 for c in fallen), "cả toán phải nằm xuống"
        assert len([c for c in S.nv if c.id.startswith("nv0#")]) == (2 if kind == "clash" else 0)
        assert next(c for c in S.nv if c.id == "nv0").at(S.end - 3)[0][1] > 100
        assert a["t1"] <= S.say[-1][0] + 1
        for t in (a["t0"] + 2, a["peak"], a["t1"] - 2):
            assert frame(S, S.real(t)).std() > 5


def test_moves_on_a_troop():
    p = film(painted=False)
    crowd(p)
    b = fate.as_mob(p, {"type": "special", "who": "nv0", "target": "nv2", "form": "f1", "result": "hit"})
    assert (b["type"], b["form"]) == ("mob", "f1")
    assert fate.as_mob(p, {"type": "special", "who": "nv0", "target": "nv2", "result": "block"})["type"] == "special"
    assert "phe địch" in fate.battle(p) and "giáp lá cà" not in fate.battle(p)
    both(p)
    assert "giáp lá cà" in fate.battle(p)
    assert fate.battle(film()) == ""
    s = FilmScene(beats=[beat(1, "mob", who="nv0", target="nv2", shots=4)])
    text = script_form.scene_text(p, s, 1)
    assert "4 người, đánh gục" in text


def test_feelings_are_shown():
    p, S, _ = staged([beat(2, "act", who="nv0", doing="tremble"), beat(3, "say", who="nv0", target="nv1", text="Cửa sau còn mở không?", emotion="scared"), beat(4, "act", who="nv0", target="nv1", doing="hide"), beat(5, "act", who="nv1", doing="clench"), beat(6, "act", who="nv1", doing="droop")])
    a = next(c for c in S.nv if c.id == "nv0")
    assert len(a.hits) > 40, "sợ thì phải run"
    say = lambda t, **k: FilmBeat(type="say", who="nv0", target="nv1", text=t, **k)
    bad = [FilmScene(beats=[say("Tôi sợ quá, chân tôi run hết cả rồi!")])]
    good = [FilmScene(beats=[beat(1, "act", who="nv0", doing="tremble"), say("Cửa sau còn mở không?", emotion="scared"), say("Tôi không sợ hắn, tôi chỉ lo cho cậu.")])]
    assert pace.confessed(bad) and not pace.confessed(good)
    assert pace.confessed([FilmScene(beats=[say("Đi thôi.", emotion="scared")] * 3)])


def test_unknown_names():
    """Tên một người chưa lộ mặt nhắc hoài mà không nói là ai thì phải báo."""
    p = film()
    who = p.characters[2]
    last = p.episodes[-1].model_copy(deep=True, update={"id": "tap_moi", "scenes": []})
    for s in p.episodes[0].scenes:
        s.beats = [beat(1, "say", who="nv0", target="nv1", text=f"Đừng bao giờ gọi tên {who.name}.")]
    p.episodes = [p.episodes[0], last]
    said = lambda *t: [FilmScene(beats=[beat(k, "say", who="nv0", target="nv1", text=x) for k, x in enumerate(t)])]
    assert who.name in unseen.guide(p, last)
    assert unseen.unknown(p, last, said(f"{who.name} đâu rồi?", f"Ta không gọi {who.name}."))
    assert not unseen.unknown(p, last, said(f"{who.name} là vua của biển, ai gọi tên thì sóng nổi lên.", f"Ta không gọi {who.name}."))


def test_thunder():
    """Phần lớn tiếng sấm phải nằm trên 150 Hz, có tiếng nổ đầu to rồi rền dài."""
    x = thunder.clap(0)
    power, hz = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / thunder.SR)
    level = lambda a, b: np.sqrt((x[int(a * thunder.SR):int(b * thunder.SR)] ** 2).mean())
    assert power[hz > 150].sum() / power.sum() > .5 and level(0, 1) > 2 * level(2.2, 3) > 4 * level(5.5, 6.4)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("OK", name, flush=True)
