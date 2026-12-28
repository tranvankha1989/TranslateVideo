"""Cách dùng riêng của từng loại binh khí trong trận đánh: cung thì giương dây bắn tên, thương thì đâm, côn thì xoay quét, roi thì quất, pháp bảo thì tự bay ra trấn áp.

Mọi hàm nhận `D` là đạo diễn; `t` là lúc đòn tới đích."""
import cv2
import numpy as np

from . import arms, draw as DR, vfx, weapon_art, wield
from .draw import RR, TALL, U, bgr, circ, line, poly
from .elements import tones
from .motion import CHEST, HEAD, NECK, RH, ss

STYLE = {k: s for s, ks in {
    "thrust": "spear fire_spear thunder_spear dragon_spear double_spear judge_brush umbrella",
    "smash": "great_sword great_blade long_blade heavy_blade great_axe halberd monk_staff",
    "spin": "staff iron_staff ruyi_staff",
    "flail": "nunchaku",
    "hook": "sickle hook_swords",
    "lash": "whip",
    "fan": "iron_fan",
    "tune": "jade_flute zither",
    "bow": "long_bow short_bow god_bow demon_bow crossbow",
    "throw": "knives stars needles rings sleeve_arrows",
    "bolt": "magic_staff moon_staff wand spell_book",
    "drop": "god_seal pagoda soul_bell",
    "orb": "dragon_orb spirit_orb",
    "ray": "mirror",
    "wrap": "sash",
    "fly": "flying_sword",
    "spray": "gourd",
}.items() for k in ks.split()}
FAR = ("bow", "throw", "bolt", "drop", "orb", "ray", "wrap", "fly", "spray", "tune", "fan")  # đánh từ xa, không lao vào
GAP = {"lash": 300, "spray": 330, "fan": 380, "wrap": 400, "throw": 440}
SOUND = {"bow": "swoosh", "ray": "beam", "drop": "boom", "spray": "blaze", "bolt": "blaze"}


def style(weapon):
    return STYLE.get(weapon, "slash")


def reach(weapon) -> float:
    """Đứng cách đối thủ bao xa thì hợp với món đang cầm; 0 là áp sát."""
    s = style(weapon)
    return (GAP.get(s, 520) * (.8 if TALL else 1)) if s in FAR else 0.


def _hue(a, weapon):
    """Màu năng lượng: theo hình thái đang mang, hệ của người cầm, rồi mới tới màu của món đồ."""
    own = {"moon_staff": bgr(150, 200, 255), "jade_flute": bgr(140, 240, 190), "zither": bgr(170, 220, 255), "iron_fan": bgr(170, 250, 220), "mirror": bgr(210, 240, 255), "gourd": bgr(255, 140, 40),
           "spirit_orb": bgr(120, 220, 255), "dragon_orb": bgr(255, 190, 70), "god_seal": bgr(255, 206, 90), "pagoda": bgr(255, 200, 90), "soul_bell": bgr(190, 130, 255), "sash": bgr(255, 90, 90)}.get(weapon)
    form = next(iter((a.look.get("forms") or {}).values()), None)
    if weapon in arms.MAGIC and form:
        return form["col"]
    return own or (form["col"] if form else bgr(130, 210, 255))


def back_off(D, t, a, v):
    """Kẻ địch áp sát thì người đánh xa lộn ngược ra lấy khoảng cách. Trả về lúc đứng vững."""
    need = reach(D.weapons.get(a.id))
    gap = abs(a.x(t) - v.x(t))
    if gap >= need * .72:
        return t
    way = -1 if v.x(t) >= a.x(t) else 1
    x = v.x(t) + way * need
    if not D.limit[0] <= x <= D.limit[1]:
        x = v.x(t) - way * need  # hết đường lùi thì tung mình qua đầu đối thủ
    a.play(t, "87_03", 31, 56, 1.25, bl=4)
    a.move(t, t + 20, x, "out")
    a.yk.append((t + 2, t + 19, 100))
    D.S.sfx += [(t + 2, "swoosh", .6, 0), (t + 20, "fall", .3, 0)]
    a.face.append((t + 20, 1 if v.x(t) >= x else -1))
    a.face.sort(key=lambda k: k[0])
    v.face.append((t + 14, 1 if x >= v.x(t) else -1))
    v.face.sort(key=lambda k: k[0])
    D._idle(a.id, t + 22, 5)
    return t + 22


def lead(weapon) -> float:
    """Từ lúc bắt đầu vận tới lúc trúng đích."""
    if weapon in wield.MOVES and style(weapon) not in FAR:
        return wield.lead(weapon)
    if weapon in ("crossbow", "short_bow"):
        return 46
    return {"bow": 32, "throw": 34, "bolt": 26, "drop": 34, "orb": 28, "ray": 28, "wrap": 26, "fly": 28, "spray": 24, "tune": 24, "fan": 22}.get(style(weapon), 17)


