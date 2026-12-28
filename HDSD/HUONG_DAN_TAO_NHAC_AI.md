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

## 2b. Cách khác: chạy trên GPU Hugging Face (trả phí)

Dùng khi hết quota Kaggle, hoặc muốn địa chỉ worker cố định mà không cần ngrok. Worker trên HF **giống hệt** bản Kaggle, app dùng y như cũ.

> 💰 **Tốn tiền:** GPU riêng trên HF tính theo giờ Space chạy (T4 khoảng 0,40 USD/giờ, L4 khoảng 0,80 USD/giờ, xem giá mới ở huggingface.co/pricing). Một bài 3,5 phút trên T4 mất khoảng 15–17 phút.
> **ZeroGPU miễn phí không dùng được**: mỗi lượt chỉ được vài phút GPU, trong khi một bài cần 15 phút trở lên, và quota đó còn dùng chung với Space OmniVoice.

**Thiết lập một lần**
1. Thêm thẻ thanh toán: huggingface.co/settings/billing.
2. Tạo token quyền **Write**: huggingface.co/settings/tokens → *Create new token* → *Write*.
3. Mở terminal ở thư mục dự án và chạy:
   ```
   backend\venv\Scripts\python.exe hf_music_space\deploy.py --space yue2-music --token hf_xxx
   ```
   Lệnh này tạo Space, đẩy code lên, đặt mật khẩu và xin GPU T4. Cuối cùng nó in ra **địa chỉ worker** (dạng `https://ten-ban-yue2-music.hf.space`) và **mật khẩu**.
   Muốn card nhanh hơn thì thêm `--hardware l4x1` hoặc `--hardware a10g-small`.
4. Chờ khoảng 10–20 phút để HF build xong và nạp model. Mở trang Space: khi thấy `"ready_gpus": 1` là đã sẵn sàng.
5. Trong app, vào **Tạo nhạc → Máy chủ**, dán địa chỉ và mật khẩu, bấm **Thử kết nối**, rồi bấm **Lưu**. Chỉ cần làm một lần, vì địa chỉ không đổi.

**Mỗi lần dùng**
- Worker **tự Pause sau 30 phút không có việc** để ngừng tính tiền. Muốn dùng lại thì mở trang Space → **Restart**, chờ vài phút cho model nạp xong.
- Khi chưa dùng nữa, bạn có thể tự bấm **Pause** ở trang Space ngay lúc đó.
- (Tùy chọn) Bật **Persistent storage** (Settings của Space, có phí theo tháng) để khỏi phải tải lại model và bộ đổi giọng mỗi lần Restart.
- Khi sửa `kaggle_music_worker/music_worker.py`, chạy lại lệnh ở bước 3 kèm `--no-hardware` để cập nhật Space.

---

## 2c. Dự phòng miễn phí: Google Colab (khi Kaggle kẹt hàng đợi)

Khi notebook Kaggle cứ đứng ở **Queued** vì Kaggle hết máy T4, hãy dùng Colab. Colab là hệ thống riêng nên không phải chờ chung hàng với Kaggle. Worker trên Colab **dùng chung tên miền ngrok và mật khẩu** với Kaggle, nên **app không cần đổi gì**.

| | Kaggle | Colab |
|---|---|---|
| GPU | 2 card T4: 2 bài cùng lúc | 1 card T4: 1 bài mỗi lần |
| Khởi động | Vài phút (có bộ cài) | 10–15 phút (tải thư viện và model mỗi lần) |
| Chạy ngầm | Có (Save Version) | Không, phải **giữ tab mở** |

**Thiết lập một lần**
1. Vào **colab.research.google.com** → **File → Upload notebook** → chọn `notebooks/YuE2_Music_Worker_Colab.ipynb`.
2. **Runtime → Change runtime type → T4 GPU → Save**.
3. Bấm biểu tượng **🔑** ở thanh bên trái → thêm 3 secret giống Kaggle: `NGROK_AUTHTOKEN`, `NGROK_DOMAIN`, `MUSIC_WORKER_KEY`. Bật **Notebook access** cho từng cái.

