"""Chia sức máy lúc dựng phim: dựng nhanh nhưng vẫn chừa phần cho các chương trình khác, để máy không bị đơ."""
import os
import subprocess

import psutil

PART_GB = 0.75  # đo thật: một tiến trình vẽ cùng ffmpeg đi kèm dùng nhiều nhất 0,71 GB
SPARE_GB = 1.5  # luôn chừa lại cho Windows và trình duyệt
MOST = 6
# Chạy dưới mức ưu tiên thường: chuột, trình duyệt cần CPU lúc nào là được nhường lúc đó. Tiến trình con cũng theo mức này.
QUIET = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)


def parts() -> int:
    """Số tiến trình vẽ chạy song song, tính theo nhân thật và RAM đang trống ngay lúc này."""
    cores = psutil.cpu_count(logical=False) or max(1, (os.cpu_count() or 2) // 2)
    room = (psutil.virtual_memory().available / 2 ** 30 - SPARE_GB) / PART_GB
    return int(max(1, min(MOST, cores - 1, room)))
