"""Soát lỗi logic của kịch bản dán từ AI ngoài: những lỗi máy đếm được chắc chắn, viết thành lời để gửi lại cho AI đó sửa."""
import re

from app.schemas.film import FilmProject, FilmScene

from . import diction, pace
from .engine import genres
from .timing import scene_seconds

ATTACK = ("fight", "shoot", "special", "finish")
WORN = re.compile(r"đừng (?:mong|hòng) thoát|ta tuyệt đối không|không thể nào|chết đi|ha ?ha|nạp mạng|bằng mọi giá|đỡ (?:lấy )?chiêu này", re.I)


def problems(project: FilmProject, scenes: list[FilmScene], seconds: float, minutes: float = 0) -> list[str]:
    names, out = {c.id: c.name for c in project.characters}, []
    dead = {c.id for c in project.characters if c.condition == "dead"}
    words = lambda t: len(t.split())
    label = lambda n: f"Cảnh {n}" + (f" «{scenes[n - 1].title}»" if scenes[n - 1].title else "")

    # Lời kể: đoạn dẫn liền mạch hay chỉ là các câu cụt đặt cạnh nhau
    run: list[tuple[int, str]] = []
    for n, b in [(n, b) for n, s in enumerate(scenes, 1) for b in s.beats] + [(0, None)]:
        if b is not None and b.type == "narrate":
            run.append((n, b.text))
            continue
        if len(run) >= 4 and sum(words(t) for _, t in run) / len(run) < 14:
            a, z = run[0][0], run[-1][0]
            out.append(f"{label(a)}{f' tới {label(z)}' if z != a else ''}: {len(run)} câu Kể liền nhau đều quá ngắn, nghe như gạch đầu dòng. "
                       "Gộp thành các câu 15–30 tiếng có từ nối, câu sau là hậu quả của câu trước, đi theo một mạch chuyện.")
        run = []
    beats = [b for s in scenes for b in s.beats]
    opening = next((i for i, b in enumerate(beats) if b.type != "narrate"), len(beats))  # đoạn dẫn truyện mở đầu không tính
    told = sum(words(b.text) for b in beats[opening:] if b.type == "narrate")
    said = sum(words(b.text) for b in beats if b.type == "say")
    if told > said and told + said > 120:
        out.append(f"Chưa tính đoạn mở đầu, lời kể ({told} tiếng) nhiều hơn lời thoại ({said} tiếng). Bớt lời kể ở các cảnh có nhân vật, để họ tự nói và tự làm.")

    lines: dict[str, int] = {}
    for n, s in enumerate(scenes, 1):
        late = {}
        for b in s.beats:  # ai có dòng [Vào] trước khi kịp làm gì thì lúc đầu chưa có mặt
            for w in (b.who, b.target if b.type in ATTACK else None):
                if w:
                    late.setdefault(w, b.type == "enter" and w == b.who)
        enters = {b.who for b in s.beats if b.type == "enter"}
        early = [w for w in enters if not late.get(w) and not any(b.type == "leave" and b.who == w for b in s.beats)]
        for w in early:
            out.append(f"{label(n)}: {names.get(w, '')} đã nói hoặc hành động trước dòng [Vào] của mình. Đưa dòng [Vào] lên trước.")
        gone, down, hits, tired = set(), set(), 0, False
        for b in s.beats:
            who = names.get(b.who or "", "")
            if b.type == "enter":
                gone.discard(b.who)
            elif b.who in gone and b.type != "narrate":
                out.append(f"{label(n)}: {who} đã [Rời đi] mà vẫn còn nói hoặc hành động.")
                gone.discard(b.who)
            if b.type in ("get_up", "heal", "awaken"):
                down.discard(b.who)
            elif b.who in down and b.type in (*ATTACK, "say", "train", "leave"):
                out.append(f"{label(n)}: {who} vừa ngã gục mà đã nói hoặc hành động tiếp. Thêm dòng [Đứng dậy], hoặc bỏ phần sau.")
                down.discard(b.who)
            if b.type == "leave":
                gone.add(b.who)
            elif b.type == "fall":
                down.add(b.who)
            elif b.type == "finish":
                down.add(b.target)
            hits = hits + 1 if b.type in ATTACK else 0
            if hits == 3 and not tired:
                tired = True
                out.append(f"{label(n)}: hơn 2 hành động đánh liền nhau. Xen lời thoại hoặc phản ứng của nhân vật vào giữa.")
            if b.type == "say":
                if b.who in dead:
                    out.append(f"{label(n)}: {who} đã chết từ trước mà vẫn nói. Bỏ đi, hoặc giải thích vì sao trở lại.")
                    dead.discard(b.who)
                if words(b.text) > 22:
                    out.append(f"{label(n)}: câu của {who} quá dài ({words(b.text)} tiếng): «{b.text[:50]}…». Tách ra hoặc rút gọn.")
                for word, better in diction.lapses(project.genre, b.text):
                    out.append(f"{label(n)}: chữ «{word}» của {who} lạc văn phong {genres.style(project.genre).name}. Nên nói kiểu: {better}.")
                if WORN.search(b.text):
                    out.append(f"{label(n)}: câu sáo «{b.text[:70]}». Viết lại theo cách riêng của {who}.")
                key = " ".join(re.findall(r"\w+", b.text.lower()))
                if words(b.text) >= 4 and key in lines:
                    out.append(f"{label(n)}: lặp lại nguyên câu «{b.text[:70]}» của Cảnh {lines[key]}.")
                lines.setdefault(key, n)
        crowd = {w for b in s.beats if b.type != "narrate" for w in (b.who, b.target) if w}
        if len(crowd) > 4:
            out.append(f"{label(n)}: có {len(crowd)} người, tối đa 4 người một cảnh.")
        if scene_seconds(project, s) > 60:
            out.append(f"{label(n)}: dài hơn một phút. Tách thành hai cảnh.")
    for k, problem, fix in pace.notes(project, scenes):
        out.append(f"{label(k + 1) if k >= 0 else 'Cả tập'}: {problem} {fix}")
    if minutes and not .75 <= seconds / 60 / minutes <= 1.3:
        out.append(f"Cả tập dài khoảng {seconds / 60:.1f} phút, trong khi cần khoảng {minutes:g} phút. ".replace(".", ",", 1)
                   + ("Thêm tình tiết có ý nghĩa cho câu chuyện, đừng kéo dài lời thoại, đừng thêm khoảng lặng." if seconds < minutes * 60 else "Bỏ bớt cảnh hoặc câu không làm thay đổi câu chuyện."))
    return list(dict.fromkeys(out))[:24]
