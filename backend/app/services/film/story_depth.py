"""Luật để người xem hiểu và bị cuốn theo: thoại đủ ý, tin quan trọng có người đón nhận, mỗi cảnh có điều đáng xem. Dùng chung cho AI trong app và câu lệnh chép ra AI ngoài."""
SCENE_SECONDS = 30   # một cảnh trung bình dài chừng này; ngắn hơn thì chưa kịp hiểu đã qua cảnh khác
WORDS_A_SECOND = 2.3  # tổng thoại và lời kể tính trên cả độ dài phim
LONG_LINE = 34       # một câu (tới dấu chấm) dài hơn chừng này tiếng thì nghe hụt hơi; hai câu trọn ý trong một lượt nói thì không sao
SHORT_TALK = 9.0    # trung bình một câu dưới chừng này tiếng là cuộc nói chuyện bị cụt
TOO_SHORT = .6       # số phút người dùng chọn chỉ là mong muốn; ngắn hơn chừng này phần mới coi là còn thiếu ý
WISH = ("Số phút này chỉ là MONG MUỐN, không phải giới hạn. Đủ ý và người xem nghe một lần là hiểu mới là điều phải đạt: chuyện cần dài hơn thì cứ viết dài hơn, "
        "không cắt lời giải thích, không rút cụt cuộc nói chuyện cho vừa giờ; chuyện đã trọn mà ngắn hơn thì dừng, không thêm câu thừa cho đủ giờ.")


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
- Vết thương ảnh hưởng tới cốt truyện thì phải nói thẳng nó làm người đó mất gì, rồi mới tới khí phách.
- Tên riêng, vật lạ, chiêu lạ nhắc lại sau một lúc thì kèm vài chữ cho nhớ ("Lão Hắc, kẻ giữ chìa khoá kho lương").
- ĐIỀU BÍ ẨN CŨNG PHẢI HIỂU ĐƯỢC PHẦN VỎ: một cái tên bị cấm nhắc, một nghi thức, một lời nguyền, một nguồn sức mạnh thì ngay lần nhắc đầu của MỖI tập phải có một câu nói thẳng ba điều: đó là ai hay là gì; làm vậy thì chuyện gì xảy ra; phải trả giá gì. Chỉ được giấu phần VÌ SAO. Người xem không biết ba điều đó thì mỗi lần nghe lại chỉ thêm bực.
  Dở, nhắc mãi mà không ai hiểu: "Đừng bao giờ thổi chiếc còi ấy!"  Được: "Chiếc còi ấy gọi bầy sói trên núi xuống. Chúng cứu người thổi, nhưng sáng hôm sau người đó không còn nghe thấy gì nữa."
- Một điều bí ẩn hay một thương tích không được nhắc đi nhắc lại nguyên xi. Mỗi lần nhắc phải thêm được một điều mới; không có gì mới thì đừng nhắc. Đã nhắc qua hai tập thì tập này phải trả lời hẳn một phần.
Ví dụ sửa (chỉ để hiểu cách làm, đừng chép):
  Dở, ba câu ba chuyện: "Cửa có khép không?" / "Như cửa nhà người khác vậy." / "Ai đã ghé qua đây?"
  Được: "Lúc đi tôi đã cài then. Sao bây giờ cửa lại mở toang?" / "Then còn nguyên, không có dấu cạy. Người này có chìa khoá." / "Chìa khoá chỉ có hai chiếc, tôi giữ một, chiếc kia là của huynh. Huynh đưa cho ai rồi?" / "Tôi đánh rơi từ hôm kia. Tôi không dám nói, vì sợ cậu giận." / "Vậy là hai ngày nay có người ra vào nhà ta mà không ai hay. Xem lại xem, trong nhà mất thứ gì."
  Ví dụ trong các luật chỉ dạy CÁCH viết. Không lấy tình huống, đồ vật, câu chữ của ví dụ đưa vào phim.
- DÙNG TỪ: rõ nghĩa không có nghĩa là nói như chuyện đời thường. Viết xong ý thì đọc lại từng chữ: có đúng thời, đúng thể loại, đúng người nói không; chữ nào thô, lửng lơ hay thừa ("hỏng rồi", "của ai khác", "thấy gì cả") thì thay bằng chữ gọn và có khí vị, nhưng người bình thường nghe vẫn hiểu ngay. Hệ quả nói trong câu phải hợp lý với việc vừa xảy ra.