def attack(D, t, a, v, result, big=False) -> bool:
    """Ra đòn theo cách riêng của món đang cầm. False là món này chém như kiếm, để đạo diễn lo như cũ."""
    kd = D.weapons.get(a.id)
    way = STYLE.get(kd)
    live = hasattr(v, "id")
    if kd in wield.MOVES and D._armed(a.id):
        m = wield.pick(D, kd)
        if m:
            if live and result == "dodge":
                _defend(D, t, a, v, result, way or "slash")
            wield.run(D, t, a, v, m, kd, result, big)
            if live and result == "block" and D.weapons.get(v.id) not in arms.SWING:
                _defend(D, t, a, v, result, way or "slash")
            if live:
                _land(D, t, a, v, result, big, "punch" if m.blunt else "slash", RH, "hook" if m.drag else "smash" if m.heavy else "slash")
            return True
    if way is None:
        return False
    if way in FAR:
        t = max(t, D.t + 2)
        _aim_at(D, a, v, t)
        far = {"bow": _bow, "throw": _throw, "bolt": _bolt, "drop": _drop, "orb": _orb, "ray": _ray, "wrap": _wrap, "fly": _fly, "spray": _spray, "tune": _tune, "fan": _tune}[way]
        if live:
            _defend(D, t, a, v, result, way)
        far(D, t, a, v, result, big, kd)
        joint, kind = CHEST, "slash" if way in ("bow", "throw", "fly", "fan", "tune") else "punch"
    else:
        if live and result != "hit":
            _defend(D, t, a, v, result, way)
        _melee(D, t, a, v, way, result, big, kd)
        joint, kind = RH, "punch" if way in ("spin", "flail") else "slash"
    if live:
        _land(D, t, a, v, result, big, kind, joint, way)
    return True


def _aim_at(D, a, v, t):
    D._face(a, v, t - 12)
    if hasattr(v, "id"):
        D._face(v, a, t - 11)


def _defend(D, t, a, v, result, way):
    """Người bị đánh né, gạt, hoặc dựng pháp bảo che."""
    S, d = D.S, a.f(t)
    kd = D.weapons.get(v.id)
    if result == "dodge":
        if way in ("drop", "spray") or D.rng.random() < .4:  # lộn ngược ra sau
            v.play(t - 13, "87_03", 31, 56, 1.2, bl=4)
            v.move(t - 13, t + 8, max(D.limit[0], min(D.limit[1], v.x(t - 13) + d * 190)), "out")
            v.yk.append((t - 11, t + 7, 70))
        else:
            v.play(t - 7, "77_09", 55, 64, 1.4, bl=4)
            v.move(t - 7, t + 4, v.x(t) + d * 60, "out")
        S.sfx.append((t - 6, "cloth", .6, 0))
    elif result == "block":
        if kd == "umbrella":
            S.post.append(_canopy(v, t))
        elif style(kd) in FAR or kd not in arms.SWING:
            S.post.append(_ward(v, t, _hue(v, kd)))
            v.aim(t - 8, t + 10, "R", lambda q: v.goc(q)[NECK] + [v.f(q) * 120, 0])
        else:  # có binh khí thì vung lên gạt
            v.play(t - 7, "02_09", 56, 72, 1.7, bl=3)
        S.sfx.append((t, "clang", .85, 0))


def _land(D, t, a, v, result, big, kind, joint, way):
    S = D.S
    d = a.f(t)
    if result != "hit":
        S.HIT.append((t, "miss", a, v, RH))
        if result == "block":
            p = v.at(t)[CHEST] + [-d * 60, 0]
            S.shk.append((t, 9))
            S.stop.append((t, 1))
            from .director import _spark
            S.post.append(_spark(t, p[0], p[1], (170, 230, 255)))
            v.move(t, t + 9, max(D.limit[0], min(D.limit[1], v.x(t) - -d * 44)), "out")
        return
    S.hit(t, kind, a, v, joint if joint == RH else CHEST, 42 if big else 26, 26 if big else 16)
    D._hurt(v.id, 1 if v is D.loser else 0, t, d, (16 if big else 9) if kind == "slash" else 5 if big else 0)
    v.limp.append((t - 2, t + 30))
    push = 400 if big else 120 if way in ("smash", "drop") else 70
    if way in ("wrap", "hook") and not big:  # bị kéo giật về phía người đánh
        push = -max(-70, min(90, abs(v.x(t) - a.x(t)) - 300))  # kéo lại gần nhưng vẫn còn chỗ cho kiếm, không dính vào người
    v.play(t - 1, "02_08", 60, 84, 1.0, bl=3)
    if big:
        v.play(t + 3, "02_09", 160, 178, 1.1, bl=7)
        v.yk.append((t, t + 14, 45))
        S.dust.append((t + 11, v.x(t) + d * push * .9, 12, 90, 38, d * 100))
    v.move(t, t + (22 if big else 10), max(D.limit[0], min(D.limit[1], v.x(t) + d * push)), "out")


# ── Đánh gần: mỗi món một đường đi ──────────────────────────────────────────
def _drive(D, a, v, t0, t, t1, high, at, wind, r, pull):
    """Đưa mũi binh khí tới người v đúng lúc t: đặt chỗ đứng theo tầm của món đó, rồi lái lưỡi theo đường cong từ góc `wind` tới góc `at`."""
    d = a.f(t)
    c = np.radians(at)
    goal = v.x(t) - d * 26
    M = np.array([goal, high * getattr(v, "k", 1.)])
    hand = r * a.k * np.cos(c) + 70 * a.k
    a.move(t0, t - 2, goal - d * hand, "in" if abs(goal - d * hand - a.x(t0)) > 60 else "s")
    a.cross.append((t0, t, t1, M, at, wind, r * a.k, pull))


