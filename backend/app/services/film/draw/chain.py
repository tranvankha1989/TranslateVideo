"""Vẽ một loạt hình, tự chuyển máy theo thứ tự Kaggle, Modal. Không còn máy nào thì hỏi người dùng rồi mới vẽ trên máy."""
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable

from app.core.config import logger

from . import local
from .hosts import ORDER, DrawBad, DrawOff, Remote, Stopped


def make(kind: str):
    return local.Local() if kind == "local" else Remote(kind)


class Chain:
    """ask(câu hỏi) phải chờ và trả về "local", "retry" hoặc "stop"."""

    def __init__(self, report: Callable[[str], None], ask: Callable[[dict], str], stopped: Callable[[], bool],
                 on_open: Callable[[str], None] = lambda _label: None):
        self.report, self.ask, self.stopped = report, ask, stopped
        self.on_open, self.host, self.tried = on_open, None, {}

    def _next(self) -> None:
        """Mở máy kế tiếp dùng được."""
        if self.host:
            self.host.close()
            self.host = None
        while True:
            for kind in ORDER:
                if kind not in self.tried and self._open(kind):
                    return
            answer = self.ask({"tried": [{"host": k, "reason": v} for k, v in self.tried.items()], "local": local.status()})
            if self.stopped() or answer == "stop":
                raise Stopped
            if answer == "retry":
                self.tried = {}
            elif self._open("local"):
                return

    def _open(self, kind: str) -> bool:
        host = make(kind)
        try:
            host.open(self.report, self.stopped)
        except DrawOff as exc:
            self.tried[kind] = str(exc)
            logger.warning(f"🎬 [Vẽ phim] {kind}: {exc}")
            return False
        self.host = host
        self.on_open(host.label)
        return True

    def run(self, todo: dict, done: Callable[[str, bytes, str], None], bad: Callable[[str, str], None]) -> None:
        """todo: {mã hình: yêu cầu}. Máy tắt giữa chừng thì các hình còn lại sang máy kế tiếp, hình đã vẽ được giữ."""
        left = dict(todo)
        try:
            while left:
                if not self.host:
                    self._next()
                host, off, halt = self.host, [], threading.Event()

                def one(name):
                    if halt.is_set() or self.stopped():
                        return name, None
                    try:
                        return name, host.draw(left[name], self.stopped)
                    except DrawOff as exc:
                        off.append(str(exc))
                        halt.set()
                        return name, None
                    except DrawBad as exc:
                        return name, exc

                with ThreadPoolExecutor(host.slots) as pool:
                    for task in as_completed([pool.submit(one, n) for n in list(left)]):
                        name, image = task.result()   # Stopped thì thoát ra ngoài
                        if image is None:
                            continue
                        del left[name]
                        if isinstance(image, DrawBad):
                            bad(name, str(image))
                        else:
                            done(name, image, host.kind)
                if self.stopped():
                    raise Stopped
                if off:
                    self.tried[host.kind] = off[0]
                    self.host = None
                    host.close()
        finally:
            if self.host:
                self.host.close()
                self.host = None
