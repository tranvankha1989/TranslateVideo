# 🎵 HƯỚNG DẪN TẠO NHẠC AI (YuE2 TRÊN GPU KAGGLE MIỄN PHÍ)

Trang **Tạo nhạc** dùng Gemini để viết lời và mô hình **YuE2-3B** để hát tiếng Việt kèm nhạc nền.
YuE2 cần GPU mạnh nên chạy trên **Kaggle** (miễn phí khoảng 30 giờ GPU mỗi tuần). Máy tính của bạn chỉ gửi yêu cầu và tải bài về, **không cần card đồ họa mạnh**.

> ⚠️ **Bản quyền:** trọng số YuE2 dùng giấy phép **CC BY-NC 4.0**, tức là **không dùng cho mục đích thương mại**. Bạn có thể nghe cá nhân và đăng lên kênh **không bật kiếm tiền**, ghi nguồn "Nhạc tạo bằng AI YuE2 (M-A-P / HKUST)". Khi đăng YouTube, hãy đánh dấu mục *Nội dung bị thay đổi hoặc tạo bằng AI*.

---

## 1. Chuẩn bị một lần

### 1.1. Tài khoản Kaggle
1. Đăng ký tại https://www.kaggle.com.
2. Vào **Settings → Phone verification** để xác minh số điện thoại. Kaggle chỉ cho dùng GPU và Internet sau khi xác minh.

### 1.2. Tên miền cố định ngrok (để địa chỉ worker không đổi)
1. Đăng ký miễn phí tại https://dashboard.ngrok.com.
2. Vào **Your Authtoken** và sao chép mã authtoken.
3. Vào **Domains** và nhận tên miền miễn phí, ví dụ `ten-cua-ban.ngrok-free.dev`.

> ❗ Lấy đúng **Authtoken**, không lấy **API Key** (hai mã nằm ở hai trang khác nhau). Chỉ dán chuỗi mã, không dán cả câu lệnh `ngrok config add-authtoken ...`. Tên miền phải thuộc **cùng tài khoản ngrok** với authtoken.

> 🔒 Authtoken giống như mật khẩu. **Chỉ dán vào Kaggle Secrets**, không dán vào code, notebook hay gửi cho người khác. Nếu lỡ để lộ, vào trang ngrok và bấm **Reset** để tạo mã mới.

### 1.3. Đưa 2 notebook lên Kaggle
Trong thư mục `notebooks/` của dự án có 2 file:

| File | Dùng để |
| :--- | :--- |
| `YuE2_Music_Prepare_Kaggle.ipynb` | Tải sẵn thư viện và model thành "bộ cài" (chạy **1 lần**, bằng CPU, không tốn quota GPU) |
| `YuE2_Music_Worker_Kaggle.ipynb` | Máy chủ tạo nhạc (chạy **mỗi lần muốn tạo nhạc**) |

Trên Kaggle, bấm **Create → New Notebook → File → Import Notebook** rồi chọn từng file.

### 1.4. Tạo bộ cài (khởi động nhanh hơn nhiều)
1. Mở notebook **YuE2 Music Prepare**.
2. Ở **Session options** (cột phải), chọn **Accelerator: None** và **Internet: On**.
3. Bấm **Save Version → Save & Run All (Commit) → Save**. Phải dùng *Save Version* thì kết quả mới được giữ lại.
4. Chờ khoảng 15–25 phút cho đến khi phiên bản báo **Complete**.

### 1.5. Cấu hình notebook Worker
Mở notebook **YuE2 Music Worker** rồi làm các bước sau:
1. **Session options**: chọn **Accelerator: GPU T4 x2** và **Internet: On**.
2. **Add-ons → Secrets**: thêm 3 secret và bật công tắc **Attached** cho notebook này.

   | Tên secret | Giá trị |
   | :--- | :--- |
   | `NGROK_AUTHTOKEN` | Authtoken ngrok ở bước 1.2 |
   | `NGROK_DOMAIN` | Tên miền ngrok, ví dụ `ten-cua-ban.ngrok-free.dev` |
   | `MUSIC_WORKER_KEY` | Mật khẩu tự đặt, để người lạ không dùng được GPU của bạn |

3. **Add Input → Your Work → Notebooks**: chọn **YuE2 Music Prepare** để gắn bộ cài.
4. Sao chép link notebook trên thanh địa chỉ trình duyệt (dạng `kaggle.com/code/ten-ban/yue2-music-worker-kaggle`) để dán vào app.

---

## 2. Mỗi lần muốn tạo nhạc

1. Mở notebook **YuE2 Music Worker** và chọn một trong hai cách chạy:
   - **Run All**: phải để tab trình duyệt mở trong suốt thời gian dùng.
   - **Save Version → Save & Run All (Commit)**: chạy ngầm nên **có thể tắt trình duyệt**. Xem địa chỉ worker ở tab **Logs**.
2. Chờ đến khi notebook in ra địa chỉ worker:
   - Có gắn bộ cài: chỉ vài phút, vì không phải tải gì qua Internet.
   - Không gắn bộ cài: lâu hơn nhiều, vì phải tải thư viện và model mỗi lần chạy.
   - Notebook chỉ mở kết nối **sau khi GPU đầu tiên nạp xong model** (bước `[5/5]`). Lúc còn ở bước `[4/5]` mà app báo "Worker đang tắt" là bình thường, cứ chờ.