def _melee(D, t, a, v, way, result, big, kd):
    S, rng = D.S, D.rng
    tip = arms.ARMS[kd].tip
    D._face(a, v, t - 14)
    if hasattr(v, "id"):
        D._face(v, a, t - 11)
    a.ghost = None
    if way == "thrust":
        low = rng.random() < .3 and not big
        n = 1 if big or result == "dodge" else 2  # đâm dồn hai nhát
        for k in range(n):
            tk = t - 8 * (n - 1 - k)
            _drive(D, a, v, tk - (15 if big else 8), tk, tk + 3, 120 if low else 178 + 16 * k, -4 if low else 3, -4 if low else 3, tip - 24, (-104 if big else -78, -4))
            S.sfx.append((tk - 4, "swoosh", .7, 0))
        a.act(t - 15, ("guard", 0), ("guard", 6), ("press", 9), ("press", 5), ("guard", 9), bl=4)
        S.post.append(_jab(a, t, 1.3 if big else 1.))
    elif way == "smash":
        _drive(D, a, v, t - 19, t, t + 7, 150, -16, 142, tip - 34, (-34, 74))
        a.act(t - 19, ("guard", 0), ("rise", 10), ("press", 9), ("press", 8), ("guard", 9), bl=4)
        a.yk.append((t - 13, t, 46 if big else 22))
        S.dust.append((t + 1, v.x(t), 10, 150 if big else 90, 26, 0))
        S.shk.append((t, 26 if big else 15))
        S.sfx += [(t - 9, "swoosh", 1., 0), (t + 1, "rock" if big else "fall", .7, 0)]
    elif way in ("spin", "flail"):
        turns = (330, 12) if way == "spin" else (400, 8)
        high = 96 if way == "spin" and rng.random() < .4 and not big else 186  # quét chân hoặc bổ ngang vai
        _drive(D, a, v, t - 18, t, t + 5, high, -14 if high < 120 else turns[1], turns[0], tip - 20, (-20, 20))
        a.act(t - 18, ("guard", 0), ("guard", 8), ("press", 10), ("guard", 10), bl=4)
        S.sfx += [(t - 16 + 5 * k, "swoosh", .45 + .1 * k, 0) for k in range(3)]
    elif way == "hook":
        _drive(D, a, v, t - 15, t, t + 8, 176, -34, 96, tip - 40, (-10, 40))
        a.act(t - 15, ("guard", 0), ("press", 15), ("sag", 9), ("guard", 9), bl=4)
        S.sfx += [(t - 6, "swoosh", .9, 0), (t, "slash", .7, 0)]
    elif way == "lash":
        _drive(D, a, v, t - 18, t, t + 4, 190, 6, 168, tip - 14, (-30, 40))
        a.act(t - 18, ("guard", 0), ("rise", 9), ("press", 9), ("guard", 10), bl=4)
        S.post.append(_crack(a, v, t))
        S.sfx += [(t - 8, "swoosh", 1., 0), (t, "crack", 1., 0)]
    a.hot.append((t - 20, t + 14))


# ── Đánh xa ─────────────────────────────────────────────────────────────────
def _bow(D, t, a, v, result, big, kd):
    """Trường cung kéo căng một mũi chắc; đoản cung bắn liền ba mũi nửa dây; ma cung xoè ba mũi một lúc; liên nỏ kê ngang hông, tay kia đẩy kéo cần nạp."""
    S, d = D.S, a.f(t)
    count = {"crossbow": 5, "short_bow": 3, "demon_bow": 3}.get(kd, 2 if big and kd != "god_bow" else 1)
    gap = {"crossbow": 4, "short_bow": 7, "demon_bow": 0}.get(kd, 9)
    first = t - gap * (count - 1)  # mũi cuối tới đích đúng lúc t
    low = -34 if kd == "crossbow" else 14
    a.aim(first - 32, t + 8, "R", lambda q: v.at(q)[CHEST] + [0, low])
    out = {"hit": "im", "block": "bat", "dodge": "im"}[result]
    shots, turn = [], 24 if kd == "demon_bow" else 12
    for k in range(count):
        tk = first + gap * k
        pull = None
        if kd != "crossbow" and (gap or k == 0):  # tay kia kéo dây ra sau tai rồi buông; đoản cung chỉ kéo nửa dây cho nhanh
            far, long = (52, 6) if kd == "short_bow" and k else (60, 14) if kd == "short_bow" else (84, 27)
            pull = a.aim(tk - long, tk - 6, "L", lambda q, tk=tk, far=far, long=long: a.goc(q)[NECK] + [-a.f(q) * far * a.k * float(ss((q - tk + long) / (long * .5))), 4])
        spot = np.array(v.at(tk)[CHEST] if result == "hit" else v.at(tk)[CHEST] + [-d * 80, 8] if result == "block" else [v.x(tk) + d * 620, 150.], float) + [0, turn * (k - (count - 1) / 2)]
        go = S.ban(tk + (0 if result != "dodge" else 7), a, "R", spot, out, 62)
        shots.append(go)
        if pull:
            pull[1] = go
        S.sfx.append((tk + 1, "thud", .9 if k == count - 1 else .5, 0)) if result == "hit" else None
    if kd == "crossbow":
        def lever(q):  # mỗi mũi một lần đẩy cần ra trước rồi giật về
            u = min((abs(q - x) for x in shots), default=9)
            return a.at(q, False)[NECK] + np.array([d * (74 - 40 * float(np.exp(-(u / 1.6) ** 2))), -40 + 22 * float(np.exp(-(u / 1.6) ** 2))]) * a.k
        a.reach.append((shots[0] - 12, shots[-1] + 4, "L", lever))
    S.sfx.append((first - 26, "door", .22, 0))
    if big or kd in ("god_bow", "demon_bow"):
        col = bgr(255, 206, 100) if kd != "demon_bow" else bgr(180, 90, 250)
        S.post.append(_gather(a, first - 26, first - 8, col))


