"""
app/services/music/style_builder.py
───────────────────────────────────
Bảng "Giọng & cảm xúc": nút chọn tiếng Việt -> mô tả phong cách (style) tiếng Anh cho YuE2.

YuE2 đọc thể loại, nhạc cụ, chất giọng, ngôn ngữ và nhịp độ từ chuỗi `style`.
Mô tả càng cụ thể về chất giọng và cảm xúc thì giọng hát càng có hồn.
"""
from app.schemas.music import (
    MusicOption,
    MusicOptionGroup,
    MusicOptionsResponse,
    MusicStyleSelection,
)
from app.services.translators.constants import VIETNAMESE_DIACRITICS_PATTERN

# (id, nhãn, gợi ý, thể loại + nhạc cụ gửi YuE2, nhạc cụ tiếng Việt, chất giọng mặc định, BPM mặc định)
# Giữ ngắn và nhất quán: mỗi dòng nhạc chỉ một thể loại, vài nhạc cụ chính. Chất giọng mặc định chỉ dùng khi
# người dùng không chọn Chất giọng; BPM mặc định chỉ dùng khi không chọn Nhịp độ hoặc tự nhập BPM.
GENRES = [
    ("ballad", "Ballad", "Chậm, sâu lắng",
     "emotional pop ballad, acoustic piano, soft strings", "Piano, dàn dây",
     "warm expressive vocal", 72),
    ("vpop", "Nhạc trẻ (V-pop)", "Trẻ trung, bắt tai",
     "modern V-pop, bright synth, punchy drums, catchy chorus", "Synth, trống điện tử",
     "youthful clear vocal", 105),
    ("bolero", "Bolero", "Trữ tình, hoài cổ",
     "Vietnamese bolero, nylon acoustic guitar, soft rumba beat", "Guitar cổ điển, nhịp rumba",
     "sweet vibrato vocal", 78),
    ("tinh_ca_xua", "Tình ca xưa", "Lãng mạn, thập niên 60–70",
     "vintage love song, grand piano, warm saxophone", "Piano, saxophone",
     "deep storytelling vocal", 68),
    ("folk", "Trữ tình quê hương", "Sáo trúc, đàn tranh",
     "Vietnamese folk ballad, bamboo flute, dan tranh, acoustic guitar", "Sáo trúc, đàn tranh, guitar mộc",
     "sweet folk vocal", 82),
    ("acoustic", "Acoustic", "Mộc, gần gũi",
     "unplugged acoustic, fingerstyle guitar, cajon, live room", "Guitar mộc, trống cajon",
     "raw intimate vocal", 90),
    ("lofi", "Lo-fi chill", "Thư giãn",
     "lo-fi chillhop, Rhodes piano, soft boom-bap drums", "Piano điện, trống nhẹ",
     "airy relaxed vocal", 78),
    ("rnb", "R&B", "Mượt, quyến rũ",
     "smooth R&B, deep sub-bass, electric piano", "Bass sâu, piano điện",
     "soulful vocal with runs", 92),
    ("indie", "Indie", "Tự do, mơ màng",
     "dreamy indie pop, reverb electric guitar, warm bass", "Guitar điện vang, bass",
     "effortless airy vocal", 102),
    ("rock", "Rock", "Mạnh mẽ",
     "alternative rock, overdriven electric guitar, driving drums", "Guitar điện, trống",
     "powerful raspy vocal", 128),
    ("vinahouse", "Remix / Vinahouse", "Quẩy, sôi động",
     "energetic Vinahouse remix, bouncy heavy kick, off-beat bass", "Trống club, bass nảy",
     "bright crisp vocal", 138),
    ("edm", "EDM / Dance", "Sôi động",
     "progressive house EDM, wide supersaw synth, euphoric drop", "Synth, drop",
     "soaring vocal", 126),
    ("hiphop", "Rap / Hip-hop", "Nhịp mạnh",
     "modern hip-hop trap, deep 808 bass, crisp hi-hats", "Trống 808, hi-hat",
     "tight rhythmic rap vocal", 94),
    ("tet", "Nhạc Tết / mùa xuân", "Rộn ràng, vui tươi",
     "upbeat Vietnamese Lunar New Year pop, acoustic guitar, bamboo flute, dan tranh",
     "Guitar mộc, sáo trúc, đàn tranh",
     "joyful energetic vocal", 115),
    ("kids", "Thiếu nhi", "Trong sáng, dễ thuộc",
     "cheerful kids song, ukulele, xylophone, handclaps", "Ukulele, xylophone, vỗ tay",
     "pure clear joyful vocal", 110),
    ("cinematic", "Cinematic", "Hoành tráng",
     "epic cinematic orchestral, sweeping strings, taiko drums", "Dàn nhạc giao hưởng, trống taiko",
     "dramatic soaring vocal", 85),
]

