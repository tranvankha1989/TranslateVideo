"""Đạo diễn tự động: đọc các bước trong kịch bản (nói, đánh, bắn…) rồi dàn thành cảnh quay.

Thời gian tính theo khung truyện (30 khung/giây). Mỗi bước nhận mốc `self.t` và đẩy nó tới lúc bước kết thúc.
"""
import colorsys
import math
import random
import re
from pathlib import Path
from types import SimpleNamespace
from zlib import crc32

import cv2
import numpy as np

from . import draw as D
from . import acted, angles, arenas, arms, camera, closing, craft, cues, deadly, duels, elements, extras, gear, genres, hands, moves, noises, props, situation, staging, stances, tactics, terrain, things, vfx, weather, wounds, pets
from .backgrounds import INSIDE, base, is_dark, place_key
from .barriers import Barrier
from .doings import PAIRED
from .draw import RR, TALL, Ht, W, bgr, circ, line, poly
from .motion import CHEST, HEAD, HIP, LH, NECK, RE, RF, RH, RUN_CYCLE, WALK_CYCLE, fit, pose, ss
from .stage import BLADES, NV, Canh, cape, scarf

SLASH = [("02_09", 50, 66, 82), ("02_09", 122, 132, 142), ("02_09", 184, 195, 206)]
PUNCH = [("144_20", 262, 276, 288, HIP), ("113_13", 46, 55, 64, NECK)]
KICK = [("135_07", 17, 30.5, 44, HEAD), ("135_11", 72, 84.5, 100, CHEST)]
# Các kiểu binh khí chạm nhau: độ cao điểm chạm so với cổ; góc lưỡi lúc chạm và lúc vung của người đánh, của người đỡ
CLASH = [(6, (50, 128), (52, 8)), (26, (-10, 96), (80, 28)), (-70, (-40, 44), (-36, -100)), (14, (22, 150), (64, -30))]
EYES = {"angry": "angry", "scared": "wide", "surprised": "wide", "sad": "normal", "calm": "normal", "normal": "normal"}
MILD = {"scared": "uneasy", "surprised": "normal"}  # nói bình thường thì chỉ lo lắng, để ý; chưa tới mức trợn mắt há miệng
SHOCK = 24  # khung: giật mình thật thì cũng chỉ thoáng qua


def startled(text: str) -> bool:
    """Câu này có phải lúc giật mình, hoảng hốt thật không."""
    return "!" in text


AWAKE = "*"  # hậu tố trong sổ vũ khí: người này đang mang hình thái nào
WOUND, POSE, FOE = "!", "^", "~"  # mức bị thương (1..3), đang "kneel" hay "down", thuộc phe phản diện
PLACE = "@"  # nơi diễn ra cảnh trước: sang nơi khác thì không còn nằm hay quỳ nữa
COURTLY = (None, "wuxia", "fairy")  # thể loại chào nhau bằng ôm quyền
HONOR = "?"  # đang quỳ để tỏ lòng kính trọng ai, chứ không phải vì bị thương
TEAM = "|"  # nhóm nhân vật chính hiện lên khi lời kể không gọi tên ai
MARKS = (AWAKE, WOUND, POSE, FOE, "=", "+", HONOR, deadly.DEAD)
DEAD = deadly.DEAD
ICE, EXTRA, SIDE = "=", "&", "%"  # đang bị đóng băng; người đứng đó mà không có việc; lời tả đặt ai bên trái (-1), giữa (0), phải (1)
VIEW = "$"  # góc nhìn thứ mấy của nơi này, để hai cảnh cùng một chỗ không trông y hệt
HEADING = ">"  # chuyến đi đang về phía nào: 1 sang phải, -1 sang trái (đường về)
STAGE = (EXTRA, SIDE, VIEW, HEADING, TEAM)
SORE = "+"  # vết thương nằm ở cánh tay
FIGHTS = "fights"  # trận thứ mấy của phim: để trận sau không đánh y như trận trước
ORDER = "#"  # trong sổ vũ khí: thứ tự đứng từ trái sang phải lúc hết cảnh trước, để sang cảnh sau không ai nhảy bên
RISE = ("enter", "leave", "fight", "shoot", "special", "finish", "get_up", "get_weapon", "awaken", "calm_down", "break_weapon", "train", "mob")
WALK, RUN = 9.4, 13.5  # quãng đường mỗi khung


def _rgb(value, fallback=(24, 28, 50)):
    try:
        v = str(value).lstrip("#")
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, TypeError):
        return fallback


def _shade(c, k):
    h, l, s = colorsys.rgb_to_hls(*[x / 255 for x in c])
    l = min(1, l * k + (.10 if k > 1 else 0))
    return tuple(int(255 * x) for x in colorsys.hls_to_rgb(h, l, s))


def actor_look(char: dict, files_dir: Path, dark: bool) -> dict:
    """Đổi hồ sơ nhân vật thành thông số vẽ."""
    L = char.get("look") or {}
    base = _rgb(L.get("color"))
    bright = sum(base) > 420
    look = {
        "scale": .62 if L.get("size") == "child" else 1.0,
        "color": bgr(*base), "color2": bgr(*_shade(base, .78 if bright else 1.45)),
        "hat": bool(L.get("hat")), "hair": None if L.get("hair") in (None, "none") else L["hair"],
        "hair_color": bgr(*_rgb(L.get("hair_color"), (222, 222, 230))), "beard": bool(L.get("beard")),
        "scarf": bgr(*_rgb(L.get("scarf"))) if L.get("scarf") else None,
        "cape": bgr(*_rgb(L.get("cape"))) if L.get("cape") else None,
        "cape_style": L.get("cape_style") if L.get("cape") else None, "cape_trim": bgr(*_rgb(L.get("cape_trim"), (232, 190, 96))),
        "eyes": "fire" if L.get("hair") == "fire" else "normal",
    }
    if dark:
        look["rim"] = bgr(120, 140, 190) if bright else bgr(190, 210, 255)
    mode = L.get("mode") or "design"
    if mode == "head" and L.get("head_image") and (files_dir / L["head_image"]).is_file():
        look["head_image"] = str(files_dir / L["head_image"])
        look["hair"] = "fire" if look["hair"] == "fire" else None
    if mode == "body" and L.get("body_image") and (files_dir / L["body_image"]).is_file():
        fresh = L.get("angles_of") in (None, L["body_image"])  # hình chính đã đổi thì bốn góc cũ không còn giống nhân vật
        look["angles"] = {k: _file(files_dir, v) for k, v in (L.get("angles") or {}).items() if fresh and k in angles.KINDS and _file(files_dir, v)}
        if not angles.same_clothes(str(files_dir / L["body_image"]), tuple(look["angles"].values())):
            look["angles"] = {}
        look.update(body_image=str(files_dir / L["body_image"]), joints=L.get("joints") or {}, scarf=None, hat=False,
                    faces={k: _file(files_dir, v) for k, v in (L.get("faces") or {}).items() if _file(files_dir, v)})
    look["gear"] = [{**g, "col": bgr(*_rgb(g.get("color") or gear.GEAR[g["kind"]][1]))} for g in L.get("gear") or []
                    if look.get("body_image") or g["kind"] not in ("hat", "scarf")]  # nhân vật không có hình đã có nón và khăn riêng
    look["arts"] = L.get("arts") or {}
    mate = L.get("pet") or {}
    look["pet"] = {**mate, "image": _file(files_dir, mate.get("image"))} if _file(files_dir, mate.get("image")) else None
    look["mate"] = {k: mate[k] for k in ("way", "size") if k in mate}
    look["tricks"] = {}
    for m in mate.get("skills") or []:
        el = m.get("element")
        move = {"clone": "slash", "array": "sky"}.get(m.get("move"), m.get("move"))  # con thú không phân thân, không bày trận
        look["tricks"][m["id"]] = {**elements.make(el, bgr(*_rgb(m.get("color"), elements.COLORS.get(el, elements.COLORS["lightning"]))), None, m.get("style"), None, move), "blade": False}
    if L.get("arm_image") and L.get("arm_kind") in arms.ARMS and (files_dir / L["arm_image"]).is_file():
        look.update(arm_image=str(files_dir / L["arm_image"]), arm_kind=L["arm_kind"])
    normal = look.get("body_image") or look.get("head_image")
    shared = _file(files_dir, L.get("awake_image")) if normal else None
    look["forms"] = {}
    for m in L.get("forms") or []:
        el = m.get("element")
        col = bgr(*_rgb(m.get("color"), elements.COLORS.get(el, elements.COLORS["lightning"])))
        own = _file(files_dir, m.get("image")) if normal else None
        look["forms"][m["id"]] = elements.make(el, col, own or ((shared, normal, col) if shared else None), m.get("style"), _file(files_dir, m.get("icon")), m.get("move"), _file(files_dir, m.get("thing")))
        look["forms"][m["id"]]["blade"] = bool(BLADED.search(f"{m.get('name') or ''} {m.get('describe') or ''}".lower()))
    return look


def _file(folder: Path, name):
    return str(folder / name) if name and (folder / name).is_file() else None


def form_of(look: dict, form_id) -> dict:
    """Hình thái theo id; không rõ thì lấy cái đầu tiên của nhân vật, chưa đặt cái nào thì là lôi."""
    forms = look["forms"]
    return forms.get(form_id) or next(iter(forms.values()), elements.DEFAULT)


SOARING = ("lightning", "wind", "light")  # hệ nào thì bay lên không rồi mới tung chiêu
EXHAUSTED = ("fight", "mob", "special", "shoot", "train", "finish", "awaken")
BLADED = re.compile(r"\b(kiếm|trảm|đao|chém|rìu|binh khí|vũ khí)\b")  # chiêu phải có binh khí trong tay mới thi triển được
DRAWN = re.compile(r"\b(nhát|đường|mũi|lưỡi|thanh|chiêu) (kiếm|đao)\b")
FAKE = re.compile(r"(không phải|đâu phải|chẳng phải)( là)? (sư|thầy|người|cha|mẹ|huynh|tỷ|chủ|ông|bà)|giả (mạo|dạng|danh)|kẻ giả|mạo danh|ngươi là ai")
DIP = re.compile(r"(ngâm|nhúng|thò|dầm|rửa|khoát|đặt|thả)\b.{0,24}\b(suối|nước|hồ|sông|ao|dòng|giếng|thuốc)\b")
LOST = re.compile(r"đi vòng|đi lạc|lạc (đường|lối)|vòng (lại|vòng)|về (lại )?chỗ cũ|lòng vòng|mê trận|không (tìm )?(ra|thấy) (lối|đường)|đi mãi")
CLEAR = re.compile(r"mở (đường|lối)|phá (sương|trận|vây)|xua (tan )?(sương|mây|khói)|chắn (đường|lối)|bịt (kín|lối)|lấp (kín|lối)")


def _obstacle(texts: list, scene: dict) -> str:
    """Đánh vào vật gì: chỉ lúc khổ luyện mới đánh đá, còn "mở đường" thì phá đúng thứ đang chắn đường."""
    said = " ".join(texts).lower()
    if not CLEAR.search(said):
        return "rock"
    if "fog" in (scene.get("air") or []) and re.search(r"\b(sương|trận)\b", said):
        return "fog"
    if re.search(r"\b(cửa|cổng|hang|động|hầm|mộ|cánh cổng)\b", said) or scene.get("background") in ("cave", "hall"):
        return "door"
    if "fog" in (scene.get("air") or []) or re.search(r"sương|khói|trận", said):
        return "fog"
    return "trees"


def plan(beats: list, state: dict | None = None, scene: dict | None = None) -> list[dict]:
    """Đọc trước vài bước để hiểu ý kịch bản: ai đỡ đòn thay ai, quỳ vì kính trọng hay vì kiệt sức, đánh vào vật gì, lúc nào phải đứng dậy."""
    state, scene = state or {}, scene or {}
    out = [dict(b) for b in beats if isinstance(b, dict)]
    foes = {k[:-1] for k in state if k.endswith(FOE)}
    for b in out:  # cả toán quần chúng chạy vào lúc đánh, không phải người đứng sẵn trong cảnh
        if b.get("type") == "mob":
            b["crew"], b["target"] = b.get("target") or b.get("crew"), None
    for b, after in zip(out, out[1:]):  # A tung chiêu trúng B mà ngay sau đó C ngã: C lao vào đỡ thay B, nhưng chỉ khi C cùng phe với B
        if (b.get("type") == "special" and b.get("result") != "block" and not b.get("shield") and not b.get("area")
                and after.get("type") == "fall" and after.get("who") not in (None, b.get("who"), b.get("target"))
                and ((after["who"] in foes) == (b.get("target") in foes) != (b.get("who") in foes))):
            b["shield"] = after["who"]
    for k, item in sorted(props.handing(out).items(), reverse=True):  # "Cầm lấy" mà kịch bản quên ghi việc đưa đồ: diễn luôn cho người xem thấy
        out.insert(k, {"type": "give", "who": out[k]["who"], "target": out[k]["target"], "item": item})
    for b, after in zip(out, out[1:]):  # vừa chìa ra vừa nói, đừng đưa xong rồi mới nói
        if b.get("type") == "give" and after.get("type") == "say" and after.get("text") and (after.get("who"), after.get("target")) == (b.get("who"), b.get("target")):
            b["told"] = after["give"] = True
        if b.get("type") == "fight":
            b["kneels"] = after.get("type") in ("kneel", "fall", "hurt") and after.get("who") == b.get("target")  # thua rồi quỳ luôn thì đừng đứng dậy cho có
            b["again"] = after.get("type") in ("special", "finish") and after.get("who") == b.get("who")  # chiêu lớn kịch bản đã để dành cho bước sau
    return _tempers(_meaning(out, state, scene, foes), state, scene, foes)


def _skill(b: dict, weapons: dict, log: list | None = None) -> str:
    """Kỹ năng dàn dựng hợp với tình thế của trận này. Có người đánh xa thì cách đánh do vũ khí quyết định."""
    if any(tactics.reach(weapons.get(b.get(k))) for k in ("who", "target")):
        return ""
    return craft.choose(b.get("mood") or "even", weapons.get(craft.LOG) or [] if log is None else log)


def _tempers(beats: list, state: dict, scene: dict, foes: set) -> list[dict]:
    """Ghi tình thế cho từng trận, có tính cả ai vừa bị thương ngay trong cảnh này."""
    wounds = {k[:-1]: v for k, v in state.items() if k.endswith(WOUND)}
    for k, b in enumerate(beats):
        kind, who, target = b.get("type"), b.get("who"), b.get("target")
        if kind == "fight" and who and target:
            b["stated"], b["mood"] = bool(b.get("mood")), situation.read(beats, k, wounds, foes, f"{scene.get('title') or ''}. {scene.get('context') or ''}")
        elif kind in ("special", "shoot", "finish") and b.get("result") not in ("block", "miss") and target:
            wounds[b.get("shield") or target] = 2
        elif kind in ("hurt", "fall") and who:
            wounds[who] = 2
        elif kind == "heal":
            wounds.pop(who, None)
        elif kind == "act" and b.get("doing") == "tend":
            wounds.pop(target, None)
    return beats


GREET = re.compile(r"bái kiến|tham kiến|ra mắt|bái tạ|đa tạ|cáo từ|cáo lui|kính chào|khấu kiến|tuân (lệnh|mệnh)|vâng lệnh|(đệ tử|con|đồ nhi|vãn bối|tại hạ|thuộc hạ) (xin )?(kính )?chào|chào (sư|thầy|tiền bối|chưởng môn|đại nhân)")
PLEA = re.compile(r"xin lỗi|tha (thứ|tội|mạng|cho)|tạ tội|có tội|đáng tội|trách phạt|chịu phạt|lỗi (của|tại|là)|con sai|đệ sai|xin thề|thề (rằng|sẽ|với)|cầu xin|van xin|xin người (cứu|nhận|thu)|bái sư|làm (đồ đệ|đệ tử)|thu nhận|thỉnh tội|dập đầu|nói dối|đã lừa|đã giấu|nhận lỗi|có lỗi|hối hận|sợ chết|hèn nhát")


def _gesture(beats: list, k: int, who: str, master: str):
    """Câu nói đi kèm động tác quỳ hay cúi chào ở bước k: câu ngay sau, không có thì câu ngay trước. Trả về None nếu là động tác câm."""
    near = [beats[n] for n in (k + 1, k - 1, k + 2) if 0 <= n < len(beats)]
    return next((b for b in near if b.get("type") == "say" and b.get("who") == who and (b.get("text") or "").strip() and b.get("target") in (None, who, master)), None)


def _meaning(beats: list, state: dict, scene: dict, foes: set) -> list[dict]:
    text = lambda b: (b.get("text") or "").lower()
    honor = {k[:-1]: v for k, v in state.items() if k.endswith(HONOR)}  # ai đang quỳ trước ai
    weary = {k[:-1] for k, v in state.items() if k.endswith(WOUND) and v > 1}
    out = []
    for k, b in enumerate(beats):
        kind, who = b.get("type"), b.get("who")
        back = beats[max(0, k - 3):k]
        if kind in EXHAUSTED:
            weary |= {who} if kind == "train" else {who, b.get("target")}
        if kind in ("hurt", "fall"):
            weary.add(who)
        elif kind == "heal":
            weary.discard(who)
        if kind == "kneel" and who:
            to = next((x for x in back[::-1] if x.get("type") in ("say", "enter") and x.get("who") not in (None, who)), None)
            if any(x.get("type") == "say" and DIP.search(text(x)) for x in back):
                b["soak"] = True
            elif who not in weary:
                own = next((x for x in beats[k + 1:k + 2] if x.get("type") == "say" and x.get("who") == who and x.get("target") not in (None, who)), None)
                master = b.get("target") or (to or {}).get("who") or (own or {}).get("target")  # vừa bước vào đã quỳ rồi mới thưa: xem câu thưa nói với ai
                if master and master != who and (master in foes) == (who in foes):
                    said = _gesture(beats, k, who, master)
                    raised = any(x.get("type") == "act" and x.get("doing") == "lift" and x.get("target") == who for x in beats[k + 1:k + 6])  # lát nữa có người đỡ dậy thì đúng là quỳ
                    if raised or said and PLEA.search(text(said)):  # chỉ lúc nhận tội, cầu xin, thề, bái sư mới quỳ hẳn xuống
                        b["honor"] = honor[who] = master
                    else:
                        b.update(type="act", doing="bow", target=master)
                        kind = "act"
        if kind == "act" and b.get("doing") == "bow" and b.get("target"):
            said = _gesture(beats, k, who, b["target"])
            if said:  # vừa thưa vừa cúi đầu, người xem hiểu ngay đang chào ai
                b["told"] = said["bow"] = True
                said["target"] = said.get("target") or b["target"]
        elif kind == "say" and b.get("target") not in (None, who) and GREET.search(text(b)) and (b["target"] in foes) == (who in foes):
            b["bow"] = True
        elif kind == "train" and not b.get("obstacle"):
            b["obstacle"] = _obstacle([text(x) for x in back] + [scene.get("context") or ""], scene)
        elif kind == "act" and b.get("doing") == "walk":
            b["lost"] = bool(LOST.search(" ".join([scene.get("context") or "", *(text(x) for x in beats[k + 1:k + 4])]).lower()))
        out.append(b)
        for x, master in list(honor.items()):  # người được kính trọng đi khuất, hoặc lộ ra là kẻ giả: không ai còn quỳ nữa
            if x == who and kind in RISE:
                del honor[x]
            elif kind == "leave" and who == master or kind == "say" and b.get("target") == master and FAKE.search(text(b)):
                del honor[x]
                out.append({"type": "get_up", "who": x, "aside": True})
    return out


ELSEWHERE = re.compile(r"cách đó|cùng lúc|trong khi|lúc này|phía bên kia|ở (một )?(nơi|chỗ) khác|bên kia|gần đó")


OLD = "<"  # sổ ghi theo cách của các bản trước, chỉ để nhận ra video đã dựng từ bản đó


def settle(state: dict, scene: dict) -> dict:
    """Bắt đầu cảnh mới: có dòng chữ kiểu "Mười năm sau" thì lành hẳn, chỉ đổi nơi thì vết thương nặng thành vết nhẹ."""
    out, place = dict(state), f"{scene.get('background')}|{scene.get('place') or ('' if str(scene.get('background_image') or '').startswith('canh_') else scene.get('background_image') or '')}"
    words = (scene.get("caption") or "").strip().lower()
    later = bool(words) and (state.get(OLD) == 1 or not ELSEWHERE.search(words))  # "Cách đó mấy chục trượng" là đổi chỗ, không phải đổi ngày
    if later or out.get(PLACE, place) != place:
        out = {k: 1 if k.endswith(WOUND) else v for k, v in out.items() if not k.endswith((POSE, HONOR)) and not (later and k.endswith((WOUND, SORE)))}
    out[PLACE] = place
    return out


def rested(state: dict) -> dict:
    """Sang tập mới thì mọi người đều đã đứng dậy, vết thương lành."""
    return {k: v for k, v in state.items() if not k.endswith((POSE, WOUND, SORE, HONOR)) and k not in (PLACE, ORDER, *STAGE)}


def infer_foes(beats: list, known, order: list) -> set:
    """Phim chưa ghi vai phản diện thì suy ra hai phe từ chuyện ai đánh ai; phe đứng bên phải ở cảnh trước vẫn là phe bên phải."""
    side: dict[str, int] = {}
    for b in beats:
        x, y = b.get("who"), b.get("target")
        if (b.get("type") in ("special", "shoot", "finish") or b.get("type") == "pet" and b.get("result")) and x and y and x in known and y in known and x != y:
            side.setdefault(x, 1 - side[y] if y in side else 0)
            side.setdefault(y, 1 - side[x])
    at = [[order.index(k) for k, v in side.items() if v == n and k in order] for n in (0, 1)]
    flip = bool(at[0] and at[1]) and sum(at[0]) / len(at[0]) > sum(at[1]) / len(at[1])
    return {k for k, v in side.items() if bool(v) != flip}


def present(beats: list, known, state: dict, extra=(), row=()) -> list[str]:
    """Những người có mặt sẵn từ đầu cảnh. Cảnh đã ghi ai đứng đâu (row) thì người ngoài danh sách không lạc vào."""
    first: dict[str, bool] = {}
    for b in beats:
        for who in (b.get("who"), b.get("target"), b.get("shield"), b.get("to")):
            if who and who in known:
                first.setdefault(who, not (b.get("type") == "enter" and who == b.get("who")))
    for who in [*extra, *(state.get(EXTRA) or [])]:
        if who in known:
            first.setdefault(who, True)
    for k in state:  # người bị thương từ cảnh trước vẫn còn ở đó
        if k.endswith(POSE) and k[:-1] in known and (not row or k[:-1] in row or state.get(OLD) == 1):
            first.setdefault(k[:-1], True)
    return [w for w, stay in first.items() if stay][:5]


def _carried_on(stay: list, was: list, row, foes: set) -> list[str]:
    """Cảnh trước ai đứng bên nào thì cảnh này vẫn đứng bên đó; người mới tới thì chen vào cạnh người mà kịch bản xếp đứng gần."""
    order, want = [w for w in was if w in stay], [w for w in row if w in stay] or stay
    for who in [*want, *stay]:
        if who in order:
            continue
        k = want.index(who) if who in want else len(want)
        before, after = next((x for x in reversed(want[:k]) if x in order), None), next((x for x in want[k + 1:] if x in order), None)
        if before and after and order.index(before) > order.index(after):  # hai người bên cạnh đã đổi bên so với kịch bản: soi gương theo
            before, after = after, before
        near = before or after
        right = bool(before) if row else before is not None
        if near and (near in foes) != (who in foes) and any((x in foes) == (who in foes) for x in order):  # đứng về phía người cùng phe
            near = next(x for x in (order if order.index(near) > len(order) / 2 else order[::-1]) if (x in foes) == (who in foes))
        order.insert(order.index(near) + right if near else len(order), who)
    side = lambda foe: [k for k, w in enumerate(order) if (w in foes) == foe]
    us, them = side(False), side(True)
    if us and them:  # hai phe không đứng lẫn vào nhau
        left = sum(them) / len(them) < sum(us) / len(us)
        order = sorted(order, key=lambda w: (w in foes) != left)
    return order


def line_up(stay: list, beats: list, state: dict, foes: set, known, row=()) -> list[str]:
    """Phe ta bên trái, phe địch bên phải; trong một phe thì giữ thứ tự của cảnh trước.
    Người đối mặt với địch đứng trước, người bị thương lùi về sau lưng đồng đội."""
    if sum(w in stay for w in state.get(ORDER) or []) > 1:
        return _carried_on(stay, state[ORDER], row, foes)
    old = [w for w in row if w in stay] or [w for w in state.get(ORDER) or [] if w in stay]
    if old:  # người mới chen vào cạnh người đứng ngay trước mình trong danh sách
        order = list(old)
        for k, w in enumerate(stay):
            if w not in order:
                before = next((x for x in reversed(stay[:k]) if x in order), None)
                order.insert(order.index(before) + 1 if before else 0, w)
        stay = order
    us, them = [w for w in stay if w not in foes], [w for w in stay if w in foes]
    if row:  # người dùng đã tự xếp thì theo đúng ý họ
        return stay
    told = state.get(SIDE) or {}
    place = lambda who: told.get(who, (1 if who in foes else -1) if us and them else 0)
    if not us or not them:
        return sorted(stay, key=place)
    rivals = lambda x, y: (x in foes) != (y in foes)

    def rank(who):  # càng lớn càng đứng gần đối phương
        weak = state.get(who + POSE) is not None or state.get(who + WOUND, 0) > 1
        busy = sum(1 for b in beats if who in (b.get("who"), b.get("target")) and b.get("who") != b.get("target")
                   and b.get("target") in known and b.get("who") in known and rivals(b["who"], b["target"]))
        return (not weak, not any(b.get("shield") == who for b in beats), 0 if len(old) > 1 else busy)

    return sorted(sorted(us, key=rank) + sorted(them[::-1], key=rank)[::-1], key=place)


def _after(state: dict, scene: dict, beats: list) -> list[str]:
    """Thứ tự đứng từ trái sang phải khi hết cảnh."""
    known = {k for k in state if not k.endswith(MARKS) and k not in (PLACE, ORDER, OLD, *STAGE)}
    known &= {b.get(k) for b in beats for k in ("who", "target", "shield", "to")} | {*(scene.get("cast") or []), *(state.get(EXTRA) or [])} | {k[:-1] for k in state if k.endswith(POSE)}
    gone: set[str] = set()
    foes = {k[:-1] for k in state if k.endswith(FOE)} & known or infer_foes(beats, known, state.get(ORDER) or [])
    row = line_up(present(beats, known, state, scene.get("cast") or [], scene.get("row") or ()), beats, state, foes, known, scene.get("row") or ())
    for n, b in enumerate(beats):
        who = b.get("who")
        if b.get("type") == "leave" and who in row:
            if b.get("how") not in ("blink", "sky"):  # tan biến tại chỗ thì vẫn nhớ chỗ đó
                k, right = row.index(who), b.get("side") == "right"
                if len(row) > 1 and k == (0 if right else len(row) - 1):  # cả nhóm chắn bên ấy thì đã quay lưng đi hướng kia
                    right = not right
                elif state.get(OLD) != 1 and _walled([w in foes and who not in foes for w in row], k, right):
                    right = not right
                row.remove(who)
                row.insert(len(row) if right else 0, who)  # đã đi về phía đó, lần sau gặp lại vẫn từ phía đó
            gone.add(who)
            continue
        if b.get("type") == "finish" and b.get("death") == "clone" and b.get("target") in row:
            gone.add(b["target"])
            continue
        for w in (who, b.get("target")):
            if w in known and (w not in row or w in gone and b.get("type") == "enter"):
                gone.discard(w)
                row = [x for x in row if x != w]
                row.insert(len(row) if (b.get("side") == "right" if b.get("type") == "enter" else len(row) % 2) else 0, w)
        v = b.get("target")
        if b.get("type") in ("fight", "special", "finish") and who in row and v in row and who != v and (who in foes) != (v in foes):  # bắn, phóng từ xa thì ai đứng đâu vẫn ở đó
            row = _facing(row, who, v, foes)
            if b["type"] == "special" and next((x.get("type") for x in beats[n + 1:] if x.get("who") == v), None) in ("kneel", "fall"):  # trúng chiêu văng ra sau lưng người đứng cạnh
                k, way = row.index(v), 1 if row.index(v) > row.index(who) else -1
                if 0 <= k + way < len(row):
                    row[k], row[k + way] = row[k + way], row[k]
        elif b.get("type") == "act" and b.get("doing") == "shield" and who in row and v in row and who != v:  # đứng chắn giữa người đó và kẻ địch
            right = any(x in foes for x in row[row.index(v):]) or not any(x in foes for x in row)
            row.remove(who)
            row.insert(row.index(v) + (1 if right else 0), who)
        elif (b.get("type") == "give" or b.get("type") == "act" and b.get("doing") in ("tend", "lift", "touch")) and who in row and v in row and who != v:  # đã bước tới tận nơi
            left = row.index(who) < row.index(v)
            row.remove(who)
            row.insert(row.index(v) + (0 if left else 1), who)
    return _merge(state.get(ORDER) or [], row)