# Ám khí: tay lấy đà ở đâu (trước, lên so với cổ), mấy món, cách nhau mấy nhịp, xoè rộng bao nhiêu, bay nhanh bao nhiêu
TOSS = {
    "knives": ((-46, 62), 1, 0, 0, 36),          # vung từ trên vai xuống, một con
    "stars": ((-30, -44), 1, 0, 0, 38),         # vẩy ngang từ bên hông
    "needles": ((-18, 34), 1, 0, 0, 46),        # kẹp giữa hai ngón tay bên má rồi búng thẳng
    "rings": ((-60, -10), 1, 0, 0, 36),          # quăng vòng, vòng tự bay về tay
    "sleeve_arrows": ((60, -8), 2, 6, 14, 74),   # chỉ giơ thẳng tay, lò xo trong ống tay áo tự bắn
}


def _throw(D, t, a, v, result, big, kd):
    S, d = D.S, a.f(t)
    wind, n, gap, wide, spd = TOSS[kd]
    n += 2 if big and kd == "sleeve_arrows" else 0
    first = t - gap * (n - 1)
    hide = kd == "sleeve_arrows"
    a.act(first - 24, *((("guard", 0), ("guard", 24), ("guard", 10)) if hide else (("guard", 0), ("tall" if kd == "knives" else "coil", 11), ("lunge", 8), ("lunge", 6 + gap * n), ("guard", 9))), bl=4)
    for h in ("R",):
        a.reach.append((first - 22, first - 11, h, lambda q: a.at(q, False)[NECK] + np.array([wind[0] * a.f(q), wind[1]]) * a.k))
        a.aim(first - 12, t + 5, h, lambda q: v.at(q)[CHEST])
    if hide:  # tay kia đỡ cổ tay
        a.reach.append((first - 18, t + 4, "L", lambda q: a.at(q, False)[NECK] + np.array([58 * a.f(q), -22]) * a.k))
    for k in range(n):
        tk = first + gap * k
        off = wide * (k - (n - 1) / 2)
        x = v.x(tk) + (0 if result == "hit" else -d * 70 if result == "block" else d * 560)
        go = S.ban(tk + (0 if result != "dodge" else 7), a, "R", [x, v.at(tk)[CHEST][1] + off], {"hit": "im", "block": "cat" if k % 2 else "bat", "dodge": "im"}[result], spd)
        S.sfx.append((tk - 8, "loose" if hide else "swoosh", .5 if n < 5 else .2, 0))
        if kd == "rings" and result != "dodge":  # vòng vòng về tay
            S.shots.append((tk, tk + 14, np.array([x, v.at(tk)[CHEST][1] + off], float), np.array(a.at(tk + 14)[RH], float), "ve", a, "R"))
            S.sfx.append((tk, "clang", .5, 0))
    if kd in ("knives", "stars", "needles"):  # món đã bay đi thì tay trống, một lúc sau mới rút món khác
        _hide(D, a, kd, go + .5, t + 20)
    if not hide:
        S.sfx.append((first - 14, "cloth", .7, 0))


def _charge(a, t0, t1, col):
    return _gather(a, t0, t1, col)


def _land_spot(v, result, d, t):
    at = v.at(t)[CHEST]
    return np.array([at[0], at[1]] if result == "hit" else [at[0] - d * 76, at[1]] if result == "block" else [v.x(t) + d * 460, 40.], float)


def _bolt(D, t, a, v, result, big, kd):
    """Gậy phép chỉ tới đâu, cầu lửa hay luồng sáng bay tới đó; sách phép thì các lá bùa bay ra."""
    S, d, col = D.S, a.f(t), _hue(a, kd)
    if kd == "spell_book":
        _present(D, a, kd, t - 24, t + 8, (24, 30))
    if kd in ("magic_staff", "moon_staff"):
        a.lifts.append((t - 26, t - 8))
    a.play(t - 16, "113_13", 46, 57, 1.1, bl=5)
    go, spot = t - 11, _land_spot(v, result, d, t)
    top = lambda q: a.sword(q)[1] if kd != "spell_book" else a.at(q)[RH] + [d * 30, 40]
    S.post.append(_gather(a, t - 26, go, col, top))
    n = 3 if big or kd in ("spell_book", "wand") else 1
    for k in range(n):
        S.post.append(_comet(top, go + 2 * k, t + 2 * k if k else t, spot + [0, 22 * (k - (n - 1) / 2)], col, (30 if n > 1 else 46) * (1.5 if big and n == 1 else 1), 70 * (k - (n - 1) / 2) + 20, kd == "spell_book"))
    S.post.append(_pop(t, spot, col, .62 if big else .34, result == "dodge"))
    S.sfx += [(t - 24, "charge", .4, 0), (go, "blaze", .7, 0), (t, "boom", .5 if big else .3, 0)]


def _hide(D, a, kd, t0, t1):
    """Pháp bảo rời tay bay đi rồi bay về. Trả về [lúc đi, lúc về]; ra đòn kế tiếp sớm hơn thì lượt trước dừng ngay, không hiện hai món cùng lúc."""
    span, old = [t0, t1], getattr(a, "away", None)
    if old and old[1] > t0:
        old[1] = t0
    a.away = span
    a.wpn = [k for k in a.wpn if not (k[1] == kd and k[0] >= t0)]
    a.wpn += [(t0, None), (t1, kd)]
    a.wpn.sort(key=lambda k: k[0])
    return span


def _present(D, a, kd, t0, t1, off, size=1.15):
    """Đưa món đồ đang lơ lửng ra trước tay để dùng, xong lại về chỗ cũ."""
    span = _hide(D, a, kd, t0, t1)

    def fx_(f, fx, w, q, i):
        if span[0] < q < span[1]:
            u = min(1., (q - t0) / 6, max(0., (t1 - q) / 6))
            _treasure(a, f, fx, w, kd, a.at(q)[RH] + [a.f(q) * off[0], off[1] + 60 * (1 - u)], size * a.k, q)
        return f
    D.S.post.append(fx_)


