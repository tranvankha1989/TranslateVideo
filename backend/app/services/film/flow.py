"""Nối nơi chốn và giờ giấc giữa các cảnh liền nhau, để người xem luôn biết chuyện đang ở đâu."""
import re
import unicodedata

from app.schemas.film import FilmScene

from .engine.backgrounds import TIMED as INLAND
from .engine.deep import is_place

BAY = ("sunset", "dawn", "night")  # ba bức này cùng là vịnh đá, chỉ khác giờ
SEA = r"\b(biển|vịnh|bờ|bãi|sóng|thuyền|bến|đảo|mỏm đá)\b"
NIGHT = r"\bđêm\b|\btrăng\b|\bkhuya\b|trời (vừa |đã |sập |chập )?tối|tối (mịt|đen|om)|canh (ba|hai|tư)\b"
DUSK = r"\bchiều\b|hoàng hôn|nhá nhem|chạng vạng|xế bóng|chập tối"
DAY = r"\bsáng (sớm|hôm|mai|ra)|bình minh|buổi sáng|ban ngày|\btrưa\b|mặt trời lên|nắng"
PLACE = {"sunset": "vịnh đá lúc hoàng hôn", "dawn": "vịnh đá buổi sáng", "night": "vịnh đá ban đêm", "harbor": "bến thuyền", "bamboo": "rừng trúc", "snow": "núi tuyết",
         "red": "nơi trời đỏ máu", "abyss": "ma vực", "ruins": "chiến trường tàn", "storm": "nơi giông bão", "forest": "rừng già",
         "village": "làng quê", "street": "phố cổ", "camp": "doanh trại", "hall": "đại điện", "cave": "hang động", "peak": "đỉnh núi", "river": "bờ suối", "desert": "sa mạc"}
HOUR = {"day": "ban ngày", "dusk": "chiều tối", "night": "ban đêm"}


def guess_hour(text: str):
    """Giờ được nhắc tới đầu tiên trong lời tả."""
    text = unicodedata.normalize("NFC", text).lower()
    found = [(m.start(), h) for h, rule in (("night", NIGHT), ("dusk", DUSK), ("day", DAY)) if (m := re.search(rule, text))]
    return min(found)[1] if found else None


def said(s: FilmScene) -> str:
    return unicodedata.normalize("NFC", " ".join((s.title, s.caption, s.context))).lower()


def people(s: FilmScene) -> set:
    return {w for b in s.beats for w in (b.who, b.target) if w}


def photo(s: FilmScene) -> bool:
    """Ảnh nền người dùng tự chọn cho riêng cảnh này, không phải tranh bối cảnh của phim."""
    return bool(s.background_image) and not is_place(s.background_image)


def spot(s: FilmScene) -> str:
    """Cảnh này ở đâu, không kể giờ giấc."""
    return s.place or (s.background_image if photo(s) else "bay" if s.background in BAY else s.background)


def label(s: FilmScene, names: dict[str, str] | None = None) -> str:
    if s.place and s.place in (names or {}):
        return f"«{names[s.place]}»" + (f" ({HOUR[s.hour]})" if s.hour else "")
    if photo(s):
        return "nơi trong ảnh của bạn" + (f" ({HOUR[s.hour]})" if s.hour else "")
    return PLACE[s.background] + (f" ({HOUR[s.hour]})" if s.hour and s.background in INLAND else "")


def mend(scenes: list[FilmScene]) -> dict[str, dict]:
    """Những cảnh nên đổi nơi chốn hoặc giờ để liền mạch với cảnh trước: mã cảnh -> phần cần đổi.

    "Đêm trăng" của app là bờ vịnh; kịch bản chỉ muốn nói trời đã tối thì cả nhóm vẫn phải ở chỗ cũ."""
    out, prev = {}, None
    for s in scenes:
        text, own = said(s), guess_hour(f"{s.caption}. {s.context}")
        patch = {}
        stay = prev is not None and (photo(prev) or prev.background in INLAND) and not photo(s) and not s.place and s.hour is None
        if stay and s.background in BAY and not re.search(SEA, text) and people(s) & people(prev) and (s.background == "night" or own):
            hour = own or "night"
            patch = {"background": prev.background, "background_image": prev.background_image, "background_frame": prev.background_frame, "place": prev.place, "hour": hour}
        elif s.hour is None and (photo(s) or s.background in INLAND):
            same = prev is not None and spot(s) == spot(prev)
            hour = own or (prev.hour if same and not s.caption.strip() else None)
            if hour and (hour != "day" or same and prev.hour):
                patch = {"hour": hour}
        s = s.model_copy(update=patch)
        if patch:
            out[s.id] = {**patch, "background_frame": patch["background_frame"].model_dump() if patch.get("background_frame") else None} if "background" in patch else patch
        prev = s
    return out


def join(scenes: list[FilmScene]) -> list[FilmScene]:
    """Kịch bản vừa viết hoặc vừa dán vào: nối luôn, không cần hỏi."""
    fix = mend(scenes)
    return [FilmScene(**{**s.model_dump(), **fix[s.id]}) if s.id in fix else s for s in scenes]


