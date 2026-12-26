"""Cảnh nhỏ do nhân vật diễn, chiếu trong lúc người kể chuyện đang nói: đối đầu, giao đấu, lên đường, ngự kiếm, thọ thương…"""
from pathlib import Path

import numpy as np

from .director import FOE, HONOR, ORDER, POSE, TEAM, WOUND, Director
from .motion import WALK_CYCLE
from .draw import TALL, bgr, circ, line, poly


HERO, DEVIL = "_xua", "_ma"  # người vô danh, dùng khi câu kể không nhắc ai trong phim
EXTRA = {
    HERO: ({"color": "#d6dae6", "cape": "#c89632", "hair": "top", "hair_color": "#20202c"}, "god_sword"),
    HERO + "2": ({"color": "#2a3a5c", "hat": True, "cape": "#e6e2d4"}, "spear"),
    HERO + "3": ({"color": "#7a3a2a", "beard": True, "cape": "#3a5a46"}, "great_blade"),
    DEVIL: ({"color": "#3c0c16", "hair": "fire", "cape": "#1c0c1e"}, "demon_sword"),
}
# loại cảnh -> (các bước diễn, khoảnh khắc đẹp nhất nên rơi vào đâu trong khoảng chiếu)
ACTS = {
    "heroes": ([{"type": "lineup"}], None),
    "faceoff": ([{"type": "faceoff"}], None),
    "journey": ([{"type": "journey"}], None),
    "fly": ([{"type": "fly"}], None),
    "mourn": ([{"type": "mourn"}], None),
    "stand": ([{"type": "stand"}], None),
    "duel": ([{"type": "fight", "length": "long"}], .92),
    "spell": ([{"type": "special", "result": "hit"}], .55),
    "power": ([{"type": "awaken"}], .5),
    "train": ([{"type": "train", "result": "hit"}], .6),
    "wounded": ([{"type": "hurt"}], .45),
}
PAIR = ("faceoff", "duel", "spell")


class Flashback(Director):
    """Đạo diễn thu gọn: không lời thoại, không lưu lại vết thương hay vũ khí."""

    def do_lineup(self, b):
        """Đứng thành hàng trước gió, máy quay lướt ngang."""
        xs = [a.x(0) for a in self.on.values()] or [0]
        for a in self.on.values():
            a.face = [(0, 1)]
            a.eye = [(0, "angry")]
        lo, hi = min(xs), max(xs)
        self._cam(self.t, "cat", lambda q: (lo + (hi - lo) * min(1, q / 190), 190, (1.55 if TALL else 1.75) - .0012 * min(q, 200)))
        self.t += 240

    def do_faceoff(self, b):
        a, v = self._pair(b)
        if a is None:
            return
        for x in (a, v):
            x.eye = [(0, "angry")]
            x.drawn = [[-9, 1e9, True]]
            self._hold(x.id, 1, "point")
        self._cam(self.t, "cat", lambda q: ((a.x(q) + v.x(q)) / 2, 175, (1.3 if TALL else 1.35) + .0016 * min(q, 200)))
        self.S.sfx.append((self.t + 4, "drum", .8, 0))
        self.t += 240

    def do_stand(self, b):
        """Đứng lặng nhìn về phía xa, máy quay tiến rất chậm."""
        people = list(self.on.values())
        for k, a in enumerate(people):
            a.xk, a.face = [(0, -170 * (len(people) - 1) + 340 * k)], [(0, 1)]
        self._cam(self.t, "cat", lambda q: (70 - .25 * min(q, 240), 190, (1.25 if TALL else 1.35) + .0016 * min(q, 240)))
        self.t += 240

    def do_journey(self, b):
        """Một hai người đi đường dài, máy quay đi theo."""
        for k, a in enumerate(self.on.values()):
            a.xk, a.face = [(0, -1100 - 190 * k)], [(0, 1)]
            a.hold = [(0, "back")]
            a.play(0, *WALK_CYCLE, 1.3, "loop", 1)
            a.move(0, 330, a.xk[0][1] + 2300 * a.k ** .5, "l")
            self._steps(0, 330, 13)
        lead = next(iter(self.on.values()))
        self._cam(self.t, "cat", lambda q: (lead.x(q) + 60, 190, (1.02 if TALL else 1.12) + .001 * q))
        self.t += 310

    def do_fly(self, b):
        """Ngự kiếm phi hành trên không."""
        for k, a in enumerate(self.on.values()):
            a.xk, a.face = [(0, -1500 - 260 * k)], [(0, 1)]
            a.act(-1 - 13 * k, ("ride", 0), *[(("ride_low", "ride")[n % 2], 44) for n in range(9)], bl=1)
            a.rides.append((-99, 1e9))
            a.move(0, 300, a.xk[0][1] + 3000, "l")
            a.fly += [(-9, 0, 330 + 90 * k, 330 + 90 * k, "")] + [(60 * n, 60 * n + 60, *((330, 392) if n % 2 else (392, 330)), "s") for n in range(6)]
            self.S.rides.append((a, 0, 1e9, 1e9))
        lead = next(iter(self.on.values()))
        self._cam(self.t, "cat", lambda q: (lead.x(q) + 70, 400, 1.0 if TALL else 1.15))
        self.S.sfx += [(16, "swoosh", 1., -.2), (80, "swoosh", .7, .2)]
        self.t += 290

    def do_mourn(self, b):
        """Quỳ trước mộ, cánh hoa rơi."""
        a = next(iter(self.on.values()))
        a.xk, a.face = [(0, -150)], [(0, 1)]
        a.act(0, ("kneel", 0), bl=1)
        a.eye, a.wpn = [(0, "closed")], [(0, None)]
        self.state[a.id] = "kneel"
        self.S.pre.append(_grave)
        self._cam(self.t, "cat", lambda q: (0, 130, (1.45 if TALL else 1.7) - .0014 * min(q, 240)))
        self.t += 250


