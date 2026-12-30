"""Đòn chí mạng: chỉ dành cho người mà câu chuyện đã định là chết ngay ở đây (bước "finish" có ghi death), xem craft.ENDINGS.

Không bao giờ tự thêm: trận đánh thường thì người thua vẫn sống.
"""
import numpy as np

from . import arms, torn, vfx
from .draw import RR, TALL
from .motion import HIP, NECK, RH, ss
from .stage import BLADES
from .staging import _way, shock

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


def _burst_out(D, a, v, tc, d, col, big=1.):
    """Lực xuyên qua người, phụt ra sau lưng thành một luồng, không khí bị dồn thành vòng."""
    S, k = D.S, v.k
    o = torn.heart(v.at(tc, False))

    def run(f, fx, w, q, i):
        if 0 <= q - tc < 34:
            vfx.sparks(f, fx, w, q, lambda _: o + [d * 26 * k, 0], tc, tc + 4, int(46 * big), col, power=21 * big, life=26, drop=.5, seed=int(tc) % 90, way=(d * 16, 2), size=1.25, spread=1.0)
            vfx.smoke(f, fx, w, q, o[0] + d * 70 * k, o[1] - 20 * k, tc, 24, 30 * big, (214, 218, 226), int(tc) % 50, 6, 1.6, 1.4, .45, col)
        return f
    S.post += [shock(tc, o[0] + d * 40 * k, o[1], .55 * big), run]
    S.sfx.append((tc, "boom", .45 * big, 0))


GRIP = 60  # chỗ kiếm vào người cách tay cầm bao xa, phần còn lại ló ra sau lưng
RISE = 17  # mũi kiếm chếch lên bao nhiêu độ lúc đâm xuyên


def _through(D, t, a, v, lost=False):
    """Lưỡi kiếm, hay chính bàn tay, xuyên từ ngực ra sau lưng. Trả về (khoảng cách người, chiều đánh, lúc xuyên, lúc rút ra)."""
    armed = D.weapons.get(a.id) in BLADES
    if armed:
        S, k = D.S, (a.k + v.k) / 2
        d, tc = _way(a, v, t), t + 26
        out = tc + 24
        D._ready(a, t - 6, tc + 60)
        a.act(t, ("coil", 14), ("coil", 3), ("thrust", 7), ("thrust", 34), ("guard", 12), bl=5)
        a.move(tc - 7, tc, v.x(tc) - d * (116 * a.k + 38 * k), "in")
        v.act(t + 4, ("guard", 0), ("guard", 18), bl=6)
        v.act(tc, ("skewered", 5), ("skewered", 19), ("guard", 8), bl=3)
        way = np.array([np.cos(np.radians(RISE)) * d, np.sin(np.radians(RISE))])
        spot = torn.heart(v.at(tc + 9, False))
        grip = spot - way * GRIP * a.k
        a.cross += [(tc - 9, tc, out, spot, RISE, 10, GRIP * a.k),
                    (out, out + 8, out + 12, spot - way * 175 * a.k, RISE, RISE, GRIP * a.k, (0, 0))]  # rút thẳng ra theo đúng đường kiếm đã vào
        a.mute.append((out - 2, out + 24))
        a.reach.append((tc - 8, out + 9, "L", lambda q: grip - way * (17 + 175 * float(ss((q - out) / 5))) * a.k))
        a.both.append((tc - 3, out + 11))
        v.stab = (tc, out, a, D.genre.blood and not lost)
        S.gh.append((a, tc - 8, tc + 2, (190, 214, 240)))
        S.sfx += [(t + 2, "drum", .6, 0), (tc - 6, "swoosh", 1., 0), (tc, "slash", 1., 0)]
        S.drops.append((tc - 12, tc, 1.))
        S.shk.append((tc, 20))
        wide, col = 0, (150, 206, 255)
    else:
        S, k = D.S, (a.k + v.k) / 2
        d, tc = _way(a, v, t), t + 26
        out = tc + 22
        a.act(t, ("coil", 14), ("coil", 3), ("lunge", 7), ("lunge", 26), ("guard", 12), bl=5)
        a.move(tc - 7, tc, v.x(tc) - d * (150 * a.k + 8 * v.k), "in")
        v.act(t + 4, ("guard", 0), ("guard", 18), bl=6)
        hand = "R" if D.weapons.get(a.id) in (None, "none") or not a.out(t) else "L"
        a.reach.append((tc - 6, out, hand, lambda q: torn.heart(v.at(q, False)) + [-d * (4 if q < out else 40) * k, -4 * k]))
        S.gh.append((a, tc - 8, tc + 2, (190, 214, 240)))
        S.sfx += [(t + 2, "drum", .6, 0), (tc - 6, "swoosh", 1., 0), (tc, "hit", 1., 0)]
        S.drops.append((tc - 12, tc, 1.))
        S.shk.append((tc, 24))
        wide, col = 15, (92, 150, 255)
    if armed:  # thân người che khúc giữa của lưỡi kiếm; nắm đấm thì nằm phía trước ngực
        v.fore.append((tc - 1, out + 10))
    else:
        a.fore.append((tc - 6, out + 6))
    a.blow.append((tc - 10, out + 4))
    S.mid.append(torn.rush(tc - 4, tc + 20, a, d))
    S.post.append(torn.rays(tc, tc + 18, lambda q: torn.heart(v.at(q, False))))
    S.dust.append((tc - 4, a.x(tc) - d * 130 * k, 16, 190, 46, -d * 90))
    if not armed:  # chỉ nắm đấm, bàn tay mới để lại lỗ thủng to
        v.hole = (tc, wide, col)
        v.act(tc, ("skewered", 5), ("skewered", 17), ("guard", 8), bl=3)
    v.eye.append((tc, "wide"))
    _burst_out(D, a, v, tc, d, col, 1. if wide > 10 else .75)
    S.HIT.append((tc, "final", a, v, RH))
    S.stop.append((tc, 2))
    D._cam(tc + 3, "cat", lambda q: ((a.x(q) + v.x(q)) / 2 + d * 30, 170 * v.k, (1.9 if TALL else 2.2) + .004 * (q - tc)))
    S.sfx.append((tc + 1, "heart", .8, 0))
    return k, d, tc, out


