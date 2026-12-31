"""
draw_worker.py — phần vẽ khung hình phim, chạy cạnh music_worker.py trên cùng máy GPU (Kaggle hoặc Modal).
──────────────────────────────────────────────────────────────────────────────────────────────────────────
AI vẽ: FLUX.2 klein 4B (Apache 2.0) qua chương trình stable-diffusion.cpp, mỗi card một máy vẽ nạp sẵn.
Card T4 không đủ chỗ cho cả nhạc lẫn vẽ, nên khi có hình cần vẽ thì card rảnh cất YuE2 đi; có bài hát xếp hàng
hoặc nghỉ vẽ DRAW_IDLE_SECONDS thì trả card lại cho nhạc.

API (chung mật khẩu X-Worker-Key):
  GET    /api/draw/health             Đã cài xong chưa, vẽ được mấy hình cùng lúc
  POST   /api/draw/jobs               {prompt, refs: [PNG/JPEG base64], width, height, seed, steps} -> {id}
  GET    /api/draw/jobs/{id}          queued | running | completed | failed
  GET    /api/draw/jobs/{id}/image    Hình PNG (lấy xong thì xóa bằng DELETE)
  DELETE /api/draw/jobs/{id}

Biến môi trường: ENABLE_DRAW (mặc định 1), DRAW_DIR (chương trình), DRAW_MODELS (thư mục AI), DRAW_IDLE_SECONDS.
"""
import base64
import glob
import hashlib
import json
import logging
import os
import shutil
import stat
import subprocess
import threading
import time
import traceback
import urllib.error
import urllib.request
import uuid
import zipfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

DRAW_VERSION = "1.0.1"
ENABLE_DRAW = os.getenv("ENABLE_DRAW", "1").strip().lower() not in ("0", "false", "no", "")
DRAW_DIR = Path(os.getenv("DRAW_DIR", "/tmp/draw"))
MODEL_DIR = Path(os.getenv("DRAW_MODELS", str(DRAW_DIR / "models")))
IDLE_SECONDS = float(os.getenv("DRAW_IDLE_SECONDS", "150") or 150)
BASE_PORT = 8021
LOAD_SECONDS, PICTURE_SECONDS = 420, 420
KEEP_SECONDS = 3600   # hình vẽ xong mà app không lấy thì xóa sau chừng này
MAX_JOBS = 400

SD_URL = ("https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1352-400a530/"
          "sd-master-400a530-bin-Linux-Ubuntu-24.04-x86_64-cuda12.zip")
SD_SHA = "371de58a09cde25469771796e8d7fdd49d81d902bd8c722ec7bf110aa2abb4ef"
HF = "https://huggingface.co/"
MODELS = {"flux.gguf": HF + "unsloth/FLUX.2-klein-4B-GGUF/resolve/main/flux-2-klein-4b-Q8_0.gguf",
          "qwen.gguf": HF + "unsloth/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q8_0.gguf",
          "vae.safetensors": HF + "black-forest-labs/FLUX.2-klein-4B/resolve/main/vae/diffusion_pytorch_model.safetensors"}
# Chương trình vẽ cần glibc 2.38; máy Kaggle và Modal cũ hơn nên kèm bản của Ubuntu 24.04, chỉ riêng nó dùng
# archive.ubuntu.com có lúc chặn tải (403), nên thử lần lượt nhiều nơi rồi so mã file
MIRRORS = ("https://mirrors.edge.kernel.org/ubuntu/pool/main/g/", "http://azure.archive.ubuntu.com/ubuntu/pool/main/g/",
           "https://mirrors.mit.edu/ubuntu/pool/main/g/", "https://launchpad.net/ubuntu/+archive/primary/+files/",
           "http://archive.ubuntu.com/ubuntu/pool/main/g/")
