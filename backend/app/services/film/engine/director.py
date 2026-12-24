"""Đạo diễn tự động: đọc các bước trong kịch bản (nói, đánh, bắn…) rồi dàn thành cảnh quay.

Thời gian tính theo khung truyện (30 khung/giây). Mỗi bước nhận mốc `self.t` và đẩy nó tới lúc bước kết thúc.
"""
import colorsys
import random
from pathlib import Path

import cv2
import numpy as np

from . import draw as D
from . import elements, moves
from .draw import RR, TALL, Ht, W, bgr, circ, line, poly
from .motion import CHEST, HEAD, HIP, LH, NECK, RF, RH, pose, ss
from .stage import NV, Canh, cape, scarf

SLASH = [("02_09", 50, 66, 82), ("02_09", 122, 132, 142), ("02_09", 184, 195, 206)]
PUNCH = [("144_20", 262, 276, 288, HIP), ("113_13", 46, 55, 64, NECK)]
KICK = [("135_07", 17, 30.5, 44, HEAD), ("135_11", 72, 84.5, 100, CHEST)]
BLADES = ("sword", "broken", "staff")
EYES = {"angry": "angry", "scared": "wide", "surprised": "wide", "sad": "normal", "calm": "normal", "normal": "normal"}
AWAKE = "*"  # hậu tố trong sổ vũ khí: người này đang mang hình thái nào
WALK, RUN = 10.0, 13.5  # quãng đường mỗi khung


def _rgb(value, fallback=(24, 28, 50)):
    try:
        v = str(value).lstrip("#")
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, TypeError):
        return fallback


def _shade(c, k):
    h, l, s = colorsys.rgb_to_hls(*[x / 255 for x in c])
    l = min(1, l * k + (.10 if k > 1 else 0))
    return tuple(int(255 * x) for x in colorsys.hls_to_rgb(h, l, s))


def actor_look(char: dict, files_dir: Path, dark: bool) -> dict:
    """Đổi hồ sơ nhân vật thành thông số vẽ."""
    L = char.get("look") or {}
    base = _rgb(L.get("color"))
    bright = sum(base) > 420
    look = {
        "scale": .62 if L.get("size") == "child" else 1.0,
        "color": bgr(*base), "color2": bgr(*_shade(base, .78 if bright else 1.45)),
        "hat": bool(L.get("hat")), "hair": None if L.get("hair") in (None, "none") else L["hair"],
        "hair_color": bgr(*_rgb(L.get("hair_color"), (222, 222, 230))), "beard": bool(L.get("beard")),
        "scarf": bgr(*_rgb(L.get("scarf"))) if L.get("scarf") else None,
        "cape": bgr(*_rgb(L.get("cape"))) if L.get("cape") else None,
        "eyes": "fire" if L.get("hair") == "fire" else "normal",
    }
    if dark:
        look["rim"] = bgr(120, 140, 190) if bright else bgr(190, 210, 255)
    mode = L.get("mode") or "design"
    if mode == "head" and L.get("head_image") and (files_dir / L["head_image"]).is_file():
        look["head_image"] = str(files_dir / L["head_image"])
        look["hair"] = "fire" if look["hair"] == "fire" else None
    if mode == "body" and L.get("body_image") and (files_dir / L["body_image"]).is_file():
        look.update(body_image=str(files_dir / L["body_image"]), joints=L.get("joints") or {}, scarf=None, hat=False,
                    faces={k: _file(files_dir, v) for k, v in (L.get("faces") or {}).items() if _file(files_dir, v)})
    normal = look.get("body_image") or look.get("head_image")
    shared = _file(files_dir, L.get("awake_image")) if normal else None
    look["forms"] = {}
    for m in L.get("forms") or []:
        el = m.get("element")
        col = bgr(*_rgb(m.get("color"), elements.COLORS.get(el, elements.COLORS["lightning"])))
        own = _file(files_dir, m.get("image")) if normal else None
        look["forms"][m["id"]] = elements.make(el, col, own or ((shared, normal, col) if shared else None), m.get("style"), _file(files_dir, m.get("icon")), m.get("move"))
    return look


def _file(folder: Path, name):
    return str(folder / name) if name and (folder / name).is_file() else None


def form_of(look: dict, form_id) -> dict:
    """Hình thái theo id; không rõ thì lấy cái đầu tiên của nhân vật, chưa đặt cái nào thì là lôi."""
    forms = look["forms"]
    return forms.get(form_id) or next(iter(forms.values()), elements.DEFAULT)


def next_weapons(weapons: dict, scene: dict) -> dict:
    """Vũ khí và dạng thức tỉnh của từng người sau khi hết cảnh (kiếm gãy thì các cảnh sau vẫn gãy)."""
    out = dict(weapons)
    for b in scene.get("beats") or []:
        who = b.get("who")
        if b.get("type") == "break_weapon" and out.get(who) in ("sword", "broken"):
            out[who] = "broken"
        elif b.get("type") == "get_weapon" and who:
            out[who] = b.get("weapon") or "none"
        elif b.get("type") == "awaken" and who:
            out[who + AWAKE] = b.get("form") or "awake"
        elif b.get("type") == "calm_down" and who:
            out.pop(who + AWAKE, None)
    return out