def _walled(foe: list, k: int, right: bool) -> bool:
    """Đi về phía đó thì phải băng qua kẻ địch, trong khi phía sau lưng không có địch nào."""
    left, after = any(foe[:k]), any(foe[k + 1:])
    return after and not left if right else left and not after


def _facing(row: list, a, v, foes: set) -> list[str]:
    """Hai người giao đấu đứng đối mặt, đồng đội của ai lùi về sau lưng người đó."""
    turn = row.index(a) > row.index(v)
    line = row[::-1] if turn else list(row)
    i, j = line.index(a), line.index(v)
    between = line[i + 1:j]
    mine, theirs = [w for w in between if (w in foes) == (a in foes)], [w for w in between if (w in foes) != (a in foes)]
    line = line[:i] + mine + [a, v] + theirs + line[j + 1:]
    return line[::-1] if turn else line


def _merge(old: list, row: list) -> list[str]:
    """Người vắng mặt cảnh này vẫn giữ chỗ trong trí nhớ, để lúc trở lại không đổi bên."""
    seats, here = iter([w for w in row if w in old]), set(row)
    out = [next(seats) if w in here else w for w in old]
    for k, w in enumerate(row):
        if w not in out:
            out.insert(out.index(row[k - 1]) + 1 if k else 0, w)
    return out


def relapses(beats: list) -> set[int]:
    """Những lần bị thương không do ai đánh mà vì vết thương cũ ở tay toạc ra: lời thoại có nhắc tới tay, và người đó không vừa trúng đòn."""
    if not re.search(r"\b(tay|gân|vai)\b", " ".join(b.get("text") or "" for b in beats).lower()):
        return set()
    hit, out = set(), set()
    for k, b in enumerate(beats):
        who, v = b.get("who"), b.get("target")
        if b.get("type") in ("fight", "special", "shoot", "finish") or b.get("type") == "pet" and b.get("result") == "hit":
            hit.discard(who)
            if b["type"] in ("fight", "finish") or b.get("result") != "block":
                hit.add(v)
        elif b.get("type") == "hurt" and who not in hit:
            out.add(k)
    return out


GATE = re.compile(r"\b(?:cửa|cổng|lối (?:ra|vào|đi))\b[^.;!?]{0,24}\bbên (trái|phải)\b")


def gate(beats: list, scene: dict) -> int:
    """Vật chắn lối nằm phía nào: phá xong đi về phía nào thì nó ở phía đó, không thì theo lời tả. 0 là kịch bản không nói."""
    ways = {"left": -1, "right": 1}
    k = next((k for k, b in enumerate(beats) if b.get("type") == "train" and (b.get("obstacle") or "rock") != "rock"), None)
    if k is None:
        return 0
    for b in beats[k + 1:]:
        way = b.get("way") if b.get("type") == "act" else b.get("side") if b.get("type") == "leave" else None
        if b.get("who") == beats[k].get("who") and way in ways:
            return ways[way]
    told = GATE.search((scene.get("context") or "").lower())
    return 0 if not told else -1 if told.group(1) == "trái" else 1


def plan_old(beats: list) -> list[dict]:
    """Cách hiểu kịch bản của bản 3.27 trở về trước."""
    out = plan(beats)
    out = [b for b in out if not b.get("aside")]
    for b in out:
        b.pop("honor", None)
    for b, after in zip(out, out[1:]):
        if (b.get("type") == "special" and b.get("result") != "block" and not b.get("shield") and not b.get("area")
                and after.get("type") == "fall" and after.get("who") not in (None, b.get("who"), b.get("target"))):
            b["shield"] = after["who"]
    return out


def next_weapons(weapons: dict, scene: dict) -> dict:
    """Vũ khí, dạng thức tỉnh, vết thương của từng người sau khi hết cảnh (kiếm gãy thì các cảnh sau vẫn gãy)."""
    out = dict(weapons)

    def hurt(who, least, more, pose):
        out[who + WOUND] = min(3, max(least, out.get(who + WOUND, 0) + more))
        if pose:
            out[who + POSE] = pose

    beats = plan_old(scene.get("beats") or []) if out.get(OLD) == 1 else plan(scene.get("beats") or [], out, scene)
    if beats:
        row = _after(out, scene, beats)
        if row:  # cảnh chỉ có lời kể thì vẫn nhớ chỗ đứng của cảnh trước nữa
            out[ORDER] = row
    here = {x for b in beats for x in (b.get("who"), b.get("target")) if x}
    sore = relapses(beats)
    for n, b in enumerate(beats):
        who, kind, target = b.get("who"), b.get("type"), b.get("target")
        if who and kind in ("enter", "heal"):  # truyện cho sống lại
            out.pop(who + DEAD, None)
        if who and kind in RISE:
            out.pop(who + POSE, None)
            out.pop(who + HONOR, None)
        if kind == "fight":
            out[FIGHTS] = out.get(FIGHTS, 0) + 1
            if b.get("mood"):
                out[craft.LOG] = [*out.get(craft.LOG, []), _skill(b, out)][-12:]
        if who and target and kind in ("fight", "shoot", "special", "finish") and target != who:
            out.pop(target + POSE, None)
            out.pop(target + HONOR, None)
            if kind == "fight":
                if not (b.get("stated") and b["mood"] in situation.GENTLE):  # dừng tay đúng lúc thì không ai bị thương
                    hurt(target, 1, 0, None)
            elif kind == "finish" and b.get("death") == "clone":  # mất một phân thân, nguyên thần không hề hấn gì
                here.discard(target)
            elif kind == "finish":
                hurt(target, 3, 0, "down")
                if b.get("death"):
                    out[target + DEAD] = b["death"]
            elif kind == "shoot" and b.get("result") == "hit" or kind == "special" and b.get("result") != "block":
                foe, group = lambda x: x + FOE in out, [b.get("shield") if kind == "special" and b.get("shield") else target]
                if b.get("area") and foe(who) != foe(target):
                    group += [x for x in here if x not in (who, target) and foe(x) == foe(target)]
                for x in group:
                    hurt(x, 2, 1, "kneel")
        if who and kind == "pet":  # thú cưng ra tay: chủ có gục cũng không cần đứng dậy, trừ khi nó đang đỡ đòn cho chủ
            if b.get("result") == "hit" and target:
                out.pop(target + POSE, None)
                out.pop(target + HONOR, None)
                hurt(target, 2, 1, "kneel")
            elif b.get("result") == "block":
                for x, m in ((x, m) for x in (who, target) for m in (POSE, HONOR)):
                    out.pop(f"{x}{m}", None)
            elif not b.get("result"):
                for m in (WOUND, POSE, SORE):
                    out.pop((target or who) + m, None)
        if who and kind == "fall":
            out[who + POSE] = "kneel" if out.get(who + WOUND, 0) > 1 else "down"
        elif who and kind == "kneel":
            out[who + POSE] = "kneel"
            if b.get("honor"):
                out[who + HONOR] = b["honor"]
        elif who and kind == "say" and out.get(who + POSE) == "down":
            out[who + POSE] = "kneel"
        elif kind == "give" and who and target and out.get(who + POSE):  # người đưa không đứng nổi thì người nhận quỳ xuống bên cạnh
            out[who + POSE] = out[target + POSE] = "kneel"
        elif kind == "act" and who:
            if b.get("doing") == "lift" and target:
                out.pop(target + POSE, None)
            if b.get("doing") != "tend" or not out.get(target + POSE, None):  # chỉ quỳ lại khi băng cho người đang quỳ
                out.pop(who + POSE, None)
            elif target:
                out[who + POSE] = "kneel"
            if b.get("doing") == "tend" and target and out.get(OLD) not in (1, 2):  # được chữa thì lành, chỉ người nguy kịch mới còn dấu vết
                if out.pop(target + WOUND, 0) > 2:
                    out[target + WOUND] = 1
        elif who and kind == "hurt":
            hurt(who, 2, 0, "kneel")
            if n in sore:
                out[who + SORE] = 1
        elif who and kind == "heal":
            for m in (WOUND, POSE, SORE):
                out.pop(who + m, None)
        if b.get("type") == "break_weapon" and arms.base(out.get(who)) in arms.BREAKABLE:
            out[who] = "broken"
        elif b.get("type") == "get_weapon" and who:
            out[who] = b.get("weapon") or "none"
        elif b.get("type") == "awaken" and who:
            out[who + AWAKE] = b.get("form") or "awake"
        elif b.get("type") == "calm_down" and who:
            out.pop(who + AWAKE, None)
    return out


