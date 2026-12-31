"""Trận đánh và chiêu thức kiểu mới trong cách dựng thường (không máy vẽ): đúng đoạn, đúng tiếng, đúng kết cục.

python -m tests.test_film_acted
"""
import json

import numpy as np

from app.services.film import arsenal, store
from app.services.film.engine import worker
from app.services.film.engine.mixer import scene_audio
from app.services.film.engine.stage import frame
from app.services.film.manager import FilmManager
from tests.test_film_frames import HOME, beat, film

store.CACHE_DIR = HOME / "dem"


def staged(beats, change=None):
    p = film(painted=False)
    e = p.episodes[0]
    e.scenes[0].beats = [beat(0, "enter", who="nv2", side="right"), *beats]
    if change:
        change(p)
    store.CACHE_DIR.mkdir(exist_ok=True)
    spec = arsenal.resolve(json.loads(json.dumps(FilmManager._spec(None, p, e, e.scenes[0], store.start_weapons(p, e.id)["c1"]), default=str)))
    S, _, marks = worker._load_scene(spec)
    return p, S, marks


def test_window():
    """Đoạn đánh thay đúng hình và tiếng của mình, trước và sau vẫn là sân khấu thường."""
    p, S, marks = staged([beat(1, "say", who="nv0", target="nv2", text="Đứng lại."), beat(5, "fight", who="nv0", target="nv2"), beat(6, "special", who="nv2", target="nv0", result="block"), beat(7, "say", who="nv2", target="nv0", text="Khá lắm.")])
    assert [a["spec"]["kind"] for a in S.acts] == ["fight", "special"] and not S.spells and not S.arenas
    one, two = S.acts
    assert one["t1"] <= two["t0"] and two["t1"] <= S.say[-1][0] + 1, "câu nói sau trận không được đè lên trận"
    assert all(any(a["t0"] <= t < a["t1"] for a in S.acts) for t, *_ in S.HIT) and S.HIT, "không còn tiếng của cách đánh cũ"
    assert any(x[1].startswith("skill:") for x in S.sfx) and not S.stop
    t, name, *_ = next(x for x in S.sfx if x[1].startswith("skill:"))
    go, hit = map(float, name.split(":")[-2:])
    assert abs(t + hit - S.acts[1]["peak"]) < 4 and hit - go > 3 and go > 20, "tiếng chiêu tính bằng khung"
    scene_audio(S, {}, HOME / "a.wav", HOME / "a.npy")
    for a, b in ((one, "b5"), (two, "b6")):
        assert a["t0"] <= marks[b] < a["t1"]
        left, right = (next(c for c in S.nv if c.id == k) for k in (("nv0", "nv2") if a is one else ("nv2", "nv0")))
        assert a["spec"]["left"] == (left.x(a["t0"]) <= right.x(a["t0"])), "ai đứng bên nào thì vẫn bên ấy"
        i = S.real(a["peak"])
        crew, cam = list(S.nv), S.CAM[i].copy()
        f = frame(S, i)
        assert S.nv == crew and (S.CAM[i] == cam).all(), "vẽ xong phải trả sân khấu về như cũ"
        assert np.abs(f.astype(int) - frame(S, S.real(a["t0"]) + 1)).max() > 60
    assert frame(S, S.N - 1).shape == f.shape


def test_ends():
    """Trúng chiêu thì ngã và bị thương như trước; đỡ được thì không."""
    for result, down in (("hit", True), ("block", False)):
        _, S, _ = staged([beat(6, "special", who="nv0", target="nv2", result=result)])
        foe = next(c for c in S.nv if c.id == "nv2")
        assert (foe.wound[-1][1] >= 2) is down, result
    _, S, _ = staged([beat(5, "fight", who="nv0", target="nv2", length="long", mood="comeback")])
    assert S.acts[0]["spec"]["mood"] == "comeback" and 9 * 30 < S.acts[0]["t1"] - S.acts[0]["t0"] < 13 * 30


def test_old_way_when_it_does_not_fit():
    def bow(p):
        p.characters[2].weapon = "long_bow"

    def plain(p):
        p.characters[2].look.mode = "design"

    fight = beat(5, "fight", who="nv0", target="nv2")
    for beats, change in (([fight], bow), ([fight], plain), ([beat(5, "fight", who="nv0", target="nv2", mood="test")], None), ([beat(6, "special", who="nv0", target="nv2", result="hit", shield="nv1")], None)):
        _, S, _ = staged(beats, change)
        assert not S.acts and S.HIT + S.spells


def test_finale():
    """Mỗi tập nhiều nhất một đòn quyết định, và video cũ vẫn còn dùng được."""
    p, S, _ = staged([beat(6, "special", who="nv0", target="nv2", result="hit"), beat(8, "get_up", who="nv2"), beat(7, "special", who="nv0", target="nv2", result="hit")])
    assert [a["spec"]["final"] for a in S.acts] == [False, True] and any(k == "final" for _, k, *_ in S.HIT)
    e = p.episodes[0]
    s, w = e.scenes[0], store.start_weapons(p, e.id)["c1"]
    new, old = store.video_hash(p, e, s, w), store.video_hash(p, e, s, w, "20")
    s.beats[-1].result = "block"
    assert store.finale(e) == "b6" and new != old
    folder = store.scene_dir(p.id, "c1") / f"phim-{store.video_hash(p, e, s, w, '20')}"
    folder.mkdir(parents=True)
    (folder / "scene.mp4").write_bytes(b"x")
    assert store.video_dir(p, e, s, w) == folder


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("OK", name)
