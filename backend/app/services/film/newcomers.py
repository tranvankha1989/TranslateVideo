"""Người và thú cưng ra mắt giữa phim: ai chưa từng xuất hiện, và đưa họ vào truyện sao cho hợp lý."""
from app.schemas.film import FilmCharacter, FilmEpisode, FilmProject, ReviewNote
from .engine.extras import is_crowd
from .store import cast_ids

RULES = """Cách đưa họ vào truyện:
- Ý tưởng tập này hay kịch bản gốc có nhắc tới ai thì người đó BẮT BUỘC có mặt. Người không được nhắc tới thì chỉ dùng khi câu chuyện thật sự cần; không cần thì để dành, đừng nhét vào cho đủ mặt.
- Phải có lý do để họ tới đúng lúc này, đúng nơi này: đi tìm ai, chạy trốn gì, được ai sai tới, hay việc của nhân vật chính đụng tới họ. Không từ đâu nhảy ra.
- Lần đầu gặp, cho họ LÀM một việc lộ ra tính cách trước khi nói về mình. Người xem phải biết tên họ ngay trong cảnh đó, qua lời tự xưng, lời người khác gọi hoặc lời kể, và biết họ muốn gì.
- Chưa ai gọi tên hay thân thiết với họ trước khi gặp, trừ khi mục xưng hô ghi đã quen từ trước; đã quen thì nói một câu cho người xem hiểu quen thế nào.
- Họ không biết những chuyện chưa ai kể cho họ. Người lạ muốn thành bạn đồng hành thì phải làm được một việc đáng tin, và có người còn nghi ngờ. Kẻ địch mới thì có điềm báo trước khi hiện ra.
- Một cảnh chỉ ra mắt một người, trừ khi họ đi cùng nhau. Không để người mới giành hết phần của nhân vật chính.
- Thú cưng mới: máy vẽ nó đi theo chủ trong MỌI cảnh của tập này, nên ngay cảnh đầu có mặt chủ phải nói rõ vì sao có nó (vừa cứu được, được tặng, tự theo về), và gọi tên nó. Sau đó cho nó góp phần một, hai lần: đánh hơi, báo nguy, làm chủ mềm lòng. Nó không nói tiếng người."""


def number(project: FilmProject, episode: FilmEpisode) -> int:
    return next((i for i, e in enumerate(project.episodes, 1) if e.id == episode.id), len(project.episodes) + 1)


def fresh(project: FilmProject, episode: FilmEpisode) -> tuple[list[FilmCharacter], list[FilmCharacter]]:
    """(người chưa có mặt ở tập nào trước đó, chủ của những con thú ra mắt đúng tập này). Tập đầu thì ai cũng mới, không cần dặn."""
    n = number(project, episode)
    past = [s for e in project.episodes[:n - 1] for s in e.scenes]
    if not past:
        return [], []
    seen = {i for s in past for i in cast_ids(s)}
    return [c for c in project.characters if c.id not in seen and not is_crowd(c.role)], [c for c in project.characters if c.look.pet and c.look.pet.since == n]


def cards(project: FilmProject, episode: FilmEpisode) -> list[dict]:
    """Cho giao diện: ai có thể ra mắt ở tập này."""
    people, owners = fresh(project, episode)
    return [{"name": c.name, "owner": None} for c in people] + [{"name": c.look.pet.name or "Thú cưng", "owner": c.name} for c in owners]


def guide(project: FilmProject, episode: FilmEpisode) -> str:
    people, owners = fresh(project, episode)
    if not people and not owners:
        return ""
    told = " ".join(text for e in project.episodes[:number(project, episode) - 1] for s in e.scenes for text in (s.caption, *(b.text for b in s.beats))).casefold()
    rows = [f"- {c.name}: người xem {'mới nghe nhắc tên, chưa thấy mặt' if c.name.casefold() in told else 'chưa biết là ai'}." for c in people]
    rows += [f"- {c.look.pet.name or 'Thú cưng'}: thú cưng của {c.name}, tập này mới có." for c in owners]
    return "\nCHƯA TỪNG XUẤT HIỆN Ở CÁC TẬP TRƯỚC:\n" + "\n".join(rows) + "\n" + RULES + "\n"


def wish(name: str) -> str:
    """Câu nút bấm trên giao diện thêm vào ô Ý tưởng, xem DebutPicker.tsx."""
    return f"Cho {name} xuất hiện lần đầu ở tập này."


def notes(project: FilmProject, episode: FilmEpisode) -> list[ReviewNote]:
    people, owners = fresh(project, episode)
    out = []
    text = {s.id: " ".join((s.caption, *(b.text for b in s.beats))).casefold() for s in episode.scenes}

    def say(scene, severity, problem, fix):
        out.append(ReviewNote(scene_id=scene, severity=severity, problem=problem, fix=fix, auto=True))

    called = lambda name: any(name.casefold() in t for t in text.values())
    for c in people:
        first = next((s.id for s in episode.scenes if c.id in cast_ids(s)), None)
        if first is None:
            if wish(c.name).casefold() in episode.idea.casefold():
                say("", "high", f"Bạn muốn {c.name} ra mắt ở tập này nhưng kịch bản chưa có {c.name}.", f"Thêm một cảnh {c.name} xuất hiện có lý do, làm một việc và cho người xem biết tên.")
        elif not called(c.name):
            say(first, "low", f"{c.name} lần đầu xuất hiện mà cả tập không ai nói tên, người xem không biết là ai.", f"Thêm một câu tự xưng, một câu gọi tên hoặc một câu kể giới thiệu {c.name}.")
    for c in owners:
        first = next((s.id for s in episode.scenes if c.id in cast_ids(s)), None)
        if first and c.look.pet.name and not called(c.look.pet.name):
            say(first, "low", f"{c.look.pet.name} tự dưng đi theo {c.name} mà không ai nhắc tới.", f"Thêm một, hai câu cho biết {c.name} gặp {c.look.pet.name} thế nào và gọi tên nó.")
    return out
