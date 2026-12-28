"""Kho vũ khí của người dùng: thêm món riêng, xóa bớt món không dùng. Dùng chung cho mọi phim.

Món riêng luôn dựa trên một món gốc trong arms.ARMS. Món gốc lo cách cầm, cách đánh, tung chiêu và tiếng động; món riêng chỉ thay hình và tên.
"""
import json
import os
import threading
from uuid import uuid4

import cv2

from . import store
from .engine import arms, sheet, weapon_art
from .store import FilmError

MOST = 60
_lock = threading.Lock()
# Cách đánh cho người dùng chọn. Món uốn được (roi, nhuyễn kiếm, nhị khúc) phải do app vẽ nên không có ở đây.
STYLES = ("sword", "short_sword", "great_sword", "twin_swords", "tang_blade", "twin_blades", "heavy_blade", "spear", "great_blade", "sickle", "staff", "great_axe",
          "iron_fan", "judge_brush", "magic_staff", "long_bow", "short_bow", "crossbow", "knives", "stars", "god_seal", "spirit_orb")


def home():
    return store.FILMS_DIR / "_vukhi"


def _read() -> dict:
    try:
        book = json.loads((home() / "kho.json").read_text(encoding="utf-8"))
        return {"own": [w for w in book["own"] if arms.base(w["id"]) != w["id"]], "hidden": list(book["hidden"])}
    except (OSError, ValueError, KeyError, TypeError):
        return {"own": [], "hidden": []}


def _use(book: dict) -> dict:
    """Đưa sổ vào bộ nhớ để kịch bản, biên kịch AI và các ô chọn đều biết."""
    arms.OWN.clear()
    arms.OWN.update({w["id"]: w["name"] for w in book["own"]})
    arms.HIDDEN.clear()
    arms.HIDDEN.update(book["hidden"])
    arms._names.cache_clear()
    return {"own": [{**w, "base": arms.base(w["id"])} for w in book["own"]], "hidden": book["hidden"], "styles": list(STYLES)}


def _write(book: dict) -> dict:
    home().mkdir(parents=True, exist_ok=True)
    tmp = home() / f"kho-{uuid4().hex[:6]}.tam"
    tmp.write_text(json.dumps(book, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, home() / "kho.json")
    return _use(book)


def view() -> dict:
    with _lock:
        return _use(_read())


def add(name: str, base: str, data: bytes) -> dict:
    name = " ".join(name.split())
    if not name:
        raise FilmError("Hãy đặt tên cho vũ khí.")
    if base not in STYLES:
        raise FilmError("Hãy chọn cách đánh cho vũ khí.")
    try:
        full, icon = weapon_art.intake(data, base)
    except ValueError as exc:
        raise FilmError(str(exc)) from exc
    with _lock:
        book = _read()
        if len(book["own"]) >= MOST:
            raise FilmError(f"Kho chỉ giữ được {MOST} món riêng.")
        taken = {n.casefold() for n in (*(w["name"] for w in book["own"]), *(a.name for a in arms.ARMS.values()))}
        if name.casefold() in taken:
            raise FilmError("Đã có món tên này. Hãy đặt tên khác để kịch bản không gọi nhầm.")
        kid = f"own-{base}-{uuid4().hex[:8]}"
        home().mkdir(parents=True, exist_ok=True)
        (home() / f"{kid}.png").write_bytes(full)
        k = 240 / max(icon.shape[:2])
        (home() / f"{kid}_nho.png").write_bytes(sheet.encode(cv2.resize(icon, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else icon))
        book["own"].append({"id": kid, "name": name})
        return _write(book)


def hide(ids: list[str]) -> dict:
    """Các món đã xóa khỏi kho. Hình vẫn giữ để lấy lại được, và phim đang dùng món đó không bị hỏng."""
    with _lock:
        book = _read()
        known = {*arms.ARMS, *(w["id"] for w in book["own"])}
        book["hidden"] = [k for k in dict.fromkeys(ids) if k in known]
        return _write(book)


def icon(kid: str):
    path = home() / f"{kid}_nho.png"
    if arms.base(kid) == kid or not path.is_file():
        raise FilmError("Không tìm thấy hình vũ khí.")
    return path


def resolve(spec: dict) -> dict:
    """Trước khi vẽ: đổi món riêng thành món gốc để đánh đúng kiểu, kèm hình riêng cho đúng người cầm."""
    text = json.dumps(spec, ensure_ascii=False)
    if '"own-' not in text:
        return spec
    spec = json.loads(text)
    scenes = [s for s in (spec.get("scene"), *(spec.get("scenes") or [])) if isinstance(s, dict)]
    held = spec.get("weapons") or {}
    for c in [*(spec.get("characters") or []), *([spec["character"]] if spec.get("character") else [])]:
        mine = [c.get("weapon"), *(b.get("weapon") for s in scenes for b in s.get("beats") or [] if b.get("who") == c.get("id")), held.get(c.get("id"))]
        arts = {arms.base(k): str(home() / f"{k}.png") for k in mine if k and arms.base(k) != k}  # món đang cầm xét sau cùng nên thắng
        if arts:
            c["look"] = {**(c.get("look") or {}), "arts": arts}
        c["weapon"] = arms.base(c.get("weapon"))
    for s in scenes:
        for b in s.get("beats") or []:
            if b.get("weapon"):
                b["weapon"] = arms.base(b["weapon"])
    if held:
        spec["weapons"] = {k: arms.base(v) if isinstance(v, str) else v for k, v in held.items()}
    return spec


view()