VOCALS = [
    ("female", "Giọng nữ", "", "female lead vocal"),
    ("male", "Giọng nam", "", "male lead vocal"),
    ("duet", "Song ca nam nữ", "", "male and female duet vocals"),
]

TIMBRES = [
    ("breathy", "Thì thầm", "Gần, nhiều hơi", "intimate breathy voice"),
    ("clear", "Trong trẻo", "", "clear bright voice"),
    ("warm", "Ấm áp", "", "warm vocal tone"),
    ("raspy", "Khàn", "Có chất mộc", "slightly raspy textured voice"),
    ("powerful", "Nội lực", "", "powerful full-bodied voice"),
    ("soft", "Nhẹ nhàng", "", "soft gentle delivery"),
]

TECHNIQUES = [
    ("vibrato", "Ngân rung", "", "natural vibrato"),
    ("long_notes", "Ngân dài", "", "long sustained notes"),
    ("melisma", "Luyến láy", "", "melismatic runs"),
    ("falsetto", "Giọng gió", "Falsetto", "falsetto high notes"),
    ("belting", "Đẩy cao", "Bùng nổ ở điệp khúc", "strong belting in the chorus"),
    ("adlibs", "Tiếng đệm", "oh, yeah, la la", "expressive ad-libs"),
    ("harmony", "Hát bè", "", "layered backing harmonies"),
]

EMOTIONS = [
    ("aching", "Day dứt", "", "aching and vulnerable"),
    ("tearful", "Nghẹn ngào", "", "tearful and heartbroken"),
    ("nostalgic", "Hoài niệm", "", "nostalgic and bittersweet"),
    ("romantic", "Lãng mạn", "", "tender and romantic"),
    ("lonely", "Cô đơn", "", "lonely and melancholic"),
    ("hopeful", "Hy vọng", "", "hopeful and uplifting"),
    ("happy", "Vui tươi", "", "joyful and carefree"),
    ("passionate", "Cháy bỏng", "", "passionate and intense"),
    ("peaceful", "Bình yên", "", "calm and peaceful"),
]

# Hai cảm xúc khác nhóm trái ngược nhau (buồn ↔ vui, êm ↔ cháy) làm giọng hát "trung bình cộng", nghe nhạt
EMOTION_MOODS = {
    "aching": "sad", "tearful": "sad", "lonely": "sad", "nostalgic": "sad",
    "happy": "bright", "hopeful": "bright",
    "peaceful": "calm", "passionate": "intense",
    "romantic": "",
}
_OPPOSITE_MOODS = {("sad", "bright"), ("bright", "sad"), ("calm", "intense"), ("intense", "calm")}
MAX_EMOTIONS = 2


def coherent_emotions(ids) -> list[str]:
    """Giữ tối đa 2 cảm xúc hợp nhau, theo thứ tự đã chọn; cảm xúc trái với cái đã giữ thì bỏ."""
    kept: list[str] = []
    for emotion in dict.fromkeys(ids or []):
        if emotion not in EMOTION_MOODS or len(kept) >= MAX_EMOTIONS:
            continue
        mood = EMOTION_MOODS[emotion]
        if any((mood, EMOTION_MOODS[k]) in _OPPOSITE_MOODS for k in kept):
            continue
        kept.append(emotion)
    return kept


ARCS = [
    ("build", "Nhẹ → bùng nổ", "Verse nhẹ, điệp khúc vỡ òa",
     "soft verses building to a soaring chorus"),
    ("intimate", "Nhẹ nhàng suốt bài", "", "restrained and intimate throughout"),
    ("energetic", "Sôi động suốt bài", "", "high energy from start to finish"),
    ("slow_burn", "Cao trào cuối bài", "Dồn nén rồi vỡ ở cuối",
     "slow build to a big final chorus"),
]

TEMPOS = [
    ("slow", "Chậm", "~70 BPM", "slow tempo, 70 BPM"),
    ("medium", "Vừa", "~95 BPM", "mid tempo, 95 BPM"),
    ("fast", "Nhanh", "~125 BPM", "fast tempo, 125 BPM"),
]

