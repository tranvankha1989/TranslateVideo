"""
Tạo notebook thử nghiệm "đổi giọng hát" trên Kaggle:
bài YuE2 -> tách giọng (Demucs) -> đổi sang giọng clone (Seed-VC, bản giọng hát) -> ghép lại với nhạc nền.

Chạy: python kaggle_music_worker/build_svc_test.py  -> notebooks/SeedVC_Singing_Test_Kaggle.ipynb
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "notebooks" / "SeedVC_Singing_Test_Kaggle.ipynb"


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)}


def code(text: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": text.strip("\n").splitlines(keepends=True)}


INTRO = """
# 🎤 Thử đổi giọng hát sang giọng clone (Seed-VC)

Notebook lấy **một bài hát YuE2** và **một đoạn giọng mẫu** (giọng clone của bạn), rồi:
1. Tách giọng hát khỏi nhạc nền (**BS-RoFormer**, sạch hơn Demucs; lỗi thì tự quay về Demucs)
2. Đổi giọng hát sang giọng mẫu (**Seed-VC**, bản dành cho giọng hát, giữ nguyên giai điệu)
3. Ghép giọng mới với nhạc nền

## Cách chạy
1. Cột phải: **Upload** (hoặc **Add Input → Upload**) → **New Dataset** → kéo vào **2 file** rồi bấm **Create**:
   - `song.mp3`: bài hát YuE2 (tên file phải bắt đầu bằng **song**)
   - `voice.wav`: đoạn giọng mẫu 5–25 giây (tên file phải bắt đầu bằng **voice**)
2. **Settings → Accelerator → GPU T4 x2** (1 card là đủ), Internet **On**.
3. Bấm **Run All**. Lần đầu mất khoảng 10–15 phút (phần lớn là cài đặt).
4. Kéo xuống cuối để **nghe so sánh**. File kết quả nằm ở **Output → svc_out** (tải về được).

