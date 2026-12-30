"""Tập mới phải khác các tập cũ: kê ra những thứ đã dùng để AI không viết đi viết lại một khuôn."""
from collections import Counter

from app.schemas.film import FilmEpisode, FilmProject, FilmScene

from . import flow, retell

LOOK_BACK = 4  # nhìn lại chừng này tập
BLOWS = {"special", "finish", "shoot", "fight", "mob"}
# Việc gắn với một tình huống riêng, diễn lại lần hai là người xem nhận ra ngay
ONCE = {"soak": "ngâm, nhúng tay xuống suối chữa thương"}
SHAPES = ("điều tra một vụ lạ trong làng, hộ tống người hay vật qua chỗ hiểm, đột nhập lấy lại thứ bị cướp, tỉ thí hay thi tài có luật lệ, giữ một nơi suốt một đêm, "
          "bị vu oan phải tự minh oan, trong nhóm có người giấu chuyện hay trở mặt, buộc phải hợp tác với kẻ địch, lạc vào nơi có luật lệ kỳ lạ, cuộc đua giành một thứ với phe khác, "
          "giúp một người lạ rồi hoá ra liên quan tới mình, chuyện cũ của một người bạn đồng hành tìm tới cửa")


def _spot(s: FilmScene, names: dict[str, str]) -> str:
    return names.get(s.place or "") or ("" if flow.photo(s) else flow.PLACE.get(s.background, ""))


def played(scenes: list[FilmScene]) -> list[FilmScene]:
    """Cảnh có nhân vật thật sự diễn, bỏ đoạn chỉ có lời kể."""
    return [s for s in scenes if any(b.type not in ("narrate", "wait") for b in s.beats)]


def used(project: FilmProject, scenes: list[FilmScene]) -> dict:
    """Một tập đã dùng những gì: nơi chính, ai ra đòn cuối bằng chiêu nào, địch có bỏ chạy không, việc riêng nào."""
    names, people = {p.id: p.name for p in project.places}, {c.id: c for c in project.characters}
    from .store import is_foe
    acts = [b for s in scenes for b in s.beats]
    spots = Counter(x for s in played(scenes) if (x := _spot(s, names)))
    last = next((b for b in reversed(acts) if b.type in BLOWS and b.who in people and not is_foe(people[b.who].role)), None)
    move = next((m.name for m in people[last.who].look.forms if m.id == last.form), "") if last and last.form else ""
    fought = next((i for i, b in enumerate(acts) if b.type in BLOWS), len(acts))
    return {"spots": spots, "hero": people[last.who].name if last else "", "move": move,
            "fled": [people[b.who].name for b in acts[fought:] if b.type == "leave" and b.who in people and is_foe(people[b.who].role)],
            "hurt": list(dict.fromkeys(people[b.target].name for b in acts if b.type in ("special", "shoot") and b.result != "block" and b.target in people and not is_foe(people[b.target].role))),
            "once": [d for d in ONCE if any(b.type == "act" and b.doing == d for b in acts)]}


def _before(project: FilmProject, episode: FilmEpisode) -> list[tuple[int, dict]]:
    k = next((i for i, e in enumerate(project.episodes) if e.id == episode.id), 0)
    return [(i + 1, used(project, e.scenes)) for i, e in enumerate(project.episodes[:k]) if e.scenes][-LOOK_BACK:]


