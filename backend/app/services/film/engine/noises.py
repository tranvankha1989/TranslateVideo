"""Kho tiếng động: tiếng vang lên một lần (sói hú, chuông, ma rên...) và tiếng nền chạy suốt cảnh (chim, suối, sóng, chợ...)."""
import re

# id: (tên hiện cho người dùng, cách nói trong lời kể, tệp trong assets/sfx, độ to, tốc độ phát, người nghe phản ứng: fear sợ / turn quay lại nhìn / None)
POINTS = {
    "wolf": ("Sói hú", r"sói (?:tru|hú)|tiếng (?:chó )?sói|hú dài", "wolf", .5, 1, "fear"),
    "dog": ("Chó sủa", r"chó (?:sủa|cắn ran)|tiếng chó", "dog", .5, 1, "turn"),
    "owl": ("Cú kêu", r"cú (?:mèo )?(?:kêu|rúc)|tiếng cú", "owl", .5, 1, "turn"),
    "crow": ("Quạ kêu", r"quạ (?:đen )?kêu|tiếng quạ|đàn quạ", "crow", .45, 1, "turn"),
    "rooster": ("Gà gáy", r"gà (?:trống )?gáy|tiếng gà", "rooster", .4, 1, None),
    "horse": ("Ngựa hí", r"ngựa hí|tiếng ngựa", "horse", .55, 1, "turn"),
    "gallop": ("Vó ngựa", r"vó ngựa|ngựa phi|phi ngựa", "gallop", .8, 1, "turn"),
    "wings": ("Chim vỗ cánh", r"vỗ cánh|chim (?:bay vụt|giật mình|tan tác)", "wings", .8, 1, "turn"),
    "bats": ("Dơi", r"tiếng dơi|đàn dơi|bầy dơi", "bats", .6, 1, "fear"),
    "ghost": ("Ma rên", r"ma (?:rên|kêu|khóc)|tiếng ma|oan hồn|hồn ma|quỷ khóc|âm hồn", "ghost", .5, 1, "fear"),
    "zombie": ("Xác sống gầm gừ", r"xác sống|zombie|cương thi|thây ma", "zombie", .7, .8, "fear"),
    "roar": ("Quái thú gầm", r"(?:thú|hổ|cọp|rồng|quái vật|yêu thú|ma thú|gấu|sư tử|quỷ dữ) (?:\w+ ){0,2}(?:gầm|rống)|tiếng (?:gầm|rống)|gầm vang|gầm lên", "roar", .8, .42, "fear"),
    "growl": ("Gầm gừ", r"gầm gừ|tiếng gừ", "growl", .6, .6, "fear"),
    "laugh": ("Cười nham hiểm", r"cười (?:nham hiểm|gằn|man rợ|ma quái|ghê rợn|điên dại)|tiếng cười (?:lạnh|the thé|rợn)", "laugh", .5, .92, "fear"),
    "scream": ("Tiếng thét", r"tiếng (?:la )?(?:hét|thét)|thét lên|hét thất thanh|la thất thanh", "scream", .4, 1, "fear"),
    "baby": ("Trẻ khóc", r"(?:trẻ|đứa bé|em bé|hài nhi|trẻ con|trẻ nhỏ) (?:\w+ ){0,1}khóc|tiếng khóc trẻ", "baby", .45, 1, "turn"),
    "door": ("Cửa kẽo kẹt", r"cửa (?:\w+ ){0,2}(?:kẽo kẹt|cọt kẹt|kẹt|hé mở|mở ra)|kẽo kẹt|cót két", "door", .6, 1, "turn"),
    "gong": ("Chiêng", r"tiếng (?:chiêng|cồng)|(?:chiêng|cồng) (?:vang|nổi)", "gong", .55, .9, "turn"),
    "bell": ("Chuông", r"tiếng chuông|chuông (?:chùa|vang|ngân|đổ)", "bell", .6, .86, "turn"),
    "heart": ("Tim đập", r"tim đập|nhịp tim", "", 1, 1, None),
}
OLD = {  # những tiếng app có từ trước, dựng ở mixer.py
    "thunder": ("Tiếng sấm", r"sấm (?:nổ|rền|vang)|tiếng sấm|sấm sét"), "gale": ("Gió rít", r"gió (?:rít|gào|hú)|cuồng phong"), "rock": ("Đá lở", r"đá (?:lở|sập|rơi|đổ)|sập xuống|sụp đổ"),
    "boom": ("Tiếng nổ", r"tiếng nổ|nổ tung|nổ vang|phát nổ"), "clang": ("Binh khí va nhau", r"tiếng (?:binh khí|kiếm va|gươm)|(?:gươm|kiếm|đao) (?:va|chạm) nhau|binh khí va"), "drum": ("Tiếng trống", r"tiếng trống|trống trận|hồi trống"),
    "step": ("Tiếng bước chân", r"tiếng bước chân"), "splash": ("Tiếng nước", r"rơi xuống (?:nước|sông|biển|suối|hồ)|nước bắn|tõm"),
}
EFFECTS = {  # hiệu ứng nhìn thấy là chính, xem cues.py: (tên, cách viết trong kịch bản)
    "quake": ("Đất rung", r"động đất|đất rung|rung chuyển|rung lắc"), "dark": ("Trời tối sầm", r"tối sầm|trời tối|mây đen"), "glow": ("Ánh sáng lóe lên", r"ánh sáng|lóe sáng|loé sáng|chói sáng|hào quang"),
}
MORE = {"thunder": r"sấm|sét|chớp", "gale": r"gió lốc|gió mạnh|gió lớn|lốc xoáy", "boom": r"nổ lớn|vụ nổ", "rock": r"đá rơi|sạt lở"}  # cách gọi khác ở dòng [Hiệu ứng]
NAMES = {k: v[0] for k, v in (OLD | EFFECTS | POINTS).items()}
TELLS = {k: v[1] for k, v in (OLD | POINTS).items()}
WRITTEN = {k: v if v.startswith("Tiếng") or k in EFFECTS else "Tiếng " + v[0].lower() + v[1:] for k, v in NAMES.items()}  # tên trong mẫu kịch bản