def pierce(D, t, a, v):
    """Đâm xuyên qua ngực; khựng lại một nhịp; rút ra để lại lỗ thủng, người kia mới đổ xuống."""
    k, d, tc, out = _through(D, t, a, v)
    D._hurt(v.id, 3, tc, d, 20)
    v.eye.append((out + 10, "closed"))
    a.move(out, out + 9, a.x(tc) - d * 120, "s")
    D.S.sfx.append((out + 1, "cloth", .6, 0))
    D._hurt(v.id, 3, out + 2, -d, 10)
    end = collapse(D, v, out + 8, 1.2)
    D._cam_fight(out + 18, a, v, True)
    return end


def clone(D, t, a, v):
    """Kẻ vừa bị đâm xuyên chỉ là một phân thân: không có máu, thân vỡ dần thành khói sáng. Nguyên thần vẫn còn sống ở nơi khác."""
    k, d, tc, out = _through(D, t, a, v, True)
    S, go, end, col = D.S, tc + 14, tc + 62, (255, 206, 150)
    v.act(tc + 22, ("guard", 0), ("stand", 10), ("stand", 30), bl=8)
    v.eye.append((go, "normal"))
    v.fade = (go, end, col)
    v.vis += [(end, 0)]
    a.move(out, out + 14, a.x(tc) - d * 90, "s")
    a.eye.append((go + 6, "wide"))

    def drift(f, fx, w, q, i):
        if go <= q < end + 46:
            p = v.at(min(q, end), False)
            vfx.sparks(f, fx, w, q, lambda s: (v.x(s) + (RR[int(s * 7) % 6000][0] - .5) * 90 * v.k, (40 + 230 * RR[int(s * 11) % 6000][1]) * v.k), go, end, 90, col, power=5, life=44, drop=-.10, seed=5, way=(d * 2, 4), size=1.05, swirl=5)
            vfx.smoke(f, fx, w, q, p[NECK, 0], p[NECK, 1] - 60 * v.k, go + 16, 62, 78 * v.k, (246, 226, 206), 3, 10, 1.2, 2.2, .5)
        return f
    S.post.append(drift)
    S.sfx += [(go, "charge", .5, 0), (end - 22, "cloth", .7, 0), (end - 10, "swoosh", .7, 0)]
    S.drops.append((go, end + 10, .8))
    D._cam(go + 8, "cat", lambda q: ((a.x(q) + v.x(q)) / 2 + d * 60, 175, (1.45 if TALL else 1.7) + .002 * (q - go)))
    D._cam_fight(end + 22, a, a, True)
    return end + 20


