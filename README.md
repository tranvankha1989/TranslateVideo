# 🎬 VideoTranslate AI - Ứng Dụng Dịch Video, Phụ Đề & Lồng Tiếng AI Đa Ngôn Ngữ

Một ứng dụng toàn diện giúp **Dịch Video AI**, dịch phụ đề đa ngữ, tách/ghép âm thanh và tổng hợp giọng đọc cao cấp (Text-to-Speech & Voice Clone). Hệ thống bao gồm Frontend giao diện hiện đại (React + Vite + Tailwind CSS + Sonner) và Backend AI mạnh mẽ (Python + FastAPI + Gemini + OmniVoice Diffusion).

---

## ✨ Tính Năng Nổi Bật

- 🎛️ **Phòng Thu Đa Chế Độ (Studio):**
  - **Voice Cloning:** Sao chép giọng từ mẫu hệ thống hoặc giọng cá nhân, tự động lưu và tái sử dụng bộ đệm embedding `.pt` (khởi tạo 0ms).
  - **Voice Design:** Tự thiết kế giọng nói qua mô tả đặc tính hoặc chọn nhanh từ bộ mẫu gợi ý sẵn (`instruct`: phong cách, giới tính, độ tuổi, tông giọng, thì thầm, v.v.) với giọng đọc đồng nhất xuyên suốt đoạn văn.
  - **Thanh công cụ cảm xúc phi ngôn ngữ (Non-verbal symbols):** Chèn nhanh thẻ biểu cảm như `[laughter]`, `[sigh]`, `[surprise-ah]`, `[surprise-oh]`, `[dissatisfaction-hnn]`, `[question-ah]` vào văn bản.
  - **Lưu Cấu Hình Mặc Định:** Nút **Lưu cấu hình** giúp ghi nhớ các thông số mô hình hay dùng (CFG, Tốc độ, Cao độ, Định dạng) cho các phiên làm việc sau.
  - **Chất lượng Studio 24,000 Hz:** Âm thanh đầu ra trong trẻo, chi tiết cao, hỗ trợ xuất `.mp3` và `.wav`.
- 🎲 **Tạo Giọng Random & Sao Chép Giọng (Cloning Voice):**
  - **Tạo giọng Random:** Tự sinh các giọng nói ngẫu nhiên mới lạ, nghe thử trực tiếp, nếu ưng ý có thể lưu lại vào danh sách giọng để sử dụng lâu dài, hoặc hủy bỏ nhanh chóng.
  - **Sao chép giọng (Clone Voice):** Tải file hoặc thu âm trực tiếp (3 - 15 giây).
  - **Bóc băng tự động:** Tùy chọn nhập transcript hoặc để trống, hệ thống sẽ tự động dùng Whisper ASR để trích xuất văn bản và lưu prompt `.pt`.
