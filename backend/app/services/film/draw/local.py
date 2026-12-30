"""Vẽ ngay trên máy người dùng. Lần đầu tải chương trình và AI vẽ (khoảng 6 GB), để ngoài thư mục app nên cập nhật app không mất."""
import atexit
import base64
import hashlib
import os
import shutil
import socket
import subprocess
import threading
import time
import zipfile
from pathlib import Path
from typing import Callable

import httpx

from .. import load
from .hosts import DrawBad, DrawOff, Stopped

DIR = Path(os.getenv("DRAW_LOCAL_DIR") or Path(os.getenv("LOCALAPPDATA") or Path.home()) / "OmniVoice" / "draw")
RELEASE = "https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1352-400a530/"
HF = "https://huggingface.co/"
PROGRAM = {"sd.zip": (RELEASE + "sd-master-400a530-bin-win-cuda12-x64.zip", "5418d1f04722f90dcbe6355371769899b677ada42e02af088ad62c6f86093b54", 469),
           "cu.zip": (RELEASE + "cudart-sd-bin-win-cu12-x64.zip", "fe20366827d357c00797eebb58244dddab7fd9a348d70090c3871004c320f38d", 563)}
MODELS = {"flux.gguf": (HF + "unsloth/FLUX.2-klein-4B-GGUF/resolve/main/flux-2-klein-4b-Q4_K_M.gguf", "", 2604),
          "qwen.gguf": (HF + "unsloth/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf", "", 2497),
          "vae.safetensors": (HF + "black-forest-labs/FLUX.2-klein-4B/resolve/main/vae/diffusion_pytorch_model.safetensors", "", 168)}
NEED_VRAM, ROOMY_VRAM, NEED_DISK_GB = 3800, 11000, 9
SECONDS_PER_PICTURE = 100   # đo trên GTX 1650 4 GB, để báo trước cho người dùng


def _vram() -> int:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                             timeout=10, creationflags=load.QUIET).stdout
        return int(out.split()[0])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return 0


def installed() -> bool:
    return (DIR / "bin" / "sd-server.exe").is_file() and all((DIR / "model" / n).is_file() for n in MODELS)


def status() -> dict:
    """{ok, reason, installed, download_gb, seconds}: để bảng hỏi nói rõ trước khi người dùng chọn."""
    have, reason = installed(), ""
    if _vram() < NEED_VRAM:
        reason = "Máy này không có card đồ họa NVIDIA từ 4 GB trở lên."
    elif not have:
        home = next(p for p in (DIR, *DIR.parents) if p.exists())
        if shutil.disk_usage(home).free < NEED_DISK_GB * 1024 ** 3:
            reason = f"Ổ {home.drive or home} không đủ {NEED_DISK_GB} GB trống để tải AI vẽ."
    todo = 0 if have else sum(v[2] for v in (PROGRAM | MODELS).values())
    return {"ok": not reason, "reason": reason, "installed": have, "download_gb": round(todo / 1000, 1), "seconds": SECONDS_PER_PICTURE}