def jumps(scenes: list[FilmScene], names: dict[str, str] | None = None) -> dict[str, str]:
    """Cảnh đổi hẳn nơi chốn mà không có chữ hiện, lời kể hay ai rời đi báo trước."""
    out = {}
    for a, b in zip(scenes, scenes[1:]):
        told = b.caption.strip() or any(x.type == "narrate" for x in [*a.beats[-1:], *b.beats[:1]])
        if spot(a) != spot(b) and not told and people(a) & people(b):
            out[b.id] = f"Cảnh trước ở {label(a, names)}, cảnh này đã sang {label(b, names)} mà chưa có gì báo cho người xem."
    for s in scenes:
        if note := unexplained(s):
            out[s.id] = f"{out[s.id]} {note}" if s.id in out else note
    return out


# ── Ai đang đứng ở đâu, đọc từ lời tả của cảnh ──────────────────────────────
HERE = r"đứng|ngồi|quỳ|nằm|dựa|ở giữa|bên trái|bên phải|sau lưng|phía sau|phía trước|đi sau|bước|ôm|cầm|giơ|đặt tay|kéo|đỡ|cõng|canh|đang|ngủ"
AWAY = r"sắp|chưa|vắng|hình dáng|giả dạng|thật ra|nhớ|đã chết|đã đi|bỏ đi|rời|không còn|nơi khác|mất tích|biến mất|từng|kể về|đi tìm|chờ|đợi|(đã|còn|bỏ|để) trống|trống (không|trơn|rỗng|hoác)"
FROZEN = r"băng[^.;]{0,40}(leo|phủ|bọc|khoá|khóa|bám|trói|đóng|kín)|(đóng|hoá|hóa|kẹt trong|chôn trong|phủ) băng|đông cứng"
THAWED = r"(kéo|cứu)[^.;]{0,24}ra|thoát|băng[^.;]{0,20}(tan|vỡ|rã)|sắp|suýt"
THING = r"\b(hang|động|vách|cửa|cổng|tường|nền|hồ|sông|suối|núi|thác|đất|mái|trần|cột|cầu|lối|đường|tảng|đá|rừng|cây|sàn|mặt nước|mặt đất)\b"
BODY = r"\b(chân(?! (?:núi|đồi|tường|thác|cầu|vách))|tay|người|thân|vai|ngực|gối)\b"
SIDES = {"bên trái": -1, "phía trái": -1, "bên phải": 1, "phía phải": 1, "ở giữa": 0, "đứng giữa": 0}


def _iced(line: str, who: str):
    """Chỗ trong câu nói có NGƯỜI bị băng khoá. "Trong hang đá đóng băng, A đứng", "cửa đá bị băng bịt kín" là tả nơi chốn, không phải người."""
    for m in re.finditer(FROZEN, line):
        near = re.split(rf",|\b(?:{who})\b", line[:m.start()])[-1]  # phần chữ ngay trước, tính từ tên người hay dấu phẩy gần nhất
        body = re.search(BODY, near + m.group(0))
        if not body and (re.search(THING, near) or re.match(rf"\s*(?:trên |khắp |cả |các |những |lên |quanh )*{THING}", line[m.end():])):
            continue
        return m
    return None


def roles(text: str, names: dict[str, str]) -> tuple[list[str], list[str], dict[str, int]]:
    """Đọc lời tả: (người có mặt, người bị đóng băng, ai đứng bên nào). names: tên -> mã nhân vật."""
    names = {unicodedata.normalize("NFC", n).lower(): i for n, i in names.items() if n.strip()}
    if not names:
        return [], [], {}
    who = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    word = re.compile(rf"\b({who})\b|({'|'.join(SIDES)})|(đối diện|trước mặt|chắn trước|kề sát)")
    here, frozen, side = [], [], {}
    for line in re.split(r"[.;!?\n]+", unicodedata.normalize("NFC", text).lower()):
        found = [names[n] for n in re.findall(rf"\b({who})\b", line)]
        away = re.search(AWAY, line)
        if not away and re.search(HERE, line):
            here += [i for i in found if i not in here]
        m = _iced(line, who) if found and not re.search(THAWED, line) else None
        if m:  # người được nhắc gần chỗ có băng nhất
            ahead = re.findall(rf"\b({who})\b", line[line.rfind(",", 0, m.start()) + 1:m.start()])  # "A bị băng khoá, B chạy tới": A bị, không phải B
            if ahead and (re.search(r"\bbị\s*$", line[:m.start()]) or not re.search(rf"\b({who})\b", line[m.end():].split(",")[0])):
                i = names[ahead[-1]]
            else:
                i = names[min(re.finditer(rf"\b({who})\b", line), key=lambda k: abs(k.start() - m.end())).group(1)]
            frozen += [i] if i not in frozen else []
        if away:
            continue
        group = []
        for m in word.finditer(line):
            if m.group(1):
                group.append(names[m.group(1)])
            elif m.group(2):
                for i in group:
                    side.setdefault(i, SIDES[m.group(2)])
                group = []
            else:
                group = []
    return here, frozen, side