**Mỗi lần dùng**
1. **Runtime → Run all** (Ctrl+F9). Khi Colab hỏi quyền đọc Secrets, bấm **Grant access**.
2. Chờ đến khi thấy **"WORKER TẠO NHẠC ĐÃ SẴN SÀNG"**, rồi tạo nhạc trong app như bình thường.
3. **Đừng bật Kaggle và Colab cùng lúc**, vì hai bên dùng chung tên miền ngrok. Trước khi bật Colab, hãy tắt hoặc hủy phiên Kaggle đang Queued.
4. Rảnh 30 phút thì worker tự tắt và **tự ngắt runtime** để trả GPU. Muốn tắt sớm thì vào **Runtime → Disconnect and delete runtime**.

## 2d. Dự phòng trả theo giây: Modal (không phải chờ hàng đợi)

Modal (modal.com) chỉ bật máy T4 khi app gửi việc tới, và tự tắt sau 5 phút không có yêu cầu nào. Bạn **không phải mở notebook hay giữ tab**, chỉ trả tiền cho thời gian máy thực sự chạy.

- **Giá:** T4 khoảng 0,59 USD/giờ. Một bài khoảng 3,5 phút mất khoảng 14 phút, tức là khoảng 0,15 USD.
- **Credit miễn phí:** gói Starter được tặng 30 USD/tháng, nhưng **phải thêm thẻ thanh toán** thì mới mở đủ. Chưa thêm thẻ thì chỉ có 1 USD.
- **Đo thật (24/12/2026):** máy bật sau 8 giây, nạp model 43 giây, bài 49 giây tạo xong trong 193 giây.
- **Giới hạn:** 1 card T4, mỗi lần 1 bài. Nếu tắt app khi bài đang tạo, khoảng 5 phút sau máy tắt và **bài đó bị mất**.

**Thiết lập một lần, ngay trong app (nên dùng):**
1. Đăng ký tài khoản ở modal.com và tự thêm thẻ thanh toán trên web đó. App không hỏi và không lưu thông tin thẻ.
2. Trong app: **Tạo nhạc → Máy chủ → Modal → Tạo GPU trên Modal**.
3. Giữ nguyên tên GPU và loại **T4**. Bấm **Tạo giúp tôi** để có mật khẩu, rồi **Sao chép** và cất vào nơi riêng tư.
4. Bấm **Tạo GPU**. Trình duyệt mở trang Modal: đăng nhập rồi bấm đồng ý. App tự làm các bước còn lại và tự điền địa chỉ, mật khẩu.
5. Bấm **Thử kết nối**.

**Máy khác dùng chung GPU này:** không cần tạo lại, chỉ dán cùng địa chỉ và mật khẩu.

**Quên mật khẩu:** Modal không cho xem lại. Làm lại bước 2 đến 4 với đúng tên GPU cũ và mật khẩu mới, rồi nhập mật khẩu mới trên các máy khác.

**Cách làm bằng tay** (PowerShell, ở thư mục gốc repo):
```
pip install modal
python -m modal setup
modal secret create yue2-music-worker MUSIC_WORKER_KEY=<mật khẩu tự đặt>
modal run modal_music_worker/app.py::download_models
modal deploy modal_music_worker/app.py
```
Lệnh `deploy` in ra địa chỉ dạng `https://<tài-khoản>--yue2-music-worker-serve.us-east.modal.run`. Trong app, vào **Tạo nhạc → nút Máy chủ**, dán địa chỉ đó cùng mật khẩu vừa đặt.

**Mỗi lần dùng:** cứ tạo nhạc như bình thường. Yêu cầu đầu tiên sẽ tự bật máy (chờ khoảng 1 phút).

Muốn quay lại Kaggle thì dán lại địa chỉ ngrok và mật khẩu của Kaggle vào nút Máy chủ.

---

## 2e. Dùng chung máy Nhạc AI để đọc giọng

Máy tạo nhạc (Modal, Kaggle, Colab hoặc Space Hugging Face trả phí) có thể kiêm luôn việc đọc giọng, bóc phụ đề và tách nhạc nền. Khi đó bạn không cần bật thêm máy OmniVoice riêng.

**Bật:** vào **Cài đặt → Cloud GPU Từ Xa → Dùng chung với Nhạc AI**, bấm **Kiểm tra kết nối**, rồi bấm **Lưu**. Địa chỉ và mật khẩu lấy từ **Tạo nhạc → Máy chủ**.

