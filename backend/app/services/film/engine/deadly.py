"""Đòn chí mạng: chỉ dành cho người mà câu chuyện đã định là chết ngay ở đây (bước "finish" có ghi death), xem craft.ENDINGS.

Không bao giờ tự thêm: trận đánh thường thì người thua vẫn sống.
"""
import numpy as np

from .draw import TALL
from .motion import CHEST, NECK, RH
from .stage import BLADES
from .staging import _way

DEAD = "†"  # trong sổ đầu cảnh: người này đã chết, chết kiểu gì


def collapse(D, v, t, slow=1.):
    """Khuỵu gối rồi đổ sấp, không gượng dậy nữa. Trả về lúc nằm yên."""
    S = D.S
    v.act(t, ("sag", 4 * slow), ("kneel", 10 * slow), ("kneel", 8 * slow), ("drop", 11), ("front", 9), bl=5)
    end = t + 22 * slow + 20
    v.prone = True
    v.limp.append((t - 2, end))
    S.sfx += [(t + 14 * slow, "fall", .5, 0), (end - 3, "fall", .8, 0)]
    S.dust += [(t + 14 * slow, v.x(t), 6, 70, 20, 0), (end - 2, v.x(t), 12, 130, 36, 0)]
    return end


def _start(D, a, v, t, gap):
    S, k = D.S, (a.k + v.k) / 2
    d, tc = _way(a, v, t), t + 26
    D._ready(a, t - 6, tc + 60)
    a.act(t, ("coil", 14), ("coil", 3), ("lunge", 7), ("lunge", 26), ("guard", 12), bl=5)
    a.move(tc - 7, tc, v.x(tc) - d * gap * k, "in")
    v.act(t + 4, ("guard", 0), ("guard", 18), bl=6)
    S.gh.append((a, tc - 8, tc + 2, (190, 214, 240)))
    S.sfx += [(t + 2, "drum", .6, 0), (tc - 6, "swoosh", 1., 0), (tc, "slash", 1., 0)]
    S.drops.append((tc - 12, tc, 1.))
    S.shk.append((tc, 20))
    return S, k, d, tc


def pierce(D, t, a, v):
    """Lưỡi kiếm xuyên qua ngực; khựng lại một nhịp; rút ra thì người kia mới đổ xuống."""
    S, k, d, tc = _start(D, a, v, t, 225)
    out = tc + 22
    v.fore.append((tc - 1, out + 5))  # thân người che khúc giữa của lưỡi kiếm, nên trông như đâm xuyên
    a.cross.append((tc - 8, tc, out, np.array([v.x(tc) - d * 4 * k, v.at(tc, False)[CHEST, 1] - 14 * k]), 0, 24, 112 * k))
    v.act(tc, ("hit", 3), ("guard", 6), ("guard", 13), bl=3)
    v.eye += [(tc, "wide"), (out + 10, "closed")]
    D._hurt(v.id, 3, tc, d, 20)
    S.HIT.append((tc, "final", a, v, RH))
    S.stop.append((tc, 2))
    D._cam(tc + 3, "cat", lambda q: ((a.x(q) + v.x(q)) / 2 + d * 30, 170 * v.k, (1.9 if TALL else 2.2) + .004 * (q - tc)))
    a.move(out, out + 12, a.x(tc) - d * 70, "s")
    S.sfx += [(tc + 1, "heart", .8, 0), (out + 1, "cloth", .6, 0)]
    D._hurt(v.id, 3, out + 2, -d, 10)
    end = collapse(D, v, out + 2, 1.2)
    D._cam_fight(out + 16, a, v, True)
    return end


def behead(D, t, a, v):
    """Một nhát lướt qua, lặng đi, rồi mới thấy đã ngã ngũ."""
    S, k, d, tc = _start(D, a, v, t, 235)
    neck = v.at(tc, False)[NECK]
    a.cross.append((tc - 9, tc, tc + 2, np.array([v.x(tc) - d * 6 * k, neck[1] + 6 * k]), 0, 130, 92 * k))
    v.sever = (tc, d)
    v.eye += [(tc, "closed")]
    S.HIT.append((tc, "final", a, v, RH))
    S.stop.append((tc, 2))
    D._hurt(v.id, 3, tc + 7, d, 16)
    D._cam(tc + 3, "cat", lambda q: ((a.x(q) + v.x(q)) / 2 + d * 60, 130, 1.55 if TALL else 1.8))
    S.sfx += [(tc + 30, "fall", .35, 0)]
    a.move(tc + 24, tc + 36, a.x(tc) - d * 60, "s")
    end = collapse(D, v, tc + 9)
    D._cam_fight(tc + 40, a, v, True)
    return end


PLAY = {"pierce": pierce, "behead": behead}


def strike(D, b, a, v, t):
    """Diễn đòn chí mạng nếu kịch bản đã định; không hợp vũ khí hay thể loại thì trả về None để đánh hạ như thường."""
    way = PLAY.get(b.get("death"))
    if way is None or not D.genre.blood or D.weapons.get(a.id) not in BLADES:
        return None
    end = way(D, t, a, v)
    D.state[v.id] = "down"
    a.eye.append((end, "normal"))
    D._idle(a.id, max(end - 10, t + 70), 14)
    return end + 26