class Director:
    ward = None  # (chủ, chiêu) khi thú cưng đang che chắn cho chủ

    def __init__(self, scene: dict, characters: list[dict], weapons: dict, voices: dict, art: dict, files_dir: Path, subtitles=True, cache_dir=None, genre=None, sub_size=100, sub_pos=0):
        self.files, self.cache, self.genre_id = files_dir, cache_dir, genre
        self.scene, self.weapons = scene, dict(weapons)
        if "ember" in scene:  # cảnh hồi tưởng lồng bên trong thì theo cảnh ngoài
            props.ember[0] = scene["ember"]
        place = place_key(scene.get("background") or "sunset", scene.get("hour"))
        key = "image" if "image" in art else place
        self.S = S = Canh(scene.get("id", "canh"), key, art)
        S.vd, S.env = {k: v[0] for k, v in voices.items()}, {k: v[1] for k, v in voices.items()}
        S.phude, S.sub_size, S.sub_pos = bool(subtitles), sub_size, sub_pos
        S.subs = subtitles if isinstance(subtitles, dict) else {}  # phụ đề tiếng khác, theo mã của bước
        S.genre = self.genre = genres.style(genre)
        self.foes = {k[:-1] for k in weapons if k.endswith(FOE)}
        self.late: dict[str, float] = {}  # ai vừa ngã vì trúng đòn, từ lúc nào có thể gượng dậy
        self.rng = random.Random(scene.get("id", "") + str(len(scene.get("beats") or [])))
        dark = is_dark(key) or key == "image" and scene.get("hour") == "night" or bool(scene.get("rain"))
        self.shaken = set()  # ai vừa run sợ
        self.cast = {c["id"]: c for c in characters}
        self.looks = {c["id"]: actor_look(c, files_dir, dark) for c in characters}
        self.on: dict[str, NV] = {}
        self.state: dict[str, str] = {}
        self.t = 14.0
        self.last_speaker, self.shot_no = None, 0
        self.last_look = None
        self.held = (None, frozenset(), 0., False)  # khung đang giữ: (cú máy, những ai trong khung, từ lúc nào, đang lùi ra)
        self.beats, self.shots, self.now = [], {}, 0  # cách quay từng câu thoại, đang ở bước thứ mấy
        self.trace = None  # dấu vết trên đất của cảnh này: (loại, chính giữa ở đâu)
        self.gate = 0  # vật chắn lối nằm bên nào: -1 trái, 1 phải, 0 không rõ
        self.closing = None  # {seconds, text}: vẽ thêm đoạn khép tập
        self.offer = None  # (người đưa, người nhận, món đồ) khi câu nói kế tiếp chính là lúc đưa
        S.hill = terrain.make(key, f"{place}{weapons.get(VIEW, 0)}") if key != "image" and "deep" not in art else None  # cùng nơi, cùng góc nhìn thì cùng địa thế
        S.rain = 1 if scene.get("rain") or key == "harbor" else 0
        self.honor = {k[:-1]: v for k, v in weapons.items() if k.endswith(HONOR)}  # ai đang quỳ trước ai thì cứ hướng mặt về người đó
        self.dead: set[str] = {k[:-1] for k in weapons if k.endswith(DEAD)}  # người đã chết thì không bao giờ gượng dậy
        self.enlisted = 0  # đã có bao nhiêu vai quần chúng chạy vào cảnh này
        self.asleep: set[str] = set()  # ai đang ngủ lúc mở cảnh
        self.fights = int(weapons.get(FIGHTS) or 0)  # trận thứ mấy của phim
        self.log = list(weapons.get(craft.LOG) or [])  # những kỹ năng dàn dựng đã dùng trong phim
        self.lofty = False  # nơi này có được bay lên đánh không
        self.fresh: set[str] = set()  # ai vừa bị thương ngay trong cảnh này mà chưa ho ra máu
        self.dips: dict[str, list] = {}  # ai đang ngâm tay xuống nước
        self.marks: dict[str, float] = {}  # bước -> mốc đẹp nhất để làm khung truyện tranh
        self.limit = (-560, 690) if key == "harbor" else (-2000, 2000)
        self.home, self.room = 0., None  # chính giữa chỗ đứng; tranh trong nhà đã dựng thành không gian thì có thêm căn phòng
        if getattr(art.get("deep"), "kind", "") == "room":
            self.room = art["deep"]
            lo, hi = self.room.walk
            pad = min(95, (hi - lo) * .12)
            self.limit, self.home = (lo + pad, hi - pad), (lo + hi) / 2

    # ── Tiện ích ────────────────────────────────────────────────────────────
    def build(self) -> Canh:
        S = self.S
        beats = plan(self.scene.get("beats") or [], self.weapons, self.scene)
        self._sides(beats)
        for k in relapses(beats):
            beats[k]["sore"] = True
        stay = line_up(present(beats, self.cast, self.weapons, self.scene.get("cast") or [], self.scene.get("row") or ()), beats, self.weapons, self.foes, self.cast, self.scene.get("row") or ())
        slots = {1: [-60], 2: [-260, 260], 3: [-400, 20, 400], 4: [-540, -180, 180, 540], 5: [-640, -320, 0, 320, 640]}.get(len(stay), [])
        if TALL:  # khổ dọc hẹp: đứng gần nhau thì máy mới lại gần được, người khỏi bé tí giữa khung trống
            slots = [x * (.58 if len(stay) <= 2 else .62) for x in slots]
        split = next((k for k in range(1, len(stay)) if self._rivals(stay[k - 1], stay[k])), 0)
        if split and len(stay) > 2:  # có địch: người cùng phe đứng thành cụm, chừa khoảng trống lớn ở giữa hai phe
            pitch, gap = (150, 400) if TALL else (190, 560)
            slots = [k * pitch + (gap - pitch if k >= split else 0) for k in range(len(stay))]
            slots = [x - slots[-1] / 2 for x in slots]
        shift = 120 if self.limit[0] == -560 and len(stay) <= 2 else 0
        if self.room and slots:  # cả hàng nằm gọn trên sàn trống và lọt một khung hình, chật thì đứng sát lại chứ không đứng lên bàn ghế
            wide = min(self.limit[1] - self.limit[0], W / self.room.near - 150)
            pack = min(1., wide / max(1, slots[-1] - slots[0]))
            slots, shift = [x * pack for x in slots], self.home
        for who, x in zip(stay, slots):
            foe = [X for w, X in zip(stay, slots) if self._rivals(w, who)]  # quay mặt về phía đối phương
            face = (1 if sum(foe) / len(foe) > x else -1) if foe else 1 if x < 0 else -1
            self._spawn(who, max(self.limit[0], min(self.limit[1], x + shift)), face, 0)
        self.gate = gate(beats, self.scene)
        if self.gate and len(stay) == 1:  # đứng trước cánh cửa thì nhìn về phía cửa
            self.on[stay[0]].face = [(0, self.gate)]
        for who in stay:
            self._regard(who, 0)
        for group in (stay[:split][::-1], stay[split:]) if split else (stay,):  # cùng phe từ ba người trở lên hoặc đang đối địch thì đứng so le trước sau, không dàn hàng ngang
            for k, who in enumerate(group):
                if len(stay) > 2 and k % 2:
                    self.on[who].lane = [(-99, 1)]
        self.beats, self.shots = beats, camera.plan(beats, self.foes)
        self._cam_wide(0, cut=True)
        if self.scene.get("caption"):
            told = S.noi(10, "caption", "NARR", "") if "caption" in S.vd else 0  # người kể đọc dòng chữ, chữ đứng đó tới khi đọc xong
            S.txt.append((10, max(100, told + 14), self.scene["caption"].upper(), 470 if TALL else 250, 64, (255, 244, 222)))
            self.t = max(40, told + 6)
        if self.scene.get("prop") == "burning_temple":
            S.pre.append(burning_temple)
            S.sfx.append((0, "fire", .8, -.3))
        for k, name in enumerate(noises.beds(self.scene)):
            S.sfx.append((0, "bed_" + name, noises.BEDS[name][2] * (1 if k == 0 else .7), 0))
        if S.rain:
            S.sfx.append((0, "rain", .55, 0))
        if self.genre.drone:
            S.sfx.append((0, "drone", 1., 0))
        if props.campfire(self.scene):
            xs = sorted(a.x(0) for a in S.nv) or [0]
            gaps = [(b - a, (a + b) / 2) for a, b in zip(xs, xs[1:])]
            S.pre.append(props.fire(max(gaps)[1] if gaps else xs[0] + 190 * S.nv[0].f(0) if S.nv else 0))
        for kind in props.traces(self.scene):
            xs = [a.x(0) for a in S.nv] or [0]
            mid = sum(xs) / len(xs)
            if kind == "tree":
                first = next((self.on[b["who"]] for b in beats if b.get("doing") == "search" and b.get("who") in self.on), None)
                mid = first.x(0) + first.f(0) * 108 * first.k if first else mid
                S.pre.append(props.tree(mid, is_dark(str(S.nen))))
                self.trace = (kind, mid)
                continue
            S.pre.append(props.feet(min(xs) - 700, max(xs) - 60) if kind == "feet" else props.scar(mid - 230, mid + 230))
            self.trace = (kind, None if kind == "feet" else mid)
        busy = {}  # tay còn rảnh tới lúc nào: đưa đồ, đánh, ngã, rời đi thì thôi cầm
        for self.now, b in enumerate(beats):
            if b.get("type") not in ("say", "narrate", "wait"):
                for who in (b.get("who"), b.get("target")):
                    if who and not (b.get("type") == "act" and b.get("doing") == "look"):
                        busy.setdefault(who, self.t)
            handler = getattr(self, "do_" + str(b.get("type")), None)
            if b.get("joined"):  # đã đi chung với người ở bước trước
                self.marks[b["id"]] = self.marks.get(b["joined"], self.t)
                continue
            if handler:
                start, hits, cams = self.t, len(S.HIT), len(S.cams)
                for who, ready in list(self.late.items()):  # tới lượt chuyện khác thì người trúng đòn tự gượng dậy
                    if who not in (b.get("who"), b.get("target")):
                        self._struggle(who, max(self.t, ready))
                if b.get("type") not in RISE or b.get("type") in ("enter", "leave", "get_up", "calm_down"):
                    self._sheathe(self.t)
                for who in [w for w in (b.get("who"), b.get("target")) if w in self.asleep and b.get("type") != "narrate"]:  # có việc thì tỉnh dậy đã
                    self.asleep.discard(who)
                    self.on[who].eye.append((self.t, "normal"))
                    if b.get("type") != "get_up":
                        self.do_get_up({"who": who})
                self._bring(b)
                self._spread(self.t)
                if b.get("target") and b.get("type") != "say":  # sắp chạm tới nhau thì bước về cùng một hàng
                    for a in [self.on[w] for w in (b.get("who"), b["target"], b.get("shield")) if w in self.on]:
                        if a.lane[-1][1]:
                            a.lane.append((self.t, 0))
                handler(b)
                if b.get("type") in ("fight", "special", "shoot", "finish", "mob"):  # vừa đánh nhau thì ai cũng thủ thế
                    for who in (b.get("who"), b.get("target")):
                        self._hold(who, start, "guard")
                self._mark(b, start, hits, cams)
                if b.get("type") in ("fight", "special", "shoot", "finish", "awaken", "pet", "mob") or b.get("type") == "wait" and b.get("sound") == "thunder":
                    S.gusts.append((start, self.t - 20))
        for who, item in (self.scene.get("held") or {}).items():
            if who in self.on and self.on[who].xk[0][0] <= 0 and busy.get(who, 1e9) > 6:
                S.post.append(props.in_hand(self.on[who], item, busy.get(who, 1e9)))
        S.end = max(self.t + 14, 50)
        far = noises.distant(self.scene)
        if S.end > 420:
            for k, name in enumerate(far):
                S.sfx.append((S.end * (.3 + .45 * k), name, .3, -.6 if k % 2 else .6))
        story = S.end
        if self.closing:  # đoạn khép tập diễn tiếp ngay sau cảnh cuối, xem closing.py
            S.end += self.closing["seconds"] * 30
        S.bar = S.bar or [(0, 1)]
        weather.setup(S, self.scene)
        S.cams.sort(key=lambda c: c[0])
        S.xong()
        if self.closing:
            closing.setup(S, S.real(story), self.closing["text"])
        for a in S.nv:
            a.windy = S.wind > 0
            if a.look.get("scarf"):
                a.P = scarf(a, S.CLK, S.wind)
            if a.look.get("cape"):
                a.cape = cape(a, S.CLK, S.wind)
            gear.setup(a, S.CLK, S.wind)
            pets.setup(a, S.CLK)
        return S

    def _mark(self, b, start, hits, cams):
        kind, end = b.get("type"), self.t
        if end <= start or not b.get("id"):
            return
        q = start + (end - start) * {"say": .5, "narrate": .5, "enter": .8, "leave": .35, "fall": .75, "get_up": .85, "kneel": .85}.get(kind, .6)
        if kind in ("fight", "finish", "mob") and len(self.S.HIT) > hits:
            q = self.S.HIT[-1][0] + (.3 if kind == "fight" else 11)
        elif kind == "special":
            q = end - 46 - 22
        elif kind == "shoot" and self.S.shots:
            q = self.S.shots[-1][0] + .6
        elif kind == "break_weapon":
            q = start + 19
        elif kind in ("awaken", "train", "pet"):
            q = self.peak
        if self.S.acts and self.S.acts[-1]["t0"] >= start:
            q = self.S.acts[-1]["peak"] + 1
        self.marks[b["id"]] = q

    def _spawn(self, who, x, face, t):
        a = NV(who, x, face, self.looks[who], self._weapon_key(self.weapons.get(who)))
        a.awake = [(0, form_of(a.look, self.weapons[who + AWAKE]) if who + AWAKE in self.weapons else None)]
        if t > 0:
            a.vis = [(0, 0), (t, 1)]
        a.hold = [(0, self._own_hold(who))]
        self.S.add(a)
        self.on[who] = a
        self.state[who] = ("down" if who in self.dead else self.weapons.get(who + POSE, "stand")) if t <= 0 else "stand"
        if self.state[who] == "sleep":
            self.state[who] = "down"
            self.asleep.add(who)
        a.wound = [(0, self.weapons.get(who + WOUND, 0))]
        if self.weapons.get(who + SORE):  # tay vẫn còn rỉ máu từ cảnh trước
            a.sore = -1e9
            self.S.post.append(vfx.bleed(a, -300, wounds.color(a.look), self.genre.blood))
        if t <= 0 and self.weapons.get(who + ICE) and self.state[who] != "down":
            self._freeze(a, 0)
            return a
        a.upright = who in self.honor
        if self.state[who] == "kneel":
            a.act(0, ("seated" if who in (self.scene.get("seated") or []) and a.wound[-1][1] < 2 else "kneel", 0), bl=1)
        elif self.state[who] == "down" and who in self.dead:
            a.act(0, ("front", 0), bl=1)
            a.prone, a.eye = True, [(0, "closed")]
            if self.genre.blood:
                deadly.lie(a, self.weapons[who + DEAD])
        elif self.state[who] == "down":
            a.act(0, ("back", 0), bl=1)
            a.eye = [(0, "closed")]
        self._idle(who, 0 if t <= 0 else t, 1)
        return a

    def _freeze(self, a, t, up=.62):
        """Băng khoá chặt đôi chân: chỉ còn nói được, không nhúc nhích được. up: băng leo cao tới đâu so với chiều cao người."""
        self.state[a.id] = "ice"
        a.play(t, "111_19", 120, 121, .02, "pp", 1 if t <= 0 else 8)
        a.ice = [t, 1e9]
        a.hold.append((t, "guard"))
        self.S.post.append(vfx.frozen(a, a.ice, up if t <= 0 else .34, t <= 0))
        self.S.sfx.append((t + 4, "cast:ice", .5, 0))

    def _thaw(self, a, t):
        a.ice[1] = t
        self.state[a.id] = "stand"
        self.S.sfx.append((t, "strike:ice", .6, 0))
        self._idle(a.id, t + 4, 10)

    def _past(self, a, v, t):
        """Đồng đội đang quỳ, nằm hay bị đóng băng ở giữa hai người: lướt lên chắn trước mặt họ rồi mới đánh, không ai bị đẩy ra sau."""
        if not self._rivals(a.id, v.id):
            return t
        end = t
        for c, o in ((a, v), (v, a)):
            d = 1 if o.x(t) >= c.x(t) else -1
            weak = [x for x in self.on.values() if x not in (a, v) and self.state[x.id] != "stand" and not self._rivals(x.id, c.id) and -40 < (x.x(t) - c.x(t)) * d < (o.x(t) - c.x(t)) * d + 60]
            if not weak:
                continue
            front = max(weak, key=lambda x: x.x(t) * d).x(t) + d * 200
            if end == t:
                self._cam_wide(t, True)
            if (o.x(t) - front) * d < 330:
                o.move(t + 2, t + 20, max(self.limit[0], min(self.limit[1], front + d * 420)), "out")
            c.eye.append((t, "angry"))
            end = max(end, self._flit(c, t, front))
            self._idle(c.id, end, 6)
            c.face.append((end, d))
        return end + 3 if end > t else t

    def _held(self, v, t, x):
        """Bị đánh lùi mà sau lưng có đồng đội đang quỳ, nằm hay bị đóng băng: trụ lại ngay trước mặt họ, không trượt xuyên qua."""
        d = 1 if x > v.x(t) else -1
        weak = [(o.x(t) - v.x(t)) * d for o in self.on.values() if o is not v and self.state[o.id] != "stand" and not self._rivals(o.id, v.id)]
        room = min((far for far in weak if far > 0), default=1e9)
        return v.x(t) + d * min(abs(x - v.x(t)), max(12, room - 120))

    def _spread(self, t):
        """Trước mỗi bước: hai phe đứng cách nhau một quãng, đồng đội không chồng lên nhau. Người quỳ, nằm thì đứng yên, người đang đứng mới lùi."""
        if len(self.on) < 2:
            return
        for _ in range(3):
            row, moved = sorted(self.on.values(), key=lambda o: o.x(t)), False
            for a, b in zip(row, row[1:]):
                gap, foe = b.x(t + 14) - a.x(t + 14), self._rivals(a.id, b.id)
                need = (300 if foe else 104) * (a.k + b.k) / 2
                if gap >= need - 6:
                    continue
                free = [x for x in (a, b) if self.state[x.id] == "stand" and x.xk[-1][0] <= t + 2]
                if foe:  # kẻ địch lùi trước; không lùi được thì mới tới phe ta
                    free.sort(key=lambda x: x.id not in self.foes)
                for x in free:
                    d = 1 if x is b else -1
                    goal = x.x(t) + d * (need - gap)
                    if not self.limit[0] < goal < self.limit[1]:
                        continue
                    if any(self._rivals(o.id, x.id) and 0 < (o.x(t) - x.x(t)) * d < need - gap + 200 for o in self.on.values()):
                        continue
                    x.move(t, t + 13, goal, "out")
                    self.S.sfx.append((t + 6, "step", .35, 0))
                    moved = True
                    break
            if not moved:
                return
            t += 14

    @staticmethod
    def _weapon_key(w):
        return None if w in (None, "", "none") else w

    def _idle(self, who, t, bl=9):
        a = self.on[who]
        if self.state[who] != "stand":
            return
        if self.weapons.get(who) in BLADES and self._armed(who):
            a.play(t, "02_09", 238, 250, .25, "pp", bl)
        else:
            a.play(t, "111_19", 120, 150, .3, "pp", bl)

    def _armed(self, who):
        """Vũ khí đang sẵn trên tay? Kiếm còn trong vỏ thì chưa."""
        a = self.on[who]
        return self.weapons.get(who) not in arms.KEPT or bool(a.drawn) and a.drawn[-1][1] >= 1e9

    def _ready(self, a, t, end):
        """Vào trận từ t tới end: kiếm còn trong vỏ thì tuốt ra."""
        a.hot.append((t, end))
        self._take(a, t)

    def _take(self, a, t):
        """Lấy vũ khí ra tay, nếu nó còn cất trên người."""
        if self._armed(a.id):
            return
        if a.drawn and a.drawn[-1][1] > t - 6:  # vừa định tra vào vỏ thì thôi
            a.drawn[-1][1] = 1e9
            return
        a.drawn.append([t + 8, 1e9, False])
        self.S.sfx.append((t + 7, "unsheathe", .9, 0) if self.weapons.get(a.id) in arms.SHEATH else (t + 5, "cloth", .7, 0))

    def _sheathe(self, t):
        """Hết đánh nhau: không còn địch nào đứng đó thì tra kiếm vào vỏ."""
        for who, a in self.on.items():
            if self.state[who] != "stand" and not (self.state[who] == "kneel" and self.weapons.get(who) in arms.STOW):
                continue
            if any(self.state[o] == "stand" and self._rivals(who, o) for o in self.on):
                continue
            self._put(a, t)

    def _put(self, a, t):
        """Cất vũ khí: kiếm tra vào vỏ, món khác khoác lên lưng, giắt hông hay giấu vào người."""
        kd = self.weapons.get(a.id)
        if kd not in arms.KEPT or not self._armed(a.id):
            return
        a.drawn[-1][1] = t + 16
        self.S.sfx.append((t + 14, "sheathe", .8, 0) if kd in arms.SHEATH else (t + 10, "cloth", .6, 0))
        self._idle(a.id, t, 10)

    def _bring(self, b):
        """Sắp ra đòn: món đang khoác lưng, giắt hông, giấu trong người thì lấy ra trước đã (kiếm có vỏ thì từng đòn tự lo lúc tuốt)."""
        kind, w = b.get("type"), self.weapons.get
        who = {"fight": (b.get("who"), b.get("target")), "shoot": (b.get("who"),), "finish": (b.get("who"),), "mob": (b.get("who"),), "train": (b.get("who"),),
               "special": (b.get("who"),) if w(b.get("who")) in arms.MAGIC else ()}.get(kind, ())
        late = [self.on[x] for x in who if x in self.on and w(x) in arms.STOW and not self._armed(x)]
        for a in late:
            self._take(a, self.t)
        if late:
            self.t += 14

    def _own_hold(self, who):
        """Thế cầm riêng của từng người, giữ nguyên qua mọi cảnh."""
        w = self.weapons.get(who)
        arm = arms.ARMS.get(w)
        if arm is None or arm.use in ("palm", "bow", "throw"):
            return {"palm": "palm", "bow": "bow"}.get(arm.use if arm else "", "guard")
        if w in ("magic_staff", "moon_staff"):
            return "plant"
        if w in ("umbrella", "whip", "iron_fan", "nunchaku", "wand"):
            return "cover" if w == "umbrella" else "guard"
        styles = ("plant", "shoulder", "back") if arm.use == "pole" else ("shoulder", "back", "guard")
        return "back" if self.looks[who].get("beard") else styles[crc32(who.encode()) % 3]

    def _hold(self, who, t, style):
        a = self.on.get(who)
        if a and a.hold[-1][1] != style and (style not in ("guard", "point") or self.weapons.get(who) in BLADES):
            a.hold = [h for h in a.hold if h[0] < t] + [(t, style)]

    def _regard(self, who, t):
        """Đang quỳ trước ai thì hướng mặt về người đó."""
        a, b = self.on.get(who), self.on.get(self.honor.get(who))
        if a and b and self.state[who] == "kneel":
            f = 1 if b.x(t) >= a.x(t) else -1
            if a.f(t) != f:
                a.face = [k for k in a.face if k[0] < t] + [(t, f)]

    def _face(self, a, b, t):
        if a.id in self.dips or self.state[a.id] == "kneel" and self.honor.get(a.id) in self.on:
            return
        f = 1 if b.x(t) >= a.x(t) else -1
        if a.f(t) != f and self.state[a.id] != "down":  # đang quỳ vẫn xoay lại nhìn người nói chuyện với mình
            a.face.append((t, f))
            a.face.sort(key=lambda k: k[0])

    def _other(self, who, prefer=None):
        if prefer in self.on and prefer != who:
            return prefer
        me = self.on.get(who)
        rest = [k for k in self.on if k != who]
        if not rest or me is None:
            return rest[0] if rest else None
        return min(rest, key=lambda k: abs(self.on[k].x(self.t) - me.x(self.t)))

    def _need(self, who):
        """Người được nhắc tới mà chưa có mặt thì cho bước vào luôn."""
        self.late.pop(who, None)
        if who in self.on:
            if who not in self.dead and self.state[who] != "stand":
                self.do_get_up({"who": who})
            return self.on[who]
        if who not in self.cast:
            return None
        self.do_enter({"who": who, "side": "right" if len(self.on) % 2 else "left"})
        return self.on[who]

    def _pair(self, b):
        a = self._need(b.get("who"))
        other = b.get("target") if b.get("target") in self.cast and b.get("target") != b.get("who") else self._other(b.get("who"))
        v = self._need(other) if other else None
        return (a, v) if a is not None and v is not None and a is not v else (None, None)

    def _sides(self, beats):
        """Ai theo phe nào. Phim chưa ghi vai phản diện thì suy ra từ chuyện ai đánh ai."""
        if self.foes & set(self.cast):
            return
        self.foes = infer_foes(beats, self.cast, self.weapons.get(ORDER) or [])

    def _rivals(self, x, y):
        return (x in self.foes) != (y in self.foes)

    def _hurt(self, who, level, t, way=1, much=14, more=0):
        """Ghi vết thương và cho máu bắn ra theo hướng đòn đánh."""
        a = self.on[who]
        now = min(3, max(level, a.wound[-1][1] + more))
        a.wound.append((t, now))
        if now > 1:
            self.fresh.add(who)
        much = round(much * .4)  # máu chỉ bắn một thoáng lúc trúng đòn
        if self.genre.blood and much:
            x, y = a.at(t)[CHEST]
            self.S.blood.append((t, x, y + 20 * a.k, way, much, wounds.color(a.look)))

    def _cough(self, a, t):
        """Ho ra máu."""
        self.S.sfx.append((t, "cough", .9 if self.genre.blood else .4, 0))
        a.hits += [(t, -16, 12), (t + 8, -12, 12)]
        a.eye += [(t - 2, "closed"), (t + 20, "normal")]
        if self.genre.blood:
            x, y = a.at(t)[HEAD]
            self.S.blood += [(t + k, x + a.f(t) * 20 * a.k, y - 16 * a.k, a.f(t) * .7, n, wounds.color(a.look)) for k, n in ((1, 4),)]

    def _struggle(self, who, t):
        """Trúng đòn mà chưa chết thì chống tay gượng lên một gối, ôm vết thương. Trả về lúc xong."""
        self.late.pop(who, None)
        a = self.on.get(who)
        if a is None or self.state[who] != "down" or who in self.dead:
            return t
        end = a.act(t, *self._up_from(a, "kneel"), bl=9)
        a.eye.append((t, "normal"))
        self.S.sfx.append((t + 6, "cloth", .5, 0))
        self.state[who] = "kneel"
        if who in self.fresh:  # chỉ ho ra máu đúng một lần sau khi trúng đòn; mệt mà gục thì không
            self.fresh.discard(who)
            self._cough(a, end + 4)
        return end + 1

    def _up_from(self, a, to):
        """Chuỗi dáng từ đang nằm tới quỳ một gối (kneel) hoặc đứng thẳng (stand); bị thương thì chậm và gượng hơn."""
        slow = 1.3 if a.wound[-1][1] > 1 else 1.
        keys = [("front", 0), ("elbow", 15), ("crouch", 14), ("kneel", 9)] if a.prone else [("back", 0), ("sit", 15), ("crouch", 14), ("kneel", 9)]
        if self.state[a.id] == "kneel":
            keys = [("kneel", 0)]
        if to == "stand":
            keys += [("push", 13), ("rise", 11), ("stand", 8)]
        return [(k, n * slow) for k, n in keys]

    def _bow(self, a, t):
        """Hạ người xuống một gối từ bất cứ dáng nào, không bao giờ bật dậy rồi mới quỳ. Trả về lúc xong."""
        self.late.pop(a.id, None)
        if self.state[a.id] == "down":
            return self._struggle(a.id, t)
        if self.state[a.id] == "stand":
            t = a.act(t, ("stand", 0), ("sag", 9), ("kneel", 10), bl=8)
            self.S.sfx += [(t - 10, "cloth", .5, 0), (t, "fall", .4, 0)]
            self.S.dust.append((t, a.x(t), 6, 60, 18, 0))
            self.state[a.id] = "kneel"
        return t

    def _on(self, who):
        """Người này có mặt (chưa thì bước vào), giữ nguyên dáng đang có."""
        return self.on.get(who) or self._need(who)

    def _clear(self, t, a, v, spread=False, at=None):
        """Dọn chỗ cho hai người đối đầu: đồng đội của ai thì lùi về sau lưng người đó, không ai đứng giữa đường chiêu bay.
        spread: chiêu đánh cả nhóm nên đồng đội của người bị đánh đứng sát lại để cùng trúng."""
        d = 1 if v.x(t) >= a.x(t) else -1
        X = v.x(t + 16) if at is None else at
        near, step, count = (150, 130) if spread else (330, 150), 0, {0: 0, 1: 0}
        first, step = near
        hit = []
        for o in sorted(self.on.values(), key=lambda o: abs(o.x(t) - X)):
            if o is a or o is v or self.state[o.id] != "stand":
                continue
            mine = not self._rivals(o.id, a.id) if self._rivals(a.id, v.id) else False
            base, way = (a.x(t + 16), -d) if mine else (X, d)
            want = base + way * ((240 if mine else first) + step * count[mine])
            gap = (o.x(t) - base) * way
            count[mine] += 1
            if not mine and spread:
                hit.append(o)
            if (gap >= (200 if mine else 300) and not (spread and not mine)) or (spread and not mine and 90 < gap < first + step * count[mine]):
                continue
            want = max(self.limit[0], min(self.limit[1], want))
            if self.genre_id in COURTLY:
                self._soar(o, t, t + 14, 0)
            else:
                o.play(t, *RUN_CYCLE, 1.35, "loop", 5)
            self._idle(o.id, t + 22, 8)
            o.move(t, t + 22, want, "s")
            o.face = [k for k in o.face if k[0] < t] + [(t, 1 if want > o.x(t) else -1), (t + 22, -way)]
        return hit

    def _cam(self, t, how, fn):
        if self.S.cams and t <= self.S.cams[-1][0]:
            t = self.S.cams[-1][0] + .01
        self.S.cams.append((t, how, fn))

    def _cam_wide(self, t, cut=True, zoom=0.0):
        people = list(self.on.values())

        far = .8 if self.scene.get("prop") == "burning_temple" else 1  # lùi ra cho thấy ngôi chùa

        def view(q, people=tuple(people), t0=t):
            seen = [p for p in people if p.vis[-1][1] or q < p.vis[-1][0]]
            xs = [p.x(q) for p in [p for p in seen if not p.passes(q)] or seen] or [self.home]
            lo, hi = min(xs), max(xs)
            return (lo + hi) / 2 - (170 if far < 1 else 0), 172, float(np.clip(960 / (hi - lo + 230), .55, 2.) if TALL else np.clip(1500 / (hi - lo + 640), .72, 1.35)) * far + zoom + .0006 * min(q - t0, 300)

        self._cam(t, "cat" if cut else .05, view)

    def _cam_fight(self, t, a, b, cut=True):
        self._cam(t, "cat" if cut else .17, lambda q: ((a.x(q) + b.x(q)) / 2, 160, np.clip(900 / (abs(a.x(q) - b.x(q)) + 190), .6, 2.) if TALL else np.clip(1180 / (abs(a.x(q) - b.x(q)) + 430), .8, 1.6)))

    def _cam_close(self, t, a, zoom=1.95, dy=0):
        low = self.state.get(a.id) != "stand"
        y = (95 if low else 205 * a.k + (30 if a.k < 1 else 0)) + dy
        self._cam(t, "cat", lambda q: (a.x(q) + a.f(q) * 58, y, zoom + self.genre.push * min(q - t, 400)))

    def _steps(self, t0, t1, every, pan=0.0):
        t = t0 + 6
        while t < t1:
            self.S.sfx.append((t, "step", .5, pan))
            t += every

    def _travel(self, a, t, x, run=False):
        x = max(self.limit[0], min(self.limit[1], x)) if a.vis[-1][1] else x
        gap = abs(x - a.x(t))
        n = max(8, gap / ((RUN if run else WALK) * a.k ** .5))
        a.face.append((t, 1 if x >= a.x(t) else -1))
        a.play(t, *((*RUN_CYCLE, 1.35, "loop", 6) if run else (*WALK_CYCLE, 1.3, "loop", 6)))
        a.move(t, t + n, x, "w")
        self._steps(t, t + n, 110 * a.k ** .5 / (RUN if run else WALK), float(np.clip(x / 1500, -.4, .4)))
        return t + n

    def _flit(self, a, t, x):
        """Vào trận thì không chạy bộ: gần thì vô ảnh bộ lướt tới để lại bóng, xa hay có người chắn giữa thì khinh công bay qua. Phim không phải kiếm hiệp thì vẫn chạy."""
        if self.genre_id not in COURTLY:
            return self._travel(a, t, x, True)
        x = max(self.limit[0], min(self.limit[1], x))
        gap = abs(x - a.x(t))
        if gap < 24:
            return t
        lo, hi = sorted((a.x(t), x))
        fly = gap > 520 or any(lo < o.x(t) < hi for o in self.on.values() if o is not a)
        n = float(np.clip(gap / 34, 14, 24)) if fly else float(np.clip(gap / 42, 7, 12))
        a.face.append((t, 1 if x >= a.x(t) else -1))
        self._soar(a, t, t + n, 210 if fly else 0)
        a.move(t, t + n, x, "s")
        return t + n

    def _soar(self, c, t, end, high):
        """Lướt đi để lại bóng; high > 0 thì vút qua trên không."""
        S, mid = self.S, (t + end) / 2
        c.play(t, "49_04", 10, 30, .55, "pp", 3)
        if high:
            c.fly += [(t, mid, 0, high, "out"), (mid, end, high, 0, "in")]
            c.air.append((t + 2, end - 2))
        S.gh.append((c, t, end + 2, (190, 214, 240)))
        S.dust += [(t, c.x(t), 8, 90, 26, 0)]
        S.sfx += [(t, "swoosh", .9, 0), (t + 1, "cloth", .6, 0)]

    def _aside(self, side, cx):
        """Trong nhà: giữa khung hình ở đâu thì người đi về phía side bước được ra khỏi khung trước khi chạm vách."""
        edge = self.limit[side > 0]
        return edge - side * max(300, side * (edge - cx)) if self.room else cx

    def _cross(self, a, t, side, x=None, run=False):
        """Trong nhà không ai đi xuyên vách: đi chéo về phía người xem rồi khuất ở mép khung (x trống), hay từ đó đi vào tới x."""
        i = max(k for k, c in enumerate(self.S.cams) if c[0] <= t + .1)
        cx, cy, z = self.S.cams[i][2](t)
        z, edge = max(z, self.room.near) - .02, self.limit[side > 0]
        cx = self.room.inside(z, cx, cy)[1]  # máy dừng ở mép tranh thì khung hình thật nằm ở đây
        big = float(np.clip(W / 2 / max(60, side * (edge - cx) - 95 * a.k), z, 5.))  # to chừng này thì cả người đã ra khỏi mép khung
        g = big * z / (z + big * (z - 1))
        x0, x1 = (a.x(t), edge) if x is None else (edge, x)
        n = max(24, (abs(x1 - x0) + 800 * (g - 1)) / ((RUN if run else WALK) * a.k ** .5))
        a.near.append((t, t + n, 1., g) if x is None else (t, t + n, g, 1.))
        a.passing.append((t - 1, t + n))
        a.face.append((t, side if x is None else -side))
        a.play(t, *((*RUN_CYCLE, 1.35, "loop", 6) if run else (*WALK_CYCLE, 1.3, "loop", 6)))
        if x is not None:
            a.xk = [(0, edge)]
        a.move(t, t + n, x1, "w")
        self._steps(t, t + n, 110 * a.k ** .5 / (RUN if run else WALK), side * .3)
        return t + n

    # Các cách xuất hiện và rời đi của truyện kiếm hiệp, tiên hiệp
    def _arrive(self, a, x, side, b):
        S, t, how = self.S, self.t, b.get("how")
        pan = float(np.clip(x / 1500, -.4, .4))
        if self.room and how != "blink":
            return self._cross(a, t, side, x, bool(how or b.get("run")))
        a.passing.append((t - 1, t + 30))
        if how == "sword":  # ngự kiếm lướt xuống rồi nhảy khỏi kiếm
            end = t + 46
            a.act(t, ("ride", 0), ("ride_low", end - t - 6), bl=1)
            a.act(end, ("ride_low", 0), ("sag", 9), ("rise", 9), ("stand", 8), bl=4)
            a.rides.append((t, end + 11))
            a.xk = [(0, x + side * 1250)]
            a.move(t, end, x, "out")
            a.fly += [(-9, t, 470, 470, ""), (t, end, 470, 74, "out"), (end, end + 9, 74, 0, "in")]
            S.rides.append((a, t, end + 26, end))
            S.sfx += [(t, "swoosh", 1., pan), (t + 16, "swoosh", .6, pan), (end + 8, "step", .7, pan)]
            S.dust.append((end + 9, x, 10, 90, 26, 0))
            return end + 25
        if how == "sky":  # từ trời lao xuống, quỳ gối chạm đất
            hit = t + 15
            a.xk = [(0, x)]
            a.act(t, ("kneel", 0), bl=1)
            a.fly += [(-9, t + 3, 1300, 1300, ""), (t + 3, hit, 1300, 0, "in")]
            S.sfx += [(t, "swoosh", 1., pan), (hit, "rock", .9, pan)]
            S.shk.append((hit, 26))
            S.stop.append((hit, 1))
            S.dust += [(hit, x, 26, 330, 80, 0), (hit + 2, x, 14, 160, 120, 0)]
            S.post.append(_shockwave(a, hit))
            a.act(hit + 14, ("kneel", 0), ("push", 9), ("stand", 11), bl=3)
            S.sfx.append((hit + 20, "cloth", .6, pan))
            return hit + 38
        if how == "blink":  # hoá khói sáng mà hiện ra
            show = t + 13
            a.xk, a.vis = [(0, x)], [(0, 0), (show, 1)]
            S.post.append(_vanish(a, t, show, self._smoke(a)))
            S.sfx += [(t, "charge", .35, pan), (show - 3, "swoosh", 1., pan)]
            S.flash.append((show, 4, (226, 236, 255)))
            self._idle(a.id, t, 1)
            return show + 10
        if how == "leap":  # khinh công: hai nhịp nhún qua đầu ngọn cỏ
            end = t + 40
            a.play(t, "49_04", 10, 30, .55, "pp", 1)
            a.xk = [(0, x + side * 1250)]
            a.move(t, end, x, "l")
            a.yk += [(t - 8, t + 20, 330), (t + 20, end, 210)]
            S.sfx += [(t, "cloth", .9, pan), (t + 20, "step", .7, pan), (t + 22, "swoosh", .7, pan), (end, "step", .8, pan)]
            S.dust += [(t + 20, x + side * 620, 8, 70, 24, 0), (end, x, 12, 110, 30, 0)]
            S.gh.append((a, t, end, (180, 210, 240)))
            return end + 4
        return self._travel(a, t, x, bool(b.get("run")))

    def _depart(self, a, side, b):
        S, t, how, x = self.S, self.t, b.get("how"), a.x(self.t)
        pan = float(np.clip(x / 1500, -.4, .4))
        if self.room and how != "blink":
            return self._cross(a, t, side, None, bool(how or b.get("run")))
        if how != "blink":
            a.passing.append((t + 6, 1e9))
        if how == "sword":
            a.face.append((t, side))
            a.act(t, ("stand", 0), ("sag", 5), ("ride", 7), ("ride_low", 40), bl=6)
            a.rides.append((t + 3, t + 90))
            a.fly += [(t, t + 8, 0, 74, "out"), (t + 8, t + 58, 74, 620, "in")]
            a.move(t + 8, t + 58, x + side * 1700, "in")
            S.rides.append((a, t, t + 60, 1e9))
            S.sfx += [(t, "cloth", .8, pan), (t + 10, "swoosh", 1., pan), (t + 26, "swoosh", .7, pan)]
            return t + 58
        if how == "sky":
            a.act(t, ("stand", 0), ("kneel", 10), ("push", 5), ("rise", 4), bl=6)
            a.fly.append((t + 14, t + 30, 0, 1500, "in"))
            S.sfx += [(t + 14, "rock", .7, pan), (t + 15, "swoosh", 1., pan)]
            S.shk.append((t + 14, 18))
            S.dust.append((t + 14, x, 24, 280, 70, 0))
            S.post.append(_shockwave(a, t + 14))
            return t + 30
        if how == "blink":
            S.post.append(_vanish(a, t + 2, t + 12, self._smoke(a)))
            S.sfx.append((t + 10, "swoosh", 1., pan))
            S.flash.append((t + 12, 4, (226, 236, 255)))
            return t + 12
        if how == "leap":
            a.face.append((t, side))
            a.play(t + 4, "49_04", 10, 30, .55, "pp", 4)
            a.move(t + 4, t + 46, x + side * 1700, "l")
            a.yk += [(t + 4, t + 26, 230), (t + 26, t + 56, 340)]
            S.sfx += [(t + 4, "cloth", .9, pan), (t + 5, "swoosh", .7, pan), (t + 26, "step", .7, pan)]
            S.gh.append((a, t + 4, t + 46, (180, 210, 240)))
            return t + 46
        return self._travel(a, t, x + side * 1500, bool(b.get("run")))

    def _smoke(self, a):
        """Màu làn khói: đang thức tỉnh thì theo hệ, người áo tối thì khói tím, còn lại trắng xanh."""
        form = a.awake[-1][1]
        return form["col"] if form else bgr(150, 92, 214) if sum(a.look["color"]) < 230 else bgr(206, 230, 255)

    def _strike(self, t, at, vic, clip, a, imp, b, v, joint, gap=0, lead=None, tgt=CHEST):
        """`at` ra đòn sao cho khớp `joint` chạm `vic` đúng lúc t."""
        T = t - (imp - a) / v
        at.play(T, clip, a, b, v, bl=4)
        d = at.f(t)
        reach = (fit(pose(clip, imp), at.build) if getattr(at, "build", None) else pose(clip, imp))[joint][0] * at.k
        start = t - (lead or (imp - a) / v)
        x0, x1 = at.x(start), vic.at(t)[tgt, 0] - d * (reach + gap)
        at.move(start, t, x1)
        if abs(x1 - x0) > 220:
            self.S.gh.append((at, start, t, (150, 200, 240)))

    def _bars(self, on):
        if not self.S.bar or self.S.bar[-1][1] != on:
            self.S.bar.append((self.t, on))

    # ── Lời thoại ───────────────────────────────────────────────────────────
    def do_say(self, b):
        S, who, text = self.S, b.get("who"), (b.get("text") or "").strip()
        if not text:
            return
        if self.state.get(who) == "down" and who in self.on:  # còn nói được thì phải gượng dậy đã
            t = max(self.t, self.late.get(who, 0) - 14)
            self._cam_close(self.t, self.on[who], 1.5)
            self.t = self._struggle(who, t)
        t = self.t
        a = self.on.get(who)
        if a is None:  # tiếng người không có mặt trong cảnh
            self.t = S.noi(t + 4, b["id"], who, text) + 10
            return
        self._bars(1)
        o = self._other(who, b.get("target") or b.get("to"))
        if o:
            self._face(a, self.on[o], t)
            self._face(self.on[o], a, t + 6)
            self._idle(o, t, 10)
            self._attend(a, o, t)
        self._idle(who, t, 10)
        emo = b.get("emotion") or "normal"
        if who in self.shaken:  # vừa run sợ xong thì câu này còn run
            if emo in ("scared", "sad", "surprised", "normal") and self.state[who] == "stand":
                a.act(t, ("cower", 6), ("cower", 900), bl=6)
                self._shiver(a, t, t + 150, 1.8)
            self.shaken.discard(who)
        shock = emo in ("scared", "surprised") and startled(text)
        a.eye.append((t, EYES.get(emo, "normal") if shock or emo not in ("scared", "surprised") else "normal"))
        a.mood.append((t, emo if shock else MILD.get(emo, emo)))
        if shock:  # giật mình chỉ trong chốc lát, rồi mặt dịu lại chứ không trợn mắt suốt cả câu
            a.eye.append((t + SHOCK, "normal"))
            a.mood.append((t + SHOCK, MILD[emo]))
        self.last_speaker, self.shot_no = who, self.shot_no + 1
        give, self.offer = self.offer if b.get("give") else None, None
        if give:
            self._hand(*give, t, t + 42)
        end = S.noi(t + 8, b["id"], who, text)
        greet = bool(b.get("bow") and o and not give and self.state[who] in ("stand", "kneel") and self.genre_id in COURTLY)
        if greet:
            over = self._salute(a, self.on[o], t + 4, end)
            if end - over > 70:  # câu còn dài thì chào xong mới cắt về mặt người nói
                self._shoot(self.shots.get(self.now) or camera.Shot("single"), a, self.on.get(o), over, end)
        elif not give:
            self._shoot(self.shots.get(self.now) or camera.Shot("single"), a, self.on.get(o), t, end)
        if give:
            end = max(end, t + 80)
        elif o and not greet:
            self._point(a, self.on[o], text, t + 8, end)
        if o and self._rivals(who, o) and self.state[who] == "stand" and not self._armed(who) and DRAWN.search(text.lower()):  # nhắc tới nhát kiếm sắp chém thì tay đã rút kiếm
            self._ready(a, t + 4, end)
            self._hold(who, t + 4, "guard")
        a.talk.append((t + 6, end + 4))
        if self.state[who] == "stand":
            if emo == "angry" and o and not give and self._rivals(who, o):  # giận đồng đội thì không chĩa vũ khí vào nhau
                other = self.on[o]
                if self.weapons.get(who) in BLADES and self._armed(who):  # vũ khí sẵn trên tay thì chĩa thẳng vào đối thủ
                    self._hold(who, t + 8, "point")
                    self._hold(who, max(t + 30, end - 4), "guard")
                else:
                    a.aim(t + 12, min(end, t + 60), "L", lambda q, other=other: other.at(q)[NECK])
                a.hits.append((t + 8, -9, 40))
            elif shock and not give:
                a.move(t + 4, t + 16, a.x(t) - a.f(t) * 34, "out")
        a.eye.append((end + 6, "normal"))
        a.mood.append((end + 6, "normal"))
        self.t = end + 11 + self.genre.rest
        if greet:
            self.t = max(self.t, over + 2)
        elif not give:
            self._angle(self.shots.get(self.now) or camera.Shot("single"), a, self.on.get(o), emo, t, end)

    def _shoot(self, shot, a, o, t, end):
        """Đặt máy cho một câu thoại theo lựa chọn của người quay phim."""
        push = self.genre.push * shot.push
        near = camera.face(a, t, shot.size, push, shot.rise, shot.shaky)
        pair = camera.two(a, o, t, push) if o and abs(a.x(t) - o.x(t)) < (900 if TALL else 1100) else None
        if shot.kind == "hold":
            return self._keep(a, o, t, near, pair)
        if shot.kind == "establish":  # nơi chốn trước, rồi tiến dần vào hai người đang nói
            self._cam_wide(t, False)
            wide = self.S.cams.pop()[2]
            self._cam(t, .3 if self.S.cams and self.S.cams[-1][1] == "cat" and t < 60 else "cat", camera.glide(wide, pair or near, t + 6, max(t + 50, end - 6)))
        elif shot.kind == "out":  # kết cảnh: lùi xa dần, để người xem ngấm
            self._cam_wide(t, True)
            wide = self.S.cams.pop()[2]
            self._cam(t, "cat", camera.glide(near, wide, t + (end - t) * .35, end + 12))
        else:
            jolt = self.beats[self.now].get("emotion") in ("angry", "surprised") if self.now < len(self.beats) else False
            inside = bool(self.S.cams) and self.S.cams[-1] is self.held[0] and a.id in self.held[1]
            self._cam(t, .06 if inside and not jolt else "cat", near)  # đang thấy người ấy rồi thì tiến lại gần chứ không cắt; giận dữ, bất ngờ mới cắt phắt
        both = shot.kind == "establish" and pair
        self.held = (self.S.cams[-1], frozenset((a.id, o.id) if both else (a.id,)), t, False)
        if shot.tilt:
            self.S.roll.append((t, end + 11, shot.tilt * a.f(t)))
        if shot.react and o and end - t > 75:  # người nghe đón nhận câu nói
            at = end - 20
            self._cam(at, "cat", camera.face(o, at, shot.size * 1.12, push))

    def _keep(self, a, o, t, near, pair):
        """Đối thoại bình thường: máy ở yên một khung có cả hai người. Người khác nói thì không cắt; khung chưa có người đang nói mới phải đổi."""
        S, (cam, ids, since, out) = self.S, self.held
        here = bool(S.cams) and S.cams[-1] is cam
        need = {a.id, o.id} if o else {a.id}
        if here and (need <= ids or ids == {a.id}):  # vẫn đủ người, hoặc vẫn là người vừa quay gần nói tiếp
            if len(ids) < 2 or not pair or t - since < 330:
                return
            self._cam(t, .05, pair if out else camera.loose(pair))
            self.held = (S.cams[-1], ids, t, not out)
            return
        how = .05 if here else "cat"  # đang quay chính họ thì lia sang, lùi ra chứ không cắt
        if o and not pair:  # đứng xa nhau: lấy cả cảnh thay vì cắt qua cắt lại
            self._cam_wide(t, how == "cat")
            need = set(self.on)
        else:
            self._cam(t, how, pair or near)
        self.held = (S.cams[-1], frozenset(need), t, False)

    def _still(self, a, t):
        """Người này đang đứng yên trong hình dạng thường: dùng được hình các góc quay."""
        return self.state.get(a.id) == "stand" and not a.awake[-1][1] and a.wound[-1][1] < 2 and not a.ice and a.vis[-1][1]

    def _angle(self, shot, a, o, emo, t, end):
        """Chen một đoạn quay từ góc khác, chỉ ở câu then chốt, lúc sắp ra tay hay lúc cô độc; nói chuyện bình thường thì không. Hình góc quay đứng yên nên chỉ dùng ngắn; nói dài thì quay qua vai người nghe, vì khi đó người nói vẫn cử động."""
        S, rival = self.S, o is not None and self._rivals(a.id, o.id)
        after = next((b for b in self.beats[self.now + 1:] if b.get("type") != "narrate"), {})
        strikes = after.get("type") in ("fight", "special", "shoot", "finish") and after.get("who") == a.id
        still = self._still(a, t)
        if still and (strikes or shot.kind == "key" and emo == "angry" and rival) and angles.add(S, "low", a, self.t - 6, self.t - 6 + angles.STARE):  # trừng mắt một nhịp trước khi ra tay
            self.t += angles.STARE - 6
        elif still and emo in ("sad", "scared") and not strikes and (shot.kind == "key" or o is None) and end - t > 40 and angles.add(S, "high", a, self.t - 6, self.t - 6 + angles.STARE + 8):  # thua, cô độc: nhìn xuống từ trên cao
            self.t += angles.STARE + 2
        elif still and shot.kind == "key" and emo in camera.STRONG and angles.add(S, "front", a, t, min(end + 4, t + 72)):
            pass
        elif shot.react and o and self._still(o, t) and end - t > 75 and angles.add(S, "front", o, end - 20, self.t):  # người nghe nhìn thẳng ra trước
            pass
        elif o and shot.kind == "key" and rival and self._still(o, t) and abs(a.x(t) - o.x(t)) < 900 and end - t > 40:
            angles.add(S, "back", o, t, min(end + 6, t + 100), a)

    def _attend(self, a, o, t):
        """Người đứng cạnh quay sang nhìn ai đang nói, mỗi người chậm một nhịp; nhưng không quay lưng lại với địch."""
        for k, x in enumerate(x for x in self.on.values() if x is not a and x.id != o):
            ahead = lambda r: (r.x(t) - x.x(t)) * x.f(t) > 0
            if o in self.on and ahead(self.on[o]) and not self._rivals(x.id, o):  # đang nhìn một trong hai người nói chuyện rồi thì không xoay qua xoay lại
                continue
            if self.state[x.id] == "stand" and not any(self._rivals(x.id, r.id) and ahead(r) and self.state[r.id] == "stand" and not r.ice for r in self.on.values()):
                self._face(x, a, t + 10 + 7 * k)

    def _point(self, a, o, text, t, end):
        """Nói tới dấu vết dưới đất, vết thương của người trước mặt hay nơi phía xa thì chỉ tay vào đúng chỗ đó."""
        found = props.gesture(text) if self.state[a.id] == "stand" else None
        if not found:
            return
        kind, when = found
        at = t + (end - t) * when * .9
        until = min(end, at + 46)
        if kind == "wound" and (o.wound[-1][1] < 1 or abs(o.x(t) - a.x(t)) > 520):
            return
        goal = {"ground": lambda q: a.goc(q)[NECK] + [a.f(q) * 58 * a.k, -78 * a.k], "afar": lambda q: a.goc(q)[NECK] + [a.f(q) * 96 * a.k, 26 * a.k],
                "wound": lambda q: a.goc(q)[NECK] + [a.f(q) * 84 * a.k, -30 * a.k]}[kind]
        tree = kind == "ground" and bool(self.trace) and self.trace[0] == "tree"
        if tree:  # vết nằm trên thân cây thì chỉ vào thân cây
            goal = lambda q: a.goc(q)[NECK] + [(1 if self.trace[1] >= a.x(q) else -1) * 84 * a.k, -6 * a.k]
        a.reach.append((max(t, at - 6), until, "L", goal))
        a.looks.append((max(t, at - 8), until, .04 if tree else -.3 if kind == "ground" else .08 if kind == "afar" else -.14))
        if kind == "ground" and self.trace and self.last_look != self.trace:  # cắt cận cảnh xuống đất cho người xem thấy đúng thứ đang nói
            self.last_look = self.trace
            x, y = self.trace[1] if self.trace[1] is not None else (a.x(at) + o.x(at)) / 2, props.SPOT[self.trace[0]] - (62 if TALL else 0)
            at = max(at, t + min(34, (end - t) * .4))
            until = max(end, at + 40)
            lo, hi = sorted((a.x(at), o.x(at)))
            seen = self.S.cams[-1] is self.held[0] and len(self.held[1]) > 1 and lo - 120 < x < hi + 120
            if not seen:  # dấu vết đã nằm trong khung hai người thì chỉ tay là đủ, khỏi cắt máy
                self._cam(at, "cat", lambda q: (x + .5 * (q - at), y + 26, (4.1 if TALL else 3.8) + .004 * (q - at)))
        if kind != "wound":  # người nghe nhìn theo
            o.looks.append((at + 8, until + 14, .04 if tree else -.3 if kind == "ground" else .1))

    def _hand(self, a, v, item, t0, t1):
        """Món đồ sang tay ở t1; máy quay sát hai bàn tay cho người xem thấy rõ."""
        draw, spot = props.hand_over(a, v, item, t0, t1)
        self.S.post.append(draw)
        self.S.sfx += [(t0 + 8, "cloth", .5, 0), (t1, "cloth", .7, 0), (t1 + 36, "cloth", .5, 0)]

        def view(q):
            x, y = spot(min(q, t1 + 6))
            u = float(ss((q - t0) / 26) * (1 - ss((q - t1 - 12) / 22)))
            return x, y + 12, (1.75 if TALL else 1.9) + .75 * u

        self._cam(t0, "cat", view)

    def do_give(self, b):
        """Đưa đồ tận tay: người đưa bước tới, lấy món đồ ra chìa trước mặt, người kia đón lấy."""
        a, v = self._on(b.get("who")), self._on(b.get("target"))
        if a is None or v is None or a is v:
            return
        t = max(self.t, self.late.get(a.id, 0) - 14 if self.state[a.id] == "down" else 0)
        if self.state[a.id] == "down":
            t = self._struggle(a.id, t)
        near = 96 * (a.k + v.k)  # hai cánh tay vừa chạm nhau
        gap = v.x(t) - a.x(t)
        d = 1 if gap >= 0 else -1
        mover, still, way = (a, v, d) if self.state[a.id] == "stand" else (v, a, -d)
        if self.state[mover.id] == "down":
            t = self._struggle(mover.id, t)
        if self.state[mover.id] == "stand" and abs(abs(gap) - near) > 24:
            self._cam_wide(t, True, .15)
            if abs(gap) > near:
                t = self._travel(mover, t, still.x(t) - way * near, abs(gap) > 760)
            else:
                mover.move(t, t + 14, still.x(t) - way * near)
                t += 14
            self._idle(mover.id, t, 10)
        self._face(a, v, t)
        self._face(v, a, t)
        self._make_room(mover, still, way, t)
        if mover is v and self.state[v.id] == "stand":
            t = self._bow(v, t)
        self.t = t + 5
        if b.get("told"):
            self.offer = (a, v, b.get("item") or "pouch")
        else:
            self._hand(a, v, b.get("item") or "pouch", self.t, self.t + 34)
            self.last_speaker = None
            self.t += 34 + 50

    def _make_room(self, mover, still, way, t):
        """Ai đứng chắn thì lùi ra sau cho thấy rõ hai người."""
        spot, lane = mover.x(t), 0
        for o in sorted(self.on.values(), key=lambda o: (o.x(t) - spot) * -way):
            if o in (mover, still) or self.state[o.id] != "stand":
                continue
            if -60 < (o.x(t) - spot) * -way < 215 + 170 * lane or 0 < (o.x(t) - spot) * way < abs(still.x(t) - spot):
                lane += 1
                self._idle(o.id, self._travel(o, t - 26, spot - way * (215 + 170 * (lane - 1))), 8)
                self._face(o, still, t + 1)

    # ── Việc nhỏ xen giữa các câu nói ───────────────────────────────────────
    def do_act(self, b):
        a = self._on(b.get("who"))
        v = self._on(b.get("target")) if b.get("target") and b.get("target") != b.get("who") else None
        doing = b.get("doing") or "look"
        if b.get("told") and doing == "bow" and self.genre_id in COURTLY:  # cúi chào ngay trong câu nói bên cạnh
            return
        if a is None or self.state[a.id] == "ice" or v is None and doing in PAIRED:
            return
        if self.state[a.id] != "stand" and not (doing == "tend" and self.state[a.id] == "kneel" and abs(v.x(self.t) - a.x(self.t)) < 260):
            self.do_get_up({"who": a.id})  # đang nằm hay quỳ thì đứng dậy đã rồi mới làm
        self._bars(1)
        self.last_speaker = None
        self._undip(a.id, self.t)
        getattr(self, "_act_" + doing)(a, v, self.t)

    def _beside(self, a, v, t, gap):
        """a bước tới cạnh v, cách một khoảng `gap`; ai vướng thì tránh ra. Trả về lúc tới nơi."""
        way = 1 if v.x(t) >= a.x(t) else -1
        foe = min((o for o in self.on.values() if self._rivals(o.id, v.id) and o is not a), key=lambda o: abs(o.x(t) - v.x(t)), default=None)
        if foe and not self._rivals(a.id, v.id):  # tới từ sau lưng đồng đội, không chen vào giữa người đó và kẻ địch
            way = 1 if foe.x(t) >= v.x(t) else -1
        else:  # chỗ định tới đã có người quỳ thì sang phía bên kia, không chồng lên họ
            low = [o for o in self.on.values() if o not in (a, v) and self.state[o.id] != "stand"]
            taken = lambda side: min((abs(o.x(t) - (v.x(t) - side * gap)) for o in low), default=1e9)
            if taken(way) < 90 * a.k and taken(-way) > taken(way):
                way = -way
            for o in low:  # phía nào cũng có người: người đang quỳ ở phía này đứng dậy nhường chỗ
                if self.state[o.id] == "kneel" and abs(o.x(t) - (v.x(t) - way * gap)) < 90 * a.k:
                    self._undip(o.id, t)
                    up = o.act(t, *self._up_from(o, "stand"), bl=8)
                    self.state[o.id] = "stand"
                    t = max(t, self._travel(o, up, v.x(t) - way * (gap + 175 * o.k)) - 12)
                    self._idle(o.id, t + 12, 10)
                    self._face(o, v, t + 13)
        goal = v.x(t) - way * gap
        if self.state[a.id] == "kneel" and abs(abs(v.x(t) - a.x(t)) - gap) > 90:  # đang quỳ mà còn xa thì đứng dậy bước tới, không trượt đi
            t = a.act(t, *self._up_from(a, "stand"), bl=8)
            self.state[a.id] = "stand"
        if self.state[a.id] == "stand" and abs(goal - a.x(t)) > 24:
            self._cam_wide(t, True, .15)
            if (goal - a.x(t)) * way > 0 or abs(goal - a.x(t)) > 150:
                t = self._travel(a, t, goal, abs(goal - a.x(t)) > 760)
            else:
                a.move(t, t + 14, goal)
                t += 14
            if self.state[a.id] == "stand":
                self._idle(a.id, t, 10)
        self._face(a, v, t)
        self._make_room(a, v, way, t)
        return t

    def _watch(self, a, t, end, turn=0.):
        """Người đứng quanh nhìn theo việc đang diễn ra."""
        for k, o in enumerate(x for x in self.on.values() if x is not a and self.state[x.id] == "stand"):
            self._face(o, a, t + 8 + 5 * k)
            if turn:
                o.looks.append((t + 10 + 5 * k, end, turn))

    def _shiver(self, a, t, end, much=2.4):
        """Người run lên từng chập từ t tới end."""
        a.hits += [(q, much * (-1) ** k * (.7 + .3 * math.sin(k * 1.7)), 5) for k, q in enumerate(np.arange(t, end, 2.5))]

    def _act_tremble(self, a, v, t):
        """Sợ: khựng lại, lùi nửa bước, co người mà run."""
        foe = v or min((o for o in self.on.values() if self._rivals(o.id, a.id)), key=lambda o: abs(o.x(t) - a.x(t)), default=None)
        if foe:
            self._face(a, foe, t)
        way = a.f(t + 1)
        a.eye.append((t, "wide"))
        a.mood.append((t, "scared"))
        a.move(t + 4, t + 18, float(np.clip(a.x(t) - way * 46 * a.k, *self.limit)), "out")
        a.act(t + 2, ("hit", 4), ("cower", 10), ("cower", 56), bl=6)
        self._shiver(a, t + 14, t + 74)
        self._cam(t, "cat", camera.face(a, t, camera.MEDIUM, .0016))
        self.S.sfx += [(t + 5, "step", .5, 0), *((t + 16 + 9 * k, "cloth", .3, 0) for k in range(6))]
        self.shaken.add(a.id)
        self.t = t + 72

    def _act_hide(self, a, v, t):
        """Rụt ra nấp sau lưng v rồi ló đầu nhìn."""
        t = self._beside(a, v, t, 58 * v.k)
        a.lane.append((t, 0))
        v.lane.append((t, 1))  # bạn đứng hàng trước che cho
        a.eye.append((t, "wide"))
        a.mood.append((t, "scared"))
        a.act(t, ("cower", 10), ("cower", 62), bl=6)
        self._shiver(a, t + 6, t + 70)
        a.looks += [(t + 18, t + 34, .12), (t + 46, t + 58, .10)]
        self._cam(t, "cat", lambda q: ((a.x(q) + v.x(q)) / 2, 172, 1.9 if TALL else 1.5))
        self.S.sfx += [(t + 2 + 10 * k, "cloth", .3, 0) for k in range(6)]
        self.shaken.add(a.id)
        self.t = t + 68

    def _act_clench(self, a, v, t):
        a.eye.append((t, "angry"))
        a.mood.append((t, "angry"))
        a.act(t, ("fists", 12), ("fists", 46), bl=8)
        self._shiver(a, t + 14, t + 52, 1.1)
        self._cam(t, "cat", camera.face(a, t, camera.MEDIUM, .0018))
        self.S.sfx.append((t + 8, "cloth", .5, 0))
        a.eye.append((t + 64, "normal"))
        a.mood.append((t + 64, "normal"))
        self._idle(a.id, t + 60, 12)
        self.t = t + 58

    def _act_droop(self, a, v, t):
        a.mood.append((t, "sad"))
        a.act(t, ("droop", 18), ("droop", 48), bl=10)
        self._cam(t, "cat", camera.face(a, t, camera.MEDIUM, .0014))
        self.S.sfx.append((t + 6, "cloth", .4, 0))
        a.mood.append((t + 74, "normal"))
        self._idle(a.id, t + 68, 14)
        self.t = t + 66

    def _act_look(self, a, v, t):
        f = a.f(t)
        if len(self.on) == 1:  # đứng với người khác thì chỉ đưa mắt nhìn, không quay lưng lại với họ
            a.face += [(t + 14, -f), (t + 42, f)]
            a.face.sort(key=lambda k: k[0])
        a.looks += [(t + 2, t + 12, .10), (t + 20, t + 36, .12), (t + 48, t + 58, .06)]
        self._cam(t, "cat", camera.face(a, t, camera.MEDIUM, .0016))
        self.S.sfx += [(t + 14, "cloth", .45, 0), (t + 42, "cloth", .4, 0)]
        for k, o in enumerate(x for x in self.on.values() if x is not a and self.state[x.id] == "stand"):  # người bên cạnh cũng giật mình nhìn theo
            o.looks.append((t + 24 + 6 * k, t + 56, .12))
        self.t = t + 64

    def _read_tree(self, a, t):
        """Xem vết kiếm trên thân cây: đứng gần thì đưa tay chạm vào vết, đứng xa thì nhìn theo."""
        x, y = self.trace[1], props.SPOT["tree"]
        way = 1 if x >= a.x(t) else -1
        far = abs(x - a.x(t)) > 230
        a.face.append((t, way))
        if not far:
            goal = x - way * 96 * a.k
            if abs(goal - a.x(t)) > 24:
                a.move(t, t + 16, goal)
                t += 16
            self._idle(a.id, t, 8)
            a.reach.append((t + 8, t + 74, "L", lambda q: (x - way * 26 + 20 * way * ss((q - t - 26) / 30), y + 8 - 12 * ss((q - t - 26) / 30))))
        a.looks.append((t + 4, t + 80, .02))
        self._cam(t, "cat", lambda q: ((a.x(q) + x) / 2 if not far else a.x(q), 150 * a.k + 20, (1.75 if TALL else 1.9) + .003 * (q - t)))
        self._cam(t + 30, "cat", lambda q: (x + .3 * (q - t), y - (34 if TALL else 0), (3.6 if TALL else 3.4) + .004 * (q - t)))
        self._watch(a, t, t + 80, .02)
        self.S.sfx += [(t + 6, "cloth", .5, 0), (t + 28, "cloth", .3, 0)]
        self.last_look = self.trace
        self.last_speaker = None
        self.t = t + 84

    def _act_search(self, a, v, t):
        if self.trace and self.trace[0] == "tree":
            return self._read_tree(a, t)
        f = a.f(t)
        near = [o.x(t) for o in self.on.values() if o is not a and (o.x(t) - a.x(t)) * f > 0]
        step = min(150, max(0, min((abs(x - a.x(t)) for x in near), default=400) - 230))
        self._cam_wide(t, True, .15)
        if step > 30:
            t = self._travel(a, t, a.x(t) + f * step)
        down = a.act(t, ("stand", 0), ("sag", 8), ("search", 10), bl=6)
        up = down + 46
        spot = a.x(down) + f * 92 * a.k
        if self.trace is None:
            self.trace = ("feet", spot)
            self.S.pre.append(props.feet(spot - 40, spot + 420) if f > 0 else props.feet(spot - 420, spot + 40))
        a.reach.append((down + 2, up - 6, "L", lambda q: (spot + 14 * np.sin(q * .16), 26)))
        a.looks.append((down - 4, up, -.22))
        self.S.sfx += [(t + 8, "cloth", .5, 0), (down, "step", .4, 0), (up + 6, "cloth", .5, 0)]
        self._cam(t + 6, "cat", lambda q: (a.x(q) + f * 60, 130 * a.k + 40, (1.75 if TALL else 1.9) + .003 * (q - t)))
        self._cam(down + 14, "cat", lambda q: (spot + .4 * (q - down), 40, (3.9 if TALL else 3.6) + .004 * (q - down)))
        self._watch(a, t, up, -.16)
        end = a.act(up, ("search", 0), ("push", 11), ("rise", 10), ("stand", 8), bl=1)
        self._cam(up, "cat", camera.face(a, up + 24, camera.CHEST_UP, .001))
        self._idle(a.id, end, 10)
        self.t = end + 4

    def _act_tend(self, a, v, t):
        low = self.state[v.id] != "stand"
        for c in (a, v):  # chữa thương cần cả hai tay
            if self.state[c.id] == "stand":
                self._put(c, t)
        if self.state[v.id] == "down":
            t = self._struggle(v.id, t)
        self._undip(v.id, t)
        t = self._beside(a, v, t, 118 * (a.k + v.k) / 2 + 26)
        if self.state[v.id] == "stand":
            self._face(v, a, t)
        if low:
            a.upright = True
            t = self._bow(a, t)
        end = t + 66
        arm = lambda q: v.at(q, False)[NECK] + [v.f(q) * 66 * v.k, -50 * v.k]  # người kia chìa cánh tay ra
        v.reach.append((t, end - 4, "R", arm))
        a.reach += [(t + 6, end - 6, "R", lambda q: arm(q) + [9 * np.sin(q * .34), 15 + 6 * np.cos(q * .34)]), (t + 10, end - 6, "L", lambda q: arm(q) + [-8 * np.sin(q * .34), -10 - 5 * np.cos(q * .34)])]
        a.looks.append((t + 4, end, -.16))
        v.looks.append((t + 10, end - 18, -.12))
        qi = self.genre_id in (None, "wuxia", "fairy") and not b_cloth(self.beats, self.now)
        if qi:  # truyện kiếm hiệp, tiên hiệp: vận công chữa thương, chân khí từ hai bàn tay thấm vào chỗ đau
            form = next(iter(a.look["forms"].values()), None)
            self.S.post.append(vfx.mend(a, v, t + 8, end - 4, form["col"] if form and form["kind"] in ("light", "wind", "water", "wood") else bgr(140, 255, 196)))
            self.S.sfx += [(t + 8, "cast:light", .5, 0), (t + 36, "go:light:bolt", .3, 0)]
        elif v.sore is None and v.wound[-1][1] > 0 and self.genre.blood:
            v.sore = t
            self.S.post.append(vfx.bandage(v, t + 12, t + 56))
        elif v.wound[-1][1] < 1 or not self.genre.blood:
            self.S.post.append(vfx.bandage(v, t + 12, t + 56))
        if v.wound[-1][1]:
            v.wound.append((end - 14, 1 if v.wound[-1][1] > 2 else 0))
        self._cam(t, "cat", camera.two(a, v, t, .001))
        self._cam(t + 14, "cat", lambda q: (*(arm(t + 14) + [0, 14]), (3.4 if TALL else 3.1) + .004 * (q - t)))
        self._cam(end - 12, "cat", camera.two(a, v, end, .001))
        self.S.sfx += [(t + 8 + 14 * k, "cloth", .55 - .06 * k, 0) for k in range(4)]
        if self.state[v.id] == "kneel" and v.wound[-1][1] < 1 and low:  # khoẻ lại thì ngồi thẳng lên
            v.act(end - 6, ("slump", 0), ("kneel", 14), bl=6)
        self._watch(a, t, end)
        self.t = end + 6

    def _act_soak(self, a, v, t):
        self._soak(a, t)

    def _act_lift(self, a, v, t):
        if self.state[v.id] == "stand":  # vẫn đứng được thì chỉ dìu
            return self._act_touch(a, v, t)
        if self.state[v.id] == "down":
            t = self._struggle(v.id, t)
        t = self._beside(a, v, t, 150 * (a.k + v.k) / 2)
        bend = a.act(t, ("stand", 0), ("sag", 10), bl=6)
        grab = lambda q: (a.at(q, False)[NECK] + v.at(q, False)[NECK]) / 2 + [0, -44 * v.k]
        keys = self._up_from(v, "stand")
        up = v.act(bend + 8, *keys, bl=8)
        a.reach += [(bend - 6, up + 4, "L", grab), (bend - 2, up + 4, "R", lambda q: grab(q) + [0, -14])]
        v.reach.append((bend - 4, up + 4, "L", grab))
        a.act(bend + 10, ("sag", 0), ("rise", max(12, up - bend - 18)), ("stand", 8), bl=1)
        self.state[v.id], v.prone = "stand", False
        if v.ice and v.ice[1] > 1e8:
            v.ice[1] = bend + 8
        self._cam(t, "cat", camera.two(a, v, t, .0014))
        self.S.sfx += [(bend, "cloth", .6, 0), (bend + 12, "cloth", .6, 0), (up, "step", .4, 0)]
        for c in (a, v):
            self._idle(c.id, up, 10)
        self._face(v, a, up)
        self.t = up + 12

    def _act_ready(self, a, v, t):
        foe = next((o for o in sorted(self.on.values(), key=lambda o: abs(o.x(t) - a.x(t))) if self._rivals(o.id, a.id)), v)
        if foe is not None and foe is not a:
            self._face(a, foe, t)
        a.eye += [(t, "angry"), (t + 60, "normal")]
        self._ready(a, t, t + 40)
        self._hold(a.id, t, "guard")
        self._idle(a.id, t + 2, 8)
        a.move(t + 6, t + 16, a.x(t) - a.f(t) * 26, "out")
        self._cam(t, "cat", lambda q: (a.x(q) + a.f(q) * 20, 150 * a.k + 20, (1.9 if TALL else 2.1) + .004 * (q - t)))
        self.S.sfx.append((t + 14, "step", .5, 0))
        self.S.gusts.append((t + 4, t + 30))
        self.t = t + 46

    def _salute(self, a, v, t, end):
        """Vừa thưa vừa ôm quyền trước ngực, cúi đầu, rồi đứng thẳng lại; người được chào gật đầu đáp. Trả về lúc xong động tác."""
        S = self.S
        hold = float(np.clip(end - t - 40, 14, 60))
        self._clasp(a, t, t + 25 + hold if self.state[a.id] == "stand" else t + 26 + hold)
        if self.state[a.id] == "kneel":
            done = a.act(t, ("kneel", 0), ("kneel_salute", 10), ("kneel_salute", hold + 18), ("kneel", 10), bl=6)
        else:
            done = a.act(t, ("stand", 0), ("salute", 10), ("salute", 5), ("salute_low", 9), ("salute_low", hold), ("salute", 9), ("stand", 9), bl=6)
            self._idle(a.id, done, 8)
        if self.state[v.id] == "stand":
            v.act(t + 26, ("stand", 0), ("nod", 8), ("nod", 6), ("stand", 9), bl=6)
            self._idle(v.id, t + 50, 8)
        S.sfx += [(t + 6, "cloth", .5, 0), (done - 14, "cloth", .4, 0)]
        self._cam(t, "cat", camera.face(a, t, camera.MEDIUM, .0008))  # thấy rõ hai tay ôm quyền, rồi lùi ra cho thấy đang chào ai
        if abs(a.x(t) - v.x(t)) < (640 if TALL else 1100):
            self._cam(t + 24, "cat", camera.two(a, v, t + 24, .0008))
        return done

    @staticmethod
    def _clasp(a, t, end):
        """Hai tay chắp vào nhau ngay trước ngực, dưới cằm, theo thân người khi cúi."""
        spot = lambda q: a.at(q, False)[NECK] + [a.f(q) * 44 * a.k, -27 * a.k]
        a.reach += [(t + 1, end, "L", spot), (t + 1, end, "R", spot)]
        a.palms.append((t + 9, end + 1, "LR", spot))

    def _act_bow(self, a, v, t):
        self._clasp(a, t, t + 36)
        if v is not None:
            self._face(a, v, t)
            if self.state[v.id] == "stand":
                self._face(v, a, t + 4)
        end = a.act(t, ("stand", 0), ("salute", 10), ("salute_low", 10), ("salute_low", 14), ("salute", 9), ("stand", 9), bl=6)
        self._cam(t, "cat", camera.two(a, v, t, .0008) if v is not None and abs(a.x(t) - v.x(t)) < (640 if TALL else 1100) else camera.face(a, t, camera.MEDIUM, .0008))
        self.S.sfx += [(t + 8, "cloth", .5, 0), (t + 38, "cloth", .4, 0)]
        self._idle(a.id, end, 8)
        self.t = end + 2

    def _act_walk(self, a, v, t):
        """Cả nhóm cùng đi một đoạn: khoảng cách giữa họ giữ nguyên, máy quay trôi theo, nền phía sau chạy."""
        group = [o for o in self.on.values() if self.state[o.id] == "stand" and (o is a or not self._rivals(o.id, a.id))]
        mid = sum(o.x(t) for o in group) / len(group)
        others = [o.x(t) for o in self.on.values() if o not in group and self._rivals(o.id, a.id)]
        # Hướng đi theo cả chuyến, không theo hướng mặt đang quay: cảnh trước đi sang phải thì cảnh này vẫn sang phải
        told = {"left": -1, "right": 1}.get(self.beats[self.now].get("way"))
        way = told or self.gate or self.weapons.get(HEADING, 1) if told or self.gate or not others else (1 if sum(others) / len(others) < mid else -1)
        room = min((self.limit[1] - o.x(t)) if way > 0 else (o.x(t) - self.limit[0]) for o in group)
        if self.beats[self.now].get("lost") and not self.room:
            return self._wander(group, mid, way, t)
        go = min(430, max(0, room - 20))
        if go < 60:
            return self._act_look(a, v, t)
        end = t
        for k, o in enumerate(group):
            end = max(end, self._travel(o, t + 3 * k, o.x(t) + way * go))
        for o in group:
            self._idle(o.id, end, 12)
        wide = max(abs(o.x(t) - mid) for o in group) * 2 + 420
        z = float(np.clip(W * .9 / wide, .72, 1.5))
        self._cam(t, "cat", lambda q: (sum(o.x(q) for o in group) / len(group) + way * 60, 190, z + .0008 * (q - t)))
        self.t = end + 4

    def _wander(self, group, mid, way, t):
        """Lạc trong mê trận: đi ngang một dấu vết, khuất vào màn sương, rồi lại hiện ra từ phía cũ và gặp đúng dấu vết ấy."""
        S, spots = self.S, [(o, o.x(t)) for o in group]
        mark = mid + way * 170
        S.pre.append(props.scorch(mark))
        self.trace = ("scorch", mark)
        span = 700 if TALL else 1150
        z = float(np.clip(W * .9 / (max(abs(x - mid) for _, x in spots) * 2 + 460), .72, 1.4))
        self._cam(t, "cat", lambda q: (mark, 190, z + .0008 * (q - t)))
        out = max(self._travel(o, t + 3 * k, x + way * (span + 260)) for k, (o, x) in enumerate(spots))
        S.veil.append((out - 40, out + 32, 1.))
        S.sfx.append((t + 10, "gale", .35, 0))
        for o, x in spots:  # lúc sương phủ kín thì quay lại phía cũ
            o.xk = [k for k in o.xk if k[0] < out] + [(out, o.x(out - .01)), (out + .01, x - way * (span + 200))]
        end = max(self._travel(o, out + 1 + 3 * k, x + way * 40) for k, (o, x) in enumerate(spots))
        for o, _ in spots:
            self._idle(o.id, end, 12)
            o.looks.append((end + 2, end + 34, -.24))
        self._cam(end - 4, .1, lambda q: (mark, 90, z * 1.5 + .002 * (q - end)))
        self.last_speaker = None
        self.t = end + 32

    def _act_shield(self, a, v, t):
        foe = next((o for o in sorted(self.on.values(), key=lambda o: abs(o.x(t) - v.x(t))) if self._rivals(o.id, v.id) and o is not a), None)
        foe = foe or next((o for o in (self.on.get(self.honor.get(v.id)),) if o and o is not a), None)
        d = (1 if foe.x(t) >= v.x(t) else -1) if foe is not None else v.f(t)
        goal = v.x(t) + d * 185
        ahead = [(o.x(t) - v.x(t)) * d for o in self.on.values() if o not in (a, v) and not self._rivals(o.id, v.id)]
        ahead = [far for far in ahead if 0 < far < 560]
        if foe is not None and ahead:  # có đồng đội khác đứng phía trước thì ra trước cả người đó, không nấp sau lưng họ
            goal = v.x(t) + d * (max(ahead) + 170)
        if foe is not None and (foe.x(t) - goal) * d < 200:
            foe.move(t, t + 20, goal + d * 300, "out")
        self._cam_wide(t, True, .15)
        t = self._flit(a, t, goal)
        a.face.append((t, d))
        self._idle(a.id, t, 8)
        a.reach.append((t, t + 44, "L", lambda q: a.at(q, False)[NECK] + [d * 84 * a.k, -14 * a.k]))  # một tay giơ ra trước chặn kẻ địch, lưng che cho người kia
        a.eye += [(t, "angry"), (t + 50, "normal")]
        v.looks.append((t + 6, t + 34, .06))
        self._cam(t - 2, "cat", camera.two(a, v, t, .0016))
        self.S.sfx += [(t, "cloth", .6, 0), (t + 2, "step", .6, 0)]
        self.t = t + 32

    def _act_touch(self, a, v, t):
        """Đặt bàn tay lên đúng bờ vai: các ngón khum theo vai, bóp nhẹ một cái; người kia chùng vai xuống rồi ngẩng lên."""
        low = self.state[v.id] != "stand"
        if self.state[v.id] == "down":
            t = self._struggle(v.id, t)
        self._undip(v.id, t)
        drawn = bool(a.look.get("body_image"))
        gap = (118 if drawn else 112) * (a.k + v.k) / 2 + (26 if low and not drawn else 10)
        t = self._beside(a, v, t, gap)
        if low:  # người kia đang quỳ thì cũng quỳ xuống bên cạnh, tay mới với tới vai
            t = self._bow(a, t)
        foe = any(self._rivals(o.id, v.id) and self.state[o.id] == "stand" for o in self.on.values())
        if self.state[v.id] == "stand" and not foe:  # còn địch trước mặt thì vẫn nhìn địch
            self._face(v, a, t + 12)
        side = 1 if v.x(t) >= a.x(t) else -1
        self._lay_hand(a, v, side, t + 2, t + 58)
        short = float(np.hypot(*(a.at(t + 24)[LH] - a.reach[-1][3](t + 24))))
        if short > 5 * a.k and not low:  # tay ngắn, chưa với tới vai thì bước sát thêm chứ không nối dài tay
            a.reach.pop(), a.palms.pop()
            t = self._beside(a, v, t, gap - min(short, 40 * a.k))
            self._lay_hand(a, v, side, t + 2, t + 58)
        end = t + 58
        a.looks.append((t + 4, end, .04))
        v.looks += [(t + 10, t + 26, -.14), (t + 32, end, .08)]
        self._cam(t, "cat", lambda q: ((a.x(q) + v.x(q)) / 2, v.at(t)[HEAD][1] - 34, (2.5 if TALL else 2.6) + .003 * (q - t)))
        self.S.sfx += [(t + 10, "cloth", .5, 0), (t + 24, "cloth", .25, 0)]
        self.t = end + 4

    def _lay_hand(self, a, v, side, t0, t1):
        """Luôn dùng tay phía gần người kia: tay bên kia mọc từ bờ vai xa nên với không tới."""
        spot = lambda q: hands.shoulder(v, q, side)
        if a.look.get("body_image"):  # hình vẽ có sẵn bàn tay: để chính nó vòng ra sau vai, người được đặt tay vẽ phía trước che các ngón
            a.reach.append((t0, t1, "L", lambda q: spot(q) + [-side * 5 * a.k, (7 - 3 * np.sin(np.clip((q - t0 - 14) / 16, 0, 1) * np.pi)) * a.k]))
            a.palms.append((t0, t1 + 3, "own", spot))
            return
        a.reach.append((t0, t1, "L", lambda q: spot(q) + [-side * 17 * a.k, 8 * a.k]))
        a.palms.append((t0 + 5, t1 + 3, "L", spot))

    def do_narrate(self, b):
        text = (b.get("text") or "").strip()
        if text:
            t = self.t
            self._cam_wide(t, True)
            self.last_speaker = None
            self.t = self.S.noi(t + 6, b["id"], "NARR", text) + 12
            for at, name in noises.heard(text)[:2]:  # kể tới tiếng gì thì nghe thấy tiếng đó
                self.S.sfx.append((t + 6 + (self.t - t - 18) * at, cues.SOUND.get(name, name), .6, 0))
            self._illustrate(b, t)

    def _illustrate(self, b, t):
        """Lời kể có hình riêng thì chiếu lần lượt các hình đó thay cho sân khấu, đổi hình chừng ba giây một lần."""
        from . import flashback, murals

        pics = [p for p in b.get("pics") or [] if p.get("place") or p.get("sign") or p.get("image")]
        for p in pics:
            if p.get("image") and not (self.files / p["image"]).is_file():
                p["image"] = None
        if not pics:
            return
        t0 = 0 if t < 15 else t  # mở màn bằng lời kể thì chiếu hình ngay từ khung đầu
        total, acted = self.t - t0, lambda p: p.get("sign") in flashback.ACTS and not p.get("image")
        shots = list(pics)
        while total / len(shots) > 100 and len(shots) < 2 * len(pics):  # hình đứng lâu quá thì quay thêm góc khác; cảnh diễn thì cứ diễn tiếp
            k = next((k for k in range(len(shots)) if not acted(shots[k]) and (k + 1 == len(shots) or shots[k + 1] is not shots[k]) and (k == 0 or shots[k - 1] is not shots[k])), None)
            if k is None:
                break
            shots.insert(k + 1, shots[k])
        double = [k for k in range(1, len(shots)) if shots[k] is shots[k - 1]]  # góc quay thứ hai của cùng một hình: diễn biến chạy tiếp
        parts = np.cumsum([0.0] + [1.35 if acted(p) else 1.0 for p in shots])
        story, S = self.S.story, self.S
        self.told = getattr(self, "told", [])
        for k, p in enumerate(shots):
            a, z = (t0 + total * parts[j] / parts[-1] for j in (k, k + 1))
            fr, sign, place = p.get("image_frame") or {}, p.get("sign"), place_key(self.scene.get("background") or "sunset", self.scene.get("hour")) if p.get("place") in (None, "", self.scene.get("background")) else p["place"]
            shot = {"t0": a, "t1": z, "n": int(z - a), "cache": str(self.cache), "cam": len(story), "sign": sign, "place": place, "span": (.5, 1) if k in double else (0, .5) if k + 1 in double else (0, 1),
                    "image": str(self.files / p["image"]) if p.get("image") else None, "window": (fr.get("x", .5), fr.get("y", .5), fr.get("zoom", 1))}
            if acted(p):
                made = flashback.make(sign, p.get("who"), p.get("target"), place, f"{b['id']}{k}", self.cast, self.weapons, self.files, self.cache,
                                                    self.genre_id, shot["n"], self.told)
                self.told += [x for x in (p.get("who"), p.get("target")) if x]
                if made is None:
                    shot["sign"] = None
                    story.append(shot)
                    continue
                sub, start, sounds = made
                shot["act"] = (sub, start)
                S.sfx += [(a + max(1, j), n, g, x) for j, n, g, x in sounds]
            elif sign in murals.SOUND and not p.get("image") and (k == 0 or shots[k - 1] is not p):
                name, much = murals.SOUND[sign]
                S.sfx.append((a + 3, name, much, 0))
            story.append(shot)

    def do_wait(self, b):
        beats = self.beats
        said = self.on.get(self.last_speaker)
        heard = said and self.on.get(self._other(said.id, beats[self.now - 1].get("target") if 0 < self.now <= len(beats) else None))
        spoken = next((self.shots[k] for k in range(self.now - 1, -1, -1) if k in self.shots), None)
        weighty = spoken is not None and spoken.kind in ("key", "single")
        if not b.get("sound") and not weighty and self.S.cams and self.S.cams[-1] is self.held[0]:
            pass  # ngừng một nhịp giữa câu chuyện bình thường: máy ở yên
        elif heard and not b.get("sound") and self.state[heard.id] != "down":  # lặng sau một câu nói nặng: nhìn người vừa nghe, máy nhích thật chậm
            self._cam(self.t, "cat", camera.face(heard, self.t, camera.CLOSE, .0022))
        else:
            here = bool(self.S.cams) and self.S.cams[-1] is self.held[0]
            self._cam_wide(self.t, not here, .12)  # đang trò chuyện thì lùi êm ra cho thấy trời đất, không cắt phắt
        if b.get("sound"):
            name, long = b["sound"], 30 * float(np.clip(b.get("seconds") or 1.2, .3, 6))
            cues.play(self.S, name, self.t, long, [a for a in self.on.values() if self.state[a.id] != "ice"])
            self._startle(cues.LIKE.get(name, name), self.t + (15 if name in cues.SEEN else 9), long)
        elif heard and self.state[heard.id] != "down":  # người vừa nghe cúi xuống nghĩ rồi ngẩng lên
            heard.looks.append((self.t + 2, self.t + 30 * float(np.clip((b.get("seconds") or 1.2) * .7, .3, 6)), -.2))
        self.t += 30 * float(np.clip(b.get("seconds") or 1.2, .3, 6))

    def _startle(self, sound, t, long):
        """Có tiếng động thì mọi người phải có phản ứng: ngước nhìn trời, quay về phía tiếng bước chân, đưa tay che gió."""
        there = [a for a in self.on.values() if self.state[a.id] != "ice"]
        end = t + max(16, long - 8)
        out = -1 if sum(a.x(t) for a in there) > 0 else 1  # tiếng động vọng tới từ phía còn trống
        for k, a in enumerate(there):
            q = t + 4 * k
            if noises.POINTS.get(sound, (0,) * 5 + ("fear",))[5]:
                a.eye += [(q, "wide"), (end, "normal")]
            if self.state[a.id] != "stand":
                a.looks.append((q, end, .14))
                continue
            if sound in ("thunder", "boom", "rock"):
                a.looks.append((q, end, .30 if sound != "rock" else .16))
                a.hits.append((q, -8, 14))
            elif sound in ("step", "splash", "clang", "drum") or noises.POINTS.get(sound, (None,) * 6)[5]:
                if noises.POINTS.get(sound, (None,) * 6)[5] == "fear":
                    a.hits.append((q, -6, 14))
                back = a.f(q)
                if back != out:
                    a.face += [(q + 2, out), (end + 4, back)]
                    a.face.sort(key=lambda f: f[0])
                a.looks.append((q, end, .08))
            elif sound == "gale":  # tay áo che mặt trước gió
                a.reach.append((q, end, "L", lambda p, a=a: a.at(p, False)[HEAD] + [a.f(p) * 40 * a.k, (2 + 5 * np.sin(p * .3)) * a.k]))
                a.looks.append((q, end, -.12))

    # ── Đi lại ──────────────────────────────────────────────────────────────
    def do_enter(self, b):
        who = b.get("who")
        if who not in self.cast or who in self.on:
            return
        side = -1 if b.get("side") != "right" else 1
        xs = [a.x(self.t) for a in self.on.values()]
        far = 320 if TALL else 480
        x = self.home + side * 230 if not xs else (min(xs) - far if side < 0 else max(xs) + far)
        x = max(self.limit[0], min(self.limit[1], x))
        a = self._spawn(who, x + side * (900 if self.limit[1] > 900 else 620), -side, self.t)
        self._cam_wide(self.t, True)
        lo, hi = min(xs + [x]), max(xs + [x])
        size = float(np.clip(W * .86 / (hi - lo + 230), 1.25, 1.8) if TALL else np.clip(1500 / (hi - lo + 640), .9, 1.3))  # vừa đủ thấy mọi người lúc đã đứng yên chỗ
        self.S.cams[-1] = (self.S.cams[-1][0], "cat", lambda q, c=self._aside(side, (lo + hi) / 2), t0=self.t: (c, 172, size + .0006 * (q - t0)))
        end = self._arrive(a, x, side, b)
        if self.state[who] == "stand":
            self._idle(who, end, 8)
        o = self._other(who)
        if o:
            self._face(a, self.on[o], end + 1)
            x = self.on[o]
            if self._rivals(x.id, who) or not any((y.x(self.t) - x.x(self.t)) * x.f(self.t) > 0 for y in self.on.values() if y not in (a, x)):
                self._face(x, a, self.t + 10)  # đang đứng nhìn người khác thì đồng đội tới sau không làm mình quay lưng đi
        self.t = end + 8

    def do_leave(self, b):
        a = self.on.get(b.get("who"))
        if a is None:
            return
        crew = [a, *self._together(a, b)]
        for c in crew:
            if self.state[c.id] != "stand":
                self.do_get_up({"who": c.id})
        side = -1 if b.get("side") != "right" else 1
        others = [(o.x(self.t) - a.x(self.t)) * side > 0 for o in self.on.values() if o not in crew]
        if others and all(others):  # cả nhóm chắn bên đó mà sau lưng mình trống thì quay lưng đi, không băng qua mặt mọi người
            side = -side
        elif b.get("how") not in ("blink", "sky") and a.id not in self.foes:  # không ai rút lui mà lại đi xuyên qua kẻ địch
            line = sorted(self.on.values(), key=lambda o: o.x(self.t))
            if _walled([self._rivals(o.id, a.id) and self.state[o.id] == "stand" for o in line], line.index(a), side > 0):
                side = -side
        self._cam_wide(self.t, True)
        c = self.S.cams[-1][2](self.t)
        c = (self._aside(side, c[0]), *c[1:])
        self.S.cams[-1] = (self.S.cams[-1][0], "cat", lambda q, c=c: c)
        for c in crew:
            c.vis.append((1e9, 0))
        end = self._walk_off(crew, side, self.t) if len(crew) > 1 else self._depart(a, side, b)
        for c in crew:
            c.vis[-1] = (end, 0)
            del self.on[c.id]
        self.t += (end - self.t) * .7

    def _together(self, a, b):
        """Những đồng đội rời đi ngay ở các bước liền sau thì cùng đi một lượt, không người này đi hết người kia mới đi."""
        crew = []
        if b.get("how"):
            return crew
        for x in self.beats[self.now + 1:]:
            c = self.on.get(x.get("who"))
            if x.get("type") != "leave" or x.get("how") or c is None or c is a or c in crew or self._rivals(a.id, c.id):
                break
            crew.append(c)
            x["joined"] = b.get("id")
        return crew

    def _walk_off(self, crew, side, t):
        """Cùng cất bước, cùng nhịp, giữ khoảng cách; có người bị thương thì người đi sau vịn vai người đi trước."""
        crew = sorted(crew, key=lambda c: -c.x(t) * side)
        if self.room:  # người sau bước theo người trước, cùng ra phía mép khung
            return max(self._cross(c, t + 14 * k, side) for k, c in enumerate(crew))
        n = 1500 / (WALK * min(c.k for c in crew) ** .5)
        far = crew[0].x(t) + side * 1500
        for k, c in enumerate(crew):
            if k:
                front = crew[k - 1]
                hurt = max(c.wound[-1][1], front.wound[-1][1]) > 0
                least = (108 if hurt else 190) * (c.k + front.k) / 2
                far -= side * (least if hurt else max(least, min(330, abs(front.x(t) - c.x(t)))))
                if hurt:
                    hand = lambda q, front=front: front.at(q, False)[NECK] + [-side * 14 * front.k, -14 * front.k]
                    start = next((q for q in np.arange(t, t + n, 2) if abs(front.x(t) + side * 1500 * (q - t) / n - c.x(t) - (far - c.x(t)) * (q - t) / n) < 150 * c.k), t + n)
                    c.reach.append((start, t + n, "L", hand))
            c.face.append((t, side))
            c.play(t, *WALK_CYCLE, 1.3, "loop", 6)
            c.move(t, t + n, far, "w")
            self._steps(t + 5 * k, t + n, 110 * c.k ** .5 / WALK, float(np.clip(c.x(t) / 1500, -.4, .4)))
        self.S.cams.pop()  # máy ở gần, đi theo họ một quãng rồi để họ bước khỏi khung
        view, mid = camera.two(crew[0], crew[-1], t), (crew[0].x(t) + crew[-1].x(t)) / 2
        x0, y0, z0 = view(t)
        z0 = min(z0 * .8, 1.35)
        y0 = 172 + (y0 - 172) * .4
        self._cam(t, "cat", lambda q: (mid + side * 60 + .45 * ((crew[0].x(q) + crew[-1].x(q)) / 2 - mid), y0, z0))
        return t + n

    # ── Đánh nhau ───────────────────────────────────────────────────────────
    def _clash(self, t, a, v, lock=False):
        """Hai binh khí chạm nhau ở t. lock: ghì nhau, quay chậm, cắt vào cận cảnh lưỡi kiếm rồi mắt từng người, sau đó cả hai bật ra. Trả về lúc xong."""
        S = self.S
        self._face(a, v, t - 12)
        self._face(v, a, t - 12)
        d, k = a.f(t), (a.k + v.k) / 2
        up, on, off = CLASH[0] if lock else self.rng.choice(CLASH)
        wide = 208 * k
        mid = float(np.clip(v.x(t - 9) - d * wide / 2, self.limit[0] + 150, self.limit[1] - 150))
        out = t + (9 if lock else 5)
        for c, side, g in ((a, -d, on), (v, d, off)):
            c.move(t - 9, t, mid + side * wide / 2, "in" if c is a else "s")
            c.act(t - 9, ("guard", 0), ("press", 9), bl=4)
        M = np.array([mid, (a.at(t, False)[NECK, 1] + v.at(t, False)[NECK, 1]) / 2 + up * k])
        for c, (at, wind) in ((a, on), (v, off)):
            c.cross.append((t - 10, t, out, M, at, wind, 92 * k))
        S.HIT.append((t, "miss", a, v, RH))
        S.sfx += [(t, "clang", 1. if lock else .85, 0)]
        S.shk.append((t, 14 if lock else 8))
        S.stop.append((t, 1))
        S.post.append(_spark(t, M[0], M[1], (170, 230, 255), 46 if lock else 22))
        for c, side in ((a, -d), (v, d)):  # bật ra
            c.move(out, out + 10, c.x(out) + side * ((-40 if c is a else 110) if lock else 4), "out")  # chỉ người bị đẩy mới lùi, người kia dấn theo
            c.act(out, ("press", 0), ("guard", 9), bl=4)
        if not lock:
            return out + 10
        S.dim.append((t - 3, out, .22))
        S.post.append(_grind(t, out, M))
        S.sfx += [(t - 7, "swoosh", .7, 0), (t + 4, "heart", .8, 0), (t + 9, "clang", .35, 0), (out, "clang", .9, 0), (out, "swoosh", .8, 0)]
        S.shk.append((out, 16))
        S.post.append(_spark(out, M[0], M[1], (170, 230, 255), 34))
        tight = 2.5 if TALL else 3.1
        self._cam(t - 6, .2, lambda q: (M[0], M[1] - 40, 1.7 if TALL else 1.9))
        self._cam(t + .5, "cat", lambda q: (M[0] + 1.2 * (q - t), M[1] - 4, tight + .05 * (q - t)))
        for n, c in enumerate((a, v)):  # mắt từng người qua lưỡi kiếm đang gác
            self._cam(t + 6 + 5.5 * n, "cat", lambda q, c=c, n=n: (c.x(q) + c.f(q) * 46 * c.k, c.at(q)[HEAD][1] - 6, tight + .15 + .03 * (q - t)))
        S.roll += [(t + .5, t + 6, 5 * d), (t + 6, t + 11.5, -6 * d), (t + 11.5, out, 6 * d)]
        self._cam_fight(out, a, v, True)
        return out + 10

    def _bout(self, t, a, v, beats, glide=0., room=None, air=False, first=None):
        """Áp sát đánh liền một mạch: chém, đỡ, phản đòn, ép lùi từng bước. Khoảng cách chỉ mở ra khi có người bị xô hay phải hụp né, và người kia dấn theo ngay. Trả về lúc xong."""
        S, rng, d, k = self.S, self.rng, a.f(t), (a.k + v.k) / 2
        side, wide = {a: -d, v: d}, 196 * k
        lo, hi = room or (self.limit[0] + 150, self.limit[1] - 150)
        mid = float(np.clip((a.x(t) + v.x(t)) / 2, lo, hi))
        hitter, streak, old = first or v, 0, -1
        before, tc, view = t, t + 10, True
        for c in (a, v):
            c.hot.append((t, t + beats * 18 + 30))
        for i in range(beats):
            other = v if hitter is a else a
            low = old = rng.choice([n for n in range(len(CLASH)) if n != old])
            up, on, off = CLASH[low]
            trick = None if air or i in (0, beats - 1) else ({1: "slip", 3: "shove", 5: "slip", 7: "shove"} if beats > 6 and len(self.on) == 2 else {1: "duck", 3: "shove", 6: "duck"}).get(i)
            mid = float(np.clip(mid - side[hitter] * rng.uniform(36, 62) + glide, lo, hi))  # người ra đòn ép tới, người đỡ lùi
            start = before + (0 if i == 0 else 3)
            for c in (hitter, other):
                c.move(start, tc, mid + side[c] * wide / 2, "s")
            if trick in ("duck", "slip"):  # chém ngang đầu, người kia hụp xuống cho lưỡi lướt qua rồi phản đòn liền
                hitter.act(start, ("press", 4), ("lunge", tc - start - 2), bl=4)
                other.act(start, ("perch", tc - start - 2), ("perch", 3), ("guard", 6), bl=4)
                M = np.array([mid + side[other] * 40, hitter.at(tc, False)[NECK, 1] + 44 * k])
                hitter.cross.append((start, tc, tc + 3, M, -14, 112, 92 * k))
                S.HIT.append((tc, "miss", hitter, other, RH))
                S.sfx += [(tc - 4, "swoosh", 1., 0), (tc - 3, "cloth", .6, 0)]
                S.gh.append((other, tc - 6, tc + 2, (190, 214, 240)))
                before, tc, hitter, streak = tc, tc + 11, other, 0
                if trick == "slip":  # hụp rồi luồn qua dưới tay, đổi bên: hai người xoay vòng chứ không đứng chôn chân
                    g = before - 3
                    side = {c: -way for c, way in side.items()}
                    other.move(g, g + 9, mid + side[other] * wide / 2, "s")
                    (v if other is a else a).move(g + 2, g + 11, mid - side[other] * wide / 2, "s")
                    for c, when in ((other, g + 8), (a if other is v else v, g + 7)):
                        c.face.append((when, -side[c]))
                        c.face.sort(key=lambda x: x[0])
                    S.sfx.append((g + 3, "swoosh", .8, 0))
                    before, tc = g + 10, g + 22
                continue
            deep = up < -40
            hitter.act(start, ("press", 4), ("lunge" if deep or i % 3 == 1 else "press", tc - start - 3), bl=4)
            other.act(start, ("guard", 4), ("sag" if deep else "guard", tc - start - 3), bl=4)
            M = np.array([mid, (a.at(tc, False)[NECK, 1] + v.at(tc, False)[NECK, 1]) / 2 + up * k])
            hold = 11 if trick == "shove" else 3
            for c, (at, wind) in ((hitter, on), (other, off)):
                c.cross.append((start, tc, tc + hold, M, at, wind, 92 * k))
            S.HIT.append((tc, "miss", hitter, other, RH))
            S.sfx += [(tc, "clang", rng.uniform(.68, .9), 0), (tc - 5, "swoosh", .4, 0)] + ([(tc - 3, "step", .5, 0)] if not air else [])
            S.shk.append((tc, 6))
            S.stop.append((tc, 1 if i % 3 == 0 else 0))
            S.post.append(_spark(tc, M[0], M[1], (170, 230, 255), 24))
            if trick == "shove":  # ghì kiếm rồi đạp bật ra: người bị đạp loạng choạng lùi, người kia đuổi sát theo
                g = tc + hold
                far = float(np.clip(other.x(g) + side[other] * 135, lo - 100, hi + 100))
                hitter.move(g - 7, g, hitter.x(g - 7) - side[hitter] * 26, "s")
                S.hit(g, "punch", hitter, other, RF, 12, 9)
                S.sfx.append((g, "hit", .7, 0))
                S.dust.append((g + 4, other.x(g) + side[other] * 30, 8, 80, 26, side[other] * 60))
                hitter.act(g - 8, ("tall", 3), ("kick", 4), ("kick", 4), ("press", 7), bl=3)
                other.act(g, ("hit", 3), ("sag", 7), ("guard", 6), bl=3)
                other.move(g, g + 10, far, "out")
                self._smash_by(other, g, g + 10, side[other])
                mid = float(np.clip(far - side[other] * wide / 2, lo, hi))
                hitter.move(g + 5, g + 17, mid + side[hitter] * wide / 2, "s")
                before, tc, streak = g + 11, g + 23, 0
                continue
            streak += 1
            if streak >= rng.choice((2, 2, 3)):  # giành thế: người vừa đỡ đánh trả ngay
                hitter, streak = other, 0
            if not air and i % 4 == 3 and view:  # lách máy sát vào vài nhịp rồi lùi ra
                self._cam(tc + 1, "cat", lambda q, z=tc: ((a.x(q) + v.x(q)) / 2, 185, (1.62 if TALL else 1.9) + .008 * (q - z)))
                S.roll.append((tc + 1, tc + 21, 4 * d))
                self._cam_fight(tc + 21, a, v, True)
            before, tc = tc, tc + (10 if air else rng.choice((9, 10, 12)))
        for c in (a, v):
            c.act(before + 4, ("press", 0), ("guard", 9), bl=5)
        return before + 5

    def _smash_by(self, c, t0, t1, way, kind=None):
        """Người bị đánh văng trúng đồ đạc: đặt sẵn món đồ đúng chỗ đó từ đầu cảnh (đứng yên), người chạm tới thì vỡ."""
        S = self.S
        here = base(S.nen) if S.nen else ""
        if S.arenas and S.arenas[-1]["t0"] <= t0 < S.arenas[-1]["t1"]:
            return
        kinds = things.PLACES.get(self.scene.get("background") if self.scene.get("background") in things.PLACES else here)
        spot = self.scene.get("spot")
        if spot is not None and "deep" in S.art:  # kịch bản đã nói rõ nơi này có đồ gì
            kinds = [k for k in spot.get("things") or () if k in things.TALL]
            kind = kind if kind in kinds else None
        if not kinds:
            return
        x0, x1 = c.x(t0), c.x(t1)
        x = x0 + (x1 - x0) * .72 + way * 40
        if any(abs(x - p["x"]) < 190 for p in S.props):
            return
        hit = next((q for q in np.arange(t0, t1 + 1, .5) if (c.x(q) + way * 45 - x) * way >= 0), t1)
        kind = kind or kinds[len(S.props) % len(kinds)]
        S.props.append({"x": float(x), "kind": kind, "t": float(hit), "way": way, "seed": len(S.props) * 7 + 3})
        S.sfx += [(hit, "smash_jar" if kind == "jar" else "smash_wood", 1., 0)]
        S.shk.append((hit, 14))
        S.dust.append((hit + 1, x, 14, 130, 40, way * 60))

    def _aloft(self, t, a, v, beats=4, again=False):
        """Cả hai nhún người vút lên ngang ngọn cây, quấn lấy nhau giữa trời; người thua bị đạp rơi xuống rồi lãnh chiêu quyết định từ trên giáng xuống. Trả về lúc người thua văng xuống đất."""
        S, high = self.S, 330 if TALL else 270
        up, on, n = t + 6, t + 24, 14
        both = self.weapons.get(a.id) in BLADES and self.weapons.get(v.id) in BLADES
        for c, o in ((a, v), (v, a)):
            self._face(c, o, t - 4)
            d = c.f(t)
            c.act(t - 2, ("guard", 0), ("sag", 7), ("guard", 9), bl=5)
            c.move(up, on - 10, c.x(up) - d * 70, "out")
            c.fly += [(up, up + n, 0, high, "out"), (up + n, 1e9, high, high, "s")]
            S.gh.append((c, up, up + n, (190, 214, 240)))
            S.dust.append((up, c.x(up), 12, 120, 34, 0))
        S.sfx += [(up, "cloth", .9, 0), (up + 1, "swoosh", 1., 0)]
        self._cam(t - 2, .2, self._cam_pair(a, v))
        first = len(S.HIT)
        if both:  # lơ lửng mà vẫn quấn lấy nhau, không chạm một cái rồi dạt ra
            off = self._bout(on - 10, a, v, beats, air=True) + 2
        else:
            for k in range(beats - 1):
                self._attack(on + 19 * k, *((v, a) if k % 2 == 0 else (a, v)), "block")
            off = on + 19 * (beats - 1)
        for c in (a, v):
            c.fly[-1] = (up + n, off, high, high, "s")
            c.hot.append((t - 4, off + 60))
        a.fly.append((off, off + 16, high, 260, "s"))
        a.air.append((up + 2, off + 16))
        v.air.append((up + 2, off))
        S.roll.append((on, S.HIT[-1][0] if len(S.HIT) > first else off, 4 * a.f(t)))
        down = duels.knock_down_from(self, off, a, v, high)
        return duels.verdict(self, down + 5, a, v, 260, again)

    def _arena(self, t, a, v, kd, again=False):
        """Cả hai vút lên, sang hẳn ngọn trúc, mỏm đá, mặt nước hay nóc nhà mà đánh, phân thắng bại ngay ở đó. Trả về lúc người thua rơi xuống đất."""
        S, d, perch = self.S, a.f(t), kd in arenas.PERCH
        mid = (a.x(t) + v.x(t)) / 2
        home = {a: mid - d * max(150, abs(a.x(t) - mid)), v: mid + d * max(150, abs(v.x(t) - mid))}
        far = 175 if perch else (300 if TALL else 380)
        up, t0 = t + 7, t + 21
        both = self.weapons.get(a.id) in BLADES and self.weapons.get(v.id) in BLADES
        spots, splash = [], []
        for c, o in ((a, v), (v, a)):  # nhún người bay vút khỏi khung hình
            self._face(c, o, t - 4)
            c.act(t - 2, ("guard", 0), ("perch", 8), ("tall", 6), bl=5)
            c.move(up - 3, t0 - 1, home[c], "out")  # tách ra ngay lúc bật lên, không chồng lên nhau
            c.fly += [(up, t0, 0, 950, "in")]
            c.air.append((up + 2, t0))
            S.gh.append((c, up, t0, (190, 214, 240)))
            S.dust.append((up, c.x(up), 12, 130, 36, 0))
        S.sfx += [(up, "cloth", 1., 0), (up + 1, "swoosh", 1., 0)]
        self._cam(up - 1, .2, lambda q, m=mid: (m, 165 + 620 * float(ss((q - up) / 13)), .95))
        S.flash.append((t0 - 1, 6, (235, 244, 250)))
        side = {a: -d, v: d}
        for c in (a, v):  # hiện ra giữa trời, đáp xuống chỗ đặt chân
            x, land = mid + side[c] * far, t0 + (15 if c is a else 19)
            c.move(t0, t0 + .01, x - side[c] * -60, "")
            c.move(t0 + .02, land, x, "out")
            c.fly += [(t0, land, 420, 0, "in")]
            c.air.append((t0 - 1, land - 3))
            c.act(t0, ("tall", 0), ("perch", land - t0 + 3), ("crane" if perch else "guard", 10), bl=1)
            c.hot.append((t - 4, t0 + 400))
            c.mute.append((t - 4, land + 8))
            spots.append((mid + side[c] * 128, c))
            splash.append((land, x, .8))
            S.sfx.append((land, "splash" if kd == "water" else "cloth" if kd in ("tips", "crowns") else "step", .7, 0))
        still = t0 + 21  # vừa đặt chân xuống là lao vào nhau ngay
        self._cam(t0, "cat", lambda q: (mid + 14 * (q - t0) / 40, 210 if perch else 190, (.92 if TALL else .95) + .0016 * (q - t0)))
        if perch:
            spots.append((mid, a))
        close = still + 13  # một lần áp sát rồi quấn lấy nhau cho tới đòn cuối
        for c in (a, v):
            c.act(still, ("crane" if perch else "guard", 0), ("lunge", 7), ("press", 6), bl=4)
            c.move(still + 2, close, mid + side[c] * 98, "in")
        S.sfx.append((still + 3, "swoosh", .8, 0))
        self._cam(still + 4, .16, self._cam_pair(a, v))
        first, count = len(S.HIT), 5
        if both:
            h = self._bout(close - 9, a, v, count, glide=0 if perch else 26 * d, room=(mid - 70, mid + 70) if perch else None)
            h = self._clash(h + 6, a, v, True)
        else:
            for k in range(5):
                self._attack(close + 6 + 18 * k, *((v, a) if k % 2 == 0 else (a, v)), "block" if k % 2 == 0 else "dodge")
            h = close + 100
        for g in S.HIT[first:]:  # mỗi lần chạm binh khí thì nước bắn, lá rung dưới chân
            for c in (a, v):
                splash.append((g[0], c.x(g[0]), .7))
            if kd == "water":
                S.sfx.append((g[0] + 1, "splash", .3, 0))
        for c in (a, v):
            c.mute.append((h + 2, h + 6))
        g = h + 3  # đạp bật ra rồi vút lên cao hơn hẳn: chiêu quyết định tung ngay trên không
        S.hit(g, "punch", a, v, RF, 14, 10)
        a.act(g - 6, ("tall", 2), ("kick", 4), ("kick", 4), ("tall", 6), bl=3)
        v.act(g, ("hit", 3), ("sag", 8), ("guard", 9), bl=3)
        v.move(g, g + 10, mid + side[v] * (150 if perch else 270), "out")
        a.move(g + 3, g + 18, mid + side[a] * 320, "out")
        a.fly.append((g + 3, g + 18, 0, 230, "out"))
        S.gh.append((a, g + 3, g + 18, (190, 214, 240)))
        S.sfx += [(g, "hit", .8, 0), (g + 3, "cloth", 1., 0), (g + 4, "swoosh", 1., 0)]
        splash.append((g + 3, a.x(g), .9))
        self._cam(g, .16, self._cam_pair(a, v))
        fell = duels.verdict(self, g + 18, a, v, 230, again, {"home": home, "kind": kd})
        for c in (a, v):
            c.hot = [(x, min(y, fell + 60)) for x, y in c.hot]
            c.mute.append((fell - 11, fell + 8))
        S.arenas.append({"t0": t0, "t1": fell - 10, "kind": kd, "who": [a, v], "spots": spots, "splash": splash})
        return fell

    @staticmethod
    def _cam_pair(a, v):
        """Bám theo hai người cả ngang lẫn cao."""
        def view(q):
            lift = min(a.at(q, False)[HIP, 1], v.at(q, False)[HIP, 1]) - 130
            gap = abs(a.x(q) - v.x(q))
            return (a.x(q) + v.x(q)) / 2, 165 + max(0, lift) * .86, float(np.clip(860 / (gap + 360), .6, 1.5) if TALL else np.clip(1150 / (gap + 460), .75, 1.45))
        return view

    def _attack(self, t, a, v, result, big=False):
        S, rng = self.S, self.rng
        blade = self.weapons.get(a.id) in BLADES
        if result == "block" and blade and self.weapons.get(v.id) in BLADES and not tactics.reach(self.weapons.get(a.id)) and rng.random() < .35:
            return self._clash(t, a, v)
        if tactics.attack(self, t, a, v, result, big):
            return
        self._face(a, v, t - 12)
        self._face(v, a, t - 11)
        if result == "dodge":
            v.play(t - 7, "77_09", 55, 64, 1.4, bl=4)
            v.move(t - 7, t + 4, v.x(t) + a.f(t) * 60, "out")
        elif result == "block":
            v.play(t - 6, "02_09", 60, 72, 1.3, bl=4)
        if blade and not big:
            c, x, i, y = rng.choice(SLASH)
            self._strike(t, a, v, c, x, i, y, 1.6, RH, gap=20 if result == "hit" else 50)
            joint, kind = RH, "slash"
        else:
            c, x, i, y, tgt = rng.choice(KICK if big or rng.random() < .4 else PUNCH)
            joint, kind = (RF, "kick") if c.startswith("135") else (RH, "punch")
            self._strike(t, a, v, c, x, i, y, 1.35, joint, gap=-4 if result == "hit" else 24, tgt=tgt)
        if result == "hit":
            S.hit(t, kind, a, v, joint, 42 if big else 26, 26 if big else 16)
            self._hurt(v.id, 1 if v is self.loser else 0, t, a.f(t), (16 if big else 9) if kind == "slash" else 5 if big else 0)
            back = a.f(t) * (400 if big else 76)
            v.play(t - 1, "02_08", 60, 84, 1.0, bl=3)
            if big:
                v.play(t + 3, "02_09", 160, 178, 1.1, bl=7)
                v.yk.append((t, t + 14, 45))
                S.dust.append((t + 11, v.x(t) + back * .9, 12, 90, 38, a.f(t) * 100))
            v.move(t, t + (22 if big else 9), self._held(v, t, max(self.limit[0], min(self.limit[1], v.x(t) + back))), "out")
        else:
            S.HIT.append((t, "miss", a, v, joint))
            if result == "block":
                p = (a.at(t)[RH] + v.at(t)[RH]) / 2
                S.sfx.append((t, "clang", .85, 0))
                S.shk.append((t, 9))
                S.stop.append((t, 1))
                S.post.append(_spark(t, p[0], p[1], (170, 230, 255)))

    def do_fight(self, b):
        a, v = self._pair(b)  # a = người thắng hiệp này
        if a is None:
            return
        if acted.duel_fits(self, b, a, v):
            return acted.fight(self, b, a, v)
        t0, whole = self._past(a, v, self.t), self.limit
        self.limit = duels.fence(self, t0, a, v)
        try:
            self._duel(b, a, v, t0)
        finally:
            self.limit = whole

    def _duel(self, b, a, v, t0):
        S, rng = self.S, self.rng
        self._bars(0)
        self._cam_wide(t0, True)
        for c, o in ((a, v), (v, a)):
            c.eye.append((t0, "angry"))
            self._face(c, o, t0)
        self.loser = v
        self._clear(t0, a, v)
        gap = v.x(t0) - a.x(t0)
        afar = max(tactics.reach(self.weapons.get(c.id)) for c in (a, v))  # có người đánh xa thì không ai vội áp sát
        lofty = self.genre_id in (None, "wuxia", "fairy") and base(S.nen) not in INSIDE and not afar
        way, again, fell = duels.shape(self.fights, lofty, bool(afar)), bool(b.get("again")), 0
        self.fights += 1
        play = _skill(b, self.weapons, self.log)
        self.log.append(play)
        self.lofty, way = lofty, play or way
        mid, half = (a.x(t0) + v.x(t0)) / 2, (230 if way in ("meteor", "cross") else max(125, afar / 2)) * np.sign(gap or 1)
        mid = float(np.clip(mid, self.limit[0] + abs(half), self.limit[1] - abs(half)))
        if play in staging.STEADY:  # người mạnh hơn, người đang che chở thì đứng yên, đối thủ tự lao tới
            half *= 2.4
            mid = a.x(t0) + half
        far = max(abs(mid - half - a.x(t0)), abs(mid + half - v.x(t0)))
        glide = self.genre_id in COURTLY
        n = float(np.clip(far / 26, 10, 20) if glide else np.clip(far / 13, 8, 34))
        for c in ((v,) if play in staging.STEADY else (a, v)):
            if glide:  # lao vào trận bằng khinh công
                self._soar(c, t0 + 4, t0 + 4 + n, 110 if far > 160 and base(S.nen) not in INSIDE else 0)
            else:
                c.play(t0 + 4, *RUN_CYCLE, 1.35, "loop", 6)
        a.move(t0 + 4, t0 + 4 + n, mid - half, "g")
        v.move(t0 + 4, t0 + 4 + n, mid + half, "g")
        if not glide:
            self._steps(t0 + 4, t0 + 4 + n, 7)
        self._cam_fight(t0 + 4 + n * .6, a, v, False)
        go = t0 + 4 + n  # chạy tới nơi là ra đòn luôn, kiếm đã tuốt trong lúc chạy
        t, rounds = go + 12, (8 if afar else 10) if b.get("length") == "long" else 4 if afar else 5
        both = self.weapons.get(a.id) in BLADES and self.weapons.get(v.id) in BLADES and not afar
        long = rounds > 6
        if play:
            end, fell = staging.PLAY[play](self, go, a, v, long, again)
        elif way in ("meteor", "cross"):
            t = duels.passes(self, go, a, v, 4 if long and way == "cross" else 2)
        if way == "meteor":  # lướt qua nhau hai lượt, (trận dài thì áp sát thêm một hồi,) rồi một người vút lên giáng chiêu xuống
            if long and both:
                t = self._bout(t, a, v, 6) + 4
            t = duels.leap(self, t, a, v, 250)
            fell = duels.verdict(self, t, a, v, 250, again)
        elif way == "soar":
            fell = self._aloft(go, a, v, 8 if long else 5, again)
        elif way == "summit":
            if both:
                t = self._bout(go, a, v, 7 if long else 3)
            else:
                for k in range(3 if long else 1):
                    self._attack(t, *((v, a) if k % 2 == 0 else (a, v)), rng.choice(("dodge", "block" if both else "dodge")))
                    t += 17
            ring = arenas.kind(self.scene.get("background") or "sunset", S.art, (self.scene.get("spot") or {}).get("floor")) if not S.arenas else None  # mỗi cảnh một lần, lần sau nhún lên tại chỗ
            fell = self._arena(t + 6, a, v, ring, again) if ring else self._aloft(t + 6, a, v, 4, again)
        elif both and not play:  # hai người cùng cầm gươm đao: quấn lấy nhau từ đầu tới cuối
            t = self._bout(go if way == "ground" else t, a, v, (12 if long else 7) if way == "ground" else 4, first=v if way == "ground" else a)
            t = self._clash(t + 6, a, v, True) + 11
        if fell:
            for c in (a, v):
                self._ready(c, t0 + 2, fell + 40)
                c.eye.append((fell + 40, "normal"))
            end = duels.rise_up(self, fell, v, bool(b.get("kneels")))
            self._idle(a.id, fell + 40, 12)
            if not b.get("kneels"):
                self._idle(v.id, end, 10)
            duels.give_way(self, t0, end, a, v)
            self.last_speaker, self.t = None, end + 2
            return
        for k in range(rounds) if play else range(rounds - 1 if both else 0, rounds):
            if play:  # đã diễn trọn theo tình thế
                t = end - 26
                break
            last = k == rounds - 1
            hitter, other = (a, v) if last or k == rounds - 2 else rng.choice([(a, v), (v, a)]) if k else (v, a)
            if last or k == rounds - 2:
                result = "hit"
            else:
                result = rng.choice(["dodge", "block" if both or afar else "dodge", "hit"])
            kd = self.weapons.get(hitter.id)
            if afar:
                far = tactics.reach(kd) > 0
                if far:
                    t = tactics.back_off(self, t - 8, hitter, other) + tactics.lead(kd)
                elif abs(hitter.x(t) - other.x(t)) > 330:  # người đánh gần phải lao vào
                    if glide:
                        self._soar(hitter, t - 8, t + 12, 0)
                    else:
                        hitter.play(t - 8, *RUN_CYCLE, 1.35, "loop", 5)
                    hitter.move(t - 8, t + 12, other.x(t) - hitter.f(t) * 290, "g")
                    t += 28
                if result == "block" and not far and tactics.reach(self.weapons.get(other.id)) == 0 and self.weapons.get(other.id) not in BLADES:
                    result = "dodge"
                self._cam_fight(t - 20, hitter, other, False)
            elif kd in tactics.STYLE or kd in tactics.wield.MOVES:
                t += tactics.lead(kd) - 14
            self._attack(t, hitter, other, result, big=last)
            if last:
                self._cam(t - 7, "cat", lambda q, t=t: ((a.x(t) + v.x(t)) / 2 if not afar else v.x(t) - 60 * a.f(t), 175 * v.k, (1.9 if TALL else 2.2) + .02 * (q - t)))
                S.roll.append((t - 7, t + 5, -5 * a.f(t)))
                self._cam_fight(t + 5, a, v, True)
                self._smash_by(v, t, t + 22, a.f(t), "table")
            t += 17 if result == "hit" else 15
        end = t + 26
        for c in (a, v):
            self._ready(c, t0 + 2, end)
            c.eye.append((end, "normal"))
            self._idle(c.id, end - 6 if c is v else t + 4, 12)
            self._face(c, v if c is a else a, end - 4)
        duels.give_way(self, t0, end, a, v)
        self.last_speaker = None
        self.t = end + 6

    # ── Bắn súng ────────────────────────────────────────────────────────────
    def do_shoot(self, b):
        a, v = self._pair(b)
        if a is None:
            return
        S, t, borrowed = self.S, self._past(a, v, self.t), None
        self._bars(0)
        self._face(a, v, t)
        self._face(v, a, t)
        old = self.weapons.get(a.id)
        if abs(a.x(t) - v.x(t)) < 560:  # đứng gần quá thì lộn ra xa
            self._cam_fight(t, a, v)
            x = a.x(t) - a.f(t) * 620
            if not self.limit[0] <= x <= self.limit[1]:
                x = max(self.limit[0], min(self.limit[1], x))
            a.play(t, "87_03", 31, 56, .95, bl=5)
            a.move(t, t + 28, x, "out")
            a.yk.append((t + 3, t + 26, 90))
            S.sfx += [(t + 4, "swoosh", .7, 0), (t + 27, "fall", .4, 0)]
            t += 34
        self._idle(a.id, t, 6)
        if self.weapons.get(a.id) not in BLADES:
            a.play(t, "111_19", 120, 150, .3, "pp", 6)
        if old not in arms.SHOOTS and self.genre_id in ("wuxia", "fairy"):  # thời kiếm khách làm gì có súng: phóng phi đao giấu trong tay áo
            old_, old = old, "knives"
            a.wpn.append((t + 6, "knives"))
            if not self._armed(a.id):
                a.drawn.append([t + 6, 1e9, True])
                borrowed = a.drawn[-1]
        else:
            old_ = old
        own = old in arms.SHOOTS  # cung, ám khí, pháp bảo thì dùng chính món đó; còn lại rút súng
        bow = own and arms.ARMS[old].use == "bow"
        if own:
            S.sfx += [(t + 6, "cloth", .8, 0), (t + 20, "cloth", .6, 0)]
        else:
            a.wpn.append((t + 6, "guns"))
            S.flash.append((t + 6, 3, (255, 170, 90)))
            S.sfx += [(t + 6, "cock", .9, 0), (t + 20, "cock", .9, 0)]
        self._cam_close(t, a, 1.75)
        a.eye.append((t, "angry"))
        chest = lambda q: v.at(q)[NECK] + [0, -10]
        a.aim(t + 10, 1e9, "R", chest)
        if bow:  # tay kia kéo dây cung ra sau
            a.aim(t + 16, 1e9, "L", lambda q: a.goc(q)[NECK] + [-a.f(q) * 80, -6])
        else:
            a.aim(t + 16, 1e9, "L", lambda q: chest(q) + [0, 26])
        aims = a.aims[-2:]
        shots = int(np.clip(b.get("shots") or 5, 1, 10))
        result = b.get("result") or "miss"
        blade = self.weapons.get(v.id) in BLADES
        self._cam_wide(t + 36, True, .05)
        t0, x0 = t + 54, v.x(t)
        toward = 1 if a.x(t) > x0 else -1
        v.eye.append((t + 30, "angry"))
        fire: list[tuple] = []
        for k in range(shots):
            ta = t0 + k * 14
            fatal = result == "hit" and k == shots - 1
            if fatal:
                fire.append((ta, v.at(ta)[CHEST], "im"))
            elif blade:
                c, x, i, y = SLASH[k % 3]
                v.play(ta - (i - x) / 1.75, c, x, y, 1.75, bl=3)
                v.move(ta - 8, ta + 3, x0 + toward * 32 * (k + 1), "s")
                S.sfx.append((ta, "clang" if k % 2 else "slash", .75, 0))
                fire.append((ta, None, "cat" if k % 2 else "bat"))
            else:
                if k % 3 == 0:
                    v.play(ta - 9, "90_34", 80, 128, 1.9, bl=3)
                    x0 -= toward * 150
                    v.move(ta - 9, ta + 14, max(self.limit[0], min(self.limit[1], x0)), "out")
                    S.sfx.append((ta - 8, "cloth", .6, 0))
                elif k % 3 == 2:
                    v.play(ta - 8, "77_09", 55, 64, 1.3, bl=4)
                fire.append((ta, [v.x(ta) + toward * (60 + 40 * (k % 3)), 8], "dat"))
        self._ready(v, t, t0 + shots * 14 + 8)
        for k, (ta, tgt, out) in enumerate(fire):
            if tgt is None:
                tgt = [v.x(ta) + toward * 98, 178 * v.k + (12 if k % 2 else -10)]
            S.ban(ta, a, "R" if own else "RL"[k % 2], tgt, out, 78)
        end = t0 + (shots - 1) * 14 + 16
        for am in aims:
            am[1] = end + 4
        if result == "hit":
            ta = fire[-1][0]
            S.HIT.append((ta, "slash", a, v, RH))
            S.stop.append((ta, 2))
            S.shk.append((ta, 22))
            self._knock_down(v, ta, toward)
            self._hurt(v.id, 2, ta, -toward, 22, 1)
            self.late[v.id] = ta + 50
            end = ta + 40
        else:
            self._idle(v.id, end - 4, 10)
        a.wpn.append((end + 10, self._weapon_key(old_)))
        if borrowed:
            borrowed[1] = end + 10
        for c in (a, v):
            c.eye.append((end, "normal"))
        self._idle(a.id, end + 8, 10)
        self.last_speaker = None
        self.t = end + 12

    def _knock_down(self, v, t, toward, far=280):
        S = self.S
        v.act(t, ("hit", 3), ("thrown", 11), ("land", 12), ("back", 7), bl=3)
        v.prone = False
        x = self._held(v, t, max(self.limit[0], min(self.limit[1], v.x(t) - toward * far)))
        v.face.append((t, toward))
        v.face.sort(key=lambda k: k[0])
        v.move(t, t + 30, x, "out")
        v.yk.append((t, t + 24, 50))
        S.dust.append((t + 26, x, 20, 170, 50, 0))
        S.sfx += [(t, "hit", .9, 0), (t + 26, "fall", 1., 0)]
        v.eye.append((t + 18, "closed"))
        v.eye.append((t + 46, "normal"))
        self.state[v.id] = "down"

    # ── Tung chiêu ──────────────────────────────────────────────────────────
    def do_pet(self, b):
        """Thú cưng tung chiêu: đánh địch, che chắn cho chủ hoặc chữa thương. Chủ đang quỳ hay gục vẫn được."""
        o = self.on.get(b.get("who")) or self._need(b.get("who"))
        if o is None:
            return
        self.peak = self.t + 30
        form = o.look["tricks"].get(b.get("form")) or next(iter(o.look["tricks"].values()), None) or {**elements.make("light"), "blade": False}
        other = b.get("target") if b.get("target") in self.cast and b.get("target") != o.id else None
        if not b.get("result"):
            return self._pet_heal(o, self.on.get(other) or self._need(other) if other else o, form)
        other = other or self._other(o.id)
        if other and b["result"] == "block":
            self.ward = (o, form)
            self.do_special({"type": "special", "who": other, "target": o.id, "result": "block"})
            self.ward = None
        elif other:
            self._pet_strike(o, self._need(other), form)

    def _pet_strike(self, o, v, form):
        S, t, up = self.S, self.t, self.state[o.id] == "stand"
        self._bars(0)
        if up:
            self._face(o, v, t)
        self._face(v, o, t)
        d = 1 if v.x(t) >= o.x(t) else -1
        room = 560 if TALL else 680
        if abs(v.x(t) - o.x(t)) < room - 40:
            v.move(t, t + 16, max(self.limit[0], min(self.limit[1], o.x(t) + d * room)), "out")
            v.act(t, ("stand", 0), ("guard", 12), bl=8)
            S.sfx.append((t + 8, "step", .5, 0))
        c0 = t + 8
        c1, c2 = moves.times(form["move"], c0)
        way = o.look["mate"].get("way", "fly")
        m = pets.Mate(o, (o.x(t) + d * 92, 0. if way == "run" else 268.), d, t, c1, c2, form["col"])
        if up:  # chủ chỉ tay ra lệnh
            o.aim(t + 4, c1 + 12, "R", lambda q: v.goc(min(q, c2))[CHEST])
        o.eye += [(t, "angry"), (c2 + 50, "normal")]
        v.eye.append((t, "wide"))
        S.sfx.append((t, "swoosh", .6, 0))
        self._cast_spell(m, v, form, False, elements.tones(form["col"]), c0, c1, c2, False)
        self._cam(t, "cat", lambda q: (o.x(q) + d * 60, 190, 1.5 if TALL else 1.4))
        self._cam(c1 - 7, "cat", lambda q: self._push([o, v], q, c1, c2))
        S.flash.append((c2 - 2, 8, elements.tones(form["col"])[2][::-1]))
        S.shk.append((c2, 40))
        S.dust.append((c2, v.x(c2), 16, 420, 38, 0))
        self._knock_down(v, c2, -d, 340)
        self._hurt(v.id, 2, c2, d, 40, 1)
        if self.genre.blood:
            S.gush.append((c2, v, d, wounds.color(v.look)))
        self.late[v.id] = c2 + 50
        if form["kind"] == "ice":
            v.ice = [c2 + 30, 1e9]
            S.post.append(vfx.frozen(v, v.ice, .3, False))
        v.eye.append((c2 + 50, "normal"))
        self.last_speaker, self.peak, self.t = None, c1 + 12, c2 + 46

    def _pet_heal(self, o, a, form):
        t = self.t
        d = 1 if a is o or a.x(t) >= o.x(t) else -1
        x = a.x(t) - d * 120
        way = o.look["mate"].get("way", "fly")
        m = pets.Mate(o, (x, 0. if way == "run" else 230.), d, t, t + 20, t + 58, form["col"])
        self.S.post.append(pets.bless(m, a, form["col"]))
        self.S.sfx.append((t, "swoosh", .4, 0))
        self.t, self.peak = t + 16, t + 38
        self.do_heal({"who": a.id})
        self._cams_at(t, a)

    def _cams_at(self, t, a):
        """Máy nhìn cả con thú lẫn người được chữa ngay từ lúc nó lao tới."""
        self.S.cams = [c for c in self.S.cams if c[0] < t]
        self._cam(t, "cat", lambda q: (a.x(q) - 40, 165, 1.55 if TALL else 1.45))

    def do_special(self, b):
        a, v = self._pair(b)
        if a is None:
            return
        if acted.skill_fits(self, b, a, v):
            own = a.look["forms"].get(b.get("form")) or (form_of(a.look, self.weapons[a.id + AWAKE]) if a.id + AWAKE in self.weapons else None)
            return acted.skill(self, b, a, v, own, lambda b: self._special(b, a, v))
        self._special(b, a, v)

    def _special(self, b, a, v):
        blocked = b.get("result") == "block"
        shield = b.get("shield") if not blocked and b.get("shield") in self.cast and b.get("shield") not in (a.id, v.id) else None
        shield = self._need(shield) if shield else None
        S, t = self.S, self._past(a, v, self.t)
        self._bars(0)
        self._face(a, v, t)
        self._face(v, a, t)
        d = a.f(t)
        gap = abs(a.x(t) - v.x(t))
        room = (540 if TALL else 660) + (130 if shield else 0)
        if gap < room - 40:
            v.move(t, t + 16, max(self.limit[0], min(self.limit[1], v.x(t) + d * (room - gap))), "out")
            v.act(t, ("stand", 0), ("guard", 12), bl=8)  # lùi lại thủ thế; chỉ bật ngửa khi chiêu tới nơi
            self._ready(v, t, t + 100)
            S.sfx.append((t + 8, "step", .5, 0))
        t = self._draw_for(a, a.look["forms"].get(b.get("form")), t)
        group = self._clear(t, a, v, bool(b.get("area")) and not blocked)
        fire = self.looks[a.id]["hair"] == "fire"
        own = a.look["forms"].get(b.get("form"))  # chiêu chọn riêng cho bước này, không cần đổi hình thái
        form = own or (form_of(a.look, self.weapons[a.id + AWAKE]) if a.id + AWAKE in self.weapons else None)
        cols = elements.tones(form["col"]) if form else (bgr(226, 60, 30), bgr(255, 170, 40), bgr(255, 250, 214)) if fire else (bgr(40, 130, 240), bgr(120, 220, 255), bgr(255, 255, 255))
        light = cols[2][::-1]
        a.eye.append((t, "angry"))
        v.eye.append((t, "wide"))
        c0 = t + 4
        c1, c2 = moves.times(form["move"] if form else "beam", c0)
        body = v
        high = 0
        if form and form["kind"] in SOARING and form["move"] not in moves.GROUNDED and not shield and self.genre_id in (None, "wuxia", "fairy") and base(S.nen) not in INSIDE:
            high = 215 if TALL else 170  # chiêu gió, sét, ánh sáng: nhún mình lên giữa trời rồi mới tung ra
            a.fly += [(c0 + 1, c0 + 17, 0, high, "out"), (c0 + 17, c2 + 10, high, high * .93, "s"), (c2 + 10, c2 + 24, high * .93, 0, "in")]
            a.air.append((c0 + 3, c2 + 20))
            S.dust += [(c0 + 1, a.x(c0), 12, 150, 38, 0), (c2 + 24, a.x(c0), 12, 130, 34, 0)]
            S.gh.append((a, c0 + 2, c0 + 16, (190, 214, 240)))
            S.sfx += [(c0 + 1, "swoosh", .9, 0), (c0 + 2, "cloth", .8, 0), (c2 + 24, "fall", .4, 0)]
        rise = (lambda q: max(0., a.at(q, False)[HIP, 1] - 150)) if high else (lambda q: 0.)
        if shield:  # lao ra chắn trước mặt đồng đội, dang tay đỡ trọn đòn
            body, spot = shield, v.x(t + 16) - d * 135
            shield.play(c1 - 22, "49_04", 10, 30, 1.6, bl=4)
            shield.move(c1 - 22, c1 - 2, spot, "in")
            shield.face = [k for k in shield.face if k[0] < c1 - 22] + [(c1 - 22, 1 if spot >= shield.x(c1 - 22) else -1), (c1 - 3, -d)]
            self._idle(shield.id, c1 - 2, 5)
            for hand, up in (("L", 34), ("R", -22)):
                shield.aim(c1 - 4, c2, hand, lambda q, s=shield, up=up: s.goc(q)[NECK] + [d * 120, up])
            shield.eye.append((c1 - 22, "angry"))
            S.gh.append((shield, c1 - 22, c1 - 1, (180, 210, 240)))
            S.sfx += [(c1 - 22, "swoosh", 1., 0), (c1 - 21, "cloth", .8, 0)]
        if self.ward:
            keeper, trick = self.ward
            way = keeper.look["mate"].get("way", "fly")
            m = pets.Mate(keeper, (v.x(c1) - d * 70, 0. if way == "run" else 262.), -d, c0, c1, c2, trick["col"])
            S.post.append(pets.ward(m, v, trick["col"]))
            S.sfx += [(c0, "swoosh", .6, 0), (c0 + 12, "cast:light", .6, 0)]
            self.peak = c2
        self._cast_spell(a, body, form, fire, cols, c0, c1, c2, blocked, group)
        self._cam_close(t, a, 1.45, -5)
        if high:
            near = self.S.cams[-1][2]
            self.S.cams[-1] = (*self.S.cams[-1][:2], lambda q: (near(q)[0], near(q)[1] + rise(q) * .9, near(q)[2] * .92))
        people = [a, body, v, *group]
        self._cam(c1 - 7, "cat", lambda q: (lambda k: (k[0], k[1] + rise(q) * .4, k[2] * (.94 if high else 1)))(self._push(people, q, c1, c2)))
        S.flash.append((c2 - 2, 8, light if form else (255, 240, 214) if fire else (220, 240, 255)))
        if not blocked:
            S.shk.append((c2, 40))
            S.dust.append((c2, body.x(c2), 16, 420, 38, 0))  # bụi sát đất; khói lửa của chiêu do vfx lo
            for n, o in enumerate([body, *group]):
                self._knock_down(o, c2 + 2 * n, -d, 90 if shield else 340 + 70 * n)
                self._hurt(o.id, 2, c2 + 2 * n, d, 40, 1)
                if self.genre.blood:  # nổ trúng là máu toé ngay, thấy rõ trên ánh sáng của chiêu
                    S.gush.append((c2 + 2 * n, o, d, wounds.color(o.look)))
                self.late[o.id] = c2 + 50
                if form and form["kind"] == "ice":  # trúng chiêu băng: băng bám chân tới khi đứng dậy được
                    o.ice = [c2 + 30, 1e9]
                    S.post.append(vfx.frozen(o, o.ice, .3, False))
            land, away = body.x(c2) + d * (90 if shield else 340), 0
            for o in sorted(self.on.values(), key=lambda o: abs(o.x(c2) - body.x(c2))):  # người đứng ngoài tầm: bị hất lùi, che mặt, không ngã
                if o not in (a, body, *group) and self.state[o.id] == "stand" and (o.x(c2) - body.x(c2)) * d > 0:
                    back = max((o.x(c2) - body.x(c2)) * d + 80, (land - body.x(c2)) * d + 210 + 170 * away)  # chừa chỗ cho người vừa ngã
                    away += 1
                    o.move(c2 + 2, c2 + 18, max(self.limit[0], min(self.limit[1], body.x(c2) + d * back)), "out")
                    o.hits.append((c2 + 2, 20, 26))
                    o.eye += [(c1, "wide"), (c2 + 50, "normal")]
                    o.aim(c2 - 2, c2 + 22, "L", lambda q, o=o: o.goc(q)[HEAD] + [-d * 50, 0])
        else:
            self._idle(v.id, c2 + 8, 10)
        self._idle(a.id, c2 + 6, 12)
        for c in (a, v):
            c.eye.append((c2 + 50, "normal"))
        self.last_speaker = None
        self.t = c2 + 46

    def _frame_of(self, people, q):
        xs = [p.x(q) for p in people]
        lo, hi = min(xs), max(xs)
        return (lo + hi) / 2, 172, float(np.clip(960 / (hi - lo + 330), .55, 1.35) if TALL else np.clip(1500 / (hi - lo + 560), .72, 1.35))

    def _push(self, people, q, c1, c2):
        """Khung hình lúc chiêu bay: máy sát hơn một chút và đẩy dần vào, trúng đích rồi mới lùi ra. Không ai bị cắt khỏi khung."""
        x, y, z = self._frame_of(people, q)
        xs = [p.x(min(q, c2)) for p in people]
        near = min(1.12 + .002 * (min(q, c2) - c1), W / ((max(xs) - min(xs) + 300) * z))
        u = float(np.clip((q - c2 + 3) / 16, 0, 1))
        u = u * u * (3 - 2 * u)
        return x, y + 14, z * (max(1., near) * (1 - u) + u)

    def _draw_for(self, a, form, t):
        """Chiêu kiếm mà kiếm còn trong vỏ thì rút ra trước đã. Trả về lúc sẵn sàng."""
        if not form or not form.get("blade") or self._armed(a.id):
            return t
        self._ready(a, t, t + 126)
        return t + 16

    def _cast_spell(self, a, v, form, fire, cols, c0, c1, c2, blocked, group=()):
        """Phần tụ lực, tung ra và trúng đích, dùng chung cho đánh người lẫn luyện với đá."""
        S, move = self.S, form["move"] if form else "beam"
        if not isinstance(a, pets.Mate):
            a.act(c0, *stances.keys(stances.pick(a.look, a.id, form, move), c0, c1), bl=6)
            a.hot.append((c0 - 1, c2 + 8))  # đang tung chiêu thì tay theo dáng của chiêu, không về thế cầm lúc nghỉ
        blade = self.weapons.get(getattr(v, "id", None)) in BLADES
        if self.ward:  # thú cưng che cho rồi, chủ chỉ đứng sau màn chắn
            blade = True
        elif blocked and blade:
            v.play(c1 - 5, "02_09", 184, 197, 1.4, bl=4)
            v.play(c1 + 8, "02_09", 195, 196, .02, bl=4)
            self._ready(v, c0, c2 + 10)
        elif blocked and move == "beam" and v.id in self.on:
            v.play(c1 - 4, "87_03", 31, 56, .62, bl=5)
            v.yk.append((c1 - 2, c2 - 8, 250))
        if self.weapons.get(a.id) in ("magic_staff", "moon_staff"):
            a.lifts.append((c0, c2 + 6))
        S.dim.append((c0, c2, .45))
        S.drops.append((c1 - 18, c1, .5))
        if move == "beam":
            kind = form["kind"] if form else "fire" if fire else "light"
            S.shk += [(c1, 18)] + [(c1 + k * 6, 8) for k in range(1, 9)]
            flat = _beam(a, v, c0, c1, c2, cols, blocked and blade, fire, form)
        else:
            moves.prepare(S, a, v, move, form, c0, c1, c2, blocked, a.f(c0 + 1))
            flat, kind = moves.paint(S, move, a, v, form, c0, c1, c2, blocked), form["kind"]
        S.sfx.append((c0, f"skill:{kind}:{move}:{'block' if blocked else 'hit'}:{int(a.f(c0 + 1))}:{c1 - c0:g}:{c2 - c0:g}", 1., 0))
        if not blocked:
            self._wounded(a, [v, *group], move, c1)
        if blocked:
            S.sfx.append((c2 - 1, "clang", .8, 0))
        spell = {"move": move, "a": a, "v": v, "form": form or elements.make(kind, cols[0]), "c0": c0, "c1": c1, "c2": c2, "blocked": blocked, "draw": flat, "middle": getattr(flat, "middle", None),
                 "guard": moves.guard(v, a.f(c0 + 1), c2, form) if blocked and (blade or move != "beam") else lambda f, *_: f}
        S.spells.append(spell)
        if form and hasattr(a, "glows"):
            a.glows.append((c0, c2 + 20, form["col"]))
        S.post.append(lambda f, fx, w, q, i: spell["draw"](f, fx, w, q, i))

    def _wounded(self, a, people, move, c1):
        """Chiêu chạm tới đâu trúng thương tới đó: khựng người, máu bắn, vết thương hiện ngay, không đợi tung xong cả chiêu."""
        for o in people:
            if getattr(o, "id", None) not in self.on:  # tảng đá lúc luyện công
                continue
            for n, q in enumerate(moves.touches(move, c1)):
                if self.state[o.id] == "stand" and move not in ("bind", "tornado"):
                    o.act(q, ("hit", 3), ("sag", 7), bl=2)
                o.eye.append((q, "closed" if n % 2 else "wide"))
                self._hurt(o.id, 1, q, a.f(c1), 14)
                if not n and self.genre.blood:
                    self.S.gush.append((q, o, a.f(c1), wounds.color(o.look)))
                self.S.sfx.append((q, "hit", .5, 0))

    def do_train(self, b):
        """Luyện tập với tảng đá: block = đá trơ ra, người bị dội lại; hit = đá vỡ. Có form thì dùng chiêu đó."""
        a = self._need(b.get("who"))
        if a is None:
            return
        S, t, broke = self.S, self.t, b.get("result") == "hit"
        self._bars(0)
        xs = [o.x(t) for o in self.on.values() if o is not a]
        d = a.f(t)
        if xs:  # đá nằm ở phía không có người
            d = 1 if a.x(t) >= sum(xs) / len(xs) else -1
        if self.gate and (b.get("obstacle") or "rock") != "rock" and not any((x - a.x(t)) * self.gate > 0 for x in xs):
            d = self.gate
        form = a.look["forms"].get(b.get("form"))
        reach = (470 if TALL else 560) if form else 260
        kind = b.get("obstacle") or "rock"
        rock = Barrier(kind, base(S.nen), d, max(self.limit[0] - 200, min(self.limit[1] + 200, a.x(t) + d * reach)))
        a.face.append((t, d))
        a.eye.append((t, "angry"))
        two = [a, rock]
        if form:
            t = self._draw_for(a, form, t)
            c0 = t + 4
            c1, c2 = moves.times(form["move"], c0)
            self._cast_spell(a, rock, form, False, elements.tones(form["col"]), c0, c1, c2, False)
            self._cam_close(t, a, 1.45, -5)
            self._cam(c1 - 7, "cat", lambda q: self._push(two, q, c1, c2))
            S.flash.append((c2 - 2, 6, elements.tones(form["col"])[2][::-1]))
            at, hits = c2, []
        else:
            self._cam(t, "cat", lambda q: self._frame_of(two, q))
            wait = 0 if self._armed(a.id) else 12
            hits = [t + wait + 24, t + wait + 46, t + wait + 68]
            blade, afar = self.weapons.get(a.id) in BLADES, tactics.reach(self.weapons.get(a.id))
            if afar:  # cung thì tập bắn, pháp bảo thì tập ném, không ai đấm đá
                a.move(t, t + 16, max(self.limit[0], min(self.limit[1], rock.x(t) - d * afar)), "s")
                hits = [t + 18 + tactics.lead(self.weapons.get(a.id)) * (k + 1) * 1.15 for k in range(2)]
            for k, h in enumerate(hits):
                if afar:
                    tactics.attack(self, h, a, rock, "hit", k == len(hits) - 1)
                elif blade:
                    c, x, i, y = SLASH[k]
                    self._strike(h, a, rock, c, x, i, y, 1.5, RH, gap=16)
                else:
                    c, x, i, y, tgt = PUNCH[k % 2]
                    self._strike(h, a, rock, c, x, i, y, 1.35, RH, tgt=tgt)
                S.stop.append((h, 1))
                S.shk.append((h, 9))
                S.sfx.append((h, "clang" if blade or afar else "hit", .8, 0))
                S.post.append(_spark(h, rock.x(h) - d * 60, 120, (255, 220, 130), 16))
                a.hits.append((h, 16, 12))
            self._ready(a, t, hits[-1] + 16)
            at = hits[-1]
        if broke:
            S.sfx += {"fog": [(at, "gale", 1., 0), (at, "swoosh", 1., 0)], "trees": [(at, "crack", 1., 0), (at + 12, "rock", .6, 0)]}.get(kind, [(at, "rock", 1., 0)])
            S.shk.append((at, 12 if kind == "fog" else 26))
            if kind == "fog":
                S.thin.append((at, .35))  # màn sương bị đánh tan, từ đây trời quang dần
            else:
                S.dust.append((at, rock.x(at), 26, 260, 90, 0))
        elif form is None:  # dội ngược, lùi lại
            a.move(at + 1, at + 16, a.x(at) - d * 90, "out")
        S.mid.append(rock.draw(at if broke else 1e9, hits))
        self.peak = at + (3 if broke else 1)
        self._idle(a.id, at + 14, 12)
        a.eye.append((at + 30, "normal"))
        self.last_speaker = None
        self.t = at + 40

    def do_mob(self, b):
        """Một người dẹp cả toán quần chúng."""
        a, crew = self._need(b.get("who")), b.get("crew")
        if a is None or crew not in self.cast or crew == a.id:
            return
        count = int(np.clip(b.get("shots") or 3, 1, extras.MOST))
        if not acted.mob(self, b, a, crew, count):
            self._bars(0)
            self.t = extras.fight(self, a, crew, count, b.get("death"))
        self.last_speaker = None

    def do_finish(self, b):
        """Đòn quyết định: có kiếm thì lướt qua một nhát, tay không thì đá bay."""
        a, v = self._pair(b)
        if a is None:
            return
        S, t = self.S, self.t
        self._bars(0)
        self._face(a, v, t)
        self._face(v, a, t)
        a.eye.append((t, "angry"))
        self._cam_wide(t, True)
        S.sfx.append((t + 4, "drum", .6, 0))
        self._clear(t, a, v)
        if b.get("death"):
            if b["death"] != "clone":
                self.dead.add(v.id)
            end = deadly.strike(self, b, a, v, t)
            if end:
                self.last_speaker, self.t = None, end
                return
        d = a.f(t)
        if self.weapons.get(a.id) in BLADES:
            a.play(t, "02_09", 160, 182, .75, bl=8)
            go = t + 30
            hitline = go + 6
            far = max(self.limit[0], min(self.limit[1], v.x(t) + d * 300))
            a.play(go - 4, "49_04", 10, 30, 1.6, bl=4)
            a.play(hitline - 3, "02_09", 56, 66, 2.2, bl=3)
            a.move(go - 2, hitline + 2, far, "in")
            a.play(hitline + 4, "02_09", 66, 69, .2, "pp", 3)
            S.gh.append((a, go - 2, hitline + 6, (96, 190, 240)))
            S.sfx += [(go - 2, "swoosh", 1., 0), (hitline, "slash", 1., 0)]
            x0, x1 = a.x(t), far
            self._cam(go - 1, "cat", lambda q: (v.x(q) - d * 30, 170 * v.k, (1.8 if TALL else 2.2) + .012 * (q - go)))
            S.roll.append((go - 1, hitline + 5, 6 * d))
            self._cam_fight(hitline + 5, a, v, True)
            S.post.append(_cut_line(hitline, min(x0, x1), max(x0, x1)))
            F = hitline + 12
            self._ready(a, t, F + 24)
            S.HIT.append((F, "final", a, v, RH))
            S.drops.append((hitline, F, 1.))
            S.stop.append((F, 2))
            S.shk.append((F, 34))
            v.play(F, "02_08", 60, 70, .6, bl=4)
            fall_at, toward = F + 6, -d
        elif tactics.reach(self.weapons.get(a.id)):  # cung, ám khí, pháp bảo: dồn sức một đòn từ xa
            go = tactics.back_off(self, t + 4, a, v)
            F = go + tactics.lead(self.weapons.get(a.id)) + 16
            self.loser = None
            self._ready(a, t, F + 24)
            self._cam(go, "cat", camera.face(a, go, camera.CHEST_UP, .004))
            self._cam(F - 13, "cat", lambda q: self._frame_of([a, v], q))
            tactics.attack(self, F, a, v, "hit", True)
            S.dim.append((go, F, .35))
            S.drops.append((F - 26, F, 1.))
            S.HIT.append((F, "final", a, v, RH))
            S.stop.append((F, 2))
            S.shk.append((F, 36))
            fall_at, toward = F + 1, -d
        else:
            F = t + 34
            self._strike(F, a, v, "75_16", 45, 61, 65, .9, RF, gap=-6, lead=17)
            a.yk.append((F - 14, F + 10, 12))
            S.HIT.append((F, "final", a, v, RF))
            S.drops.append((F - 26, F, 1.))
            S.stop.append((F, 2))
            S.shk.append((F, 36))
            S.sfx.append((F - 14, "swoosh", .9, 0))
            a.play(F + 6, "75_16", 65, 72, .8)
            fall_at, toward = F + 1, -d
        self._knock_down(v, fall_at, toward, -30 if self.weapons.get(a.id) in BLADES else 460)
        self._hurt(v.id, 3, hitline if self.weapons.get(a.id) in BLADES else F, d, 40)  # lưỡi lướt qua lúc nào thì trúng thương lúc đó
        v.eye += [(F + 47, "closed")]
        self._idle(a.id, F + 30, 14)
        self._cam_fight(F + 14, a, v, False)
        a.eye.append((F + 40, "normal"))
        self.last_speaker = None
        self.t = F + 62

    # ── Tình trạng ──────────────────────────────────────────────────────────
    def do_fall(self, b):
        """Gục xuống: khuỵu gối rồi đổ người, không bật nhảy. Vừa bị đánh văng thì chỉ cho thấy người đó đang nằm."""
        a, t = self.on.get(b.get("who")) or self._need(b.get("who")), self.t
        if a is None:
            return
        self._cam(t, "cat", lambda q: (a.x(q) + a.f(q) * 40, 120, 1.55 + .0016 * min(q - t, 200)))
        if self.state[a.id] == "down":
            if a.wound[-1][1] > 1:
                self.late[a.id] = max(self.late.get(a.id, 0), t + 34)
            self.t = t + 34
            return
        k = t + 6
        if self.state[a.id] == "stand":
            a.act(k, ("stand", 0), ("sag", 9), ("kneel", 10), bl=8)  # khuỵu gối
            a.eye.append((k, "closed"))
            self.S.sfx += [(k, "cloth", .5, 0), (k + 9, "fall", .35, 0)]
            k += 20
        a.act(k, ("kneel", 0), ("drop", 11), ("front", 9), bl=4)  # rồi đổ sấp xuống
        a.prone = True
        self.S.sfx.append((k + 19, "fall", .55, 0))
        self.S.dust.append((k + 19, a.x(k), 7, 90, 24, 0))
        a.eye.append((k + 4, "closed"))
        self.state[a.id] = "down"
        if a.wound[-1][1] > 1:
            self.late[a.id] = k + 70
        self.t = k + 48

    def do_hurt(self, b):
        """Bị thương: ho ra máu, khuỵu một gối ôm vết thương."""
        a = self._on(b.get("who"))
        if a is None:
            return
        t = self.t
        if b.get("sore") and self.state[a.id] == "stand":
            return self._relapse(a, t)
        self._cam_close(t, a, 1.7, -20)
        self._hurt(a.id, 2, t + 6, a.f(t) * .4, 8)
        self.fresh.discard(a.id)
        self._cough(a, t + 6)
        self.t = max(t + 52, (self._bow(a, t + 18) if self.state[a.id] != "ice" else t) + 14)

    def _relapse(self, a, t):
        """Vừa ra đòn thì vết thương cũ ở tay toạc ra, kể như phim: khựng lại, cắt cận cảnh cánh tay rỉ máu,
        máy lùi xa cho thấy cả người đang gồng giữ tay, rồi mới khuỵu xuống."""
        S = self.S
        near, far, drop = t + 12, t + 74, t + 112  # cận cảnh, bắt đầu lùi máy, khuỵu gối
        arm = lambda q: a.goc(q)[NECK] + [a.f(q) * (92 + 2.4 * np.sin(q * 2.6)) * a.k, (-46 + 2 * np.sin(q * 3.1)) * a.k]
        a.aim(t, drop + 10, "R", arm)
        a.aim(far - 4, drop + 16, "L", lambda q: a.goc(q)[NECK] + [a.f(q) * 52 * a.k, -40 * a.k])  # tay kia vội giữ lấy
        a.eye += [(t + 2, "wide"), (far, "closed"), (drop + 30, "normal")]
        a.mood += [(t + 2, "surprised"), (far, "scared"), (drop + 60, "normal")]
        a.hits += [(near - 2, -12, 12), (far, -12, 14), (far + 18, 8, 12)]
        spot = lambda q: (a.at(q)[RE] * .42 + a.at(q)[RH] * .58)
        self._cam(t, "cat", lambda q: (a.x(q) + a.f(q) * 40, 200 * a.k, 1.7))

        def close(q):
            x, y = spot(near + 6)  # máy đứng yên, cánh tay run trong khung
            return x + a.f(near) * 4 * a.k, y - 8 * a.k, (7.4 + .018 * (q - near)) / a.k

        def pull(q):
            u = ss((q - far) / 34)
            (x, y, z), x1 = close(far), a.x(q) + a.f(q) * 60
            z1 = 1.25
            return x + (x1 - x) * u, y + (185 * a.k - y) * u, z * (z1 / z) ** u

        self._cam(near, "cat", close)
        self._cam(far, "cat", pull)
        S.sfx += [(t + 4, "cloth", .8, 0), (near, "heart", 1., 0), (near + 24, "heart", 1., 0), (near + 48, "heart", .9, 0), (near + 1, "tear", .8, 0), (far + 2, "swoosh", .35, 0)]
        S.dim.append((near, far + 10, .35))
        S.post.append(vfx.bleed(a, near + 2, wounds.color(a.look), self.genre.blood))
        a.sore = near
        a.wound.append((far, min(3, max(2, a.wound[-1][1]))))
        down = self._bow(a, drop)
        S.shk.append((down, 8))
        self.last_speaker = None
        self.t = down + 26

    def do_heal(self, b):
        """Lành vết thương: ánh sáng bao quanh, đứng thẳng dậy."""
        a = self.on.get(b.get("who")) or self._need(b.get("who"))
        if a is None:
            return
        t = self.t
        self.late.pop(a.id, None)
        self._cam_close(t, a, 1.5, -10)
        self.S.sfx += [(t, "cast:light", .6, 0), (t + 34, "go:light:bolt", .6, 0)]
        self.S.post.append(_heal(a, t, t + 40))
        self.S.flash.append((t + 34, 7, (226, 255, 236)))
        a.wound.append((t + 34, 0))
        self.t = t + 38
        self.do_get_up(b)
        self.t = max(self.t, t + 56)

    def do_kneel(self, b):
        a = self._on(b.get("who"))
        if a is None or self.state[a.id] == "ice":
            return
        if b.get("soak") and a.id not in self.dips:
            return self._soak(a, self.t)
        if self.state[a.id] == "kneel":  # vừa khuỵu xuống rồi: giữ hình thêm chút cho người xem ngấm
            self.t += 12
            return
        master = self.on.get(b.get("honor"))
        if master:  # quỳ trước người mình kính trọng: hướng mặt về người đó, máy quay thấy cả hai
            self._face(a, master, self.t)
            self.honor[a.id], a.upright = master.id, True
            self._cam(self.t, "cat", camera.two(a, master, self.t, .001) if abs(a.x(self.t) - master.x(self.t)) < (640 if TALL else 1100) else camera.face(a, self.t, camera.MEDIUM, .001))
        else:
            self._cam_close(self.t, a, 1.5, -40)
        self.t = self._bow(a, max(self.t + 4, self.late.get(a.id, 0) - 14 if self.state[a.id] == "down" else 0)) + 14
        if master and self.genre_id in COURTLY:  # quỳ trước bề trên thì ôm quyền cúi đầu, không quỳ trơ ra đó
            self.t = a.act(self.t - 10, ("kneel", 0), ("kneel_salute", 10), ("kneel_salute", 16), bl=6)

    def _soak(self, a, t):
        """Quỳ bên mép nước, nhúng bàn tay xuống; tay ở yên dưới nước tới khi có việc khác."""
        near, f = [o.x(t) - a.x(t) for o in self.on.values() if o is not a], a.f(t)
        room = lambda side: min((g * side for g in near if g * side > 0), default=900)
        if room(f) < 260 and room(-f) > room(f) + 40:  # xoay về phía còn trống, vì mặt nước nằm ngay trước mặt
            a.face.append((t, -f))
        t = self._bow(a, t + 4)
        down = a.act(t, ("kneel", 0), ("dip", 14), bl=6)
        f = a.f(down)
        x = a.x(down) + f * 92 * a.k
        dip = [t + 6, 1e9, "R", lambda q: (x + 6 * np.sin(q * .09), 6 + 2 * np.sin(q * .13))]
        a.reach.append(dip)
        self.dips[a.id] = dip
        a.looks.append((t + 6, down + 50, -.2))
        back, front = vfx.pool(x, down, a.k, dip, .72 if is_dark(self.S.nen) or "@" in str(self.S.nen) else 1., "deep" in (self.S.art or {}))
        self.S.pre.append(back)
        self.S.post.append(front)
        self.S.sfx += [(down, "splash", .5, 0), (down + 26, "splash", .2, 0)]
        self._cam(t - 6, "cat", lambda q: (a.x(q) + f * 46, 112 * a.k + 30, (1.75 if TALL else 1.9) + .002 * (q - t)))
        self._cam(down + 6, "cat", lambda q: (x - f * 14, 44, (3.7 if TALL else 3.5) + .004 * (q - down)))
        self._watch(a, t, down + 40, -.14)
        self.last_speaker = None
        self.t = down + 58

    def _undip(self, who, t):
        dip = self.dips.pop(who, None)
        if dip:
            dip[1] = t + 2
            self.on[who].act(t, ("dip", 0), ("kneel", 12), bl=6)

    def do_get_up(self, b):
        a = self.on.get(b.get("who"))
        if a is None or self.state[a.id] == "stand":
            return
        t = self.t
        a.upright = False
        self.honor.pop(a.id, None)
        self._undip(a.id, t)
        if b.get("aside"):  # thôi quỳ: đứng dậy trong lúc chuyện vẫn tiếp diễn
            t = t - 4
            n = a.act(t, *self._up_from(a, "stand"), bl=8) - t
            self.state[a.id] = "stand"
            self.S.sfx.append((t + 8, "cloth", .5, 0))
            self._idle(a.id, t + n, 10)
            self.t += 10
            return
        if self.state[a.id] == "ice":
            self._cam_close(t, a, 1.5, 0)
            self._thaw(a, t + 10)
            self.t = t + 26
            return
        self._cam_close(t, a, 1.5, 0)
        keys = self._up_from(a, "stand")
        n = a.act(t, *keys, bl=8) - t
        a.prone = False
        self.S.sfx.append((t + 8, "cloth", .6, 0))
        self.state[a.id] = "stand"
        if a.ice and a.ice[1] > 1e8:
            a.ice[1] = t + 6
            self.S.sfx.append((t + 6, "strike:ice", .5, 0))
        x, foes = a.x(t), [o.x(t) for o in self.on.values() if self._rivals(o.id, a.id)]
        for o in self.on.values():  # đứng dậy thì lùi ra khỏi người sát bên; không bao giờ lùi về phía địch
            need = 320 if self._rivals(o.id, a.id) else 135
            if o is not a and abs(o.x(t) - x) < need:
                side = 1 if x >= o.x(t) else -1
                goals = [g for g in (o.x(t) + side * need, o.x(t) - side * need) if self.limit[0] <= g <= self.limit[1]]
                x = max(goals, key=lambda g: (min([abs(g - e) for e in foes] + [320]), -abs(g - x)), default=x)
        if abs(x - a.x(t)) > 8:
            a.move(t + n * .55, t + n + 8, x)
        self._idle(a.id, t + n, 10)
        o = self._other(a.id)
        if o:
            self._face(a, self.on[o], t + n)
        self.t = t + n + 6

    def do_break_weapon(self, b):
        a = self._need(b.get("who"))
        if a is None or self.weapons.get(a.id) not in arms.BREAKABLE:
            return
        S, t = self.S, self.t
        self._cam_close(t, a, 1.9, -10)
        if not self._armed(a.id):
            self._ready(a, t, t + 18)
            t += 18
        a.play(t, "02_09", 50, 82, .9, bl=5)
        a.hot.append((t, t + 40))
        k = t + 17
        a.wpn.append((k, "broken"))
        self.weapons[a.id] = "broken"
        a.eye += [(k, "wide"), (k + 40, "normal")]
        p, q = a.sword(k - .5)
        S.post.append(_spark(k, q[0], q[1], (255, 220, 130), 34))
        S.mid.append(_blade_tip(k, q.copy(), a.f(k)))
        S.flash.append((k, 5, (255, 255, 255)))
        S.stop.append((k, 2))
        S.shk.append((k, 26))
        S.sfx.append((k, "break", 1., 0))
        self._idle(a.id, t + 46, 10)
        self.t = t + 54

    def do_awaken(self, b):
        """Nhắm mắt, máy lia sát vào trán -> dấu ấn bừng sáng, mở mắt -> máy lia ra xa, sức mạnh bung ra theo hệ. Đang thức tỉnh sẵn thì chỉ đổi hình thái, nhanh hơn."""
        a = self._need(b.get("who"))
        if a is None:
            return
        S, t = self.S, self.t
        quick = a.id + AWAKE in self.weapons
        form = form_of(a.look, b.get("form"))
        light = elements.tones(form["col"])[2][::-1]
        m0 = t + (16 if quick else 30)  # dấu ấn bừng sáng
        c1 = m0 + (24 if quick else 42)  # sức mạnh bung ra
        form = {**form, "born": m0, "free": c1}
        self.peak = c1 + 12
        self._bars(0)
        self._cam_brow(t, m0, c1, a)
        if self.state[a.id] == "stand":
            self._idle(a.id, t, 8)
        a.play(c1 - 14, "90_12", 77, 94, .65, bl=8)
        a.eye += [(t, "closed"), (m0 + 18 if not quick else m0 + 10, "angry"), (c1 + 60, "normal")]
        S.dim.append((t + 2, c1 + 34, .6))
        S.drops.append((c1 - 26, c1, .8 if quick else 1.))
        S.sfx += [(m0 - 2, "wake:light", .5, 0), (c1 - 30, f"cast:{form['kind']}", .8, 0), (c1 - 1, f"wake:{form['kind']}", .7 if quick else 1., 0)]
        S.shk += [(c1, 12 if quick else 22)]
        S.post.append(_burst(a, t + 4, m0, c1, form))
        S.flash.append((c1, 5 if quick else 7, light))
        S.dust.append((c1 + 1, a.x(c1), 20, 300, 80, 0))
        a.awake.append((m0, form))
        self.weapons[a.id + AWAKE] = b.get("form") or "awake"
        for who, o in self.on.items():
            if o is not a:
                o.eye += [(m0, "wide"), (c1 + 50, "normal")]
                if self.state[who] == "stand" and abs(o.x(c1) - a.x(c1)) < 420:
                    x = o.x(c1) + (60 if o.x(c1) >= a.x(c1) else -60)
                    o.move(c1, c1 + 14, max(self.limit[0], min(self.limit[1], x)), "out")
        self._idle(a.id, c1 + 26, 12)
        self.last_speaker = None
        self.t = c1 + (40 if quick else 56)

    def _cam_brow(self, t, m0, c1, a):
        """Một cú máy liền: từ nửa người lia sát vào dấu ấn, giữ nhìn cho rõ, rồi lia nhanh ra toàn cảnh."""
        self._cam_wide(t, True, 0 if len(self.on) > 1 else .3)
        wide = self.S.cams.pop()[2]
        flat = SimpleNamespace(z=1., p=lambda x, y: (x, -y))

        def near(q):
            p = a.at(q)
            o, r, *_ = elements.where(flat, a, p, q)
            zoom = np.clip((W * .14) / max(r, 4), 6.5, 10.) if TALL else np.clip((Ht * .15) / max(r, 4), 5., 8.)
            return np.array([o[0] - a.f(q) * r * .9, -o[1] - (D.OY - Ht * .42) / zoom, zoom])

        def blend_(u, w, e, q):
            """Đổi từ khung u sang khung w mà khuôn mặt không văng khỏi hình: chỗ đứng trên màn hình và độ phóng đổi đều tay."""
            x, y = a.x(q), a.at(q)[HEAD][1]
            z = float(np.exp(np.log(u[2]) * (1 - e) + np.log(w[2]) * e))
            sx, sy = ((x - u[0]) * u[2] * (1 - e) + (x - w[0]) * w[2] * e, (y - u[1]) * u[2] * (1 - e) + (y - w[1]) * w[2] * e)
            return np.array([x - sx / z, y - sy / z, z])

        def view(q):
            out = blend_((a.x(q), a.at(q)[CHEST][1] - 10, 1.5), near(q), ss((q - t - 2) / max(8, m0 - t - 6)), q)
            out[2] *= 1 + .0022 * max(0., min(q, c1) - m0)
            back = ss((q - c1 + 9) / 13)
            return tuple(blend_(out, wide(q), back, q)) if back else tuple(out)

        self._cam(t, "cat", view)

    def do_calm_down(self, b):
        a = self._need(b.get("who"))
        if a is None or a.id + AWAKE not in self.weapons:
            return
        t = self.t
        self._cam_close(t, a, 1.6, -20)
        a.eye += [(t, "closed"), (t + 34, "normal")]
        self.S.flash.append((t + 18, 6, (225, 248, 255)))
        self.S.sfx.append((t + 18, "cloth", .6, 0))
        a.awake.append((t + 18, None))
        self.weapons.pop(a.id + AWAKE)
        self.t = t + 42

    def do_get_weapon(self, b):
        a = self._need(b.get("who"))
        if a is None:
            return
        w = b.get("weapon") or "none"
        t = self.t
        self._cam_close(t, a, 1.7)
        a.aim(t + 6, t + 34, "R", lambda q, a=a, f=a.f(t): a.goc(q)[NECK] + [f * 60, 80])
        a.hot.append((t + 6, t + 36))
        a.wpn.append((t + 14, self._weapon_key(w)))
        self.weapons[a.id] = w
        if w in arms.KEPT and not self._armed(a.id):  # nhận kiếm thì cầm trên tay ngắm trước đã
            a.drawn.append([t + 14, 1e9, True])
        self._hold(a.id, t + 14, self._own_hold(a.id))
        if w != "none":
            self.S.flash.append((t + 14, 4, (220, 240, 255)))
            self.S.sfx.append((t + 14, "clang" if w in BLADES else "cock", .6, 0))
        self._idle(a.id, t + 38, 8)
        self.t = t + 46