class Director:
    def __init__(self, scene: dict, characters: list[dict], weapons: dict, voices: dict, art: dict, files_dir: Path, subtitles=True):
        self.scene, self.weapons = scene, dict(weapons)
        key = "image" if "image" in art else scene.get("background") or "sunset"
        self.S = S = Canh(scene.get("id", "canh"), key, art)
        S.vd, S.env = {k: v[0] for k, v in voices.items()}, {k: v[1] for k, v in voices.items()}
        S.phude = subtitles
        self.rng = random.Random(scene.get("id", "") + str(len(scene.get("beats") or [])))
        dark = key in ("night", "harbor", "red") or bool(scene.get("rain"))
        self.cast = {c["id"]: c for c in characters}
        self.looks = {c["id"]: actor_look(c, files_dir, dark) for c in characters}
        self.on: dict[str, NV] = {}
        self.state: dict[str, str] = {}
        self.t = 14.0
        self.last_speaker, self.shot_no = None, 0
        S.rain = 1 if scene.get("rain") or key == "harbor" else 0
        self.marks: dict[str, float] = {}  # bước -> mốc đẹp nhất để làm khung truyện tranh
        self.limit = (-560, 690) if key == "harbor" else (-2000, 2000)

    # ── Tiện ích ────────────────────────────────────────────────────────────
    def build(self) -> Canh:
        S = self.S
        beats = [b for b in self.scene.get("beats") or [] if isinstance(b, dict)]
        first: dict[str, str] = {}
        for b in beats:
            for who in (b.get("who"), b.get("target"), b.get("to")):
                if who in self.cast:
                    first.setdefault(who, "enter" if b.get("type") == "enter" and who == b.get("who") else "stay")
        for who in self.scene.get("cast") or []:
            if who in self.cast:
                first.setdefault(who, "stay")
        stay = [w for w, how in first.items() if how == "stay"][:5]
        slots = {1: [-60], 2: [-260, 260], 3: [-400, 20, 400], 4: [-540, -180, 180, 540], 5: [-640, -320, 0, 320, 640]}.get(len(stay), [])
        if TALL:  # khổ dọc hẹp: đứng gần nhau hơn
            slots = [x * (.8 if len(stay) <= 2 else .62) for x in slots]
        shift = 120 if self.limit[0] == -560 and len(stay) <= 2 else 0
        for who, x in zip(stay, slots):
            self._spawn(who, max(self.limit[0], min(self.limit[1], x + shift)), 1 if x < 0 else -1, 0)
        self._cam_wide(0, cut=True)
        if self.scene.get("caption"):
            S.txt.append((10, 100, self.scene["caption"].upper(), 470 if TALL else 250, 64, (255, 244, 222)))
            self.t = 40
        if self.scene.get("prop") == "burning_temple":
            S.pre.append(burning_temple)
            S.sfx.append((0, "fire", .8, -.3))
        S.sfx.append((0, {"sunset": "waves", "dawn": "waves", "night": "waves", "harbor": "waves"}.get(S.nen, "wind"), .6, 0))
        if S.rain:
            S.sfx.append((0, "rain", .8, 0))
        for b in beats:
            handler = getattr(self, "do_" + str(b.get("type")), None)
            if handler:
                start, hits, cams = self.t, len(S.HIT), len(S.cams)
                handler(b)
                self._mark(b, start, hits, cams)
        S.end = max(self.t + 14, 50)
        S.bar = S.bar or [(0, 1)]
        S.cams.sort(key=lambda c: c[0])
        S.xong()
        for a in S.nv:
            if a.look.get("scarf"):
                a.P = scarf(a, S.CLK)
            if a.look.get("cape"):
                a.cape = cape(a, S.CLK)
        return S

    def _mark(self, b, start, hits, cams):
        kind, end = b.get("type"), self.t
        if end <= start:
            return
        q = start + (end - start) * {"say": .5, "narrate": .5, "enter": .8, "leave": .35, "fall": .75, "get_up": .85, "kneel": .85}.get(kind, .6)
        if kind in ("fight", "finish") and len(self.S.HIT) > hits:
            q = self.S.HIT[-1][0] + (.3 if kind == "fight" else 11)
        elif kind == "special":
            q = end - 46 - 22
        elif kind == "shoot" and self.S.shots:
            q = self.S.shots[-1][0] + .6
        elif kind == "break_weapon":
            q = start + 19
        elif kind == "awaken":
            q = self.peak
        self.marks[b["id"]] = q

    def _spawn(self, who, x, face, t):
        a = NV(who, x, face, self.looks[who], self._weapon_key(self.weapons.get(who)))
        a.awake = [(0, form_of(a.look, self.weapons[who + AWAKE]) if who + AWAKE in self.weapons else None)]
        if t > 0:
            a.vis = [(0, 0), (t, 1)]
        self.S.add(a)
        self.on[who] = a
        self.state[who] = "stand"
        self._idle(who, 0 if t <= 0 else t, 1)
        return a

    @staticmethod
    def _weapon_key(w):
        return None if w in (None, "", "none") else w

    def _idle(self, who, t, bl=9):
        a = self.on[who]
        if self.state[who] != "stand":
            return
        if self.weapons.get(who) in BLADES:
            a.play(t, "02_09", 238, 250, .25, "pp", bl)
        else:
            a.play(t, "111_19", 120, 150, .3, "pp", bl)

    def _face(self, a, b, t):
        f = 1 if b.x(t) >= a.x(t) else -1
        if a.f(t) != f and self.state[a.id] == "stand":
            a.face.append((t, f))
            a.face.sort(key=lambda k: k[0])

    def _other(self, who, prefer=None):
        if prefer in self.on and prefer != who:
            return prefer
        me = self.on.get(who)
        rest = [k for k in self.on if k != who]
        if not rest or me is None:
            return rest[0] if rest else None
        return min(rest, key=lambda k: abs(self.on[k].x(self.t) - me.x(self.t)))

    def _need(self, who):
        """Người được nhắc tới mà chưa có mặt thì cho bước vào luôn."""
        if who in self.on:
            if self.state[who] != "stand":
                self.do_get_up({"who": who})
            return self.on[who]
        if who not in self.cast:
            return None
        self.do_enter({"who": who, "side": "right" if len(self.on) % 2 else "left"})
        return self.on[who]

    def _pair(self, b):
        a = self._need(b.get("who"))
        other = b.get("target") if b.get("target") in self.cast and b.get("target") != b.get("who") else self._other(b.get("who"))
        v = self._need(other) if other else None
        return (a, v) if a is not None and v is not None and a is not v else (None, None)

    def _cam(self, t, how, fn):
        if self.S.cams and t <= self.S.cams[-1][0]:
            t = self.S.cams[-1][0] + .01
        self.S.cams.append((t, how, fn))

    def _cam_wide(self, t, cut=True, zoom=0.0):
        people = list(self.on.values())

        far = .8 if self.scene.get("prop") == "burning_temple" else 1  # lùi ra cho thấy ngôi chùa

        def view(q, people=tuple(people), t0=t):
            xs = [p.x(q) for p in people if p.vis[-1][1] or q < p.vis[-1][0]] or [0]
            lo, hi = min(xs), max(xs)
            return (lo + hi) / 2 - (170 if far < 1 else 0), 172, float(np.clip(960 / (hi - lo + 350), .55, 1.35) if TALL else np.clip(1500 / (hi - lo + 640), .72, 1.35)) * far + zoom + .0006 * min(q - t0, 300)

        self._cam(t, "cat" if cut else .12, view)

    def _cam_fight(self, t, a, b, cut=True):
        self._cam(t, "cat" if cut else .17, lambda q: ((a.x(q) + b.x(q)) / 2, 160, np.clip(860 / (abs(a.x(q) - b.x(q)) + 340), .6, 1.6) if TALL else np.clip(1180 / (abs(a.x(q) - b.x(q)) + 430), .8, 1.6)))

    def _cam_close(self, t, a, zoom=1.95, dy=0):
        low = self.state.get(a.id) != "stand"
        y = (95 if low else 205 * a.k + (30 if a.k < 1 else 0)) + dy
        self._cam(t, "cat", lambda q: (a.x(q) + a.f(q) * 58, y, zoom + .0020 * min(q - t, 400)))

    def _steps(self, t0, t1, every, pan=0.0):
        t = t0 + 6
        while t < t1:
            self.S.sfx.append((t, "step", .5, pan))
            t += every

    def _travel(self, a, t, x, run=False):
        x = max(self.limit[0], min(self.limit[1], x)) if a.vis[-1][1] else x
        gap = abs(x - a.x(t))
        n = max(8, gap / ((RUN if run else WALK) * a.k ** .5))
        a.face.append((t, 1 if x >= a.x(t) else -1))
        a.play(t, *(("49_04", 2, 36, 1.35, "loop", 6) if run else ("02_01", 2, 34, 1.3, "loop", 6)))
        a.move(t, t + n, x, "l")
        self._steps(t, t + n, 9 if run else 13, float(np.clip(x / 1500, -.4, .4)))
        return t + n

    def _strike(self, t, at, vic, clip, a, imp, b, v, joint, gap=0, lead=None, tgt=CHEST):
        """`at` ra đòn sao cho khớp `joint` chạm `vic` đúng lúc t."""
        T = t - (imp - a) / v
        at.play(T, clip, a, b, v, bl=4)
        d = at.f(t)
        reach = pose(clip, imp)[joint][0] * at.k
        start = t - (lead or (imp - a) / v)
        x0, x1 = at.x(start), vic.at(t)[tgt, 0] - d * (reach + gap)
        at.move(start, t, x1)
        if abs(x1 - x0) > 220:
            self.S.gh.append((at, start, t, (150, 200, 240)))

    def _bars(self, on):
        if not self.S.bar or self.S.bar[-1][1] != on:
            self.S.bar.append((self.t, on))

    # ── Lời thoại ───────────────────────────────────────────────────────────
    def do_say(self, b):
        S, who, text = self.S, b.get("who"), (b.get("text") or "").strip()
        if not text:
            return
        t = self.t
        a = self.on.get(who)
        if a is None:  # tiếng người không có mặt trong cảnh
            self.t = S.noi(t + 4, b["id"], who, text) + 10
            return
        self._bars(1)
        o = self._other(who, b.get("to"))
        if o:
            self._face(a, self.on[o], t)
            self._face(self.on[o], a, t + 6)
            self._idle(o, t, 10)
        self._idle(who, t, 10)
        emo = b.get("emotion") or "normal"
        a.eye.append((t, EYES.get(emo, "normal")))
        a.mood.append((t, emo))
        if self.last_speaker == who:
            self._cam_close(t, a, 2.45)
        elif o and self.shot_no % 4 == 3:
            self._cam_wide(t, True, .25)
        else:
            self._cam_close(t, a)
        self.last_speaker, self.shot_no = who, self.shot_no + 1
        end = S.noi(t + 8, b["id"], who, text)
        if self.state[who] == "stand":
            if emo == "angry" and o:
                other = self.on[o]
                a.aim(t + 12, min(end, t + 60), "L", lambda q, other=other: other.at(q)[NECK])
                a.hits.append((t + 8, -9, 40))
            elif emo in ("scared", "surprised"):
                a.move(t + 4, t + 16, a.x(t) - a.f(t) * 34, "out")
            elif self.rng.random() < .5:  # khoa tay nhẹ cho đỡ đứng im
                f = a.f(t)
                a.aim(t + 14, min(end, t + 52), "L", lambda q, a=a, f=f: a.goc(q)[CHEST] + [f * 90, 6 + 10 * np.sin(q / 5)])
        a.eye.append((end + 6, "normal"))
        a.mood.append((end + 6, "normal"))
        self.t = end + 11

    def do_narrate(self, b):
        text = (b.get("text") or "").strip()
        if text:
            self._cam_wide(self.t, True)
            self.last_speaker = None
            self.t = self.S.noi(self.t + 6, b["id"], "NARR", text) + 12

    def do_wait(self, b):
        self._cam_wide(self.t, True, .12)
        self.t += 30 * float(np.clip(b.get("seconds") or 1.2, .3, 6))

    # ── Đi lại ──────────────────────────────────────────────────────────────
    def do_enter(self, b):
        who = b.get("who")
        if who not in self.cast or who in self.on:
            return
        side = -1 if b.get("side") != "right" else 1
        xs = [a.x(self.t) for a in self.on.values()]
        x = side * 230 if not xs else (min(xs) - 480 if side < 0 else max(xs) + 480)
        x = max(self.limit[0], min(self.limit[1], x))
        a = self._spawn(who, x + side * (900 if self.limit[1] > 900 else 620), -side, self.t)
        self._cam_wide(self.t, True)
        cam_x = (min(xs + [x]) + max(xs + [x])) / 2
        self.S.cams[-1] = (self.S.cams[-1][0], "cat", lambda q, c=cam_x, t0=self.t: (c, 172, .86 + .0006 * (q - t0)))
        end = self._travel(a, self.t, x, bool(b.get("run")))
        self._idle(who, end, 8)
        o = self._other(who)
        if o:
            self._face(a, self.on[o], end + 1)
            self._face(self.on[o], a, self.t + 10)
        self.t = end + 8

    def do_leave(self, b):
        a = self.on.get(b.get("who"))
        if a is None:
            return
        if self.state[a.id] != "stand":
            self.do_get_up({"who": a.id})
        side = -1 if b.get("side") != "right" else 1
        self._cam_wide(self.t, True)
        c = self.S.cams[-1][2](self.t)
        self.S.cams[-1] = (self.S.cams[-1][0], "cat", lambda q, c=c: c)
        a.vis.append((1e9, 0))
        end = self._travel(a, self.t, a.x(self.t) + side * 1500, bool(b.get("run")))
        a.vis[-1] = (end, 0)
        del self.on[a.id]
        self.t += (end - self.t) * .7

    # ── Đánh nhau ───────────────────────────────────────────────────────────
    def _attack(self, t, a, v, result, big=False):
        S, rng = self.S, self.rng
        blade = self.weapons.get(a.id) in BLADES
        self._face(a, v, t - 12)
        self._face(v, a, t - 11)
        if result == "dodge":
            v.play(t - 7, "77_09", 55, 64, 1.4, bl=4)
            v.move(t - 7, t + 4, v.x(t) + a.f(t) * 60, "out")
        elif result == "block":
            v.play(t - 6, "02_09", 60, 72, 1.3, bl=4)
        if blade and not big:
            c, x, i, y = rng.choice(SLASH)
            self._strike(t, a, v, c, x, i, y, 1.6, RH, gap=20 if result == "hit" else 50)
            joint, kind = RH, "slash"
        else:
            c, x, i, y, tgt = rng.choice(KICK if big or rng.random() < .4 else PUNCH)
            joint, kind = (RF, "kick") if c.startswith("135") else (RH, "punch")
            self._strike(t, a, v, c, x, i, y, 1.35, joint, gap=-4 if result == "hit" else 24, tgt=tgt)
        if result == "hit":
            S.hit(t, kind, a, v, joint, 42 if big else 26, 26 if big else 16)
            back = a.f(t) * (400 if big else 76)
            v.play(t - 1, "02_08", 60, 84, 1.0, bl=3)
            if big:
                v.play(t + 3, "02_09", 160, 178, 1.1, bl=7)
                v.yk.append((t, t + 14, 45))
                S.dust.append((t + 11, v.x(t) + back * .9, 12, 90, 38, a.f(t) * 100))
            v.move(t, t + (22 if big else 9), max(self.limit[0], min(self.limit[1], v.x(t) + back)), "out")
        else:
            S.HIT.append((t, "miss", a, v, joint))
            if result == "block":
                p = (a.at(t)[RH] + v.at(t)[RH]) / 2
                S.sfx.append((t, "clang", .85, 0))
                S.shk.append((t, 9))
                S.stop.append((t, 2))
                S.post.append(_spark(t, p[0], p[1], (170, 230, 255)))

    def do_fight(self, b):
        a, v = self._pair(b)  # a = người thắng hiệp này
        if a is None:
            return
        S, rng, t0 = self.S, self.rng, self.t
        self._bars(0)
        self._cam_wide(t0, True)
        for c, o in ((a, v), (v, a)):
            c.eye.append((t0, "angry"))
            self._face(c, o, t0)
            c.play(t0 + 4, "49_04", 2, 36, 1.35, "loop", 6)
        gap = v.x(t0) - a.x(t0)
        mid, half = (a.x(t0) + v.x(t0)) / 2, 125 * np.sign(gap or 1)
        n = float(np.clip((abs(gap) - 250) / 2 / 13, 8, 34))
        a.move(t0 + 4, t0 + 4 + n, mid - half, "in")
        v.move(t0 + 4, t0 + 4 + n, mid + half, "in")
        self._steps(t0 + 4, t0 + 4 + n, 7)
        self._cam_fight(t0 + 4 + n * .6, a, v, False)
        t, rounds = t0 + 22 + n, 10 if b.get("length") == "long" else 5
        for k in range(rounds):
            last = k == rounds - 1
            hitter, other = (a, v) if last or k == rounds - 2 else rng.choice([(a, v), (v, a)]) if k else (v, a)
            both = self.weapons.get(a.id) in BLADES and self.weapons.get(v.id) in BLADES
            if last or k == rounds - 2:
                result = "hit"
            else:
                result = rng.choice(["dodge", "block" if both else "dodge", "hit"])
            self._attack(t, hitter, other, result, big=last)
            if last:
                S.slow.append((t - 9, t, .5))
            t += 17 if result == "hit" else 15
        end = t + 26
        for c in (a, v):
            c.hot.append((t0 + 2, end))
            c.eye.append((end, "normal"))
            self._idle(c.id, end - 6 if c is v else t + 4, 12)
            self._face(c, v if c is a else a, end - 4)
        self.last_speaker = None
        self.t = end + 6

    # ── Bắn súng ────────────────────────────────────────────────────────────
    def do_shoot(self, b):
        a, v = self._pair(b)
        if a is None:
            return
        S, t = self.S, self.t
        self._bars(0)
        self._face(a, v, t)
        self._face(v, a, t)
        old = self.weapons.get(a.id)
        if abs(a.x(t) - v.x(t)) < 560:  # đứng gần quá thì lộn ra xa
            self._cam_fight(t, a, v)
            x = a.x(t) - a.f(t) * 620
            if not self.limit[0] <= x <= self.limit[1]:
                x = max(self.limit[0], min(self.limit[1], x))
            a.play(t, "87_03", 31, 56, .95, bl=5)
            a.move(t, t + 28, x, "out")
            a.yk.append((t + 3, t + 26, 90))
            S.sfx += [(t + 4, "swoosh", .7, 0), (t + 27, "fall", .4, 0)]
            t += 34
        self._idle(a.id, t, 6)
        if self.weapons.get(a.id) not in BLADES:
            a.play(t, "111_19", 120, 150, .3, "pp", 6)
        a.wpn.append((t + 6, "guns"))
        S.flash.append((t + 6, 3, (255, 170, 90)))
        S.sfx += [(t + 6, "cock", .9, 0), (t + 20, "cock", .9, 0)]
        self._cam_close(t, a, 1.75)
        a.eye.append((t, "angry"))
        chest = lambda q: v.at(q)[NECK] + [0, -10]
        a.aim(t + 10, 1e9, "R", chest)
        a.aim(t + 16, 1e9, "L", lambda q: chest(q) + [0, 26])
        aims = a.aims[-2:]
        shots = int(np.clip(b.get("shots") or 5, 1, 10))
        result = b.get("result") or "miss"
        blade = self.weapons.get(v.id) in BLADES
        self._cam_wide(t + 36, True, .05)
        t0, x0 = t + 54, v.x(t)
        toward = 1 if a.x(t) > x0 else -1
        v.eye.append((t + 30, "angry"))
        fire: list[tuple] = []
        for k in range(shots):
            ta = t0 + k * 14
            fatal = result == "hit" and k == shots - 1
            if fatal:
                fire.append((ta, v.at(ta)[CHEST], "im"))
            elif blade:
                c, x, i, y = SLASH[k % 3]
                v.play(ta - (i - x) / 1.75, c, x, y, 1.75, bl=3)
                v.move(ta - 8, ta + 3, x0 + toward * 32 * (k + 1), "s")
                S.sfx.append((ta, "clang" if k % 2 else "slash", .75, 0))
                fire.append((ta, None, "cat" if k % 2 else "bat"))
            else:
                if k % 3 == 0:
                    v.play(ta - 9, "90_34", 80, 128, 1.9, bl=3)
                    x0 -= toward * 150
                    v.move(ta - 9, ta + 14, max(self.limit[0], min(self.limit[1], x0)), "out")
                    S.sfx.append((ta - 8, "cloth", .6, 0))
                elif k % 3 == 2:
                    v.play(ta - 8, "77_09", 55, 64, 1.3, bl=4)
                fire.append((ta, [v.x(ta) + toward * (60 + 40 * (k % 3)), 8], "dat"))
        v.hot.append((t, t0 + shots * 14 + 8))
        for k, (ta, tgt, out) in enumerate(fire):
            if tgt is None:
                tgt = [v.x(ta) + toward * 98, 178 * v.k + (12 if k % 2 else -10)]
            slow = shots > 2 and k == shots - 2 and blade
            S.ban(ta, a, "RL"[k % 2], tgt, out, 46 if slow else 78)
            if slow:
                S.slow.append((ta - 14, ta + 5, .4))
        end = t0 + (shots - 1) * 14 + 16
        for am in aims:
            am[1] = end + 4
        if result == "hit":
            ta = fire[-1][0]
            S.HIT.append((ta, "slash", a, v, RH))
            S.stop.append((ta, 6))
            S.shk.append((ta, 22))
            self._knock_down(v, ta, toward)
            end = ta + 40
        else:
            self._idle(v.id, end - 4, 10)
        a.wpn.append((end + 10, self._weapon_key(old)))
        for c in (a, v):
            c.eye.append((end, "normal"))
        self._idle(a.id, end + 8, 10)
        self.last_speaker = None
        self.t = end + 12

    def _knock_down(self, v, t, toward, far=280):
        S = self.S
        v.play(t, "90_12", 119, 158, .95, bl=3)
        x = max(self.limit[0], min(self.limit[1], v.x(t) - toward * far))
        v.face.append((t, toward))
        v.face.sort(key=lambda k: k[0])
        v.move(t, t + 30, x, "out")
        v.yk.append((t, t + 24, 50))
        S.dust.append((t + 26, x, 20, 170, 50, 0))
        S.sfx += [(t, "hit", .9, 0), (t + 26, "fall", 1., 0)]
        v.eye.append((t + 18, "closed"))
        v.eye.append((t + 46, "normal"))
        self.state[v.id] = "down"

    # ── Tung chiêu ──────────────────────────────────────────────────────────
    def do_special(self, b):
        a, v = self._pair(b)
        if a is None:
            return
        S, t = self.S, self.t
        self._bars(0)
        self._face(a, v, t)
        self._face(v, a, t)
        gap = abs(a.x(t) - v.x(t))
        room = 540 if TALL else 660
        if gap < room - 40:
            back = room - gap
            v.move(t, t + 16, max(self.limit[0], min(self.limit[1], v.x(t) + a.f(t) * back)), "out")
            v.play(t, "02_09", 160, 182, .75, bl=8)
        fire = self.looks[a.id]["hair"] == "fire"
        own = a.look["forms"].get(b.get("form"))  # chiêu chọn riêng cho bước này, không cần đổi hình thái
        form = own or (form_of(a.look, self.weapons[a.id + AWAKE]) if a.id + AWAKE in self.weapons else None)
        move = form["move"] if form else "beam"
        cols = elements.tones(form["col"]) if form else (bgr(226, 60, 30), bgr(255, 170, 40), bgr(255, 250, 214)) if fire else (bgr(40, 130, 240), bgr(120, 220, 255), bgr(255, 255, 255))
        light = cols[2][::-1]
        a.eye.append((t, "angry"))
        v.eye.append((t, "wide"))
        c0 = t + 4
        c1, c2 = c0 + 46, c0 + 96
        a.play(c0, "90_12", 77, 94, .65, bl=7)
        a.play(c1 - 6, "113_13", 46, 57, 1.4)
        blade = self.weapons.get(v.id) in BLADES
        blocked = b.get("result") == "block"
        if blocked and blade:
            v.play(c1 - 5, "02_09", 184, 197, 1.4, bl=4)
            v.play(c1 + 8, "02_09", 195, 196, .02, bl=4)
            v.hot.append((c0, c2 + 10))
        elif blocked and move == "beam":
            v.play(c1 - 4, "87_03", 31, 56, .62, bl=5)
            v.yk.append((c1 - 2, c2 - 8, 250))
        S.dim.append((c0, c2, .45))
        if move == "beam":
            S.shk += [(c1, 18)] + [(c1 + k * 6, 8) for k in range(1, 9)]
            S.sfx += [(c0, "charge", .9, 0), (c1, "beam", 1., 0), (c2 - 2, "boom", .8, 0)]
            if form:
                S.sfx += [(c1, form["sound"], .8, 0), (c1 + 24, form["sound"], .5, 0)]
            S.post.append(_beam(a, v, c0, c1, c2, cols, blocked and blade, fire, form))
        else:
            moves.prepare(S, a, v, move, form, c0, c1, c2, blocked, a.f(c0 + 1))
            S.post.append(moves.paint(move, a, v, form, c0, c1, c2, blocked))
        self._cam_close(t, a, 1.45, -5)
        self._cam_wide(c1 - 7, True, .05)
        S.flash.append((c2 - 2, 8, light if form else (255, 240, 214) if fire else (220, 240, 255)))
        if not blocked:
            S.shk.append((c2, 40))
            self._knock_down(v, c2, -a.f(t), 340)
            S.dust.append((c2, v.x(c2), 34, 420, 120, 0))
        else:
            self._idle(v.id, c2 + 8, 10)
        self._idle(a.id, c2 + 6, 12)
        for c in (a, v):
            c.eye.append((c2 + 50, "normal"))
        self.last_speaker = None
        self.t = c2 + 46

    def do_finish(self, b):
        """Đòn quyết định: có kiếm thì lướt qua một nhát, tay không thì đá bay."""
        a, v = self._pair(b)
        if a is None:
            return
        S, t = self.S, self.t
        self._bars(0)
        self._face(a, v, t)
        self._face(v, a, t)
        a.eye.append((t, "angry"))
        self._cam_wide(t, True)
        S.sfx.append((t + 4, "drum", .6, 0))
        d = a.f(t)
        if self.weapons.get(a.id) in BLADES:
            a.play(t, "02_09", 160, 182, .75, bl=8)
            go = t + 30
            hitline = go + 6
            far = max(self.limit[0], min(self.limit[1], v.x(t) + d * 300))
            a.play(go - 4, "49_04", 10, 30, 1.6, bl=4)
            a.play(hitline - 3, "02_09", 56, 66, 2.2, bl=3)
            a.move(go - 2, hitline + 2, far, "in")
            a.play(hitline + 4, "02_09", 66, 69, .2, "pp", 3)
            S.gh.append((a, go - 2, hitline + 6, (96, 190, 240)))
            S.sfx += [(go - 2, "swoosh", 1., 0), (hitline, "slash", 1., 0)]
            x0, x1 = a.x(t), far
            S.post.append(_cut_line(hitline, min(x0, x1), max(x0, x1)))
            F = hitline + 38
            a.hot.append((t, F + 24))
            S.HIT.append((F, "final", a, v, RH))
            S.stop.append((F, 10))
            S.shk.append((F, 34))
            v.play(F, "02_08", 60, 70, .6, bl=4)
            fall_at, toward = F + 6, -d
        else:
            F = t + 34
            self._strike(F, a, v, "75_16", 45, 61, 65, .9, RF, gap=-6, lead=17)
            a.yk.append((F - 14, F + 10, 12))
            S.slow.append((F - 13, F, .42))
            S.HIT.append((F, "final", a, v, RF))
            S.stop.append((F, 10))
            S.shk.append((F, 36))
            S.sfx.append((F - 14, "swoosh", .9, 0))
            a.play(F + 6, "75_16", 65, 72, .8)
            fall_at, toward = F + 1, -d
        self._knock_down(v, fall_at, toward, -30 if self.weapons.get(a.id) in BLADES else 460)
        self._idle(a.id, F + 30, 14)
        self._cam_fight(F + 14, a, v, False)
        a.eye.append((F + 40, "normal"))
        self.last_speaker = None
        self.t = F + 62

    # ── Tình trạng ──────────────────────────────────────────────────────────
    def do_fall(self, b):
        a = self.on.get(b.get("who")) or self._need(b.get("who"))
        if a and self.state[a.id] == "stand":
            self._cam_wide(self.t, True)
            self._knock_down(a, self.t + 6, a.f(self.t), 120)
            self.t += 46

    def do_kneel(self, b):
        a = self._need(b.get("who"))
        if a:
            self._cam_close(self.t, a, 1.5, -40)
            a.play(self.t + 4, "140_01", 101, 104, .1, "pp", 16)
            self.S.sfx.append((self.t + 14, "fall", .5, 0))
            self.state[a.id] = "kneel"
            self.t += 34

    def do_get_up(self, b):
        a = self.on.get(b.get("who"))
        if a is None or self.state[a.id] == "stand":
            return
        t = self.t
        self._cam_close(t, a, 1.5, 0)
        if self.state[a.id] == "down":
            a.play(t, "140_01", 52, 144, 1.7, bl=10)
            n = 54
        else:
            a.play(t, "140_01", 102, 144, 1.6, bl=8)
            n = 26
        self.S.sfx.append((t + 8, "cloth", .6, 0))
        self.state[a.id] = "stand"
        near = self._other(a.id)
        if near and abs(self.on[near].x(t) - a.x(t)) < 300:  # đứng dậy thì lùi ra, khỏi chồng lên nhau
            side = 1 if a.x(t) >= self.on[near].x(t) else -1
            x = self.on[near].x(t) + side * 330
            if not self.limit[0] <= x <= self.limit[1]:
                x = self.on[near].x(t) - side * 330
            a.move(t + n * .55, t + n + 8, x)
        self._idle(a.id, t + n, 10)
        o = self._other(a.id)
        if o:
            self._face(a, self.on[o], t + n)
        self.t = t + n + 6

    def do_break_weapon(self, b):
        a = self._need(b.get("who"))
        if a is None or self.weapons.get(a.id) not in ("sword", "broken"):
            return
        S, t = self.S, self.t
        self._cam_close(t, a, 1.9, -10)
        a.play(t, "02_09", 50, 82, .9, bl=5)
        a.hot.append((t, t + 40))
        k = t + 17
        a.wpn.append((k, "broken"))
        self.weapons[a.id] = "broken"
        a.eye += [(k, "wide"), (k + 40, "normal")]
        p, q = a.sword(k - .5)
        S.post.append(_spark(k, q[0], q[1], (255, 220, 130), 34))
        S.mid.append(_blade_tip(k, q.copy(), a.f(k)))
        S.flash.append((k, 5, (255, 255, 255)))
        S.stop.append((k, 7))
        S.shk.append((k, 26))
        S.slow.append((k - 10, k + 4, .45))
        S.sfx.append((k, "break", 1., 0))
        self._idle(a.id, t + 46, 10)
        self.t = t + 54

    def do_awaken(self, b):
        """Gồng tụ lực -> bung sức mạnh theo hệ -> hiện hình thái. Đang thức tỉnh sẵn thì chỉ đổi hình thái, nhanh hơn."""
        a = self._need(b.get("who"))
        if a is None:
            return
        S, t = self.S, self.t
        quick = a.id + AWAKE in self.weapons
        form = form_of(a.look, b.get("form"))
        light = elements.tones(form["col"])[2][::-1]
        c0, c1 = t + 4, t + (24 if quick else 50)
        self.peak = c1 + 12
        self._bars(0)
        self._cam_close(t, a, 1.55, -30)
        a.play(c0, "90_12", 77, 94, .65, bl=7)
        a.eye += [(t, "closed"), (c1, "angry"), (c1 + 60, "normal")]
        S.dim.append((c0, c1 + 34, .5))
        S.sfx += [(c0, "charge", .9, 0), (c1 - 2, form["sound"], 1., 0), (c1, "boom", .5 if quick else .8, 0)]
        S.shk += [(c0 + k * 8, 4) for k in range(2 if quick else 5)] + [(c1, 16 if quick else 34)]
        S.post.append(_burst(a, c0, c1, form))
        S.flash.append((c1, 6 if quick else 9, light))
        S.dust.append((c1 + 1, a.x(c1), 20, 300, 80, 0))
        a.awake.append((c1, form))
        self.weapons[a.id + AWAKE] = b.get("form") or "awake"
        self._cam_wide(c1 + 1, True, .3)
        for who, o in self.on.items():
            if o is not a:
                o.eye += [(c0, "wide"), (c1 + 50, "normal")]
                if self.state[who] == "stand" and abs(o.x(c1) - a.x(c1)) < 420:
                    x = o.x(c1) + (60 if o.x(c1) >= a.x(c1) else -60)
                    o.move(c1, c1 + 14, max(self.limit[0], min(self.limit[1], x)), "out")
        self._idle(a.id, c1 + 26, 12)
        self.last_speaker = None
        self.t = c1 + (40 if quick else 56)

    def do_calm_down(self, b):
        a = self._need(b.get("who"))
        if a is None or a.id + AWAKE not in self.weapons:
            return
        t = self.t
        self._cam_close(t, a, 1.6, -20)
        a.eye += [(t, "closed"), (t + 34, "normal")]
        self.S.flash.append((t + 18, 6, (225, 248, 255)))
        self.S.sfx.append((t + 18, "cloth", .6, 0))
        a.awake.append((t + 18, None))
        self.weapons.pop(a.id + AWAKE)
        self.t = t + 42

    def do_get_weapon(self, b):
        a = self._need(b.get("who"))
        if a is None:
            return
        w = b.get("weapon") or "none"
        t = self.t
        self._cam_close(t, a, 1.7)
        a.aim(t + 6, t + 34, "R", lambda q, a=a, f=a.f(t): a.goc(q)[NECK] + [f * 60, 80])
        a.hot.append((t + 6, t + 36))
        a.wpn.append((t + 14, self._weapon_key(w)))
        self.weapons[a.id] = w
        if w != "none":
            self.S.flash.append((t + 14, 4, (220, 240, 255)))
            self.S.sfx.append((t + 14, "clang" if w in BLADES else "cock", .6, 0))
        self._idle(a.id, t + 38, 8)
        self.t = t + 46


