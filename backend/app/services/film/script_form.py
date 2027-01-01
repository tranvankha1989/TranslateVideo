"""Mẫu kịch bản bằng chữ thường: chép cho AI bên ngoài (ChatGPT, Gemini...) viết, dán câu trả lời về là thành phân cảnh, không cần AI trong app."""
import re
import unicodedata
from typing import Optional

from app.schemas.film import FilmBeat, FilmEpisode, FilmPlace, FilmProject, FilmScene

from . import diction, fate, flow, fresh, mates, newcomers, pace, pictures, places as film_places, reason, retell, story_depth, unseen
from .draw import shots
from .engine import arms, craft, doings, genres, noises, props, weather
from .engine.elements import move_of
from .engine.situation import SITUATIONS
from .logic import problems
from .profiles import _fold
from .store import before, is_foe, recap, start_weapons
from .timing import episode_seconds
from .writer import AWAKE, CONDITIONS, ELEMENTS, MOVES, ROLES, SENSE, clean_scene

MAX_SCENES, MAX_BEATS = 30, 40
PLACES = {"sunset": "vịnh đá hoàng hôn", "dawn": "bình minh trên vịnh", "night": "đêm trăng", "harbor": "bến thuyền đêm", "bamboo": "rừng trúc",
          "snow": "núi tuyết", "red": "trời đỏ máu", "abyss": "ma vực dung nham", "ruins": "chiến trường tàn", "storm": "giông bão",
          "forest": "rừng già", "village": "làng quê", "street": "phố cổ", "camp": "doanh trại", "hall": "đại điện", "cave": "hang động", "peak": "đỉnh núi trên mây", "river": "bờ suối", "desert": "sa mạc"}
HOURS = {"day": "ban ngày", "dusk": "chiều tối", "night": "ban đêm"}
PLACE_WORDS = {"sunset": "hoang hon|chieu ta", "dawn": "binh minh|buoi sang|ban ngay", "harbor": "ben thuyen|ben cang|ben song", "bamboo": "truc|rung tre|luy tre|tre xanh", "snow": "tuyet|bang gia",
               "abyss": "ma vuc|dung nham|dia nguc|vuc tham", "ruins": "chien truong|do nat|hoang tan|phe tich", "red": "do mau|troi do|huyet", "storm": "giong|con bao|bao to|gio bao|mua bao|sam set|sam chop|tia set|cot set|u am",
               "cave": "hang|dong da|dia dao|mat that", "camp": "doanh trai|trai linh|trai|leu", "hall": "dai dien|chinh dien|cung dien|hoang cung|sanh|trong nha|quan tro|tuu lau", "street": "pho|cho|kinh thanh|thanh tran|tran nho", "village": "lang|thon|xom",
               "peak": "dinh nui|dinh|bien may|vach nui", "river": "suoi|thac|bo song|ho nuoc", "desert": "sa mac|hoang mac|bai cat", "forest": "rung", "night": "dem|anh trang|mat trang|vang trang|trang sang|trang khuya"}
TUNES = {"none": "không nhạc", "sad": "buồn", "tense": "căng thẳng", "battle": "đánh nhau", "memory": "hồi ức", "epic": "hào hùng", "hope": "hy vọng", "love": "lãng mạn", "intro": "mở đầu"}
MOODS = {"normal": "bình thường", "calm": "điềm tĩnh", "angry": "tức giận", "sad": "buồn", "scared": "sợ hãi", "surprised": "ngạc nhiên"}
MOOD_WORDS = {"calm": "diem tinh|binh tinh|lanh lung|lanh lung|nhe nhang|tram|tu ton|am ap|thong tha|mia mai|lanh",
              "angry": "gian|gian du|phan no|quat|gam|het|cam phan|gat", "sad": "buon|dau don|dau kho|nghen|nghen ngao|khoc|xot xa|tuyet vong|nuoi tiec|met moi|yeu ot",
              "scared": "so|so hai|hoang|hoang so|hoang hot|run|run ray|lo|lo lang|kinh hai", "surprised": "ngac nhien|bat ngo|sung sot|sung so|kinh ngac"}
ARRIVE = {"sword": "ngự kiếm", "sky": "từ trời", "blink": "hoá khói", "leap": "khinh công"}
ARRIVE_WORDS = {"sword": "ngu kiem", "sky": "tu troi|tu tren troi|len troi|lao xuong", "blink": "hoa khoi|dich chuyen|hien ra|bien mat|tan bien", "leap": "khinh cong|nhay"}
SIGNS = {"village": "làng quê", "burning": "làng cháy", "sect": "tông môn", "army": "đoàn quân", "war": "hai đạo quân giao chiến", "demon": "bóng ma vương", "dragon": "rồng bay",
         "rift": "đất trời nứt toác", "seal": "trận pháp phong ấn", "relic": "thần binh toả sáng", "omen": "sao băng", "heroes": "các chiến binh", "faceoff": "đối mặt", "duel": "giao đấu",
         "spell": "tung chiêu", "power": "bừng sức mạnh", "journey": "lên đường", "fly": "ngự kiếm", "train": "khổ luyện", "wounded": "trọng thương", "mourn": "quỳ trước mộ", "stand": "đứng nhìn"}
SIGN_WORDS = {"village": "lang que|ngoi lang|que nha", "burning": "lang chay|boc chay|bien lua", "sect": "tong mon|mon phai", "army": "doan quan|dai quan|quan linh", "war": "giao chien|dai chien|chien tranh",
              "demon": "ma vuong|ma ton|bong ma", "dragon": "con rong|than long|rong bay|rong lua|rong den", "rift": "nut toac|vet nut|nut|gai da|rung chuyen", "seal": "phong an|tran phap", "relic": "than binh|bao vat|than khi|dau an", "omen": "sao bang|diem bao",
              "heroes": "chien binh|anh hung", "faceoff": "doi mat|doi dau|doi dien|ne tranh|ne don", "duel": "giao dau|quyet dau", "spell": "tung chieu|tung chuong|tung kiem|xuat kiem|vung kiem|ra don|tan cong", "power": "bung suc manh|suc manh|nang kiem|van cong|tu khi", "journey": "len duong|hanh trinh",
              "fly": "ngu kiem", "train": "kho luyen|luyen tap|tu luyen|luyen|tap kiem|day kiem|day vo|hoc kiem", "wounded": "trong thuong|bi thuong|bi danh bat|bi danh lui|guc xuong|nga guc", "mourn": "truoc mo|ngoi mo|tuong niem"}
SIGN_PLACE = {s: p for _, s, p in reversed(pictures.RULES)}
NOISES = {k: v[0].lower() + v[1:] for k, v in noises.WRITTEN.items()}
# Hành động: loại bước → tên viết trong mẫu; các cách viết khác AI hay dùng nằm ở ACTION_WORDS
ACTIONS = {"enter": "Vào", "leave": "Rời đi", "fight": "Đánh", "shoot": "Bắn", "special": "Tung chiêu", "finish": "Đòn quyết định", "hurt": "Bị thương", "heal": "Hồi phục", "fall": "Ngã",
           "get_up": "Đứng dậy", "kneel": "Quỳ", "train": "Luyện tập", "break_weapon": "Gãy kiếm", "get_weapon": "Nhận vũ khí", "awaken": "Thức tỉnh", "calm_down": "Hết thức tỉnh", "wait": "Im lặng", "give": "Đưa đồ", "pet": "Thú cưng", "mob": "Dẹp toán"}
DOING_WORDS = {_fold(n): k for k, (n, _, _) in doings.DOINGS.items()} | {w: k for k, (_, ws, _) in doings.DOINGS.items() for w in ws.split("|")}
ACTION_WORDS = {w: "act" for w in DOING_WORDS} | {_fold(v): k for k, v in ACTIONS.items()} | {
    "danh dep": "mob", "dep linh": "mob", "dep toan linh": "mob", "ha toan linh": "mob",
    "thu cung tung chieu": "pet", "thu cung ra tay": "pet", "linh thu": "pet",
    "vao canh": "enter", "buoc vao": "enter", "xuat hien": "enter", "ra": "leave", "roi canh": "leave", "roi di": "leave", "danh nhau": "fight", "giao dau": "fight", "tan cong": "fight", "ban ten": "shoot", "phong": "shoot",
    "tung chuong": "special", "ra chieu": "special", "ket lieu": "finish", "mo duong": "train", "pha vat can": "train", "pha cua": "train", "pha tran": "train", "nga xuong": "fall", "guc xuong": "fall", "guc": "fall", "dung len": "get_up", "quy xuong": "kneel", "chua lanh": "heal",
    "cat vu khi": "get_weapon", "doi vu khi": "get_weapon", "doi hinh thai": "awaken", "dua": "give", "trao": "give", "trao do": "give", "dua vat": "give", "trao tay": "give", "khoang lang": "wait", "hieu ung": "wait", "hieu ung canh": "wait", "tieng dong": "wait", "am thanh": "wait", "lang": "wait", "nghi": "wait"}