def _grave(f, fx, v, q, i):
    p = lambda x, y: v.p(130 + x, y)
    stone, side, ink = bgr(150, 152, 164), bgr(104, 106, 122), bgr(66, 66, 82)
    poly(f, [p(-130, -16), p(130, -16), p(96, 26), p(-96, 26)], bgr(74, 60, 52))
    poly(f, [p(-50, 14), p(66, 14), p(66, 172), p(40, 204), p(-22, 204), p(-50, 172)], side)
    poly(f, [p(-58, 14), p(54, 14), p(54, 172), p(28, 204), p(-32, 204), p(-58, 172)], stone)
    for n in range(4):
        y = 166 - n * 32
        line(f, p(-16, y), p(14, y), ink, 6 * v.z)
        line(f, p(-1, y + 9), p(-1, y - 12), ink, 6 * v.z)
    for n in range(3):  # nhang khói
        x = -98 + 12 * n
        line(f, p(x, 6), p(x, 58), bgr(140, 40, 40), 3.4 * v.z)
        circ(f, p(x, 60), 4 * v.z, bgr(255, 140, 60))
        for m in range(8):
            h = (q * .010 + m / 8 + n * .1) % 1
            circ(f, p(x + 14 * np.sin(h * 7 + n), 64 + 190 * h), 5 * (1 - h) * v.z, bgr(214, 214, 224))
    from .draw import RR
    for n in range(26):  # cánh hoa rơi
        r = RR[(n * 27 + 5) % 6000]
        h = (q * .0052 * (.6 + r[1]) + r[0]) % 1
        c = np.array(v.p((r[2] - .5) * 900 + 110 * np.sin(h * 7 + n), 720 - 740 * h))
        e = np.array([np.cos(q * .05 + n), np.sin(q * .07 + n)]) * 8 * v.z
        poly(f, [c - e, c + [e[1] * .6, -e[0] * .6], c + e, c - [e[1] * .6, -e[0] * .6]], bgr(246, 176, 196))
    return f


def make(sign: str, who, target, place: str, key: str, chars: dict, weapons: dict, files: Path, cache, genre, length: int):
    """(cảnh nhỏ, khung bắt đầu chiếu, các tiếng động đã đổi mốc tính từ lúc bắt đầu chiếu)."""
    beats, best = ACTS[sign]
    state = {k: v for k, v in weapons.items() if not k.endswith((POSE, WOUND, HONOR)) and k not in (ORDER, TEAM)}
    team = [x for x in weapons.get(TEAM) or [] if x in chars] if sign not in ("wounded", "mourn") else []
    if who not in chars and target not in chars and team:  # không gọi tên ai thì đó là nhóm nhân vật của phim, không phải người lạ
        who = team[0]
        if sign in ("journey", "stand") and len(team) > 1:
            target = team[1]
    if who not in chars:
        who = DEVIL if sign in PAIR and target in chars and target + FOE not in weapons else HERO
    if sign in PAIR and (target not in chars or target == who):
        target = HERO if who + FOE in weapons or who == DEVIL else DEVIL
    people = [who] + [target] * bool(target and (target in chars or sign in PAIR) and target != who and sign not in ("power", "train", "wounded", "mourn"))
    if sign == "heroes":
        people = (people + [x for x in team if x not in people])[:4] if team else (people + [x for x in (HERO, HERO + "2", HERO + "3") if x not in people])[:3]
    cast = []
    for p in people:
        if p in chars:
            cast.append(chars[p])
        else:
            look, arm = EXTRA[p]
            cast.append({"id": p, "look": look})
            state[p] = arm
    if DEVIL in people:
        state[DEVIL + FOE] = 1
    scene = {"id": key, "background": place, "cast": people,
             "beats": [{"id": "x", "who": who, "target": target, **b} for b in beats] + [{"id": "y", "type": "wait", "seconds": 6}]}
    d = Flashback(scene, cast, state, {}, {}, files, False, cache, genre)
    if DEVIL in people and people[0] == DEVIL and len(people) > 1:
        d.foes.add(DEVIL)
    S = d.build()
    S.fin = 0
    start = S.real(15)
    if best is not None:
        start = max(S.real(4), S.real(d.marks["x"]) - int(best * length))
    end = start + length
    tones = [(t, n, g, p) for t, n, g, p in S.sfx if t > 0 and n not in ("rain", "fire", "waves", "wind", "drone")]
    tones += [(t, {"punch": "hit", "kick": "hit", "slash": "clang", "final": "boom"}[k], .8, 0) for t, k, *_ in S.HIT if k != "miss"]
    sounds = [(S.real(t) - start, n, g * .42, p) for t, n, g, p in tones if start <= S.real(t) < end - 6]
    return S, start, sounds
