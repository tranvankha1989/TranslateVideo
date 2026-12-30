"""
build_notebooks.py — Tạo các notebook Kaggle/Colab cho máy chủ tạo nhạc (YuE2) và vẽ phim.

  notebooks/YuE2_Music_Prepare_Kaggle.ipynb  Chạy 1 lần (CPU, không tốn quota GPU):
                                             tải sẵn thư viện + model thành "bộ cài" yue2_kit.
  notebooks/Film_Draw_Prepare_Kaggle.ipynb   Chạy 1 lần (CPU): tải sẵn AI vẽ phim thành bộ cài draw_kit.
                                             Tách riêng vì gộp với yue2_kit sẽ quá 20 GB Kaggle cho lưu.
  notebooks/YuE2_Music_Worker_Kaggle.ipynb   Chạy mỗi lần dùng: cài từ bộ cài, bật worker,
                                             mở đường hầm ngrok/Cloudflare.
  notebooks/YuE2_Music_Worker_Colab.ipynb    Dự phòng khi Kaggle kẹt hàng đợi: cùng worker trên GPU T4 Colab
                                             (tải thư viện + model mỗi lần, dùng chung tên miền ngrok).

Mã worker (music_worker.py) được nhúng vào notebook dạng base64, nên chỉ cần sửa
music_worker.py rồi chạy lại:  python kaggle_music_worker/build_notebooks.py
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NOTEBOOKS = ROOT / "notebooks"

TORCH_PINS = "torch==2.10.0+cu128 torchvision==0.25.0+cu128 torchaudio==2.10.0+cu128"
YUE2_WHEEL = (
    "https://github.com/multimodal-art-projection/YuE/releases/download/"
    "yue2-v0.1.6/yue2_infer-0.1.6-py3-none-any.whl"
)
# Dùng nháy đơn: chuỗi này được chèn vào f"..." của notebook
SERVER_PKGS = "fastapi 'uvicorn[standard]' pyngrok soundfile"
TORCH_INDEX = "--index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.org/simple"


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)}


def code(text: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": text.strip("\n").splitlines(keepends=True)}


def notebook(cells: list[dict], gpu: bool) -> dict:
    kaggle = {"isInternetEnabled": True, "isGpuEnabled": gpu}
    if gpu:
        kaggle["accelerator"] = "nvidiaTeslaT4"
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
            "kaggle": kaggle,
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


# ─────────────────────────────── Notebook chuẩn bị ───────────────────────────────

PREPARE_INTRO = r"""
# 📦 YuE2 Music — Chuẩn bị bộ cài (chạy 1 lần)

Notebook này tải sẵn **thư viện** và **model YuE2 (~10 GB)** rồi lưu thành **bộ cài `yue2_kit`**.
Sau đó notebook **YuE2 Music Worker** dùng bộ cài này nên khởi động chỉ còn vài phút, không phải tải lại mỗi lần.

## Cách chạy
1. Thanh bên phải → **Session options**:
   - **Accelerator: `None`** (chạy bằng CPU, **không tốn quota GPU**)
   - **Internet: `On`**
2. Bấm **Save Version** (góc phải trên) → chọn **Save & Run All (Commit)** → **Save**.
   *Phải dùng Save Version thì kết quả mới được lưu lại.*
3. Chờ khoảng 15–30 phút đến khi phiên bản chạy xong (trạng thái **Successful**).
4. Mở notebook **YuE2 Music Worker** → **Add Input** → **Your Work** → **Notebooks** → chọn notebook này.

> Khi Kaggle đổi phiên bản Python của môi trường, worker sẽ tự chuyển sang cài qua Internet.
> Lúc đó chỉ cần chạy lại notebook này (Save Version) để làm mới bộ cài.
"""

PREPARE_CODE = rf"""
import json, platform, shutil, subprocess, sys, time
from pathlib import Path

KIT = Path("/kaggle/working/yue2_kit")
WHEELS = KIT / "wheels"
if KIT.exists():
    shutil.rmtree(KIT)
WHEELS.mkdir(parents=True)
t0 = time.time()

def run(cmd):
    print("$", cmd)
    subprocess.run(cmd, shell=True, check=True)

print("📥 [1/3] Tải thư viện (torch 2.10 CUDA 12.8 + YuE2 + máy chủ API)...")
run(f"{{sys.executable}} -m pip download -q -d {{WHEELS}} {TORCH_PINS} {YUE2_WHEEL} {SERVER_PKGS} {TORCH_INDEX}")

