"""Cách chuyển từ cảnh trước sang cảnh này khi ghép cả tập."""
from app.schemas.film import FilmScene

from .engine.backgrounds import place_key
from .engine.bridge import seconds
from .engine.deep import is_place
from .engine.weather import of

VERSION = "nối 1"  # tăng khi đổi cách chuyển cảnh: chỉ phải ghép lại tập


def place(s: FilmScene) -> list:
    """Nơi chốn, không tính giờ giấc."""
    if s.background_image and is_place(s.background_image):  # tranh ngày, tranh đêm của cùng một nơi vẫn là nơi đó
        return ["bay" if s.background in ("sunset", "dawn", "night") else s.background, s.place or "noi", None]
    return ["bay" if s.background in ("sunset", "dawn", "night") and not s.background_image and s.hour else s.background, s.background_image, s.background_frame.model_dump() if s.background_frame and s.background_image else None]


def key(s: FilmScene) -> str:
    return "image" if s.background_image else place_key(s.background, s.hour)


def moved(a: FilmScene, b: FilmScene) -> bool:
    """Khung cảnh sau lưng nhân vật có đổi không (đổi nơi, hoặc trời tối đi)."""
    return place(a) != place(b) or key(a) != key(b) or bool(a.background_image) and (a.hour != b.hour or a.background_image != b.background_image)


def how(a: FilmScene, b: FilmScene) -> str:
    """cut = cắt thẳng, dissolve = hoà hình, black = tối dần qua đen, bridge = đoạn trời đất chuyển dần."""
    if b.into != "auto":
        return "dissolve" if b.into == "bridge" and not moved(a, b) else b.into
    if b.hour and place(a) == place(b) and moved(a, b):  # vẫn ở đó, chỉ là trời tối dần hoặc sáng dần
        return "bridge"
    if b.caption.strip():  # "Mười năm sau": thời gian trôi qua
        return "black"
    return "bridge" if moved(a, b) else "dissolve"


def spec(a: FilmScene, b: FilmScene, views=(0, 0)) -> dict:
    side = lambda s: {"view": views[s is b], "key": key(s), "image": s.background_image, "frame": s.background_frame.model_dump() if s.background_frame else None, "hour": s.hour, "air": of(s)}
    return {"from": side(a), "to": side(b)}


def added_seconds(scenes: list[FilmScene]) -> float:
    return sum(seconds(key(a), key(b)) for a, b in zip(scenes, scenes[1:]) if how(a, b) == "bridge")


def concat_line(path, frames: int) -> str:
    """Một mục trong danh sách nối của ffmpeg. Tên thư mục do người dùng đặt có thể chứa dấu nháy đơn."""
    name = path.as_posix().replace("'", "'\\''")
    return f"file '{name}'\nduration {frames / 30:.6f}\n"