def _sever(D, v, part, t, d):
    """Từ lúc này thân không còn liền: đầu hoặc nửa trên trượt xuống."""
    if part == "head":
        v.sever = (t, d)
    else:
        v.halve = (t, d)
    v.eye.append((t, "closed"))
    end = collapse(D, v, t + (9 if part == "head" else 5))
    if part != "head":
        D.S.sfx.append((t + 20, "fall", .8, 0))
        D.S.dust.append((t + 21, v.x(t) + d * 120 * v.k, 10, 110, 30, 0))
    return end


def _slash_off(D, t, a, v, part):
    """Một nhát lướt qua, lặng đi, rồi mới thấy đã ngã ngũ."""
    S, k, d, tc = _start(D, a, v, t, 235)
    high = v.at(tc, False)[NECK][1] + 6 * k if part == "head" else v.at(tc, False)[HIP][1] + 16 * k
    a.cross.append((tc - 9, tc, tc + 2, np.array([v.x(tc) - d * 6 * k, high]), 0, 130, 92 * k))
    S.HIT.append((tc, "final", a, v, RH))
    S.stop.append((tc, 2))
    D._hurt(v.id, 3, tc + 7, d, 16)
    D._cam(tc + 3, "cat", lambda q: ((a.x(q) + v.x(q)) / 2 + d * 60, 130, 1.55 if TALL else 1.8))
    S.sfx += [(tc + 30, "fall", .35, 0)]
    a.move(tc + 24, tc + 36, a.x(tc) - d * 60, "s")
    end = _sever(D, v, part, tc, d)
    D._cam_fight(tc + 40, a, v, True)
    return end