# ── Hiệu ứng gắn vào cảnh ───────────────────────────────────────────────────
def _spark(t0, x, y, col, n=20):
    def fx_(f, fx, v, q, i):
        a = q - t0
        if 0 <= a < 6:
            D.star(f, fx, v, x, y, 96 * (1 - a / 7), bgr(*col), .4)
        D.sparks(f, fx, v, q, x, y, t0, n, bgr(*col), 17, int(t0) % 90, 17)
        return f
    return fx_


def _burst(a, c0, c1, form):
    """Sức mạnh tụ vào người, rồi bung ra cùng vòng xung kích."""
    col = form["col"]

    def fx_(f, fx, v, q, i):
        if not c0 < q < c1 + 20:
            return f
        o = a.at(q)[CHEST]
        z = v.z
        if q < c1:
            elements.gather(f, fx, v, o, (q - c0) / (c1 - c0), i, q, form)
            return f
        s = q - c1
        g = 1 - s / 20
        elements.erupt(f, fx, v, o, s, i, q, c1, form)
        ring = f.copy()
        c = [int(k) for k in v.p(o[0], 6)]
        rad = int((60 + 46 * s) * z)
        for w, cl in ((16, col), (6, (255, 255, 255))):
            cv2.ellipse(ring, c, (rad, max(1, int(rad * .2))), 0, 0, 360, cl, max(1, int(w * g * z)), cv2.LINE_AA)
        D.sparks(f, fx, v, q, o[0], o[1], c1, 40, col, 26, int(c1) % 90, 18)
        return cv2.addWeighted(ring, g, f, 1 - g, 0)
    return fx_


