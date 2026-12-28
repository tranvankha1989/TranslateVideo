"""Phép chào hỏi: ai quỳ hay cúi chào ai cũng phải nói thành lời, để người xem hiểu động tác đó là gì."""
from app.schemas.film import FilmBeat, FilmProject, FilmScene

from .engine.director import COURTLY, FOE, GREET, plan
from .store import is_foe


def _elder(project: FilmProject, cid: str) -> str:
    """Cách gọi bậc bề trên theo vai của người đó; không phải bề trên thì trống."""
    from .script_form import MASTER
    role = next((c.role for c in project.characters if c.id == cid), "")
    m = MASTER.search(role)
    return "sư phụ" if m and m[0].lower() == "thầy" else m[0].lower() if m else ""


def silent(project: FilmProject, scene: FilmScene) -> list[tuple[int, str, str]]:
    """(thứ tự bước, ai chào, chào ai) của những lần cúi chào mà không ai nói câu nào."""
    if project.genre not in COURTLY:
        return []
    marks = {c.id + FOE: 1 for c in project.characters if is_foe(c.role)}
    steps = plan([b.model_dump() for b in scene.beats], marks, scene.model_dump(exclude={"beats"}))
    at = {b.id: n for n, b in enumerate(scene.beats)}
    return [(at[b["id"]], b["who"], b["target"]) for b in steps if b.get("type") == "act" and b.get("doing") == "bow" and b.get("target") and not b.get("told") and b.get("id") in at]


def words(project: FilmProject, scene: FilmScene, n: int, who: str, target: str) -> str:
    """Câu nên nói lúc cúi chào. Chỉ viết thay khi chắc chắn đúng vai: đệ tử với sư phụ, thuộc hạ với chủ."""
    elder = _elder(project, target)
    met = any(b.type == "enter" and b.who in (who, target) for b in scene.beats[:n + 1]) or not any(b.type == "say" and b.who == who and b.target == target for b in scene.beats[:n])
    if elder and not _elder(project, who):
        return f"Đệ tử bái kiến {elder}." if met else f"Đệ tử xin nghe lời {elder}."
    foes = {c.id for c in project.characters if is_foe(c.role)}
    if {who, target} <= foes:
        return "Thuộc hạ tham kiến đại nhân." if met else "Thuộc hạ tuân lệnh."
    return ""


def speak(project: FilmProject, scene: FilmScene) -> FilmScene:
    """Thêm câu chào vào những lần cúi chào câm. Đã chào người đó trong cảnh rồi thì thôi."""
    for n, who, target in reversed(silent(project, scene)):
        line = words(project, scene, n, who, target)
        if line and len(scene.beats) < 40 and not any(b.type == "say" and b.who == who and b.target == target and GREET.search(b.text.lower()) for b in scene.beats):
            scene.beats.insert(n + 1, FilmBeat(type="say", who=who, target=target, text=line, emotion="calm"))
    return scene
