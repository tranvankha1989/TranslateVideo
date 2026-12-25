"""Hộp chọn thư mục của Windows, mở trên máy đang chạy app."""
import os
import subprocess
import sys

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Cửa sổ chủ luôn nằm trên cùng để hộp chọn không bị trình duyệt che; in UTF-8 để tên tiếng Việt không hỏng
SCRIPT = """
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
$owner = New-Object System.Windows.Forms.Form
$owner.TopMost = $true
$box = New-Object System.Windows.Forms.FolderBrowserDialog
$box.Description = $env:PICK_TITLE
$box.ShowNewFolderButton = $true
if ($env:PICK_START) { $box.SelectedPath = $env:PICK_START }
if ($box.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Out.Write($box.SelectedPath) }
"""


def pick_folder(title: str, start: str = "") -> str:
    """Đợi người dùng chọn (gọi trong luồng phụ). Trả về chuỗi rỗng nếu họ bấm Huỷ."""
    if sys.platform != "win32":
        return ""
    done = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", SCRIPT], capture_output=True, encoding="utf-8", errors="replace",
                          timeout=600, creationflags=NO_WINDOW, env={**os.environ, "PICK_TITLE": title, "PICK_START": start})
    folder = (done.stdout or "").strip().lstrip("\ufeff")
    return folder if os.path.isdir(folder) else ""
