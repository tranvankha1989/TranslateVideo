"""Hình minh hoạ cho lời kể: bảng lựa chọn cho biên kịch AI, lọc câu trả lời, và tự chọn theo chữ trong câu khi không có AI."""
import re
import unicodedata

from pydantic import ValidationError

from app.schemas.film import MAX_PICS, FilmProject, Picture

from .store import is_foe

GUIDE = """  sign, loại TRANH (không cần who): demon = bóng ma vương khổng lồ, army = đoàn quân giáo mác, seal = trận pháp phong ấn phát sáng, village = làng quê yên bình,
   burning = làng cháy, dân chạy loạn, sect = tông môn trên đỉnh núi, dragon = rồng bay ngang trời, rift = trời đất nứt toác, ma khí tràn ra,
   relic = thần binh lơ lửng trong hào quang, war = hai đạo quân lao vào nhau, omen = sao băng rơi, điềm báo.
  sign, loại DIỄN (who, target là id nhân vật CÓ TRONG PHIM; faceoff, duel, spell PHẢI ghi đủ cả who và target, app không có người vô danh để thế vào): heroes = các chiến binh đứng thành hàng (who, target đứng đầu),
   faceoff = who đối mặt target, duel = who giao đấu và thắng target, spell = who tung chiêu vào target, power = who bừng sức mạnh, journey = who (và target) lên đường,
   fly = who ngự kiếm trên không, train = who khổ luyện, wounded = who trọng thương, mourn = who quỳ trước mộ,
   stand = who (và target) đứng lặng trước gió, nhìn về phía xa."""
ACTED = ("heroes", "faceoff", "duel", "spell", "power", "journey", "fly", "train", "wounded", "mourn", "stand")
FACING = ("faceoff", "duel", "spell")
PAIR = ("heroes", "faceoff", "duel", "spell", "journey", "stand")

# (chữ trong câu, hình, nơi chốn): câu có mấy ý thì lấy mấy hình, theo đúng thứ tự trong câu
RULES = [(re.compile(a), s, p) for a, s, p in (
    (r"phong ấn|kết giới|trận pháp|pháp trận", "seal", "night"),
    (r"(?<!tà )ma (?:tôn|vương|thần|đế|đầu|quân)|quỷ vương|tà thần|chúa quỷ", "demon", "abyss"),
    (r"rạn (?:vỡ|nứt)|nứt (?:toác|vỡ|ra)|vết nứt|ma khí|bóng tối|ma vực", "rift", "red"),
    (r"đại chiến|chiến tranh|chiến trận|huyết chiến|hai phe|loạn lạc|khói lửa", "war", "ruins"),
    (r"đoàn quân|đại quân|binh lính|quân đội|xâm lược|xâm lăng|kéo đến", "army", "red"),
    (r"bốc cháy|lửa cháy|biển lửa|thiêu rụi|đốt (?:cháy|phá|làng)|tàn sát|thảm sát|diệt môn|thảm h(?:ọa|oạ)", "burning", "red"),
    (r"ngôi làng|làng (?:nhỏ|quê|chài)|thôn |dân làng|bình yên|yên bình|thái bình", "village", "village"),
    (r"tông môn|môn phái|thánh địa|học viện|hoàng cung|đại điện", "sect", "dawn"),
    (r"rồng|thần long|long tộc", "dragon", "storm"),
    (r"thần binh|thần khí|bảo vật|bảo kiếm|thần kiếm|thánh vật|dấu ấn", "relic", "night"),
    (r"điềm báo|lời tiên tri|định mệnh|số phận|sao băng|vận mệnh", "omen", "night"),
    (r"chiến binh|anh hùng|dũng sĩ|cường giả|các vị thần|tiền bối", "heroes", "dawn"),
    (r"thức tỉnh|bùng nổ|bừng|giải phóng|đột phá", "power", "storm"),
    (r"lên đường|hành trình|rời (?:làng|núi|nhà)|bước đi|phiêu bạt|lang thang", "journey", "sunset"),
    (r"ngự kiếm|bay (?:đi|về|qua)", "fly", "dawn"),
    (r"khổ luyện|dạy (?:kiếm|võ|phép)|luyện (?:kiếm|công|tập|võ)|tu luyện|rèn luyện", "train", "bamboo"),
    (r"trọng thương|bị thương|gục (?:xuống|ngã)|ngã xuống", "wounded", "ruins"),
    (r"hy sinh|hi sinh|qua đời|đã chết|đã khuất|ngôi mộ|vĩnh biệt", "mourn", "sunset"),
    (r"giao đấu|quyết đấu|quyết chiến|đánh bại|chiến thắng", "duel", "ruins"),
    (r"đối (?:mặt|đầu)|kẻ thù", "faceoff", "storm"),
)]


# Nơi chốn được gọi thẳng trong câu; đứng trước nơi suy ra từ hình
PLACE_RULES = [(re.compile(a), p) for a, p in (
    (r"tuyết|băng giá|hang băng", "snow"),
    (r"trúc|luỹ tre|rừng tre", "bamboo"),
    (r"rừng(?! trúc| tre)|cổ thụ", "forest"),
    (r"hang (?:động|đá|sâu)|động đá|địa đạo", "cave"),
    (r"doanh trại|trại (?:lính|quân)|căn lều", "camp"),
    (r"đại điện|chính điện|cung điện|hoàng cung", "hall"),
    (r"phố|chợ|kinh thành|thị trấn", "street"),
    (r"đỉnh núi|biển mây", "peak"),
    (r"suối|thác", "river"),
    (r"sa mạc|hoang mạc", "desert"),
    (r"thuyền|bến cảng|bến sông|ra khơi", "harbor"),
    (r"ma vực|dung nham|địa ngục|vực sâu", "abyss"),
    (r"chiến trường|hoang tàn|đổ nát|tro tàn", "ruins"),
    (r"giông|bão|sấm|sét", "storm"),
    (r"đỏ máu|trời đỏ|đỏ thẫm|trăng máu", "red"),
    (r"hoàng hôn|chiều tà|chạng vạng", "sunset"),
    (r"bình minh|buổi sáng|sáng sớm|hải đảo|đảo|bờ biển", "dawn"),
    (r"đêm|trăng|canh ba", "night"),
)]