def guide(project: FilmProject, episode: FilmEpisode) -> str:
    past = _before(project, episode)
    if not past or episode.source.strip():
        return ""
    rows = []
    for n, u in past:
        bits = [f"diễn ra ở {', '.join(x for x, _ in u['spots'].most_common(3))}"] if u["spots"] else []
        if u["hero"]:
            bits.append(f"{u['hero']} ra đòn quyết định" + (f" bằng {u['move']}" if u["move"] else ""))
        if u["fled"]:
            bits.append(f"{', '.join(dict.fromkeys(u['fled']))} thua rồi rút lui")
        if u["hurt"]:
            bits.append(f"{', '.join(u['hurt'])} trúng đòn")
        bits += [ONCE[d] for d in u["once"]]
        rows.append(f"- Tập {n}: {'; '.join(bits) or 'xem tóm tắt'}")
    seen = Counter(x for _, u in past for x in u["spots"])
    worn = [x for x, n in seen.items() if n > 1]
    lead = Counter(u["hero"] for _, u in past if u["hero"]).most_common(1)
    done = list(dict.fromkeys(ONCE[d] for _, u in past for d in u["once"]))
    return f"""TẬP NÀY PHẢI MỚI, KHÔNG QUAY VÒNG (người xem đã chán vì tập nào cũng một khuôn; luật này đứng trên thói quen nối tiếp tập trước):
ĐÃ DÙNG Ở CÁC TẬP TRƯỚC:
{chr(10).join(rows)}
- Trước khi viết, tự gọi tên khuôn chuyện của từng tập trên (ai gặp nạn gì, gỡ ra bằng cách nào, kết ra sao). Tập này chọn khuôn KHÁC HẲN, ví dụ: {SHAPES}; hoặc một khuôn khác bạn nghĩ ra. Ý tưởng của người dùng nếu có thì theo ý tưởng, nhưng vẫn phải khác các tập trên ở cách gỡ và cách kết.
- Rắc rối chính KHÔNG được là thứ đã làm rắc rối chính ở tập trước (cùng một vết thương, cùng một món đồ bị đòi, cùng một điều sợ). Vết thương hay chuyện đã giải quyết xong thì coi như xong, không cho tái phát để có chuyện.
- Phần lớn các cảnh diễn ra ở nơi CHƯA từng có trong phim, thiết kế nơi mới có nét riêng góp phần vào chuyện.{f" Không quay lại {', '.join(worn)} vì đã dùng nhiều tập." if worn else ''} Được để thời gian trôi qua vài ngày, vài tuần giữa hai tập.
- Cao trào gỡ bằng cách khác: mưu trí, một lựa chọn, bằng chứng, thuyết phục, nhờ điều học được, chịu mất một thứ.{f" {lead[0][0]} đã ra đòn quyết định {lead[0][1]} tập, lần này để người khác hoặc việc khác quyết định." if lead and lead[0][1] > 1 else ''} Không lặp chuỗi: địch tới, bạn đỡ đòn ngã xuống, nhân vật chính tung chiêu, địch rút lui, rồi chữa thương.
- Kẻ địch không phải lần nào cũng thua rồi bỏ chạy: hắn có thể đạt được một nửa ý muốn, bị bắt, đổi ý, hoặc hoá ra không phải kẻ đáng đánh.{f"{chr(10)}- KHÔNG diễn lại: {', '.join(done)}." if done else ''}
- Mạch chuyện dài (bí mật lớn, đi tìm ai đó) phải tiến thêm một bước THẬT: trả lời hẳn một câu hỏi cũ. Không kết tập bằng đúng câu hỏi hay nỗi buồn của tập trước nói lại bằng chữ khác.
- MỚI NHƯNG PHẢI CÓ LÝ: chuyện mới mọc ra từ một điều đã có (lời hứa, món nợ, người từng gặp, hậu quả việc đã làm), người xem hiểu ngay vì sao nhóm dính vào và mất gì nếu bỏ đi. Mỗi bất ngờ phải có ít nhất hai dấu hiệu gài trước mà người xem nhớ lại thấy đúng. Nơi lạ, luật lạ thì nói rõ luật trước khi dùng tới. Không lạ cho có: bỏ chi tiết mới đi mà chuyện vẫn vậy thì chi tiết đó thừa.
- Tính cách, tài năng, điều từng người đã biết vẫn giữ đúng; chỉ tình huống là mới.
- Nhân vật dẫn dắt tập này có thể là một người bạn đồng hành, để người xem hiểu thêm về họ.

"""


LEDGER = "- Tập này mới ở đâu: khuôn chuyện của từng tập trước, mỗi tập vài chữ; khuôn của tập này; nơi mới; cao trào gỡ bằng cách gì chưa tập nào dùng; kết khác tập trước ra sao"
REVIEW = ("11) LẶP KHUÔN CÁC TẬP TRƯỚC: rắc rối chính, nơi diễn ra, cách gỡ ở cao trào, kiểu kết hay câu hỏi cuối tập giống tập trước; vết thương đã lành lại tái phát để có chuyện. Sai là high, fix nêu hẳn hướng thay.\n")


def notes(project: FilmProject, episode: FilmEpisode, scenes: list[FilmScene]) -> list[str]:
    """Kịch bản vừa dán đang lặp lại điều gì của các tập trước."""
    past, now, out = _before(project, episode), used(project, scenes), []
    if not past or not scenes:
        return out
    if (k := retell.too_long(scenes)):
        out.append(f"Cảnh 1{f' tới Cảnh {k}' if k > 1 else ''}: đoạn mở đầu dài quá, nghe như kể lại cốt truyện chứ không phải tóm tắt tập trước. "
                   "Gộp còn một cảnh 3–4 câu, mở bằng «Ở tập trước,», chỉ giữ biến cố lớn nhất của tập ngay trước, cái giá phải trả và điều còn bỏ ngỏ.")
    for d in now["once"]:
        if seen := [n for n, u in past if d in u["once"]]:
            out.append(f"Cả tập: lại có cảnh {ONCE[d]}, Tập {', '.join(map(str, seen))} đã diễn rồi. Thay bằng cách khác.")
    n, prev = past[-1]
    total, again = sum(now["spots"].values()), sum(c for x, c in now["spots"].items() if any(x in u["spots"] for _, u in past))
    if total >= 4 and again / total > .5:
        out.append(f"Cả tập: {again} trên {total} cảnh diễn ra ở nơi các tập trước đã dùng. Đưa phần lớn câu chuyện sang nơi mới.")
    if now["hero"] and now["hero"] == prev["hero"] and now["move"] == prev["move"] and now["fled"] and prev["fled"]:
        out.append(f"Cả tập: cao trào giống Tập {n}, vẫn là {now['hero']} ra đòn cuối{' bằng ' + now['move'] if now['move'] else ''} rồi kẻ địch rút lui. Đổi cách gỡ hoặc đổi người quyết định.")
    return out