print("\n📥 [2/3] Tải model YuE2-3B và bộ giải mã YuE2-Vae từ Hugging Face...")
# Tải trong tiến trình riêng: không nạp numpy/torch vào kernel
download = r'''
import sys
from huggingface_hub import snapshot_download
patterns = ["config.json", "generation_config.json", "yue2_generation_config.json",
            "weights_manifest.json", "model.safetensors", "model.safetensors.index.json",
            "qwen.tiktoken", "modeling_yue2.py", "modeling_vae.py", "LICENSE",
            "THIRD_PARTY_NOTICES.md", "model-?????-of-?????.safetensors", "licenses/*"]
for repo, folder in (("m-a-p/YuE2-3B", "YuE2-3B"), ("m-a-p/YuE2-Vae", "YuE2-Vae")):
    path = snapshot_download(repo, local_dir=f"{{sys.argv[1]}}/{{folder}}", allow_patterns=patterns)
    print("   ✓", repo, "->", path)
'''
subprocess.run([sys.executable, "-c", download, str(KIT)], check=True)
for cache in KIT.rglob(".cache"):
    shutil.rmtree(cache, ignore_errors=True)

print("\n📝 [3/3] Ghi thông tin bộ cài...")
info = {{
    "kit_version": 1,
    "python": platform.python_version(),
    "created": time.strftime("%Y-%m-%d %H:%M:%S"),
    "torch": "{TORCH_PINS}",
    "yue2_wheel": "{YUE2_WHEEL}",
}}
(KIT / "kit.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

def size_gb(path):
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / 1024**3

print(f"   Thư viện: {{size_gb(WHEELS):.1f}} GB | Model: {{size_gb(KIT / 'YuE2-3B'):.1f}} GB | "
      f"Bộ giải mã: {{size_gb(KIT / 'YuE2-Vae'):.1f}} GB | Tổng: {{size_gb(KIT):.1f}} GB (giới hạn 20 GB)")
print(f"\n✅ Xong sau {{(time.time() - t0) / 60:.0f}} phút. Python {{info['python']}}.")
print("👉 Bước tiếp theo: notebook YuE2 Music Worker → Add Input → Your Work → Notebooks → chọn notebook này.")
"""


DRAW_PREPARE_INTRO = r"""
# 🎬 Vẽ phim — Chuẩn bị bộ cài (chạy 1 lần)

Notebook này tải sẵn **AI vẽ khung hình (~9,5 GB)** thành **bộ cài `draw_kit`**, để máy chủ khỏi tải lại mỗi lần bật.

## Cách chạy
1. **Session options**: **Accelerator `None`** (không tốn quota GPU), **Internet `On`**.
2. **Save Version** → **Save & Run All (Commit)** → **Save**. *Phải dùng Save Version thì kết quả mới được lưu lại.*
3. Chờ tới khi trạng thái là **Successful**.
4. Mở notebook **YuE2 Music Worker** → **Add Input** → **Your Work** → **Notebooks** → chọn notebook này.
   Vẫn giữ **YuE2 Music Prepare** đã gắn từ trước.
"""

DRAW_PREPARE_CODE = r"""
import base64, shutil, sys, time
from pathlib import Path

KIT, CODE = Path("/kaggle/working/draw_kit"), Path("/tmp/draw_code")
shutil.rmtree(KIT, ignore_errors=True)
KIT.mkdir(parents=True)
CODE.mkdir(exist_ok=True)
(CODE / "draw_worker.py").write_bytes(base64.b64decode("__DRAW_B64__"))
sys.path.insert(0, str(CODE))
import draw_worker

t0 = time.time()
print("📥 Tải AI vẽ phim (khoảng 9,5 GB)...")
draw_worker.build_kit(KIT)
for f in sorted(KIT.iterdir()):
    print(f"   ✓ {f.name}: {f.stat().st_size / 1024**2:,.0f} MB")
print(f"\n✅ Xong sau {(time.time() - t0) / 60:.0f} phút.")
print("👉 Tiếp theo: notebook YuE2 Music Worker → Add Input → Your Work → Notebooks → chọn notebook này.")
"""


# ─────────────────────────────── Notebook worker ───────────────────────────────

WORKER_INTRO = r"""
# 🎵🎬 Máy chủ AI cho app: tạo nhạc, đọc giọng, vẽ phim

Notebook này bật máy chủ trên **2 card T4** và mở đường hầm để app trên máy bạn kết nối tới. Một notebook lo cả ba việc:
tạo bài hát, đọc giọng và **vẽ khung hình phim**. Card tự chuyển qua lại giữa các việc.

## Thiết lập 1 lần
1. **Session options**: Accelerator **`GPU T4 x2`**, Internet **`On`**.
2. **Add-ons → Secrets** → thêm 3 secret (và bật công tắc *Attached* cho notebook này):

   | Tên secret | Giá trị |
   |---|---|
   | `NGROK_AUTHTOKEN` | Mã authtoken trên trang ngrok |
   | `NGROK_DOMAIN` | Tên miền cố định, ví dụ `ten-cua-ban.ngrok-free.dev` |
   | `MUSIC_WORKER_KEY` | Mật khẩu tự đặt, để người lạ không dùng được GPU của bạn |

   Không có ngrok thì để trống: worker tự dùng **Cloudflare Tunnel** miễn phí (nhưng địa chỉ đổi mỗi lần chạy).
3. (Nên làm) **Add Input** → **Your Work** → **Notebooks** → chọn **YuE2 Music Prepare** (nhạc) và **Film Draw Prepare** (vẽ phim) để khởi động nhanh.

## Mỗi lần dùng
- **Save Version → Save & Run All (Commit)**: chạy ngầm, **không cần mở tab**, tự tắt khi rảnh lâu (tiết kiệm quota). Xem địa chỉ ở tab **Logs**.
- Hoặc bấm **Run All** để chạy và xem trực tiếp (phải giữ tab mở).

Trong app: **Tạo nhạc → nút Máy chủ** → dán **địa chỉ worker** và **mật khẩu** (chỉ cần làm 1 lần nếu dùng tên miền cố định).
"""

WORKER_CONFIG = r"""
# ===================== CẤU HÌNH =====================
# Nên dùng Kaggle Secrets (Add-ons -> Secrets). Chỉ điền ở đây nếu không dùng Secrets,
# và ĐỪNG chia sẻ notebook khi đã điền mã thật vào đây.
NGROK_AUTHTOKEN = ""   # Secret: NGROK_AUTHTOKEN
NGROK_DOMAIN = ""      # Secret: NGROK_DOMAIN  (vd: ten-cua-ban.ngrok-free.dev)
MUSIC_WORKER_KEY = ""  # Secret: MUSIC_WORKER_KEY (để trống = tự sinh mật khẩu ngẫu nhiên mỗi lần chạy)
IDLE_MINUTES = 30      # Tự tắt sau N phút không có việc để tiết kiệm quota (0 = không tự tắt)
MAX_GPUS = 2           # Số card dùng song song (T4 x2 -> 2 bài cùng lúc)
VOICE_CLONE = True     # Giọng hát clone: cài bộ đổi giọng (Seed-VC + BS-RoFormer) ở nền, mất thêm ~10 phút lần đầu
VOICE_READER = True    # Đọc giọng: app dùng chung máy này để đọc lời thoại, lồng tiếng (cài ở nền, thêm vài phút)
FILM_DRAWING = True    # Vẽ khung hình phim (cài ở nền, lấy từ bộ cài Film Draw Prepare, chưa gắn thì tải 9,5 GB)
"""

WORKER_MAIN = r"""
import base64, importlib.util, json, os, re, secrets, subprocess, sys, time, urllib.request
from pathlib import Path

TORCH_PINS = "__TORCH_PINS__"
YUE2_WHEEL = "__YUE2_WHEEL__"
SERVER_PKGS = "__SERVER_PKGS__"
TORCH_INDEX = "__TORCH_INDEX__"
PORT = 8000
LOG = Path("/kaggle/working/music_worker.log")
T0 = time.time()


def secret(name, current):
    if str(current).strip():
        return str(current).strip()
    try:
        from kaggle_secrets import UserSecretsClient
        return (UserSecretsClient().get_secret(name) or "").strip()
    except Exception:
        return ""


def run(cmd):
    return subprocess.run(cmd, shell=True).returncode == 0


def clean_ngrok_token(raw):
    # Hay dán nhầm cả lệnh "ngrok config add-authtoken XXX", "authtoken: XXX" hoặc kèm dấu ngoặc:
    # lấy đoạn dài nhất chỉ gồm chữ/số/_ (authtoken ngrok có dạng 2abc..._xyz...)
    parts = re.findall(r"[A-Za-z0-9_]{20,}", str(raw or ""))
    return max(parts, key=len) if parts else ""


NGROK_AUTHTOKEN = clean_ngrok_token(secret("NGROK_AUTHTOKEN", NGROK_AUTHTOKEN))
NGROK_DOMAIN = secret("NGROK_DOMAIN", NGROK_DOMAIN).replace("https://", "").replace("http://", "").strip("/")
MUSIC_WORKER_KEY = secret("MUSIC_WORKER_KEY", MUSIC_WORKER_KEY)
key_generated = not MUSIC_WORKER_KEY
if key_generated:
    MUSIC_WORKER_KEY = secrets.token_urlsafe(12)

# ── 1. GPU ───────────────────────────────────────────────────────────────
print("🔍 [1/5] Kiểm tra GPU...")
try:
    smi = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True)
    gpu_list = smi.stdout.strip() if smi.returncode == 0 else ""