class Local:
    kind, label, slots = "local", "máy của bạn", 1
    _busy = threading.Lock()   # card nhỏ chỉ đủ một máy vẽ

    def __init__(self):
        self.proc, self.port, self.held = None, 0, False

    def open(self, report: Callable[[str], None], stopped: Callable[[], bool]) -> None:
        state = status()
        if not state["ok"]:
            raise DrawOff(state["reason"])
        while not self._busy.acquire(timeout=1):
            report("Máy đang vẽ cho việc khác, đợi tới lượt")
            if stopped():
                raise Stopped
        self.held = True
        try:
            if not state["installed"]:
                self._install(report, stopped)
            report("Đang mở AI vẽ trên máy")
            self._serve(stopped)
        except BaseException:
            self.close()
            raise

    def _install(self, report, stopped) -> None:
        items = {DIR / n: v for n, v in PROGRAM.items() if not (DIR / "bin" / "sd-server.exe").is_file()}
        items |= {DIR / "model" / n: v for n, v in MODELS.items()}
        total, done = sum(v[2] for v in items.values()), 0
        for path, (url, sha, size) in items.items():
            if not path.is_file():
                self._fetch(url, path, sha, stopped, lambda mb, d=done: report(f"Đang tải AI vẽ về máy ({(d + mb) / 1000:.1f}/{total / 1000:.1f} GB, chỉ lần đầu)"))
            done += size
        if (DIR / "sd.zip").is_file():
            fresh = DIR / "bin.tam"
            shutil.rmtree(fresh, ignore_errors=True)
            for name in PROGRAM:
                with zipfile.ZipFile(DIR / name) as z:
                    z.extractall(fresh)
            shutil.rmtree(DIR / "bin", ignore_errors=True)
            fresh.rename(DIR / "bin")
            for name in PROGRAM:
                (DIR / name).unlink()

    @staticmethod
    def _fetch(url: str, path: Path, sha: str, stopped, tell) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        for attempt in range(5):   # rớt mạng thì tải nối tiếp từ chỗ dở
            have = part.stat().st_size if part.is_file() else 0
            try:
                with httpx.stream("GET", url, headers={"Range": f"bytes={have}-"} if have else {}, timeout=60, follow_redirects=True) as r:
                    if r.status_code != 416:
                        r.raise_for_status()
                        if r.status_code != 206:
                            have = 0
                        whole = have + int(r.headers.get("content-length") or 0)
                        with open(part, "ab" if have else "wb") as f:
                            for chunk in r.iter_bytes(1 << 20):
                                f.write(chunk)
                                have += len(chunk)
                                tell(have / 1e6)
                                if stopped():
                                    raise Stopped
                        if whole and have != whole:
                            raise httpx.ReadError("thiếu dữ liệu")
                if sha:
                    with open(part, "rb") as f:
                        if hashlib.file_digest(f, "sha256").hexdigest() != sha:
                            part.unlink()
                            raise httpx.ReadError("file tải về không đúng")
                os.replace(part, path)
                return
            except httpx.HTTPError as exc:
                if attempt == 4:
                    raise DrawOff(f"không tải được AI vẽ ({exc})") from exc
                time.sleep(3)

    def _serve(self, stopped) -> None:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        model = DIR / "model"
        cmd = [str(DIR / "bin" / "sd-server.exe"), "--diffusion-model", str(model / "flux.gguf"), "--llm", str(model / "qwen.gguf"),
               "--vae", str(model / "vae.safetensors"), "--diffusion-fa", "--vae-tiling", "--listen-ip", "127.0.0.1", "--listen-port", str(self.port)]
        if _vram() < ROOMY_VRAM:
            cmd.append("--offload-to-cpu")
        self.log = open(DIR / "may-ve.log", "w", encoding="utf-8")
        self.proc = subprocess.Popen(cmd, cwd=str(DIR / "bin"), stdout=self.log, stderr=subprocess.STDOUT, creationflags=load.QUIET)
        atexit.register(self.close)
        for _ in range(240):
            if stopped():
                raise Stopped
            if self.proc.poll() is not None:
                break
            try:
                self._ask("GET", "/sdcpp/v1/capabilities")
                return
            except httpx.HTTPError:
                time.sleep(.5)
        raise DrawOff("AI vẽ không mở được trên máy này")

    def _ask(self, method: str, path: str, **kw) -> dict:
        r = httpx.request(method, f"http://127.0.0.1:{self.port}{path}", timeout=30, trust_env=False, **kw)
        if r.status_code == 400:
            raise DrawBad(r.text[:200])
        r.raise_for_status()
        return r.json()

    def draw(self, req: dict, stopped: Callable[[], bool]) -> bytes:
        try:
            job = self._ask("POST", "/sdcpp/v1/img_gen", json={
                "prompt": req["prompt"], "width": req["width"], "height": req["height"], "seed": req["seed"],
                "sample_params": {"sample_steps": req["steps"], "guidance": {"txt_cfg": 1}},
                "ref_images": [base64.b64encode(r).decode() for r in req["refs"]], "vae_tiling_params": {"enabled": True}, "output_format": "png"})
            while True:
                if stopped():
                    raise Stopped
                now = self._ask("GET", f"/sdcpp/v1/jobs/{job['id']}")
                if now["status"] == "completed":
                    return base64.b64decode(now["result"]["images"][0]["b64_json"])
                if now["status"] in ("failed", "cancelled"):
                    raise DrawBad((now.get("error") or {}).get("message") or "AI vẽ báo lỗi")
                time.sleep(.7)
        except httpx.HTTPError as exc:
            raise DrawOff("AI vẽ trên máy dừng đột ngột, có thể do thiếu bộ nhớ") from exc

    def close(self) -> None:
        if self.proc:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(10)
            self.log.close()
            atexit.unregister(self.close)
            self.proc = None
        if self.held:
            self.held = False
            self._busy.release()