FIELDS = {"ten tap": "title", "tua de": "title", "tieu de": "title", "noi chon": "place", "boi canh": "place", "dia diem": "place", "thoi gian": "hour", "gio": "hour", "buoi": "hour", "dung tu trai sang phai": "row", "cho dung": "row", "vi tri dung": "row", "tieng nen": "ambient", "am thanh nen": "ambient", "thoi tiet": "weather", "khong khi": "weather", "hieu ung": "weather", "nhac": "music", "nhac nen": "music",
          "ngu canh": "context", "mo ta": "context", "chu hien": "caption", "chu hien dau canh": "caption", "chu hien tren man hinh": "caption", "ke": "narrate", "loi ke": "narrate", "nguoi ke": "narrate",
          "nguoi ke chuyen": "narrate", "nguoi dan chuyen": "narrate", "dan chuyen": "narrate", "hinh": "pics", "hinh minh hoa": "pics", "khung ve": "frames", "khung": "frames", "khung hinh": "frames", "tom tat": "summary", "tom tat tap": "summary", "tom tat tap nay": "summary",
          "tinh trang": "status", "tinh trang nhan vat": "status", "tinh trang sau tap": "status", "tinh trang sau tap nay": "status", "dang do": "threads", "chuyen dang do": "threads", "chuyen con dang do": "threads", "con dang do": "threads"}
PRELUDE = re.compile(r"^(?:phần\s+)?(?:dẫn truyện|dẫn chuyện|mở đầu|mở màn|lời dẫn|giới thiệu|đoạn kết|phần kết|kết phim|vĩ thanh|hậu truyện|hồi tưởng)\b", re.I)  # đầu mục không đánh số cảnh
HERE = r" (?:bien|dao|bai da|mat nuoc|bo da|mom da) "  # nơi ngay tại cảnh đang kể
UNHURT = "khoe manh|binh an|binh yen|lanh lan|khong bi thuong|vo su"
DODGE = re.compile(r"(?<!\w)(?:né|tránh|đỡ được|đỡ lấy|chặn|hoá giải|hóa giải|vô hiệu|phá tan|xuyên qua)(?!\w)", re.I)
MASTER = re.compile(r"sư phụ|sư tổ|sư bá|thầy|trưởng lão|chưởng môn", re.I)
HEADING = re.compile(r"^(?:phân\s+)?cảnh\s*(?:số\s*)?\d+\s*(?:[:.\-–—]\s*(.*))?$", re.I)
TONES = "\u0300\u0301\u0303\u0309\u0323"


# "Luyện tập" vào vật gì: (vỡ, không vỡ), chữ để nhận ra khi đọc lại
BROKEN = {"rock": ("đá vỡ", "đá trơ ra"), "door": ("cửa đá vỡ", "cửa đá không vỡ"), "trees": ("cây chắn đường gãy", "cây chắn đường không gãy"), "fog": ("màn sương tan", "màn sương không tan")}
BLOCKING = {"door": "cua da|canh cua|cua hang|cong da|loi vao|da lap", "trees": "cay chan|cay do|than cay|hang cay|truc do", "fog": "man suong|suong|me tran", "rock": "tang da|da vo|da tro"}


# ── Tạo mẫu để chép ─────────────────────────────────────────────────────────
def beat_text(b: FilmBeat, name, form) -> list[str]:
    """Một bước viết theo mẫu, kèm các khung vẽ của nó."""
    return [*_beat_line(b, name, form), *(f"Khung vẽ: {x}" for x in b.frames)]


def _beat_line(b: FilmBeat, name, form) -> list[str]:
    who, target = name(b.who), name(b.target)
    if b.type == "narrate":
        rows = [f"Kể: {b.text}"]
        shown = [" ".join(x for x in (SIGNS.get(p.sign or "", "phong cảnh"), " và ".join(name(w) for w in (p.who, p.target) if w), f"ở {PLACES[p.place]}" if p.place else "") if x)
                 for p in b.pics if p.sign or p.place]
        return rows + ([f"Hình: {'; '.join(shown)}"] if shown else [])
    if b.type == "say":
        return [f"{who} ({MOODS[b.emotion]}){f' nói với {target}' if b.target else ''}: {b.text}"]
    more = []
    if b.type in ("enter", "leave"):
        more = [ARRIVE[b.how]] if b.how else (["chạy"] if b.run else [])
        more.append("bên trái" if b.side == "left" else "bên phải")
    elif b.type == "fight":
        more = ["trận dài"] * (b.length == "long") + ([SITUATIONS[b.mood][0]] if b.mood else [])
    elif b.type == "shoot":
        more = [f"{b.shots} phát", "trúng" if b.result == "hit" else "trượt"]
    elif b.type == "special":
        more = [f"chiêu {form(b)}"] * bool(form(b)) + (["bị đỡ được"] if b.result == "block" else [f"{name(b.shield)} đỡ thay"] if b.shield else ["trúng cả nhóm"] if b.area else [])
    elif b.type == "pet":
        more = [f"chiêu {form(b)}"] * bool(form(b))
    elif b.type == "train":
        more = [BROKEN[b.obstacle or "rock"][b.result == "block"]] + [f"chiêu {form(b)}"] * bool(form(b))
    elif b.type == "finish":
        more = [fate.NAMES[b.death]] * bool(b.death)
    elif b.type == "mob":
        more = [f"{b.shots} người"] + [f"chiêu {form(b)}"] * bool(form(b)) + ["hạ sát" if b.death else "đánh gục"]
    elif b.type == "get_weapon":
        more = [arms.name(b.weapon) if arms.base(b.weapon) in arms.ARMS else "súng" if b.weapon == "guns" else "tay không"]
    elif b.type == "give":
        more = [props.ITEMS[b.item or "pouch"][0].lower()]
    elif b.type == "awaken":
        more = [form(b)] * bool(form(b))
    elif b.type == "act" and b.way:
        more = ["sang trái" if b.way == "left" else "sang phải"]
    elif b.type == "wait":
        return [f"[Hiệu ứng] {NOISES[b.sound]}, {b.seconds:g} giây" if b.sound else f"[Im lặng] {b.seconds:g} giây"]
    pair = f"{who} → {target}" if b.type in ("fight", "shoot", "special", "finish", "give", "mob") or b.type in ("act", "pet") and target else who
    return [f"[{doings.DOINGS[b.doing or 'look'][0] if b.type == 'act' else 'Mở đường' if b.type == 'train' and b.obstacle not in (None, 'rock') else ACTIONS[b.type]}] {', '.join([pair, *more])}"]


def scene_text(project: FilmProject, scene: FilmScene, number: int) -> str:
    names = {c.id: c.name for c in project.characters}
    forms = {m.id: m.name for c in project.characters for m in c.look.forms}
    rows = [f"CẢNH {number}: {scene.title}".rstrip(": "), f"Nơi chốn: {next((p.name for p in project.places if p.id == scene.place), PLACES[scene.background])}"]
    rows += [f"Thời gian: {HOURS.get(scene.hour)}"] * bool(scene.hour) + [f"Đứng từ trái sang phải: {', '.join(names[i] for i in scene.row if i in names)}"] * bool(scene.row)
    air = ", ".join(weather.AIR[k][0] for k in weather.of(scene))
    rows += [f"Tiếng nền: {', '.join(noises.BEDS[k][0] for k in scene.ambient or ()) or 'không'}"] * (scene.ambient is not None)
    rows += [f"Không khí: {air}"] * bool(air) + [f"Nhạc: {TUNES[scene.music]}"] + [f"Ngữ cảnh: {scene.context}"] * bool(scene.context) + [f"Chữ hiện: {scene.caption}"] * bool(scene.caption)
    for b in scene.beats:
        rows += beat_text(b, lambda i: names.get(i or "", ""), lambda b: forms.get(b.form or "", ""))
    return "\n".join(rows)


def _people(project: FilmProject, episode: FilmEpisode) -> str:
    held = next(iter(start_weapons(project, episode.id).values()), {})
    rows = []
    for c in project.characters:
        w = held.get(c.id, c.weapon)
        facts = [("vai trò", ROLES.get(c.role, c.role)), ("vóc dáng", "trẻ em" if c.look.size == "child" else ""), ("tính cách", c.personality), ("xưng hô", c.address),
                 ("hiện trạng", CONDITIONS.get(c.condition, "")), ("tình trạng", c.status), ("đang cầm", arms.name(w) if arms.base(w) in arms.ARMS else {"guns": "hai súng", "broken": "kiếm gãy"}.get(w, "tay không")),
                 ("chiêu thức, hình thái", "; ".join(f"{m.name or ELEMENTS[m.element]} (hệ {ELEMENTS[m.element]}, {m.describe or MOVES[move_of(m.element, m.style, m.move)]})" for m in c.look.forms)),
                 ("thú cưng luôn đi theo, không biết nói tiếng người", mates.told(c) if c.look.pet else ""),
                 ("đang thức tỉnh", next((m.name for m in c.look.forms if m.id == held.get(c.id + AWAKE)), ""))]
        rows.append(f"- {c.name}. " + ". ".join(f"{k.capitalize()}: {v.strip(' .')}" for k, v in facts if v.strip()) + ".")
    return "\n".join(rows)


