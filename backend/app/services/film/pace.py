"""Nhịp phim: đo xem thời lượng được lấp bằng chuyện xảy ra hay chỉ bằng đứng nói và đứng im."""
import re
from collections import Counter
from typing import NamedTuple

from app.schemas.film import FilmProject, FilmScene

from .engine.doings import DOINGS
from .timing import beat_seconds

QUIET = {"say", "wait"}  # hai loại bước không ai làm gì cho người xem nhìn
REPEAT = 3  # một việc nhỏ làm quá chừng này lần trong một tập thì người xem thấy lặp
TALK_LINES = 5  # câu lệnh dặn AI: nhiều nhất chừng này câu thoại liền nhau rồi phải có người làm gì đó
STILL_MAX = 40.0  # đứng nói liền quá chừng này giây mới nhắc: năm câu đủ ý dài tới 40 giây, dặn sao thì soát đúng vậy
SHARE = {"wuxia": .82, "action": .70, "fairy": .86, "scifi": .84}  # phần phim được phép chỉ là đứng nói
SHARE_OTHER = .90  # tâm lý, trinh thám, hài, kinh dị: truyện nằm trong lời nói nhiều hơn
LULL = {"horror": .10, "drama": .07, "comedy": .06}  # phần phim được phép im lặng
IDEAS = "[Xem dấu vết], [Băng bó], [Đỡ dậy], [Che chắn], [Thủ thế], [Đi tiếp], [Nhìn quanh], [Đưa đồ], [Run sợ], [Nấp sau lưng], [Siết chặt tay], [Cúi gằm mặt], [Vào], [Rời đi]"


class Beat(NamedTuple):
    talk: float   # giây chỉ đứng nói
    lull: float   # giây im lặng thật; có tiếng động hay hiệu ứng thì không phải im lặng
    act: float    # giây có việc xảy ra hoặc có hình minh hoạ
    run: float    # đoạn đứng nói liền nhau dài nhất


def longest(genre: str, sound: bool) -> float:
    """Khoảng lặng dài nhất nhận từ AI. Người dùng tự kéo trong app thì không bị giới hạn này."""
    return 2.5 if genre in LULL else 2.0 if sound else 1.2


def scene_pace(project: FilmProject, scene: FilmScene) -> Beat:
    speeds = {c.id: project.narrator.speed if project.voice_mode == "narration" else c.voice.speed for c in project.characters}
    talk = lull = act = run = best = 0.
    for b in scene.beats:
        s = beat_seconds(b, speeds, project.narrator.speed)
        if b.type in QUIET or b.type == "narrate" and not b.pics:
            run += s
            best = max(best, run)
            if b.type == "wait" and b.sound:  # sấm nổ, chuông kêu là chuyện xảy ra, nhưng người vẫn đang đứng yên
                act += s
            elif b.type == "wait":
                lull += s
            else:
                talk += s
        else:
            act, run = act + s, 0.
    return Beat(talk, lull, act, best)


DUELS = ("wuxia", "action", "fairy")  # thể loại người xem chờ một đòn quyết định