def _treasure(a, im, fx, w, kd, o, size, q, tilt=0.):
    """Vẽ pháp bảo ở điểm o, phóng to `size` lần; tâm món đồ đặt đúng ở o."""
    z = w.z * size
    p = np.array(w.p(*o)) + [0, 46 * z]
    weapon_art.show(a.look, im, fx, kd, p, p + np.array([np.sin(tilt), -np.cos(tilt)]) * 40 * z, z, 1, q, .3)


def _drop(D, t, a, v, result, big, kd):
    """Ấn, tháp, chuông: bay lên cao, lớn dần rồi giáng xuống đầu đối thủ."""
    S, d, col = D.S, a.f(t), _hue(a, kd)
    t0, up = t - 32, t - 9
    a.aim(t0, t - 4, "R", lambda q: a.goc(q)[NECK] + [a.f(q) * 60, 70 + 60 * float(ss((q - t0) / 14))])
    a.aim(t - 4, t + 8, "R", lambda q: a.goc(q)[NECK] + [a.f(q) * 110, -50])
    span = _hide(D, a, kd, t0 + 1, t + 34)
    big_ = 3.5 if big else 2.7
    land = np.array([v.x(t) + (d * 30 if result != "dodge" else -d * 40), 120. if result != "block" else 330.])
    start = a.at(t0)[RH] + [d * 20, 50]

    def fx_(f, fx, w, q, i):
        if not t0 < q < span[1]:
            return f
        if q < up:
            u = float(ss((q - t0) / (up - t0)))
            o, s = start + (land + [0, 380] - start) * [u, u ** .6], 1 + (big_ - 1) * u
        elif q < t + 14:
            u = min(1., (q - up) / (t - up)) ** 3
            o, s = land + [0, 380 * (1 - u) + (0 if q < t else 10 * np.sin((q - t) * 1.4) * np.exp(-(q - t) / 4))], big_
        else:
            u = float(ss((q - t - 14) / 20))
            back = a.at(q)[RH] + [a.f(q) * 20, 50]
            o, s = land + (back - land) * u + [0, 160 * np.sin(np.pi * u)], big_ + (1 - big_) * u
        if up <= q < t:  # vệt sáng khi giáng xuống
            for k in (-1, 0, 1):
                line(f, w.p(o[0] + 70 * k, o[1] + 60), w.p(o[0] + 70 * k, o[1] + 340), tones(col)[2], 5 * w.z)
        if q < t:  # bóng đổ báo trước chỗ rơi
            g = float(np.clip((q - t0 - 8) / 20, 0, 1))
            c = w.p(land[0], 2)
            ov = f.copy()
            cv2.ellipse(ov, (int(c[0]), int(c[1])), (max(1, int(130 * g * w.z)), max(1, int(26 * g * w.z))), 0, 0, 360, (20, 16, 24), -1, cv2.LINE_AA)
            cv2.addWeighted(ov, .45, f, .55, 0, f)
        _treasure(a, f, fx, w, kd, o, s, q)
        if kd == "soul_bell" and t <= q < t + 26:  # tiếng chuông lan ra thành vòng
            for k in range(3):
                r = (q - t - 5 * k) * 26
                if r > 0:
                    cv2.ellipse(f, tuple(int(x) for x in w.p(land[0], 150)), (int(r * w.z), int(r * .62 * w.z)), 0, 0, 360, tones(col)[2], max(1, int(5 * w.z * (1 - r / 700))), cv2.LINE_AA)
        return f

    S.post.append(fx_)
    S.shk.append((t, 30 if big else 20))
    S.dust.append((t, land[0], 14, 260, 40, 0))
    S.sfx += [(t0 + 2, "swoosh", .6, 0), (up, "swoosh", 1., 0), (t, "boom", .8, 0), (t, "rock", .6, 0)] + ([(t, "bell", 1., 0), (t, "gong", .8, 0)] if kd == "soul_bell" else [])


def _orb(D, t, a, v, result, big, kd):
    """Châu bay vòng cung tới đánh vào người rồi tự quay về."""
    S, d, col = D.S, a.f(t), _hue(a, kd)
    go, home = t - 13, t + 18
    a.play(t - 18, "113_13", 46, 57, 1.0, bl=5)
    span = _hide(D, a, kd, go, home)
    spot = _land_spot(v, result, d, t)
    p0 = a.at(go)[RH] + [d * 20, 40]

    def at(q):
        if not go <= q <= span[1]:
            return None
        if q < t:
            u = ((q - go) / (t - go)) ** 1.4
            return p0 + (spot - p0) * u + [0, 130 * np.sin(np.pi * u)]
        u = float(ss((q - t) / (home - t)))
        return spot + (a.at(q)[RH] + [d * 20, 40] - spot) * u + [0, 210 * np.sin(np.pi * u)]

    def fx_(f, fx, w, q, i):
        o = at(q)
        if o is not None:
            vfx.path(f, fx, w, q, at, 44 if big else 34, col, 11, 1., "fire", 1)
            _treasure(a, f, fx, w, kd, o, 1.7 if big else 1.35, q)
        return f

    S.post += [_gather(a, t - 28, go, col), fx_, _pop(t, spot, col, .6 if big else .3, False)]
    S.sfx += [(t - 26, "charge", .4, 0), (go, "swoosh", .9, 0), (t, "boom", .4, 0), (home - 8, "swoosh", .4, 0)]