LENGTHS = [
    ("short", "Ngắn (~1 phút)", "1 Verse + 1 Chorus"),
    ("medium", "Vừa (~2–3 phút)", "2 Verse, Pre-Chorus, Bridge, 3 Chorus"),
    ("full", "Đầy đủ (~4 phút)", "2 Verse, Pre-Chorus, Bridge dài, điệp khúc cuối lặp 2 lần"),
]

_LOOKUP = {
    "genre": {g[0]: g for g in GENRES},
    "vocal": {v[0]: v for v in VOCALS},
    "timbres": {t[0]: t for t in TIMBRES},
    "techniques": {t[0]: t for t in TECHNIQUES},
    "emotions": {e[0]: e for e in EMOTIONS},
    "arc": {a[0]: a for a in ARCS},
    "tempo": {t[0]: t for t in TEMPOS},
}

MAX_STYLE_CHARS = 1000


def get_options() -> MusicOptionsResponse:
    def group(key: str, label: str, items, multi: bool) -> MusicOptionGroup:
        options = []
        for i in items:
            option = MusicOption(id=i[0], label=i[1], hint=i[2], prompt=i[3], mood=EMOTION_MOODS.get(i[0], "")
                                 if key == "emotions" else "")
            if key == "genre":
                option.detail, option.vocal_prompt, option.bpm = i[4], i[5], i[6]
            options.append(option)
        limit = _GROUP_LABELS[key][1] if multi else 0
        return MusicOptionGroup(key=key, label=label, multi=multi, options=options, limit=limit)

    return MusicOptionsResponse(
        groups=[
            group("genre", "Dòng nhạc", GENRES, False),
            group("vocal", "Giọng hát", VOCALS, False),
            group("timbres", "Chất giọng", TIMBRES, True),
            group("techniques", "Kỹ thuật", TECHNIQUES, True),
            group("emotions", "Cảm xúc", EMOTIONS, True),
            group("arc", "Diễn biến", ARCS, False),
            group("tempo", "Nhịp độ", TEMPOS, False),
        ],
        lengths=[MusicOption(id=i[0], label=i[1], hint=i[2]) for i in LENGTHS],
    )


def detect_language(lyrics: str) -> str:
    """YuE2 cần biết ngôn ngữ hát trong `style`."""
    if VIETNAMESE_DIACRITICS_PATTERN.search(lyrics or ""):
        return "Vietnamese"
    if any("\u4e00" <= ch <= "\u9fff" for ch in lyrics or ""):
        return "Mandarin Chinese"
    return "English"


def _pick(group: str, ids) -> list[str]:
    table = _LOOKUP[group]
    if isinstance(ids, str):
        ids = [ids]
    return [table[i][3] for i in (ids or []) if i in table]


def build_style(selection: MusicStyleSelection, lyrics: str) -> str:
    """Ghép các lựa chọn thành chuỗi style tiếng Anh, ví dụ:
    'Vietnamese, heartfelt pop ballad, ..., female lead vocal, intimate breathy voice, natural vibrato, ..., 70 BPM'"""
    language = detect_language(lyrics)
    custom = " ".join(selection.prompt.split()).strip(" ,")
    if custom:
        # Người dùng tự viết/dán prompt: dùng nguyên văn, chỉ thêm ngôn ngữ hát nếu prompt chưa nhắc tới
        text = custom if language.lower() in custom.lower() else f"{language}, {custom}"
        return text[:MAX_STYLE_CHARS]
    genre = _LOOKUP["genre"].get(selection.genre or "")
    # Dòng nhạc đã nêu ngôn ngữ (vd "Vietnamese bolero") thì không lặp lại ở đầu
    parts: list[str] = [] if genre and language.lower() in genre[3].lower() else [language]
    if genre:
        parts.append(genre[3])
    parts += _pick("vocal", selection.vocal)
    timbres = _pick("timbres", selection.timbres)
    # Chọn Chất giọng thì dùng lựa chọn đó, không thì dùng chất giọng hợp với dòng nhạc (tránh 2 chất giọng trái nhau)
    parts += timbres or ([genre[5]] if genre else [])
    parts += _pick("techniques", selection.techniques)
    parts += _pick("emotions", coherent_emotions(selection.emotions))
    parts += _pick("arc", selection.arc)
    if selection.instruments.strip():
        parts.append(selection.instruments.strip())
    if selection.extra.strip():
        parts.append(selection.extra.strip())
    if selection.bpm:
        parts.append(f"{selection.bpm} BPM")  # BPM tự nhập ưu tiên hơn nút Nhịp độ
    elif selection.tempo:
        parts += _pick("tempo", selection.tempo)
    elif genre:
        parts.append(f"{genre[6]} BPM")  # nhịp chuẩn của dòng nhạc
    if len(parts) == 1 and not genre:
        # Không chọn gì: mặc định một bản ballad có cảm xúc
        parts += ["heartfelt pop ballad, expressive lead vocal, natural vibrato, emotional chorus"]
    style = ", ".join(p.strip().strip(",") for p in parts if p and p.strip())
    return style[:MAX_STYLE_CHARS]