def unfinished(project: FilmProject, scenes: list[FilmScene]) -> int | None:
    """Nửa sau có giao đấu mà không chiêu nào trúng đích: cảnh đòn quyết định sẽ không có. Trả về cảnh đánh cuối cùng."""
    late = [(k, b) for k, s in enumerate(scenes) if k >= len(scenes) // 2 for b in s.beats]
    if project.genre not in DUELS or any(b.type == "finish" or b.type == "special" and b.target and not b.shield and (b.result or "hit") == "hit" for _, b in late):
        return None
    return max((k for k, b in late if b.type in ("fight", "mob")), default=None)


FIGHTS = {"fight", "mob", "special", "shoot", "finish", "awaken", "break_weapon", "pet"}


CONFESSED = re.compile(r"(?<!\w)(?:(?:tôi|ta|đệ|con|muội|tớ|mình|cháu)(?: \w+){0,3} (?:sợ (?:quá|lắm|chết|muốn)|run (?:quá|lắm|lên|cả|cầm)|giận lắm|buồn lắm|đau lòng lắm)"
                       r"|(?:chân|tay|đầu gối|răng|tim)(?: tay)? (?:tôi|ta|đệ|con|muội|tớ|mình|cháu)(?: \w+){0,3} (?:run|đập|nhũn|va vào)|nổi (?:hết )?(?:da gà|gai ốc)|sợ (?:chết khiếp|phát khiếp|vỡ mật))(?!\w)", re.I)


def confessed(scenes: list[FilmScene]) -> list[tuple[int, str, str]]:
    """Nhân vật tự khai tâm trạng bằng miệng, hoặc sợ mãi mà trên hình không thấy sợ."""
    out = []
    for k, s in enumerate(scenes):
        for b in s.beats:
            if b.type == "say" and (m := CONFESSED.search(b.text)):
                out.append((k, f"nhân vật tự khai tâm trạng: «{m[0]}», nghe sến mà trên hình không thấy gì.",
                            "Bỏ câu đó, cho người xem thấy: [Run sợ], [Nấp sau lưng] ai, [Siết chặt tay], [Cúi gằm mặt]; rồi nếu cần thì một câu nói về việc phải làm."))
    afraid = Counter(b.who for s in scenes for b in s.beats if b.type == "say" and b.emotion == "scared")
    shown = {b.who for s in scenes for b in s.beats if b.type == "act" and b.doing in ("tremble", "hide")}
    for who, n in afraid.items():
        if n >= 3 and who not in shown:
            k = next(i for i, s in enumerate(scenes) if any(b.who == who and b.type == "say" and b.emotion == "scared" for b in s.beats))
            out.append((k, f"có người sợ hãi trong {n} câu nói mà chưa lần nào thấy sợ trên hình.", "Cả tập chỉ cần một lần: ở lúc đáng sợ nhất, đặt [Run sợ] hoặc [Nấp sau lưng] ai ngay trước câu nói."))
    return out


def abrupt(scene: FilmScene) -> tuple[str, str] | None:
    """Cảnh cuối có hết ngang lúc gay cấn không: (vấn đề, cách sửa)."""
    beats = [b for b in scene.beats if b.type != "wait"]
    if any(b.type in FIGHTS for b in beats[-3:]):
        return ("phim hết ngay sau đòn đánh, người xem chưa kịp biết chuyện ngã ngũ ra sao.",
                "Thêm phần dư âm sau trận: ai thắng, ai bị thương, họ nói gì với nhau, rồi mới tới điều gợi sang tập sau và một nhịp đón nhận.")
    says = [b for b in scene.beats if b.type == "say" and b.text.strip()]
    others = {w for b in scene.beats for w in (b.who, b.target) if w}
    if says and beats[-1] is says[-1] and scene.beats[-1].type != "wait" and len(others) > 1 and len(says[-1].text.split()) > 8:
        return ("phim hết ngay khi câu nói cuối vừa dứt, không ai kịp phản ứng.",
                "Sau câu đó thêm đúng một nhịp đón nhận: người nghe đáp một câu rất ngắn theo đúng tính mình, hoặc làm một việc gắn với tin vừa nghe. Đừng kết giống tập trước.")
    return None


def notes(project: FilmProject, scenes: list[FilmScene]) -> list[tuple[int, str, str]]:
    """Chỗ phim đứng lại: (vị trí cảnh, -1 là cả tập; vấn đề; cách sửa)."""
    out, rows = [], [scene_pace(project, s) for s in scenes]
    for k, (s, r) in enumerate(zip(scenes, rows)):
        if r.run > STILL_MAX:
            out.append((k, f"{r.run:.0f} giây liền chỉ đứng nói, không ai làm gì.", f"Giữ nguyên lời, chỉ chen một dòng việc hợp với chuyện vào giữa: {IDEAS}."))
        for b, after in zip(s.beats, [*s.beats[1:], None]):
            if b.type == "wait" and b.seconds > (2.5 if b.sound else 1.5) and project.genre not in LULL:
                out.append((k, f"khoảng lặng {b.seconds:g} giây không có gì xảy ra.", "Rút còn 1 giây, hoặc thay bằng một việc nhân vật làm."))
                break
    if (k := len(scenes) - 1) >= 0 and (end := abrupt(scenes[k])):
        out.append((k, *end))
    if (k := unfinished(project, scenes)) is not None:
        out.append((k, "nửa sau của tập có đánh nhau mà không chiêu nào trúng đích, nên phim không có cảnh đòn quyết định.",
                    "Ở lúc ngã ngũ (cảnh này hoặc cảnh sau), cho người thắng nói một câu rồi [Tung chiêu] trúng đối thủ; người trúng [Đứng dậy] rồi mới nói tiếp. Chiêu phải hợp với điều truyện đã đặt ra."))
    out += confessed(scenes)
    did = [(k, b.doing) for k, s in enumerate(scenes) for b in s.beats if b.type == "act"]
    for k in dict.fromkeys(k for k, d in did if d == "touch"):
        out.append((k, "có [Vỗ vai], cử chỉ này tập nào cũng gặp, người xem đã chán.", "Bỏ đi, hoặc thay bằng việc riêng của nhân vật gắn với điều vừa nói: đưa món đồ, bước lên che chắn, quay lưng rời đi, đáp một câu thật lòng."))
    for d in dict.fromkeys(d for _, d in did if d not in ("touch", "walk", None)):
        if (n := sum(x == d for _, x in did)) > REPEAT:
            out.append((-1, f"[{DOINGS[d][0]}] lặp lại {n} lần trong một tập.", f"Giữ nhiều nhất {REPEAT} lần ở chỗ thật cần, còn lại bỏ hoặc thay bằng việc khác hợp với chuyện."))
    total = sum(r.talk + r.lull + r.act for r in rows)
    if total > 45:
        still, lull = sum(r.talk for r in rows) / total, sum(r.lull for r in rows) / total
        if still > SHARE.get(project.genre, SHARE_OTHER):
            out.append((-1, f"{still:.0%} phim là đứng nói, chỉ {sum(r.act for r in rows) / total:.0%} có việc xảy ra cho người xem nhìn.",
                        "Thêm tình tiết và hành động có hậu quả (bị theo dõi, giao đấu nhiều hiệp, cứu người, tìm ra dấu vết), bớt lời giải thích."))
        if lull > LULL.get(project.genre, .04):
            out.append((-1, f"khoảng lặng chiếm {lull:.0%} phim, nhiều quá.", "Chỉ giữ một, hai khoảng lặng ở chỗ nặng nhất, còn lại thay bằng việc nhân vật làm."))
    return out


GUIDE = f"""NHỊP PHIM, thời lượng lấp bằng CHUYỆN XẢY RA và những cuộc nói chuyện làm đổi tình thế, không phải bằng đứng im hay nói cho có:
- Trước khi viết, lập bảng thời gian (không in ra): mỗi cảnh ghi những việc người xem NHÌN thấy và số giây của từng việc, cộng lại cho đủ độ dài. Thiếu giờ thì thêm một tình tiết mới có hậu quả (bị theo dõi, lạc đường, bẫy, có người cần cứu, tìm ra dấu vết, hiệp đấu đảo chiều) hoặc viết cho đủ cuộc nói chuyện đang bị cụt, KHÔNG thêm khoảng lặng.
- Cuộc nói chuyện dài thì cứ 3–5 câu có một người làm gì đó: không bao giờ quá {TALK_LINES} dòng thoại, lời kể liền nhau mà không có một dòng [việc] ở giữa. Viết xong từng cảnh thì đếm lại. Xen việc hợp với chuyện: xem dấu vết, băng bó, đỡ nhau dậy, che chắn, thủ thế, đi tiếp, nhìn quanh, đưa đồ, có người tới hoặc rời đi. Việc đó phải ăn khớp với câu nói ngay trước hoặc ngay sau.
- Việc nhỏ cũng phải có lý do, không lặp một kiểu ở hai cảnh liền nhau, mỗi kiểu nhiều nhất {REPEAT} lần một tập.
- KHÔNG dùng cử chỉ vỗ vai, đặt tay lên vai để an ủi hay để kết cảnh: tập nào cũng có nên người xem đã chán. Tình cảm thể hiện bằng việc làm và lời nói riêng của từng người: nhường món đồ mình cần, đứng ra chịu đòn thay, nhận lỗi, nói trái lòng, im lặng bỏ đi. Hai cảnh cuối và hai tập liền nhau không kết cùng một kiểu.
- Khoảng lặng chỉ dùng khi có tiếng động báo hiệu, hoặc ngay sau tin nặng nhất: tối đa 2 lần cả tập, mỗi lần 1 giây (có tiếng động thì 2 giây).
- Phim kiếm hiệp, hành động: cứ mỗi 2 phút có ít nhất một trận đánh hoặc một biến cố lớn.
- ĐÒN QUYẾT ĐỊNH: nửa sau của tập có giao đấu thì lúc ngã ngũ phải có đúng một chiêu có tên TRÚNG ĐÍCH, app dựng riêng chiêu đó thành cảnh đẹp nhất tập. Trước đó một câu cho thấy vì sao lúc này mới tung được chiêu ấy; chiêu không được trái với luật truyện đã đặt ra. Kẻ địch tự bỏ đi hoặc trời sấm thay cho nhân vật thì cao trào bị hụt.
"""