def build(project: FilmProject, episode: FilmEpisode, idea: str, minutes: float, revise: bool = False) -> str:
    """Câu lệnh đầy đủ để dán vào AI bên ngoài: chuyện đã qua, nhân vật, luật viết và mẫu trả lời."""
    missing = unseen.guide(project, episode)
    project = before(project, episode)
    k = next(i for i, e in enumerate(project.episodes) if e.id == episode.id)
    troops = fate.crowds(project)
    good = [c.name for c in project.characters if not is_foe(c.role) and c not in troops] or [project.characters[0].name]
    bad = [c.name for c in project.characters if is_foe(c.role) and c not in troops] or good[1:] or good
    a, b, friend = good[0], bad[0], (good[1:] or bad)[0]
    skill = next((m.name for c in project.characters if c.name == a for m in c.look.forms if m.name), "")
    genre = genres.style(project.genre)
    keeper = next((c for c in project.characters if c.look.pet and c.look.pet.skills), None)
    mobs = ""
    if troops:
        theirs = next((c.name for c in troops if is_foe(c.role)), troops[0].name)
        ours = next((c.name for c in troops if not is_foe(c.role)), "")
        mobs = (f"  [Dẹp toán] {a} → {theirs}, 4 người{f', chiêu {skill}' if skill else ''}, đánh gục   (một mình đánh cả toán QUẦN CHÚNG kéo tới, 2–6 người; hoặc ghi: hạ sát. Có ghi chiêu thì đòn cuối là chiêu ấy quét văng cả tốp, đẹp nhất. "
                f"Người có tên phe địch cũng dẹp được quân phe chính. Người bị đánh chỉ có thể là: {', '.join(c.name for c in troops)})\n")
        if ours and ours != theirs:
            mobs += f"  [Dẹp toán] {ours} → {theirs}, 3 người, đánh gục   (hai toán lính giáp lá cà, phe đứng trước thắng)\n"
    pets = ""
    if keeper:
        s = keeper.look.pet.skills[0]
        pets = (f"  [Thú cưng] {keeper.name}{f' → {bad[0]}' if s.does != 'heal' else ''}, chiêu {mates.label(s)}   (tên người CHỦ đứng trước. Chiêu đánh địch: địch bị trúng đòn. Chiêu che chắn: "
                "địch tung chiêu vào chủ và con thú đỡ trọn, đừng viết thêm dòng [Tung chiêu] cho đòn đó. Chiêu chữa thương: ghi thêm → tên người được chữa nếu không phải chủ. "
                "Chủ đang quỳ hay gục thú vẫn ra tay được. Chỉ dùng chiêu có trong hồ sơ của nó, mỗi tập 1–2 lần vào lúc ngặt nghèo, đừng để nó giải quyết hết phần của nhân vật chính)\n")
    past = "\n".join(f"- Tập {i + 1}{f' «{e.title}»' if e.title else ''}: {recap(e)}" for i, e in enumerate(project.episodes[:k]))
    last = ""
    if k and project.episodes[k - 1].scenes:
        s = project.episodes[k - 1].scenes
        last = f"\nCẢNH CUỐI CỦA TẬP TRƯỚC (để khớp chuyện; tập này không bắt buộc nối ngay sau đó):\n{scene_text(project, s[-1], len(s))}\n"
    count = min(MAX_SCENES, story_depth.scenes_for(minutes))
    spoken = "–".join(map(str, story_depth.words_for(minutes)))
    groups = "\n".join(f"  {g}: {', '.join(r)}" for g, r in [("Vũ khí riêng, viết đúng tên", [n for w, n in arms.OWN.items() if w not in arms.HIDDEN]),
                       *((g, [a.name for w, a in arms.ARMS.items() if a.group == i and w not in arms.HIDDEN]) for i, g in arms.GROUPS.items() if i != "khac")] if r)
    known = {p.id: f"- {p.name}: {'trong nhà' if p.inside else 'ngoài trời'}{', mặt nước' if p.water else ''}. {p.text}{' Đồ vỡ được: ' + ', '.join(film_places.THINGS[t] for t in p.things) + '.' if p.things else ''}" for p in project.places if not p.id.startswith("noi_")}
    used = dict.fromkeys(x.background for e in project.episodes[:k + 1] for x in e.scenes if not x.place)
    known = "\n".join([*known.values(), *(f"- {PLACES[u]}" for u in used)])
    now = "\n\n".join(scene_text(project, s, i) for i, s in enumerate(episode.scenes, 1)) if revise else ""
    task = (f"Sửa kịch bản Tập {k + 1} ở dưới theo yêu cầu, rồi trả về TRỌN kịch bản đã sửa. Cảnh nào không cần sửa thì chép lại y nguyên.\nYÊU CẦU SỬA: {idea or 'viết lại lời thoại cho tự nhiên, trọn ý, đúng tình cảnh và tính cách; câu nào ngớ ngẩn hay lạc đề thì thay hẳn; giữ nguyên diễn biến'}"
            if now else f"Viết kịch bản Tập {k + 1}.\nÝ TƯỞNG TẬP NÀY: {idea or ('theo đúng kịch bản gốc ở dưới' if episode.source.strip() else 'bạn tự nghĩ: một chuyện mới, có lý, làm chuyện còn dang dở tiến thêm một bước')}")
    return f"""Bạn là biên kịch phim hoạt hình anime Việt Nam. {task}

PHIM: {project.name}
THỂ LOẠI: {genre.name}. {genre.guide}
CỐT TRUYỆN CHUNG: {project.story or '(chưa ghi)'}

NHÂN VẬT (viết tên đúng từng chữ, không thêm nhân vật mới; người khác thì chỉ nhắc trong lời kể):
{_people(project, episode)}
{newcomers.guide(project, episode)}
{'' if now else fresh.guide(project, episode) + retell.guide(project, episode, idea, minutes)}CHUYỆN ĐÃ XẢY RA Ở CÁC TẬP TRƯỚC:
{past or '(đây là tập đầu)'}
{last}
{missing}BỐI CẢNH ĐÃ CÓ TRONG PHIM (cảnh diễn ra ở đó thì ghi lại ĐÚNG TÊN ở dòng Nơi chốn, không khai lại):
{known or '- (chưa có)'}

CHUYỆN CÒN DANG DỞ:
{chr(10).join(f'- {t}' for t in project.threads) or '- (chưa có)'}
{f'{chr(10)}KỊCH BẢN GỐC, bám sát nội dung này:{chr(10)}<<<{chr(10)}{episode.source}{chr(10)}>>>{chr(10)}' if episode.source.strip() else ''}{f'{chr(10)}KỊCH BẢN HIỆN TẠI:{chr(10)}{now}{chr(10)}' if now else ''}
ĐỘ DÀI: khoảng {minutes:g} phút, chừng {count} cảnh. Lời đọc 3,6 tiếng một giây, mỗi hiệp đánh 7 giây, mỗi chiêu 5 giây. Tổng lời thoại và lời kể khoảng {spoken} tiếng; phần còn lại là hành động người xem nhìn thấy. {story_depth.WISH}

{story_depth.GUIDE}
{fate.battle(project)}{reason.GUIDE}
{pace.GUIDE}
CỐT TRUYỆN PHẢI CÓ LOGIC. Trước khi viết, tự nghĩ dàn ý (không in ra): nhân vật chính muốn gì, ai cản, cái giá phải trả, cuối tập điều gì đã khác đầu tập.
- Một mạch duy nhất: mỗi cảnh nối với cảnh trước bằng "vì thế" hoặc "nhưng", không phải "rồi sau đó". Bỏ một cảnh mà chuyện vẫn hiểu được thì cảnh đó thừa.
- Câu đầu cảnh sau bắt vào câu cuối cảnh trước. Đổi nơi chốn hay nhảy thời gian thì có dòng Chữ hiện hoặc một câu Kể nói rõ bao lâu, ở đâu, vì sao tới đó.
- Ai làm gì cũng có lý do người xem hiểu được. Kẻ địch tới vì muốn một thứ cụ thể, biết chỗ nhờ đâu cũng phải rõ.
- Biến cố lớn có điềm báo ở cuối cảnh trước. Thứ tự: điềm báo, phản ứng của nhân vật, kẻ địch xuất hiện, nói điều hắn muốn, bị từ chối, rồi mới đánh.
- Đồng đội bị thương ở yên phía sau, người còn khoẻ bước lên chắn rồi mới đánh. Gặp sư phụ, bề trên thì viết [Cúi chào] (ôm quyền, cúi đầu) và NGAY SAU là câu nói của chính người đó: "Đệ tử bái kiến sư phụ.", "Đa tạ tiền bối cứu mạng." [Quỳ] trước ai chỉ khi nhận tội, cầu xin, thề, bái sư, cũng phải có câu nói rõ lý do; không ai quỳ hay cúi chào mà im lặng. Quỳ trước ai mà người đó lộ mặt giả hay là kẻ địch thì viết [Đứng dậy] ngay. Nói tới sương, mê trận, đi vòng thì Không khí phải có sương và có dòng [Đi tiếp].
- {fate.rules()}.
- Đánh nhau phải làm đổi tình thế và có hậu quả. App diễn trận theo TÌNH THẾ ghi ở dòng [Đánh], nên lời thoại ngay trước đó phải cho thấy đúng tình thế ấy (vì sao mạnh hơn, đang che cho ai, hận điều gì). Không chọn tình thế cho lạ mắt; chuyện không cần thì đừng thêm trận đánh. Mỗi trận đã có đòn phân thắng bại ở cuối; muốn kết bằng chiêu có tên thì viết [Tung chiêu] của người thắng ngay sau. Hai trận trong tập không được giống nhau về thế trận và cái được mất. Đánh xong thì ai bị thương cũng phải được chữa ([Băng bó] là lành vết thương thường, [Hồi phục] cho thương tích nặng). Ai bị đánh gục thì cho biết sau đó ra sao. Không quá 2 hành động đánh liền nhau.
- Chi tiết quan trọng phải gài trước, dùng lại sau. Điều một người chưa được biết thì người đó không nói ra như đã biết.
- Khớp các tập trước: tình trạng, vũ khí, cách xưng hô. Người đã chết chỉ được nhắc lại. Mỗi người, mỗi thứ chỉ gọi bằng một tên từ đầu tới cuối.

BỐI CẢNH DO BẠN THIẾT KẾ cho đúng câu chuyện này, khai ở mục BỐI CẢNH đầu câu trả lời. Mỗi nơi sẽ được vẽ MỘT bức tranh, mọi cảnh ở đó dùng chung, nên:
- Cả tập chỉ 3–5 nơi, tính cả nơi đã có trong phim. Trong một tập, nơi nào xuất hiện nhiều lần thì dùng lại đúng tên. Không khai nơi mà không có cảnh nào diễn ra ở đó.
- Có lý do để ở đó: nhân vật tới nơi này vì cần một việc cụ thể, kẻ địch tìm tới được cũng phải rõ vì sao. Nơi phải hợp thời đại, địa lý của phim.
- Đi lại hợp lý: đang ở A muốn sang B thì có đường đi, có thời gian, có Chữ hiện hoặc câu nói báo trước. Không ở núi tuyết rồi bỗng có mặt trong quán trọ.
- Giờ giấc, thời tiết nối nhau: đang đêm mà cảnh sau là trưa thì phải báo đã qua ngày.
- Nơi chốn góp phần vào chuyện: quán chật thì đánh gãy bàn, vỡ vò rượu; mặt hồ thì lướt trên nước; vực sâu thì có nguy cơ rơi. Chỉ dùng thứ nơi đó THẬT SỰ có: không có bàn thì không đập bàn, không có nước thì không rơi xuống nước.
- Hậu quả còn lại: bàn đã gãy, cửa đã sập thì cảnh sau ở đó phải nhắc tới hoặc không dùng nữa.
- Lời thoại chỉ chỉ vào thứ có trong lời tả của nơi đó. Không khí của nơi hợp với cảm xúc của cảnh.

{SENSE}
{diction.guide(project.genre)}
ĐỐI THOẠI:
- Văn nói tự nhiên của người Việt, mỗi câu thường 8–26 tiếng, trọn ý, đọc thành tiếng phải xuôi.
- Mỗi cuộc nói chuyện có người muốn điều gì đó và nói xong thì tình thế phải khác đi. Kẻ địch, người giấu chuyện mới né hay hỏi ngược; đồng đội thì giúp nhau. Câu sau trả lời đúng câu trước, không để mỗi người đọc một lời tuyên bố.
- Che tên đi vẫn đoán được ai nói: kẻ mạnh nói ít, thong thả; người nhát nói vòng, kiếm cớ; người thầy hỏi ngược. Giữ đúng tính cách ghi ở trên.
- Tình cảm lộ ra qua việc họ lo cho nhau, qua câu hỏi, một chi tiết riêng của hai người. Nói lảng chỉ khi có điều muốn giấu. Lúc nguy cấp thì nói thẳng.
- Không nói điều người xem đang nhìn thấy. Người trong cuộc đã biết rồi thì đừng giảng lại cho nhau, nhưng điều NGƯỜI XEM chưa biết thì phải có người hỏi để được nói ra. Tránh câu sáo như "đừng mong thoát", "không thể nào", "ta tuyệt đối không để".
- Không viết tiếng kêu như "a", "hự". Động tác viết thành dòng hành động riêng, không để trong lời thoại.

{shots.guide(a, b)}
LỜI KỂ:
- Kể như một người đang kể chuyện, KHÔNG phải gạch đầu dòng: mỗi câu Kể 15–30 tiếng, có từ nối (vì thế, nhưng, cho tới một đêm, từ đó), câu sau là hậu quả của câu trước.
- Có đoạn dẫn truyện mở đầu thì đi theo một mạch từ quá khứ tới đúng lúc Cảnh 1 bắt đầu, câu cuối dẫn thẳng vào Cảnh 1. Dài bao nhiêu theo ý tưởng: 1 phút khoảng 200 tiếng, chia ra 2–3 cảnh, mỗi câu Kể kèm 2–3 hình.
- Trong các cảnh có nhân vật, tối đa 1 câu Kể mỗi cảnh, chỉ để nói điều hình không cho thấy (thời gian, ký ức, điều sắp tới). Hình và thoại đã rõ thì bỏ. Không tính đoạn mở đầu, tổng lời kể phải ít hơn lời thoại.

GIỚI HẠN CỦA APP:
- Tối đa 4 người một cảnh. Ai không có dòng [Vào] thì coi như đứng sẵn từ đầu cảnh; ai vào sau thì có dòng [Vào] trước khi nói. Đã [Rời đi] thì không nói nữa. Đã [Ngã] thì có [Đứng dậy] mới làm tiếp.
- HƯỚNG ĐI: cả chuyến đi giữ một hướng. Đi tới thì vào từ bên trái, đi sang phải, rời đi bên phải, cảnh nào cũng vậy. Chỉ khi quay đầu đi về mới đi ngược lại, lúc đó viết [Đi tiếp] Tên, sang trái và có câu nói rõ là đang quay về.
- Ngữ cảnh không tự thêm đồ vật mới (viên ngọc trên bệ, thư trên bàn): app chỉ vẽ thứ đã có trong mục Tả và Lệnh vẽ của bối cảnh, hoặc thứ nhân vật cầm trên tay (“An cầm viên ngọc”).
- Ngữ cảnh chỉ tả người đang có mặt. Đừng nhắc tên người vắng mặt ở đó. Đưa đồ thì hai người đứng cạnh nhau. Người bị thương rời đi thì lùi về phía sau lưng đồng đội, không đi về phía kẻ địch.
- Mỗi cảnh một nơi chốn, 6–18 dòng (không tính các dòng Khung vẽ). Cảnh nói chuyện chính 35–60 giây, cảnh chuyển tiếp 15–25 giây. Cảnh cuối theo đúng phần KẾT TẬP.
- Chỉ viết hành động có trong bảng chọn. Không dùng nhân vật, tên chiêu của truyện hay phim đã có.

TỰ SOÁT trước khi trả lời (không in ra), sai thì sửa luôn: từng cảnh có phải hậu quả của cảnh trước không; từng câu thoại có đáp lại câu trước và hợp với tình cảnh lúc đó không, câu nào nghe ngớ ngẩn hay lạc đề thì thay; trận đánh, chiêu thức nào cũng đã có đủ Khung vẽ, người trúng đòn có phản ứng; ai cũng có mặt đúng lúc; độ dài đã đủ chưa; đếm từng cảnh xem có chỗ nào quá {pace.TALK_LINES} dòng thoại liền nhau mà không có dòng [việc] ở giữa, có khoảng lặng nào thừa không; đồ vật nào nhắc trong Ngữ cảnh mà bối cảnh không có; ai sợ nhiều mà chưa có [Run sợ] hay [Nấp sau lưng]; đọc lại như người xem lần đầu, câu nào phải nghe hai lần mới hiểu thì viết lại, tin quan trọng nào chưa đủ bốn nhịp thì viết thêm. Rồi soát riêng cảnh cuối thêm một lượt: có ai kết luận vội, có tin nặng nào bị lướt qua, cao trào đã ngã ngũ trong tập chưa, có cảnh dư âm chưa, sau điều gợi sang tập sau đã có một nhịp đón nhận chưa.
Nếu bạn có skill duyet-kich-ban thì dùng nó để viết và tự duyệt trước khi trả lời.

TRẢ LỜI ĐÚNG MẪU SAU, chỉ có sổ lý lẽ và kịch bản, không giải thích thêm, không dùng bảng. {reason.ORDER}

{reason.LEDGER}


TÊN TẬP: tên ngắn

BỐI CẢNH:
NƠI 1: Quán trọ Gió Lạnh
Giống nơi: đại điện
Không gian: trong nhà
Mặt sàn: đất
Đồ vỡ được: bàn, vò
Tả: Quán trọ gỗ hai tầng dưới chân đèo, đèn lồng đỏ, quầy rượu bên trái, cầu thang bên phải.
Lệnh vẽ: inside a two-storey wooden roadside inn at the foot of a mountain pass, wide plank floor in front, wine counter with jars on the left, wooden stairs on the right, red pillars, hanging red lanterns, closed paper lattice windows at the far wall
NƠI 2: … (mỗi nơi mới một khối như trên; nơi đã có trong phim thì không khai lại; không có nơi mới thì bỏ cả mục BỐI CẢNH)

CẢNH 1: tên cảnh
Nơi chốn: Quán trọ Gió Lạnh
Thời gian: chiều tối
Đứng từ trái sang phải: {a}, {b}
Không khí: gió thổi, lá bay
Nhạc: căng thẳng
Ngữ cảnh: tả cảnh vật, ánh sáng, gió mưa, ai đứng đâu, đang làm gì
Chữ hiện: Mười năm sau
Kể: Câu của người kể chuyện.
Hình: làng cháy; đối mặt {a} và {b}
[Vào] {a}, ngự kiếm, bên trái
{a} (điềm tĩnh) nói với {b}: Câu nói.
[Tung chiêu] {a} → {b}{f', chiêu {skill}' if skill else ''}
Khung vẽ: {a}: … | {b}: … | va chạm: … | máy: toàn thân
Khung vẽ: … (xem mục KHUNG VẼ)
{b} (tức giận): Câu nói.

CẢNH 2: …

TÓM TẮT: 3–5 câu kể lại tập này, ghi rõ kết cục.
TÌNH TRẠNG:
{a}: bị thương - đang ở đâu, cầm gì, biết điều gì
(mỗi nhân vật có mặt trong tập một dòng; sau tên ghi còn sống, bị thương, đã chết hoặc mất tích)
DANG DỞ:
- chuyện chưa giải quyết sau tập này

BẢNG CHỌN:
- Mục BỐI CẢNH. Giống nơi: chọn MỘT nơi có sẵn gần giống nhất trong danh sách Nơi chốn ngay dưới (để app chọn tiếng nền, ánh sáng). Không gian: trong nhà / ngoài trời. Mặt sàn: đất / mặt nước (mặt nước chỉ khi nhân vật cao thủ đứng, đánh nhau ngay trên mặt hồ, mặt sông). Đồ vỡ được: {', '.join(film_places.THINGS.values())}, hoặc không. Lệnh vẽ: 30–60 từ TIẾNG ANH, trong nhà thì cửa sổ đóng kín vì một bức dùng cho cả ngày lẫn đêm, chỉ tả cảnh vật (gần, giữa, xa; vật cao nằm hai bên, chỗ giữa phía trước để trống), không nhắc tới người, tên riêng, giờ giấc hay phong cách vẽ vì app tự thêm.
- Nơi chốn (tên nơi trong mục BỐI CẢNH, tên nơi đã có trong phim, hoặc nơi có sẵn): {', '.join(PLACES.values())}. ("đêm trăng", "vịnh đá hoàng hôn", "bình minh trên vịnh" đều là BỜ VỊNH, chỉ chọn khi nhân vật đang ở bờ biển.)
- Thời gian: {', '.join(HOURS.values())}. Trời tối mà nhân vật vẫn ở chỗ cũ thì GIỮ NGUYÊN Nơi chốn, chỉ đổi Thời gian. Mọi nơi trừ bờ vịnh, bến thuyền, ma vực, trời đỏ, giông bão, đại điện, hang động đều có cả ba giờ.
- Nơi chốn chỉ đổi khi nhân vật thật sự đi tới nơi khác; lúc đó cảnh mới phải mở bằng Chữ hiện hoặc một câu Kể nói rõ tới đâu, bao lâu sau.
- Đứng từ trái sang phải: những người có sẵn đầu cảnh (người có dòng [Vào] thì không ghi). Các cảnh liền nhau giữ nguyên bên trái, bên phải; phe địch luôn một bên. Ai [Vào] từ bên nào thì đứng bên đó, [Rời đi] về đúng bên mình đang đứng.
- Không khí (mặc định bỏ trống; chỉ thêm 1, nhiều nhất 2, khi thời tiết ảnh hưởng tới chuyện của cảnh, đừng cảnh nào cũng mưa gió; app vẽ được đúng những thứ này; gió làm tóc và áo choàng bay): {', '.join(v[0] for v in weather.AIR.values())}.
- Tiếng nền (dòng "Tiếng nền: ..." dưới dòng Không khí, nghe suốt cảnh, nhiều nhất 3; bỏ dòng này thì app tự chọn theo nơi chốn và giờ giấc): {', '.join(v[0].lower() for v in noises.BEDS.values())}. Câu Kể nhắc tới tiếng gì ("sói tru", "chuông chùa", "gà gáy") thì app cũng tự phát tiếng đó.
- Không khí và Chữ hiện: không cần thì bỏ dòng đó. Nhạc: {', '.join(TUNES.values())}.
- Chọn nhạc theo điều người xem cần cảm thấy: "mở đầu" cho đoạn mở tập (giới thiệu thế giới, nhân vật, kể lại tập trước); "lãng mạn" cho cảnh tình cảm, hai người lo cho nhau, ngắm cảnh bên nhau; "không nhạc" chỉ dùng khi cần lặng hẳn (rình rập, tin dữ), mỗi tập nhiều nhất một, hai cảnh.
- Chữ hiện chỉ có một dòng, hiện ở đầu cảnh. Không viết "Hết tập", app tự có thẻ tên tập.
- Cảm xúc trong ngoặc: {', '.join(MOODS.values())}.
- Hình (dưới mỗi dòng Kể, 1–3 hình theo đúng ý câu kể, cách nhau dấu chấm phẩy, CHỈ dùng các hình này, không tự nghĩ hình khác): {', '.join(SIGNS.values())}. Thêm tên người ở các hình có nhân vật, luôn thêm "ở" và nơi chốn đúng chỗ câu kể đang nói tới (kể chuyện trong rừng trúc thì hình ở rừng trúc).
- Hành động, mỗi hành động một dòng:
  [Vào] {a}, cách tới (đi bộ, chạy, {', '.join(ARRIVE.values())}), bên trái hoặc bên phải
  [Rời đi] {a}, cách đi như trên
  [Đánh] {a} → {b}, trận dài (người đứng trước THẮNG, người sau bị đánh văng; thầy thử sức trò thì viết thầy trước; hiệp ngắn thì bỏ chữ trận dài). Cuối dòng ghi thêm TÌNH THẾ, chọn đúng một, theo điều đang xảy ra trong truyện: {craft.guide()}
  [Tung chiêu] {a} → {b}, chiêu tên chiêu (không ghi gì là TRÚNG, {b} bị thương nặng; né được hay chặn được thì phải ghi: bị đỡ được. Hoặc ghi: {friend} đỡ thay / trúng cả nhóm)
  [Bắn] {a} → {b}, 3 phát, trúng (hoặc trượt; chỉ cho cung nỏ, ám khí, pháp bảo, súng)
  [Đòn quyết định] {a} → {b} (người sau ngã hẳn nhưng còn sống). Người sau CHẾT ngay ở đây thì ghi thêm một kiểu: {", ".join(fate.NAMES.values())}
{mobs}{pets}  [Bị thương] {a} / [Hồi phục] {a} / [Ngã] {a} / [Đứng dậy] {a} / [Quỳ] {a}
  [Luyện tập] {a}, đá vỡ, chiêu tên chiêu (hoặc đá trơ ra; đánh vào đồ vật, tập phép một mình cũng dùng dòng này)
  [Mở đường] {a}, {BROKEN["door"][0]}, chiêu tên chiêu (hoặc {BROKEN["trees"][0]} / {BROKEN["fog"][0]}: phá đúng thứ ĐANG CHẮN LỐI, đã được nhắc tới trước đó; cửa ở bên nào thì phá xong [Đi tiếp] đúng về bên đó; không dùng tảng đá luyện công)
  [Thức tỉnh] {a}, tên hình thái / [Hết thức tỉnh] {a}
  [Nhận vũ khí] {a}, tên vũ khí / [Gãy kiếm] {a}
  [Đưa đồ] {a} → {friend}, tên món (chọn trong: {', '.join(v[0].lower() for v in props.ITEMS.values())}). Lời thoại có chuyện đưa, trao, "cầm lấy" thì PHẢI có dòng này ngay trước câu nói đó
  Việc nhỏ xen vào giữa các câu nói, để cảnh luôn có gì đó xảy ra: {'; '.join(f"[{v[0]}] {a}{f' → {friend}' if k in doings.PAIRED or k == 'bow' else ''} ({v[2].replace('target', friend)})" for k, v in doings.OFFERED.items())}
  [Im lặng] 1 giây
  [Hiệu ứng] tiếng sấm, 2 giây      (tiếng động chọn trong: {', '.join(NOISES.values())})
- HIỆU ỨNG CẢNH: app KHÔNG tự đoán, chỉ diễn đúng những gì bạn ghi, nên phải ghi đủ. Với từng câu thoại hãy tự hỏi: người nói đang nói về điều đang xảy ra NGAY LÚC ĐÓ quanh họ (sấm, gió, nổ, đất rung, trời tối, ánh sáng, tiếng lạ) hay chỉ trò chuyện, kể chuyện cũ?
  Đang xảy ra: đặt một dòng [Hiệu ứng] NGAY TRÊN câu đó, không chen gì vào giữa. Người xem thấy chớp, nghe sấm trước, rồi nhân vật mới nói về nó.
  Trò chuyện hoặc nhắc chuyện đã qua: không ghi hiệu ứng.
  Viết gọn trong ngoặc cũng được: {a} nói với {friend} (sợ hãi, kèm tiếng sấm): ...
  Ví dụ đúng:
  [Hiệu ứng] tiếng sấm, 2 giây
  {a} nói với {friend} (ngạc nhiên): Đệ đâu có gọi Lôi Đế, sao sấm vẫn vang?
- Vũ khí có trong app:
{groups}
"""


