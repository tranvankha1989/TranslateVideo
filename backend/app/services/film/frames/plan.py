"""Kịch bản một cảnh -> danh sách khung hình phải vẽ: vẽ gì, gửi kèm hình mẫu nào, chiếu bao lâu, kêu tiếng gì.

Bước có "Khung vẽ" thì theo đúng lời tả đó; không có thì lấy lời tả sẵn trong words.py. Người, vũ khí, nơi chốn luôn gửi kèm hình mẫu
nên hình nào cũng ra đúng người đó, đúng chỗ đó.
"""
import colorsys
import re
from pathlib import Path

from app.schemas.film import FilmBeat, FilmEpisode, FilmProject, FilmScene

from .. import arsenal, places, store
from ..engine import arms, noises, props, weather
from ..engine.elements import move_of
from ..engine.director import AWAKE, DEAD, EXTRA, ICE, POSE, WOUND, next_weapons
from . import act, moves, rig, words as w

VERSION = "khung 4"  # đổi cách viết lời tả thì tăng: hình cũ vẽ lại
MOST_REFS = 4        # máy vẽ nhận tối đa chừng này hình mẫu
ARMED = ("fight", "shoot", "special", "finish", "train", "mob", "get_weapon")
HOLDS = re.compile(r"\b(sword|blade|weapon|spear|staff|bow|saber|axe|dagger|hilt|scabbard)s?\b", re.I)
OPTIONAL = re.compile(r"\[([^\]]*)\]")  # phần trong ngoặc vuông của dáng mẫu chỉ dùng khi tay có cầm vũ khí
SKIN = re.compile(r"\b(?:toàn )?thân(?: hình| người)?(?: có)?(?: màu)? (?=(?:xanh|xám|đen|trắng|đỏ|nâu|tím|vàng|hồng|bạc|cam)\b)", re.I)  # "Thân màu xám": máy vẽ tưởng áo quần màu xám
SIDES = {1: ("THE ONLY PERSON",), 2: ("PERSON ON THE LEFT", "PERSON ON THE RIGHT"), 3: ("PERSON ON THE LEFT", "PERSON IN THE MIDDLE", "PERSON ON THE RIGHT")}
HEARD = (("*", r"thrown backward|is hit|body folded|struck"), ("clang", r"block|parry|clash|sparks"), ("swoosh", r"swing|slash|lung|thrust|leap|spin|stretched far|fully extended"), ("fall", r"on the ground|falls|collaps|down on one knee"))
_HUES = ((15, "red"), (42, "orange"), (68, "golden yellow"), (160, "green"), (200, "cyan"), (255, "blue"), (290, "purple"), (335, "pink"), (361, "red"))


