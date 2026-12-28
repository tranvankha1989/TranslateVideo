"""Dáng của một trận tay đôi: mỗi trận đi một đường khác nhau, và trận nào đã bay lên thì kết thúc bằng chiêu quyết định ngay trên không."""
import numpy as np

from . import arenas, elements, moves
from .draw import TALL, bgr
from .motion import HIP, NECK, RF, RH
from .stage import BLADES

# summit: áp sát rồi kéo nhau lên ngọn cây, mỏm đá, mặt nước; meteor: lướt qua nhau rồi một người vút lên giáng chiêu xuống;
# soar: nhún người lên không ngay từ đầu; ground: ép nhau trên đất tới nhát cuối; cross: lướt qua nhau rồi phân thắng bại trên đất
SKYWARD = ("summit", "meteor", "soar", "ground")
EARTHLY = ("ground", "cross")
GRAND = ("sky", "ball", "slash", "rain", "bolt", "beam", "tornado", "wave", "drop", "summon", "clone", "array", "spikes", "bind")  # chiêu nào hợp để giáng từ trên cao xuống hơn thì đứng trước


def shape(count: int, lofty: bool, afar: bool) -> str:
    """count: trận thứ mấy của phim. Hai trận liền nhau không bao giờ giống nhau."""
    if afar:  # có người đánh xa: cách đánh do vũ khí quyết định, xem tactics.py
        return "ground"
    return SKYWARD[count % len(SKYWARD)] if lofty else EARTHLY[count % len(EARTHLY)]


def passes(D, t, a, v, n=2):
    """Lướt qua nhau, binh khí quệt vào nhau đúng lúc giao mặt: một người lao thấp, một người lộn qua trên đầu. n chẵn thì ai về bên nấy. Trả về lúc xong."""
    from .director import _spark
    S, k, wide = D.S, (a.k + v.k) / 2, 270 if TALL else 330
    mid = float(np.clip((a.x(t) + v.x(t)) / 2, D.limit[0] + wide, D.limit[1] - wide))
    side = {a: -a.f(t), v: a.f(t)}
    both = all(D.weapons.get(c.id) in BLADES for c in (a, v))
    for i in range(n):
        low, over = (a, v) if i % 2 else (v, a)
        go = t + (5 if i else 0)  # đang chạy tới thì lao luôn
        tc = go + 6  # đúng lúc giao mặt
        end = tc + 9
        for c in (a, v):
            c.act(t, *([("guard", 0), ("perch", go - t)] if i else []), ("lunge", 5), ("lunge" if c is low else "perch", 8), ("perch", 6), ("guard", 7), bl=4)
            c.move(go, end, mid - side[c] * wide, "s")
            c.face.append((end - 1, side[c]))
            c.face.sort(key=lambda x: x[0])
            c.hot.append((t, end + 40))
            S.gh.append((c, go, end, (190, 214, 240)))
            side[c] = -side[c]
        over.fly += [(go, tc + 2, 0, 150 * k, "out"), (tc + 2, end, 150 * k, 0, "in")]
        over.air.append((go + 2, end - 2))
        M = np.array([mid, low.at(tc, False)[NECK, 1] + 58 * k])
        if both:
            low.cross.append((go + 1, tc, tc + 1, M, 60, 150, 92 * k))
            over.cross.append((go + 1, tc, tc + 1, M, -50, 60, 92 * k))
        S.HIT.append((tc, "miss", a, v, RH))
        S.sfx += [(go, "swoosh", 1., 0), (go + 1, "cloth", .7, 0), (tc, "clang" if both else "punch", .9, 0), (end, "step", .6, 0)]
        S.post.append(_spark(tc, M[0], M[1], (170, 230, 255), 34))
        S.shk.append((tc, 10))
        S.stop.append((tc, 1))
        S.dust += [(go, low.x(go), 10, 110, 30, 0), (end, over.x(end), 10, 110, 30, 0)]
        S.roll.append((go, end, 4 * side[a]))
        t = end + 3
    D._cam_fight(t, a, v, False)
    return t + 6


def power(D, a, again=False):
    """Chiêu kết liễu: hình thái đang mang, chiêu kẻ địch chưa dùng trong cảnh, còn không thì nội lực thuần. again: ngay sau trận kịch bản đã cho tung chiêu rồi, đừng dùng trước mất."""
    from .director import AWAKE, form_of
    blade = D.weapons.get(a.id) in BLADES
    own, used = None, {b.get("form") for b in D.beats if b.get("type") == "special" and b.get("who") == a.id}
    if not again:
        if a.id + AWAKE in D.weapons:
            own = form_of(a.look, D.weapons[a.id + AWAKE])
        elif a.id in D.foes:  # kẻ địch có nhiều chiêu: không lặp lại chiêu kịch bản đã cho dùng trong cảnh, trận sau đổi chiêu khác
            free = sorted((m for k, m in a.look["forms"].items() if k not in used and m["move"] != "bind" and (blade or not m.get("blade"))), key=lambda m: GRAND.index(m["move"]))
            own = free[D.fights % len(free)] if free else None
    if own and (blade or not own.get("blade")):
        return own
    return elements.make("light", bgr(150, 205, 255), move="slash" if blade else "ball") | {"blade": blade}


