"""Chuyện người xem chưa được thấy: tập ở giữa bị xoá hay chưa dựng, hoặc tình trạng sửa tay, làm tập sau nhắc tới việc không có trong phim."""
from typing import Optional

from app.schemas.film import EpisodeMemory, FilmEpisode, FilmProject, FilmScene

from .store import before

_same = lambda a, b: " ".join(a.lower().split()).strip(" .") == " ".join(b.lower().split()).strip(" .")


def _state(memory: Optional[EpisodeMemory]) -> dict[str, str]:
    return {c.id: c.status for c in memory.characters} if memory else {}


def _late(e: FilmEpisode) -> bool:
    """Phim cũ ghi "đầu tập" sau khi đã viết xong tập, nên giống hệt cuối tập: không dùng để so được."""
    return bool(e.start and e.memory and e.memory.characters) and all(_same(t, _state(e.start).get(c, "")) for c, t in _state(e.memory).items())


def gaps(project: FilmProject, episode: FilmEpisode) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """Điều đang đúng ở đầu tập này mà không tập nào kể: {nhân vật: (lần cuối người xem thấy, bây giờ)} và các chuyện dang dở lạ."""
    k = next((i for i, e in enumerate(project.episodes) if e.id == episode.id), len(project.episodes))
    now = before(project, episode)
    status, open_now = {c.id: c.status for c in now.characters}, list(now.threads)
    people, threads = {}, []
    for i in range(1, k + 1):
        last = project.episodes[i - 1]
        if not last.memory or not last.scenes or i < len(project.episodes) and _late(project.episodes[i]):
            continue
        seen = _state(last.start) | _state(last.memory)
        if i == k:
            start, told = status, open_now
        else:
            e = project.episodes[i]
            if not e.start:
                continue
            start, told = _state(e.start), e.start.threads or []
        for c, text in start.items():
            if text.strip() and seen.get(c, "").strip() and not _same(text, seen[c]) and _same(text, status.get(c, "")):
                people.setdefault(c, (seen[c], text))
        if last.memory.threads is not None:
            threads += [t for t in told if not any(_same(t, x) for x in last.memory.threads) and any(_same(t, x) for x in open_now)]
    return people, list(dict.fromkeys(threads))


def guide(project: FilmProject, episode: FilmEpisode) -> str:
    """Lời dặn cho AI viết kịch bản; phim không hụt chỗ nào thì để trống."""
    people, threads = gaps(project, episode)
    if not people and not threads:
        return ""
    names = {c.id: c.name for c in project.characters}
    rows = [f"- {names.get(c, '')}. Người xem thấy lần cuối: {old.strip(' .')}. Hồ sơ đang ghi: {new.strip(' .')}." for c, (old, new) in people.items()]
    rows += [f"- Chuyện dang dở: {t}" for t in threads]
    fresh = episode.start is None and all(c.status == people[c.id][1] and not any(c.status == s for e in project.episodes for s in _state(e.start).values())
                                          for c in project.characters if c.id in people) and bool(people)
    rule = ("Đây là điều người làm phim vừa sửa trong hồ sơ nhân vật: theo đúng hồ sơ, và" if fresh else
            "Hầu hết là chuyện của một bản kịch bản đã bỏ. Điều nào các tập ở trên đã kể thì theo các tập đó; chưa kể thì coi như CHƯA xảy ra, lấy lần cuối người xem thấy làm chuẩn và đừng nhắc tới. Thật cần dùng thì")
    return ("CHUYỆN NGƯỜI XEM CHƯA ĐƯỢC THẤY (hồ sơ có ghi mà không tập nào diễn):\n" + "\n".join(rows) +
            f"\n{rule} ngay lần nhắc đầu tiên phải có một, hai câu nói rõ chuyện gì đã xảy ra, vì sao thành ra như bây giờ; không nhắc lướt như thể người xem đã biết.\n\n")


def notes(project: FilmProject, episode: FilmEpisode, scenes: list[FilmScene]) -> list[str]:
    """Kịch bản vừa dán có đụng tới những chuyện ấy không, ở cảnh nào."""
    people, _ = gaps(project, episode)
    names, out = {c.id: c.name for c in project.characters}, []
    for c, (old, new) in people.items():
        name = names.get(c, "")
        n = next((n for n, s in enumerate(scenes, 1) if any(c in (b.who, b.target) or name and name.lower() in (b.text or "").lower() for b in s.beats)), 0)
        if n:
            out.append(f"Cảnh {n}: {name} xuất hiện hoặc được nhắc tới, nhưng có chuyện của {name} chưa tập nào kể. Người xem thấy lần cuối: «{old[:140]}». Bây giờ: «{new[:140]}». "
                       "Kịch bản cần nói rõ chuyện gì đã xảy ra ở giữa; đã nói rõ rồi hoặc không đụng tới điểm khác nhau đó thì bỏ qua mục này.")
    return out[:4]