# Tiếng nền: id -> (tên, từ hay gặp trong ô ngữ cảnh, độ to)
BEDS = {
    "birds": ("Chim hót", r"chim (?:hót|kêu|ríu rít)|tiếng chim", .75),
    "insects": ("Côn trùng đêm", r"côn trùng|tiếng dế|dế kêu|ve kêu", .5),
    "frogs": ("Ếch nhái", r"ếch|nhái", .45),
    "stream": ("Suối chảy", r"suối|khe nước|nước chảy|bờ sông|dòng sông", .7),
    "falls": ("Thác nước", r"thác nước|chân thác|ngọn thác", .8),
    "sea": ("Sóng biển", r"sóng (?:biển|vỗ|xô)|bờ biển|bãi biển|bến cảng|vịnh", .9),
    "leaves": ("Lá xào xạc", r"xào xạc|lá reo|rừng trúc|rừng tre", .6),
    "breeze": ("Gió nhẹ", r"gió nhẹ|gió thổi|gió lùa", .5),
    "cave": ("Hang sâu", r"trong hang|hang động|lòng hang|địa đạo", .7),
    "crowd": ("Chợ, đám đông", r"\bchợ\b|đông đúc|đám đông|tấp nập|quán trọ|tửu lâu|tửu quán", .5),
    "fire": ("Lửa cháy", r"đống lửa|bếp lửa|lửa trại|ngọn lửa|đuốc", .7),
    "spooky": ("Rờn rợn", r"nghĩa địa|bãi tha ma|ma quái|quỷ khí|âm u|ghê rợn|nhà hoang", .8),
}
MOST = 3
DAY = {
    "sunset": "sea", "dawn": "sea", "night": "sea insects", "harbor": "sea", "bamboo": "leaves birds", "snow": "breeze", "red": "breeze spooky", "abyss": "spooky fire", "ruins": "breeze", "storm": "breeze",
    "forest": "birds leaves", "village": "birds breeze", "street": "crowd", "camp": "fire breeze", "hall": "", "cave": "cave", "peak": "breeze", "river": "falls birds", "desert": "breeze",
}
DARK = {"bamboo": "leaves insects", "forest": "insects leaves", "village": "insects frogs", "street": "insects", "river": "falls frogs", "dawn": "sea insects", "sunset": "sea insects"}
FAR = {"forest": ("owl", "wolf"), "bamboo": ("owl",), "village": ("dog",), "ruins": ("crow", "crow"), "peak": ("wolf",), "red": ("crow", "wolf"), "abyss": ("ghost", "growl"), "cave": ("bats",), "snow": ("wolf",)}  # thỉnh thoảng vọng lại từ xa
NIGHT_ONLY = ("owl", "wolf", "dog")
NOT = re.compile(r"(?:không|chẳng|chưa|im|vắng|bặt|hết|ngừng|đừng)(?: \w+){0,3} ?$")