# ── Đọc câu trả lời ─────────────────────────────────────────────────────────
def _keys(text: str) -> list[str]:
    """Các tiếng trong câu; dấu thanh dồn về cuối để Hoả và Hỏa là một."""
    out = []
    for w in re.findall(r"\w+", unicodedata.normalize("NFC", text).lower()):
        d = unicodedata.normalize("NFD", w)
        out.append("".join(c for c in d if c not in TONES) + "".join(c for c in d if c in TONES))
    return out


class Reader:
    def __init__(self, project: FilmProject):
        self.project = project
        rows = [(c.name, c.id) for c in project.characters]
        self.names = sorted(((_keys(n), i) for n, i in rows), key=lambda r: -len(r[0]))
        plain = [_fold(n) for n, _ in rows]
        self.plain = sorted(((_fold(n).split(), i) for n, i in rows if plain.count(_fold(n)) == 1), key=lambda r: -len(r[0]))

    def who(self, text: str) -> list[tuple[int, str]]:
        """Các nhân vật được nhắc, kèm vị trí tiếng đầu tiên; tên dài được nhận trước tên ngắn."""
        for words, names in ((_keys(text), self.names), (_fold(text).split(), self.plain)):
            hits = []
            for name, cid in names:
                n = len(name)
                for i in range(len(words) - n + 1) if n else ():
                    if words[i:i + n] == name:
                        hits.append((i, cid))
                        words[i:i + n] = [""] * n
            if hits:
                return sorted(hits)
        return []

    def rest(self, text: str) -> str:
        """Phần chữ còn lại sau khi bỏ tên người, không dấu, để dò từ khoá."""
        words, plain = _keys(text), _fold(text).split()
        if len(words) != len(plain):
            return f" {_fold(text)} "
        for name, _ in self.names:
            for i in range(len(words) - len(name) + 1) if name else ():
                if words[i:i + len(name)] == name:
                    words[i:i + len(name)] = plain[i:i + len(name)] = [""] * len(name)
        return f" {' '.join(w for w in plain if w)} "

    def form(self, cid: str, text: str) -> Optional[str]:
        words = " ".join(_keys(text))
        mine = next((c.look.forms for c in self.project.characters if c.id == cid), [])
        return next((m.id for m in sorted(mine, key=lambda m: -len(m.name)) if m.name and f" {' '.join(_keys(m.name))} " in f" {words} "), None)


