"""Ai được phép chết, và chết rồi thì sao.

Nguyên tắc: đòn chí mạng (đâm xuyên, chém đứt đầu) chỉ dành cho người mà truyện đã định là chết ngay trong tập, hoặc vai phụ đã hết phần.
Nhân vật chính, sư phụ, đồng đội chỉ chết khi người làm phim đã ghi điều đó trong ý tưởng hay kịch bản gốc. Người đã chết không quay lại; chỗ trống để dành cho nhân vật mới.
"""
import re

from .engine.craft import ENDINGS
from .engine.extras import MOST, is_crowd
from .engine.genres import style

DIE = r"chết|hy sinh|hi sinh|bỏ mạng|tử trận|qua đời|bị giết|mất mạng|lìa đời"
LOST = "clone"  # chỉ mất một phân thân
NAMES = {k: c.name for k, c in ENDINGS.items()}


def minor(c) -> bool:
    """Phe phản diện hoặc vai phụ. Còn lại (nhân vật chính, sư phụ, đồng đội) là người được thương mến, AI không được tự cho chết."""
    from .store import is_foe
    return is_foe(c.role) or is_crowd(c.role) or bool(re.search(r"(nhân vật|vai|tuyến) (phụ|quần chúng)|quần chúng|\bside\b", c.role.lower()))


def meant(project, who) -> bool:
    """Người làm phim đã định cho người này chết chưa: trong cùng một câu có tên và chuyện chết."""
    c = next((c for c in project.characters if c.id == who), None)
    said = " ".join(f"{e.idea}. {e.source}." for e in project.episodes).lower()
    return bool(c) and any(c.name.lower() in part and re.search(DIE, part) for part in re.split(r"[.!?;\n]", said))


def allowed(project, who, death=None) -> bool:
    c = next((c for c in project.characters if c.id == who), None)
    if death == LOST:  # nguyên thần không chết nên ai cũng được, trẻ em xem cũng được
        return c is not None and not is_crowd(c.role)
    return c is not None and style(project.genre).blood and (minor(c) or meant(project, who))


def killed(scenes) -> set[str]:
    """Những người chết trong các cảnh này và không được cứu sống lại."""
    out: set[str] = set()
    for b in (b for s in scenes for b in s.beats):
        if b.type == "finish" and b.death and b.death != LOST and b.target:
            out.add(b.target)
        elif b.type == "heal":
            out.discard(b.who)
    return out


def crowds(project) -> list:
    return [c for c in project.characters if is_crowd(c.role)]


def as_mob(project, b: dict) -> dict:
    """Đánh với vai quần chúng là dẹp cả toán, không phải tay đôi; người có tên thì không nhân ra thành toán được."""
    crowd = b.get("target") in {c.id for c in crowds(project)}
    if crowd and (b.get("type") in ("fight", "finish") or b.get("type") == "special" and b.get("result") != "block"):
        many = 1 if b["type"] == "finish" else 5 if b.get("length") == "long" else 3
        return {"type": "mob", "who": b.get("who"), "target": b["target"], "text": "", "shots": many, "death": "pierce" if b.get("death") else None, "form": b.get("form"), "frames": b.get("frames") or []}
    if b.get("type") == "mob":
        b["shots"] = max(1, min(MOST, int(b["shots"]))) if str(b.get("shots") or "").isdigit() else 3
        if not crowd:
            return {"type": "fight", "who": b.get("who"), "target": b.get("target"), "text": "", "length": "long" if b["shots"] > 3 else "short"}
    return b


def rules() -> str:
    """Luật cho AI viết kịch bản."""
    return ("Đòn chí mạng chỉ dành cho người mà truyện ĐỊNH CHO CHẾT ngay trong tập này, hoặc kẻ địch, vai phụ đã làm xong phần của mình trong truyện. Kẻ địch còn cần cho tập sau, người còn dang dở món nợ, lời hứa thì chỉ thua, bị thương hoặc bỏ chạy. "
            "Nhân vật chính, sư phụ, đồng đội không chết, trừ khi ý tưởng tập này ghi rõ. Muốn có cảnh ra đòn thật tay thì dùng vai QUẦN CHÚNG của phim (lính, lâu la): nhân vật có tên dẹp cả toán, không cần giới thiệu tên, không tính là mất nhân vật; vẫn phải có lý do họ xông tới, và phim chưa có vai quần chúng thì đừng tự thêm. Phe nào cũng có thể có quân: lính của kẻ địch, môn sinh hay dân binh của phe chính. Người có tên: mỗi tập nhiều nhất một cái chết, đa số tập không có. Trước đó người xem phải biết người ấy là ai và vì sao tới bước này; sau đó phải có người phản ứng và một điều thay đổi. "
            "Lời trăn trối nói TRƯỚC đòn này, trúng rồi là không nói nữa. Đã chết thì mọi cảnh, mọi tập sau không xuất hiện, không nói, chỉ được nhắc tới; chỗ trống để dành cho nhân vật mới: gài một mối nối (người báo thù, kẻ đứng sau, người kế vị) vào chuyện dang dở. "
            "PHÂN THÂN (death = clone): nhân vật có nguyên thần và biết tách phân thân thì khi bị giết chỉ mất một phân thân, không tính là chết, sau đó vẫn xuất hiện được. Trước đó phải gài ít nhất một dấu hiệu (không có bóng, tay lạnh, trả lời lệch một chuyện riêng, đánh yếu hơn mọi khi); thân tan rồi thì có người nhận ra và nói rõ cho người xem: đó chỉ là phân thân, nguyên thần còn ở nơi khác. Nguyên thần phải trả giá (hao công lực, lộ chỗ ẩn), cả phim dùng thật ít để cái chết còn sức nặng. "
            "Các kiểu: " + "; ".join(f"{k} = {c.name}, dùng để {c.why}, không dùng khi {c.never}" for k, c in ENDINGS.items()))


def battle(project) -> str:
    """Cách dùng quân hai phe cho đẹp mắt mà vẫn có lý; phim chưa có vai quần chúng thì để trống."""
    from .store import is_foe

    troops = crowds(project)
    if not troops:
        return ""
    foes, ours = [c.name for c in troops if is_foe(c.role)], [c.name for c in troops if not is_foe(c.role)]
    who = "; ".join(x for x in (f"quân phe địch: {', '.join(foes)}" if foes else "", f"quân phe chính: {', '.join(ours)}" if ours else "") if x)
    both = (" Có quân cả hai phe thì mở trận bằng hai toán giáp lá cà, rồi người có tên hai bên mới bước ra; quân phe chính yếu thế hơn nên người xem thấy vì sao nhân vật chính phải ra tay. "
            "Quân phe chính là người có quê, có nhà, được nhân vật chính lo cho: thua thì được dìu đi, băng bó, không chết hàng loạt cho có.") if foes and ours else ""
    return (f"""TRẬN ĐÁNH CÓ QUÂN ({who}):
- Truyện có quân địch kéo tới thì tập đó có ít nhất HAI trận đáng xem, mỗi trận một lý do: trận đầu đánh toán lính (mỗi người trong nhóm nhận một toán, mỗi người một chiêu có tên khác nhau), trận sau đấu với kẻ cầm đầu qua nhiều hiệp: bị ép lùi, tìm ra sơ hở, phản công, rồi đòn quyết định. Giữa hai trận phải có một cuộc nói chuyện hay một biến cố làm đổi tình thế.
- Lính tới vì được lệnh làm một việc cụ thể (chặn đường, cướp vật, bắt người), nói rõ trước khi đánh. Tập không có lý do để quân kéo tới thì đừng đưa quân vào.{both}

""")
