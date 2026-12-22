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

# (id, nhãn tiếng Việt, gợi ý ngắn, mô tả tiếng Anh gửi cho model, nhạc cụ đi kèm bằng tiếng Việt)
GENRES = [
    ("ballad", "Ballad", "Chậm, sâu lắng",
     "heartfelt pop ballad, soft felt piano, warm acoustic guitar, lush strings swell in the chorus",
     "Piano, guitar mộc, dàn dây"),
    ("vpop", "Nhạc trẻ (V-pop)", "Trẻ trung, bắt tai",
     "modern V-pop, bright synths, punchy drums, catchy hook, polished pop production",
     "Synth, trống điện tử, bass"),
    ("bolero", "Bolero", "Trữ tình, hoài cổ",
     "Vietnamese bolero, slow romantic rumba-bolero rhythm, nylon-string classical guitar arpeggios, "
     "soft strings, gentle accordion, nostalgic",
     "Guitar cổ điển, dàn dây, accordion"),
    ("tinh_ca_xua", "Tình ca xưa", "Lãng mạn, thập niên 60–70",
     "vintage Vietnamese romantic ballad, 1960s-70s Saigon style, nylon guitar, soft piano, brushed drums, "
     "mellow saxophone, warm analog tone",
     "Guitar, piano, saxophone, trống chổi"),
    ("folk", "Trữ tình quê hương", "Đàn bầu, đàn tranh",
     "Vietnamese folk-inspired ballad, dan bau monochord and dan tranh zither, bamboo flute, gentle strings",
     "Đàn bầu, đàn tranh, sáo trúc"),
    ("acoustic", "Acoustic", "Mộc, gần gũi",
     "intimate acoustic pop, fingerpicked acoustic guitar, light percussion, warm and organic",
     "Guitar mộc, bộ gõ nhẹ"),
    ("lofi", "Lo-fi chill", "Thư giãn",
     "lo-fi chill pop, mellow electric piano, soft vinyl crackle, relaxed boom-bap drums, warm bass",
     "Piano điện, tiếng đĩa than, trống nhẹ"),
    ("rnb", "R&B", "Mượt, quyến rũ",
     "smooth contemporary R&B, silky electric piano, deep bass, crisp snaps, groovy",
     "Piano điện, bass sâu, búng tay"),
    ("indie", "Indie", "Tự do, mơ màng",
     "dreamy indie pop, shimmering electric guitars, airy synth pads, steady drums",
     "Guitar điện vang, synth mờ ảo"),
    ("rock", "Rock", "Mạnh mẽ",
     "anthemic pop rock, driving electric guitars, live drums, powerful bass",
     "Guitar điện, trống, bass mạnh"),
    ("vinahouse", "Remix / Vinahouse", "Quẩy, sôi động",
     "Vietnamese vinahouse remix, four-on-the-floor club beat, heavy rolling bassline, hypnotic synth leads, "
     "energetic drops",
     "Synth, bass dày, trống club"),
    ("edm", "EDM / Dance", "Sôi động",
     "energetic dance pop, four-on-the-floor beat, euphoric synth leads, big drop",
     "Synth, trống nhảy, drop"),
    ("hiphop", "Rap / Hip-hop", "Nhịp mạnh",
     "melodic hip-hop, hard-hitting 808 drums, dark piano loop, rhythmic flow",
     "Trống 808, vòng piano"),
    ("tet", "Nhạc Tết / mùa xuân", "Rộn ràng, vui tươi",
     "festive Vietnamese Lunar New Year pop, bright and cheerful, dan tranh zither, bamboo flute, "
     "upbeat brass, lively percussion",
     "Đàn tranh, sáo, kèn đồng, trống rộn ràng"),
    ("kids", "Thiếu nhi", "Trong sáng, dễ thuộc",
     "cheerful children's song, simple catchy melody, xylophone, ukulele, hand claps, bright and playful",
     "Xylophone, ukulele, vỗ tay"),
    ("cinematic", "Cinematic", "Hoành tráng",
     "epic cinematic pop, orchestral strings, big taiko drums, choir, soaring",
     "Dàn nhạc giao hưởng, trống taiko, hợp xướng"),
]

VOCALS = [
    ("female", "Giọng nữ", "", "female lead vocal"),
    ("male", "Giọng nam", "", "male lead vocal"),
    ("duet", "Song ca nam nữ", "", "male and female duet vocals"),
]

TIMBRES = [
    ("breathy", "Thì thầm", "Gần, nhiều hơi", "intimate breathy voice"),
    ("clear", "Trong trẻo", "", "clear bright voice"),
    ("warm", "Ấm áp", "", "warm velvety tone"),
    ("raspy", "Khàn", "Có chất mộc", "slightly raspy textured voice"),
    ("powerful", "Nội lực", "", "powerful full-bodied voice"),
    ("soft", "Nhẹ nhàng", "", "soft gentle delivery"),
]