def _flash(D, t, a, v, part):
    """Hạ thấp người, tay đặt lên cán kiếm còn trong vỏ; lặng đi; một vệt sáng lướt qua đối thủ nhanh như chớp; quay lưng tra kiếm; kiếm vừa vào hết vỏ thì đối thủ mới đứt lìa."""
    if D.weapons.get(a.id) not in arms.SHEATH:  # món không có vỏ thì chém như thường
        return _slash_off(D, t, a, v, part)
    S, k = D.S, (a.k + v.k) / 2
    if D._armed(a.id):  # đang cầm kiếm trên tay: tra lại vào vỏ đã, đối thủ chưa hiểu vì sao
        a.drawn[-1][1] = t + 14
        a.act(t, ("iai_put", 8), ("iai_put", 10), bl=6)
        S.sfx.append((t + 12, "sheathe", .7, 0))
        t += 20
    d = _way(a, v, t)
    D._face(a, v, t)
    D._face(v, a, t)
    set_, go = t + 12, t + 46  # vào thế xong lúc nào, phóng đi lúc nào
    tc, stop = go + 4, go + 8
    lo, hi = D.limit
    vx = float(np.clip(v.x(t), lo + 250 * k, hi - 250 * k))
    if abs(vx - v.x(t)) > 4:  # sát mép sân thì nhích vào cho đủ chỗ lướt qua
        v.move(t, set_, vx, "s")
    a.move(t, set_, float(np.clip(vx - d * 330 * k, lo, hi)), "s")
    far = float(np.clip(vx + d * 410 * k, lo, hi))
    a.move(go, stop, far, "l")
    a.act(t, ("iai", 12), ("iai", go - set_ - 1), ("iai_end", 4), ("iai_end", 20), ("iai_put", 12), ("iai_put", 18), ("stand", 12), bl=7)
    a.blow.append((t, go))
    click = stop + 40  # kiếm vào hết vỏ
    a.iai += [(t + 2, go - 1, "set"), (stop + 20, click + 8, "put")]
    a.drawn.append([go - 1, click, False])
    a.hot.append((go, stop + 18))
    a.mute.append((go - 1, stop + 9))  # đã có vệt sáng lướt qua, không vẽ thêm vệt chém
    a.eye.append((t, "angry"))
    a.fore.append((go - 2, stop + 4))
    v.act(t, ("guard", 8), ("guard", click + 4 - t), bl=6)
    v.eye.append((go, "wide"))
    high = v.at(set_ + 2, False)[NECK][1] + 6 * v.k if part == "head" else v.at(set_ + 2, False)[HIP][1] + 16 * v.k
    # máy: thế thủ, cận bàn tay trên cán kiếm, rồi khung rộng cho cú lướt
    D._cam(t, "cat", lambda q: (a.x(q) + d * 40, 135 * a.k, (1.7 if TALL else 2.) + .010 * (q - t)))
    near = t + 26
    D._cam(near, "cat", lambda q: (a.x(q) - d * 6 * k, 128 * a.k, (2.5 if TALL else 3.1) + .014 * (q - near)))
    wide = 1.05 if TALL else 1.45
    D._cam(go - 2, "cat", lambda q: (vx + d * 45 * k, 190, wide))
    S.post += [torn.glint(near + 4, lambda q: a.hilt(q, a.at(q))[0], .42),
               torn.swirl(t + 6, go + 4, a, False),
               torn.streak(go, vx - d * 300 * k, far + d * 60, high),
               torn.glint(stop + 3, lambda q: a.sword(q)[1], 1.1)]
    for n in range(2):
        S.gh.append((a, go - 1, stop + 5 + 3 * n, (255, 255, 255) if n else (170, 206, 255)))
    S.mid.append(torn.swirl(t + 6, go + 4, a, True))
    S.gusts.append((t, stop + 20))
    S.dim += [(near, go, .30), (go, stop + 4, .45)]
    S.drops.append((t + 6, click + 6, 1.))
    S.flash.append((tc, 2, (255, 255, 255)))
    S.dust += [(go, a.x(go), 12, 150, 34, -d * 90), (stop, far, 14, 170, 36, d * 110)]
    S.shk.append((tc, 14))
    S.sfx += [(t + 4, "cloth", .5, 0), (near, "heart", .9, 0), (near + 8, "unsheathe", .35, 0), (go - 1, "unsheathe", 1., 0), (go, "swoosh", 1., 0), (tc, "slash", 1., 0), (click - 2, "sheathe", 1., 0)]
    # quay lưng tra kiếm, phía sau đối thủ vẫn còn đứng yên
    D._cam(stop + 10, "cat", lambda q: ((far + vx) / 2, 165, (1.35 if TALL else 1.6) + .002 * (q - stop)))
    D._cam(click - 1, "cat", lambda q: (vx + d * 40 * k, 140, (1.75 if TALL else 2.) + .002 * (q - click)))
    S.post.append(torn.streak(click + 1, vx - d * 70 * k, vx + d * 90 * k, high, winds=0))
    S.sfx.append((click + 1, "slash", .6, 0))
    D._hurt(v.id, 3, click + 5, d, 18)
    end = _sever(D, v, part, click + 1, d)
    D._cam_fight(end - 4, a, v, True)
    return end


def behead(D, t, a, v):
    return _slash_off(D, t, a, v, "head")


def halve(D, t, a, v):
    return _slash_off(D, t, a, v, "waist")


def flash(D, t, a, v):
    return _flash(D, t, a, v, "head")


def flash_halve(D, t, a, v):
    return _flash(D, t, a, v, "waist")


PLAY = {f.__name__: f for f in (pierce, behead, halve, flash, flash_halve, clone)}
HEADLESS, TORN = ("behead", "flash"), ("halve", "flash_halve")  # nằm lại thì thiếu đầu, hay đứt đôi


def lie(a, death):
    """Người đã chết từ cảnh trước, giờ vẫn nằm đó."""
    if death in HEADLESS:
        a.sever = (-999, a.f(0))
    elif death in TORN:
        a.halve = (-999, a.f(0))


def strike(D, b, a, v, t):
    """Diễn đòn chí mạng nếu kịch bản đã định; không hợp vũ khí hay thể loại thì trả về None để đánh hạ như thường."""
    way = PLAY.get(b.get("death"))
    if way is None or way is not clone and not D.genre.blood or way not in (clone, pierce) and D.weapons.get(a.id) not in BLADES:
        return None
    end = way(D, t, a, v)
    if way is clone:  # tan rồi thì không còn ở đây; nguyên thần muốn tới thì có dòng [Vào]
        for book in (D.on, D.late, D.state):
            book.pop(v.id, None)
    else:
        D.state[v.id] = "down"
    a.eye.append((end, "normal"))
    D._idle(a.id, max(end - 10, t + 70), 14)
    return end + 26