except FileNotFoundError:  # máy chỉ có CPU: không có lệnh nvidia-smi
    gpu_list = ""
if not gpu_list:
    raise RuntimeError(
        "❌ Phiên này KHÔNG có GPU!\n"
        "   Chạy Run All: Settings -> Accelerator -> GPU T4 x2 rồi chạy lại.\n"
        "   Chạy Save Version: ở Advanced Settings chọn 'Run with GPU for this session'.")
print("   " + gpu_list.replace("\n", "\n   "))

# ── 2. Bộ cài chuẩn bị sẵn ───────────────────────────────────────────────
print("\n📦 [2/5] Tìm bộ cài yue2_kit (notebook YuE2 Music Prepare)...")
KIT = None
for kit_json in Path("/kaggle/input").glob("**/yue2_kit/kit.json"):
    KIT = kit_json.parent
    break
if KIT:
    info = json.loads((KIT / "kit.json").read_text())
    print(f"   ✓ Có bộ cài: {KIT} (tạo lúc {info.get('created')}, Python {info.get('python')})")
else:
    print("   ⚠️ Chưa gắn bộ cài -> tải thư viện + model qua Internet (chậm hơn, ~15-25 phút).")
if FILM_DRAWING:
    draw_kit = next(iter(Path("/kaggle/input").glob("**/draw_kit/kit.json")), None)
    print(f"   ✓ Có bộ cài vẽ phim: {draw_kit.parent}" if draw_kit else
          "   ⚠️ Chưa gắn bộ cài vẽ phim (notebook Film Draw Prepare) -> tải 9,5 GB ở nền.")