TECHNIQUES = [
    ("vibrato", "Ngân rung", "", "natural vibrato"),
    ("long_notes", "Ngân dài", "", "sustained long notes at phrase endings"),
    ("melisma", "Luyến láy", "", "gentle melismatic runs"),
    ("falsetto", "Giọng gió", "Falsetto", "delicate falsetto in high phrases"),
    ("belting", "Đẩy cao", "Bùng nổ ở điệp khúc", "strong belting in the chorus"),
    ("adlibs", "Tiếng đệm", "oh, yeah, la la", "expressive ad-libs"),
    ("harmony", "Hát bè", "", "layered backing harmonies"),
]

EMOTIONS = [
    ("aching", "Day dứt", "", "aching and vulnerable"),
    ("tearful", "Nghẹn ngào", "", "tearful, voice cracking with emotion"),
    ("nostalgic", "Hoài niệm", "", "nostalgic and bittersweet"),
    ("romantic", "Lãng mạn", "", "tender and romantic"),
    ("lonely", "Cô đơn", "", "lonely and melancholic"),
    ("hopeful", "Hy vọng", "", "hopeful and uplifting"),
    ("happy", "Vui tươi", "", "joyful and carefree"),
    ("passionate", "Cháy bỏng", "", "passionate and intense"),
    ("peaceful", "Bình yên", "", "calm and peaceful"),
]

ARCS = [
    ("build", "Nhẹ → bùng nổ", "Verse nhẹ, điệp khúc vỡ òa",
     "soft intimate verses building to a soaring emotional chorus"),
    ("intimate", "Nhẹ nhàng suốt bài", "", "restrained and intimate throughout"),
    ("energetic", "Sôi động suốt bài", "", "high energy from start to finish"),
    ("slow_burn", "Cao trào cuối bài", "Dồn nén rồi vỡ ở cuối",
     "slow-burning, holding back until a big final chorus"),
]

TEMPOS = [
    ("slow", "Chậm", "~70 BPM", "slow tempo, 70 BPM"),
    ("medium", "Vừa", "~95 BPM", "mid tempo, 95 BPM"),
    ("fast", "Nhanh", "~125 BPM", "fast tempo, 125 BPM"),
]

LENGTHS = [
    ("short", "Ngắn (~1 phút)", "1 Verse + 1 Chorus"),
    ("medium", "Vừa (~2–3 phút)", "Intro, 2 Verse, 2 Chorus, Outro"),
    ("full", "Đầy đủ (~4 phút)", "Có Pre-Chorus, Bridge, điệp khúc cuối"),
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
        return MusicOptionGroup(
            key=key, label=label, multi=multi,
            options=[MusicOption(id=i[0], label=i[1], hint=i[2], prompt=i[3],
                                 detail=i[4] if len(i) > 4 else "") for i in items],
        )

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
    parts: list[str] = [language]
    parts += _pick("genre", selection.genre)
    parts += _pick("vocal", selection.vocal)
    parts += _pick("timbres", selection.timbres)
    parts += _pick("techniques", selection.techniques)
    parts += _pick("emotions", selection.emotions)
    parts += _pick("arc", selection.arc)
    if selection.instruments.strip():
        parts.append(selection.instruments.strip())
    if selection.extra.strip():
        parts.append(selection.extra.strip())
    if selection.bpm:
        parts.append(f"{selection.bpm} BPM")  # BPM tự nhập ưu tiên hơn nút Nhịp độ
    else:
        parts += _pick("tempo", selection.tempo)
    if len(parts) == 1:
        # Không chọn gì: mặc định một bản ballad có cảm xúc
        parts += ["heartfelt pop ballad, expressive lead vocal, natural vibrato, emotional chorus"]
    style = ", ".join(p.strip().strip(",") for p in parts if p and p.strip())
    return style[:MAX_STYLE_CHARS]


_GROUP_LABELS = {
    "genre": ("Dòng nhạc", 1), "vocal": ("Giọng hát", 1), "timbres": ("Chất giọng", 2),
    "techniques": ("Kỹ thuật hát", 3), "emotions": ("Cảm xúc", 3), "arc": ("Diễn biến", 1), "tempo": ("Nhịp độ", 1),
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
    return MusicStyleSelection(**picked)


def merge_selection(user: MusicStyleSelection, ai: MusicStyleSelection) -> MusicStyleSelection:
    """Phần người dùng đã chọn giữ nguyên; phần để trống lấy theo AI."""
    merged = user.model_copy(deep=True)
    for group in _GROUP_LABELS:
        if not getattr(merged, group):
            setattr(merged, group, getattr(ai, group))
    # Đã tự nhập BPM thì không cần nút Nhịp độ
    if merged.bpm:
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