def leap(D, t, a, v, high):
    """Nhún người vút lên giữa trời, người kia ngước nhìn theo. Trả về lúc lơ lửng."""
    S, d = D.S, a.f(t)
    room = 420 if TALL else 560
    a.act(t, ("guard", 0), ("perch", 7), ("tall", 6), bl=5)
    a.fly.append((t + 6, t + 20, 0, high, "out"))
    a.move(t + 6, t + 20, max(D.limit[0], min(D.limit[1], v.x(t) - d * room)), "out")
    v.act(t + 4, ("guard", 0), ("sag", 8), ("guard", 8), bl=5)
    S.gh.append((a, t + 6, t + 20, (190, 214, 240)))
    S.dust.append((t + 6, a.x(t), 14, 150, 40, 0))
    S.sfx += [(t + 6, "cloth", 1., 0), (t + 7, "swoosh", 1., 0)]
    D._cam(t + 4, .2, D._cam_pair(a, v))
    return t + 20


def verdict(D, t, a, v, high, again=False, ring=None):
    """a đang ở giữa trời, v ở dưới: tung chiêu quyết định từ trên xuống, v văng đi, a đáp xuống nhẹ như không. Trả về lúc v chạm đất.
    ring: đang đánh trên ngọn cây, mặt nước (xem _arena): v rơi khỏi đó, về tới mặt đất."""
    S, d = D.S, a.f(t)
    form = power(D, a, again)
    cols = elements.tones(form["col"])
    c0 = t + 2
    c1, c2 = moves.times(form["move"], c0)
    rise = lambda q: max(0., a.at(q, False)[HIP, 1] - 150)
    lie = c2 + (18 if ring else 0)  # lúc cắt về mặt đất
    fell = lie + (10 if ring else 14)
    a.eye.append((t, "angry"))
    v.eye.append((t, "wide"))
    for c in (a, v):
        c.hot.append((t - 2, fell + 60))
    D._draw_for(a, form, t)
    D._cast_spell(a, v, form, False, cols, c0, c1, c2, False)
    if ring:
        a.fly += [(t, lie, high, high * .94, "s"), (lie, lie + 34, 520, 0, "out")]
        a.air.append((t - 14, lie + 26))
        drop = ring["kind"] in arenas.PERCH
        v.move(c2, lie - 1, v.x(c2) + d * (150 if drop else 900), "s")
        a.move(lie, lie + .01, ring["home"][a], "")
        v.move(lie, lie + .01, ring["home"][v] - d * 40, "")
        v.move(lie + .02, fell + 10, float(np.clip(ring["home"][v] + d * 150, *D.limit)), "out")
        v.fly += [(c2, lie, 0, -900 if drop else 260, "in" if drop else "out"), (lie, fell, 700, 0, "in")]
        v.air.append((lie - 1, fell - 3))
        S.flash.append((lie - 1, 6, (235, 244, 250)))
    else:
        a.fly += [(t, c2 + 12, high, high * .94, "s"), (c2 + 12, c2 + 36, high * .94, 0, "out")]
        a.air.append((t - 14, c2 + 28))
        far = D._held(v, c2, max(D.limit[0], min(D.limit[1], v.x(c2) + d * 210)))
        a.move(c2 + 8, c2 + 36, far - d * (420 if TALL else 520), "s")
        v.move(c2, fell + 8, far, "out")
        v.yk.append((c2, fell, 80))
        D._smash_by(v, c2, fell + 8, d, "table")
    down = (lie + 34) if ring else c2 + 36
    a.act(down - 14, ("tall", 0), ("perch", 12), ("perch", 5), ("guard", 9), bl=5)
    v.act(c2, ("hit", 3), ("thrown", fell - c2 - 3), ("land", 5), ("back", 6), bl=3)
    v.prone = False
    v.eye += [(c2 + 4, "closed"), (fell + 20, "normal")]
    D._hurt(v.id, 1, c2, d, 18)
    light = cols[2][::-1]
    S.flash.append((c2 - 2, 8, light))
    S.HIT.append((c2, "miss", a, v, RH))
    S.shk += [(c2, 34), (fell, 30)]
    S.stop.append((c2, 2))
    S.dust += [(fell, v.x(fell), 20, 260, 56, d * 40), (down, a.x(down), 10, 110, 30, 0)]
    S.sfx += [(c1 - 2, "swoosh", 1., 0), (c2, "hit", .9, 0), (fell, "boom", .7, 0), (fell, "fall", 1., 0), (down, "cloth", .6, 0)]
    D._cam(c0, "cat", lambda q: (a.x(q) + d * 40, 180 + rise(q) * .95, (1.2 if TALL else 1.35) + .006 * (q - c0)))
    S.roll.append((c0, c1 - 6, -5 * d))
    wide = lambda q: (lambda k: (k[0], k[1] + rise(q) * .42, k[2] * .9))(D._push([a, v], q, c1, c2))
    D._cam(c1 - 6, "cat", wide)
    D._cam(lie if ring else c2 + 4, "cat" if ring else .2, lambda q: (v.x(q) - d * 60, 150 + max(0, v.at(q, False)[HIP, 1] - 120) * .7, 1.2 if TALL else 1.4))
    D._cam_fight(fell + 18, a, v, False)
    return fell


