"""Soát lỗi logic của kịch bản dán từ AI ngoài: những lỗi máy đếm được chắc chắn, viết thành lời để gửi lại cho AI đó sửa."""
import re
from statistics import median

from app.schemas.film import FilmProject, FilmScene

from . import diction, flow, pace, places, story_depth
from .engine import genres
from .timing import scene_seconds

SMASH = {"table": r"bàn(?! tay| chân| tán| bạc| giao| luận| kế)", "jar": r"(?:vò|chum|hũ|bình) rượu|chum|vò", "stool": r"ghế", "crate": r"thùng(?: gỗ| hàng)?"}
BREAK = r"(?:gãy|vỡ|sập|đập|văng|lật|tan|hất|đá)"
RANK = {"day": 0, "dusk": 1, "night": 2}
NEXT_DAY = re.compile(r"\b(?:hôm sau|ngày (?:sau|hôm sau)|sáng (?:hôm sau|ra|sớm|mai)|trời (?:đã |vừa |hửng |sắp )?sáng|bình minh|rạng sáng|hửng đông|mặt trời lên|đêm qua|(?:ngày|tháng|năm|tuần) (?:sau|trước|trôi qua)|(?:một|hai|ba|mấy) (?:ngày|đêm|canh giờ))\b", re.I)
OUTDOOR = {"snow": "tuyết rơi", "rain": "mưa", "leaves": "lá bay", "petals": "cánh hoa bay", "wind": "gió thổi", "fireflies": "đom đóm"}
ATTACK = ("fight", "mob", "shoot", "special", "finish")
WORN = re.compile(r"đừng (?:mong|hòng) thoát|ta tuyệt đối không|không thể nào|chết đi|ha ?ha|nạp mạng|bằng mọi giá|đỡ (?:lấy )?chiêu này", re.I)


# những thứ hay được nhắc trong Ngữ cảnh mà app không vẽ rời được: phải có sẵn trong tranh nền
UNDRAWN = re.compile(r"\b(?:(?:\w+ ){1,2}(?:nằm |đặt |sáng |sáng ấm )(?:trên|trong|giữa) (?:bệ đá|bàn|hộp|lò|đỉnh)|xe ngựa|con ngựa|cưỡi ngựa|con thuyền|chiếc thuyền|chèo thuyền|cây cầu|quan tài|cái giường|chiếc giường|đèn lồng|cái lồng|lò rèn|lò luyện)\b")


def scenery(project: FilmProject, scenes: list[FilmScene], label) -> list[str]:
    """Bối cảnh có hợp lý không: giờ giấc nối nhau, đồ vỡ phải có thật, trong nhà thì không có tuyết rơi."""
    out, prev, hour = [], None, None
    for n, s in enumerate(scenes, 1):
        p = places.of(project, s)
        now = s.hour or (places.NATURAL.get(s.background, "day") if s.background not in places.UNTIMED else None)
        told = " ".join([s.caption, s.context, *(b.text for b in s.beats[:4]), *(b.text for b in (prev.beats[-2:] if prev else []))])
        if hour and now and RANK[now] < RANK[hour] and not s.caption.strip() and not NEXT_DAY.search(told):
            out.append(f"{label(n)}: cảnh trước đang {flow.HOUR[hour]}, cảnh này bỗng thành {flow.HOUR[now]} mà không ai báo. Thêm Chữ hiện (như «Sáng hôm sau») hoặc một câu nói cho biết đã qua bao lâu.")
        hour, prev = now or hour, s
        seen = " ".join([s.context, *(b.text for b in s.beats)]).lower()
        if p and (not p.id.startswith("noi_") or p.inside):
            for k, w in SMASH.items():
                if k not in p.things and re.search(rf"\b{BREAK}\b[^.!?;]{{0,14}}\b(?:{w})\b|\b(?:{w})\b[^.!?;]{{0,14}}\b(?:gãy|vỡ|sập|văng|tan)\b", seen):
                    out.append(f"{label(n)}: có chuyện {places.THINGS[k]} bị vỡ, nhưng nơi «{p.name}» không ghi có {places.THINGS[k]}. Thêm vào dòng «Đồ vỡ được» của nơi đó, hoặc đổi chi tiết này.")
        if p and p.inside:
            odd = [v for k, v in OUTDOOR.items() if k in s.air or k == "rain" and s.rain]
            if odd:
                out.append(f"{label(n)}: «{p.name}» ở trong nhà mà Không khí lại có {', '.join(odd)}. Bỏ đi, hoặc để thứ đó ở cảnh ngoài trời.")
    count = len({flow.spot(s) for s in scenes})
    if count > 7 and count > len(scenes) * .6:
        out.append(f"Cả tập chạy qua {count} nơi khác nhau, người xem khó theo và mỗi nơi phải vẽ một bức tranh. Gom lại còn 3–5 nơi, cảnh nào không cần đổi chỗ thì ở lại nơi cũ.")
    return out


