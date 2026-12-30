"""Các cách diễn một trận theo tình thế (xem situation.py). Mỗi hàm nhận lúc bắt đầu, a là người thắng, trả về (lúc xong, lúc v ngã xuống đất hay 0)."""
import numpy as np

from . import arms, camera, duels, vfx
from .draw import TALL
from .motion import CHEST, HEAD, NECK, RF, RH
from .stage import BLADES

STEADY = ("catch", "wall")  # a đứng yên một chỗ, đối thủ phải tự lao tới


def _blade(D, c):
    return D.weapons.get(c.id) in BLADES


def _way(a, v, t):
    """v đang ở bên nào của a: hai người vừa đổi bên thì hướng mặt chưa kịp theo."""
    return 1 if v.x(t) > a.x(t) else -1


def shock(t, x, y, big=1.):
    """Sức va chạm dồn ra thành một vòng khí, cảnh phía sau cong đi rồi trở lại."""
    def run(f, fx, w, q, i):
        s = q - t
        if 0 <= s < 14:
            f = vfx.ripple(f, w, x, y, 50 + 430 * big * (1 - (1 - s / 14) ** 2), 100 * big, 22 * (1 - s / 14))
        return f
    return run


def meet(D, t, a, v, hold, push=0., shown=True):
    """v lao tới ra đòn, a chỉ đưa một tay (hay một lưỡi kiếm) chặn đứng. push: a bị đẩy lùi bao nhiêu. Trả về lúc buông ra."""
    S, d, k = D.S, _way(a, v, t), (a.k + v.k) / 2
    tc = t + 11
    D._face(v, a, t)
    D._face(a, v, t)
    x0 = a.x(t)
    a.move(tc, tc + hold, x0 - d * push, "out") if push else None
    v.move(t, tc, x0 + d * 208 * k, "in")
    v.move(tc, tc + hold, x0 + d * (208 * k - push), "out") if push else None
    v.act(t, ("guard", 0), ("coil", 4), ("lunge", 7), ("press", hold), bl=4)
    a.act(t + 3, ("guard", 0), ("halt", 7), ("halt", hold), bl=5)
    M = np.array([x0 + d * 100 * k, a.at(tc, False)[NECK, 1] + 6 * k])
    if _blade(D, v):
        v.cross.append((t + 1, tc, tc + hold, M, 52, -30, 92 * k))
    if _blade(D, a):
        a.cross.append((t + 3, tc, tc + hold, M, 70, 20, 92 * k))
    S.gh.append((v, t, tc, (190, 214, 240)))
    S.HIT.append((tc, "miss", v, a, RH))
    S.sfx += [(t + 2, "swoosh", 1., 0), (tc, "clang" if _blade(D, a) and _blade(D, v) else "hit", .95, 0)]
    S.shk.append((tc, 20 if shown else 9))
    if shown:
        S.sfx.append((tc, "boom", .5, 0))
        S.post.append(shock(tc, M[0], M[1], 1.))
        S.dust += [(tc, x0 - d * 40, 16, 190, 40, -d * 120), (tc, v.x(tc), 12, 150, 34, d * 90)]
        S.gusts.append((tc, tc + 30))
    else:
        from .director import _spark
        S.post.append(_spark(tc, M[0], M[1], (170, 230, 255), 26))
    return tc + hold


def answer(D, t, a, v):
    """Một đòn trả lại duy nhất, v văng ngã xuống đất. Trả về lúc v chạm đất."""
    S, d, k = D.S, _way(a, v, t), (a.k + v.k) / 2
    D._face(a, v, t)
    D._face(v, a, t)
    tc, armed = t + 11, _blade(D, a)
    x = v.x(tc)
    a.eye.append((t, "angry"))
    v.eye += [(tc, "closed"), (tc + 40, "normal")]
    a.move(t + 2, tc, x - d * (190 if armed else 150) * k, "in")
    if armed:
        a.act(t, ("coil", 5), ("lunge", 6), ("lunge", 12), ("guard", 10), bl=4)
        a.cross.append((t + 2, tc, tc + 4, np.array([x - d * 20, v.at(tc, False)[CHEST, 1] + 20]), -8, 120, 92 * k))
    else:
        a.act(t, ("coil", 5), ("tall", 3), ("kick", 3), ("kick", 6), ("perch", 6), ("guard", 8), bl=3)
    S.gh.append((a, t + 2, tc, (190, 214, 240)))
    S.hit(tc, "slash" if armed else "kick", a, v, RH if armed else RF, 14, 10)
    D._hurt(v.id, 1, tc, d, 14 if armed else 5)
    down, far = tc + 13, D._held(v, tc, float(np.clip(x + d * 360, *D.limit)))
    v.act(tc, ("hit", 3), ("thrown", 10), ("land", 5), ("back", 6), bl=3)
    v.move(tc, down + 8, far, "out")
    v.yk.append((tc, down, 70))
    D._smash_by(v, tc, down + 8, d, "table")
    S.shk.append((down, 18))
    S.dust.append((down, v.x(down), 16, 200, 44, d * 50))
    S.sfx += [(t + 3, "swoosh", 1., 0), (tc, "slash" if armed else "hit", .9, 0), (down, "fall", 1., 0)]
    S.roll.append((tc - 3, tc + 9, -5 * d))
    D._cam_fight(tc + 2, a, v, False)
    return down