def _photo(scene: dict) -> bool:
    """Ảnh nền riêng của người dùng, không rõ là nơi nào; tranh bối cảnh của phim thì vẫn biết nơi."""
    return bool(scene.get("background_image")) and not scene["background_image"].startswith("canh_")


def around(scene: dict) -> list[str]:
    """Tiếng nền hợp với nơi chốn, giờ giấc, thời tiết và lời tả của cảnh."""
    place, hour = scene.get("background") or "sunset", scene.get("hour")
    dark = hour in ("night", "dusk") or place == "night"
    got = [] if _photo(scene) else ((dark and DARK.get(place)) or DAY.get(place, "breeze")).split()
    told = [k for k, (_, words, _) in BEDS.items() if spoken(words, scene.get("context") or "")]
    if scene.get("rain") or place == "storm":  # mưa gió lớn thì chim chóc côn trùng im tiếng
        got, told = ([k for k in ks if k not in ("birds", "insects", "frogs")] for ks in (got, told))
    if "stream" in told and "falls" in got:
        told.remove("stream")
    return list(dict.fromkeys([*told, *got]))[:MOST]


def beds(scene: dict) -> list[str]:
    own = scene.get("ambient")
    return around(scene) if own is None else [k for k in own if k in BEDS]


def distant(scene: dict) -> tuple[str, ...]:
    """Tiếng lẻ vọng từ xa cho cảnh có hồn; người dùng tự chọn tiếng nền thì thôi."""
    if scene.get("ambient") is not None or scene.get("rain") or _photo(scene):
        return ()
    dark = scene.get("hour") in ("night", "dusk")
    return tuple(k for k in FAR.get(scene.get("background"), ()) if dark or k not in NIGHT_ONLY)


def spoken(words: str, text: str):
    """Câu văn có nói tới tiếng này không; "không một tiếng chim" thì không tính."""
    text = text.lower()
    return next((m for m in re.finditer(words, text) if not NOT.search(text[:m.start()])), None)


def heard(text: str) -> list[tuple[float, str]]:
    """Tiếng động được nhắc tới trong một câu, kèm chỗ của nó trong câu (0 tới 1)."""
    found = sorted((m.start() / max(1, len(text)), k) for k, words in TELLS.items() if (m := spoken(words, text)))
    if any(k == "roar" for _, k in found):
        found = [x for x in found if x[1] != "growl"]
    return found


def named(text: str):
    """Tên tiếng động viết trong kịch bản -> mã."""
    low = text.lower()
    exact = [k for k, v in NAMES.items() if re.search(rf"\b{re.escape(v.lower().replace('tiếng ', ''))}\b", low)]
    if exact:
        return max(exact, key=lambda k: len(NAMES[k]))
    return next((k for _, k in heard(text)), None) or next((k for k, w in [*MORE.items(), *((k, v[1]) for k, v in EFFECTS.items())] if re.search(rf"\b(?:{w})\b", low)), None)


def named_beds(text: str) -> list[str]:
    low = text.lower()
    return [k for k, (name, words, _) in BEDS.items() if name.lower() in low or re.search(words, low)][:MOST]
