"""Thể loại phim: cách dựng (màu, máy quay, nhịp nghỉ, máu, tiếng nền) và lời dặn riêng cho biên kịch.

Nguyên tắc chung rút từ nghề đạo diễn: mỗi thể loại là một lời hứa với người xem, nên nhịp, ánh sáng và âm thanh đi cùng nhau.
"""
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class Genre:
    name: str
    guide: str                      # lời dặn biên kịch
    sat: float = 1.0                # độ đậm màu
    tint: tuple = (1.0, 1.0, 1.0)   # nhân màu (đỏ, lục, lam)
    contrast: float = 1.0
    push: float = .0020             # máy tiến dần vào người nói nhanh bao nhiêu
    wide: int = 4                   # cứ mấy câu thoại thì lùi ra cho thấy cả hai người
    rest: int = 0                   # nghỉ thêm sau mỗi câu thoại (khung)
    blood: bool = True
    drone: bool = False             # tiếng nền trầm rờn rợn
    dub: float = 1.0                # độ to của tiếng va chạm


GENRES = {
    "wuxia": Genre("kiếm hiệp, tiên hiệp",
        "Sức mạnh nào cũng có giá: dùng chiêu lớn thì kiệt sức, bị thương thì mang vết thương sang cảnh sau. Cao thủ nói ít, ra tay một lần là đổi thế trận. "
        "Trước trận lớn có một nhịp lặng để hai bên nhìn nhau. Thầy trò, nghĩa khí, món nợ cũ là lý do đánh, không đánh vì thích đánh."),
    "action": Genre("hành động",
        "Mỗi trận có mục tiêu cụ thể và đồng hồ đếm ngược: phải lấy được gì, trước khi điều gì xảy ra. Người xem luôn biết ai đang ở đâu, mất gì nếu thua. "
        "Mỗi hiệp đánh ngắn, hiệp sau khó hơn hiệp trước. Thoại cụt, nói trong lúc đang làm việc khác.",
        contrast=1.06, push=.0028, wide=3, dub=1.15),
    "horror": Genre("kinh dị",
        "Sợ đến từ điều chưa thấy: cho dấu hiệu nhỏ sai lạ trước, thứ đáng sợ xuất hiện muộn và ngắn. Trả một lần giật mình sớm rồi bắt người xem chờ lâu hơn. "
        "Dùng nhiều bước wait, thoại nhỏ, câu bỏ lửng, một người ở một mình. Nơi tưởng an toàn thì không an toàn. Không đánh nhau tay đôi trừ lúc cuối.",
        sat=.62, tint=(.90, 1.0, 1.06), contrast=1.10, push=.0036, wide=2, rest=14, drone=True),
    "comedy": Genre("hài",
        "Cười vì một người nghiêm túc theo đuổi một kế hoạch chắc chắn hỏng. Không ai trong phim biết mình đang buồn cười. Gài trước, trả sau, nhắc lại lần ba thì lệch đi. "
        "Câu chốt ngắn, sau câu chốt để một bước wait cho người xem cười. Đánh nhau là té, hụt, tự hại mình; không ai bị thương thật.",
        sat=1.18, tint=(1.03, 1.02, .98), contrast=.98, push=.0006, wide=2, rest=4, blood=False),
    "drama": Genre("tâm lý, tình cảm",
        "Truyện nằm ở khoảng cách giữa hai người muốn gần nhau mà có điều ngăn lại. Mỗi cảnh một người muốn điều gì đó và người kia không cho. "
        "Lời nói lảng đi, sự thật lộ ra ở câu cuối. Để người nghe im một nhịp (wait) trước khi trả lời. Hầu như không đánh nhau.",
        sat=.92, tint=(1.03, 1.0, .97), push=.0016, wide=5, rest=10),
    "detective": Genre("trinh thám",
        "Mỗi cảnh thêm một manh mối hoặc bẻ gãy một giả thuyết, và người xem phải thấy manh mối trước khi có lời giải. Ai cũng giấu một điều. "
        "Hỏi đáp như đấu trí: câu hỏi vòng, câu trả lời thật nhưng thiếu. Lời giải phải dùng đúng chi tiết đã xuất hiện.",
        sat=.72, tint=(1.04, 1.0, .92), contrast=1.10, wide=3, rest=6, drone=True),
    "scifi": Genre("khoa học viễn tưởng",
        "Chỉ đổi MỘT quy luật của thế giới rồi theo tới cùng xem con người trả giá gì. Quy luật được thấy qua việc dùng nó, không giảng giải. "
        "Cổ vật, trận pháp, chưởng là công nghệ của thế giới đó và có giới hạn rõ. Người nhỏ bé trước thứ khổng lồ.",
        sat=.88, tint=(.93, 1.0, 1.08), contrast=1.05, push=.0014, wide=3, drone=True),
    "fairy": Genre("cổ tích, thiếu nhi",
        "Kể cho trẻ em nghe: câu ngắn, tốt xấu rõ ràng, có phép lặp ba lần, có thử thách và phần thưởng, kết có hậu kèm một bài học tự thấy, không giảng đạo. "
        "Kẻ xấu bị thua chứ không chết. Người kể chuyện dẫn dắt nhiều hơn thoại.",
        sat=1.12, tint=(1.03, 1.02, 1.0), contrast=.97, push=.0010, rest=4, blood=False),
}


def style(key) -> Genre:
    return GENRES.get(key) or GENRES["wuxia"]


def grade(f, g: Genre):
    """Chỉnh màu cả khung theo thể loại; kiếm hiệp giữ nguyên màu gốc."""
    if g.sat == 1 and g.contrast == 1 and g.tint == (1.0, 1.0, 1.0):
        return f
    luma = np.array([.114, .587, .299]) * (1 - g.sat)
    m = (np.eye(3) * g.sat + luma) * (np.array(g.tint[::-1])[:, None] * g.contrast)
    return cv2.transform(f, np.column_stack([m, np.full(3, 118 * (1 - g.contrast))]))