def postures(text: str, names: dict[str, str], seat: str = "kneel") -> dict[str, str]:
    """Lời tả nói rõ ai đang đứng, ngồi hay nằm lúc mở cảnh: mã nhân vật -> "stand", "kneel", "down", "sleep". seat: gọi người đang ngồi là gì."""
    names = {unicodedata.normalize("NFC", n).lower(): i for n, i in names.items() if n.strip()}
    if not names:
        return {}
    who = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    word = re.compile(rf"\b((?:{who})(?:(?: và | cùng | với |, )(?:{who}))*)\b|\b(đứng dậy|đứng|bước|đi sau|đi trước|chạy)\b|\b(quỳ|ngồi|khuỵu)\b|\b(nằm|bất tỉnh|ngất)\b|\b(ngủ)\b|\b((?:hai|ba|bốn|mấy|những|các) (?:người|bạn|đồng đội|kẻ)|người (?:kia|khác|còn lại)|mọi người|đồng đội)\b")
    out = {}
    for line in re.split(r"[.;!?\n]+", unicodedata.normalize("NFC", text).lower()):
        if re.search(AWAY, line):
            continue
        group: list[str] = []
        others = False  # "hai người kia đã ngủ": người ngủ không phải những người vừa gọi tên
        for m in word.finditer(line):
            if m.group(6):
                others = True
            elif m.group(5) and others:
                continue
            elif m.group(1):
                others = False
                group = re.findall(rf"\b({who})\b", m.group(1))
                if ", " in m.group(1) and " và " not in m.group(1):  # "xem tay cho A, B ngồi cạnh": chỉ B ngồi
                    group = group[-1:]
            elif not re.search(r"\b(không|chưa|khỏi|đừng|mất|khó|giả vờ|tỉnh)( chịu| thể| thèm| dám)? $", line[:m.start()]):
                for i in group:
                    out[names[i]] = "stand" if m.group(2) else seat if m.group(3) == "ngồi" else "kneel" if m.group(3) else "down" if m.group(4) else "sleep"
    return out


def staging(s: FilmScene, names: dict[str, str], order: list[str], moved: bool) -> tuple[list[str], list[str], dict[str, int]]:
    """(người đứng đó mà không có việc làm, người bị đóng băng, bên trái hay phải) lúc mở cảnh."""
    acts = [b for b in s.beats if b.type != "narrate"]
    here, frozen, side = roles(s.context, names) if any(b.who for b in acts) else ([], [], {})
    comes = {b.who for b in acts if b.type == "enter"}
    frozen = [i for i in (frozen if s.stuck is None else s.stuck) if i in names.values() and i not in comes]
    here = [i for i in (here if s.extras is None else s.extras) if i in names.values()]
    if not moved:  # lời tả nói ngược với chỗ đứng khán giả vừa thấy thì tin vào hình
        rank = [side[i] for i in order if i in side]
        if any(a > b for k, a in enumerate(rank) for b in rank[k + 1:]):
            side = {}
    return list(dict.fromkeys([*here, *frozen])), frozen, side


def unexplained(s: FilmScene) -> str:
    """Có người bỗng dưng bị thương mà cả cảnh không ai đánh, cũng không nhắc tới vết thương nào."""
    told = re.search(r"vết thương|rách|gân|độc|sốt|kiệt sức|quá sức|đau|máu|thương cũ|phản phệ", " ".join([s.context.lower(), *(b.text.lower() for b in s.beats)]))
    for k, b in enumerate(s.beats):
        if b.type == "hurt" and not told and not any(x.target == b.who and x.type in ("fight", "special", "shoot", "finish", "pet") for x in s.beats[:k]):
            return "Có người bị thương mà người xem không biết vì sao. Thêm một đòn trúng người đó, hoặc một câu nói tới vết thương cũ trước lúc ấy."
    return ""


BACK = re.compile(r"đường về|(?:quay|trở) (?:về|lại) (?:làng|núi|nhà|môn phái|sơn môn|trại|thành)", re.I)
ONWARD = re.compile(r"lên đường|tiếp tục đi|đi tiếp|khởi hành", re.I)


def heading(s: FilmScene, now: int) -> int:
    """Chuyến đi đang về phía nào khi vào cảnh này: đi tới thì sang phải, đường về thì sang trái, không nói gì thì giữ nguyên."""
    if any(p.sign in ("journey", "fly") for b in s.beats for p in b.pics) or ONWARD.search(f"{s.title}. {s.caption}"):
        return 1
    return -1 if BACK.search(f"{s.title}. {s.caption}. {s.context}") else now


def seated(text: str, names: dict[str, str]) -> list[str]:
    """Ai đang NGỒI lúc mở cảnh: ngồi co gối nghỉ ngơi, khác với quỳ."""
    return sorted(i for i, how in postures(text, names, "seat").items() if how == "seat")