NOBLE = {"glibc/libc6_2.39-0ubuntu8_amd64.deb": "af36c7ac770770fe3d3c10e85d6bc538e76e57570ba7db7d397fb9f654783ef3",
         "gcc-14/libstdc++6_14.2.0-4ubuntu2~24.04.2_amd64.deb": "6bbdae98df0b6ecaa52f552a6c09669f9b36421fa7f1062b364b08eef4caf82d",
         "gcc-14/libgcc-s1_14.2.0-4ubuntu2~24.04.2_amd64.deb": "7f73898296df2842701361260233d9938c7d3b4a8bbdf358db315ad7f156f193",
         "gcc-14/libgomp1_14.2.0-4ubuntu2~24.04.2_amd64.deb": "cfbb598141bdb90dfb7a76bd15de5c8997d555a77bee979fb3c3081d945c27d4"}

logger = logging.getLogger("draw")


def _kit() -> Path | None:
    """Bộ cài vẽ phim chuẩn bị sẵn (notebook Film Draw Prepare). Khác bản AI đang dùng thì coi như không có."""
    places = [Path(os.environ["DRAW_KIT"])] if os.getenv("DRAW_KIT") else \
        [p.parent for p in Path("/kaggle/input").glob("**/draw_kit/kit.json")]
    for place in places:
        try:
            info = json.loads((place / "kit.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if info.get("models") == MODELS and all((place / name).is_file() for name in MODELS):
            return place
    return None


def build_kit(kit: Path) -> None:
    """Chạy ở notebook chuẩn bị (CPU): tải sẵn AI và chương trình vẽ vào một thư mục. kit.json ghi sau cùng."""
    for index, name in enumerate(NOBLE):
        _download_deb(name, kit / f"{index}.deb")
    files = {**MODELS, "sd.zip": SD_URL}
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda item: _download(item[1], kit / item[0]), files.items()))
    (kit / "kit.json").write_text(json.dumps({"models": MODELS, "program": SD_URL}), encoding="utf-8")


def _from_kit(url: str, dest: Path, name: str) -> None:
    """Lấy file từ bộ cài, không có thì tải."""
    kit = _kit()
    if kit and (kit / name).is_file() and not dest.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(kit / name, dest)
    _download(url, dest)


def _sh(cmd: list, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace", **kwargs)


def _download(url: str, dest: Path, tries: int = 4) -> None:
    if dest.is_file():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp, open(part, "wb") as out:
                total, got = int(resp.headers.get("content-length") or 0), 0
                while chunk := resp.read(1 << 20):
                    out.write(chunk)
                    got += len(chunk)
            if total and got != total:
                raise OSError(f"thiếu dữ liệu ({got}/{total})")
            part.replace(dest)
            return
        except OSError as exc:
            if attempt == tries - 1:
                raise RuntimeError(f"Không tải được {dest.name}: {exc}") from exc
            time.sleep(5 * (attempt + 1))


def _download_deb(name: str, dest: Path) -> None:
    """Tải một gói Ubuntu: nơi này chặn hay đưa sai file thì sang nơi khác."""
    def good() -> bool:
        return dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == NOBLE[name]

    said = ""
    for mirror in MIRRORS:
        if good():
            return
        dest.unlink(missing_ok=True)
        try:
            _download(mirror + (name.split("/")[1] if "launchpad" in mirror else name), dest, tries=2)
        except RuntimeError as exc:
            said = str(exc)
    if not good():
        raise RuntimeError(f"Không tải được gói {name.split('/')[1]} từ nơi nào. {said}")


def download_models() -> None:
    global MODEL_DIR
    if kit := _kit():
        MODEL_DIR = kit
        logger.info(f"✓ Dùng AI vẽ trong bộ cài {kit}")
        return
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda item: _download(item[1], MODEL_DIR / item[0]), MODELS.items()))