def _pick(table: dict[str, str], text: str) -> Optional[str]:
    v = f" {_fold(text)} "
    return next((k for k, words in table.items() if any(f" {w} " in v for w in words.split("|"))), None)


def _named(labels: dict[str, str], words: dict[str, str], text: str) -> Optional[str]:
    """Đúng chữ trong bảng chọn thì lấy ngay, không thì đoán theo từ khoá."""
    v = _fold(text)
    return next((k for k, label in labels.items() if _fold(label) == v), None) or next((k for k, label in labels.items() if f" {_fold(label)} " in f" {v} "), None) or _pick(words, text)


def _split(text: str, most: int = 300) -> list[str]:
    """Câu quá dài thì tách theo dấu chấm để giọng đọc không hụt hơi."""
    if len(text) <= most:
        return [text]
    out = [""]
    for part in re.split(r"(?<=[.!?…])\s+", text):
        for piece in [part[i:i + 400] for i in range(0, len(part), 400)]:
            if out[-1] and len(out[-1]) + len(piece) > most:
                out.append("")
            out[-1] = f"{out[-1]} {piece}".strip()
    return out


PLACE_FIELDS = {"giong noi": "base", "giong": "base", "kieu": "base", "kieu noi": "base", "khong gian": "inside", "trong hay ngoai": "inside", "mat san": "water", "mat dat": "water", "do vo duoc": "things", "do dac": "things",
                "ta": "text", "mo ta": "text", "ta canh": "text", "lenh ve": "prompt", "cau lenh ve": "prompt", "prompt": "prompt", "lenh ve tranh": "prompt"}