def _ray(D, t, a, v, result, big, kd):
    """Gương giơ lên hứng sáng rồi chiếu một luồng thẳng vào đối thủ."""
    S, d, col = D.S, a.f(t), _hue(a, kd)
    a.aim(t - 26, t + 14, "R", lambda q: a.goc(q)[NECK] + [a.f(q) * 110, 14])
    _present(D, a, kd, t - 26, t + 15, (24, 40), 1.4)
    spot = _land_spot(v, result, d, t)
    on, off = t - 3, t + 12

    def fx_(f, fx, w, q, i):
        if on <= q < off:
            A, B = np.array(w.p(*(a.at(q)[RH] + [d * 24, 44]))), np.array(w.p(*(spot + [d * 40 * (result != "block"), 0])))
            B = A + (B - A) * min(1., (q - on) / 3)
            n = U(np.array([-(B - A)[1], (B - A)[0]]))
            g = min(1., (off - q) / 5)
            for wide, cl in ((46, tones(col)[1]), (30, tones(col)[2]), (13, (255, 255, 255))):
                h = wide * (1.4 if big else 1) * g * w.z * (1 + .08 * np.sin(q * 3))
                ov = f.copy() if wide == 46 else f
                poly(ov, [A - n * h * .3, A + n * h * .3, B + n * h, B - n * h], cl)
                if wide == 46:
                    cv2.addWeighted(ov, .55, f, .45, 0, f)
            line(fx, A / 2, B / 2, tuple(.7 * g * k / 255 for k in col), 34 * w.z)
        return f

    S.post += [_gather(a, t - 26, on, col, lambda q: a.at(q)[RH] + [d * 24, 44]), fx_, _pop(t, spot, col, .4 if big else .24, False)]
    S.flash.append((on, 4, tones(col)[2][::-1]))
    S.sfx += [(t - 24, "charge", .6, 0), (on, "beam", .8, 0)]


def _wrap(D, t, a, v, result, big, kd):
    """Dải lụa phóng ra như rắn, quấn quanh người đối thủ rồi giật mạnh."""
    S, d, col = D.S, a.f(t), _hue(a, kd)
    go, off = t - 13, t + 16
    a.play(t - 18, "113_13", 46, 57, 1.0, bl=5)
    a.aim(go, t + 6, "R", lambda q: v.at(q)[CHEST])
    _hide(D, a, kd, go, off)
    deep, mid, light = tones(col)

    def fx_(f, fx, w, q, i):
        if not go <= q < off:
            return f
        A = a.at(q)[RH]
        B = np.array(v.at(q)[CHEST] if result == "hit" else _land_spot(v, result, d, t), float)
        out = float(np.clip((q - go) / (t - go), 0, 1)) if q < t + 6 else 1 - float(ss((q - t - 6) / 10))
        us = np.linspace(0, out, 34)
        pts = [A + (B - A) * u + np.array([0, (46 * (1 - .6 * u)) * np.sin(u * 9 - q * .55) * min(1, 3 * u)]) for u in us]
        rib = lambda wide: [w.p(*(p + [0, wide * (.7 + .3 * np.cos(k * .5 - q * .5))])) for k, p in enumerate(pts)] + [w.p(*(p - [0, wide * (.7 + .3 * np.cos(k * .5 - q * .5))])) for k, p in list(enumerate(pts))[::-1]]
        poly(f, rib(17), deep)
        poly(f, rib(11), mid)
        cv2.polylines(f, [np.int32([w.p(*p) for p in pts])], False, light, max(1, int(3 * w.z)), cv2.LINE_AA)
        if result == "hit" and t <= q < t + 10:  # quấn mấy vòng quanh người
            for k in range(4):
                c = w.p(v.x(q), 118 + 34 * k)
                cv2.ellipse(f, (int(c[0]), int(c[1])), (int(44 * w.z), int(13 * w.z)), -8, 0, 180, mid, max(1, int(12 * w.z)), cv2.LINE_AA)
                cv2.ellipse(f, (int(c[0]), int(c[1]) - int(3 * w.z)), (int(44 * w.z), int(13 * w.z)), -8, 0, 180, light, max(1, int(3 * w.z)), cv2.LINE_AA)
        return f

    S.post.append(fx_)
    S.sfx += [(go, "swoosh", 1., 0), (t - 6, "cloth", .8, 0), (t, "cloth", 1., 0)]


def _fly(D, t, a, v, result, big, kd):
    """Bắt quyết điều khiển phi kiếm: kiếm vọt lên, vòng xuống đâm, rồi lượn về."""
    S, d, col = D.S, a.f(t), bgr(120, 220, 255)
    go, home = t - 19, t + 20
    a.aim(t - 26, t + 10, "R", lambda q: a.goc(q)[NECK] + [a.f(q) * 104, 46 - 40 * float(ss((q - go) / 14))])
    span = _hide(D, a, kd, go, home)
    p0, spot = a.at(go)[RH] + [d * 10, 60], _land_spot(v, result, d, t)
    n = 3 if big else 1

    def route(k):
        lift = 330 + 70 * k

        def at(q):
            if q < go or q > span[1]:
                return None
            if q < t:
                u = (q - go) / (t - go)
                c = p0 + [d * 60, lift]
                return (1 - u) ** 2 * p0 + 2 * u * (1 - u) * c + u * u * (spot + [0, 24 * (k - (n - 1) / 2)])
            u = (q - t) / (home - t)
            end = a.at(q)[RH] + [d * 10, 60]
            return (1 - u) ** 2 * spot + 2 * u * (1 - u) * (spot + [d * 300, 330 - 60 * k]) + u * u * end
        return at

    ways = [route(k) for k in range(n)]

    def fx_(f, fx, w, q, i):
        for at in ways:
            o, last_ = at(q), at(q - 1)
            if o is None:
                continue
            tail = [w.p(*x) for x in (at(q - .8 * k) for k in range(9)) if x is not None]
            for k, (x, y) in enumerate(zip(tail, tail[1:])):
                line(f, x, y, tones(col)[2 if k < 3 else 1], (9 - k) * w.z)
                line(fx, np.array(x) / 2, np.array(y) / 2, (.5, .35, .1), (14 - k) * w.z)
            way = o - last_ if last_ is not None else np.array([d, 1.])
            p = np.array(w.p(*o))
            arms.missile(arms.Pen(f, fx, p, U(np.array([way[0], -way[1]])), w.z, 1, q, 0), kd)
        return f

    S.post.append(fx_)
    S.sfx += [(go, "unsheathe", .7, 0), (t - 6, "swoosh", 1., 0), (t, "slash", .8, 0), (home - 8, "swoosh", .4, 0)]