**Máy Nhạc AI tạo từ bản app cũ phải cập nhật một lần:**
- **Modal:** vào **Máy chủ → Modal → Tạo GPU**, dùng đúng tên GPU cũ.
- **Kaggle hoặc Colab:** dùng notebook Worker bản mới trong thư mục `notebooks`.
- **Hugging Face:** chạy lại lệnh `deploy.py` ở mục 2b kèm `--no-hardware`.

**Cần biết:**
- Bài hát được ưu tiên. Máy một GPU thì phải đợi bài hát xong mới đọc giọng được. Máy Kaggle hai GPU chỉ phải đợi khi cả hai cùng tạo nhạc.
- Lần đọc đầu tiên phải chờ máy khởi động, có thể mất vài phút. Kaggle và Colab còn phải cài thêm phần đọc giọng mỗi lần bật máy.
- Modal tính tiền cả lúc đọc giọng, vì máy chạy theo thời gian.
- Muốn vừa tạo nhạc vừa đọc giọng cùng lúc thì chọn **GPU riêng**.

---

## 3. Cách dùng trang Tạo nhạc

Trang có hai tab, dùng theo trường hợp:

| Bạn đang có gì | Dùng tab |
| :--- | :--- |
| Chỉ có ý tưởng, chưa có lời | **Ý tưởng** |
| Đã có sẵn lời bài hát | **Soạn nhạc** |

### Tab "Ý tưởng": AI soạn bài từ ý tưởng
1. Kể ý tưởng bằng lời thường (không cần viết lời bài hát), càng cụ thể càng tốt: **ai hát cho ai, chuyện gì đã xảy ra, vì sao, điều muốn nói nhất**. AI dựng câu chuyện từ phần này rồi mới viết lời, và hiện lại câu chuyện để bạn đối chiếu.
2. Chọn **độ dài**.
3. **Định hướng phong cách** (không bắt buộc): chọn trước dòng nhạc, giọng hát, cảm xúc nếu muốn. Phần để trống thì AI tự chọn.
4. Bấm **Phân tích ý tưởng**. AI soạn lời, đặt tên bài, chọn giọng hát, chất giọng, kỹ thuật, cảm xúc, nhịp độ phù hợp, rồi tự chuyển sang tab **Soạn nhạc**.

### Tab "Soạn nhạc": duyệt lại và tạo nhạc
Tab này chia thành 4 bước: **Lời bài hát**, **Giọng hát**, **Phong cách**, **Tùy chọn**. Bấm bước nào cũng được, không cần theo thứ tự; dưới tên bước có ghi đang chọn gì.
- **Lời bài hát**: mỗi đoạn phải có nhãn như `[Verse]`, `[Chorus]`, `[Bridge]`. Bấm các nút phía trên ô lời để chèn nhãn. Nút **AI chỉnh lời cho dễ hát** sửa lời nháp của bạn cho đều nhịp và dễ ngân. Lời ở tab này được hát **đúng nguyên văn**.
- **Dòng nhạc**: Nhạc trẻ (V-pop), Bolero, Tình ca xưa, Trữ tình quê hương, Remix / Vinahouse, Nhạc Tết, Thiếu nhi... Mỗi dòng nhạc đã **kèm sẵn nhạc cụ phù hợp** (app hiện tên nhạc cụ bằng tiếng Việt), không cần rành nhạc cụ. Muốn thêm thì bấm các nút nhạc cụ tiếng Việt (Piano, Sáo trúc, Đàn tranh, Saxophone...).
- **Giọng hát & cảm xúc**: chọn chất giọng (thì thầm, khàn, nội lực...), kỹ thuật (ngân rung, luyến láy, giọng gió...), cảm xúc và diễn biến bài (nhẹ → bùng nổ...). Đây là phần giúp giọng hát **có hồn, không đều đều**.
- **Phong cách nhạc (prompt gửi cho AI)**: hiện đúng chuỗi tiếng Anh sẽ gửi cho YuE2, tự ghép từ các nút bạn chọn. Có thể sửa trực tiếp, hoặc dán prompt "Style of Music" từ Gemini/ChatGPT để dùng nguyên văn. Bấm **Dùng lại theo lựa chọn** để quay về các nút chọn.
  - Bấm **Lưu phong cách này** và đặt tên để dùng lại lần sau. Các phong cách đã lưu hiện thành nút phía trên ô: bấm để dùng, sửa rồi lưu **cùng tên** là ghi đè, bấm ✕ hai lần để xóa. Phong cách được lưu trên máy này.