_GROUP_LABELS = {
    "genre": ("Dòng nhạc", 1), "vocal": ("Giọng hát", 1), "timbres": ("Chất giọng", 2),
    "techniques": ("Kỹ thuật hát", 3), "emotions": ("Cảm xúc", MAX_EMOTIONS), "arc": ("Diễn biến", 1), "tempo": ("Nhịp độ", 1),
}
_SINGLE = {"genre", "vocal", "arc", "tempo"}


def catalog_for_prompt() -> str:
    """Danh sách id phong cách cho Gemini chọn (id: nhãn – gợi ý)."""
    lines = []
    for group, (label, limit) in _GROUP_LABELS.items():
        items = "; ".join(
            f"{i[0]} = {i[1]}{f' ({i[2]})' if i[2] else ''}" for i in _LOOKUP[group].values()
        )
        kind = "chọn 1 id" if group in _SINGLE else f"chọn 1–{limit} id"
        if group == "emotions":
            kind += ", không chọn 2 cảm xúc trái ngược nhau (buồn với vui, bình yên với cháy bỏng)"
        lines.append(f'- "{group}" ({label}, {kind}): {items}')
    return "\n".join(lines)


def sanitize_ai_selection(raw: object) -> MusicStyleSelection:
    """Giữ lại các id hợp lệ trong phong cách Gemini đề xuất."""
    data = raw if isinstance(raw, dict) else {}
    picked: dict[str, object] = {}
    for group, (_, limit) in _GROUP_LABELS.items():
        value = data.get(group)
        table = _LOOKUP[group]
        if group in _SINGLE:
            if isinstance(value, list):
                value = value[0] if value else None
            picked[group] = value if isinstance(value, str) and value in table else None
        else:
            values = value if isinstance(value, list) else [value]
            picked[group] = [v for v in dict.fromkeys(values) if isinstance(v, str) and v in table][:limit]
    picked["emotions"] = coherent_emotions(picked.get("emotions"))
    return MusicStyleSelection(**picked)


def merge_selection(user: MusicStyleSelection, ai: MusicStyleSelection) -> MusicStyleSelection:
    """Phần người dùng đã chọn giữ nguyên; phần để trống lấy theo AI."""
    merged = user.model_copy(deep=True)
    for group in _GROUP_LABELS:
        if not getattr(merged, group):
            setattr(merged, group, getattr(ai, group))
    # Đã tự nhập BPM thì không cần nút Nhịp độ. Có dòng nhạc mà người dùng không tự chọn nhịp thì dùng BPM chuẩn
    # của dòng nhạc đó, không lấy nhịp AI chọn (vd nhạc Tết 115 BPM, không phải "Vừa" 95 BPM)
    if merged.bpm or (merged.genre and not user.tempo):
        merged.tempo = user.tempo
    return merged


def describe_selection(selection: MusicStyleSelection) -> str:
    """Mô tả tiếng Việt ngắn của lựa chọn (đưa vào prompt Gemini viết lời)."""
    labels: list[str] = []
    for group, value in (
        ("genre", selection.genre), ("vocal", selection.vocal), ("timbres", selection.timbres),
        ("techniques", selection.techniques), ("emotions", selection.emotions), ("arc", selection.arc),
        ("tempo", selection.tempo),
    ):
        ids = [value] if isinstance(value, str) else (value or [])
        labels += [_LOOKUP[group][i][1] for i in ids if i in _LOOKUP[group]]
    if selection.prompt.strip():
        labels.append(f"prompt phong cách: {selection.prompt.strip()[:300]}")
    return ", ".join(labels)