def _cut_line(t0, x0, x1):
    def fx_(f, fx, v, q, i):
        if t0 - 3 < q < t0 + 14:
            g = 1 - (q - t0 + 3) / 17
            p, r = v.p(x0, 176), v.p(x1 + 60, 152)
            line(f, p, r, (255, 255, 255), 14 * g * v.z)
            line(fx, np.array(p) / 2, np.array(r) / 2, (1., .6, .15), 16 * g * v.z)
        return f
    return fx_


def _blade_tip(t0, p0, face):
    """Mũi kiếm gãy văng ra rồi cắm xuống đất, nằm đó tới hết cảnh."""
    def fx_(f, fx, v, q, i):
        if q < t0:
            return f
        s = q - t0
        T = 28
        x = p0[0] + face * min(s, T) * 7
        if s < T:
            y = max(24, p0[1] + 14 * s - .8 * s * s)
            an = -s * .62
            d = np.array([np.cos(an), np.sin(an)])
        else:
            y, d = 20, np.array([.35, -.94])
        n = np.array([-d[1], d[0]])
        c = lambda a, b: v.p(*(np.array([x, y]) + d * a + n * b))
        poly(f, [c(-46, 5), c(-40, -5), c(30, -5), c(48, 0), c(30, 5)], bgr(200, 236, 250))
        return f
    return fx_


