"""Kho kỹ năng dàn dựng: mọi cách diễn học được từ phim người dùng thích đều vào đây.

NGUYÊN TẮC: một cách diễn chỉ được dùng khi câu chuyện cần tới nó, không bao giờ dùng cho có hay dùng theo lượt.
Thêm kỹ năng mới thì phải trả lời đủ: hợp tình thế nào (fits), để làm gì cho câu chuyện (why), lúc nào không được dùng (never),
nghỉ mấy trận mới dùng lại (rest). Thiếu một mục là bài kiểm tra test_film_craft báo lỗi.
"""
from dataclasses import dataclass

from .situation import GENTLE, SITUATIONS

LOG = "fights_log"  # trong sổ đầu cảnh: các kỹ năng đã dùng trong phim, mới nhất ở cuối


@dataclass(frozen=True)
class Craft:
    name: str
    fits: tuple[str, ...]  # tình thế trong situation.SITUATIONS
    why: str
    never: str
    rest: int = 2  # số trận phải nghỉ trước khi dùng lại; hết cách khác thì đánh như thường


CRAFTS = {
    "touch": Craft("dừng đòn kề cổ", ("test",), "cho thấy hơn thua mà vẫn quý nhau", "kẻ thù thật sự muốn lấy mạng nhau", 1),
    "match": Craft("lướt qua nhau rồi dừng đòn", ("test",), "hai người hiểu tay nghề của nhau", "đánh sống chết", 1),
    "catch": Craft("một tay chặn đứng", ("crush",), "không cần lời nào người xem cũng biết ai mạnh hơn", "hai bên ngang sức, hoặc người thắng đang bị thương", 3),
    "sidestep": Craft("né hết, trả một đòn", ("crush",), "coi thường đối thủ, giữ sức", "đang phải che cho người phía sau", 2),
    "fallen": Craft("gục xuống rồi đứng dậy", ("comeback",), "cái giá của chiến thắng, người xem lo rồi mới mừng", "người thắng chưa từng gặp nguy", 2),
    "pushed": Craft("bị ép lùi tới lúc không lùi nữa", ("comeback",), "sức chịu đựng và khoảnh khắc quyết không lùi", "người thắng chưa từng gặp nguy", 2),
    "wall": Craft("đứng chắn không lùi", ("guard",), "thấy rõ đang bảo vệ ai", "không có ai ở phía sau cần che", 1),
    "storm": Craft("đánh dồn không cho thở", ("fury",), "cơn giận nói thay lời", "nhân vật đang bình tĩnh hay đang thử tài", 1),
    "spare": Craft("chỉ đỡ, khống chế rồi tha", ("mercy",), "tình cảm mạnh hơn thắng thua", "kẻ địch đang đe doạ tính mạng người khác", 1),
}


# Đòn chí mạng (deadly.py): app không bao giờ tự chọn, chỉ dùng khi kịch bản đã định người đó chết ngay ở bước này.
ENDINGS = {
    "pierce": Craft("đâm xuyên", ("death",), "cái chết có sức nặng: khựng lại một nhịp cho người xem kịp hiểu", "người trúng đòn còn được dùng ở cảnh sau hay tập sau", 0),
    "behead": Craft("chém đứt đầu", ("death",), "kết thúc dứt khoát một kẻ ác hoặc một vai phụ", "người trúng đòn là nhân vật chính, là người được thương mến, hoặc còn quay lại", 3),
    "halve": Craft("chém đứt đôi thân", ("death",), "sức mạnh áp đảo, không còn gì để nói", "người trúng đòn là nhân vật chính, là người được thương mến, hoặc còn quay lại", 3),
    "flash": Craft("rút kiếm lướt qua đứt đầu", ("death",), "cao thủ thắng bằng đúng một chiêu: thủ thế, lướt qua nhanh như chớp, tra kiếm xong đối thủ mới ngã", "hai bên ngang sức, người ra đòn đang hoảng hay chưa phải cao thủ, hoặc không dùng kiếm, đao có vỏ", 3),
    "flash_halve": Craft("rút kiếm lướt qua đứt đôi thân", ("death",), "như trên, dành cho kẻ to lớn hoặc hung hãn đang lao tới", "hai bên ngang sức, người ra đòn đang hoảng hay chưa phải cao thủ, hoặc không dùng kiếm, đao có vỏ", 3),
    "clone": Craft("chỉ mất một phân thân", ("death",), "lật ngược điều người xem vừa tin: kẻ bị giết tan thành khói, nguyên thần vẫn còn sống ở nơi khác", "nhân vật không biết phân thân, hoặc trước đó không gài một dấu hiệu nào", 4),
    "slain": Craft("bỏ mạng", ("death",), "chết vì đòn tay không, chưởng lực hay đòn từ xa", "người trúng đòn còn sống sau trận", 0),
}


def choose(mood: str, log: list[str]) -> str:
    """Kỹ năng hợp tình thế, đã nghỉ đủ lâu và lâu chưa dùng nhất. Trống: không có gì hợp thì đánh như thường, đừng gượng ép."""
    ago = {k: next((i for i, x in enumerate(reversed(log)) if x == k), 99) for k in CRAFTS}
    free = [k for k, c in CRAFTS.items() if mood in c.fits and (ago[k] >= c.rest or mood in GENTLE)]  # người nhà thử tài thì không bao giờ được đánh như kẻ thù
    return max(free, key=lambda k: ago[k], default="")


def guide() -> str:
    """Phần dành cho AI viết kịch bản."""
    return "; ".join(f"{name} = {what}" for name, what in SITUATIONS.values())