# ── 3. Cài thư viện ──────────────────────────────────────────────────────
print("\n🧩 [3/5] Cài thư viện...")
need = [m for m in ("yue2", "fastapi", "uvicorn", "pyngrok") if importlib.util.find_spec(m) is None]
if not need:
    print("   ✓ Đã cài sẵn trong phiên này.")
else:
    ok = False
    if KIT and (KIT / "wheels").is_dir():
        ok = run(f"{sys.executable} -m pip install -q --no-index --find-links {KIT / 'wheels'} "
                 f"{TORCH_PINS} yue2-infer {SERVER_PKGS}")
        print("   ✓ Cài từ bộ cài (không cần Internet)." if ok else
              "   ⚠️ Bộ cài không khớp môi trường Kaggle hiện tại -> cài qua Internet.")
    if not ok:
        ok = run(f"{sys.executable} -m pip install -q {TORCH_PINS} {TORCH_INDEX}") and \
             run(f"{sys.executable} -m pip install -q {YUE2_WHEEL} {SERVER_PKGS}")
    if not ok:
        raise RuntimeError("❌ Cài thư viện thất bại, xem chữ đỏ phía trên.")
    print("   (Dòng đỏ 'ERROR: pip's dependency resolver...' chỉ là cảnh báo, bỏ qua.)")
print(f"   ⏱️ {time.time() - T0:.0f} giây")

# ── 4. Bật worker (tiến trình riêng nên không cần Restart kernel) ─────────
print("\n🚀 [4/5] Bật máy chủ tạo nhạc và nạp YuE2 lên GPU...")
subprocess.run("pkill -f music_worker.py", shell=True)
worker_file = Path("/kaggle/working/music_worker.py")
worker_file.write_bytes(base64.b64decode("__WORKER_B64__"))
worker_file.with_name("colab_worker.py").write_bytes(base64.b64decode("__TTS_B64__"))
worker_file.with_name("draw_worker.py").write_bytes(base64.b64decode("__DRAW_B64__"))
env = dict(os.environ,
           MUSIC_WORKER_KEY=MUSIC_WORKER_KEY,
           IDLE_MINUTES=str(IDLE_MINUTES),
           MAX_GPUS=str(MAX_GPUS),
           ENABLE_VOICE_CLONE="1" if VOICE_CLONE else "0",
           ENABLE_TTS="1" if VOICE_READER else "0",
           ENABLE_DRAW="1" if FILM_DRAWING else "0",
           WORKER_PORT=str(PORT),
           PYTHONUNBUFFERED="1")
if KIT:
    env["YUE2_MODEL"] = str(KIT / "YuE2-3B")
    env["YUE2_VAE"] = str(KIT / "YuE2-Vae")
log_handle = open(LOG, "w", encoding="utf-8")
server = subprocess.Popen([sys.executable, "-u", str(worker_file)], stdout=log_handle,
                          stderr=subprocess.STDOUT, env=env)