> Bài giọng **nữ** mà giọng mẫu là **nam**: đặt `SEMITONE_SHIFT = -12`. Ngược lại (bài nam, giọng mẫu nữ): `+12`.
>
> **Bị méo/rè?** Nghe file 2 (giọng tách). File 2 đã méo → lỗi tách giọng. File 2 sạch mà file 3 méo → lỗi đổi giọng:
> dùng giọng mẫu là **giọng đang hát** (không nhạc nền), hoặc giảm `CFG_RATE`.
"""

CONFIG = """
# ==================== CẤU HÌNH ====================
SEMITONE_SHIFT = 0      # Chỉnh cao độ (nửa cung): bài nữ -> giọng nam: -12 ; bài nam -> giọng nữ: +12
DIFFUSION_STEPS = 50    # 30–50 cho giọng hát: cao hơn = kỹ hơn nhưng chậm hơn
CFG_RATE = 0.7          # Mức bám giọng mẫu (0.5–0.8). Méo/rè thì thử 0.5
VOCAL_GAIN_DB = 0.0     # Tăng/giảm âm lượng giọng khi ghép với nhạc nền
SEPARATOR = "roformer"  # "roformer" (sạch hơn) hoặc "demucs"
FP16 = False            # True nhanh hơn nhưng trên T4 dễ rè
"""

MAIN = r'''
import os, subprocess, sys, time
from pathlib import Path

T0 = time.time()
WORK = Path("/tmp/svc")                 # môi trường cài đặt (không lưu vào Output)
OUT = Path("/kaggle/working/svc_out")   # kết quả để nghe / tải về
WORK.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
VENV = WORK / "venv"
PY = VENV / "bin" / "python"
SEEDVC = WORK / "seed-vc"
SEP_VENV = WORK / "sepvenv"             # môi trường riêng cho bộ tách giọng RoFormer
SEP_PY = SEP_VENV / "bin" / "python"
SEP_BIN = SEP_VENV / "bin" / "audio-separator"
ROFORMER = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"


def sh(cmd, cwd=None, show_tail=False):
    """Chạy lệnh; lỗi thì in phần cuối log rồi dừng."""
    shown = cmd if isinstance(cmd, str) else " ".join(str(c) for c in cmd)
    print("   $", shown[:300])
    r = subprocess.run(cmd, shell=isinstance(cmd, str), cwd=cwd, text=True, capture_output=True)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-6000:])
        raise RuntimeError(f"❌ Lệnh lỗi (mã {r.returncode}). Chụp màn hình phần log phía trên gửi lại nhé.")
    if show_tail:
        print("\n".join((r.stdout + r.stderr).strip().splitlines()[-5:]))
    return r.stdout


def sh_live(cmd, cwd=None):
    """Chạy lệnh và in log trực tiếp (để thấy tiến trình các bước lâu)."""
    print("   $", " ".join(str(c) for c in cmd)[:300])
    proc = subprocess.Popen(cmd, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1)
    tail = []
    for line in proc.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-40:]
        if line:
            print("   " + line[-200:], flush=True)
    if proc.wait() != 0:
        raise RuntimeError(f"❌ Lệnh lỗi (mã {proc.returncode}). Chụp màn hình phần log phía trên gửi lại nhé.")


def step(title):
    print(f"\n{title}   (đã chạy {(time.time() - T0) / 60:.1f} phút)")


# ── 1. GPU ───────────────────────────────────────────────────────────────
step("🔍 [1/6] Kiểm tra GPU...")
try:
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True).stdout.strip()
except FileNotFoundError:
    gpu = ""
if not gpu:
    raise RuntimeError("❌ Phiên này KHÔNG có GPU! Settings -> Accelerator -> GPU T4 x2 rồi chạy lại.")
print("   " + gpu.replace("\n", "\n   "))

# ── 2. File đầu vào ──────────────────────────────────────────────────────
step("📂 [2/6] Tìm file song.* và voice.* trong Input...")
AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".ogg"}
found = sorted(p for p in Path("/kaggle/input").rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXT)
song = next((p for p in found if p.stem.lower().startswith("song")), None)
voice = next((p for p in found if p.stem.lower().startswith("voice")), None)
if not song or not voice:
    listing = "\n".join(f"   - {p}" for p in found) or "   (không có file âm thanh nào)"
    raise RuntimeError("❌ Thiếu file. Cần 1 file tên bắt đầu bằng 'song' và 1 file bắt đầu bằng 'voice'.\n"
                       f"   File đang có:\n{listing}")
print(f"   ✓ Bài hát : {song}")
print(f"   ✓ Giọng mẫu: {voice}")

# ── 3. Cài đặt (môi trường Python 3.10 riêng, không đụng thư viện của Kaggle) ──
step("📦 [3/6] Cài Seed-VC + Demucs + RoFormer (lần đầu vài phút)...")
if not (PY.exists() and (WORK / "ready").exists()):
    sh([sys.executable, "-m", "pip", "install", "-q", "uv"])
    sh(["uv", "venv", str(VENV), "--python", "3.10", "--seed"])
    sh(["uv", "pip", "install", "--python", str(PY), "torch==2.4.1", "torchaudio==2.4.1",
        "--index-url", "https://download.pytorch.org/whl/cu121"])
    if not SEEDVC.exists():
        sh(["git", "clone", "--depth", "1", "https://github.com/Plachtaa/seed-vc", str(SEEDVC)])
    # Bỏ torch (đã cài bản hợp T4) và các gói giao diện không cần
    skip = ("torch", "torchvision", "torchaudio", "gradio", "freesimplegui", "sounddevice", "--extra-index-url",
            "--index-url", "-i ")
    reqs = [l.strip() for l in (SEEDVC / "requirements.txt").read_text().splitlines()]
    keep = [l for l in reqs if l and not l.startswith("#") and not l.lower().startswith(skip)]
    (WORK / "req.txt").write_text("\n".join(keep) + "\n")
    print("   Gói cài thêm:", ", ".join(keep))
    sh(["uv", "pip", "install", "--python", str(PY), "-r", str(WORK / "req.txt")])
    sh(["uv", "pip", "install", "--python", str(PY), "demucs"])
    (WORK / "ready").write_text("ok")
else:
    print("   ✓ Đã cài từ lần chạy trước.")
sh([str(PY), "-c", "import torch; print('   torch', torch.__version__, '| CUDA:', torch.cuda.is_available())"],
   show_tail=True)
if SEPARATOR == "roformer" and not (WORK / "sep_ready2").exists():
    try:
        print("   Cài bộ tách giọng BS-RoFormer (môi trường riêng)...")
        sh(["uv", "venv", str(SEP_VENV), "--python", "3.10", "--seed"])
        sh(["uv", "pip", "install", "--python", str(SEP_PY), "torch==2.4.1", "torchaudio==2.4.1",
            "--index-url", "https://download.pytorch.org/whl/cu121"])
        sh(["uv", "pip", "install", "--python", str(SEP_PY), "audio-separator[gpu]"])
        (WORK / "sep_ready2").write_text("ok")
    except Exception as e:
        print(f"   ⚠️ Không cài được RoFormer ({e}). Dùng Demucs thay thế.")
        SEPARATOR = "demucs"

# ── 4. Tách giọng ────────────────────────────────────────────────────────
import numpy as np
import soundfile as sf
import librosa


def level_report(path, label):
    """In mức âm lượng và tỉ lệ mẫu bị cắt đỉnh (clip) để biết bước nào gây méo."""
    a, _ = sf.read(str(path), always_2d=True)
    peak = float(np.abs(a).max())
    clip = float((np.abs(a) >= 0.999).mean()) * 100
    rms = float(np.sqrt((a ** 2).mean()) + 1e-9)
    print(f"   📊 {label}: đỉnh {peak:.2f} | cắt đỉnh {clip:.3f}% | độ to {20 * np.log10(rms):.1f} dB"
          + ("  ⚠️ CÓ CẮT ĐỈNH" if clip > 0.01 else ""))


step(f"✂️ [4/6] Tách giọng hát khỏi nhạc nền ({SEPARATOR})...")
t = time.time()
vocals = inst = None
if SEPARATOR == "roformer":
    rdir = WORK / "sep_rf"
    if rdir.exists():
        for old in rdir.glob("*"):
            old.unlink()
    try:
        sh([str(SEP_BIN), str(song), "--model_filename", ROFORMER, "--output_dir", str(rdir),
            "--output_format", "WAV", "--model_file_dir", str(WORK / "sep_models")])
        vocals = next(rdir.glob("*(Vocals)*.wav"))
        inst = next(rdir.glob("*(Instrumental)*.wav"))
    except Exception as e:
        print(f"   ⚠️ RoFormer lỗi ({e}). Chuyển sang Demucs.")
        vocals = inst = None
if vocals is None:
    sh([str(PY), "-m", "demucs", "-n", "htdemucs_ft", "--two-stems=vocals", "-d", "cuda",
        "-o", str(WORK / "sep"), str(song)])
    sep_dir = WORK / "sep" / "htdemucs_ft" / song.stem
    vocals, inst = sep_dir / "vocals.wav", sep_dir / "no_vocals.wav"
print(f"   ✓ Xong sau {time.time() - t:.0f} giây")
level_report(song, "Bài gốc")
level_report(vocals, "Giọng tách")
level_report(voice, "Giọng mẫu")

# ── 5. Đổi giọng ─────────────────────────────────────────────────────────
step("🎙️ [5/6] Đổi giọng hát sang giọng mẫu (Seed-VC, lần đầu tải model ~1–2 phút)...")
t = time.time()
vc_dir = WORK / "vc"
vc_dir.mkdir(exist_ok=True)
for old in vc_dir.glob("*.wav"):
    old.unlink()
sh_live([str(PY), "inference.py",
    "--source", str(vocals), "--target", str(voice), "--output", str(vc_dir),
    "--diffusion-steps", str(DIFFUSION_STEPS), "--length-adjust", "1.0",
    "--inference-cfg-rate", str(CFG_RATE), "--f0-condition", "True", "--auto-f0-adjust", "False",
    "--semi-tone-shift", str(SEMITONE_SHIFT), "--fp16", str(bool(FP16))], cwd=str(SEEDVC))
converted = max(vc_dir.glob("*.wav"), key=lambda p: p.stat().st_mtime)
print(f"   ✓ Xong sau {time.time() - t:.0f} giây: {converted.name}")
level_report(converted, "Giọng sau khi đổi")

# ── 6. Ghép lại ──────────────────────────────────────────────────────────
step("🎚️ [6/6] Ghép giọng mới với nhạc nền...")

music, sr = sf.read(str(inst), always_2d=True)
voice_new, vsr = sf.read(str(converted), always_2d=True)
if vsr != sr:
    voice_new = librosa.resample(voice_new.T, orig_sr=vsr, target_sr=sr).T
if voice_new.shape[1] == 1:
    voice_new = np.repeat(voice_new, music.shape[1], axis=1)
n = max(len(music), len(voice_new))
music = np.pad(music, ((0, n - len(music)), (0, 0)))
voice_new = np.pad(voice_new, ((0, n - len(voice_new)), (0, 0)))
mix = music + voice_new * (10 ** (VOCAL_GAIN_DB / 20))
peak = float(np.abs(mix).max()) or 1.0
if peak > 0.98:
    mix = mix * (0.98 / peak)
sf.write(str(WORK / "final.wav"), mix, sr)


def to_mp3(src, name):
    dst = OUT / name
    sh(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-b:a", "192k", str(dst)])
    return dst


results = {
    "1. Bài gốc (YuE2)": to_mp3(song, "1_bai_goc.mp3"),
    "2. Giọng hát tách ra": to_mp3(vocals, "2_giong_tach.mp3"),
    "3. Giọng sau khi đổi": to_mp3(converted, "3_giong_moi.mp3"),
    "4. Bài hoàn chỉnh (giọng mới + nhạc nền)": to_mp3(WORK / "final.wav", "4_bai_giong_moi.mp3"),
}
print(f"\n✅ Xong toàn bộ sau {(time.time() - T0) / 60:.1f} phút. File ở Output → svc_out.")

from IPython.display import Audio, display, Markdown
for label, path in results.items():
    display(Markdown(f"**{label}**"))
    display(Audio(str(path)))
'''


def main() -> None:
    nb = {
        "cells": [md(INTRO), code(CONFIG), code(MAIN)],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
            "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True, "isGpuEnabled": True},
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }
    OUT.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