3. Trong app, vào **Tạo nhạc → Máy chủ** (hoặc **Cài đặt → Bộ Xử Lý & GPU**, kéo xuống cuối trang):
   - Dán **Link notebook Kaggle**. Lần sau chỉ cần bấm **Mở Kaggle** trên trang Tạo nhạc là vào thẳng notebook.
   - Dán **Địa chỉ worker** (ví dụ `ten-cua-ban.ngrok-free.dev`, không cần gõ `https://`) và **Mật khẩu worker**.
   - Bấm **Thử kết nối**. Khi thấy "2 GPU sẵn sàng" thì bấm **Lưu**.
   - Nếu dùng tên miền ngrok cố định, bạn chỉ cần dán **một lần**. Những lần sau, chỉ cần chạy notebook là app tự kết nối.
4. Worker **tự tắt sau 30 phút không có việc**, giúp tiết kiệm quota GPU. Bạn có thể đổi `IDLE_MINUTES` trong ô cấu hình của notebook.

### Cài app trên máy khác
Máy mới không cần GPU. Chỉ cần mở **Tạo nhạc → Máy chủ**, dán cùng địa chỉ và mật khẩu worker là dùng được.

---

## 3. Cách dùng trang Tạo nhạc

Trang có hai tab, dùng theo trường hợp:

| Bạn đang có gì | Dùng tab |
| :--- | :--- |
| Chỉ có ý tưởng, chưa có lời | **Ý tưởng** |
| Đã có sẵn lời bài hát | **Soạn nhạc** |

### Tab "Ý tưởng": AI soạn bài từ ý tưởng
1. Kể ý tưởng bằng lời thường (không cần viết lời bài hát), càng cụ thể càng tốt: hình ảnh, kỷ niệm, cảm xúc.
2. Chọn **độ dài**.
3. **Định hướng phong cách** (không bắt buộc): chọn trước dòng nhạc, giọng hát, cảm xúc nếu muốn. Phần để trống thì AI tự chọn.
4. Bấm **Phân tích ý tưởng**. AI soạn lời, đặt tên bài, chọn giọng hát, chất giọng, kỹ thuật, cảm xúc, nhịp độ phù hợp, rồi tự chuyển sang tab **Soạn nhạc**.

### Tab "Soạn nhạc": duyệt lại và tạo nhạc
- **Lời bài hát**: mỗi đoạn phải có nhãn như `[Verse]`, `[Chorus]`, `[Bridge]`. Bấm các nút phía trên ô lời để chèn nhãn. Nút **AI chỉnh lời cho dễ hát** sửa lời nháp của bạn cho đều nhịp và dễ ngân. Lời ở tab này được hát **đúng nguyên văn**.
- **Dòng nhạc**: Nhạc trẻ (V-pop), Bolero, Tình ca xưa, Trữ tình quê hương, Remix / Vinahouse, Nhạc Tết, Thiếu nhi... Mỗi dòng nhạc đã **kèm sẵn nhạc cụ phù hợp** (app hiện tên nhạc cụ bằng tiếng Việt), không cần rành nhạc cụ. Muốn thêm thì bấm các nút nhạc cụ tiếng Việt (Piano, Sáo trúc, Đàn tranh, Saxophone...).
- **Giọng hát & cảm xúc**: chọn chất giọng (thì thầm, khàn, nội lực...), kỹ thuật (ngân rung, luyến láy, giọng gió...), cảm xúc và diễn biến bài (nhẹ → bùng nổ...). Đây là phần giúp giọng hát **có hồn, không đều đều**.
- **Phong cách nhạc (prompt gửi cho AI)**: hiện đúng chuỗi tiếng Anh sẽ gửi cho YuE2, tự ghép từ các nút bạn chọn. Có thể sửa trực tiếp, hoặc dán prompt "Style of Music" từ Gemini/ChatGPT để dùng nguyên văn. Bấm **Dùng lại theo lựa chọn** để quay về các nút chọn.
  - Bấm **Lưu phong cách này** và đặt tên để dùng lại lần sau. Các phong cách đã lưu hiện thành nút phía trên ô: bấm để dùng, sửa rồi lưu **cùng tên** là ghi đè, bấm ✕ hai lần để xóa. Phong cách được lưu trên máy này.
- Khi dán lời từ Gemini/ChatGPT, **xóa các dòng mô tả trong ngoặc** như `(Tiếng guitar rải chậm...)`, vì YuE2 có thể hát luôn mấy chữ đó.
- **Nâng cao**:
  - **Số bản**: mặc định 2 bản, chạy song song trên 2 GPU. Bạn nghe rồi giữ bản hay nhất.
  - **Soạn nhạc trước khi hát**: chọn *Kỹ* cho bài chặt chẽ nhất, *Nhanh* để tiết kiệm thời gian.
  - **Seed**: cùng seed và cùng lời sẽ cho ra bài giống nhau.