def _cuda_dirs() -> list[str]:
    found = [os.path.dirname(line.split("=>")[1].strip()) for line in _sh(["ldconfig", "-p"]).stdout.splitlines()
             if "libcuda.so" in line and "=>" in line]
    found += [d for d in ("/usr/local/nvidia/lib64", "/usr/lib64-nvidia", "/usr/local/cuda/lib64") if os.path.isdir(d)]
    found += [os.path.dirname(p) for p in glob.glob("/usr/local/lib/python3*/*-packages/nvidia/*/lib/*.so*")]
    return list(dict.fromkeys(found))


def _restore_links(bundle: Path, folder: Path) -> None:
    """zipfile biến lối tắt (libcudart.so.12 -> libcudart.so.12.8.90) thành file chữ, thư viện không nạp được. Nối lại cho đúng."""
    with zipfile.ZipFile(bundle) as z:
        links = {i.filename: z.read(i).decode() for i in z.infolist() if stat.S_ISLNK(i.external_attr >> 16)}
    for name in links:
        real = name
        for _ in links:  # lối tắt có thể trỏ tới lối tắt khác
            real = (PurePosixPath(real).parent / links[real]).as_posix() if real in links else real
        if ".." in PurePosixPath(real).parts or not (folder / real).is_file():
            raise RuntimeError(f"Chương trình vẽ thiếu file {real}")
        (folder / name).unlink(missing_ok=True)
        os.link(folder / real, folder / name)


def install_program() -> None:
    """Tải chương trình vẽ. Không chạy thử ở đây: lúc dựng image Modal chưa có GPU."""
    if (DRAW_DIR / "program.ok").exists():
        return
    import sys

    bundle, bin_dir, noble = DRAW_DIR / "sd.zip", DRAW_DIR / "bin", DRAW_DIR / "noble"
    _from_kit(SD_URL, bundle, "sd.zip")
    digest = hashlib.sha256()
    with open(bundle, "rb") as fh:
        while chunk := fh.read(1 << 20):
            digest.update(chunk)
    if digest.hexdigest() != SD_SHA:
        bundle.unlink()
        raise RuntimeError("File chương trình vẽ tải về không đúng, hãy bật lại máy.")
    bin_dir.mkdir(parents=True, exist_ok=True)
    if _sh([sys.executable, "-m", "zipfile", "-e", bundle, bin_dir]).returncode:
        raise RuntimeError("Không giải nén được chương trình vẽ.")
    _restore_links(bundle, bin_dir)
    bundle.unlink()
    if _sh([sys.executable, "-m", "pip", "install", "-q", "patchelf"]).returncode:
        raise RuntimeError("Không cài được patchelf.")
    kit = _kit()
    for index, name in enumerate(NOBLE):
        deb = noble / f"{index}.deb"
        if kit and (kit / deb.name).is_file():
            deb.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(kit / deb.name, deb)
        _download_deb(name, deb)
        if _sh(["dpkg-deb", "-x", deb, noble / "root"]).returncode:
            raise RuntimeError(f"Không mở được {name.split('/')[1]}")
    loader = next(p for p in glob.glob(f"{noble}/root/**/ld-linux-x86-64.so.2", recursive=True) if os.path.isfile(p))
    program = _program()
    program.chmod(0o755)
    patchelf = next((p for p in (Path(sys.executable).with_name("patchelf"), Path("/usr/local/bin/patchelf")) if p.is_file()), "patchelf")
    done = _sh([patchelf, "--set-interpreter", loader, program])
    if done.returncode:
        raise RuntimeError(f"Không chỉnh được chương trình vẽ: {done.stderr[-200:]}")
    (DRAW_DIR / "program.ok").write_text("ok")


def _program() -> Path:
    return Path(next(iter(glob.glob(f"{DRAW_DIR}/bin/**/sd-server", recursive=True))))


def _program_env(gpu: int) -> dict[str, str]:
    root = f"{DRAW_DIR}/noble/root"
    libs = list(dict.fromkeys(os.path.dirname(p) for p in glob.glob(f"{root}/**/lib*.so*", recursive=True)
                              if "gconv" not in p and "/audit" not in p))
    env = {k: v for k, v in os.environ.items() if k != "MUSIC_WORKER_KEY"}
    env.update(CUDA_VISIBLE_DEVICES=str(gpu), LD_LIBRARY_PATH=":".join([*libs, str(_program().parent), *_cuda_dirs()]))
    return env


