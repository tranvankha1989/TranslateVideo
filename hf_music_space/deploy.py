"""
deploy.py — Đưa YuE2 Music Worker lên Hugging Face Spaces (GPU trả phí) bằng 1 lệnh.

    backend\\venv\\Scripts\\python.exe hf_music_space\\deploy.py --space yue2-music

Lệnh này:
  1. Tạo Space Docker (công khai, hoặc riêng tư với --private; nếu chưa có) dưới tài khoản của token.
  2. Đẩy Dockerfile + app.py + README.md + kaggle_music_worker/music_worker.py lên Space.
  3. Đặt Secret MUSIC_WORKER_KEY (mật khẩu worker) và HF_TOKEN (để worker tự Pause khi rảnh).
  4. Xin phần cứng GPU (mặc định t4-small) — tài khoản HF phải có thẻ thanh toán.
  5. In địa chỉ + mật khẩu để dán vào app (Tạo nhạc → Máy chủ).

Chạy lại lệnh này mỗi khi sửa music_worker.py để cập nhật Space (giữ nguyên mật khẩu cũ nếu không truyền --key).

Token: --token, biến môi trường HF_TOKEN, hoặc HF_TOKEN trong backend/.env. Cần quyền WRITE
(huggingface.co/settings/tokens → Create new token → Write).
"""
from __future__ import annotations

import argparse
import getpass
import os
import re
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORKER = ROOT / "kaggle_music_worker" / "music_worker.py"
SPACE_FILES = ("Dockerfile", "app.py", "README.md")

# Giá tham khảo theo giờ (USD) — kiểm tra lại ở huggingface.co/pricing#spaces
HARDWARE = {
    "t4-small": "T4 16 GB, RAM 15 GB — rẻ nhất, đã chạy thử trên Kaggle (~15–17 phút/bài 3,5 phút)",
    "t4-medium": "T4 16 GB, RAM 30 GB — như t4-small nhưng nhiều RAM hơn",
    "l4x1": "L4 24 GB — card đời mới, YuE2 chạy chế độ nhanh (CUDA Graph)",
    "a10g-small": "A10G 24 GB — card đời mới, YuE2 chạy chế độ nhanh",
    "a10g-large": "A10G 24 GB, RAM 46 GB",
}

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass


