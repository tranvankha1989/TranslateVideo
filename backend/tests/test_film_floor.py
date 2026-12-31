"""Nhân vật phải đứng trên sàn trống trong tranh, không đứng lên bệ, lan can hay hố cầu thang.

python -m tests.test_film_floor
"""
import numpy as np

from app.services.film.engine import deep
from app.services.film.engine.stage import V2


def ground(block=None):
    """Bản đồ xa gần của một mặt sàn phẳng, có thể thêm một vật chắn (trái, phải, chân vật ở hàng nào)."""
    rows = np.clip(np.linspace(0, 1, 1000) - .5, 0, None)[:, None]
    d = np.repeat(rows, 1000, 1).astype(np.float32)
    if block:
        a, b, foot = (int(k * 1000) for k in block)
        d[int(foot * .6):foot, a:b] = d[foot, 0]
    return d


def test_standing():
    assert deep.standing(None) == deep.standing(ground()) == deep.STAND, "sàn trống thì giữ chỗ đứng như cũ"
    row = deep.standing(ground((.2, .45, .79)))
    assert .77 < row < .84, "vướng bệ, lan can thì đứng lùi ra trước nó"
    hole = ground()
    hole[600:800, 180:330] = 0
    assert .79 < deep.standing(hole) < .85, "không đứng trên hố cầu thang"
    assert deep.standing(ground((.0, .1, .95))) == deep.STAND, "vật ở sát mép thì không vướng ai"


def test_feet_on_the_floor():
    """Nền phải dừng ở mép tranh thì chân người vẫn đặt đúng hàng sàn."""
    y, x = np.mgrid[0:300, 0:300].astype(np.float32) / 300
    for foot in (.71, .82):
        hz = .5
        eye = deep.SCALE * deep.ROW * (foot - hz)
        q = np.clip((y - hz) / (foot - hz), .3, 3.5)
        room = deep.Deep([(np.zeros((3072, 3072, 3), np.uint8), None, q)], hz, eye, .5, "room")
        for z in (.7, 1., 1.4, 1.9):
            for cy in (100, 172, 260):
                high = room.level(z, 0., cy)
                zoom, _, yy = room.inside(z, 0., high)
                assert abs(V2(0, high, z).p(0, 0)[1] - (deep.OY + yy * zoom)) < 1.5, (foot, z, cy)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("OK", name)