def _spray(D, t, a, v, result, big, kd):
    """Hồ lô mở nắp phun lửa thành luồng rộng dần."""
    S, d, col = D.S, a.f(t), _hue(a, kd)
    on, off = t - 9, t + (18 if big else 11)
    a.aim(t - 24, off, "R", lambda q: v.at(q)[CHEST] if result == "hit" else np.array([v.x(t), 150.]))
    far = abs(v.x(t) - a.x(t)) + 60
    _present(D, a, kd, t - 24, off + 8, (24, 24), 1.3)

    def fx_(f, fx, w, q, i):
        if not on - 2 <= q < off + 10:
            return f
        o = a.at(q)[RH] + [d * 40, 40]
        blobs = []
        for k in range(26):
            u = ((k / 26 + q * .085) % 1.)
            born = q - u * 9
            if not on <= born < off:
                continue
            blobs.append((*w.p(o[0] + d * far * u, o[1] + (110 - o[1]) * u * .5 + 34 * u * np.sin(k * 2.4 + q * .3)), (16 + 78 * u) * w.z, 1.15 - .7 * u))
        if blobs:
            F = vfx.Field.around(blobs)
            if F.ok:
                for b in blobs:
                    F.blob(*b)
                F.lick(q, w.z, (d * 46 * w.z, -10 * w.z), .7, .9)
                F.paint(f, fx, col, "fire", .95, .6)
        return f

    S.post.append(fx_)
    S.sfx += [(t - 22, "cloth", .5, 0), (on, "blaze", 1., 0)]


def _tune(D, t, a, v, result, big, kd):
    """Gảy đàn, thổi tiêu, phất quạt: từng lưỡi sóng cong bay tới."""
    S, d, col = D.S, a.f(t), _hue(a, kd)
    n = 4 if big else 3 if kd == "zither" else 2
    if kd == "iron_fan":
        a.play(t - 18, "02_09", 122, 142, 1.3, bl=4)
    elif kd == "jade_flute":  # đưa tiêu lên môi
        a.aim(t - 24, t + 8, "R", lambda q: a.goc(q)[HEAD] + [a.f(q) * 60, -10])
        a.aim(t - 24, t + 8, "L", lambda q: a.goc(q)[HEAD] + [a.f(q) * 34, -14])
    else:  # hai tay lướt trên dây đàn
        _present(D, a, kd, t - 26, t + 12, (6, -22), 1.2)
        for h, k in (("R", 0), ("L", 2)):
            a.aim(t - 24, t + 8, h, lambda q, k=k: a.goc(q)[NECK] + [a.f(q) * (74 + 16 * np.sin(q * .8 + k)), -46 + 8 * np.cos(q * .8 + k)])
    spot = _land_spot(v, result, d, t)
    deep, mid, light = tones(col)

    def fx_(f, fx, w, q, i):
        for k in range(n):
            go = t - 12 - 4 * (n - 1 - k) + 0
            end = t + 2 * k
            if not go <= q < end + (12 if result == "dodge" else 0):
                continue
            u = (q - go) / max(1, end - go)
            p0 = a.at(go)[RH] + [d * 40, 20]
            c = p0 + (spot + [0, 24 * (k - (n - 1) / 2)] - p0) * u
            h = (46 + 58 * min(1, u)) * (1.35 if big else 1)
            for wide, cl, dx in ((19, deep, 0), (12, mid, 4), (5, (255, 255, 255), 9)):
                ts = np.linspace(-1.15, 1.15, 13)
                front = [w.p(c[0] + d * (h * .55 * np.cos(x) + dx), c[1] + h * np.sin(x)) for x in ts]
                rear = [w.p(c[0] + d * (h * .55 * np.cos(x) + dx - wide * np.cos(x * 1.36)), c[1] + h * np.sin(x)) for x in ts]
                poly(f, front + rear[::-1], cl)
            line(fx, np.array(w.p(c[0], c[1] - h * .7)) / 2, np.array(w.p(c[0], c[1] + h * .7)) / 2, tuple(.4 * x / 255 for x in col), 20 * w.z)
        return f

    S.post += [_gather(a, t - 24, t - 12, col, lambda q: a.at(q)[RH]) if kd != "iron_fan" else _wind(a, t, d), fx_]
    S.sfx += [(t - 12 - 4 * k, {"iron_fan": "swoosh", "zither": "zither"}.get(kd, "flute"), .8, 0) for k in range(n)]