def b_cloth(beats: list, k: int) -> bool:
    """Lời thoại quanh đó nói tới băng, thuốc thì đúng là băng bó, không phải vận công."""
    return bool(re.search(r"băng (bó|lại|vết)|dải (băng|vải)|đắp thuốc|bôi thuốc|xé áo", " ".join(b.get("text") or "" for b in beats[max(0, k - 2):k + 3]).lower()))


def _heal(a, t0, t1):
    """Đốm sáng xanh bay lên quanh người."""
    col = bgr(150, 255, 190)

    def fx_(f, fx, v, q, i):
        if not t0 <= q < t1 + 14:
            return f
        g = min(1, (q - t0) / 10) * min(1, (t1 + 14 - q) / 14)
        for n in range(30):
            r = RR[(n * 53 + 9) % 6000]
            u = (q * .022 * (.7 + r[1]) + r[0]) % 1
            o = v.p(a.x(q) + 120 * (r[2] - .5) * a.k + 12 * np.sin(q * .2 + n), 330 * u * a.k)
            circ(f, o, (3 + 5 * r[3]) * g * (1 - u) * v.z * 1.4, col)
            circ(fx, np.array(o) / 2, 9 * g * v.z, tuple(c / 255 * .3 for c in col))
        return f
    return fx_


