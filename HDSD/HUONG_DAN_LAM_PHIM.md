# Hướng dẫn: Làm phim người que

Vào mục **Làm phim** ở thanh bên trái. Mỗi phim là một dự án riêng, gồm nhân vật, mạch truyện và nhiều tập.

Lần đầu, bấm **Mở phim mẫu** để có sẵn phim "Chiếc nón của sư phụ" (4 nhân vật, Tập 1 đủ kịch bản), rồi viết tiếp Tập 2.

## 1. Tạo nhân vật

Trong trang phim, bấm **Thêm nhân vật**. Có 3 cách làm ngoại hình:

| Cách | Dùng khi |
| :--- | :--- |
| Thiết kế trong app | Chọn màu, nón, tóc, râu, khăn choàng, vũ khí |
| Gắn hình vào đầu | Bạn có hình khuôn mặt tự vẽ |
| Hình vẽ toàn thân | Bạn có hình vẽ cả người, muốn hình đó tự cử động |

Với hình vẽ toàn thân: hình một người đứng thẳng, tay chân dang nhẹ, nền trắng hoặc trong suốt. App tự bỏ nền, sau đó bạn kéo các chấm xanh tới đúng khớp (vai, khuỷu, gối…). Hình xem thử bên trên đổi theo.

Phần **Lồng tiếng**: nên chọn cho mỗi người một giọng khác nhau, rồi chỉnh trầm bổng và tốc độ. Bấm **Nghe thử** trước khi lưu. Muốn thêm giọng thì vào trang Tạo giọng mới.

## 2. Viết và kiểm duyệt kịch bản

1. Bấm nút **Tập 1** (hoặc tập kế tiếp), gõ vài câu ý tưởng, chọn độ dài, bấm **Viết kịch bản**. Cần có Gemini API Key trong app.
2. AI viết, một lượt AI khác đọc soát và cho điểm. Lỗi nặng được sửa ngay, góp ý còn lại hiện trong từng cảnh.
3. Bấm **Sửa theo góp ý** nếu đồng ý, hoặc bỏ qua. Bạn là người duyệt cuối.

Không muốn dùng AI thì bấm **Tự viết tay** rồi thêm từng khung.

## 3. Xem và sửa truyện tranh

- Sửa lời: bấm vào bong bóng thoại và gõ.
- Nghe từng câu: **Nghe**. Chưa ưng thì **Đọc lại** để máy đọc kiểu khác.
- Đổi hành động, cảm xúc, thứ tự: bấm **Sửa** dưới khung tranh.
- Đổi nơi chốn, mưa, nhạc, dùng ảnh nền của bạn: bấm **Bối cảnh**.
- Muốn cảnh diễn ra khác đi: bấm **Tả lại cảnh này**, gõ mong muốn, AI viết lại riêng cảnh đó.

Ưng cảnh nào thì bấm **Duyệt cảnh**. Sửa nội dung sau khi duyệt thì phải duyệt lại.

## 4. Dựng video và ghép phim

1. Bấm **Dựng video** ở từng cảnh, hoặc nút dựng ở thanh dưới cùng để làm hết các cảnh đã duyệt.
2. Xem từng cảnh. Cảnh nào sửa thì chỉ cảnh đó phải dựng lại.
3. Đủ cảnh rồi bấm **Ghép phim và nhạc nền**, sau đó **Tải phim**.

Dựng video dùng CPU của máy, không tốn tiền GPU. Riêng giọng đọc dùng máy GPU đã cài trong Cài đặt.

## 5. Để tập sau không quên chuyện cũ

Sau khi ghép, bấm **Chốt tập, ghi nhớ cho tập sau**. AI đề xuất tóm tắt, tình trạng nhân vật và chuyện còn dang dở; bạn sửa rồi lưu.

Vũ khí được nhớ tự động: kiếm đã gãy thì các cảnh và tập sau vẫn gãy, tới khi có khung **Nhận / cất vũ khí**.

## Lỗi hay gặp

| Báo lỗi | Cách xử lý |
| :--- | :--- |
| Máy đọc giọng đang lỗi hoặc đã hết lượt GPU | Đợi rồi thử lại, hoặc đổi máy GPU trong Cài đặt. Câu đã đọc được giữ lại |
| Chưa có Gemini API Key | Nhập key ở trang Dịch Video, phần dịch bằng Gemini |
| Hình trống hoặc nền không tách được | Dùng hình PNG nền trong suốt, hoặc nền một màu |