def give_way(D, t0, t1, a, v):
    """Người đứng ngoài thấy hai người đánh tới gần thì nhảy lùi ra, không để ai đánh xuyên qua mình."""
    S = D.S
    away = lambda q: any(r["t0"] <= q < r["t1"] for r in S.arenas)
    for o in D.on.values():
        if o in (a, v) or D.state[o.id] != "stand":
            continue
        q, way = t0 + 24, 1 if o.x(t0 + 23) > (a.x(t0 + 23) + v.x(t0 + 23)) / 2 else -1
        edge = lambda x: max(c.x(x) * way for c in (a, v))
        while q < t1:
            if not away(q) and o.x(q) * way < edge(q) + 150:
                ahead = [edge(x) for x in np.arange(q, min(q + 110, t1), 3) if not away(x)]
                want = way * (max(ahead) + 220)
                go = max(q - 14, t0 + 23)
                o.act(go, ("guard", 0), ("perch", 3), ("tall", 6), ("sag", 4), ("guard", 6), bl=4)
                o.move(go + 3, go + 13, max(D.limit[0] - 200, min(D.limit[1] + 200, want)), "out")
                o.yk.append((go + 3, go + 13, 40))
                D._idle(o.id, go + 24, 8)
                S.sfx.append((go + 4, "cloth", .5, 0))
                q = go + 30
            q += 3


def fence(D, t, a, v):
    """Khoảng đất được phép đánh: không ai bị dồn tới chỗ đồng đội đang quỳ, nằm hay bị đóng băng."""
    lo, hi = D.limit
    mid = (a.x(t) + v.x(t)) / 2
    for o in D.on.values():
        if o not in (a, v) and D.state[o.id] != "stand":
            if o.x(t) < mid:
                lo = max(lo, o.x(t) + 170)
            else:
                hi = min(hi, o.x(t) - 170)
    return (lo, hi) if hi - lo > 700 else D.limit


def rise_up(D, t, v, kneel):
    """Sau khi bị đánh văng xuống đất: tới bước sau còn quỳ thì nằm lại đó, không thì gượng đứng dậy thủ thế. Trả về lúc xong."""
    if kneel:
        D.state[v.id], D.late[v.id] = "down", t + 26
        return t + 30
    end = v.act(t + 20, ("back", 0), ("sit", 11), ("crouch", 10), ("kneel", 8), ("push", 9), ("rise", 8), ("guard", 8), bl=6)
    D.S.sfx.append((t + 26, "cloth", .5, 0))
    return end


def knock_down_from(D, t, a, v, high):
    """Đang quấn nhau giữa trời: đạp người kia rơi thẳng xuống đất, còn mình lơ lửng lại. Trả về lúc người kia chạm đất."""
    S, d = D.S, a.f(t)
    S.hit(t, "punch", a, v, RF, 14, 10)
    a.act(t - 6, ("tall", 2), ("kick", 4), ("kick", 4), ("perch", 8), bl=3)
    v.act(t, ("hit", 3), ("thrown", 7), ("sag", 5), ("sag", 6), ("guard", 9), bl=3)
    down = t + 11
    v.move(t, down + 8, max(D.limit[0], min(D.limit[1], v.x(t) + d * 300)), "out")
    v.fly.append((t, down, high, 0, "in"))
    v.air.append((t + 2, down - 3))
    a.move(t + 2, t + 14, a.x(t) - d * 50, "out")
    S.sfx += [(t, "hit", .9, 0), (t + 2, "swoosh", .8, 0), (down, "fall", .9, 0)]
    S.shk.append((down, 20))
    S.dust.append((down, v.x(down), 16, 190, 46, d * 50))
    D._cam(t + 1, .2, D._cam_pair(a, v))
    return down