def _fell(D, t, a, v):
    down = answer(D, t, a, v)
    return down, down


def part(D, t, a, v):
    """Dừng đòn ngay trước người kia: lưỡi kiếm kề cổ hoặc bàn tay dừng trước ngực, rồi cả hai thu thế. Trả về lúc xong."""
    S, d, k = D.S, _way(a, v, t), (a.k + v.k) / 2
    D._face(a, v, t)
    D._face(v, a, t)
    tc = t + 9
    tip = arms.ARMS[D.weapons[a.id]].tip if _blade(D, a) else 0  # mũi kiếm dừng ngay trước cổ, cả lưỡi kiếm nằm ngoài thân người kia
    gap = (tip + 142 if tip else 190) * k
    a.move(t, tc, v.x(tc) - d * gap, "in")
    a.act(t, ("coil", 3), ("lunge", 6), ("lunge", 22), ("guard", 9), bl=4)
    v.act(t + 3, ("guard", 0), ("stand", 6), ("stand", 21), ("stand", 10), bl=5)
    v.eye += [(tc, "wide"), (tc + 26, "normal")]
    a.eye.append((tc + 20, "normal"))
    if _blade(D, a):
        neck = v.at(tc + 4, False)[NECK]
        M = np.array([neck[0] - d * 34 * v.k, neck[1] - 13 * v.k])
        a.cross.append((t, tc, tc + 20, M, 0, 96, tip * a.k))
        a.fore.append((tc - 4, tc + 26))
    S.gh.append((a, t, tc, (190, 214, 240)))
    S.sfx += [(t + 3, "swoosh", 1., 0), (tc, "cloth", .7, 0), (tc + 24, "cloth", .5, 0)]
    S.dust.append((tc, a.x(tc), 8, 90, 26, d * 40))
    S.drops.append((tc, tc + 22, .6))
    D._cam(tc - 2, "cat", lambda q: ((a.x(q) + v.x(q)) / 2 + d * 40, 200, (1.75 if TALL else 2.05) + .006 * (q - tc)))
    D._cam_fight(tc + 24, a, v, True)
    a.move(tc + 24, tc + 36, a.x(tc) - d * 90, "s")
    return tc + 40


def trade(D, t, a, v, n, foes_only=False):
    """Vài hiệp qua lại. foes_only: chỉ v ra đòn, a đỡ hoặc né."""
    both = _blade(D, a) and _blade(D, v)
    for i in range(n):
        x, y = (v, a) if foes_only or i % 2 == 0 else (a, v)
        D._attack(t, x, y, "block" if both or i % 2 else "dodge")
        t += 17
    return t


def touch(D, t, a, v, long, again):
    both = _blade(D, a) and _blade(D, v)
    t = D._bout(t, a, v, 9 if long else 4, first=v) + 2 if both else trade(D, t + 12, a, v, 5 if long else 3)
    return part(D, t, a, v), 0


def match(D, t, a, v, long, again):
    t = duels.passes(D, t, a, v, 2)
    return (touch(D, t, a, v, False, again) if long else (part(D, t, a, v), 0))


def catch(D, t, a, v, long, again):
    """Chặn đứng đòn mạnh nhất của đối thủ rồi trả đúng một đòn."""
    if long:
        t = meet(D, t, a, v, 5, shown=False) + 2
        v.move(t, t + 9, v.x(t) + _way(a, v, t) * 210, "out")
        v.act(t, ("press", 0), ("sag", 5), ("guard", 7), bl=4)
        t += 13
    a.eye.append((t, "normal"))
    v.eye.append((t + 12, "wide"))
    end = meet(D, t, a, v, 20)
    D._cam(t + 12, "cat", lambda q, z=t + 12: (a.x(q) + a.f(q) * 60, a.at(q, False)[HEAD][1] - 30, (1.7 if TALL else 2.) + .012 * (q - z)))
    D.S.drops.append((t + 14, end + 12, .8))
    D._cam_fight(end - 1, a, v, True)
    a.eye.append((end, "angry"))
    return _fell(D, end, a, v)