- 🎵 **Tạo Nhạc AI (YuE2 trên GPU Kaggle miễn phí):** Gemini viết lời từ ý tưởng, YuE2 hát tiếng Việt kèm nhạc nền. Chọn dòng nhạc (Nhạc trẻ, Bolero, Tình ca xưa, Remix...) là có sẵn nhạc cụ phù hợp. Máy tính không cần card đồ họa mạnh. Xem [cách cài Kaggle](#-tạo-nhạc-ai-trên-gpu-kaggle-miễn-phí).
- 📁 **Quản Lý Dự Án (Projects):** Gom nhóm các file âm thanh theo từng dự án riêng biệt (Podcast, Audiobook, Video quảng cáo, v.v.).
- 🎧 **Thư Viện (Library):** Lưu trữ toàn bộ lịch sử tạo âm thanh, nghe lại, tải xuống nhanh chóng, sao chép văn bản và quản lý danh mục.
- 🖥️ **Tiện Ích Khởi Chạy 1-Click & System Tray:**
  - **File `start.bat`:** Tự động khởi chạy cả Backend, Frontend và tự động mở trình duyệt ngay khi mô hình AI nạp xong.
  - **Thu nhỏ xuống khay hệ thống (Hide to Tray):** Khi bấm nút thu nhỏ (`_`) trên Terminal, cửa sổ sẽ tự động ẩn xuống System Tray (khay đồng hồ) giúp màn hình làm việc luôn gọn gàng. Click đúp vào icon để mở lại bất cứ lúc nào.
  - **Icon ứng dụng & Shortcut Desktop:** Tự động tạo Shortcut `OmniVoice TTS` ngoài màn hình Desktop với biểu tượng App chuyên nghiệp.
- ⚡ **Tối Ưu Hiệu Suất:**
  - Tốc độ suy luận Diffusion siêu tốc (RTF ~0.025, nhanh gấp ~40 lần real-time trên GPU).
  - Tích hợp bộ đệm (Cache Hit) ở backend giúp trả về âm thanh ngay lập tức (0ms) cho các yêu cầu trùng lặp.

---

## 🛠️ Yêu Cầu Hệ Thống

Trước khi bắt đầu, đảm bảo máy tính của bạn đã cài đặt:

- **Python 3.10+** (khuyên dùng Python 3.10 hoặc 3.11).
- **Node.js v18+**.
- **pnpm** (Trình quản lý gói cho Node.js). Cài đặt nhanh: `npm install -g pnpm`.
- **FFmpeg** (Bắt buộc để xử lý âm thanh ở Backend).
  - **Cài đặt nhanh trên Windows:** Mở terminal (với quyền Admin nếu cần) và chạy: `winget install Gyan.FFmpeg` (hoặc `winget install ffmpeg`).
  - Sau khi cài đặt xong, hãy **khởi động lại máy tính** hoặc **khởi động lại Terminal/VSCode** để hệ thống nhận diện biến môi trường PATH của FFmpeg.

---

# Chạy chế đọ nhà phát triễn
cd frontend
pnpm run dev:all

## 🚀 Hướng Dẫn Cài Đặt

### 1. Cài đặt Backend (Python)

Mở terminal và thực hiện các bước sau:

```bash
# Di chuyển vào thư mục backend
cd backend

# Tạo môi trường ảo (Virtual Environment)
python -m venv venv

# Kích hoạt môi trường ảo (Windows)
# Powershell
.\venv\Scripts\activate
# Git bash
source venv/Scripts/activate

# Cài đặt PyTorch hỗ trợ CUDA 12.4 (Quan trọng cho máy có card NVIDIA)
# Lưu ý: Chạy lệnh này TRƯỚC để tải bản GPU, tránh tải nhầm bản CPU
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124 --upgrade --force-reinstall

# Cài đặt các thư viện cần thiết
pip install -r requirements.txt
# python -m pip install -r requirements.txt

# Chạy test
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Cài đặt Frontend (React + Vite)

Mở terminal tại thư mục dự án và thực hiện:

```bash
# Di chuyển vào thư mục frontend
cd frontend

# Cài đặt các gói phụ thuộc bằng pnpm
pnpm install
```

---

## 🌐 Tăng Tốc Bằng Cloud GPU Từ Xa (Hugging Face Spaces A100 / Google Colab T4)

Nếu máy tính của bạn **không có card đồ hoạ rời (VGA)** hoặc chỉ có CPU, việc sinh âm thanh cho văn bản dài hàng nghìn từ sẽ rất lâu. Bạn có thể uỷ quyền xử lý toàn bộ thuật toán OmniVoice sang Cloud GPU miễn phí:

### 🌟 Tùy chọn 1: Hugging Face Spaces (ZeroGPU A100/A10G) — Khuyên Dùng (Chạy 24/7, Không Cần Treo Tab)
1. Tạo một Space mới trên [Hugging Face Spaces](https://huggingface.co/spaces) (chọn SDK **Gradio**, phần cứng **ZeroGPU**).
2. Upload các file trong thư mục `hf_space/` (`app.py`, `requirements.txt`, `README.md`) lên Space.
3. Khi Space hiển thị **Running**, copy link Direct URL (dạng `https://<tên-bạn>-<tên-space>.hf.space`).
4. Cấu hình file `backend/.env`:
   ```env
   USE_REMOTE_GPU=true
   REMOTE_GPU_URL=https://<tên-bạn>-<tên-space>.hf.space
   ```

### ☕ Tùy chọn 2: Google Colab GPU T4 (NVIDIA Tesla T4 16GB)
Mở file [`notebooks/OmniVoice_Colab_T4.ipynb`](file:///d:/Coding/VSCode/self-tts/notebooks/OmniVoice_Colab_T4.ipynb) trên [Google Colab](https://colab.research.google.com/) và vào `Runtime` ➔ `Change runtime type` ➔ Chọn **T4 GPU**.

#### 🌟 Cách 1: Kết nối cố định vĩnh viễn với Ngrok Static Domain (Khuyên dùng - Điền 1 lần dùng mãi mãi)
1. Đăng ký tài khoản miễn phí tại [dashboard.ngrok.com](https://dashboard.ngrok.com/) (đăng nhập bằng Google trong 10 giây).
2. Lấy **Authtoken** tại mục [Your Authtoken](https://dashboard.ngrok.com/get-started/your-authtoken).
3. Bấm nhận **1 Domain tĩnh miễn phí** tại mục [Cloud Edge ➔ Domains](https://dashboard.ngrok.com/cloud-edge/domains) (ví dụ: `my-colab-tts.ngrok-free.app`).
4. Điền cố định vào `backend/.env` trên máy bạn (**chỉ làm 1 lần duy nhất**):
   ```env
   USE_REMOTE_GPU=true
   REMOTE_GPU_URL=https://my-colab-tts.ngrok-free.app
   ```
5. Trên Google Colab: Nhập `NGROK_AUTHTOKEN` và `NGROK_STATIC_DOMAIN` vào form ô chạy rồi bấm **Play (▶️)**.
   👉 **Từ nay về sau:** Mỗi lần mở Colab chỉ cần bấm **Play**, web tự động kết nối ngay mà **không bao giờ phải sửa file `.env` nữa!**

#### 🌐 Cách 2: Kết nối ngẫu nhiên qua Cloudflare Tunnel (Không cần đăng ký)
- Trên Colab, chọn `TUNNEL_METHOD = "cloudflare"` rồi bấm **Play (▶️)**.
- Sau khi chạy xong, copy URL dạng `https://xxxx.trycloudflare.com` dán vào `REMOTE_GPU_URL` trong file `backend/.env`.

---

## 🎵 Tạo Nhạc AI Trên GPU Kaggle (Miễn Phí)

Trang **Tạo nhạc** dùng mô hình **YuE2-3B** để hát. Mô hình này cần GPU mạnh nên chạy trên **Kaggle** (miễn phí khoảng 30 giờ GPU mỗi tuần, 2 card Tesla T4). Máy tính của bạn chỉ gửi yêu cầu và tải bài về.

> ⚠️ Trọng số YuE2 dùng giấy phép **CC BY-NC 4.0**: **không dùng cho mục đích thương mại**.

Hướng dẫn đầy đủ (cách dùng trang Tạo nhạc, thời gian tạo, giọng hát clone): [HDSD/HUONG_DAN_TAO_NHAC_AI.md](HDSD/HUONG_DAN_TAO_NHAC_AI.md).

### Bước 1. Chuẩn bị tài khoản (làm 1 lần)
1. **Kaggle:** đăng ký tại [kaggle.com](https://www.kaggle.com), rồi vào **Settings → Phone verification** để xác minh số điện thoại. Chưa xác minh thì Kaggle không cho dùng GPU và Internet.
2. **ngrok** (để địa chỉ worker cố định, không phải dán lại mỗi lần):
   - Đăng ký miễn phí tại [dashboard.ngrok.com](https://dashboard.ngrok.com).
   - Vào [Your Authtoken](https://dashboard.ngrok.com/get-started/your-authtoken), bấm **Copy** để lấy **Authtoken**.
   - Vào **Domains**, nhận 1 tên miền miễn phí, ví dụ `ten-cua-ban.ngrok-free.dev`.

> ❗ Lấy đúng **Authtoken**, không lấy **API Key** (hai mã nằm ở hai trang khác nhau). Chỉ dán chuỗi mã, không dán cả câu lệnh `ngrok config add-authtoken ...`. Tên miền phải thuộc **cùng tài khoản ngrok** với authtoken.

### Bước 2. Đưa 2 notebook lên Kaggle (làm 1 lần)
Trên Kaggle bấm **Create → New Notebook → File → Import Notebook**, lần lượt chọn 2 file trong thư mục `notebooks/`:

| File | Dùng để |
| :--- | :--- |
| `YuE2_Music_Prepare_Kaggle.ipynb` | Tải sẵn thư viện và model thành "bộ cài". Chạy **1 lần**, bằng CPU, không tốn quota GPU. |
| `YuE2_Music_Worker_Kaggle.ipynb` | Máy chủ tạo nhạc. Chạy **mỗi lần muốn tạo nhạc**. |

### Bước 3. Tạo bộ cài (làm 1 lần)
1. Mở notebook **YuE2 Music Prepare**.
2. Ở **Session options** (cột phải): **Accelerator: None**, **Internet: On**.
3. Bấm **Save Version → Save & Run All (Commit) → Save**, rồi chờ khoảng 15–25 phút đến khi báo **Complete**.

### Bước 4. Cấu hình notebook Worker (làm 1 lần)
Mở notebook **YuE2 Music Worker**:
1. **Session options**: **Accelerator: GPU T4 x2**, **Internet: On**.
2. **Add-ons → Secrets**: thêm 3 secret và bật ô **Attached** cho notebook này:

   | Tên secret | Giá trị |
   | :--- | :--- |
   | `NGROK_AUTHTOKEN` | Authtoken ngrok ở bước 1 |
   | `NGROK_DOMAIN` | Tên miền ngrok, ví dụ `ten-cua-ban.ngrok-free.dev` |
   | `MUSIC_WORKER_KEY` | Mật khẩu tự đặt, để người lạ không dùng được GPU của bạn |

3. **Add Input → Your Work → Notebooks**: chọn **YuE2 Music Prepare** để gắn bộ cài.
4. Sao chép link notebook trên thanh địa chỉ trình duyệt (dạng `kaggle.com/code/ten-ban/yue2-music-worker-kaggle`) để dán vào app ở bước 6.

### Bước 5. Mỗi lần muốn tạo nhạc
1. Mở notebook **YuE2 Music Worker**, bấm **Run All** (phải giữ tab mở), hoặc **Save Version → Save & Run All** để chạy ngầm.
2. Chờ đến khi log in ra khung **WORKER TẠO NHẠC ĐÃ SẴN SÀNG** kèm **Địa chỉ worker**. Có gắn bộ cài thì mất vài phút.
   - Notebook chỉ mở kết nối **sau khi GPU đầu tiên nạp xong model** (bước `[5/5]`). Trong lúc đang ở bước `[4/5]` thì app báo "Worker đang tắt" là bình thường, cứ chờ.
3. Worker **tự tắt sau 30 phút không có việc** để tiết kiệm quota (đổi `IDLE_MINUTES` trong ô cấu hình của notebook).

### Bước 6. Kết nối app (làm 1 lần nếu dùng tên miền ngrok)
Trong app vào **Tạo nhạc → nút Máy chủ**:
- **Link notebook Kaggle**: dán link ở bước 4. Lần sau chỉ cần bấm **Mở Kaggle** trên trang Tạo nhạc là vào thẳng notebook.
- **Địa chỉ worker**: dán tên miền ngrok, ví dụ `ten-cua-ban.ngrok-free.dev`. Không cần gõ `https://`, app tự thêm.
- **Mật khẩu worker**: giống secret `MUSIC_WORKER_KEY`.
- Bấm **Thử kết nối**, thấy "GPU sẵn sàng" thì bấm **Lưu**.

Máy khác cài app không cần GPU: chỉ cần dán cùng địa chỉ và mật khẩu worker là dùng được.

### Lỗi thường gặp khi chạy trên Kaggle

| Hiện tượng | Cách xử lý |
| :--- | :--- |
| App báo "Worker đang tắt" dù notebook đang chạy | Notebook chưa tới bước `[5/5]`, GPU còn đang nạp model. Chờ tới khi log in khung **ĐÃ SẴN SÀNG**. |
| Log báo `ERR_NGROK_105` / `authtoken ... does not look like a proper ngrok authtoken` | Secret `NGROK_AUTHTOKEN` sai. Vào trang Your Authtoken, copy lại đúng mã (không phải API Key) rồi dán đè vào secret. |
| Log báo tên miền thuộc tài khoản ngrok khác | `NGROK_DOMAIN` và `NGROK_AUTHTOKEN` phải cùng một tài khoản ngrok. |
| Notebook in địa chỉ `...trycloudflare.com` | Không mở được ngrok nên notebook chuyển sang Cloudflare. Địa chỉ này **đổi mỗi lần chạy** và đôi khi không truy cập được. Nên sửa ngrok để dùng địa chỉ cố định. |
| "Sai mật khẩu worker" | Mật khẩu trong app phải trùng secret `MUSIC_WORKER_KEY`. |
| Lỗi đỏ `ERROR: pip's dependency resolver...` | Chỉ là cảnh báo, bỏ qua. |
| Notebook báo "Bộ cài không khớp môi trường Kaggle" | Kaggle vừa nâng cấp môi trường. Chạy lại notebook **YuE2 Music Prepare** (Save Version). |
| Hết quota GPU | Kaggle cấp lại mỗi tuần. Xem ở **Settings → Accelerator quota**. |

---

## ⚡ Khởi Chạy Nhanh 1-Click (Khuyên Dùng)

Sau khi hoàn tất cài đặt lần đầu, bạn chỉ cần:

1. **Khởi động ứng dụng:**
   - Click đúp vào file **`start.bat`** tại thư mục gốc của dự án (hoặc click vào shortcut **`OmniVoice TTS`** ngoài màn hình Desktop).
   - Hệ thống sẽ tự khởi động Backend & Frontend trên cùng một màn hình điều khiển, đồng thời **tự động mở trình duyệt** `http://localhost:5173` ngay khi mô hình AI nạp xong vào RAM/VRAM.
2. **Thu nhỏ xuống khay hệ thống:**
   - Nhấn nút thu nhỏ (`_`) trên cửa sổ Terminal, ứng dụng sẽ ẩn vào khay hệ thống cạnh đồng hồ.
   - Click đúp vào icon để mở lại cửa sổ, hoặc click chuột phải để truy cập menu tiện ích.

---

## 📖 Hướng Dẫn Sử Dụng Chi Tiết

1. **Sử Dụng Phòng Thu (Studio):**
   - Chọn chế độ: **Voice Cloning** (theo mẫu có sẵn hoặc giọng clone) hoặc **Voice Design** (thiết kế phong cách giọng nói qua mô tả).
   - Nhập đoạn văn bản cần đọc, có thể chèn nhanh các biểu cảm phi ngôn ngữ (`[laughter]`, `[sigh]`, v.v.).
   - Điều chỉnh các thông số: Hướng dẫn (CFG), Số bước khuếch tán (Steps), Tốc độ, Cao độ và Định dạng (.mp3 / .wav).
   - Bấm **Lưu cấu hình** để lưu lại các thông số hay dùng làm mặc định.
   - Bấm **Bắt đầu tổng hợp** để tạo giọng đọc.
2. **Trang Nhân Bản & Tạo Giọng (Cloning Voice):**
   - **Tạo giọng ngẫu nhiên:** Nhấn `Tạo thử giọng mới`, nghe thử mẫu phát âm sinh ngẫu nhiên. Nếu thích, bấm `Lưu vào danh sách giọng` để dùng vĩnh viễn; nếu không thích, bấm `Hủy / Xóa`.
   - **Clone giọng từ file âm thanh:** Tải lên file ghi âm mẫu (3 - 15 giây), hệ thống tự động bóc băng qua Whisper ASR và tạo embedding `.pt` tối ưu.
3. **Quản Lý Dự Án (Projects) & Thư Viện (Library):**
   - Tạo các thư mục dự án (Podcast, Audiobook, Video...) để phân loại.
   - Thư viện tự động lưu trữ toàn bộ các file đã tạo, hỗ trợ nghe lại, đổi dự án và tải xuống tức thì.

---

## 🏗️ Cấu Trúc Mã Nguồn

```text
├── assets/                 # Icon ứng dụng (app.ico, app.png)
├── backend/                # Server Python FastAPI & Mô hình OmniVoice AI
│   ├── main.py             # Entrypoint FastAPI REST API
│   ├── model_handler.py    # Xử lý suy luận TTS, cache embedding .pt, Whisper ASR
│   ├── presets/            # Giọng mẫu hệ thống và giọng người dùng tạo
│   ├── outputs/            # File âm thanh kết quả (.mp3, .wav)
│   └── requirements.txt    # Danh sách thư viện Python
├── frontend/               # Giao diện React + Vite + Tailwind CSS + Sonner
│   ├── src/pages/          # Các trang (Studio, Library, Projects, CloningVoice)
│   ├── src/store/          # Zustand State Management (useTTSStore.ts)
│   └── src/components/     # UI components (Header, Sidebar, Player, v.v.)
├── scripts/                # Scripts tiện ích hệ thống
│   ├── build/              # Nhóm công cụ đóng gói phát hành (1-Click Setup)
│   │   ├── build_package.bat   # Script 1-click đóng gói app Windows
│   │   ├── build_package.ps1   # PowerShell đóng gói tự động
│   │   ├── installer.iss       # Cấu hình Inno Setup Compiler
│   │   ├── setup_runtime.ps1   # Tự động cấu hình Python embeddable runtime
│   │   └── create_patch.ps1    # Đóng gói bản vá OTA patch
│   ├── bump_version.py     # Tự động đồng bộ phiên bản toàn dự án
│   ├── kill_ports.ps1      # Giải phóng cổng mạng 8000 & 5173 bị kẹt
│   ├── push_github.ps1     # Tự động đẩy code lên GitHub
│   └── tray_manager.ps1    # Quản lý ẩn khay hệ thống (System Tray) & auto-open
└── start.bat               # Trình khởi chạy 1-click môi trường dev (Backend + Frontend + Tray)
```

---

_Phát triển bởi đội ngũ đam mê AI._
