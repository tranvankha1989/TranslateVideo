"""Vai quần chúng: một nhân vật của phim được nhân ra thành cả toán người, để nhân vật có tên ra đòn thật tay mà cốt truyện không mất ai.

Không có người lạ dựng sẵn: phim chưa tạo vai quần chúng thì không có toán nào cả.
"""
import re

import numpy as np

from . import deadly
from .draw import TALL
from .motion import CHEST, RF, RH, RUN_CYCLE
from .stage import BLADES, NV
from .staging import _way

CROWD = re.compile(r"quần chúng|quân lính|(?<!\w)lính(?!\w)|binh sĩ|quân sĩ|lâu la")
MOST = 6
LAST = ("pierce", "flash", "behead", "pierce", "halve", "flash_halve")


def is_crowd(role: str) -> bool:
    return bool(CROWD.search((role or "").lower()))


def _enlist(D, who, n, side, t, x):
    """Người thứ n của toán, chạy vào từ phía side (1 là bên phải), bắt đầu ở x, ngay ngoài khung hình."""
    look = D.looks[who]
    size = (1., .95, 1.05, .98, 1.03, .93)[n % 6]
    key, weapon = f"{who}#{D.enlisted}", D.weapons.get(who)
    D.enlisted += 1
    c = NV(key, x, -side, {**look, "scale": look.get("scale", 1.) * size}, D._weapon_key(weapon))
    c.vis = [(0, 0), (t, 1)]
    c.awake, c.hold, c.lane = [(0, None)], [(0, D._own_hold(who))], [(-99, n % 2)]
    D.weapons[key], D.on[key], D.state[key] = weapon, c, "stand"
    if who in D.foes:
        D.foes.add(key)
    D.S.add(c)
    D._idle(key, t, 1)
    return c


def _past(D, a, v, t, t1, d, k):
    """Lướt qua người vừa trúng đòn mà tiến lên, để xác không chồng một chỗ."""
    x = float(np.clip(v.x(t) + d * 130 * k, *D.limit))
    a.move(t, t1, x, "out")
    D.S.gh.append((a, t, t1, (190, 214, 240)))


def _cut(D, t, a, v, kill):
    """Một nhát gọn: lướt tới, chém ngang, người kia đổ xuống. Trả về lúc a rảnh tay."""
    S, d, k = D.S, _way(a, v, t), (a.k + v.k) / 2
    tc = t + 8
    a.act(t, ("coil", 3), ("lunge", 5), ("lunge", 5), ("guard", 5), bl=3)
    a.move(t, tc, v.x(tc) - d * 205 * k, "in")
    a.cross.append((t, tc, tc + 2, np.array([v.x(tc) - d * 14 * k, v.at(tc, False)[CHEST, 1]]), -14 if kill % 2 else 10, 118 if kill % 2 else -70, 94 * k))
    S.hit(tc, "slash", a, v, RH, 10, 6)
    S.gh.append((a, t, tc, (190, 214, 240)))
    S.sfx += [(t + 2, "swoosh", .9, 0), (tc, "slash", .9, 0)]
    D._hurt(v.id, 3, tc, d, 12)
    deadly.collapse(D, v, tc + 2, .55)
    _past(D, a, v, tc + 1, tc + 10, d, k)
    return tc + 11


def _run_through(D, t, a, v):
    """Đâm xuyên rồi rút ngay, không dừng lại."""
    S, d, k = D.S, _way(a, v, t), (a.k + v.k) / 2
    tc = t + 8
    out = tc + 7
    a.act(t, ("coil", 3), ("lunge", 5), ("lunge", 9), ("guard", 5), bl=3)
    a.move(t, tc, v.x(tc) - d * 225 * k, "in")
    v.fore.append((tc - 1, out + 4))
    v.stab = (tc, out, a, D.genre.blood)
    a.cross.append((t, tc, out, np.array([v.x(tc) - d * 4 * k, v.at(tc, False)[CHEST, 1] - 14 * k]), 0, 20, 112 * k))
    S.hit(tc, "slash", a, v, RH, 10, 6)
    S.sfx += [(t + 2, "swoosh", .9, 0), (tc, "slash", 1., 0)]
    D._hurt(v.id, 3, tc, d, 14)
    v.act(tc, ("hit", 3), ("guard", 5), bl=3)
    deadly.collapse(D, v, out + 1, .6)
    _past(D, a, v, out + 3, out + 12, d, k)
    return out + 13


def _kick(D, t, a, v):
    """Đá văng ra xa."""
    S, d, k = D.S, _way(a, v, t), (a.k + v.k) / 2
    tc = t + 9
    a.act(t, ("coil", 3), ("tall", 3), ("kick", 3), ("kick", 5), ("perch", 4), ("guard", 5), bl=3)
    a.move(t, tc, v.x(tc) - d * 150 * k, "in")
    S.hit(tc, "kick", a, v, RF, 10, 6)
    S.sfx.append((t + 3, "swoosh", .9, 0))
    D._knock_down(v, tc, -d, 430)
    D._hurt(v.id, 2, tc, d, 4)
    return tc + 12