PLACE_HEAD = re.compile(r"^nơi\s*\d+\s*[:.–—-]\s*(.+)$", re.I)
THING_WORDS = {"table": "ban", "stool": "ghe", "crate": "thung|thung go|ruong|hom", "jar": "vo|vo ruou|chum|hu|binh"}


def _tidy(raw: str) -> str:
    line = re.sub(r"[*_`]{1,3}(?=\S)|(?<=\S)[*_`]{1,3}", "", raw).strip()
    return re.sub(r"^[-•*–]\s+", "", re.sub(r"^#+\s*|^>\s*", "", line).strip()).strip()


def _places(rows: list[str]) -> tuple[list[FilmPlace], list[str]]:
    """Đọc mục BỐI CẢNH. Trả về các nơi mới khai và những dòng còn lại của kịch bản."""
    out, rest, now, last = [], [], None, ""
    for raw in rows:
        line = _tidy(raw)
        head = PLACE_HEAD.match(line)
        if head:
            now, last = {"name": re.split(r"\s*\((?:mỗi|nơi)", head[1])[0].strip(" .\"«»“”…")[:60]}, ""
            out.append(now)
        elif re.fullmatch(r"bối cảnh(?: của (?:tập|phim)(?: này)?| mới)?\s*:?", line, re.I):
            continue
        elif now is not None and (HEADING.match(line.strip("[]")) or PRELUDE.match(line) and (line.isupper() or raw.strip().startswith("#")) or re.match(r"^(?:tên tập|tóm tắt)\s*:", line, re.I)):
            now = None
            rest.append(raw)
        elif now is not None:
            label, _, value = line.partition(":")
            field = PLACE_FIELDS.get(_fold(label)) if value.strip() else None
            if field:
                now[field], last = value.strip(), field
            elif last in ("text", "prompt") and line and not re.fullmatch(r"[-=_~*\s]+|```\w*", line):
                now[last] += " " + line
        else:
            rest.append(raw)
    found = {}
    for p in out:
        if not p["name"]:
            continue
        things = [k for k, w in THING_WORDS.items() if _pick({k: w}, re.sub(r"\([^)]*\)", "", p.get("things", "")))]
        text = f"{p['name']} {p.get('text', '')}"
        base = _named(PLACES, PLACE_WORDS, p.get("base", "")) or _named(PLACES, PLACE_WORDS, text) or "forest"
        kind = _pick({"no": "ngoai troi|ngoai|lo thien", "yes": "trong nha|trong phong|trong|hang|kin"}, p.get("inside", ""))
        new = FilmPlace(id=film_places.code(p["name"]), name=p["name"], base="sunset" if base in film_places.BAY else base, inside=kind == "yes" if kind else base == "hall",
                        water=bool(_pick({"x": "nuoc|mat nuoc|mat ho|mat song"}, p.get("water", ""))), things=things, text=p.get("text", "")[:600], prompt=p.get("prompt", "")[:1500])
        found[new.id] = new
    return list(found.values()), rest


def _spot(project: FilmProject, value: str) -> Optional[FilmPlace]:
    """Nơi riêng của phim được nhắc tên; tên dài nhận trước."""
    v = f" {_fold(value)} "
    own = sorted((p for p in project.places if not p.id.startswith("noi_")), key=lambda p: -len(p.name))
    return next((p for p in own if _fold(p.name) == v.strip()), None) or next((p for p in own if f" {_fold(p.name)} " in v), None)


def _action(r: Reader, kind: str, label: str, rest: str) -> dict:
    people, v = [cid for _, cid in r.who(rest)], r.rest(rest)
    has = lambda *words: any(f" {w} " in v for w in words)
    if kind == "pet":
        return mates.settle(r.project, *[*people, None, None][:2], rest) or {"type": "pet", "who": None}
    b: dict = {"type": kind, "who": people[0] if people else None}
    if kind in ("fight", "shoot", "special", "finish", "give", "mob"):
        b["target"] = next((p for p in people[1:] if p != b["who"]), None)
    if kind in ("enter", "leave"):
        foe = any(c.id == b["who"] and is_foe(c.role) for c in r.project.characters)
        b |= {"how": _pick(ARRIVE_WORDS, v), "run": has("chay"), "side": "right" if has("phai") else "left" if has("trai") else "right" if foe else "left"}
    elif kind == "fight":
        b["length"] = "long" if has("dai") else "short"
        b["mood"] = next((k for k, (name, _) in SITUATIONS.items() if has(_fold(name))), None)
    elif kind == "mob":
        n = re.search(r"\d+", v)
        b |= {"shots": int(n[0]) if n else 3, "form": r.form(b["who"] or "", rest), "death": "pierce" if has("ha sat", "giet", "chet", "dam xuyen", "chem") else None}
    elif kind == "finish":
        b["death"] = "clone" if has("phan than", "phan anh") else ("flash_halve" if has("dut doi", "dut than", "dut nguoi", "lam doi", "ngang nguoi") else "flash") if has("rut kiem", "rut dao", "luot qua", "bat dao") else "halve" if has("dut doi", "dut than", "dut nguoi", "lam doi", "ngang nguoi") else "behead" if has("dut dau", "chem dau", "bay dau", "lia dau") else "pierce" if has("dam xuyen", "xuyen nguoi", "xuyen tim", "xuyen nguc") else "slain" if has("bo mang", "chet", "giet chet", "mat mang") else None
    elif kind == "shoot":
        n = re.search(r"\d+", v)
        b |= {"shots": min(10, max(1, int(n[0]))) if n else 3, "result": "miss" if has("truot", "ne duoc", "tranh duoc", "khong trung") else "hit"}
    elif kind == "special":
        b |= {"form": r.form(b["who"] or "", rest), "result": "hit"}
        if has("do thay", "do giup", "che chan", "do don"):
            b["shield"] = next((p for p in people if p not in (b["who"], b["target"])), None)
        elif has("bi do", "do duoc", "bi chan", "chan duoc"):
            b["result"] = "block"
        b["area"] = has("ca nhom", "ca dam", "tat ca")
        if not b["target"] and re.search(r"[→>-]", rest):  # đánh vào đồ vật: luyện tập
            b = {"type": "train", "who": b["who"], "form": b["form"], "result": "hit", "thing": True}
        else:
            b["sure"] = has("trung", "bi thuong", "trong thuong")
    elif kind == "train":
        b |= {"form": r.form(b["who"] or "", rest), "result": "block" if has("da tro", "tro ra", "khong vo", "khong gay", "khong tan", "that bai", "doi lai") else "hit"}
        b["obstacle"] = _pick(BLOCKING, re.split(r"\bchieu\b", v)[0])
    elif kind == "get_weapon":
        b["weapon"] = "none" if _fold(label) == "cat vu khi" else arms.find(re.sub(r"^[^,:→-]*[,:→-]+", "", rest, count=1)) or arms.find(rest) or "?"
    elif kind == "give":
        b["item"] = props.item_in(re.sub(r"^[^,:]*[,:]", "", rest, count=1)) or props.item_in(rest) or "pouch"
    elif kind == "act":
        b["doing"] = DOING_WORDS[_fold(label)]
        if b["doing"] == "walk" and (m := re.search(r"\b(?:sang|ben|ve ben|huong) (trai|phai)\b", _fold(rest))):
            b["way"] = "left" if m[1] == "trai" else "right"
        if b["doing"] in (*doings.PAIRED, "bow"):
            b["target"] = next((p for p in people[1:] if p != b["who"]), None)
    elif kind == "awaken":
        b["form"] = r.form(b["who"] or "", rest)
    elif kind == "wait":
        n = re.search(r"\d+(?:[.,]\d+)?", rest)
        b = {"type": "wait", "seconds": max(.5, float(n[0].replace(",", "."))) if n else 1.0}
        b["sound"] = noises.named(rest) or next((k for k, v in NOISES.items() if has(_fold(v).replace("tieng ", ""))), None)
        if b["sound"] and not n:
            b["seconds"] = 2.0
        elif not b["sound"] and _fold(label) not in ("im lang", "khoang lang", "lang", "nghi"):  # ghi hiệu ứng mà app không có
            b["unknown"] = True
        b["seconds"] = min(b["seconds"], pace.longest(r.project.genre, bool(b["sound"])))
    return b