def _try_program() -> None:
    """Mở thử chương trình vẽ lúc bật máy, để thiếu thư viện thì báo ngay chứ không đợi tới hình đầu tiên."""
    program = _program()
    try:
        said = _sh([program, "--help"], cwd=str(program.parent), env=_program_env(0), timeout=60)
    except subprocess.TimeoutExpired:
        return
    if "error while loading shared libraries" in said.stderr:
        raise RuntimeError(f"Chương trình vẽ không mở được: {said.stderr.strip()[-300:]}")


class Painter:
    """Một máy vẽ trên một card."""

    def __init__(self, gpu: int) -> None:
        self.gpu, self.port, self.log = gpu, BASE_PORT + gpu, DRAW_DIR / f"painter{gpu}.log"
        program = _program()
        with open(self.log, "w") as out:
            self.proc = subprocess.Popen(
                [str(program), "--diffusion-model", str(MODEL_DIR / "flux.gguf"), "--llm", str(MODEL_DIR / "qwen.gguf"),
                 "--vae", str(MODEL_DIR / "vae.safetensors"), "--diffusion-fa", "--vae-tiling",
                 "--listen-ip", "127.0.0.1", "--listen-port", str(self.port)],
                cwd=str(program.parent), env=_program_env(gpu), stdout=out, stderr=subprocess.STDOUT)

    def _call(self, path: str, body: dict | None = None, timeout: float = 30) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Máy vẽ từ chối: {exc.read()[:300].decode(errors='replace')}") from exc

    def _dead(self) -> RuntimeError:
        return RuntimeError(f"Máy vẽ dừng đột ngột: {self.log.read_text(errors='replace')[-400:]}")

    def wait(self) -> None:
        deadline = time.time() + LOAD_SECONDS
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise self._dead()
            try:
                self._call("/sdcpp/v1/capabilities", timeout=5)
                return
            except (OSError, ValueError):
                time.sleep(1)
        raise RuntimeError("Máy vẽ nạp quá lâu.")

    def draw(self, req: dict) -> bytes:
        job = self._call("/sdcpp/v1/img_gen", {
            "prompt": req["prompt"], "width": req["width"], "height": req["height"], "seed": req["seed"],
            "sample_params": {"sample_steps": req["steps"], "guidance": {"txt_cfg": 1}},
            "ref_images": req["refs"], "vae_tiling_params": {"enabled": True}, "output_format": "png"})
        deadline = time.time() + PICTURE_SECONDS
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise self._dead()
            now = self._call(f"/sdcpp/v1/jobs/{job['id']}")
            if now["status"] == "completed":
                return base64.b64decode(now["result"]["images"][0]["b64_json"])
            if now["status"] in ("failed", "cancelled"):
                raise RuntimeError(str((now.get("error") or {}).get("message") or "Vẽ không xong"))
            time.sleep(0.5)
        raise RuntimeError("Vẽ một hình quá lâu.")

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(8)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(8)