def read_env_token() -> str:
    for env_file in (ROOT / "backend" / ".env", ROOT / ".env"):
        if env_file.exists():
            match = re.search(r"^HF_TOKEN=(.*)$", env_file.read_text(encoding="utf-8", errors="replace"), re.M)
            if match and match.group(1).strip().strip("'\""):
                return match.group(1).strip().strip("'\"")
    return ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Đưa YuE2 Music Worker lên Hugging Face Spaces")
    parser.add_argument("--space", required=True, help="Tên Space, vd: yue2-music hoặc ten-ban/yue2-music")
    parser.add_argument("--hardware", default="t4-small", choices=sorted(HARDWARE),
                        help="Loại GPU (mặc định t4-small)")
    parser.add_argument("--key", default="", help="Mật khẩu worker. Bỏ trống: tự sinh khi tạo Space lần đầu")
    parser.add_argument("--idle", type=int, default=30, help="Tự Pause sau N phút không có việc (mặc định 30)")
    parser.add_argument("--no-voice", action="store_true", help="Tắt bộ đổi giọng hát clone (khởi động nhẹ hơn)")
    parser.add_argument("--no-hardware", action="store_true",
                        help="Chỉ đẩy code, không xin/đổi GPU (dùng khi cập nhật code)")
    parser.add_argument("--token", default="", help="HF token quyền write")
    parser.add_argument("--private", action="store_true",
                        help="Space riêng tư: app phải có HF_TOKEN của chủ Space (Cài đặt) mới gọi được")
    args = parser.parse_args()

    try:
        from huggingface_hub import CommitOperationAdd, HfApi
        from huggingface_hub.utils import HfHubHTTPError
    except ImportError:
        sys.exit("❌ Thiếu thư viện huggingface_hub. Chạy bằng python của backend: backend\\venv\\Scripts\\python.exe")

    if not WORKER.exists():
        sys.exit(f"❌ Không thấy {WORKER}")

    token = args.token or os.getenv("HF_TOKEN", "") or read_env_token()
    if not token:
        token = getpass.getpass("Dán HF token quyền WRITE (huggingface.co/settings/tokens): ").strip()
    api = HfApi(token=token)
    try:
        user = api.whoami()["name"]
    except Exception as exc:
        sys.exit(f"❌ Token Hugging Face không hợp lệ: {exc}")

    space = args.space if "/" in args.space else f"{user}/{args.space}"
    print(f"👤 Tài khoản: {user}\n📦 Space: {space}")

    exists = api.repo_exists(space, repo_type="space")
    try:
        api.create_repo(space, repo_type="space", space_sdk="docker", private=args.private, exist_ok=True)
    except HfHubHTTPError as exc:
        sys.exit(f"❌ Không tạo được Space (token cần quyền WRITE): {exc}")
    print("   ✓ Đã có Space" if exists else f"   ✓ Đã tạo Space mới ({'riêng tư: app cần HF_TOKEN ở Cài đặt' if args.private else 'công khai'})")

    # Secrets: chỉ chủ Space đọc được, worker nhận dưới dạng biến môi trường
    key = args.key.strip()
    if key or not exists:
        key = key or secrets.token_urlsafe(12)
        api.add_space_secret(space, "MUSIC_WORKER_KEY", key, description="Mật khẩu worker tạo nhạc")
        print("   ✓ Đã đặt mật khẩu worker (Secret MUSIC_WORKER_KEY)")
    api.add_space_secret(space, "HF_TOKEN", token, description="Để worker tự Pause Space khi rảnh")
    api.add_space_variable(space, "IDLE_MINUTES", str(args.idle))
    api.add_space_variable(space, "ENABLE_VOICE_CLONE", "0" if args.no_voice else "1")
    print(f"   ✓ Tự Pause sau {args.idle} phút rảnh | giọng hát clone: {'tắt' if args.no_voice else 'bật'}")

    print("⬆️  Đẩy code lên Space...")
    operations = [CommitOperationAdd(path_in_repo=name, path_or_fileobj=str(HERE / name)) for name in SPACE_FILES]
    operations.append(CommitOperationAdd(path_in_repo="music_worker.py", path_or_fileobj=str(WORKER)))
    operations.append(CommitOperationAdd(path_in_repo="colab_worker.py", path_or_fileobj=str(ROOT / "backend" / "colab_worker.py")))
    api.create_commit(space, repo_type="space", operations=operations,
                      commit_message="Cập nhật YuE2 Music Worker")
    print("   ✓ Xong. HF đang build image (~5–10 phút), sau đó tải model (~10 GB) và nạp lên GPU.")

    if not args.no_hardware:
        try:
            api.request_space_hardware(space, args.hardware)
            print(f"   ✓ Phần cứng: {args.hardware} — {HARDWARE[args.hardware]}")
        except HfHubHTTPError as exc:
            print(f"   ⚠️ Không xin được GPU {args.hardware}: {exc}\n"
                  "      Thường do tài khoản chưa có thẻ thanh toán: huggingface.co/settings/billing.\n"
                  "      Thêm thẻ rồi chạy lại lệnh, hoặc chọn GPU ở trang Space → Settings → Space Hardware.")
        try:
            # Lưới an toàn thứ 2: không có ai gọi tới trong 1 giờ thì HF tự cho Space ngủ
            api.set_space_sleep_time(space, 3600)
        except HfHubHTTPError:
            pass

    host = space.replace("/", "-").replace("_", "-").replace(".", "-").lower()
    print("\n" + "=" * 72)
    print(f"🔗 Địa chỉ worker : https://{host}.hf.space")
    print(f"🔑 Mật khẩu       : {key}" if key else
          "🔑 Mật khẩu       : giữ nguyên như lần trước (truyền --key để đổi)")
    print(f"🖥️  Trang Space    : https://huggingface.co/spaces/{space}")
    print("👉 App: Tạo nhạc → nút Máy chủ → dán địa chỉ + mật khẩu → Thử kết nối → Lưu")
    print("💤 Rảnh quá lâu Space tự Pause (thôi tính tiền). Bật lại: trang Space → Restart.")
    print("=" * 72)


if __name__ == "__main__":
    main()
