"""Luật để người xem hiểu và bị cuốn theo: thoại đủ ý, tin quan trọng có người đón nhận, mỗi cảnh có điều đáng xem. Dùng chung cho AI trong app và câu lệnh chép ra AI ngoài."""
SCENE_SECONDS = 30   # một cảnh trung bình dài chừng này; ngắn hơn thì chưa kịp hiểu đã qua cảnh khác
WORDS_A_SECOND = 2.3  # tổng thoại và lời kể tính trên cả độ dài phim
LONG_LINE = 34       # câu dài hơn chừng này tiếng thì nghe hụt hơi
SHORT_TALK = 11.0    # trung bình một câu dưới chừng này tiếng là cuộc nói chuyện bị cụt


def scenes_for(minutes: float) -> int:
    return min(30, max(2, round(minutes * 60 / SCENE_SECONDS)))


def words_for(minutes: float) -> tuple[int, int]:
    mid = minutes * 60 * WORDS_A_SECOND
    return round(mid * .85 / 10) * 10, round(mid * 1.1 / 10) * 10


GUIDE = """NGƯỜI XEM PHẢI HIỂU NGAY LẦN NGHE ĐẦU TIÊN (luật cao nhất, đứng trên mọi luật về câu ngắn, câu hay):
- Người xem không đọc kịch bản, không nhớ tập trước, chỉ nghe MỘT lần. Câu nào phải nghe lại mới hiểu là câu hỏng.
- Nói rõ sự việc TRƯỚC, ví von hay cảm xúc SAU. Không để một câu ví von đứng thay cho câu trả lời.
- Hỏi gì đáp nấy cho trọn: ai, cái gì, vì sao. Không đáp bằng một mảnh câu rồi bỏ đó, trừ khi nhân vật cố ý giấu, và khi đó người nghe phải nhận ra và hỏi tới.
- TIN QUAN TRỌNG (bị thương, mất mát, bí mật, quyết định, manh mối) phải đi đủ bốn nhịp, không được nhảy: (1) hỏi hoặc phát hiện; (2) nói rõ chuyện gì đã xảy ra; (3) người nghe phản ứng: sững lại, lo, không tin, hỏi thêm; (4) điều đó làm họ quyết định hay sợ điều gì tiếp theo.
- Đang nói dở chuyện này thì không ai được nhảy sang chuyện khác. Muốn chuyển thì phải có câu nối hoặc một biến cố cắt ngang.
- Vết thương ảnh hưởng tới cốt truyện thì phải nói thẳng nó làm người đó mất gì ("không cầm kiếm được nữa"), rồi mới tới khí phách.
- Tên riêng, vật lạ, chiêu lạ nhắc lại sau một lúc thì kèm vài chữ cho nhớ ("Song Diện, kẻ biết mượn mặt người khác").
Ví dụ sửa (chỉ để hiểu cách làm, đừng chép):
  Dở, ba câu ba chuyện: "Tay cậu có thấy ấm lên chút nào không?" / "Không. Như tay của người khác vậy." / "Có ai gọi đâu, sao sấm vẫn đáp?"
  Được: "Tôi vừa châm kim vào đầu ngón tay cậu. Cậu có thấy đau không?" / "Không đau. Cậu châm từ lúc nào, tôi cũng không hay." / "Kim cắm sâu như vậy mà không đau sao? Bạch Dao, cánh tay cậu ấy... còn cứu được không?" / "Còn. Nhưng kinh mạch đã bị sấm sét làm tổn thương. Không chữa kịp thì cả đời này, tay phải cậu ấy không cầm kiếm được nữa." / "Sư phụ còn chưa tìm thấy, mà đến thanh kiếm tôi cũng không cầm nổi." / "Vẫn còn một cách. Bên kia rừng trúc có suối thuốc, chữa được kinh mạch. Trời vừa sáng, chúng ta lên đường."
- DÙNG TỪ: rõ nghĩa không có nghĩa là nói như chuyện đời thường. Viết xong ý thì đọc lại từng chữ: có đúng thời, đúng thể loại, đúng người nói không; chữ nào thô, lửng lơ hay thừa ("hỏng rồi", "của ai khác", "thấy gì cả") thì thay bằng chữ gọn và có khí vị, nhưng người bình thường nghe vẫn hiểu ngay. Hệ quả nói trong câu phải hợp lý với việc vừa xảy ra.

CUỐN NGƯỜI XEM THEO CHUYỆN:
- Cả tập trả lời MỘT câu hỏi lớn mà người xem hiểu và lo cùng nhân vật (cứu được cánh tay không, sư phụ là thật hay giả). Câu hỏi đó phải rõ trong 40 giây đầu, càng về sau càng khó, và được trả lời ở cao trào.
- Trong mỗi cảnh: ai muốn gì, ai hay điều gì cản lại, và cuối cảnh có một điều mới làm người xem muốn xem tiếp (biết thêm một nửa sự thật, một lựa chọn khó, một mối nguy tới gần).
- Ít cảnh mà sâu hơn nhiều cảnh mà lướt. Cảnh nói chuyện chính có 6–10 câu qua lại, có lúc đồng ý, có lúc cãi, có lúc im rồi mới nói thật. Mỗi tập có ít nhất hai cảnh như vậy.
- Trước trận đánh, người xem phải biết thua thì mất gì. Trong trận có câu nói làm đổi cách đánh, không chỉ doạ nhau.
- Để nhân vật nhầm, giận, hối hận và sửa sai. Người xem nhớ con người, không nhớ chiêu thức.
- Mỗi nhân vật chính có một lúc nói điều thật lòng gắn với một kỷ niệm cụ thể, không nói chung chung.
"""
