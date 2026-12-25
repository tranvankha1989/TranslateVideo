"""Cách chuyển từ cảnh trước sang cảnh này khi ghép cả tập."""
from app.schemas.film import FilmScene

from .engine.bridge import seconds
from .engine.weather import of

VERSION = "nối 1"  # tăng khi đổi cách chuyển cảnh: chỉ phải ghép lại tập


def place(s: FilmScene) -> list:
    return [s.background, s.background_image, s.background_frame.model_dump() if s.background_frame and s.background_image else None]


def key(s: FilmScene) -> str:
    return "image" if s.background_image else s.background


def moved(a: FilmScene, b: FilmScene) -> bool:
    return place(a) != place(b)


def how(a: FilmScene, b: FilmScene) -> str:
    """cut = cắt thẳng, dissolve = hoà hình, black = tối dần qua đen, bridge = đoạn trời đất chuyển dần."""
    if b.into != "auto":
        return "dissolve" if b.into == "bridge" and not moved(a, b) else b.into
    if b.caption.strip():  # "Mười năm sau": thời gian trôi qua
        return "black"
    return "bridge" if moved(a, b) else "dissolve"


def spec(a: FilmScene, b: FilmScene) -> dict:
    side = lambda s: {"key": key(s), "image": s.background_image, "frame": s.background_frame.model_dump() if s.background_frame else None, "air": of(s)}
    return {"from": side(a), "to": side(b)}


def added_seconds(scenes: list[FilmScene]) -> float:
    return sum(seconds(key(a), key(b)) for a, b in zip(scenes, scenes[1:]) if how(a, b) == "bridge")


def concat_line(path, frames: int) -> str:
    """Một mục trong danh sách nối của ffmpeg. Tên thư mục do người dùng đặt có thể chứa dấu nháy đơn."""
    name = path.as_posix().replace("'", "'\\''")
    return f"file '{name}'\nduration {frames / 30:.6f}\n"