TÂM TRẠNG PHẢI THẤY ĐƯỢC, KHÔNG TỰ KHAI BẰNG MIỆNG (người xem chê nhân vật cứ nói ra mình sợ, mình buồn, nghe rất sến):
- Ai có từ ba câu nói mang cảm xúc sợ hãi thì trong tập phải có ít nhất một dòng [Run sợ] hoặc [Nấp sau lưng] của chính người đó.
- Người đang sợ không bình luận về nỗi sợ của mình. Sợ thì khựng lại, lùi, co người mà run, nấp sau lưng bạn, làm rơi đồ, nói lắp nửa câu rồi thôi, chối, giục mọi người đi. Giận thì siết tay, im hoặc nói nhỏ đi. Buồn, hối hận thì cúi gằm, lảng mắt, làm một việc vụng về. Thương bạn thì đứng chắn, nhường đồ, giấu vết thương của mình.
- Cách làm: hành động trước ([Run sợ], [Nấp sau lưng] A → B, [Siết chặt tay], [Cúi gằm mặt], [Đi tiếp], [Rời đi]...), sau đó nếu cần mới tới MỘT câu ngắn nói về việc trước mắt, không nói về cảm xúc.
- Chọn cử chỉ theo nguyên nhân và theo người: gặp kẻ mạnh hơn hẳn thì chân run không bước nổi; nghe tiếng lạ thì khựng lại nhìn quanh; người hay sợ mà lần này vẫn bước lên thì run nhưng không lùi, đó là lúc đáng nhớ nhất. Người gan dạ không run vì chuyện nhỏ. Cùng một cử chỉ không dùng quá hai lần một tập.
- Hài hước cũng bằng việc làm: miệng bảo không sợ mà đã nấp sau lưng bạn từ lúc nào.
  Dở: "Tôi sợ quá, chân tôi run hết cả rồi, hắn đáng sợ lắm!"  Được: [Run sợ] rồi "Cửa sau... cửa sau còn mở không?"
  Dở: "Ta giận ngươi lắm!"  Được: [Siết chặt tay] rồi "Ngươi về đi. Ta không muốn nói lúc này."

THƯƠNG TÍCH PHẢI CÓ ĐẦU CÓ CUỐI (người xem rất ngán khi ai cũng mang thương tích từ đầu tới cuối phim):
- VẾT THƯƠNG NHẸ (trúng chiêu, chảy máu, trầy xước): đánh xong thì người biết chữa thương chữa ngay tại chỗ, ai bị thương cũng được chữa, một dòng [Băng bó] và một, hai câu nói, rồi LÀNH HẲN. Từ đó không nhắc lại, không yếu đi vì nó nữa.
- VẾT THƯƠNG NẶNG (đứt kinh mạch, trúng độc, nội thương) chỉ dùng khi nó là một phần của cốt truyện. Khi đó phải có câu chuyện chữa trị riêng: vì sao cách thường không chữa được, cần thứ gì hay cần ai, phải trả giá gì để có; và chữa khỏi trong 1–2 tập bằng một cảnh đáng nhớ, có dòng [Hồi phục].
- Mỗi lúc cả nhóm chỉ có nhiều nhất MỘT người mang thương tích nặng. Tập trước đã để ai mang thương tích nặng thì tập này chữa dứt trong một cảnh, rồi chuyện chính phải là chuyện khác. Đã lành thì không tái phát. Cả bộ phim rất hiếm khi dùng lại kiểu này.
- Không lấy "tay chưa lành", "thương thế chưa khỏi" làm lý do lặp đi lặp lại. Cái giá của một trận đánh có thể là mất đồ vật, mất thời gian, mất lòng tin, lộ bí mật, không nhất thiết là bị thương.