- Khi dán lời từ Gemini/ChatGPT, **xóa các dòng mô tả trong ngoặc** như `(Tiếng guitar rải chậm...)`, vì YuE2 có thể hát luôn mấy chữ đó.
- **Tùy chọn**:
  - **Số bản**: mặc định 2 bản, chạy song song trên 2 GPU. Bạn nghe rồi giữ bản hay nhất.
  - **Soạn nhạc trước khi hát**: chọn *Kỹ* cho bài chặt chẽ nhất, *Nhanh* để tiết kiệm thời gian.
  - **Seed**: cùng seed và cùng lời sẽ cho ra bài giống nhau.
- Nút **Tạo nhạc** luôn nằm ở thanh dưới màn hình, đang ở bước nào cũng bấm được.

### Bản nhạc: hợp âm và giai điệu

Ô **Lời bài hát** nhận được ba kiểu nội dung:

- **Lời trơn**: cứ bấm Tạo nhạc, máy hát tự đặt giai điệu. Muốn xem và sửa giai điệu trước khi hát thì bấm **AI soạn hợp âm, giai điệu**.
- **Lời có hợp âm**: dạng `[Dm]Đêm nay [Gm]gió về`, hoặc hợp âm nằm ở dòng phía trên lời. App tự đưa hợp âm vào đúng tiếng, AI giữ nguyên hợp âm và chỉ soạn giai điệu.
- **Ảnh tờ nhạc**: dán bằng Ctrl+V, kéo thả vào ô, hoặc bấm **Chọn ảnh tờ nhạc** (tối đa 4 trang). AI đọc lời, hợp âm và nốt. Ảnh cần thẳng, rõ chữ. Đọc xong hãy so lại với ảnh vì AI có thể nhầm vài nốt.

Khi có bản nhạc, bạn có thể **Nghe thử** ngay trên máy (không tốn GPU), nâng hoặc hạ giọng, đổi tốc độ, bấm **Sửa hợp âm** để sửa từng hợp âm, và **In, lưu PDF**. Đổi chữ mà mỗi câu vẫn đúng số tiếng thì bấm **Giữ nốt, thay chữ**, giai điệu giữ nguyên; thêm bớt tiếng thì phải soạn lại. App cũng gợi ý chữ nên đổi khi chữ đi ngược nốt nhạc. Bấm **Bỏ bản nhạc** thì máy hát tự đặt giai điệu như trước.

Hát theo bản nhạc cần máy chủ nhạc bản 1.5 trở lên. Chỉ dùng tờ nhạc của bạn hoặc bài bạn được phép dùng.

### Nghe và duyệt từng câu trước khi ghép nhạc
Ở bước **Tùy chọn**, mục **Khi hát xong** để sẵn **Duyệt từng câu trước**. Hát xong, app tách riêng giọng hát, chia theo từng câu rồi dừng lại chờ bạn:
1. Trên bài hát, bấm **Nghe và duyệt từng câu**.
2. Nghe từng câu chỉ có giọng hát, hoặc bấm **Nghe lần lượt**.
3. Câu nào chưa ưng thì bấm **Sửa**, đổi lời nếu muốn, rồi cho hát lại 1–3 bản. Chỉ câu đó được hát lại, các câu khác giữ nguyên.
4. Chọn bản hay nhất. Số **rõ chữ** là máy nghe thử và đoán, chỉ để tham khảo.
5. Ưng hết thì bấm **Ghép nhạc và xuất bản**. Lúc này mới có bài hoàn chỉnh.

Muốn app làm một mạch như trước thì chọn **Ghép nhạc luôn**. Hát lại từng câu cần máy chủ nhạc bản 1.4 trở lên; máy cũ vẫn nghe và duyệt được nhưng chưa hát lại được. Bài dùng Ca sĩ riêng chưa duyệt từng câu được.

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
| Báo "GPU hết bộ nhớ" khi tạo bài dài | Notebook Worker trên Kaggle là bản cũ. Tải lại file `notebooks/YuE2_Music_Worker_Kaggle.ipynb` mới nhất, trên Kaggle chọn **File → Import Notebook** để thay, rồi chạy lại. Nếu vẫn lỗi, bớt vài đoạn lời. |
| Hết quota GPU tuần | Kaggle cấp lại quota mỗi tuần. Xem quota còn lại ở **Settings → Accelerator quota**. |
