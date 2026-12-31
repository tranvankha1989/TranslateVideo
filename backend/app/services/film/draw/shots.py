"""Khung vẽ: lời tả từng hình để máy vẽ dựng ra, viết ngay dưới mỗi bước của kịch bản.

Máy vẽ vẽ nguyên cả khung, app tự kèm hình mẫu của từng người, vũ khí và nơi chốn (xem frames/plan.py), nên lời tả chỉ ghi dáng của từng người."""
MOST, LONGEST = 8, 600

HOW = """- App nhớ sẵn mặt mũi, quần áo, vũ khí, nơi chốn, ai đứng bên nào, nên KHÔNG tả lại những thứ đó. Chỉ tả điều MỚI ở đúng khoảnh khắc này: dáng người, tay chân, vẻ mặt.
- Mỗi khung là một khoảnh khắc đứng yên như một bức ảnh chụp đúng lúc. Không viết cả chuỗi "rút kiếm rồi lao tới chém"; tách ra mỗi việc một khung.
- Mỗi người 12–25 từ TIẾNG ANH, tả bằng thứ mắt thấy được: người nghiêng về đâu, gối co hay duỗi, từng tay ở đâu, vũ khí chỉ về đâu, mắt và miệng ra sao. Không viết chữ trừu tượng (powerful, heroic, epic), không ví von, không nhắc người khác hay tên chiêu trong lời tả của một người.
- Quay về phía đối thủ: người đứng bên trái ghi facing right, người đứng bên phải ghi facing left. Cả trận không đổi bên khi chưa có khung nào cho thấy hai người lướt qua nhau.
- "va chạm": thứ xung quanh bị ảnh hưởng (bàn vỡ, bụi tung, nước bắn, tuyết bay). Chỉ dùng đồ có trong lời tả của nơi đó; đã vỡ thì các khung sau vẫn vỡ. Không có thì bỏ. "máy": cận mặt / nửa người / toàn thân / toàn cảnh; bỏ trống là toàn thân.
- Trận đánh, tung chiêu phải đọc ra được lực: lấy đà (người thu lại, vũ khí kéo ra sau) → ra đòn (người vươn hết cỡ) → TRÚNG (người bị đánh gập người, mặt nhăn đau, hiện ngay ở khung này) → hậu quả (loạng choạng, chống tay, thở dốc). Hai khung liền nhau phải khác hẳn dáng. Người bị đánh luôn có phản ứng, không đứng trơ.
- Số khung: [Đánh] trận dài 5–6, hiệp ngắn 3–4; [Tung chiêu], [Đòn quyết định], [Thức tỉnh], một mình dẹp cả toán 3–4; [Bị thương], [Ngã], [Luyện tập], [Mở đường] 1–2. Câu thoại chỉ viết 1 khung khi vẻ mặt hay cử chỉ lúc đó quan trọng (nghe tin dữ, nén khóc, trừng mắt), mỗi cảnh nhiều nhất 3 câu; câu thoại khác thì bỏ, app tự lo.
- LỜI NÓI VÀ CỬ CHỈ PHẢI LÀ MỘT: hỏi "câu này đang làm việc gì" rồi mới tả tay chân. Xin phép, chào, tạ ơn: tay phải nắm đấm chạm lòng bàn tay trái xoè, trước ngực, đầu hơi cúi. Chặn đường: duỗi tay, lòng bàn tay đưa ra. Thách đấu: chỉ thẳng vào đối thủ. Từ chối: quay đi, một tay cản. Không để người đang xin mà dang hai tay, người đang doạ mà buông thõng. Vẻ mặt, thứ cầm trên tay cũng phải đúng lúc đó: vừa đánh xong thì vũ khí còn trong tay.
- Người trúng đòn, ngã, thua thì vũ khí văng ra, hạ xuống hoặc chống đất, không giơ lên trời. Câu thoại quay nửa người hoặc toàn thân cho thấy cử chỉ, đừng quay sát mặt.
- Dòng Kể không có Khung vẽ."""

JSON_GUIDE = f"""
KHUNG VẼ (mục "frames" của một bước, không bắt buộc): ["Tên người: lời tả tiếng Anh | Tên người khác: lời tả | va chạm: ... | máy: toàn thân", ...], nhiều nhất {MOST} khung mỗi bước, theo thứ tự thời gian.
{HOW}
Bước đã có frames mà không đổi việc đang diễn thì chép lại y nguyên.
"""


def guide(a: str, b: str) -> str:
    """Phần dặn AI bên ngoài. a, b: hai người đối đầu, để ví dụ dùng đúng tên trong phim."""
    return f"""KHUNG VẼ. Phim được vẽ từng khung hình, nên dưới các dòng hành động có đánh nhau, tung chiêu, bị thương hay cảm xúc mạnh thì viết thêm các dòng "Khung vẽ:", mỗi dòng một khung, theo thứ tự thời gian, đặt NGAY DƯỚI dòng hành động hay câu thoại đó.
{HOW}
Ví dụ dưới một dòng [Đánh] (chỉ là mẫu cách viết, đừng chép dáng này cho mọi trận):
Khung vẽ: {a}: crouched low facing right, weight on the back leg, right hand pulling the weapon behind the hip, left palm forward, eyes narrowed | {b}: upright facing left, chin raised, one eyebrow up, weapon lowered at the side | máy: toàn cảnh
Khung vẽ: {a}: stretched far forward facing right, front knee bent, right arm fully extended, mouth open shouting | {b}: body folded at the waist, thrown backward facing left, eyes squeezed shut, teeth clenched | va chạm: dust bursts from the ground
Khung vẽ: {b}: down on one knee facing left, left hand on the ground, right hand holding the ribs, sweating, looking up | máy: nửa người
"""


def clean(raw) -> list[str]:
    """Nhận khung do AI viết: bỏ thứ không phải chữ, cắt cho vừa."""
    rows = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
    return [" ".join(x.split())[:LONGEST] for x in rows if isinstance(x, str) and x.strip()][:MOST]
