"""
app/core/restart.py
───────────────────
Tự mở lại app sau khi cập nhật: một tiến trình Python ẩn chờ app tắt hẳn, chờ vỏ app mới thay xong rồi mở app.

Dùng cùng cách tách tiến trình với shell_update nên chạy được với mọi vỏ Electron đã cài trên máy người dùng.
"""

import ctypes
import os
import subprocess
import sys
from pathlib import Path

from app.core.config import BASE_DIR, logger
from app.core.shell_update import _LAUNCHER, _python_for_helper, schedule_shell_update

# Tham số: exe pid new log. App không tắt trong 90 giây thì thôi, để lần sau người dùng tự tắt app không bị mở lại.
_WORKER = r'''
import ctypes, os, subprocess, sys, time
exe, pid, new, log = sys.argv[1:5]
k32 = ctypes.windll.kernel32
k32.OpenProcess.restype = ctypes.c_void_p
k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]

def note(m):
    try:
        with open(log, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + m + "\n")
    except Exception:
        pass

h = k32.OpenProcess(0x00100000, False, int(pid))
if h and k32.WaitForSingleObject(h, 90000) != 0:
    note("App khong tat sau 90 giay, khong mo lai")
    sys.exit()
end = time.time() + 45
while os.path.isfile(new) and time.time() < end:  # vỏ app mới đang được thay
    time.sleep(.3)
time.sleep(.5)
env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "ELECTRON_"))}
f = 0x00000008 | 0x00000200
try:
    subprocess.Popen([exe], cwd=os.path.dirname(exe), env=env, creationflags=f, close_fds=True)
    note("Da mo lai app")
except OSError as e:
    note("Khong mo lai duoc app: %s" % e)
'''


def desktop_exe() -> Path | None:
    """File .exe của app đang chạy máy chủ này; None khi mở bằng trình duyệt hoặc chạy bản phát triển."""
    if sys.platform != "win32":
        return None
    k32 = ctypes.WinDLL("kernel32")
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32)]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = k32.OpenProcess(0x1000, False, os.getppid())  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        buf, size = ctypes.create_unicode_buffer(32768), ctypes.c_uint32(32768)
        found = k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
    finally:
        k32.CloseHandle(handle)
    exe = Path(buf.value) if found else None
    return exe if exe and (exe.parent / "resources" / "app.asar").is_file() else None


def busy_work() -> list[str]:
    """Những việc sẽ bị đứt nếu tắt app lúc này."""
    from app.services.film.manager import film_manager
    from app.services.music.music_manager import music_manager
    from app.services.video_translation_pipeline import _TASK_STORE

    out = []
    if any(j.active and j.kind != "panels" for j in film_manager.jobs.values()):  # tranh vẽ dở thì mở lại tự vẽ tiếp
        out.append("Làm phim")
    if any(t.get("status") in ("queued", "processing") for t in list(_TASK_STORE.values())):
        out.append("Dịch video")
    if music_manager.has_active():
        out.append("Tạo nhạc")
    return out


def schedule_restart(exe: Path) -> None:
    """Hẹn mở lại app ngay sau khi nó tắt. Giao diện tự đóng cửa sổ sau khi gọi hàm này."""
    root = BASE_DIR.parent
    schedule_shell_update(root)
    py = _python_for_helper()
    subprocess.Popen(
        [py, "-I", "-c", _LAUNCHER, py, "-I", "-c", _WORKER, str(exe), str(os.getppid()),
         str(root / "resources" / "app.asar.new"), str(root / "logs" / "shell_update.log")],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), close_fds=True,
    )
    logger.info("🔁 [Mở lại app] Đã hẹn mở lại app sau khi tắt.")
