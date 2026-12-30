"""
app/services/music/modal_setup.py
─────────────────────────────────
Nút "Tạo GPU" trong mục Máy chủ: cài máy chủ nhạc lên tài khoản Modal của người dùng mà không phải gõ lệnh.
Các bước: tải công cụ Modal -> đăng nhập trên trình duyệt -> đặt mật khẩu -> tải model -> tạo máy chủ -> lưu vào app.

Công cụ và thông tin đăng nhập nằm ở thư mục riêng (%LOCALAPPDATA%), không đụng tới ~/.modal.toml của máy
và không mất khi cập nhật app.
"""
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable, Optional

from app.core.config import BASE_DIR, logger
from app.schemas.music import ModalSetupStatus

MODAL_VERSION = "1.7.1"
WORKER_DIR = BASE_DIR.parent / "modal_music_worker"
MUSIC_WORKER = BASE_DIR.parent / "kaggle_music_worker" / "music_worker.py"
DRAW_WORKER = MUSIC_WORKER.with_name("draw_worker.py")
DATA_DIR = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "OmniVoice" / "modal"
TOOL_DIR = DATA_DIR / f"tool-{MODAL_VERSION}"
CONFIG_FILE = DATA_DIR / "modal.toml"

STEPS = ["Tải công cụ Modal", "Đăng nhập Modal", "Đặt mật khẩu", "Tải model AI lên Modal",
         "Tạo máy chủ GPU", "Lưu vào app"]
LOGIN_URL = re.compile(r"https://modal\.com/\S*token-flow\S*")
LOGIN_CODE = re.compile(r"Enter this code:\s*(\S+)")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

# (dấu hiệu trong log, câu báo cho người dùng)
KNOWN_ERRORS = [
    (r"payment method|billing|spend limit|credit", "Modal từ chối vì tài khoản chưa có thẻ thanh toán hoặc đã hết credit. "
                                                   "Vào modal.com → Settings → Usage & billing để kiểm tra."),
    (r"token (id|secret)?.*(invalid|expired|revoked|missing|not found)|AuthError|unauthenticated",
     "Phiên đăng nhập Modal không còn dùng được. Bấm Đổi tài khoản rồi đăng nhập lại."),
    (r"No space left|WinError 112", "Ổ đĩa hết chỗ trống."),
    (r"getaddrinfo|ConnectionError|Could not connect|Connection (refused|reset)|NewConnectionError|timed? ?out",
     "Mất kết nối mạng khi làm việc với Modal. Kiểm tra mạng rồi bấm thử lại, các bước đã xong sẽ chạy nhanh hơn."),
]


class ModalSetupError(RuntimeError):
    pass


class _Cancelled(Exception):
    pass


def _explain(lines: list[str]) -> str:
    text = "\n".join(lines)
    for pattern, message in KNOWN_ERRORS:
        if re.search(pattern, text, re.I):
            return message
    last = [ln for ln in lines if re.search(r"[A-Za-z]", ln)][-2:]
    return ("Modal báo lỗi: " + " ".join(last))[:400] if last else "Modal dừng đột ngột, hãy thử lại."