def health():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/music/health", timeout=3) as resp:
        return json.loads(resp.read().decode())


def log_tail(n=25):
    try:
        return "\n".join(LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except Exception:
        return ""


shown = 0
ready = None
deadline = time.time() + 45 * 60
while time.time() < deadline:
    if server.poll() is not None:
        raise RuntimeError(f"❌ Máy chủ dừng đột ngột. Log:\n\n{log_tail(60)}")
    lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines() if LOG.exists() else []
    for line in lines[shown:]:
        if any(tag in line for tag in ("gpu", "GPU", "Error", "error", "❌", "✅", "🚀")):
            print("   " + line)
    shown = len(lines)
    try:
        h = health()
        # Card đầu xong là mở kết nối luôn; card còn lại nạp tiếp phía sau rồi tự nhận việc
        if h["ready_gpus"] >= 1:
            ready = h
            break
        if h["gpus"] and all(g["state"] == "failed" for g in h["gpus"]):
            raise RuntimeError(f"❌ Không card nào nạp được model. Log:\n\n{log_tail(60)}")
    except RuntimeError:
        raise
    except Exception:
        pass
    time.sleep(5)
if not ready:
    raise RuntimeError(f"❌ Quá 45 phút chưa nạp xong model. Log:\n\n{log_tail(60)}")
for g in ready["gpus"]:
    if g["state"] == "ready":
        print(f"   GPU {g['index']}: sẵn sàng | {g['name']} | backend={g['backend']} | nạp {g['load_seconds']} giây")
    else:
        print(f"   GPU {g['index']}: {g['state']} (đang nạp tiếp phía sau, xong sẽ tự nhận việc)")
print(f"   ⏱️ Sẵn sàng sau {(time.time() - T0) / 60:.1f} phút")

# ── 5. Đường hầm ─────────────────────────────────────────────────────────
print("\n🌐 [5/5] Mở đường hầm kết nối...")
public_url = None
tunnel_proc = None
if NGROK_AUTHTOKEN:
    from pyngrok import ngrok
    try:
        ngrok.kill()
    except Exception:
        pass
    try:
        ngrok.set_auth_token(NGROK_AUTHTOKEN)
    except Exception as exc:  # ngrok bản mới báo "Authtoken already set" khi chạy lại trong cùng phiên
        if "already set" not in str(exc):
            print(f"   ⚠️ Lưu authtoken ngrok lỗi: {str(exc)[:200]}")
    # ngrok bản mới đổi tên tham số tên miền cố định: domain -> url (bản cũ nữa là hostname)
    # Cuối cùng thử không chỉ định tên miền: ngrok dùng tên miền mặc định của chính tài khoản có token
    attempts = ([{"url": f"https://{NGROK_DOMAIN}"}, {"domain": NGROK_DOMAIN}, {"hostname": NGROK_DOMAIN}, {}]
                if NGROK_DOMAIN else [{}])
    for opts in attempts:
        try:
            tunnel = ngrok.connect(PORT, "http", **opts)
            public_url = tunnel.public_url.replace("http://", "https://")
            if NGROK_DOMAIN and not opts:
                print("   → Đang dùng tên miền mặc định của token: nhớ dán địa chỉ mới vào app (Máy chủ).")
            break
        except Exception as exc:
            msg = str(exc)
            if opts and "reserved for another account" in msg:
                print(f"   ⚠️ Tên miền {NGROK_DOMAIN} thuộc tài khoản ngrok KHÁC với NGROK_AUTHTOKEN.\n"
                      "      Sửa Secret NGROK_DOMAIN = tên miền ở dashboard.ngrok.com/domains của tài khoản có token này.\n"
                      "      Tạm thời thử tên miền mặc định của token...")
                try:
                    tunnel = ngrok.connect(PORT, "http")
                    public_url = tunnel.public_url.replace("http://", "https://")
                    print("   → Đang dùng tên miền mặc định của token: nhớ dán địa chỉ mới vào app (Máy chủ).")
                except Exception as exc2:
                    print(f"   ngrok (mặc định) không được: {str(exc2)[:200]}")
                break
            print(f"   ngrok ({', '.join(opts) or 'mặc định'}) không được: {msg[:200]}")
    if not public_url:
        print("   ⚠️ Không mở được ngrok -> chuyển sang Cloudflare Tunnel (địa chỉ sẽ khác, phải dán lại vào app).")
if not public_url:
    cf = Path("/kaggle/working/cloudflared")
    if not cf.exists():
        urllib.request.urlretrieve(
            "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64", cf)
        cf.chmod(0o755)
    cf_log = Path("/kaggle/working/cloudflared.log")
    tunnel_proc = subprocess.Popen([str(cf), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{PORT}"],
                                   stdout=open(cf_log, "w"), stderr=subprocess.STDOUT)
    for _ in range(60):
        match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", cf_log.read_text(errors="replace"))
        if match:
            public_url = match.group(0)
            break
        time.sleep(1)
if not public_url:
    raise RuntimeError("❌ Không mở được đường hầm. Kiểm tra NGROK_AUTHTOKEN / NGROK_DOMAIN.")

print("\n" + "=" * 72)
print("🎉 MÁY CHỦ AI ĐÃ SẴN SÀNG (nhạc, đọc giọng, vẽ phim)")
print(f"🔗 Địa chỉ worker : {public_url}")
if key_generated:
    print(f"🔑 Mật khẩu       : {MUSIC_WORKER_KEY}   (tự sinh — đặt Secret MUSIC_WORKER_KEY để cố định)")
else:
    print("🔑 Mật khẩu       : (lấy từ Secret MUSIC_WORKER_KEY)")
print("👉 App: Tạo nhạc → nút Máy chủ → dán địa chỉ và mật khẩu → Thử kết nối → Lưu")
if IDLE_MINUTES:
    print(f"💤 Tự tắt sau {IDLE_MINUTES} phút không có việc để tiết kiệm quota GPU.")
if FILM_DRAWING:
    print("🎬 Phần vẽ phim đang cài ở nền (vài phút). Cài xong sẽ hiện dòng 'Vẽ phim: sẵn sàng' bên dưới.")
if VOICE_CLONE:
    print("🎤 Bộ đổi giọng hát clone đang cài ở nền (~10 phút). Bài dùng giọng clone gửi sớm sẽ tự chờ cài xong.")
print("=" * 72)

# ── Giữ notebook chạy, in trạng thái định kỳ ─────────────────────────────
last_report = 0.0
draw_told = not FILM_DRAWING
try:
    while server.poll() is None:
        time.sleep(15)
        if not draw_told:
            try:
                drawing = health().get("draw") or {}
                if drawing.get("state") in ("ready", "failed"):
                    draw_told = True
                    print("🎬 Vẽ phim: sẵn sàng" if drawing["state"] == "ready" else f"❌ Vẽ phim: {drawing.get('error')}")
            except Exception:
                pass
        if time.time() - last_report >= 600:
            last_report = time.time()
            try:
                h = health()
                busy = ", ".join(f"GPU{g['index']}:{'đang tạo' if g['job_id'] else g['state']}" for g in h["gpus"])
                voice = (h.get("voice_clone") or {}).get("state", "-")
                print(f"[{time.strftime('%H:%M')}] {busy} | chờ: {h['queue']['queued']} | giọng clone: {voice} | "
                      f"tự tắt sau: {h['idle_shutdown_in_seconds']} giây")
            except Exception:
                pass
except KeyboardInterrupt:
    print("⏹️ Dừng theo yêu cầu.")
    server.terminate()
finally:
    if tunnel_proc is not None:
        tunnel_proc.terminate()
    if NGROK_AUTHTOKEN:
        try:
            from pyngrok import ngrok
            ngrok.kill()
        except Exception:
            pass
print("🛑 Worker đã tắt.\n" + log_tail(8))
"""


def build_worker_main() -> str:
    worker_b64 = base64.b64encode((HERE / "music_worker.py").read_bytes()).decode()
    tts_b64 = base64.b64encode((ROOT / "backend" / "colab_worker.py").read_bytes()).decode()
    draw_b64 = base64.b64encode((HERE / "draw_worker.py").read_bytes()).decode()
    return (WORKER_MAIN
            .replace("__DRAW_B64__", draw_b64)
            .replace("__TORCH_PINS__", TORCH_PINS)
            .replace("__YUE2_WHEEL__", YUE2_WHEEL)
            .replace("__SERVER_PKGS__", SERVER_PKGS)
            .replace("__TORCH_INDEX__", TORCH_INDEX)
            .replace("__WORKER_B64__", worker_b64)
            .replace("__TTS_B64__", tts_b64))


# ─────────────────────────────── Notebook Colab (dự phòng khi Kaggle kẹt hàng đợi) ───────────────────────────────

COLAB_INTRO = r"""
# 🎵 YuE2 Music Worker (Google Colab) — dự phòng khi Kaggle kẹt hàng đợi GPU

Cùng máy chủ tạo nhạc với notebook Kaggle, chạy trên **GPU T4 miễn phí của Colab** (1 card → mỗi lần 1 bài).
Dùng **cùng tên miền ngrok** với Kaggle nên app không cần đổi gì. **Đừng bật Kaggle và Colab cùng lúc** (trùng tên miền).

## Thiết lập 1 lần
1. **Runtime → Change runtime type → T4 GPU → Save**.
2. Biểu tượng **🔑 (Secrets)** ở thanh bên trái → **Add new secret** → thêm 3 secret và **bật công tắc Notebook access**:

| Tên secret | Giá trị |
|---|---|
| `NGROK_AUTHTOKEN` | Mã authtoken trên trang ngrok (giống Kaggle) |
| `NGROK_DOMAIN` | Tên miền cố định, ví dụ `ten-cua-ban.ngrok-free.dev` (giống Kaggle) |
| `MUSIC_WORKER_KEY` | Mật khẩu worker (giống Kaggle) |

## Mỗi lần dùng
- **Runtime → Run all** (Ctrl+F9). Lần đầu Colab hỏi quyền đọc Secrets → bấm **Grant access**.
- Chờ khoảng **10–15 phút** (tải thư viện + model ~10 GB) đến khi thấy **WORKER TẠO NHẠC ĐÃ SẴN SÀNG**.
- **Giữ tab Colab mở** trong lúc dùng. Rảnh lâu worker tự tắt và **tự ngắt runtime** để trả GPU (giữ quota Colab cho lần sau).
"""

COLAB_CONFIG = r"""
# ===================== CẤU HÌNH =====================
# Nên dùng Secrets (biểu tượng 🔑 bên trái). Chỉ điền ở đây nếu không dùng Secrets,
# và ĐỪNG chia sẻ notebook khi đã điền mã thật vào đây.
NGROK_AUTHTOKEN = ""   # Secret: NGROK_AUTHTOKEN
NGROK_DOMAIN = ""      # Secret: NGROK_DOMAIN  (vd: ten-cua-ban.ngrok-free.dev)
MUSIC_WORKER_KEY = ""  # Secret: MUSIC_WORKER_KEY (để trống = tự sinh mật khẩu ngẫu nhiên mỗi lần chạy)
IDLE_MINUTES = 30      # Tự tắt (và ngắt runtime) sau N phút không có việc (0 = không tự tắt)
MAX_GPUS = 1           # Colab miễn phí chỉ có 1 card T4
VOICE_CLONE = True     # Giọng hát clone: cài bộ đổi giọng ở nền, mất thêm ~10 phút
VOICE_READER = True    # Đọc giọng: app dùng chung máy này để đọc lời thoại, lồng tiếng (cài ở nền, thêm vài phút)
FILM_DRAWING = True    # Vẽ khung hình phim (cài ở nền, tải khoảng 9,5 GB, thêm vài phút)
"""

COLAB_HEAD = r"""
import base64, importlib.util, json, os, re, secrets, subprocess, sys, time, urllib.request
from pathlib import Path

TORCH_PINS = "__TORCH_PINS__"
YUE2_WHEEL = "__YUE2_WHEEL__"
SERVER_PKGS = "__SERVER_PKGS__"
TORCH_INDEX = "__TORCH_INDEX__"
PORT = 8000
LOG = Path("/content/music_worker.log")
KIT = Path("/content/yue2_models")  # model tải về đây (chạy lại trong cùng phiên thì không tải lại)
T0 = time.time()


def secret(name, current):
    if str(current).strip():
        return str(current).strip()
    try:
        from google.colab import userdata
        return (userdata.get(name) or "").strip()
    except Exception:
        return ""


"""

COLAB_STEPS = r"""
# ── 1. GPU ───────────────────────────────────────────────────────────────
print("🔍 [1/5] Kiểm tra GPU...")
try:
    smi = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True)
    gpu_list = smi.stdout.strip() if smi.returncode == 0 else ""
except FileNotFoundError:  # runtime chỉ có CPU: không có lệnh nvidia-smi
    gpu_list = ""
if not gpu_list:
    raise RuntimeError(
        "❌ Runtime này KHÔNG có GPU!\n"
        "   Runtime -> Change runtime type -> T4 GPU -> Save, rồi Runtime -> Run all.\n"
        "   Nếu Colab báo hết GPU (usage limit): thử lại sau vài giờ hoặc dùng notebook Kaggle.")
print("   " + gpu_list.replace("\n", "\n   "))

# ── 2. Cài thư viện ──────────────────────────────────────────────────────
print("\n🧩 [2/5] Cài thư viện (torch 2.10 + YuE2, ~3-5 phút)...")
need = [m for m in ("yue2", "fastapi", "uvicorn", "pyngrok") if importlib.util.find_spec(m) is None]
if not need:
    print("   ✓ Đã cài sẵn trong phiên này.")
else:
    ok = run(f"{sys.executable} -m pip install -q {TORCH_PINS} {TORCH_INDEX}") and \
         run(f"{sys.executable} -m pip install -q {YUE2_WHEEL} {SERVER_PKGS}")
    if not ok:
        raise RuntimeError("❌ Cài thư viện thất bại, xem chữ đỏ phía trên.")
    print("   (Dòng đỏ 'ERROR: pip's dependency resolver...' chỉ là cảnh báo, bỏ qua.)")
print(f"   ⏱️ {time.time() - T0:.0f} giây")

# ── 3. Tải model ─────────────────────────────────────────────────────────
print("\n📥 [3/5] Tải model YuE2-3B + YuE2-Vae (~10 GB, ~3-6 phút)...")
# Tải trong tiến trình riêng: không nạp numpy/torch vào kernel (đã bị thay bản ở bước 2)
download = r'''
import sys
from huggingface_hub import snapshot_download
patterns = ["config.json", "generation_config.json", "yue2_generation_config.json",
            "weights_manifest.json", "model.safetensors", "model.safetensors.index.json",
            "qwen.tiktoken", "modeling_yue2.py", "modeling_vae.py", "LICENSE",
            "THIRD_PARTY_NOTICES.md", "model-?????-of-?????.safetensors", "licenses/*"]
for repo, folder in (("m-a-p/YuE2-3B", "YuE2-3B"), ("m-a-p/YuE2-Vae", "YuE2-Vae")):
    path = snapshot_download(repo, local_dir=f"{sys.argv[1]}/{folder}", allow_patterns=patterns)
    print("   ✓", repo, "->", path, flush=True)
'''
if subprocess.run([sys.executable, "-c", download, str(KIT)]).returncode != 0:
    raise RuntimeError("❌ Tải model thất bại (mạng Colab chập chờn?). Chạy lại ô này.")
print(f"   ⏱️ {time.time() - T0:.0f} giây")

"""

COLAB_TAIL = r"""
# ── Rảnh quá lâu: ngắt runtime để trả GPU, giữ quota Colab cho lần sau ──
try:
    idle_stop = "không có việc trong" in LOG.read_text(encoding="utf-8", errors="replace")
except Exception:
    idle_stop = False
if idle_stop:
    print("🔌 Ngắt runtime Colab để trả GPU...")
    from google.colab import runtime
    runtime.unassign()
"""


def build_colab_main() -> str:
    # Dùng lại nguyên phần bật worker + đường hầm + giữ phiên của notebook Kaggle, chỉ đổi thư mục làm việc
    kaggle = build_worker_main()
    helpers = kaggle[kaggle.index("def run(cmd):"):kaggle.index("# ── 1. GPU")]
    shared = kaggle[kaggle.index("# ── 4. Bật worker"):].replace("/kaggle/working", "/content")
    head = (COLAB_HEAD
            .replace("__TORCH_PINS__", TORCH_PINS)
            .replace("__YUE2_WHEEL__", YUE2_WHEEL)
            .replace("__SERVER_PKGS__", SERVER_PKGS)
            .replace("__TORCH_INDEX__", TORCH_INDEX))
    return head + helpers + COLAB_STEPS + shared + COLAB_TAIL


def colab_notebook(cells: list[dict]) -> dict:
    return {
        "cells": cells,
        "metadata": {
            "accelerator": "GPU",
            "colab": {"provenance": [], "gpuType": "T4", "name": "YuE2_Music_Worker_Colab.ipynb"},
            "kernelspec": {"display_name": "Python 3", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 0,
    }


def main() -> None:
    NOTEBOOKS.mkdir(exist_ok=True)
    outputs = {
        "YuE2_Music_Prepare_Kaggle.ipynb": notebook([md(PREPARE_INTRO), code(PREPARE_CODE)], gpu=False),
        "Film_Draw_Prepare_Kaggle.ipynb": notebook(
            [md(DRAW_PREPARE_INTRO), code(DRAW_PREPARE_CODE.replace(
                "__DRAW_B64__", base64.b64encode((HERE / "draw_worker.py").read_bytes()).decode()))], gpu=False),
        "YuE2_Music_Worker_Kaggle.ipynb": notebook(
            [md(WORKER_INTRO), code(WORKER_CONFIG), code(build_worker_main())], gpu=True),
        "YuE2_Music_Worker_Colab.ipynb": colab_notebook(
            [md(COLAB_INTRO), code(COLAB_CONFIG), code(build_colab_main())]),
    }
    for name, nb in outputs.items():
        path = NOTEBOOKS / name
        path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
