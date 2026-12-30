"""Hiểu tình thế của một trận đánh từ câu chuyện, để cách diễn đi theo chuyện chứ không theo số thứ tự."""
import re

# khoá: (cách gọi trong mẫu kịch bản, giải thích cho AI viết kịch bản)
SITUATIONS = {
    "even": ("ngang sức", "hai bên ngang tài, giằng co tới nhát cuối"),
    "test": ("thử sức", "tỉ thí, luyện tập, người nhà thử tài nhau: dừng tay đúng lúc, không ai bị thương"),
    "crush": ("áp đảo", "một bên mạnh hơn hẳn: chặn đứng đòn của đối thủ rồi chỉ cần trả một đòn"),
    "comeback": ("lội ngược dòng", "người thắng bị dồn, trúng đòn, gượng dậy rồi mới xoay được thế"),
    "guard": ("che chở", "người thắng đứng chắn trước ai đó, không lùi, đỡ hết rồi mới đánh trả"),
    "fury": ("căm hận", "người thắng lao vào đánh dồn, không cho đối thủ kịp thở"),
    "mercy": ("không nỡ", "người thắng chỉ đỡ và né, khống chế chứ không xuống tay"),
}
GENTLE = ("test", "mercy")  # đánh xong không ai mang thương tích

SPAR = re.compile(r"tỉ thí|tỷ thí|so tài|thử sức|thử tài|luyện (kiếm|võ|công|tập)|giao lưu|điểm tới là dừng|điểm đến là dừng|đấu tập")
SPARE = re.compile(r"không (muốn|nỡ|thể) (đánh|ra tay|xuống tay|làm (hại|đau)|giết)|đừng (ép|bắt) (ta|tôi|đệ|huynh|muội|con|em|anh)|(mau |hãy )?tỉnh lại đi|bị (khống chế|thao túng|điều khiển)|mất (hết )?(lý|thần) trí")
SHIELD = re.compile(r"(lùi|lui|nấp|đứng) (ra |lại |về )?(phía )?sau (ta|tôi|lưng|đệ|huynh|con|em|anh)|đừng hòng (chạm|động|đụng|bước)|(để|có) (ta|tôi) (chặn|cản|giữ chân)|bước qua (xác|được)|muốn (chạm|động|bắt|hại|qua).{0,30}(phải|trước đã)|không ai được (chạm|động)|bảo vệ")
HATE = re.compile(r"(trả|báo|rửa) (thù|hận)|nợ máu|đền (mạng|tội)|kẻ đã (giết|hại)|ngươi (đã )?(giết|hại) (chết )?(cha|mẹ|sư phụ|anh|em|vợ|chồng|con|người)|không tha cho|căm (hận|thù)")
WEAK = re.compile(r"(không|chẳng|chưa) phải (là )?đối thủ|chỉ (có |được )?(thế|vậy|chừng (ấy|đó|này)) thôi|(quá|còn) (yếu|non|kém)|không biết (tự )?lượng sức|chưa đủ (tư cách|sức)|không đỡ nổi")

HOLD = re.compile(r"(đứng|bước lên|lao ra) (chắn|chặn)|chặn (cửa|đường|hậu)|giữ (cửa|chân)|che (cho|chở)")  # lời tả cảnh cho biết có người đang giữ chỗ cho người khác


def read(beats: list, k: int, wounds: dict, foes, context: str = "") -> str:
    """Tình thế của trận ở bước k. wounds: ai đang bị thương hay gục (mức 1..3). Kịch bản ghi rõ thì theo kịch bản."""
    b = beats[k]
    if b.get("mood") in SITUATIONS:
        return b["mood"]
    a, v = b.get("who"), b.get("target")
    back = []
    for x in reversed(beats[max(0, k - 7):k]):  # chỉ nghe những lời dẫn tới chính trận này
        if x.get("type") in ("fight", "special", "finish", "shoot") and back:
            break
        back.append(x)
    said = lambda who: " ".join((x.get("text") or "").lower() for x in back if x.get("type") == "say" and x.get("who") == who)
    mine, his, scene = said(a), said(v), context.lower()
    allies = bool(foes) and (a in foes) == (v in foes)
    if SPARE.search(mine) or allies and SPARE.search(scene):
        return "mercy"
    if SPAR.search(f"{mine} {his} {scene}") or allies:
        return "test"
    if HATE.search(mine):
        return "fury"
    friends = {w for w, n in wounds.items() if n > 1 and w not in (a, v) and (w in foes) == (a in foes)}
    if SHIELD.search(mine) or any(x.get("type") == "act" and x.get("doing") == "shield" and x.get("who") == a for x in back) or a not in foes and wounds.get(a, 0) < 2 and (friends or HOLD.search(scene)):
        return "guard"
    lost = any(x.get("type") in ("fight", "special", "shoot") and x.get("result") not in ("block", "miss") and (x.get("who"), x.get("target")) == (v, a) for x in beats[:k])
    if wounds.get(a, 0) > 1 or lost:
        return "comeback"
    if wounds.get(v, 0) > 1 or WEAK.search(mine) or SPARE.search(his) or a in foes and v not in foes and b.get("kneels") and b.get("length") != "long" or b.get("length") != "long" and a in foes and v not in foes and wounds.get(a, 0) == 0 and WEAK.search(scene):
        return "crush"
    return "even"