# ── Hiệu ứng gắn vào cảnh ───────────────────────────────────────────────────
def _spark(t0, x, y, col, n=20):
    def fx_(f, fx, v, q, i):
        a = q - t0
        if 0 <= a < 6:
            D.star(f, fx, v, x, y, 96 * (1 - a / 7), bgr(*col), .4)
        D.sparks(f, fx, v, q, x, y, t0, n, bgr(*col), 17, int(t0) % 90, 17)
        return f
    return fx_


def _grind(t0, t1, M):
    """Hai lưỡi ghì nhau: đốm sáng ở chỗ chạm, tia lửa bắn ra liên tục."""
    def fx_(f, fx, v, q, i):
        if t0 <= q < t1:
            on = .7 + .3 * np.sin(q * 6)
            D.star(f, fx, v, M[0], M[1], (24 + 9 * on), bgr(255, 240, 190), q * .5, 6)
            for n in range(int((q - t0) * 3) + 2):
                r = RR[(n * 47 + 11) % 6000]
                age = (q - t0) - n / 3
                if 0 <= age < 7:
                    g = r[0] * 6.28
                    p = M + np.array([np.cos(g), np.sin(g) * .8 + .5]) * (9 + 13 * r[1]) * age - [0, 1.3 * age * age]
                    w = np.array([np.cos(g), np.sin(g) * .8 + .5 - .28 * age]) * 9 * (1 - age / 7)
                    line(f, v.p(*(p - w)), v.p(*p), bgr(255, 214, 120), 2.2 * v.z * (1 - age / 8))
                    line(fx, np.array(v.p(*(p - w))) / 2, np.array(v.p(*p)) / 2, (.12, .4, .8), 2.4 * v.z)
        return f

    return fx_


