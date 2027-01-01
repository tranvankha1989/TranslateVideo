"""Cảnh trong nhà là một căn phòng thật: người đứng, đi, đánh nhau trên sàn trống, không xuyên vách; máy quay không rung, không bỗng dưng lùi xa.

python -m tests.test_film_room
"""
from unittest import mock

import numpy as np

from app.services.film.engine import backgrounds, deep
from app.services.film.engine.draw import OX, TALL, W, Ht
from app.services.film.engine.stage import beside, frame, last, view
from tests.test_film_acted import staged
from tests.test_film_frames import beat

HZ, FOOT, WALK = .5, .74, (.2, .82)


def room():
    n = 300 if TALL else 520
    y, x = np.mgrid[0:300, 0:n].astype(np.float32) / 300
    eye, mid = deep.SCALE * deep.ROW * (FOOT - HZ), n / 600
    q = np.clip(np.maximum.reduce([(y - HZ) / (FOOT - HZ), np.abs(x - mid) * 2.4 / mid - .7]), .3, 3.)
    pic = np.zeros((1024, round(1024 * n / 300), 3), np.uint8)
    pic[::16], pic[:, ::16] = 90, 140
    return {"deep": deep.Deep([(pic, None, q)], HZ, eye, .5, "room", WALK), "fg": None}


def indoors(beats, change=None):
    with mock.patch.object(backgrounds, "load_background", lambda *a, **k: room()):
        return staged(beats, change)


def check(S):
    lo, hi = S.art["deep"].walk
    for c in S.nv:
        for i in range(0, S.N, 4):
            q = S.CLK[i]
            if last(c.vis, q):
                assert lo <= c.x(q) <= hi, f"{c.id} đứng ngoài sàn trống ở {c.x(q):.0f}"
    assert S.CAM[:, 2].min() >= S.art["deep"].near - .01, "máy lùi quá mép tranh"


def test_everybody_stays_on_the_free_floor():
    for how in (None, "leap", "sword", "sky", "blink"):
        _, S, _ = indoors([
            beat(1, "say", who="nv0", target="nv2", text="Ai đó?"), beat(2, "leave", who="nv1", side="left", how=how), beat(3, "act", who="nv0", doing="walk"),
            beat(4, "enter", who="nv1", side="left", how=how), beat(5, "say", who="nv1", target="nv0", text="Tôi đã quay lại.")])
        check(S)


def test_fights_stay_inside():
    _, S, _ = indoors([beat(1, "fight", who="nv0", target="nv2"), beat(2, "special", who="nv0", target="nv2"), beat(3, "say", who="nv0", target="nv1", text="Xong rồi.")])
    check(S)


def test_leaving_goes_past_the_edge_of_the_picture():
    """Bước ra là khuất ở mép khung, đi về phía người xem nên to dần, không tan biến ngay trước vách."""
    _, S, _ = indoors([beat(1, "say", who="nv0", target="nv2", text="Đi đi."), beat(2, "leave", who="nv2", side="right"), beat(3, "say", who="nv0", target="nv1", text="Hắn đi rồi.")])
    c = next(c for c in S.nv if c.id == "nv2")
    end = c.vis[-1][0]
    i = S.real(end) - 2
    q = S.CLK[i]
    u = beside(c=c, v=view(S, i), q=q)
    x = u.p(c.x(q), 0)[0]
    assert abs(x - OX) > W / 2 + 20 and u.z > view(S, i).z * 1.1, (x, u.z)
    sizes = [c.nearness(t) for t in np.linspace(c.near[-1][0], end, 8)]
    assert sizes == sorted(sizes) and sizes[0] == 1
    assert frame(S, i).shape == (Ht, W, 3)


def test_the_camera_is_steady():
    _, S, _ = staged([beat(1, "say", who="nv0", target="nv2", text="Đứng lại.", emotion="angry"), beat(2, "fight", who="nv0", target="nv2"), beat(3, "enter", who="nv1", side="left"), beat(4, "say", who="nv1", target="nv0", text="Cẩn thận!", emotion="scared")])
    assert all(S.shake(i) == (0., 0.) for i in range(S.N))
    assert S.CAM[:, 2].min() >= (1. if TALL else .7), "người bé tí"
    cuts = {S.real(c[0]) for c in S.cams if c[1] == "cat"}
    speed = np.diff(np.log(S.CAM[:, 2]))
    assert all(abs(v) < .06 for i, v in enumerate(speed) if not any(abs(i - k) < 3 for k in cuts)), "máy lùi giật"


def test_free_floor():
    """Bàn ghế ở sát mép sàn thì chỗ đứng lùi vào trong."""
    D = np.repeat(np.linspace(0, 1, 400, dtype=np.float32)[:, None], 400, 1)
    D[260:340, 330:] += .4
    a, b = deep.walkable(D, .71, 400)
    assert a < 20 and 310 < b <= 332, (a, b)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("OK", name, flush=True)