def _beam(a, v, c0, c1, c2, cols, split, fire, form=None):
    outer = tuple(1.1 * k / 255 for k in form["col"]) if form else (.1, .5, 1.3) if fire else (1.2, .6, .15)

    def fx_(f, fx, w, q, i):
        pa = a.at(q)
        d = a.f(c0 + 1)
        if c0 + 6 < q < c1 - 3:
            g = float(ss((q - c0) / (c1 - c0)))
            h = pa[[LH, RH]].mean(0) + [0, 46]
            r = (16 + 62 * g) * (1 + .06 * np.sin(q * 2.2)) * w.z
            c = w.p(*h)
            for k, cl in ((1.22, cols[0]), (1, cols[1]), (.7, cols[2]), (.38, (255, 255, 255))):
                circ(f, c, r * k, cl)
            circ(fx, np.array(c) / 2, r * .75, outer)
            for k in range(16):
                rr = RR[(k * 41) % 6000]
                ph = (q * .07 + rr[0]) % 1
                e = np.array([np.cos(rr[1] * 6.28), np.sin(rr[1] * 6.28)]) * (1 - ph)
                line(f, w.p(*(h + e * 230)), w.p(*(h + e * 190)), cols[1], 4 * ph * w.z)
        if c1 <= q < c2 + 3:
            e = min(1, (q - c1) / 6.)
            b0 = pa[RH] + [d * 10, 0]
            goal = np.array([v.x(q) - d * 122, 172.]) if split else np.array([v.x(c1) + d * (30 if not split else 0), 165.])
            tip = b0 + (goal - b0) * e
            D.beam(f, fx, w, b0, tip, 56, cols, q, 2)
            if form:
                elements.along(f, fx, w, b0, tip, i, q, form)
            if e >= 1:
                if split:
                    for sg in (1, -1):
                        D.beam(f, fx, w, tip + [d * -10, sg * 10], tip + [d * 760, sg * 330], 30, cols, q, 5 + sg)
                D.star(f, fx, w, tip[0], tip[1], 120 * (1 + .15 * np.sin(q * 2.7)), bgr(170, 230, 255), q * .31)
                for k in range(3):
                    D.sparks(f, fx, w, q, tip[0], tip[1], q - ((q + k * 5) % 15), 20, cols[1], 21, int(q / 15) + k * 7)
        return f
    return fx_