def _burst(a, c0, m0, c1, form):
    """Đốm sáng tụ về dấu ấn, dấu ấn toả tia, rồi sức mạnh bung ra cùng vòng xung kích."""
    col = form["col"]

    def fx_(f, fx, v, q, i):
        if not c0 < q < c1 + 20:
            return f
        o = a.at(q)[CHEST]
        z = v.z
        if q < c1:
            if q < m0 + 4:
                elements.motes(f, fx, v, a, q, (q - c0) / (m0 - c0), form)
            elements.rays(f, fx, v, a, q, form, 1 - ss((q - c1 + 8) / 8))
            return f
        s = q - c1
        g = 1 - s / 20
        elements.erupt(f, fx, v, o, s, i, q, c1, form)
        ring = f.copy()
        c = [int(k) for k in v.p(o[0], 6)]
        rad = int((60 + 46 * s) * z)
        for w, cl in ((16, col), (6, (255, 255, 255))):
            cv2.ellipse(ring, c, (rad, max(1, int(rad * .2))), 0, 0, 360, cl, max(1, int(w * g * z)), cv2.LINE_AA)
        D.sparks(f, fx, v, q, o[0], o[1], c1, 40, col, 26, int(c1) % 90, 18)
        return cv2.addWeighted(ring, g, f, 1 - g, 0)
    return fx_