LỜI NÓI PHẢI ĐỦ CHỮ, ĐỦ Ý:
- Câu thách thức nói cho trọn: "Muốn lấy thì bước qua xác ta trước đã!", không viết "bước qua ta trước".
- Tránh chữ nghe nhầm nghĩa vì người xem chỉ NGHE: "mang thương" nghe như vác cây thương, viết "đang bị trọng thương".
- CHUYỆN NẶNG THÌ KHÔNG NÓI LƯỚT: lừa dối, thú nhận, xin lỗi, tha thứ, chia tay, hy sinh, đổi phe, từ bỏ hay phá huỷ một kỷ vật phải có ít nhất 4 câu qua lại, phần lớn trên 11 tiếng: có người hỏi hay trách; người kia giấu, cãi hoặc im; nói thật lòng một điều cụ thể; người nghe giằng co rồi mới quyết định. Lỗi càng nặng càng khó tha: nói rõ lỗi ấy suýt gây ra điều gì, và vì sao vẫn tha.
  Dở: "Tôi đã lừa huynh." / "Ngươi dám nhận lỗi, ta tha."  Được: "Đêm qua huynh hỏi, tôi đã nói dối." / "Ngươi có biết vật này rơi vào tay chúng thì ra sao không?" / "Tôi biết. Nhưng lúc ấy, tôi chỉ nghĩ tới mạng sống của em tôi." / "Nếu là ta, có lẽ ta cũng khó chọn khác. Lần này, ta vẫn tin ngươi."
- KHÔNG AI TIN HAY CHO QUÁ DỄ: giao vật quý, nói bí mật, nghe theo người khác thì phải nghi hoặc hỏi lại ít nhất một lần, và người kia phải đáp được. Kẻ nói dối thì để lộ một chi tiết nhỏ mà người xem nhận ra.
- ĐIỀU VỪA HIỂU RA PHẢI NÓI TRỌN: trước đây tưởng gì, thật ra là gì, vì thế bây giờ làm gì.
  Dở: "Phải rồi. Ra là vậy."  Được: "Bao năm nay tôi tưởng ông ấy bỏ rơi chúng tôi. Thật ra ông ấy đi để dụ bọn chúng ra xa. Tôi phải đi xin lỗi ông ấy."
- GỌI THẲNG TÊN: câu quan trọng không dùng "nó", "chuyện đó", "cái đó", "thứ ấy" khi vừa nhắc hai thứ. Dở: "Ta không cần nó nữa."  Được: "Tấm lệnh bài này, ta không cần nữa." Kẻ địch gây ra chuyện gì thì nói rõ là hắn gây ra ("Chính ta đã đốt kho lương"), không nói vòng ("Kho lương là do ta lo").
- Câu cuối tập là câu người xem nhớ lâu nhất: nhân vật nói ra điều vừa hiểu, rồi hỏi điều còn đau đáu. Không kết bằng câu cụt.
  Dở: "Là ông ấy."  Được: "Hoá ra người viết lá thư này chính là ông ấy. Vậy người đang ngồi ở nhà tôi là ai?"

CUỐN NGƯỜI XEM THEO CHUYỆN:
- Cả tập trả lời MỘT câu hỏi lớn mà người xem hiểu và lo cùng nhân vật (người bị vu oan có thoát tội không, ai trong nhóm đã báo tin cho địch). Câu hỏi đó phải rõ trong 40 giây đầu, càng về sau càng khó, và được trả lời ở cao trào.
- Trong mỗi cảnh: ai muốn gì, ai hay điều gì cản lại, và cuối cảnh có một điều mới làm người xem muốn xem tiếp (biết thêm một nửa sự thật, một lựa chọn khó, một mối nguy tới gần).
- Ít cảnh mà sâu hơn nhiều cảnh mà lướt. Cảnh nói chuyện chính có 6–10 câu qua lại, có lúc đồng ý, có lúc cãi, có lúc im rồi mới nói thật. Mỗi tập có ít nhất hai cảnh như vậy.
- Trước trận đánh, người xem phải biết thua thì mất gì. Trong trận có câu nói làm đổi cách đánh, không chỉ doạ nhau.
- Để nhân vật nhầm, giận, hối hận và sửa sai. Người xem nhớ con người, không nhớ chiêu thức.
- Mỗi nhân vật chính có một lúc nói điều thật lòng gắn với một kỷ niệm cụ thể, không nói chung chung.
"""