def _pics(r: Reader, text: str, told: str = "") -> list[dict]:
    """told: câu kể ngay phía trên, để biết đối thủ là ai khi dòng Hình chỉ ghi một người."""
    foes = {c.id for c in r.project.characters if is_foe(c.role)}
    pool = list(dict.fromkeys(cid for _, cid in [*r.who(text), *r.who(told)]))
    out: list[dict] = []
    for part in re.split(r"\s*[;|]\s*", text):
        main, _, where = part.partition(" ở ")
        sign = _named(SIGNS, SIGN_WORDS, main)
        own = _spot(r.project, where) if where else None
        place = own.base if own else _named(PLACES, PLACE_WORDS, where or ("" if sign else main))
        people = list(dict.fromkeys(cid for _, cid in r.who(main)))
        if sign in ("faceoff", "duel", "spell") and len(people) < 2:  # thiếu một bên thì lấy đối thủ được nhắc gần đó
            people = people or pool[:1]
            people += [p for p in pool if people and (p in foes) != (people[0] in foes)][:1]
        if not sign and people:  # "Tiểu Lôi quan sát", "Kiếm Tôn nhìn biển": cho người đó đứng đấy
            last = out[-1] if out else {}
            if last.get("sign") == "stand" and not last["target"] and not place and len(people) == 1 and (people[0] in foes) == (last["who"] in foes) and people[0] != last["who"]:
                last["target"] = people[0]
                continue
            sign = "stand"
        here = not place and (sign in pictures.ACTED or not sign and bool(re.search(HERE, f" {_fold(main)} ")))
        if sign or place or here:
            out.append({"sign": sign, "place": place or SIGN_PLACE.get(sign), "here": here, "who": (people + [None])[0], "target": (people + [None, None])[1]})
    return out


def _settle(r: Reader, scenes: list[dict], status: Optional[dict]) -> list[str]:
    """Sau khi đọc hết: đặt hình về đúng nơi, và sửa kết quả đòn đánh cho khớp với lời kể, với tình trạng cuối tập."""
    notes, names = [], {c.id: c.name for c in r.project.characters}
    foes, masters = {c.id for c in r.project.characters if is_foe(c.role)}, {c.id for c in r.project.characters if MASTER.search(c.role)}
    well = {k for k, v in (status or {}).items() if v["condition"] == "alive" and _pick({"ok": UNHURT}, v["status"])}
    blocked: dict[str, int] = {}
    for n, s in enumerate(scenes, 1):
        name = f"Cảnh «{s['title']}»" if s.get("title") else f"Cảnh {n}"
        real = any(b["type"] == "say" for b in s["beats"])  # cảnh chỉ có lời kể là đoạn dẫn: hình theo nơi mà câu kể nhắc tới
        for i, b in enumerate(s["beats"]):
            for p in b.get("pics") or []:
                if p.pop("here", False):  # không ghi nơi thì theo nơi được nhắc trong câu kể, rồi tới nơi chốn của cảnh
                    p["place"] = (not real and pictures.spots(b.get("text") or "") or [s.get("background", "sunset")])[0]
                if p.get("sign") in ("faceoff", "duel", "spell") and p["who"] and not p["target"]:  # đối thủ là người phe kia có mặt trong cảnh
                    called = [c for x in s["beats"] if x.get("who") == p["who"] and x.get("text") for _, c in r.who(x["text"])]  # người được gọi tên thì đúng hơn
                    p["target"] = next((c for c in [*called, *(x.get("who") for x in s["beats"])] if c and (c in foes) != (p["who"] in foes)), None)
            sure = b.pop("sure", False)
            if b["type"] == "special" and b["result"] == "hit" and not b.get("shield") and not sure:
                after = " ".join(x["text"] for x in s["beats"][i + 1:i + 3] if x["type"] == "narrate")
                told = any(DODGE.search(t) and b["target"] in {c for _, c in r.who(t)} for t in re.split(r"(?<=[.!?…])\s+", after))
                if told or b["target"] in well and b["who"] not in well:
                    b["result"] = "block"
                    blocked[b["target"]] = blocked.get(b["target"], 0) + 1
            if b["type"] == "fight" and b["target"] in masters and b["who"] not in masters and not {b["who"], b["target"]} & foes:
                b["who"], b["target"] = b["target"], b["who"]
                notes.append(f"{name}: {names[b['target']]} tập đánh với {names[b['who']]} thì cho {names[b['who']]} thắng, vì trong mẫu người đứng trước là người thắng.")
    troops = {c.id for c in fate.crowds(r.project)}
    ends = {b["target"]: b for s in scenes for b in s["beats"] if b["type"] == "finish" and b["target"] not in troops}
    for cid, b in ends.items():  # ghi đã chết ở cuối tập thì đòn quyết định là đòn chí mạng, và ngược lại
        if status and status.get(cid, {}).get("condition") == "dead" and not b.get("death"):
            b["death"] = "pierce"
        if b.get("death") and b["death"] != fate.LOST and status is not None and status.get(cid, {}).get("condition") != "dead":
            status[cid] = {"id": cid, "condition": "dead", "status": "Đã chết trong tập này."}
        if b.get("death") and not fate.allowed(r.project, cid, b["death"]):
            notes.append(f"{names[cid]} chết trong tập này. Nếu người này còn cần cho tập sau thì sửa bước đó thành chỉ bị đánh gục.")
    for cid, k in blocked.items():
        notes.append(f"{k} chiêu đánh vào {names[cid]} được tính là đỡ được, vì lời kể nói né được hoặc cuối tập người này vẫn khoẻ mạnh.")
    return notes