class Draw:
    """Hàng đợi hình cần vẽ. gateway = Gateway của music_worker, giữ trạng thái từng card."""

    def __init__(self, gateway) -> None:
        self.gw = gateway
        self.state = "disabled"   # disabled | installing | ready | failed
        self.error: str | None = None
        self.jobs: dict[str, dict] = {}
        self.queue: deque[str] = deque()
        self.crashes = 0

    @property
    def active(self) -> bool:
        return bool(self.queue) or any(j["status"] == "running" for j in self.jobs.values())

    def install(self) -> None:
        self.state, started = "installing", time.time()
        try:
            install_program()
            _try_program()
            download_models()
            self.state = "ready"
            logger.info(f"✅ Phần vẽ phim đã cài xong sau {(time.time() - started) / 60:.1f} phút")
        except Exception as exc:
            self.state, self.error = "failed", f"{type(exc).__name__}: {str(exc)[-400:]}"
            logger.error(f"❌ Không cài được phần vẽ phim:\n{traceback.format_exc()}")
            return
        for index in range(len(self.gw.gpus)):
            threading.Thread(target=self._loop, args=(index,), name=f"draw{index}", daemon=True).start()

    # ── Việc gửi tới ────────────────────────────────────────────────────────
    def submit(self, req: dict) -> str:
        with self.gw.lock:
            now = time.time()
            for old in [k for k, j in self.jobs.items() if j["finished_at"] and now - j["finished_at"] > KEEP_SECONDS]:
                del self.jobs[old]
            if len(self.jobs) >= MAX_JOBS:
                raise RuntimeError("Hàng đợi vẽ đã đầy.")
            job_id = uuid.uuid4().hex[:12]
            self.jobs[job_id] = {"status": "queued", "req": req, "image": None, "error": None, "finished_at": None, "seconds": None}
            self.queue.append(job_id)
            self.gw.last_activity = now
        return job_id

    def delete(self, job_id: str) -> None:
        with self.gw.lock:
            self.jobs.pop(job_id, None)
            if job_id in self.queue:
                self.queue.remove(job_id)

    def public(self, job_id: str) -> dict:
        with self.gw.lock:
            job = self.jobs[job_id]
            return {"id": job_id, "error": job["error"], "status": job["status"], "seconds": job["seconds"],
                    "ahead": self.queue.index(job_id) if job_id in self.queue else 0}

    # ── Mượn và trả card ────────────────────────────────────────────────────
    def _borrow(self, index: int) -> bool:
        """Cất YuE2 khỏi card đang rảnh. Bài hát và câu đang đọc luôn được làm xong trước."""
        gw = self.gw
        with gw.lock:
            gpu = gw.gpus[index]
            if gw.stopping or not self.queue or gw.pending or gpu["job_id"] or gpu["state"] == "drawing":
                return False
            if index == gw.tts.gpu:
                # Đang đọc giọng từng câu thì đừng chen vào giữa: mỗi lần đổi card mất cả phút
                quiet = 60 if len(gw.gpus) > 1 else 20
                if gw.tts.active or gw.tts.waiting or time.time() - gw.tts.last_used < quiet:
                    return False
                gw.tts.stop()
            proc, gpu["proc"], gpu["state"] = gpu.get("proc"), None, "drawing"
        if proc is not None and proc.is_alive():
            proc.terminate()
            proc.join(10)
            if proc.is_alive():
                proc.kill()
                proc.join(5)
        return True

    def _give_back(self, index: int) -> None:
        with self.gw.lock:
            if not self.gw.stopping:
                self.gw._spawn(index)

    def _wanted(self, index: int, last: float) -> bool:
        """Còn giữ card không: có bài hát chờ thì card đầu tiên trả lại ngay, card kia vẽ tiếp."""
        gw = self.gw
        if gw.stopping:
            return False
        if gw.pending:
            serving = any(g["state"] in ("ready", "loading") and g.get("proc") for g in gw.gpus)
            if not serving:
                return False
        if index == gw.tts.gpu and gw.tts.waiting and (not self.queue or len(gw.gpus) > 1):
            return False
        return bool(self.queue) or time.time() - last < IDLE_SECONDS

    def _loop(self, index: int) -> None:
        while not self.gw.stopping:
            if self.state == "failed" or not self._borrow(index):
                time.sleep(0.5)
                continue
            painter = None
            try:
                painter = Painter(index)
                painter.wait()
                self.crashes = 0
                last = time.time()
                while True:
                    with self.gw.lock:
                        if not self._wanted(index, last):
                            break
                        job_id = self.queue.popleft() if self.queue else None
                        job = self.jobs.get(job_id) if job_id else None
                        if job:
                            job["status"] = "running"
                    if job is None:
                        if painter.proc.poll() is not None:
                            break
                        time.sleep(0.3)
                        continue
                    self._one(painter, job)
                    last = time.time()
            except Exception as exc:
                self.crashes += 1
                logger.error(f"❌ Máy vẽ trên GPU {index} lỗi:\n{traceback.format_exc()}")
                if self.crashes >= 3:
                    self._fail_all(f"Máy vẽ không khởi động được: {str(exc)[-300:]}")
            finally:
                if painter is not None:
                    painter.stop()
                self._give_back(index)

    def _one(self, painter: Painter, job: dict) -> None:
        started = time.time()
        try:
            job["image"] = painter.draw(job["req"])
            status = "completed"
        except Exception as exc:
            job["error"], status = str(exc)[-400:], "failed"
            logger.error(f"❌ Vẽ hình lỗi: {exc}")
        job["req"] = None
        job.update(seconds=round(time.time() - started, 1), finished_at=time.time(), status=status)
        self.gw.last_activity = time.time()

    def _fail_all(self, message: str) -> None:
        with self.gw.lock:
            self.state, self.error = "failed", message
            while self.queue:
                if job := self.jobs.get(self.queue.popleft()):
                    job.update(status="failed", error=message, finished_at=time.time(), req=None)