def _shockwave(a, t0):
    """Vòng xung kích lan trên mặt đất lúc chạm đất hay bật lên."""
    def fx_(f, fx, v, q, i):
        s = q - t0
        if not 0 <= s < 14:
            return f
        ring, g = f.copy(), 1 - s / 14
        c = [int(k) for k in v.p(a.x(t0), 4)]
        rad = int((50 + 40 * s) * v.z)
        cv2.ellipse(ring, c, (rad, max(1, int(rad * .2))), 0, 0, 360, (255, 255, 255), max(1, int(13 * g * v.z)), cv2.LINE_AA)
        D.sparks(f, fx, v, q, a.x(t0), 8, t0, 26, bgr(255, 226, 170), 20, int(t0) % 90, 14)
        return cv2.addWeighted(ring, g, f, 1 - g, 0)
    return fx_


def _vanish(a, t0, t1, col):
    """Khói sáng cuộn thành cột rồi tan: người hiện ra (hoặc biến mất) đúng lúc t1."""
    def fx_(f, fx, v, q, i):
        if not t0 <= q < t1 + 22:
            return f
        g = (q - t0) / (t1 - t0) if q < t1 else 1 - (q - t1) / 22
        ov, x, k = f.copy(), a.x(t1), a.k
        for n in range(26):
            r = RR[(n * 37 + 11) % 6000]
            w = r[0] * 6.28 + q * .22 * (1 if n % 2 else -1)
            wide = (70 if q < t1 else 70 + 9 * (q - t1)) * (.4 + .8 * r[1])
            o = v.p(x + np.cos(w) * wide * k, (14 + 290 * r[2] + (q - t0) * 2 * r[3]) * k)
            size = (16 + 34 * r[4]) * k * v.z * (.3 + .7 * g)
            circ(ov, o, size, col)
            circ(ov, (o[0] - size * .2, o[1] - size * .2), size * .62, tuple(int(c + (255 - c) * .6) for c in col))
        line(fx, np.array(v.p(x, 0)) / 2, np.array(v.p(x, 300 * k)) / 2, tuple(c / 255 * .8 * g for c in col), 70 * k * v.z / 2)
        D.sparks(f, fx, v, q, x, 150 * k, t1, 30, col, 18, int(t1) % 90, 18)
        al = .85 * max(0, min(1, g))
        return cv2.addWeighted(ov, al, f, 1 - al, 0)
    return fx_


