"""Lý lẽ của câu chuyện, dùng cho mọi thể loại: ai biết gì nhờ đâu, kỳ hạn, luật truyện tự đặt ra, lời nói và hình phải khớp.

AI viết cả tập một lượt nên biết trước mọi chuyện, hay để nhân vật nói ra điều chỉ người viết biết. Chỉ dặn "tự soát, không in ra"
thì không ai biết nó có soát hay không, vì vậy phải viết SỔ LÝ LẼ ra trước rồi mới viết kịch bản theo sổ đó.
"""
import re
import unicodedata

from . import fresh

HEAD = "SỔ LÝ LẼ"
GUIDE = """LÝ LẼ PHẢI ĐỨNG VỮNG (áp dụng cho mọi thể loại phim; người viết biết trước cả câu chuyện nên rất hay phạm):
- BIẾT NHỜ ĐÂU: nhân vật chỉ nói ra điều đã tự thấy, được người khác nói cho, hoặc suy ra từ dấu vết có trên phim. Phe mình cũng vậy, không riêng kẻ địch. Mới đoán thì nói như đang đoán ("hẳn là", "có lẽ"), không gọi đúng tên kẻ mình chưa gặp.
  Dở: thấy dấu chân đã nói ngay tên kẻ chủ mưu.  Được: "Dấu chân đi thẳng về phía đó. Hẳn có kẻ đã hẹn cậu ấy."
- BIẾT THÌ NÓI NGAY: ai biết tin quan trọng thì nói ở lần gặp gần nhất, hoặc có lý do giấu mà người xem thấy được. Không để tới lúc truyện cần mới "nhớ ra" là đã thấy từ trước.
- KỲ HẠN: đã nói hạn chót (trước gà gáy, trong ba ngày, trước giờ xử án) thì các cảnh sau phải cho biết còn bao lâu. Đang gấp mà dừng lại nghỉ, nói chuyện dài, đi vòng thì phải có câu nói vì sao vẫn kịp hoặc vì sao buộc phải dừng. Việc làm song song ở hai nơi phải đủ giờ để xong.
- LUẬT ĐÃ ĐẶT RA THÌ GIỮ: đã nói "vĩnh viễn", "không ai phá được", "hết giờ là mất" thì tới cuối phải đúng như vậy. Nhân vật thoát được thì lý do phải gài từ trước và có người nói rõ ra; không tự nhiên khỏi, tự nhiên may mắn.
- DẤU HIỆU ĐI KÈM: truyện đã nói hễ có việc này thì có dấu hiệu kia (cầm vật ấy lên là đèn tắt, kẻ ấy tới là chó sủa) thì LẦN NÀO việc đó xảy ra trên phim cũng có dòng [Hiệu ứng] của dấu hiệu ngay sau, kể cả ở cảnh cuối. Lần nào không có thì phải có người nhận ra và nói vì sao.
- NÓI GÌ THÌ PHẢI THẤY: nói cầm cự, chờ đợi, tìm kiếm, vất vả thì từ lúc nói tới lúc xong phải có ít nhất một, hai việc cho thấy điều đó, có lúc tưởng hỏng. Không nói xong là được ngay.
- NGUY HIỂM CÔNG BẰNG: thứ làm hại được người khác (nước lũ, lửa, thuốc nổ, chất độc) thì cũng làm hại được người đứng ngay cạnh. Họ phải tránh trước, và có câu nói hay hành động cho thấy.
- MẤU CHỐT PHẢI DIỄN ĐƯỢC: điều quyết định thắng thua, điều người xem nhớ nhất của tập phải là hành động, chiêu thức có trong app. App KHÔNG diễn được đổi vũ khí sang tay kia, nét mặt nhỏ, chi tiết nhỏ trên đồ vật. Muốn dùng những thứ đó thì chỉ để trong lời nói, không lấy làm mấu chốt.
- CÁCH DỄ NHẤT PHẢI BỊ CHẶN: ở mỗi chỗ khó, nghĩ xem người xem sẽ bảo "sao không làm thế này cho xong" (dùng phép, đồ, người mà nhóm đang có sẵn; kẻ địch đã có thứ hắn cần thì sao chưa dùng, chưa trốn). Nhân vật phải thử mà không được, hoặc có người hỏi và được trả lời vì sao không được. Đi một mình vào chỗ nguy hiểm khi có bạn ở bên cũng phải nói vì sao.
- KHÔNG BÀN KẾ HOẠCH TRƯỚC MẶT KẺ ĐỊCH: nói ra là hắn đề phòng ngay. Phải hẹn nhau từ cảnh trước, rồi tới lúc đó dùng một câu ám hiệu nghe như chuyện khác.
- ĐỒ VẬT CHÍNH PHẢI HIỆN TRÊN HÌNH: vật mà cả tập xoay quanh thì mỗi lần đổi chủ đều có dòng [Đưa đồ] với đúng tên món trong BẢNG CHỌN, nhất là lúc nhân vật trao nó đi. Lời tả nơi chốn không được trái với lời thoại (nói không có củi thì nơi đó không có hàng rào gỗ).
- CHUYỆN CŨ PHẢI CÓ TRONG PHIM: chỉ nhắc như chuyện đã biết khi nó có trong danh sách các tập trước hoặc đã diễn ở tập này. Chuyện khác (chuyến đi, vết thương, lời hứa, vật lạ, phép bị mất) thì lần nhắc đầu tiên phải nói trọn: chuyện gì, vì sao, hậu quả ra sao.
  Dở: "Sau chuyến đi ấy, anh không còn nghe được nữa."  Được: "Tháng trước anh lao vào hầm mỏ sập để kéo người thợ già ra. Người ấy sống, còn anh từ đó không nghe được nữa."
- MỘT CÂU MỘT TIN: không dồn ba, bốn chuyện vừa xảy ra vào một câu. Đồ quan trọng đổi chủ thì phải thấy hoặc có người nói ai đang giữ. Hai cảnh gần nhau không khuyên cùng một điều, không tha lỗi bằng cùng một câu.
"""
LEDGER = f"""{HEAD}:
- Câu hỏi lớn và câu trả lời: nhân vật chính có làm được điều gì không; cuối tập được hay mất, nhờ việc gì đã gài ở cảnh mấy
- Ai biết gì nhờ đâu: từng tin quan trọng, ai biết đầu tiên, ở cảnh mấy, nhờ thấy hay nghe ai nói; người nào CHƯA biết
- Chuyện cũ nhắc lại: từng chuyện, người xem đã thấy ở tập mấy; chưa thấy ở tập nào thì câu nào, cảnh mấy kể rõ chuyện gì và vì sao
- Kỳ hạn: hạn chót là lúc nào; từng cảnh đang là lúc nào, còn bao lâu; việc cuối cùng xong trước hay sau hạn (không có hạn thì ghi "không có")
- Luật đã đặt ra: những điều truyện nói là không thể, là vĩnh viễn; tới cuối giữ đúng ra sao, ngoại lệ gài ở cảnh mấy; dấu hiệu đi kèm thì liệt kê đủ các cảnh việc đó xảy ra, cảnh nào cũng đã có dòng [Hiệu ứng]
- Cuộc nói chuyện nặng nhất: ở cảnh mấy, ai muốn gì, ai giấu gì, câu nào nói thật, vì sao người kia đổi ý
- Mấu chốt trên hình: điều quyết định cao trào diễn bằng dòng hành động nào trong BẢNG CHỌN
{fresh.LEDGER}
- Chỗ dễ bị bắt bẻ: đi từng cảnh có khó khăn, ghi câu người xem khó tính sẽ hỏi "sao không…" (ít nhất 5 câu), và câu thoại nào ở cảnh mấy trả lời; chưa có câu trả lời thì thêm vào kịch bản"""
ORDER = f"Viết {HEAD} TRƯỚC, ngắn gọn, rồi viết kịch bản đúng theo sổ. Viết xong mà kịch bản lệch với sổ thì sửa kịch bản. App tự bỏ qua phần sổ khi đọc, nên cứ để nguyên trong câu trả lời."
PLAN = ('"ly_le": {"moi": "khuôn chuyện từng tập trước vài chữ; khuôn tập này khác ở đâu, cao trào gỡ bằng cách gì chưa dùng", "cau_hoi": "câu hỏi lớn, câu trả lời, gài ở cảnh mấy", "ai_biet_gi": ["tin quan trọng: ai biết trước, cảnh mấy, nhờ đâu, ai chưa biết"], '
        '"ky_han": "hạn chót, từng cảnh còn bao lâu, xong trước hay sau hạn", "luat": ["điều đã nói là không thể, vĩnh viễn: giữ ra sao"], '
        '"noi_nang": "cuộc nói chuyện nặng nhất: cảnh mấy, ai giấu gì, câu nào nói thật, vì sao người kia đổi ý", "mau_chot": "cao trào diễn bằng bước nào", "bat_be": ["người xem hỏi sao không…: câu nào, cảnh mấy trả lời"]}, ')