def sidestep(D, t, a, v, long, again):
    """Né hết, chẳng buồn đỡ, rồi trả đúng một đòn."""
    a.eye.append((t, "normal"))
    t += 12
    for _ in range(4 if long else 2):
        D._attack(t, v, a, "dodge")
        t += 18
    a.eye.append((t, "angry"))
    return _fell(D, t, a, v)


def _down(D, t, a, v):
    """a trúng đòn, khuỵu một gối; im lặng một nhịp; ngẩng lên rồi đứng dậy. Trả về lúc đứng vững."""
    S = D.S
    D._attack(t, v, a, "hit")
    a.act(t + 5, ("sag", 0), ("kneel", 6), ("kneel", 24), ("push", 7), ("rise", 6), ("guard", 7), bl=5)
    a.eye += [(t + 6, "closed"), (t + 20, "angry")]
    v.move(t + 10, t + 24, v.x(t + 10) + _way(a, v, t) * 90, "s")
    S.dust.append((t + 10, a.x(t + 10), 8, 90, 26, 0))
    S.sfx += [(t + 10, "fall", .5, 0), (t + 16, "heart", .8, 0), (t + 30, "cloth", .6, 0)]
    S.drops.append((t + 8, t + 55, 1.))
    D._cam(t + 12, "cat", camera.face(a, t + 14, camera.CHEST_UP, .004))
    D._cam_fight(t + 45, a, v, True)
    return t + 55


def _last(D, t, a, v, long, again):
    """Đòn xoay chuyển: nơi thoáng thì vút lên giáng xuống, trong nhà hay chỗ thấp thì ghì nhau rồi hất văng."""
    if D.lofty:
        t = duels.leap(D, t, a, v, 250)
        fell = duels.verdict(D, t, a, v, 250, again)
        return fell, fell
    if _blade(D, a) and _blade(D, v):
        t = D._clash(t + 6, a, v, True) + 2
    return _fell(D, t, a, v)


def fallen(D, t, a, v, long, again):
    t = trade(D, t + 12, a, v, 4 if long else 1, True)
    return _last(D, _down(D, t, a, v), a, v, long, again)


def pushed(D, t, a, v, long, again):
    """Bị ép lùi hết lần này tới lần khác, tới khi không lùi nữa."""
    for i in range(3 if long else 2):
        t = meet(D, t, a, v, 8, push=120, shown=False)
        v.move(t, t + 7, v.x(t) + _way(a, v, t) * 90, "out")
        t += 8
    a.eye.append((t, "angry"))
    end = meet(D, t, a, v, 14)
    D.S.drops.append((t + 12, end + 6, .8))
    return _last(D, end, a, v, long, again)


def wall(D, t, a, v, long, again):
    """Không lùi một bước: đỡ hết từng đòn rồi mới đánh trả."""
    for i in range(3 if long else 2):
        last = i == (2 if long else 1)
        t = meet(D, t, a, v, 12 if last else 5, shown=last)
        if not last:
            v.move(t, t + 8, v.x(t) + _way(a, v, t) * 170, "out")
            v.act(t, ("press", 0), ("sag", 4), ("guard", 6), bl=4)
            t += 11
    return _fell(D, t, a, v)


def storm(D, t, a, v, long, again):
    """Đánh dồn dập, người kia chỉ còn biết đỡ và lùi."""
    d, both = _way(a, v, t), _blade(D, a) and _blade(D, v)
    for i in range(6 if long else 3):
        D._attack(t + 11, a, v, "block" if both or i % 2 else "dodge")
        v.move(t + 11, t + 19, D._held(v, t + 11, float(np.clip(v.x(t + 11) + d * 60, *D.limit))), "out")
        t += 12
    return _fell(D, t, a, v)


def spare(D, t, a, v, long, again):
    """Chỉ đỡ và né, rồi khống chế mà không xuống tay."""
    a.eye.append((t, "normal"))
    return part(D, trade(D, t + 12, a, v, 5 if long else 3, True), a, v), 0


PLAY = {f.__name__: f for f in (touch, match, catch, sidestep, fallen, pushed, wall, storm, spare)}