class ModalSetup:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status = ModalSetupStatus(steps=STEPS)
        self._started = 0.0
        self._cancel = threading.Event()
        self._proc: Optional[subprocess.Popen] = None

    # ── Gọi từ API ──────────────────────────────────────────────────────────
    def status(self) -> ModalSetupStatus:
        with self._lock:
            result = self._status.model_copy()
            if result.state == "running":
                result.elapsed_seconds = int(time.monotonic() - self._started)
        if not result.account:
            result.account = self._saved_account()
        return result

    def start(self, name: str, password: str, gpu: str, save: Callable[[dict[str, str]], None]) -> ModalSetupStatus:
        missing = [p.name for p in (WORKER_DIR / "app.py", WORKER_DIR / "serve.py", WORKER_DIR / "modal_cli.py",
                                    MUSIC_WORKER, DRAW_WORKER, BASE_DIR / "colab_worker.py") if not p.is_file()]
        if missing:
            raise ModalSetupError(f"Bản cài này thiếu file máy chủ nhạc ({', '.join(missing)}). Hãy cập nhật app.")
        with self._lock:
            if self._status.state == "running":
                raise ModalSetupError("Đang tạo máy chủ rồi, chờ xong đã.")
            self._cancel.clear()
            self._started = time.monotonic()
            self._status = ModalSetupStatus(state="running", steps=STEPS)
        threading.Thread(target=self._run, args=(name, password, gpu, save), daemon=True, name="modal-setup").start()
        return self.status()

    def cancel(self) -> ModalSetupStatus:
        self._cancel.set()
        self._kill()
        return self.status()

    def logout(self) -> ModalSetupStatus:
        with self._lock:
            if self._status.state == "running":
                raise ModalSetupError("Đang tạo máy chủ, chưa đổi tài khoản được.")
            CONFIG_FILE.unlink(missing_ok=True)
            self._status = ModalSetupStatus(steps=STEPS)
        return self.status()

    # ── Chạy nền ────────────────────────────────────────────────────────────
    def _set(self, **values) -> None:
        with self._lock:
            self._status = self._status.model_copy(update=values)

    def _run(self, name: str, password: str, gpu: str, save: Callable[[dict[str, str]], None]) -> None:
        env = {"MUSIC_MODAL_APP": name, "MUSIC_MODAL_GPU": gpu}
        app_file = str(WORKER_DIR / "app.py")
        try:
            self._step(0)
            self._install_tool()
            self._step(1)
            account = self._login()
            self._set(account=account, login_url=None, login_code=None)
            self._step(2)
            self._modal("@secret", name, stdin=password, timeout=120)
            self._step(3, "Lần đầu mất vài phút: Modal cài thư viện rồi tải model.")
            self._modal("run", f"{app_file}::download_models", env=env, timeout=3600, show=True)
            self._step(4)
            # recreate: tắt máy cũ (nếu có) để máy mới nhận đúng mật khẩu vừa đặt
            self._modal("deploy", app_file, "--strategy", "recreate", env=env, timeout=1800, show=True)
            url = self._value(self._modal("@url", name, timeout=120), "URL=")
            if not url:
                raise ModalSetupError("Đã tạo máy chủ nhưng Modal chưa trả về địa chỉ. Hãy bấm thử lại.")
            self._step(5)
            save({"MUSIC_WORKER_URL": url, "MUSIC_WORKER_KEY": password})
            self._set(state="done", step=len(STEPS), detail="", worker_url=url,
                      elapsed_seconds=int(time.monotonic() - self._started))
            logger.info("[Modal] Đã tạo máy chủ nhạc '%s' (%s)", name, gpu)
        except _Cancelled:
            self._set(state="cancelled", detail="", login_url=None, login_code=None)
        except ModalSetupError as exc:
            self._set(state="error", detail="", login_url=None, login_code=None, error=str(exc))
        except Exception as exc:
            logger.exception("[Modal] Lỗi khi tạo máy chủ")
            self._set(state="error", detail="", login_url=None, login_code=None, error=f"Lỗi không ngờ tới: {exc}"[:400])

    def _step(self, index: int, detail: str = "") -> None:
        if self._cancel.is_set():
            raise _Cancelled
        self._set(step=index, detail=detail)

    def _install_tool(self) -> None:
        if (TOOL_DIR / "modal" / "__init__.py").is_file():
            return
        # Tải vào thư mục tạm rồi mới đổi tên: tải dở dang thì lần sau không dùng nhầm bản thiếu file
        partial = DATA_DIR / "tool-partial"
        shutil.rmtree(partial, ignore_errors=True)
        partial.mkdir(parents=True, exist_ok=True)
        self._process([sys.executable, "-X", "utf8", "-m", "pip", "install", f"modal=={MODAL_VERSION}",
                       "--target", str(partial), "--only-binary", ":all:", "--no-input",
                       "--disable-pip-version-check", "--no-warn-conflicts"], timeout=900)
        shutil.rmtree(TOOL_DIR, ignore_errors=True)
        partial.rename(TOOL_DIR)

    def _login(self) -> str:
        if CONFIG_FILE.is_file():
            return self._value(self._modal("@account", timeout=90), "ACCOUNT=")
        self._set(detail="Trình duyệt sẽ mở trang Modal: đăng nhập rồi bấm đồng ý.")

        def on_line(line: str) -> None:
            if url := LOGIN_URL.search(line):
                self._set(login_url=url.group(0))
            if code := LOGIN_CODE.search(line):
                self._set(login_code=code.group(1))

        self._modal("token", "new", timeout=900, on_line=on_line,
                    timeout_message="Chờ đăng nhập Modal quá 15 phút. Bấm thử lại khi đã sẵn sàng.")
        return self._saved_account() or ""

    @staticmethod
    def _saved_account() -> Optional[str]:
        try:
            text = CONFIG_FILE.read_text(encoding="utf-8")
        except OSError:
            return None
        names = re.findall(r"^\[\"?([^\]\"]+)\"?\]", text, re.M)
        return names[-1] if names else None

    @staticmethod
    def _value(lines: list[str], prefix: str) -> str:
        return next((ln[len(prefix):] for ln in lines if ln.startswith(prefix)), "")

    def _modal(self, *args: str, **kwargs) -> list[str]:
        cmd = [sys.executable, "-X", "utf8", str(WORKER_DIR / "modal_cli.py"), str(TOOL_DIR), *args]
        return self._process(cmd, **kwargs)

    def _process(self, cmd: list[str], *, timeout: float, env: Optional[dict[str, str]] = None, stdin: str = "",
                 show: bool = False, on_line: Optional[Callable[[str], None]] = None,
                 timeout_message: str = "Modal phản hồi quá lâu. Hãy bấm thử lại.") -> list[str]:
        # Bỏ biến MODAL_* của máy để không lẫn sang tài khoản khác; COLUMNS rộng để link không bị ngắt dòng
        full_env = {k: v for k, v in os.environ.items() if not k.upper().startswith("MODAL_")}
        full_env.update({"MODAL_CONFIG_PATH": str(CONFIG_FILE), "COLUMNS": "500", "NO_COLOR": "1", **(env or {})})
        proc = subprocess.Popen(cmd, cwd=str(DATA_DIR), env=full_env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                creationflags=NO_WINDOW)
        self._proc = proc
        timed_out = threading.Event()

        def on_timeout() -> None:
            timed_out.set()
            self._kill()

        timer = threading.Timer(timeout, on_timeout)
        timer.start()
        lines: deque[str] = deque(maxlen=200)
        try:
            if self._cancel.is_set():  # bấm Hủy đúng lúc tiến trình vừa mở
                self._kill()
            try:
                proc.stdin.write(stdin + "\n")
                proc.stdin.close()
            except OSError:
                pass  # tiến trình đã dừng: lỗi thật nằm ở stdout
            for raw in proc.stdout:
                line = ANSI.sub("", raw).strip()
                if not line:
                    continue
                lines.append(line)
                if on_line:
                    on_line(line)
                if show:
                    self._set(detail=line[:160])
            code = proc.wait()
        finally:
            timer.cancel()
            self._proc = None
        if self._cancel.is_set():
            raise _Cancelled
        if timed_out.is_set():
            raise ModalSetupError(timeout_message)
        if code != 0:
            logger.warning("[Modal] Lệnh lỗi (mã %s): %s", code, " | ".join(list(lines)[-8:]))
            raise ModalSetupError(_explain(list(lines)))
        return list(lines)

    def _kill(self) -> None:
        proc = self._proc
        if proc is None or proc.poll() is not None:
            return
        if sys.platform == "win32":  # python của venv mở thêm tiến trình con -> tắt cả cây
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
        else:
            proc.kill()


modal_setup = ModalSetup()