def burning_temple(f, fx, v, q, i, X=-640):
    """Ngôi chùa cháy bên trái bối cảnh."""
    pt = lambda x, y: v.p(X + x, y + 44)
    if v.p(X + 420, 0)[0] < -200:
        return f
    wall, dark, roof, edge = bgr(74, 40, 40), bgr(34, 20, 30), bgr(30, 22, 36), bgr(140, 66, 44)
    glow = .8 + .2 * np.sin(q * .9) * np.sin(q * .37)
    from .stage import quang
    quang(fx, np.array(pt(0, 230)) / 2, 560 * v.z, (.05, .20 * glow, .46 * glow))
    poly(f, [pt(-360, -10), pt(360, -10), pt(340, 34), pt(-340, 34)], bgr(56, 50, 64))
    y = 34
    for wd, h in ((300, 120), (210, 92), (130, 74)):
        poly(f, [pt(-wd * .8, y), pt(wd * .8, y), pt(wd * .8, y + h), pt(-wd * .8, y + h)], wall)
        for k in np.linspace(-.62, .62, 5):
            c, w = k * wd, wd * .10
            g = .75 + .25 * np.sin(q * .6 + k * 9)
            poly(f, [pt(c - w, y + 8), pt(c + w, y + 8), pt(c + w, y + h - 20), pt(c - w, y + h - 20)], bgr(int(255 * g), int(150 * g), 50))
            poly(f, [pt(c - w * .45, y + 8), pt(c + w * .45, y + 8), pt(c + w * .4, y + h * .5), pt(c - w * .4, y + h * .5)], bgr(255, 226, 130))
        for k in np.linspace(-.8, .8, 6):
            line(f, pt(k * wd, y), pt(k * wd, y + h), dark, 9 * v.z)
        y += h
        rf = [pt(-wd * 1.32, y + 16), pt(-wd * 1.05, y - 8), pt(wd * 1.05, y - 8), pt(wd * 1.32, y + 16), pt(wd * .75, y + 34), pt(wd * .45, y + 62), pt(-wd * .45, y + 62), pt(-wd * .75, y + 34)]
        poly(f, rf, roof)
        for k in range(3):
            line(f, rf[k], rf[k + 1], edge, 4 * v.z)
        y += 50
    for k, (x, yy, sz, rt) in enumerate(((-250, 190, 62, 1.1), (-60, 205, 50, .9), (215, 185, 70, 1.1), (-130, 330, 54, 1.), (130, 335, 60, 1.), (0, 455, 52, 1.1))):
        D.flame(f, fx, v, q, lambda t, x=x, yy=yy: (X + x, 44 + yy), rt, sz, 20 + k, 17, wind=(.8, 0), glow=.25)
    for k in range(34):
        r = RR[(k * 31) % 6000]
        ph = (q * .008 * (.6 + r[1]) + r[0]) % 1
        c0 = v.p(X - 300 + 700 * r[2] + 260 * ph + 20 * np.sin(ph * 14 + k), 120 + 620 * ph)
        circ(f, c0, (3.4 - 2.2 * ph) * v.z * 1.3, bgr(255, 170, 70))
        circ(fx, np.array(c0) / 2, 4 * v.z, (.05, .3, .8))
    return f