def colour(code: str) -> str:
    r, g, b = (int(code[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s < .16:
        return "white" if v > .75 else "silver gray" if v > .35 else "black"
    return ("dark " if v < .45 else "") + next(n for top, n in _HUES if h * 360 < top)


def arm_name(kind: str) -> str:
    known = {"broken": "broken sword", "knives": "throwing knives", "stars": "throwing stars", "needles": "silver needles", "rings": "iron rings", "guns": "two pistols", "ruyi_staff": "golden staff", "sash": "long red silk sash"}
    return known.get(arms.base(kind)) or str(arms.base(kind)).replace("_", " ")


class Planner:
    def __init__(self, project: FilmProject, episode: FilmEpisode, scene: FilmScene, weapons: dict):
        self.project, self.episode, self.scene, self.book = project, episode, scene, weapons
        self.people = {c.id: c for c in store.people_at(project, project.episodes.index(episode) + 1)}
        self.files = store.files_dir(project.id)
        self.row = [k for k in store.seats(scene, weapons) if k in self.people]
        self.place = places.of(project, scene)
        self.shots: list[dict] = []
        self.fights = self.lines = 0
        self.state = weapons
        self.final = store.finale(episode)

    # ── Hình mẫu ────────────────────────────────────────────────────────────
    def face(self, who: str):
        look = self.people[who].look
        name = look.body_image or look.head_image
        return name if name and (self.files / name).is_file() else None

    def arm(self, who: str):
        """(tên tiếng Anh, file hình) của món đang cầm; tay không thì trả về None."""
        kind = self.state.get(who) or self.people[who].weapon
        if kind in (None, "", "none"):
            return None
        own = arsenal.home() / f"{kind}_nho.png"  # một món nằm riêng; tấm nhiều góc nhìn làm máy vẽ vẽ thừa vũ khí
        return arm_name(kind), str(own) if arms.base(kind) != kind and own.is_file() else None

    def ground(self, key=None) -> tuple[str, dict]:
        """(câu tả ánh sáng, hình mẫu của nơi này). Nơi chưa có tranh thì app tự vẽ một bức làm mẫu trước."""
        place, back, hour = (places.find(self.project, places.preset(key)), key, None) if key else (self.place, self.scene.background, self.scene.hour)
        if key and key == self.scene.background:
            place = self.place
        want = places.slot(place, back, hour)
        image = None if key else self.scene.background_image
        image = image if image and not places.is_place(image) else places.picture(place, want)
        light = w.HOUR.get(want, "") if not image or image != place.images.get(want) else ""
        if image and (self.files / image).is_file():
            return light, {"kind": "place", "file": str(self.files / image)}
        return light, {"kind": "place", "draw": places.drawing(place, "day" if want in ("dusk", "night") else want, self.project.aspect)}

    # ── Một khung ───────────────────────────────────────────────────────────
    def shot(self, beat: FilmBeat | None, poses: dict[str, str], camera="toàn thân", around="", move="in", seconds=1.2, sfx=(), key=None, armed=None, over=None):
        """poses: {người: dáng}. armed: những người đang cầm vũ khí. over: người quay lưng ở tiền cảnh."""
        who = [k for k in self.row if k in poses] + [k for k in poses if k not in self.row]
        who = [k for k in who if k in self.people and self.face(k)][:3]
        light, place = self.ground(key)
        refs, text, tools = [place], [], []
        for n, k in enumerate(who):
            crop = {"nửa người": .56, "cận mặt": .36}.get(camera) if len(who) == 1 else None  # gửi cả thân người thì máy vẽ vẽ cả thân
            refs.append({"kind": "who", "file": str(self.files / self.face(k)), **({"top": crop} if crop else {})})
        for n, k in enumerate(who):
            c, pose = self.people[k], poses[k]
            hold = ""
            tool = self.arm(k) if (k in armed if armed is not None else HOLDS.search(pose)) else None
            if tool:
                name, file = tool
                tools.append(name)
                if file and len(refs) < MOST_REFS and not any(r.get("file") == file for r in refs):
                    refs.append({"kind": "arm", "file": file})
                at = next((i for i, r in enumerate(refs, 1) if r.get("file") == file), 0) if file else 0
                hold = f" Holding only one weapon, the {name}{f' from image {at}' if at else ''}, no other weapon, no scabbard."
                pose = OPTIONAL.sub(r"\1", pose).replace("{w}", "the " + name)
            else:
                pose = OPTIONAL.sub("", pose).replace("{w}", "one fist")
                hold = " Both hands are empty." if beat is not None and beat.type in ARMED else ""
            face = " Facing right." if self._left(beat, k, who) else " Facing left." if self._left(beat, k, who) is False else ""
            face = "" if re.search(r"facing|seen from behind", pose) else face
            aura = self.state.get(k + AWAKE)
            form = next((f for f in c.look.forms if f.id == aura), None) if aura else None
            glow = f" A small {colour(form.color)} mark glows on the forehead and a thin {colour(form.color)} aura surrounds the body." if form else ""
            looks = f" ({SKIN.sub('skin: ', c.appearance.strip().rstrip('.'))[:220]})" if len(who) > 1 and c.appearance.strip() else ""  # hai người chung khung: ghi rõ từng người để không lẫn khăn, tóc của nhau
            sex = {"male": "man", "female": "woman"}.get(c.gender, "character")
            text.append(f"{SIDES[len(who)][n]} = the exact same {sex} as image {n + 2}, same face, same hair, same clothes, same colors{looks}: {pose}.{face}{hold}{glow}")
        count = {0: "No people, no animals, empty landscape.", 1: "Exactly one person in the picture."}.get(len(who), f"Exactly {len(who)} people in the picture.")
        if len(tools) == 2 and beat is not None and beat.type in ARMED:  # không đếm rõ thì máy vẽ hay vẽ mỗi người hai món
            count += f" Exactly two weapons in the whole picture: one {tools[0]} in the right hand of the first person and one {tools[1]} in the right hand of the second person, nothing in their left hands."
        air = ", ".join(w.AIR[a] for a in weather.of(self.scene) if a in w.AIR) if not key else ""
        rain = "Heavy rain is falling. " if "rain" in weather.of(self.scene) and not key and not self.place.inside else ""
        tall = self.project.aspect == "portrait"
        lens = w.CAMERA.get(camera, w.CAMERA["toàn thân"])
        prompt = " ".join(x for x in (
            f"{'Tall vertical' if tall else 'Wide horizontal'} picture. {lens if who else 'Wide establishing shot of the place'}.", *text,
            f"{around[0].upper() + around[1:]}." if around else "", rain, f"{air[0].upper() + air[1:]}." if air and not self.place.inside else "",
            f"The setting is the exact same place as image 1, same colors.{' ' + light if light else ''} {count}", w.STYLE) if x)
        size = (512, 896) if tall else (896, 512)
        n = sum(s["beat"] == (beat.id if beat else "") for s in self.shots)
        sid = f"{beat.id if beat else 'dau'}-{n}"
        blow = "hit:slash" if any(self.arm(k) for k in armed or who) else "hit:punch"
        self.shots.append({"id": sid, "beat": beat.id if beat else "", "prompt": prompt, "refs": refs, "size": size, "move": move, "seconds": seconds, "sfx": [[{"*": blow, "kick": "hit:kick", "slash": "hit:final"}.get(x, x), at] for x, at in sfx],
                           "again": self.episode.redraw.get(sid, 0), "who": who})

    def own(self, beat: FilmBeat, image: str, seconds: float):
        """Ảnh người dùng tự chọn cho câu kể: chiếu thẳng, không vẽ."""
        n = sum(s["beat"] == beat.id for s in self.shots)
        self.shots.append({"id": f"{beat.id}-{n}", "beat": beat.id, "file": str(self.files / image), "move": "in", "seconds": seconds, "sfx": [], "again": 0, "who": []})

    def hold(self, beat: FilmBeat, seconds: float, sfx=()):
        """Giữ nguyên hình đang chiếu thêm một lúc."""
        self.shots.append({"id": f"{beat.id}-0", "beat": beat.id, "hold": True, "move": "still", "seconds": seconds, "sfx": [list(x) for x in sfx], "again": 0, "who": []})

    def _left(self, beat, k: str, who: list[str]):
        """Người này đứng bên trái người kia thì quay sang phải (True); đứng một mình không đối diện ai thì None."""
        seat = lambda x: self.row.index(x) if x in self.row else 99
        other = next((x for x in ((beat.target, beat.who) if beat else ()) if x and x != k and x in self.people), None)
        if other is None:
            other = next((x for x in who if x != k), None) or next((x for x in self.others(k) if beat and beat.type == "say"), None)
        return None if other is None or seat(other) == seat(k) else seat(k) < seat(other)

    def usual(self, k: str) -> str:
        """Dáng của người đứng đó: đang quỳ, nằm, đóng băng thì giữ nguyên."""
        if self.state.get(k + ICE):
            return w.POSES["ice"]
        return w.POSES.get(self.state.get(k + POSE) or "", w.STAND)

    def others(self, *skip) -> list[str]:
        return [k for k in self.row if k not in skip and not self.state.get(k + DEAD)]

    # ── Từng bước ───────────────────────────────────────────────────────────
    def build(self) -> list[dict]:
        beats = [b.model_dump() for b in self.scene.beats]
        if not self.scene.beats or self.scene.beats[0].type != "narrate" or self.scene.caption.strip():
            self.shot(None, {}, move="in", seconds=2.2)
        for n, b in enumerate(self.scene.beats):
            self.state = next_weapons(self.book, {"beats": beats[:n]}) if n else self.book
            for k in (b.who, b.target, b.shield):
                if k in self.people and k not in self.row and b.type not in ("enter", "narrate"):
                    self.row.append(k)
            if b.type in ("fight", "special") and self.act(b):
                aside = [f for f in b.frames if self._crowd(f) - {b.who, b.shield or b.target}]  # khung có người thứ ba thì vẫn vẽ, chiếu sau trận
                if aside:
                    self.written(b, aside)
            elif b.frames and b.type != "narrate":
                self.written(b)
            else:
                getattr(self, "do_" + b.type, self.do_other)(b)
            if b.type == "leave" and b.who in self.row:
                self.row.remove(b.who)
        return self.shots

    def _crowd(self, row: str) -> set[str]:
        names = {props.norm(c.name).casefold(): k for k, c in self.people.items()}
        return {names[h] for h in (props.norm(p.partition(":")[0]).strip().casefold() for p in row.split("|")) if h in names}

    # ── Đánh nhau, tung chiêu: diễn bằng dáng cắt rời ───────────────────────
    def person(self, who: str) -> dict:
        """Hồ sơ đủ để dựng người có khớp, xem rig.py."""
        c = self.people[who]
        tool = self.state.get(who) or c.weapon or "none"
        base, art = arms.base(tool), arsenal.home() / f"{tool}.png"
        return {"look": c.look.model_dump(), "weapon": base, "arts": {base: str(art)} if base != tool and art.is_file() else {}, "files": str(self.files)}

    def act(self, b: FilmBeat) -> bool:
        """Diễn trận đánh hay chiêu thức. Không diễn được (thiếu đối thủ, có người đang nằm, đóng băng) thì trả về False để vẽ khung như thường."""
        me, foe = b.who, b.shield if b.shield in self.people else b.target
        if me == foe or any(k not in self.people or not self.face(k) for k in (me, foe)) or self.usual(me) != w.STAND or self.state.get(foe + ICE):
            return False
        down = "" if self.usual(foe) == w.STAND else "kneel"  # đối thủ đang quỵ: vẫn trúng chiêu được, nhưng không giao đấu
        if down and b.type == "fight":
            return False
        result, last = b.result or "hit", b.id == self.final
        el = self._skill(b) if b.type == "special" else None
        form = lambda k: next((f.color for f in self.people[k].look.forms), "#7fd4ff")
        own = next((f.color for f in self.people[me].look.forms if f.id == b.form), form(me))
        if last:
            self.shot(b, {me: f"eyes glowing bright {el['colour']}, fierce calm stare, mouth closed, sparks of {el['colour']} light around the face"}, "cận mặt", "", "in", 1.1, (("charge", 0),), armed=[])
        _, place = self.ground()
        if "file" in place:
            where = place["file"]
        else:  # nơi này chưa có tranh: vẽ một tấm không người làm nền
            where = f"nen-{store.digest(place['draw'])[:6]}"
            if not any(s["id"] == where for s in self.shots):
                self.shot(b, {}, move="still", seconds=0)
                self.shots[-1] |= {"id": where, "prop": True}
        spec = {"kind": b.type, "move": el["move"] if el else "", "element": el["kind"] if el else "", "result": result, "final": last, "down": down, "mood": b.mood or "even", "kneels": False, "rounds": 5 if b.length == "long" else 3, "seed": int(store.digest(b.id)[:6], 16),
                "left": self._left(b, me, [me, foe]) is not False, "inside": bool(self.place.inside), "colour": own, "foe_colour": form(foe), "place": where, "me": self.person(me), "foe": self.person(foe)}
        spec["armed"] = [rig.held(spec[k]["weapon"]) is not None for k in ("me", "foe")]
        n = sum(s["beat"] == b.id and "act" in s for s in self.shots)
        self.shots.append({"id": f"{b.id}-dien{n}", "beat": b.id, "act": spec, "move": "act", "seconds": round(act.seconds(spec), 3), "sfx": moves.sounds(spec), "again": 0, "who": [me, foe]})
        return True

    def written(self, b: FilmBeat, rows=None):
        """Khung vẽ do người viết kịch bản tả."""
        names = {props.norm(c.name).casefold(): k for k, c in self.people.items()}
        aside = rows is not None
        rows = rows or b.frames
        el = self._skill(b)
        for n, row in enumerate(rows):
            poses, around, camera = {}, "", "toàn thân"
            for part in row.split("|"):
                head, _, tail = part.partition(":")
                head, tail = props.norm(head).strip().casefold(), tail.strip().rstrip(".")
                if head in names and tail:
                    poses[names[head]] = tail
                elif head.startswith("va ch"):
                    around = tail
                elif head.startswith("m") and "y" in head and tail:
                    camera = next((k for k in w.CAMERA if k in tail.lower()), camera)
            said = " ".join((*poses.values(), around)).lower()
            sound = next((s for s, rule in HEARD if re.search(rule, said)), None)
            sfx = ((sound, 0),) if sound and b.type != "say" else ()
            if b.type == "special" and el and not aside:
                around = ", ".join(x for x in (around, f"{el['colour']} {el['matter']}" if n else f"{el['colour']} {el['matter']} gathers around the hands") if x)
                sfx = ((f"skill:{el['kind']}:{el['move']}:{'block' if b.result == 'block' else 'hit'}:1:33:60", 0),) if n == 0 else ()
            move = "hit" if sound == "*" else "rush" if sound == "swoosh" else "shake" if sound == "clang" else "in"
            self.shot(b, poses, camera, around, move, 0 if b.type == "say" else 1.1, sfx, armed=[k for k in poses if b.type in ARMED or HOLDS.search(poses[k])])

    def _skill(self, b: FilmBeat):
        form = next((f for f in self.people[b.who].look.forms if f.id == b.form), None) if b.who in self.people else None
        if not form:
            return None if b.type != "special" else {"colour": "cyan", "kind": "lightning", "move": "beam", "matter": w.ELEMENT["custom"], "say": "", "name": ""}
        return {"colour": colour(form.color), "kind": form.element if form.element != "custom" else "lightning", "move": move_of(form.element, form.style, form.move), "matter": w.ELEMENT[form.element], "say": form.describe.strip(), "name": form.name}

    def do_say(self, b: FilmBeat):
        near, k = [x for x in self.others(b.who) if self.face(x)], b.who
        self.lines += 1
        if k not in self.people:
            return self.hold(b, 0)
        listener = b.target if b.target in near else min(near, key=lambda x: abs(self.row.index(x) - self.row.index(k)), default=None)
        base = self.usual(k)
        speak = w.speaking(b.text, b.emotion) if base == w.STAND else f"{base}, {w.FACE.get(b.emotion, w.FACE['normal'])}"  # đang quỳ, nằm thì giữ dáng đó
        hear = {listener: w.HEAR.get(b.emotion, w.HEAR["normal"]) if self.usual(listener) == w.STAND else self.usual(listener)} if listener else {}
        last = next((s for s in reversed(self.shots) if s.get("who")), None)
        if listener and (not last or set(last["who"]) != {k, listener} and self.lines % 3 == 1):
            self.shot(b, {k: speak, **hear}, "toàn thân" if not last else "nửa người", seconds=0)
        else:  # không quay sát mặt: phải thấy được tay và dáng người
            self.shot(b, {k: speak}, "nửa người", seconds=0, move="in" if self.lines % 2 else "still")

    def do_narrate(self, b: FilmBeat):
        for p in b.pics:
            if p.image and (self.files / p.image).is_file():
                self.own(b, p.image, 0)
                continue
            cast = [x for x in (p.who, p.target) if x in self.people] or [x for x in (self.book.get("|") or self.row) if x in self.people][:2]
            if p.sign in w.ACT:
                self.shot(b, dict(zip(cast, w.ACT[p.sign])), "toàn cảnh" if p.sign in ("journey", "fly", "stand") else "toàn thân", seconds=0, key=p.place, move="in")
            else:
                self.shot(b, {}, around=w.SIGN.get(p.sign or "", ""), seconds=0, key=p.place, move="left")
        if not b.pics:
            self.hold(b, 0) if self.shots else self.shot(b, {}, seconds=0)

    def do_enter(self, b: FilmBeat):
        if b.who in self.people and b.who not in self.row:
            self.row.insert(0, b.who) if b.side != "right" else self.row.append(b.who)
        way = w.COME.get(b.how or "") or ("running into the scene, body leaning forward, one leg off the ground" if b.run else "walking into the scene, one leg stepping forward, clothes swaying")
        rest = self.others(b.who)[:1]
        self.shot(b, {b.who: way, **{k: "turning the head toward the newcomer, mouth closed" for k in rest}}, "toàn thân", seconds=1.7, move="up" if b.how == "sky" else "in", sfx=(("swoosh" if b.how else "step", .1),))

    def do_leave(self, b: FilmBeat):
        self.shot(b, {b.who: w.GO.get(b.how or "") or "walking away along the path, seen from behind, clothes swaying"}, "toàn cảnh", seconds=1.7, move="out", sfx=(("swoosh" if b.how else "step", .1),))

    def do_act(self, b: FilmBeat):
        doing = b.doing or "look"
        poses = {b.who: w.DOING[doing]}
        if b.target:
            poses[b.target] = w.HELPED.get(doing, self.usual(b.target) if self.usual(b.target) != w.STAND else "standing still, mouth closed, looking at the other person")
        if doing == "walk":
            poses |= {k: "walking alongside, one leg stepping forward" for k in self.others(b.who)[:2]}
        self.shot(b, poses, "toàn cảnh" if doing == "walk" else "toàn thân", seconds={"walk": 3., "tend": 3., "soak": 3., "bow": 2.}.get(doing, 2.4), move="right" if doing == "walk" else "in",
                  sfx=(("step", .1), ("step", .7), ("step", 1.3)) if doing == "walk" else (("splash", .4),) if doing == "soak" else (("cloth", .1),), armed=[b.who] if doing == "ready" else [])

    def do_fight(self, b: FilmBeat):
        turns = 2 if b.length == "long" else 1
        for t in range(turns):
            me, foe = (b.who, b.target) if t == turns - 1 or b.result == "miss" else (b.target, b.who)  # trận dài: mỗi bên có một lượt
            for mine, theirs, around, camera, move, seconds, sfx in w.FIGHT[(self.fights + t) % len(w.FIGHT)]:
                if t == turns - 1 and b.result == "miss" and move == "hit":
                    theirs, sfx, move = w.DODGE, (("swoosh", 0),), "rush"
                elif t == turns - 1 and b.result == "block" and theirs == w.HURT:
                    theirs, sfx = w.BLOCK, (("clang", 0),)
                self.shot(b, {me: mine, foe: theirs}, camera, around, move, seconds, sfx, armed=[me, foe])
        self.fights += turns

    def do_shoot(self, b: FilmBeat):
        end = {"block": w.BLOCK, "miss": w.DODGE}.get(b.result or "hit", w.HURT)
        self.shot(b, {b.who: "aiming {w} straight at the opponent, one eye narrowed, arm fully extended", b.target: self.usual(b.target)} if b.target else {b.who: "aiming {w}, arm fully extended"}, "toàn thân", "", "in", 1.2, (("cock", .3),), armed=[b.who])
        self.shot(b, {b.who: "releasing {w}, the shot just leaving", **({b.target: end} if b.target else {})}, "toàn thân", "streaks of light fly across the frame, " + w.DUST, "hit", 1.6, tuple(("loose", .16 * n) for n in range(min(b.shots, 6))), armed=[b.who])

    def do_special(self, b: FilmBeat):
        el = self._skill(b)
        matter, foe = f"{el['colour']} {el['matter']}", b.shield if b.shield in self.people else b.target
        blow = w.MOVE[el["move"]].format(e=matter)
        end = {"block": w.BLOCK, "miss": w.DODGE}.get(b.result or "hit", w.HURT)
        kind = f"skill:{el['kind']}:{el['move']}:{'block' if b.result == 'block' else 'hit'}:1:36:63"
        self.shot(b, {b.who: "gathering power, feet wide apart, {w}[ gripped in the right hand] held low beside the right hip[, tip pointing straight down to the ground], left hand empty in a closed fist at chest height, fierce focused eyes, clothes lifted by the energy"}, "toàn thân", f"bright {matter} gathers around the body", "in", 1.2, ((kind, 0),), armed=[b.who])
        self.shot(b, {b.who: "lunging with the whole body, right arm fully stretched, {w}[ gripped in the right hand] pointing straight at the opponent, left arm swept back, mouth open shouting", **({foe: "looking up in shock, arms rising to protect the face"} if foe else {})}, "toàn cảnh", blow, "rush", .9, (), armed=[b.who])
        if foe:
            self.shot(b, {foe: end}, "toàn thân", f"a huge explosion of {matter} engulfs the body, {w.DUST}", "hit", 1.3, (), armed=[])

    def do_finish(self, b: FilmBeat):
        self.shot(b, {b.who: "standing sideways, {w} held low and still, eyes sharp, hair over the eyes", b.target: "breathing hard, wounded, raising the guard one last time"}, "toàn thân", "", "in", 1.3, (("heart", 0),), armed=[b.who, b.target])
        self.shot(b, {b.who: "dashing past the opponent, {w} fully extended after one single cut", b.target: "frozen in place, eyes wide open"}, "toàn thân", "one long thin flash of white light crosses the whole frame", "hit", .8, (("slash", 0),), armed=[b.who])
        self.shot(b, {b.who: "standing still, seen from behind at an angle, {w} lowered, head slightly turned", b.target: "collapsing to the ground, eyes closed"}, "toàn cảnh", w.DUST, "still", 1.7, (("fall", .3),), armed=[b.who])

    def do_mob(self, b: FilmBeat):
        crowd = f"about {max(3, b.shots)} attackers who all look like image 3"
        self.shot(b, {b.who: "surrounded, guarded low stance, {w} ready, eyes sweeping", b.target: f"{crowd} surround and rush in with weapons raised"}, "toàn cảnh", "", "in", 1.4, (("step", 0), ("step", .3)), armed=[b.who])
        self.shot(b, {b.who: "spinning, {w} sweeping a full circle, shouting", b.target: f"{crowd} are thrown back in all directions"}, "toàn cảnh", w.DUST, "hit", 1.2, (("*", 0), ("*", .35), ("*", .7)), armed=[b.who])
        self.shot(b, {b.who: "standing alone, {w} lowered, breathing out", b.target: f"{crowd} lie on the ground, defeated"}, "toàn cảnh", "", "out", 1.6, (("fall", .1),), armed=[b.who])

    def do_awaken(self, b: FilmBeat):
        form = next((f for f in self.people[b.who].look.forms if f.id == b.form), None) if b.who in self.people else None
        tint = colour(form.color) if form else "cyan"
        self.shot(b, {b.who: f"eyes snapping open and shining {tint}, a {tint} mark lighting up on the forehead"}, "cận mặt", "", "in", 1.6, (("charge", 0),))
        self.shot(b, {b.who: "standing with fists clenched and head thrown back, shouting, hair and clothes blown upward"}, "toàn thân", f"a pillar of {tint} energy bursts up around the body, stones float in the air", "hit", 2.0, (("boom", 0),))

    def do_wait(self, b: FilmBeat):
        if b.sound == "thunder":
            self.shot(b, {}, around="a huge lightning bolt splits the dark sky", move="shake", seconds=b.seconds, sfx=((b.sound, 0),))
        else:
            self.hold(b, b.seconds, ((b.sound, .1),) if b.sound else ())

    def do_give(self, b: FilmBeat):
        thing = w.ITEMS.get(b.item or "", "a small object")
        self.shot(b, {b.who: f"holding out {thing} with both hands", b.target: f"reaching out with both hands to receive {thing}"} if b.target else {b.who: f"holding {thing} in both hands"}, "nửa người", seconds=2.4, sfx=(("cloth", .2),), armed=[])

    def do_train(self, b: FilmBeat):
        wall = {"door": "a heavy stone door", "trees": "fallen tree trunks", "fog": "a thick wall of fog"}.get(b.obstacle or "", "a big rock")
        self.shot(b, {b.who: "deep fighting stance, {w} drawn back, focused eyes"}, "toàn thân", f"{wall} stands in the way", "in", 1.2, (("charge", 0),), armed=[b.who])
        self.shot(b, {b.who: "striking forward with full force, {w} fully extended, shouting"}, "toàn thân", f"{wall} breaks apart, pieces flying", "hit", 1.6, (("rock", 0),), armed=[b.who])

    def do_heal(self, b: FilmBeat):
        who, by = (b.target, b.who) if b.target else (b.who, None)
        self.shot(b, {who: "sitting upright, eyes closed, calm face, warm light around the chest", **({by: "one palm held out, sending warm healing light"} if by else {})}, "toàn thân", "soft glowing light particles float around", "in", 2.0, (("wake:light", 0),), armed=[])

    def do_pet(self, b: FilmBeat):
        mate = self.people[b.who].look.pet if b.who in self.people else None
        what = f"their spirit animal companion ({mate.describe.strip()[:120] or 'small glowing beast'}) leaps forward glowing" if mate else "a small glowing spirit beast leaps forward"
        self.shot(b, {b.who: "pointing forward, giving a command, mouth open", **({b.target: w.HURT if b.result == "hit" else w.STAND} if b.target else {})}, "toàn thân", what, "hit" if b.result == "hit" else "in", 2.4, (("swoosh", 0), *((("*", .4),) if b.result == "hit" else ())), armed=[])

    def do_other(self, b: FilmBeat):
        pose, seconds, sfx, move = {
            "fall": ("falling to the ground, one hand reaching out, eyes shut in pain", 1.8, (("fall", .2),), "shake"),
            "get_up": ("pushing up from the ground, one knee raised, teeth clenched, determined eyes", 1.8, (("cloth", 0),), "in"),
            "kneel": ("kneeling down on one knee, head lowered, one hand on the ground", 1.6, (("cloth", .1),), "in"),
            "break_weapon": ("staring in shock at the broken weapon in the hand, metal shards flying", 2.0, (("break", 0),), "hit"),
            "get_weapon": ("raising {w} in front of the face, light running along it, firm eyes", 1.8, (("unsheathe", 0),), "in"),
            "calm_down": ("standing still, eyes closed, breathing out slowly, shoulders relaxing", 1.6, (), "out"),
            "hurt": ("clutching the chest, body bent, one eye shut in pain, sweating", 1.8, (("tear", 0),), "shake"),
        }.get(b.type, (w.STAND, 1.5, (), "in"))
        self.shot(b, {b.who: pose}, "toàn thân", seconds=seconds, sfx=sfx, move=move)


def scene(project: FilmProject, episode: FilmEpisode, one: FilmScene, weapons: dict) -> list[dict]:
    """Các khung của một cảnh, mỗi khung có sẵn chỗ cất hình (key)."""
    shots = Planner(project, episode, one, weapons).build()
    for s in shots:
        if "prompt" in s:
            s["key"] = store.digest(VERSION, s["prompt"], [[Path(r["file"]).name, r.get("top")] if "file" in r else r["draw"] for r in s["refs"]], s["size"], s["again"])
    keys = {s["id"]: s["key"] for s in shots if "key" in s}
    for s in shots:
        if "act" in s:
            a = s["act"]
            s["act"] = a | {"place": keys.get(a["place"], a["place"])}
    return shots