def fight(D, a, who, count, kill, style=None):
    """a dẹp cả toán. Người lao tới lần lượt, có người chém trước bị đỡ rồi mới hạ; người cuối cùng nhận đòn dứt điểm, kiểu nào theo style. Trả về lúc xong."""
    S, t0 = D.S, D.t
    armed = D.weapons.get(a.id) in BLADES
    kill = bool(kill) and armed and D.genre.blood
    first = D.on.pop(who, None)  # người của toán vừa lên tiếng cũng xông vào
    side = 1 if who in D.foes or a.x(t0) < 0 else -1
    if first is not None:
        side = 1 if first.x(t0) > a.x(t0) else -1
    alone = all(c is a for c in D.on.values())  # sau lưng không có đồng đội thì mới bị đánh từ hai phía
    a.eye.append((t0, "angry"))
    D._ready(a, t0, t0 + 60 * count + 90)
    D._cam(t0, "cat", lambda q: (a.x(q) + a.f(q) * 110, 165, (1.5 if style else 1.05) if TALL else 1.15))
    crew, t = [], t0 + 2
    for n in range(count):
        last = n == count - 1
        way = -side if alone and n % 3 == 2 else side
        if abs(a.x(t) + way * 420) > abs(D.limit[1]) and alone:  # sát mép sân thì người kế tiếp tới từ phía kia
            way = -way
        if n == 0 and first is not None:
            v, v.id = first, f"{who}#{D.enlisted}"
            D.enlisted += 1
            D.weapons[v.id], D.on[v.id], D.state[v.id] = D.weapons.get(who), v, D.state.pop(who, "stand")
            D.foes |= {v.id} if who in D.foes else set()
        else:
            v = _enlist(D, who, n, way, t - 6, a.x(t) + way * (480 if style and TALL else 860))
        crew.append(v)
        D._ready(v, t - 6, t + 90)
        gap = float(np.clip(a.x(t) + way * 290 * a.k, *D.limit))
        run = max(8., abs(v.x(t - 6) - gap) / 27)
        v.play(t - 6, *RUN_CYCLE, 1.4, "loop", 4)
        v.move(t - 6, t - 6 + run, gap, "g")
        v.passing.append((t - 7, t - 6 + run))
        D._steps(t - 6, t - 6 + run, 7)
        if abs(gap - a.x(t)) < 250 * a.k:  # sát mép sân: nhích vào trong cho đủ chỗ ra đòn
            a.move(t, t - 6 + run, gap - way * 290 * a.k, "s")
        D._face(a, v, t)
        t += run - 6
        if n % 3 == 1 and not last:  # chém trước, bị đỡ hoặc né
            v.act(t, ("guard", 2), bl=3)
            D._attack(t + 11, v, a, "block" if armed and D.weapons.get(v.id) in BLADES else "dodge")
            t += 18
        else:
            v.act(t, ("coil", 6), bl=3)
        if last and kill:
            end = deadly.PLAY[LAST[(style or count) % len(LAST)]](D, t, a, v)  # người cuối cùng: mỗi toán một kiểu hạ, theo số người
            D.state[v.id] = "down"
            t = end
        elif not kill:
            t = _knock(D, t, a, v) if n % 2 == 0 and not last else _kick(D, t, a, v)
        else:
            t = _cut(D, t, a, v, n + 1) if n % 3 == 0 else _run_through(D, t, a, v) if n % 3 == 1 else _kick(D, t, a, v)
        D.state[v.id] = "down"
    if not kill:
        D._cam_fight(t - 6, a, crew[-1], False)
        t += 26
    for v in crew:  # nằm lại tới hết cảnh nhưng không còn dự vào chuyện
        D.on.pop(v.id, None)
        D.late.pop(v.id, None)
        D.dead.add(v.id)
    a.eye.append((t, "normal"))
    D._idle(a.id, t, 12)
    return t + 16


def _knock(D, t, a, v):
    """Đánh ngã bằng sống kiếm hoặc bàn tay rồi lướt qua: hạ chứ không giết."""
    S, d, k = D.S, _way(a, v, t), (a.k + v.k) / 2
    tc = t + 8
    a.act(t, ("coil", 3), ("lunge", 5), ("lunge", 5), ("guard", 5), bl=3)
    a.move(t, tc, v.x(tc) - d * 195 * k, "in")
    a.cross.append((t, tc, tc + 2, np.array([v.x(tc) - d * 14 * k, v.at(tc, False)[CHEST, 1]]), 0, 110, 94 * k))
    S.hit(tc, "punch", a, v, RH, 9, 6)
    S.sfx.append((t + 2, "swoosh", .9, 0))
    D._knock_down(v, tc, -d, 90)
    _past(D, a, v, tc + 2, tc + 12, d, k)
    return tc + 13