def card(title: str, subtitle: str, seconds=3.6) -> Canh:
    """Thẻ tên tập / hết tập."""
    from .stage import quang
    S = Canh("card", None)
    S.end = seconds * 30
    S.cams = [(0, .1, (0, 0, 1))]
    S.bar = [(0, 0)]
    mid = 930 if TALL else 600

    def dust(f, fx, v, q, i):
        quang(fx, (W // 4, Ht * .23), 380, (.05, .15, .25))
        for k in range(46):
            r = RR[k * 11]
            circ(f, ((r[0] * 2100 + q * (2 + 3 * r[1])) % (W + 80) - 40, (r[2] * 1100 * Ht / 1080 + q * (1.4 + 2 * r[3])) % Ht), 1.6 + 2 * r[4], bgr(120, 96, 70))
        line(f, (W / 2 - 260 * min(1, q / 20), mid), (W / 2 + 260 * min(1, q / 20), mid), bgr(214, 160, 84), 3)
        return f

    S.pre = [dust]
    size = 104 if len(title) <= 24 else 78 if len(title) <= 34 else 58
    S.txt = [(8, S.end, title.upper(), mid - (160 if TALL else 100), size, (255, 232, 190))]
    if subtitle:
        S.txt.append((20, S.end, subtitle, mid + (110 if TALL else 80), 50, (226, 110, 90)))
    S.sfx = [(4, "drum", .9, 0), (24, "drum", .6, 0), (0, "wind", 1., 0)]
    S.fin, S.fout = 6, 10
    S.xong()
    return S