def problems(project: FilmProject, scenes: list[FilmScene], seconds: float, minutes: float = 0) -> list[str]:
    names, out = {c.id: c.name for c in project.characters}, []
    dead = {c.id for c in project.characters if c.condition == "dead"}
    words = lambda t: len(t.split())
    from .script_form import is_foe  # script_form cũng gọi tới phần này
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
    foes, sick = {c.id for c in project.characters if is_foe(c.role)}, {}  # đánh xong thì phải có người chữa, đừng để thương tích lơ lửng tới hết tập
    for n, s in enumerate(scenes, 1):
        for b in s.beats:
            if b.type == "special" and b.result != "block" or b.type == "shoot" and b.result == "hit":
                sick.setdefault(b.shield or b.target, n)
            elif b.type == "hurt":
                sick.setdefault(b.who, n)
            elif b.type == "finish" and b.death:
                sick.pop(b.target, None)
            elif b.type == "heal":
                sick.pop(b.who, None)
            elif b.type == "act" and b.doing == "tend" or b.type == "pet" and b.result is None:
                sick.pop(b.target or b.who, None)
    for w, n in sick.items():
        if w in names and w not in foes | dead:
            out.append(f"{label(n)}: {names[w]} trúng đòn bị thương mà tới hết tập không ai chữa. Thêm dòng [Băng bó] cho {names[w]} sau trận đánh kèm một, hai câu hỏi han, là lành hẳn; thương tích nặng thì phải có chuyện chữa trị riêng.")
    beats = [b for s in scenes for b in s.beats]
    opening = next((i for i, b in enumerate(beats) if b.type != "narrate"), len(beats))  # đoạn dẫn truyện mở đầu không tính
    told = sum(words(b.text) for b in beats[opening:] if b.type == "narrate")
    said = sum(words(b.text) for b in beats if b.type == "say")
    if told > said and told + said > 120:
        out.append(f"Chưa tính đoạn mở đầu, lời kể ({told} tiếng) nhiều hơn lời thoại ({said} tiếng). Bớt lời kể ở các cảnh có nhân vật, để họ tự nói và tự làm.")

    out += scenery(project, scenes, label)
    for n, s in enumerate(scenes, 1):
        place = places.of(project, s)
        drawn = f"{place.name} {place.text}".lower()
        if lost := [w for w in dict.fromkeys(m.group(0).strip() for m in UNDRAWN.finditer(s.context.lower())) if w not in drawn]:
            out.append(f"{label(n)}: Ngữ cảnh nhắc {', '.join(f'“{w}”' for w in lost[:3])} nhưng app không vẽ riêng được, người xem sẽ không thấy. "
                       "Đưa vào mục Tả và Lệnh vẽ của bối cảnh đó, hoặc bỏ khỏi Ngữ cảnh. Đồ nhỏ thì cho nhân vật cầm: “An cầm viên ngọc”.")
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
            elif b.type == "pet" and b.result != "hit":  # được thú cưng chữa hoặc che cho
                down.discard(b.target if b.result is None and b.target else b.who)
            elif b.who in down and b.type in (*ATTACK, "say", "train", "leave"):
                out.append(f"{label(n)}: {who} vừa ngã gục mà đã nói hoặc hành động tiếp. Thêm dòng [Đứng dậy], hoặc bỏ phần sau.")
                down.discard(b.who)
            if b.type == "leave":
                gone.add(b.who)
            elif b.type == "fall":
                down.add(b.who)
            elif b.type == "finish":
                (gone if b.death == "clone" else down).add(b.target)
                if b.death and b.death != "clone":
                    dead.add(b.target)
            hits = hits + 1 if b.type in ATTACK else 0
            if hits == 3 and not tired:
                tired = True
                out.append(f"{label(n)}: hơn 2 hành động đánh liền nhau. Xen lời thoại hoặc phản ứng của nhân vật vào giữa.")
            if b.type == "heal":
                dead.discard(b.who)
            elif b.type not in ("narrate", "wait") and b.who in dead:
                out.append(f"{label(n)}: {names.get(b.who, '')} đã chết từ trước mà vẫn {'nói' if b.type == 'say' else 'có mặt và hành động'}. Bỏ đi, hoặc giải thích vì sao trở lại.")
                dead.discard(b.who)
            if b.type == "say":
                most = max((words(x) for x in re.split(r"[.!?…]+", b.text)), default=0)
                if most > story_depth.LONG_LINE or words(b.text) > 2 * story_depth.LONG_LINE:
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
        talk = [words(b.text) for b in s.beats if b.type == "say" and b.text.strip()]
        # xen vài câu gọi nhau cho gấp là tự nhiên, quá nửa số câu ngắn mới là cụt
        if len(talk) >= 3 and max(sum(talk) / len(talk), median(talk)) < story_depth.SHORT_TALK and not any(b.type in ATTACK for b in s.beats):
            out.append(f"{label(n)}: cuộc nói chuyện bị cụt, trung bình {sum(talk) / len(talk):.0f} tiếng một câu, người xem lần đầu khó hiểu. "
                       "Viết cho trọn ý: hỏi rõ, đáp rõ chuyện gì xảy ra, người nghe phản ứng, rồi mới tới quyết định.")
        if scene_seconds(project, s) > 85:
            out.append(f"{label(n)}: dài gần một phút rưỡi. Tách thành hai cảnh.")
    same: dict[str, list] = {}  # nhiều cảnh mắc cùng một chuyện thì nhắc một lần
    for k, problem, fix in pace.notes(project, scenes):
        same.setdefault(fix, []).append((label(k + 1) if k >= 0 else "Cả tập", problem))
    for fix, rows in same.items():
        out.append("; ".join(f"{where}: {problem.rstrip('.')}" for where, problem in rows) + f". {fix}")
    if minutes and seconds < minutes * 60 * story_depth.TOO_SHORT:  # dài hơn mong muốn thì không sao, miễn đủ ý
        out.append(f"Cả tập mới dài khoảng {seconds / 60:.1f} phút, ngắn hơn nhiều so với mong muốn {minutes:g} phút. ".replace(".", ",", 1)
                   + "Xem còn chỗ nào nói lướt, khó hiểu thì viết cho đủ, đừng thêm khoảng lặng. Đã đủ ý thì giữ nguyên.")
    return list(dict.fromkeys(out))[:24]