# ── Hình vẽ dùng chung ──────────────────────────────────────────────────────
def _gather(a, t0, t1, col, at=None):
    """Khí tụ về đầu binh khí trước khi tung ra."""
    where = at or (lambda q: a.at(q)[RH] + [a.f(q) * 24, 24])

    def fx_(f, fx, w, q, i):
        if t0 < q < t1:
            u, o = (q - t0) / (t1 - t0), where(q)
            for k in range(16):
                r = RR[(k * 71 + int(t0)) % 6000]
                s = (r[0] + q * .06) % 1.
                R = 96 * (1 - s) + 8
                g = 6.28 * r[1] + q * .05
                p = np.array([o[0] + R * np.cos(g), o[1] + R * np.sin(g)])
                line(f, w.p(*p), w.p(*(o + (p - o) * .82)), tones(col)[2], (1 + 2.6 * s) * w.z)
            circ(f, w.p(*o), (5 + 15 * u) * w.z, tones(col)[2])
            circ(f, w.p(*o), (3 + 8 * u) * w.z, (255, 255, 255))
            circ(fx, np.array(w.p(*o)) / 2, 40 * u * w.z, tuple(.5 * k / 255 for k in col))
        return f
    return fx_


def _comet(top, go, t, spot, col, r, bend, paper):
    p0 = np.array(top(go), float)

    def at(q):
        if not go <= q < t:
            return None
        u = ((q - go) / (t - go)) ** 1.25
        return p0 + (spot - p0) * u + [0, bend * np.sin(np.pi * u)]

    def fx_(f, fx, w, q, i):
        o = at(q)
        if o is None:
            return f
        vfx.path(f, fx, w, q, at, r, col, 10, 1., "fire", 2)
        if paper:  # lá bùa vàng chữ đỏ, xoay trong gió
            g = np.array([np.cos(q * .5 + bend), np.sin(q * .5 + bend)])
            n, c, z = np.array([-g[1], g[0]]), np.array(w.p(*o)), w.z
            poly(f, [c + (g * x + n * y) * z for x, y in ((-30, -13), (30, -13), (30, 13), (-30, 13))], bgr(246, 214, 110))
            line(f, c - g * 20 * z, c + g * 20 * z, bgr(190, 30, 30), 4 * z)
            line(f, c - n * 8 * z, c + n * 8 * z, bgr(190, 30, 30), 3 * z)
        else:
            circ(f, w.p(*o), r * .42 * w.z, (255, 255, 255))
        return f
    return fx_


def _pop(t, spot, col, big, ground):
    def fx_(f, fx, w, q, i):
        if t <= q < t + 50:
            f = vfx.burst(f, fx, w, q, spot[0], spot[1], t, col, big)
        return f
    return fx_


def _ward(v, t, col):
    """Tấm chắn khí công dựng lên trước mặt."""
    def fx_(f, fx, w, q, i):
        s = q - t
        if not -9 <= s < 14:
            return f
        g = min(1, (s + 9) / 5) * min(1, (14 - s) / 6)
        c = v.at(q)[CHEST] + [v.f(q) * 74 * v.k, 0]
        ov = f.copy()
        pts = lambda k: [w.p(c[0] + v.f(q) * 34 * k * np.cos(x), c[1] + 118 * k * v.k * np.sin(x)) for x in np.linspace(0, 6.28, 28)]
        poly(ov, pts(1), tones(col)[1])
        cv2.addWeighted(ov, .34 * g, f, 1 - .34 * g, 0, f)
        cv2.polylines(f, [np.int32(pts(1))], True, tones(col)[2], max(1, int((3 + 5 * max(0, 1 - abs(s) / 5)) * w.z)), cv2.LINE_AA)
        return f
    return fx_


def _canopy(v, t):
    """Bảo tán bung ra làm khiên."""
    def fx_(f, fx, w, q, i):
        s = q - t
        if -7 <= s < 13:
            g = min(1, (s + 7) / 4) * min(1, (13 - s) / 5)
            p, d = np.array(w.p(*(v.at(q)[CHEST] - [v.f(q) * 40, 0]))), np.array([v.f(q), -.12])
            arms.draw(f, fx, "umbrella", p, p + d * 100, w.z * v.k * (.7 + .5 * g), v.f(q), q, 0, True)
        return f
    return fx_


def _jab(a, t, big):
    """Vệt đâm thẳng: mấy đường mảnh lao theo mũi."""
    def fx_(f, fx, w, q, i):
        s = q - t
        if -3 <= s < 5:
            h, tip = a.sword(t)
            d = U(tip - h)
            g = 1 - max(0, s) / 5
            for k in (-1, 0, 1):
                o = tip + np.array([-d[1], d[0]]) * 15 * k
                line(f, w.p(*(o - d * 150 * big * g)), w.p(*(o + d * (26 - 12 * abs(k)))), bgr(236, 248, 255), (5 - 2 * abs(k)) * g * w.z)
        return f
    return fx_


def _crack(a, v, t):
    """Đầu roi nổ đét một cái."""
    def fx_(f, fx, w, q, i):
        s = q - t
        if 0 <= s < 6:
            o = v.at(t)[CHEST] + [-a.f(t) * 20, 26]
            DR.star(f, fx, w, o[0], o[1], 76 * (1 - s / 7), bgr(255, 236, 190), .6)
        return f
    return fx_


def _wind(a, t, d):
    def fx_(f, fx, w, q, i):
        s = q - (t - 14)
        if 0 <= s < 18:
            for k in range(7):
                r = RR[(k * 53 + int(t)) % 6000]
                x = a.x(t - 14) + d * (60 + 34 * s * (.6 + .5 * r[0]))
                y = 70 + 210 * r[1]
                line(f, w.p(x, y), w.p(x - d * (70 + 60 * r[2]), y + 5), bgr(226, 246, 236), (3.2 * (1 - s / 18)) * w.z)
        return f
    return fx_