def add_routes(app, draw: Draw, require_key) -> None:
    from fastapi import Body, Depends, HTTPException
    from fastapi.responses import Response

    guard = [Depends(require_key)]

    def find(job_id: str) -> dict:
        if (job := draw.jobs.get(job_id)) is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hình này")
        return job

    @app.get("/api/draw/health", dependencies=guard)
    def draw_health():
        with draw.gw.lock:
            songs = bool(draw.gw.pending) or any(g["job_id"] for g in draw.gw.gpus)
            return {"service": "film-draw", "version": DRAW_VERSION, "state": draw.state, "error": draw.error,
                    "slots": max(1, len(draw.gw.gpus)), "queued": len(draw.queue), "songs": songs,
                    "gpu": next((g["name"] for g in draw.gw.gpus if g["name"]), None)}

    @app.post("/api/draw/jobs", dependencies=guard)
    def draw_job(body: dict = Body(...)):
        if draw.state != "ready" or draw.gw.stopping:
            raise HTTPException(status_code=503, detail=draw.error or "Phần vẽ phim đang cài, đợi vài phút rồi thử lại.")
        try:
            req = {"prompt": str(body["prompt"]).strip(), "refs": [str(r) for r in body.get("refs") or []],
                   "width": int(body["width"]), "height": int(body["height"]), "seed": int(body.get("seed") or 0),
                   "steps": int(body.get("steps") or 4)}
        except (KeyError, TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Yêu cầu vẽ không hợp lệ") from None
        ok = (0 < len(req["prompt"]) <= 6000 and len(req["refs"]) <= 4 and sum(map(len, req["refs"])) < 24_000_000
              and all(256 <= req[k] <= 1536 and req[k] % 16 == 0 for k in ("width", "height"))
              and 1 <= req["steps"] <= 12 and 0 <= req["seed"] < 2**31)
        if not ok:
            raise HTTPException(status_code=400, detail="Yêu cầu vẽ không hợp lệ")
        try:
            return {"id": draw.submit(req)}
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/api/draw/jobs/{job_id}", dependencies=guard)
    def draw_status(job_id: str):
        find(job_id)
        return draw.public(job_id)

    @app.get("/api/draw/jobs/{job_id}/image", dependencies=guard)
    def draw_image(job_id: str):
        job = find(job_id)
        if job["status"] != "completed":
            raise HTTPException(status_code=409, detail="Hình chưa vẽ xong")
        return Response(content=job["image"], media_type="image/png")

    @app.delete("/api/draw/jobs/{job_id}", dependencies=guard)
    def draw_delete(job_id: str):
        draw.delete(job_id)
        return {"ok": True}
