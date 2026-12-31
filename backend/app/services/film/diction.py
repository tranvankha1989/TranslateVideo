"""Văn phong đúng thể loại: truyện kiếm hiệp mà nói "rách tay", "nghỉ tám ngày" thì nghe như chuyện đi khám bệnh."""
import re
import unicodedata

WUXIA = [  # (mẫu nhận ra, nên nói thế nào)
    (r"\b(gân|kinh mạch|tay|vai|chân|ngực)( của)?( \w+){0,2} (sẽ |lại |đã |bị |dễ )*rách\b|\brách (lại |mất |hết )*(tay|gân|vai|da|thịt)\b|\brách lại\b|\bdễ rách\b", "vết thương cũ tái phát; kinh mạch lại tổn thương; động tới thương thế"),
    (r"\b(cánh )?tay( \w+)? (bị )?hỏng\b|\bhỏng (cánh |một )*tay\b|\btay hỏng\b", "cánh tay mang thương tích; tay phải chưa thể vận lực"),
    (r"\b(nghỉ|lành|khỏi|dưỡng)\b[^.!?]{0,22}\b(\d+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|vài|mấy) (ngày|hôm|tuần|tháng)\b|\b(\d+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười) (ngày|tuần|tháng)( nữa)?\b[^.!?]{0,22}\b(mới lành|mới khỏi|là lành|là khỏi)\b"
     r"|\bphải (\d+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười) (ngày|tuần|tháng), (không|chứ)", "phải tịnh dưỡng một thời gian; thương thế chưa lành, chưa thể động võ (đừng đếm ngày như giấy nghỉ ốm)"),
    (r"\b(sườn|bụng|lưng|tay|chân|vai|ngực|đầu|người)( của)?( (tôi|ta|con|đệ|huynh|muội|tớ|mình))? (đang |vẫn |còn )*(đau|nhức|ê) (lắm|quá|ghê|dữ|kinh khủng)\b|\bđau (chết đi được|muốn chết|không chịu nổi)\b", "chút sức cuối cùng này có lẽ chỉ đủ cho một đòn; ta còn trụ được (nói về quyết định, đừng kể chỗ đau)"),
    (r"\bmượn (cái |gương |khuôn )?mặt\b", "giả dạng, mạo danh, thuật dịch dung (Ngươi dám giả dạng sư phụ ta!)"),
    (r"\b(bước|đi|giẫm|vượt) qua (ta|tôi|chúng ta|người ta|bọn ta) (trước|đã)\b", "bước qua xác ta trước đã"),
    (r"\bmang thương\b(?! (tích|thế|tật))", "đang bị trọng thương; mang thương tích (chỉ nghe \"mang thương\" thì tưởng đang vác cây thương)"),
    (r"\b(còn |có |cậu |huynh |muội |ngươi )*(thấy )?(đau|lạnh|nhức|khó chịu|tê) (ở )?(chỗ|đâu|chỗ nào)( nào)?( không| nữa không)\b|\bhết (đau|lạnh|nhức) rồi\b", "hàn khí đã tan, thương thế đã ổn, nhớ vận công điều tức (đừng hỏi đáp như đi khám bệnh)"),
    (r"\b(đi lại|ăn uống|sinh hoạt) (được )?(như )?bình thường\b|\bđi lại được như thường\b", "thương thế đã ổn, chân khí đã thông"),
    (r"\b(bác sĩ|y tá)\b", "đại phu, thầy thuốc"),
    (r"\bbệnh viện\b", "y quán"),
    (r"\b(phẫu thuật|tiêm thuốc|vi trùng|nhiễm trùng|băng gạc)\b", "trị thương, bôi thuốc, vết thương nhiễm độc, dải băng"),
    (r"\b(năng lượng|siêu năng lực)\b", "chân khí, nội lực, linh lực"),
    (r"\b(kỹ năng|skill)\b", "chiêu thức, tuyệt kỹ"),
    (r"\b(\d+|một|hai|ba|bốn|năm|mười|vài|mấy) (phút|giây|tiếng đồng hồ|mét|ki-?lô-?mét|cây số)\b", "một khắc, một nén nhang, một canh giờ; vài bước, vài trượng, mấy dặm"),
    (r"\bhèn (gì|chi)\b", "thảo nào"),
    (r"\b(tính|làm) sao (bây )?giờ\b|\b(giờ|cậu|huynh|muội|ngươi|mình|chúng ta) (định )?tính sao\b", "định liệu thế nào; nên đi nước nào"),
    (r"\b(cậu|bạn|anh|em) (giỏi|siêu|đỉnh) (lắm|quá|thật|ghê)\b|\b(quá đỉnh|đỉnh quá|xịn)\b", "khen bằng việc người đó đã làm được (Một mình giữ được cửa ải này, ta phục cậu.)"),
    (r"\blỗi( này)? (là )?(của|tại|do) (tôi|ta|mình|tớ)\b", "chuyện này do ta mà ra; là ta liên luỵ mọi người"),
    (r"\b(tóm lại|nói chung|về cơ bản|cụ thể là|thật ra thì|kiểu như)\b", "nói thẳng vào việc, bỏ chữ đệm"),
    (r"\b(căng thẳng quá|áp lực quá|bình tĩnh lại đi|không vấn đề gì)\b", "chớ rối lòng; hãy định thần; việc ấy không ngại"),
    (r"\b(ok|oke|okay|sếp|cảnh sát|stress|đồng chí|đội hình|cập nhật|thông tin liên lạc)\b", "một cách nói của người giang hồ"),
]
TABLES = {"wuxia": [(re.compile(rule), better) for rule, better in WUXIA]}
STYLES = {  # văn phong bắt buộc: giọng nói của cả thế giới trong phim, kèm một cặp dở, được
    "wuxia": """- Người giang hồ nói gọn, có khí phách, trọng nghĩa; lời nặng nói nhẹ. Dễ hiểu nhưng phải có khí vị kiếm hiệp, không như chuyện đời thường hay phòng khám.
- Thương tích: "vết thương cũ tái phát", "kinh mạch tổn thương", "thương thế chưa lành", "nội thương". KHÔNG viết "rách tay", "gân rách", "tay hỏng".
- Dưỡng thương: "phải tịnh dưỡng", "chưa thể vận công", "chưa thể động võ". KHÔNG đếm ngày kiểu "nghỉ tám ngày chứ không phải bốn ngày".
- Sức mạnh: chân khí, nội lực, kiếm khí, chiêu thức. Thời gian, khoảng cách: một khắc, một nén nhang, canh ba, vài trượng, mấy dặm. Người chữa bệnh là đại phu.
- Câu nói THƯỜNG NGÀY giữa bạn đồng hành cũng phải đúng giọng, đây là chỗ hay lạc nhất. Giữ cách xưng hô đã ghi ở từng nhân vật (kể cả "tôi, cậu") và tính hài hước của họ, chỉ đổi cách nói:
  hiểu ra: "Thảo nào...", không "Hèn gì...". Hỏi ý: "Cậu định liệu thế nào?", không "Giờ tính sao?". Nhận lỗi: "Chuyện này do tôi mà ra.", không "Lỗi của tôi.".
  Khen: nói việc người đó làm được, "Một mình cậu chặn được cả toán ấy, tôi phục.", không "Cậu giỏi lắm.". Trấn an: "Chớ rối lòng, còn người là còn cách.", không "Bình tĩnh đi, không sao đâu.".
  Khinh địch: "Chút công phu ấy mà cũng dám cản đường ta?", không "Yếu quá.". Bàn việc: nói thẳng ai làm gì, bỏ chữ đệm "tóm lại", "nói chung".
- Mỗi câu một, hai chữ như vậy là đủ; đừng chất đầy từ Hán Việt hiếm gặp.
  Dở: "Gân rách lại rồi. Lần này phải một tháng, không phải tám ngày nữa đâu."  Được: "Vết thương cũ tái phát, kinh mạch cũng bị động tới. Lần này phải tịnh dưỡng, chưa cầm kiếm được đâu.\"""",
    "action": """- Câu ngắn, dứt khoát, nói trong lúc đang làm: lệnh, cảnh báo, tính toán. Không văn hoa, không triết lý giữa lúc nguy hiểm.
  Dở: "Ta cảm thấy nơi này ẩn chứa hiểm nguy khôn lường."  Được: "Có người trên mái. Đi sát tường, đừng dừng.\"""",
    "horror": """- Nói nhỏ, ngập ngừng, bỏ lửng đúng chỗ sợ; tả điều sai lạ bằng chi tiết đời thường chứ không kêu lên là đáng sợ.
  Dở: "Ghê quá, ở đây có ma!"  Được: "Cửa này lúc nãy tôi khoá rồi mà.\"""",
    "comedy": """- Người nói rất nghiêm túc về một chuyện vô lý; câu chốt ngắn và nằm cuối. Không tự khen mình hài, không giải thích câu đùa.
  Dở: "Ha ha, tôi vụng về quá đi!"  Được: "Kế hoạch vẫn đúng. Chỉ có cái thang là sai.\"""",
    "drama": """- Lời đời thường, kìm nén; điều muốn nói giấu sau chuyện nhỏ. Không đọc tên cảm xúc, không nói như văn viết.
  Dở: "Trái tim con tan nát vì sự ra đi của cha."  Được: "Con vẫn để phần cơm cho cha. Quen tay rồi.\"""",
    "detective": """- Tỉnh, chính xác: giờ nào, ở đâu, vật gì. Câu hỏi vòng, câu trả lời thật mà thiếu. Không đoán bừa, không phán như thần.
  Dở: "Tôi linh cảm hắn là hung thủ!"  Được: "Trời mưa cả đêm. Sao đế giày ông khô?\"""",
    "scifi": """- Người trong thế giới đó nói về công nghệ như chuyện thường ngày, gọi tên gọn, không giảng bài. Không dùng chữ kiếm hiệp như giang hồ, chân khí.
  Dở: "Đây là lò phản ứng, hoạt động theo nguyên lý..."  Được: "Lõi còn bốn phần trăm. Tắt đèn đi, để dành mà thở.\"""",
    "fairy": """- Lời kể êm, có nhịp, dễ nhớ như bà kể cháu nghe; câu ngắn, chữ giản dị, vật cũng biết nói. Không máu me, không chữ khó, không mỉa mai.
  Dở: "Kẻ thù tàn sát dân làng."  Được: "Lão phù thuỷ thổi một cái, cả làng ngủ mất.\"""",
}


NAMES = {"wuxia": "KIẾM HIỆP", "action": "HÀNH ĐỘNG", "horror": "KINH DỊ", "comedy": "HÀI HƯỚC", "drama": "TÂM LÝ", "detective": "TRINH THÁM", "scifi": "VIỄN TƯỞNG", "fairy": "CỔ TÍCH"}


def guide(genre: str) -> str:
    """Lời dặn văn phong cho AI viết kịch bản."""
    return (f"VĂN PHONG BẮT BUỘC CỦA THỂ LOẠI {NAMES.get(genre, NAMES['wuxia'])} (mọi câu thoại và lời kể; câu nào nghe lạc sang thể loại khác hay như chuyện đời thường thời nay thì phải viết lại, kể cả khi đúng ngữ pháp):\n"
            f"{STYLES.get(genre, STYLES['wuxia'])}\n")


def lapses(genre: str, text: str) -> list[tuple[str, str]]:
    """Những chữ lạc thể loại trong một câu: (chữ đó, nên nói thế nào)."""
    text = unicodedata.normalize("NFC", text or "").lower()
    return [(m.group(0), better) for rule, better in TABLES.get(genre, []) if (m := rule.search(text))]