- Bấm **Tạo nhạc** ở cuối tab.

### Ca sĩ (giọng hát riêng)
- Ô **Ca sĩ** mở ra danh sách. **Rê chuột vào một giọng để nghe thử** trước khi chọn. *Mặc định* để AI tự chọn giọng theo dòng nhạc.
- Có 3 cách có Ca sĩ riêng:
  - **Lưu từ bài đã tạo**: bài nào có giọng hát ưng ý, bấm nút **Lưu giọng hát bài này làm Ca sĩ** (biểu tượng người có dấu +) trên bài đó, đặt tên, chọn Nữ/Nam. App tự tách giọng hát khỏi nhạc nền (1–3 phút).
  - **Thiết kế giọng hát mới**: trong danh sách Ca sĩ, bấm **Thiết kế giọng hát mới**, chọn giới tính, chất giọng, kỹ thuật, dòng nhạc rồi bấm **Hát thử 2 giọng**. App tạo 2 đoạn hát ngắn khoảng 30 giây. Nghe xong, bản nào ưng thì bấm **Lưu giọng hát bài này làm Ca sĩ** trên bản đó.
  - **Từ file thu âm**: trang **Tạo giọng mới**, chọn loại **Giọng hát**.
- Khi chọn Ca sĩ, bài sẽ được đổi sang giọng đó sau khi hát xong, nên tạo lâu hơn khoảng gấp đôi. Ca sĩ lưu trên máy bạn và được gửi kèm mỗi lần tạo, Kaggle không lưu lại.

### Thời gian tạo
Đo trên Kaggle T4: bài 87 giây tạo mất khoảng 7,5 phút, tức mỗi phút nhạc cần khoảng **5 phút** tính toán. Một bài đầy đủ khoảng 4 phút mất khoảng **20 phút**.
Trong lúc chờ, bạn có thể chuyển trang hoặc tắt app: bài vẫn được tạo trên Kaggle, mở lại app là bài tự tải về.
Độ dài bài **phụ thuộc vào lời**: YuE2 hát hết lời rồi dừng, nên muốn bài dài hơn thì viết thêm đoạn. Bài dài nhất khoảng 6 phút.
Thanh tiến trình hiện thời gian còn lại, con số này tự chỉnh dần theo tốc độ thực tế nên lúc đầu có thể chưa sát.

### Bài hát đã tạo
Bài được lưu dạng MP3 320 kbps trong `backend/outputs/music/`. Trên mỗi bài bạn có thể:
- nghe thử, tải về, đổi tên (bấm vào tên bài) hoặc đánh dấu yêu thích ⭐;
- bấm **Dùng lại lời & phong cách** để tạo lại với chỉnh sửa;
- xóa bài.

---

## 4. Xử lý lỗi thường gặp

| Hiện tượng | Cách xử lý |
| :--- | :--- |
| "Worker đang tắt" / "Không kết nối được worker" | Notebook trên Kaggle chưa chạy, đã tự tắt vì rảnh, hoặc hết 12 giờ phiên. Chạy lại notebook. |
| Log báo `ERR_NGROK_105` / `authtoken ... does not look like a proper ngrok authtoken` | Secret `NGROK_AUTHTOKEN` sai. Copy lại đúng mã ở trang Your Authtoken (không phải API Key) rồi dán đè vào secret. |
| Notebook in địa chỉ `...trycloudflare.com` | Không mở được ngrok nên chuyển sang Cloudflare. Địa chỉ này đổi mỗi lần chạy và đôi khi không truy cập được. Nên sửa ngrok. |
| "Sai mật khẩu worker" | Mật khẩu trong app phải trùng secret `MUSIC_WORKER_KEY`. Nếu không đặt secret, notebook tự sinh mật khẩu mới mỗi lần chạy, xem dòng 🔑 trong log. |
| "Worker đang nạp model" | Chờ thêm 1–3 phút. |
| "Worker đã khởi động lại nên bài đang tạo bị mất" | Phiên Kaggle bị tắt giữa chừng. Bấm **Dùng lại lời & phong cách** rồi tạo lại. |
| "Chưa có Gemini API Key" | Bấm **Máy chủ** ở trang Tạo nhạc rồi nhập key, hoặc tự nhập lời ở tab Soạn nhạc. |
| Notebook báo "Bộ cài không khớp môi trường Kaggle" | Kaggle vừa nâng cấp môi trường. Chạy lại notebook **YuE2 Music Prepare** (Save Version). |
| Lỗi đỏ "ERROR: pip's dependency resolver..." khi cài | Đây chỉ là cảnh báo, không ảnh hưởng. |
| Báo "GPU Kaggle hết bộ nhớ" khi tạo bài dài | Notebook Worker trên Kaggle là bản cũ. Tải lại file `notebooks/YuE2_Music_Worker_Kaggle.ipynb` mới nhất, trên Kaggle chọn **File → Import Notebook** để thay, rồi chạy lại. Nếu vẫn lỗi, bớt vài đoạn lời. |
| Hết quota GPU tuần | Kaggle cấp lại quota mỗi tuần. Xem quota còn lại ở **Settings → Accelerator quota**. |