def read(text: str, project: FilmProject, episode: FilmEpisode, minutes: float = 0) -> dict:
    """Đọc kịch bản theo mẫu. Trả về phân cảnh, phần ghi nhớ cho tập sau và những dòng không hiểu; không lưu gì."""
    declared, rows = _places(reason.drop(unicodedata.normalize("NFC", text).replace("\r", "").split("\n"))[0])
    project = project.model_copy(update={"places": [p.model_copy() for p in project.places]})
    film_places.merge(project, declared)
    r, skipped, notes, told, lost = Reader(project), [], [], [], []
    title, summary, threads, status = "", [], None, None
    scenes: list[dict] = []
    section = ""
    tail: list[dict] = []  # bước vừa đọc xong, để các dòng Khung vẽ ngay dưới gắn vào

    def skip(line: str, why: str):
        skipped.append({"line": line[:200], "why": why})

    def scene() -> dict:
        if not scenes:
            scenes.append({"beats": []})
        return scenes[-1]

    def add(beat: dict, line: str):
        kind = beat["type"]
        tail.clear()
        if kind == "pet" and not beat.get("who"):
            return skip(line, "chưa rõ thú cưng của ai, hoặc con thú chưa có chiêu này")
        if kind not in ("narrate", "wait") and not beat.get("who"):
            return skip(line, "chưa rõ nhân vật nào")
        if kind in ("fight", "shoot", "special", "finish", "mob") and not beat.get("target"):
            return skip(line, "thiếu người bị đánh")
        if kind == "act" and beat["doing"] in doings.PAIRED and not beat.get("target"):
            return skip(line, "thiếu người thứ hai, viết A → B")
        if beat.pop("unknown", False):
            return skip(line, "app chưa có hiệu ứng này")
        if beat.get("weapon") == "?":
            return skip(line, "vũ khí này không có trong app")
        if len(scene()["beats"]) >= MAX_BEATS:
            return skip(line, f"cảnh đã đủ {MAX_BEATS} khung")
        if beat.pop("thing", False):
            notes.append(f"{line[:120]} → không có người bị đánh nên thành luyện tập với tảng đá.")
        scene()["beats"].append(beat)
        tail.append(beat)

    for raw in rows:
        line = re.sub(r"[*_`]{1,3}(?=\S)|(?<=\S)[*_`]{1,3}", "", raw).strip()
        line = re.sub(r"^#+\s*|^>\s*", "", line).strip()
        bullet = bool(re.match(r"^[-•*–]\s+", line))
        line = re.sub(r"^[-•*–]\s+", "", line).strip()
        if not line or re.fullmatch(r"[-=_~*\s]+|```\w*|…|\.\.\.", line):
            continue
        head = HEADING.match(line.strip("[]"))
        if head:
            tail.clear()
            scenes.append({"title": (head[1] or "").strip(" .\"«»“”"), "beats": []})
            section = ""
            continue
        big = raw.strip().startswith("#") or line.isupper()
        if re.match(r"^tập\s*\d+\s*(?:[:.–—-]|$)", line, re.I) and big:
            title = title or re.sub(r"^tập\s*\d+\s*[:.–—-]*\s*", "", line, flags=re.I).strip(" \"«»“”")
            continue
        if PRELUDE.match(line) and big:
            scenes.append({"title": re.split(r"\s*[:–—-]\s*", line, maxsplit=1)[-1].strip(" .\"«»“”"), "beats": []})
            section = ""
            continue
        act = re.match(r"^\[([^\]]+)\]\s*:?\s*(.*)$", line)
        if act and section not in ("status", "threads"):
            kind = ACTION_WORDS.get(_fold(act[1]))
            if not kind and ":" in act[1]:  # [Đánh: A → B]
                label, _, more = act[1].partition(":")
                kind, act = ACTION_WORDS.get(_fold(label)), {1: label, 2: f"{more} {act[2]}"}
            section = ""
            tail.clear()
            skip(line, "hành động này app chưa có") if not kind else add(_action(r, kind, act[1], act[2]), line)
            continue
        # tách "đầu dòng: nội dung" ở dấu hai chấm đầu tiên nằm ngoài ngoặc
        depth, cut = 0, -1
        for i, ch in enumerate(line):
            depth += (ch == "(") - (ch == ")")
            if ch == ":" and depth <= 0:
                cut = i
                break
        label, value = (line[:cut].strip(), line[cut + 1:].strip()) if cut >= 0 else ("", line)
        field = FIELDS.get(_fold(label)) if label else FIELDS.get(_fold(line)) if _fold(line) in ("tinh trang", "dang do", "tom tat") else None
        people = r.who(label) if label else []
        if not label and field:
            value = ""
        if section == "status" and not field:
            if people and people[0][0] <= 1:
                first = re.split(r"\s*[-–—|,.;(]\s*", value, maxsplit=1)
                known = next((k for k, w in (("dead", "da chet|chet|hy sinh|qua doi"), ("missing", "mat tich"), ("hurt", "bi thuong|trong thuong|dang bi thuong"), ("alive", "con song|khoe manh|binh an"))
                              if _pick({k: w}, first[0])), "")
                if known == "alive" and len(first) > 1 and _pick({"x": "bi thuong|trong thuong"}, " ".join(_fold(first[1]).split()[:3])):  # "Còn sống, bị thương"
                    known = "hurt"
                more = first[1].strip(" )") if known and len(first) > 1 and len(_fold(first[0]).split()) <= 4 else value
                status[people[0][1]] = {"id": people[0][1], "condition": known, "status": (more or value)[:600]}
            continue
        if section == "threads" and not field:
            if _fold(line) not in ("khong", "khong co", "khong con"):
                threads.append(line[:300])
            continue
        if field:
            section = field if field in ("summary", "status", "threads", "context") else ""
            if field == "title":
                title = value.strip(" \"«»“”")
            elif field == "summary":
                summary = [value] if value else []
            elif field == "status":
                status = status or {}
            elif field == "threads":
                threads = [value[:300]] if value and _fold(value) not in ("khong", "khong co") else []
            elif field == "narrate":
                told = [{"type": "narrate", "text": part} for part in _split(value.strip(" \"“”"))]
                for beat in told:
                    add(beat, line)
            elif field == "pics":
                last = next((b for b in reversed(scene()["beats"])), None)
                found = _pics(r, value, " ".join(b["text"] for b in told))
                if last and last["type"] == "narrate" and found:
                    parts = told if any(last is b for b in told) else [last]  # câu dài đã tách đôi thì chia hình cho từng phần
                    whole, seen = sum(len(b["text"]) for b in parts), 0
                    for b in parts:
                        start, seen = round(len(found) * seen / whole), seen + len(b["text"])
                        some = found[start:round(len(found) * seen / whole)]
                        if some:
                            b["pics"] = some
                elif _fold(value) not in ("", "khong", "khong co"):
                    skip(line, "không nhận ra hình" if last and last["type"] == "narrate" else "dòng Hình phải nằm ngay dưới dòng Kể")
            elif field == "frames":
                if _fold(value) in ("", "khong", "khong co"):
                    pass
                elif not tail:
                    skip(line, "dòng Khung vẽ phải nằm ngay dưới một hành động hay câu thoại")
                elif len(tail[0].setdefault("frames", [])) >= shots.MOST:
                    skip(line, f"mỗi hành động tối đa {shots.MOST} khung vẽ")
                else:
                    tail[0]["frames"] += shots.clean(value)
            elif field == "place":
                own = _spot(project, value)
                place = own.base if own else _named(PLACES, PLACE_WORDS, value)
                if not own and declared and _fold(value) not in {_fold(x) for x in PLACES.values()}:
                    lost.append(f"Cảnh {len(scenes)}: nơi «{value[:60]}» chưa được khai trong mục BỐI CẢNH. Khai thêm một khối NƠI cho nó, hoặc dùng lại đúng tên một nơi đã khai.")
                if place:
                    scene().update(background=place, place=own.id if own else None)
                else:
                    skip(line, "nơi chốn này app chưa có, tạm dùng vịnh đá hoàng hôn")
            elif field == "hour":
                hour = _pick({"night": "dem|toi|khuya", "dusk": "chieu|chieu toi|hoang hon|nha nhem|chang vang", "day": "ngay|sang|trua|binh minh"}, value) if "chieu" not in _fold(value) else "dusk"
                if hour:
                    scene()["hour"] = hour
            elif field == "row":
                scene()["row"] = list(dict.fromkeys(i for _, i in r.who(value)))[:5]
            elif field == "weather":
                known = [k for k, (label, _) in weather.AIR.items() if _fold(label) in [_fold(x) for x in re.split(r"[,;.+]| và ", value)]]
                scene()["air"] = sorted({*known, *weather.guess(value)})
            elif field == "ambient":
                scene()["ambient"] = noises.named_beds(value)
            elif field == "music":
                scene()["music"] = _named(TUNES, {"none": "khong", "sad": "bi thuong|tram buon", "tense": "hoi hop|gay can|bi an", "battle": "chien dau|kich tinh", "memory": "hoai niem|ky uc", "epic": "hung trang|oai hung", "hope": "tuoi sang|am ap", "love": "tinh cam|tinh yeu|ngot ngao|diu dang", "intro": "gioi thieu|dan chuyen|mo man|mo phim"}, value) or "tense"
            elif field == "caption" and value and (scene()["beats"] or scene().get("caption")):
                skip(line, "app chỉ hiện chữ một lần ở đầu cảnh")
            elif value:
                scene()[field] = value
            continue
        if people and people[0][0] <= 2 and len(label.split()) <= 16:
            said, note = value, label
            hint = re.match(r"^\(([^)]*)\)\s*", said)
            if hint:
                said, note = said[hint.end():], f"{hint[1]} {note}"
            said = re.sub(r"\s*\([^)]*\)", "", said).strip(" \"“”«»")
            both = re.search(r"\s(và|cùng)\s", label)
            target = people[1][1] if len(people) > 1 and not both and people[1][1] != people[0][1] else None
            mood = _named(MOODS, MOOD_WORDS, " ".join(re.findall(r"\(([^)]*)\)", label)) + " " + (hint[1] if hint else ""))
            section = ""
            if not said:
                skip(line, "câu thoại trống")
            withs = re.search(r"\bkèm(?: theo)?\s+([^,;)]+)", note, re.I)  # (sợ hãi, kèm tiếng sấm): hiệu ứng nổ ra rồi mới nói
            if withs and said:
                sound = noises.named(withs[1])
                add({"type": "wait", "seconds": 2.0, "sound": sound}, line) if sound else skip(f"kèm {withs[1]}", "app chưa có hiệu ứng này")
            for part in _split(said) if said else ():
                add({"type": "say", "who": people[0][1], "target": target, "text": part, "emotion": mood or "normal"}, line)
            continue
        if section == "summary":
            summary.append(line)
        elif section == "context" and scenes:
            scene()["context"] = f"{scene()['context']} {line}"
        elif scenes and label and len(label.split()) <= 6 and not bullet:
            skip(line, f"phim chưa có nhân vật “{re.sub(r'[(].*', '', label).strip()}”")
        elif scenes:
            skip(line, "không theo mẫu")

    notes += _settle(r, scenes, status)
    ready, spare = [], {_fold(s.title): s for s in reversed(episode.scenes) if s.title}
    for raw in scenes:
        old = spare.pop(_fold(raw.get("title", "")), None)
        new = clean_scene(raw, project, old, strict=False)
        if not new.beats:
            skip(f"CẢNH: {raw.get('title', '')}", "cảnh không có khung nào đọc được")
        elif len(ready) >= MAX_SCENES:
            skip(f"CẢNH: {new.title}", f"mỗi tập tối đa {MAX_SCENES} cảnh")
        else:
            if old and "air" not in raw and old.context == new.context:  # không nói gì tới không khí thì để như cũ
                weather.give(new, weather.of(old))
            ready.append(old.model_copy(deep=True) if old and scene_text(project, old, 1) == scene_text(project, new, 1) else new)  # cảnh chép y nguyên thì giữ cả hình, dấu duyệt
    ready = flow.join(ready)
    pictures.fill(project, ready)
    draft = episode.model_copy(update={"scenes": ready})
    seconds = episode_seconds(project, draft) if ready else 0
    memory = None if status is None and threads is None else {"characters": list((status or {}).values()), "threads": threads}
    return {"title": title[:120], "summary": " ".join(summary)[:1500], "scenes": [s.model_dump() for s in ready], "memory": memory, "skipped": skipped[:60], "notes": notes[:20],
            "places": [p.model_dump() for p in project.places if p.id in {x.id for x in declared} & {s.place for s in ready}],
            "unpainted": film_places.unpainted(project, episode, ready),
            "problems": lost + unseen.notes(project, episode, ready) + fresh.notes(project, episode, ready) + problems(project, ready, seconds, minutes), "seconds": seconds}