def _cut_line(t0, x0, x1):
    def fx_(f, fx, v, q, i):
        if t0 - 3 < q < t0 + 14:
            g = 1 - (q - t0 + 3) / 17
            p, r = v.p(x0, 176), v.p(x1 + 60, 152)
            line(f, p, r, (255, 255, 255), 14 * g * v.z)
            line(fx, np.array(p) / 2, np.array(r) / 2, (1., .6, .15), 16 * g * v.z)
        return f
    return fx_


def _blade_tip(t0, p0, face):
    """Mũi kiếm gãy văng ra rồi cắm xuống đất, nằm đó tới hết cảnh."""
    def fx_(f, fx, v, q, i):
        if q < t0:
            return f
        s = q - t0
        T = 28
        x = p0[0] + face * min(s, T) * 7
        if s < T:
            y = max(24, p0[1] + 14 * s - .8 * s * s)
            an = -s * .62
            d = np.array([np.cos(an), np.sin(an)])
        else:
            y, d = 20, np.array([.35, -.94])
        n = np.array([-d[1], d[0]])
        c = lambda a, b: v.p(*(np.array([x, y]) + d * a + n * b))
        poly(f, [c(-46, 5), c(-40, -5), c(30, -5), c(48, 0), c(30, 5)], bgr(200, 236, 250))
        return f
    return fx_


def _beam(a, v, c0, c1, c2, cols, split, fire, form=None):
    outer = tuple(1.1 * k / 255 for k in form["col"]) if form else (.1, .5, 1.3) if fire else (1.2, .6, .15)

    def fx_(f, fx, w, q, i):
        pa = a.at(q)
        d = a.f(c0 + 1)
        if c0 + 6 < q < c1 - 3:
            g = float(ss((q - c0) / (c1 - c0)))
            spots = moves.palms(pa, "beam", 12 + 30 * g, a.k)
            h = spots[0][0]
            for o, r in spots:
                r, c = r * (1 + .06 * np.sin(q * 2.2)) * w.z, w.p(*o)
                for k, cl in ((1.22, cols[0]), (1, cols[1]), (.7, cols[2]), (.38, (255, 255, 255))):
                    circ(f, c, r * k, cl)
                circ(fx, np.array(c) / 2, r * .75, outer)
            for k in range(16):
                rr = RR[(k * 41) % 6000]
                ph = (q * .07 + rr[0]) % 1
                e = np.array([np.cos(rr[1] * 6.28), np.sin(rr[1] * 6.28)]) * (1 - ph)
                line(f, w.p(*(h + e * 230)), w.p(*(h + e * 190)), cols[1], 4 * ph * w.z)
        if c1 <= q < c2 + 3:
            e = min(1, (q - c1) / 6.)
            b0 = pa[RH] + [d * 10, 0]
            goal = np.array([v.x(q) - d * 122, 172.]) if split else np.array([v.x(c1) + d * (30 if not split else 0), 165.])
            tip = b0 + (goal - b0) * e
            D.beam(f, fx, w, b0, tip, 56, cols, q, 2)
            if form:
                elements.along(f, fx, w, b0, tip, i, q, form)
            if e >= 1:
                if split:
                    for sg in (1, -1):
                        D.beam(f, fx, w, tip + [d * -10, sg * 10], tip + [d * 760, sg * 330], 30, cols, q, 5 + sg)
                D.star(f, fx, w, tip[0], tip[1], 120 * (1 + .15 * np.sin(q * 2.7)), bgr(170, 230, 255), q * .31)
                for k in range(3):
                    D.sparks(f, fx, w, q, tip[0], tip[1], q - ((q + k * 5) % 15), 20, cols[1], 21, int(q / 15) + k * 7)
        return f
    return fx_


def burning_temple(f, fx, v, q, i, X=-640):
    """Ngôi chùa cháy bên trái bối cảnh."""
    pt = lambda x, y: v.p(X + x, y + 44)
    if v.p(X + 420, 0)[0] < -200:
        return f
    wall, dark, roof, edge = bgr(74, 40, 40), bgr(34, 20, 30), bgr(30, 22, 36), bgr(140, 66, 44)
    glow = .8 + .2 * np.sin(q * .9) * np.sin(q * .37)
    from .stage import quang
    quang(fx, np.array(pt(0, 230)) / 2, 560 * v.z, (.05, .20 * glow, .46 * glow))
    poly(f, [pt(-360, -10), pt(360, -10), pt(340, 34), pt(-340, 34)], bgr(56, 50, 64))
    y = 34
    for wd, h in ((300, 120), (210, 92), (130, 74)):
        poly(f, [pt(-wd * .8, y), pt(wd * .8, y), pt(wd * .8, y + h), pt(-wd * .8, y + h)], wall)
        for k in np.linspace(-.62, .62, 5):
            c, w = k * wd, wd * .10
            g = .75 + .25 * np.sin(q * .6 + k * 9)
            poly(f, [pt(c - w, y + 8), pt(c + w, y + 8), pt(c + w, y + h - 20), pt(c - w, y + h - 20)], bgr(int(255 * g), int(150 * g), 50))
            poly(f, [pt(c - w * .45, y + 8), pt(c + w * .45, y + 8), pt(c + w * .4, y + h * .5), pt(c - w * .4, y + h * .5)], bgr(255, 226, 130))
        for k in np.linspace(-.8, .8, 6):
            line(f, pt(k * wd, y), pt(k * wd, y + h), dark, 9 * v.z)
        y += h
        rf = [pt(-wd * 1.32, y + 16), pt(-wd * 1.05, y - 8), pt(wd * 1.05, y - 8), pt(wd * 1.32, y + 16), pt(wd * .75, y + 34), pt(wd * .45, y + 62), pt(-wd * .45, y + 62), pt(-wd * .75, y + 34)]
        poly(f, rf, roof)
        for k in range(3):
            line(f, rf[k], rf[k + 1], edge, 4 * v.z)
        y += 50
    for k, (x, yy, sz, rt) in enumerate(((-250, 190, 62, 1.1), (-60, 205, 50, .9), (215, 185, 70, 1.1), (-130, 330, 54, 1.), (130, 335, 60, 1.), (0, 455, 52, 1.1))):
        D.flame(f, fx, v, q, lambda t, x=x, yy=yy: (X + x, 44 + yy), rt, sz, 20 + k, 17, wind=(.8, 0), glow=.25)
    for k in range(34):
        r = RR[(k * 31) % 6000]
        ph = (q * .008 * (.6 + r[1]) + r[0]) % 1
        c0 = v.p(X - 300 + 700 * r[2] + 260 * ph + 20 * np.sin(ph * 14 + k), 120 + 620 * ph)
        circ(f, c0, (3.4 - 2.2 * ph) * v.z * 1.3, bgr(255, 170, 70))
        circ(fx, np.array(c0) / 2, 4 * v.z, (.05, .3, .8))
    return f


def card(title: str, subtitle: str, seconds=3.6) -> Canh:
    """Thẻ tên tập / hết tập."""
    from .stage import quang
    S = Canh("card", None)
    S.end = seconds * 30
    S.cams = [(0, .1, (0, 0, 1))]
    S.bar = [(0, 0)]
    mid = 930 if TALL else 600

    def dust(f, fx, v, q, i):
        quang(fx, (W // 4, Ht * .23), 380, (.05, .15, .25))
        for k in range(46):
            r = RR[k * 11]
            circ(f, ((r[0] * 2100 + q * (2 + 3 * r[1])) % (W + 80) - 40, (r[2] * 1100 * Ht / 1080 + q * (1.4 + 2 * r[3])) % Ht), 1.6 + 2 * r[4], bgr(120, 96, 70))
        line(f, (W / 2 - 260 * min(1, q / 20), mid), (W / 2 + 260 * min(1, q / 20), mid), bgr(214, 160, 84), 3)
        return f

    S.pre = [dust]
    size = 104 if len(title) <= 24 else 78 if len(title) <= 34 else 58
    S.txt = [(8, S.end, title.upper(), mid - (160 if TALL else 100), size, (255, 232, 190))]
    if subtitle:
        S.txt.append((20, S.end, subtitle, mid + (110 if TALL else 80), 50, (226, 110, 90)))
    S.sfx = [(4, "drum", .9, 0), (24, "drum", .6, 0), (0, "wind", 1., 0)]
    S.fin, S.fout = 6, 10
    S.xong()
    return S
