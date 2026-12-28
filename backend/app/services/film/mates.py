"""Chiêu của thú cưng trong kịch bản: ai là chủ, chiêu nào, nhắm vào ai."""
from typing import Optional

from app.schemas.film import FilmCharacter, FilmProject, PetSkill

RESULT = {"attack": "hit", "guard": "block", "heal": None}
DOES = {"attack": "đánh địch", "guard": "che chắn cho chủ, đỡ trọn một chiêu của địch", "heal": "chữa thương"}


def label(s: PetSkill) -> str:
    return s.name or DOES[s.does].split(",")[0]


def told(c: FilmCharacter) -> str:
    """Thú cưng của một người, viết cho biên kịch đọc."""
    p = c.look.pet
    about = f"{p.name or 'chưa đặt tên'}, {p.describe}".strip(" ,")
    return about + (". Chiêu của nó: " + "; ".join(f"{label(s)} ({DOES[s.does]}{', ' + s.describe if s.describe else ''})" for s in p.skills) if p.skills else ". Chưa có chiêu, không đánh được")


def settle(project: FilmProject, who: Optional[str], target: Optional[str], skill: str, text: str = "") -> Optional[dict]:
    """Ghép một bước thú cưng ra tay cho đúng. None khi không ai có thú biết chiêu hoặc thiếu địch."""
    owners = [c for c in project.characters if c.look.pet and c.look.pet.skills]
    low = f"{skill} {text}".casefold()
    owner = next((c for c in owners if c.id == who), None) or next((c for c in owners if c.look.pet.name and c.look.pet.name.casefold() in low), None)
    if owner is None:
        owner = owners[0] if len(owners) == 1 and who is None else None
    if owner is None:
        return None
    if target in (None, owner.id) and who not in (None, owner.id):
        target = who  # ghi "tên con thú → địch" thì người đọc được đầu tiên chính là địch
    mine = owner.look.pet.skills
    pick = next((s for s in mine if s.id == skill), None) or next((s for s in sorted(mine, key=lambda s: -len(s.name)) if s.name and s.name.casefold() in low), None) or mine[0]
    if target == owner.id:
        target = None
    if pick.does != "heal" and not target:
        return None
    return {"type": "pet", "who": owner.id, "target": target, "form": pick.id, "result": RESULT[pick.does]}