REVIEW = ("9) LÝ LẼ giữa các cảnh, dò từng điểm sau, sai là high: từng tin, từng cái tên nhân vật nói ra thì họ biết nhờ đâu, ở cảnh nào; ai biết tin quan trọng từ trước mà giờ mới nói; "
          "hạn chót có được giữ không, đang gấp mà nghỉ thì đã nói lý do chưa, việc làm ở nơi khác có đủ giờ không; điều đã nói là vĩnh viễn hay không thể thì cuối tập có tự nhiên đổi không; việc đã nói là luôn kèm một dấu hiệu mà có lần xảy ra lại thiếu dấu hiệu đó; "
          "nói cầm cự, chờ đợi mà xong ngay; nguy hiểm hại người ở xa mà người đứng cạnh không sao; mấu chốt của tập chỉ có trong lời nói vì app không diễn được (đổi vũ khí sang tay kia); cách giải quyết dễ thấy mà không ai thử hay hỏi tới; bàn kế hoạch ngay trước mặt kẻ địch; đồ vật chính đổi chủ mà không có bước đưa đồ; một câu dồn nhiều tin, hai cảnh nói lại cùng một ý; nhắc một chuyện cũ như thể ai cũng biết mà không tập nào có và cũng không nói rõ vì sao.\n"
          "10) chuyện nặng mà nói lướt: lừa dối, thú nhận, xin lỗi, tha thứ, hy sinh chỉ có hai, ba câu là xong; giao vật quý hay tin người mà không nghi, không hỏi lại; điều vừa hiểu ra không nói trọn; câu quan trọng dùng \"nó\", \"chuyện đó\" không rõ là gì. Sai là high, fix viết hẳn các câu thay.\n" + fresh.REVIEW)
CHECKED = '"do_ly_le": ["dò từng điểm ở mục 9, 10 và 11: đúng hay sai, ở cảnh nào"], '

_HEAD = re.compile(r"^\W*sổ lý lẽ\b", re.I)
_START = re.compile(r"^\W*(?:tên tập\W*:|bối cảnh\W*$)", re.I)


def drop(rows: list[str]) -> tuple[list[str], bool]:
    """Bỏ phần sổ khỏi kịch bản dán vào. Trả về các dòng còn lại và có sổ hay không. Không rõ sổ hết ở đâu thì để nguyên."""
    a = next((i for i, x in enumerate(rows) if _HEAD.match(unicodedata.normalize("NFC", x))), None)
    if a is None:
        return rows, False
    z = next((i for i in range(a + 1, len(rows)) if _START.match(rows[i])), None)
    if z is None:  # quên dòng TÊN TẬP: sổ hết ở đầu đề cảnh viết hoa đầu tiên
        z = next((i for i in range(a + 1, len(rows)) if re.match(r"^[\W_]*CẢNH\s*\d+", rows[i]) and not rows[i].lstrip().startswith("-")), None)
    return (rows if z is None else rows[:a] + rows[z:]), z is not None