def related(text: str, most: int = 3) -> dict:
    """Vài nơi chốn và hình hợp với câu, để màn hình chọn không phải bày hết ra."""
    low = unicodedata.normalize("NFC", text).lower()
    hits = sorted((m.start(), k) for k, (rx, *_) in enumerate(RULES) if (m := rx.search(low)))
    named_places = sorted((m.start(), p) for rx, p in PLACE_RULES if (m := rx.search(low)))
    said = [p for _, p in named_places]
    unique = lambda xs: list(dict.fromkeys(xs))[:most]
    return {"places": unique(said + [RULES[k][2] for _, k in hits]), "signs": unique([RULES[k][1] for _, k in hits])}


SKY = ("night", "storm", "red", "sunset", "dawn")  # lúc nào, trời ra sao, chứ không phải ở đâu


def spots(text: str) -> list[str]:
    """Các nơi chốn được gọi thẳng trong câu, theo thứ tự nhắc tới."""
    low = unicodedata.normalize("NFC", text).lower()
    hits = [(m.start(), p) for rx, p in PLACE_RULES if p not in SKY and (m := rx.search(low))]
    return list(dict.fromkeys(p for _, p in sorted(hits)))


def fill(project: FilmProject, scenes) -> None:
    """Đối mặt, giao đấu, tung chiêu mà thiếu một bên: điền người phe kia vừa được nhắc tới, để không phải có người lạ đứng thế."""
    foes, seen = {c.id for c in project.characters if is_foe(c.role)}, []
    for s in scenes:
        for b in s.beats:
            for p in b.pics:
                if p.sign in FACING and not p.image and bool(p.who) != bool(p.target):
                    one = p.who or p.target
                    near = [*seen, *reversed(named(b.text, project))]
                    other = next((x for x in reversed(near) if x != one and (x in foes) != (one in foes)), None)
                    p.who, p.target = (one, other) if p.who else (other, one)
                seen += [x for x in (p.who, p.target) if x]
            seen += [x for x in (b.who, b.target) if x]


def named(text: str, project: FilmProject) -> list[str]:
    """Các nhân vật được gọi tên trong câu, theo thứ tự xuất hiện."""
    low = unicodedata.normalize("NFC", text).lower()
    found = [(low.find(c.name.lower()), c.id) for c in project.characters if c.name.lower() in low]
    return [cid for _, cid in sorted(found)]


def guess(text: str, project: FilmProject, most: int = 3) -> list[Picture]:
    """Chọn hình theo chữ trong câu; không nhận ra gì mà có nhắc tên người thì cho người đó hiện lên."""
    low, people = unicodedata.normalize("NFC", text).lower(), named(text, project)
    foe = {c.id for c in project.characters if is_foe(c.role)}
    good, bad = [p for p in people if p not in foe], [p for p in people if p in foe]
    hits = sorted((m.start(), k) for k, (rx, *_) in enumerate(RULES) if (m := rx.search(low)))
    if any(RULES[k][1] == "seal" for _, k in hits) and not re.search(r"rạn|nứt", low):  # đã bị phong ấn thì đừng vẽ vết nứt đang mở
        hits = [h for h in hits if RULES[h[1]][1] != "rift"]
    out: list[Picture] = []
    for _, k in hits[:most]:
        _, sign, place = RULES[k]
        place = spots(text)[0] if sign in ACTED and spots(text) else place
        who = target = None
        if sign in ("faceoff", "duel"):
            who, target = (good + bad + [None])[0], (bad or good[1:] or [None])[0]
        elif sign in ACTED:
            who, target = (good + bad + [None])[0], (good[1:] + [None])[0] if sign in PAIR else None
        out.append(Picture(place=place, sign=sign, who=who, target=target if target != who else None))
    if not out and people:
        out.append(Picture(place=(spots(text) or [None])[0], sign="faceoff" if good and bad else "heroes" if len(people) > 1 else "journey", who=(good + bad)[0], target=(bad if good and bad else people[1:] or [None])[0]))
    return out


def clean(raw, project: FilmProject) -> list[Picture]:
    """Nhận danh sách hình AI trả về, bỏ giá trị lạ."""
    ids = {c.id: c.id for c in project.characters} | {c.name.lower(): c.id for c in project.characters}
    fix = lambda w: ids.get(str(w or "")) or ids.get(str(w or "").lower())
    out = []
    for p in raw if isinstance(raw, list) else []:
        if not isinstance(p, dict):
            continue
        data = {}
        for k in ("place", "sign"):
            try:
                data[k] = getattr(Picture(**{k: p.get(k)}), k)
            except ValidationError:
                pass
        if data.get("sign") in ACTED:
            data["who"], data["target"] = fix(p.get("who")), fix(p.get("target"))
            if data["target"] == data["who"]:
                data["target"] = None
        pic = Picture(**data)
        if (pic.place or pic.sign) and (not out or pic != out[-1]):
            out.append(pic)
    return out[:MAX_PICS]
