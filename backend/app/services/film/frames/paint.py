"""Gửi các khung còn thiếu cho máy vẽ và cất hình. Hình cất theo nội dung lời tả nên sửa một khung thì chỉ khung đó phải vẽ lại."""
import os
from functools import lru_cache
from pathlib import Path
from typing import Callable
from uuid import uuid4

import cv2
import numpy as np

from .. import store
from ..draw.chain import Chain
from ..engine.deep import _star


def folder(project_id: str) -> Path:
    return store.project_dir(project_id) / "khung"


def picture(project_id: str, shot: dict):
    """File hình của một khung, kể cả khi chưa vẽ. Khung giữ nguyên hình trước thì không có."""
    if "file" in shot:
        return Path(shot["file"])
    return folder(project_id) / f"{shot['key']}.jpg" if "key" in shot else None


def staged(project_id: str, shots: list[dict]) -> list[dict]:
    """Các khung kèm đường dẫn hình, sẵn sàng để dựng."""
    path = lambda key: str(folder(project_id) / f"{key}.jpg")
    out = []
    for s in shots:
        if "act" in s:
            a = s["act"]
            s = s | {"act": a | {"place": a["place"] if Path(a["place"]).is_absolute() else path(a["place"])}}
        elif file := picture(project_id, s):
            s = s | {"picture": str(file)}
        out.append(s)
    return out


def missing(project_id: str, shots: list[dict]) -> list[dict]:
    """Các khung chưa có hình, hình giống hệt nhau chỉ tính một lần."""
    left = {s["key"]: s for s in shots if "key" in s and not picture(project_id, s).is_file()}
    return list(left.values())


@lru_cache(maxsize=48)
def _reference(path: str, _changed: float, most: int, top: float | None = None, land: bool = False) -> bytes:
    """Hình mẫu trên nền trắng, vừa cỡ để gửi đi."""
    image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise store.FilmError(f"Không đọc được hình mẫu {Path(path).name}.")
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:
        alpha = image[..., 3:] / 255
        image = (image[..., :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
    if top:  # chỉ lấy phần trên của người, tính từ đỉnh đầu
        solid = np.where((image < 245).any(2).any(1))[0]
        a, b = (solid[0], solid[-1]) if len(solid) else (0, len(image))
        image = image[a:a + max(8, int((b - a) * top))]
    if land:
        image = image[:, :image.shape[1] - _star(image)]  # dấu của Gemini mà gửi đi thì máy vẽ chép lại vào phim
    k = min(1, most / max(image.shape[:2]))
    if k < 1:
        image = cv2.resize(image, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".png", image)[1].tobytes()


def _land(project_id: str, ref: dict) -> Path:
    return folder(project_id) / f"noi_{store.digest(ref['draw'])}.jpg"


def request(project_id: str, shot: dict) -> dict:
    refs = []
    for r in shot["refs"]:
        path = Path(r["file"]) if "file" in r else _land(project_id, r)
        refs.append(_reference(str(path), path.stat().st_mtime, 768, r.get("top"), r["kind"] == "place"))
    w, h = shot["size"]
    return {"prompt": shot["prompt"], "refs": refs, "width": w, "height": h, "seed": int(shot["key"][:8], 16) % 2 ** 31, "steps": 4}


def _save(path: Path, data: bytes) -> None:
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise store.FilmError("Máy vẽ trả về hình hỏng.")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.stem}-{uuid4().hex[:6]}.tam")
    tmp.write_bytes(cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 94])[1].tobytes())
    os.replace(tmp, path)


def draw(project_id: str, shots: list[dict], make: Callable[[], Chain], count: Callable[[int, int, str], None]) -> list[str]:
    """Vẽ mọi khung còn thiếu; trả về lý do của những hình không vẽ được. count(xong mấy, tổng mấy, mã hình vừa xong)."""
    todo = missing(project_id, shots)
    lands = {_land(project_id, r): r["draw"] for s in todo for r in s["refs"] if "draw" in r}
    lands = {f: text for f, text in lands.items() if not f.is_file()}
    total, done, failed = len(todo) + len(lands), 0, []

    def saver(where: Callable[[str], Path]):
        def one(name: str, image: bytes, _host: str) -> None:
            nonlocal done
            _save(where(name), image)
            done += 1
            count(done, total, name)
        return one

    count(0, total, "")
    if lands:  # nơi chưa có tranh: vẽ tranh nơi đó trước để làm mẫu cho mọi khung
        wide = todo[0]["size"][0] > todo[0]["size"][1]
        make().run({f.stem: {"prompt": text, "refs": [], "width": 1024 if wide else 768, "height": 576 if wide else 1024, "seed": int(f.stem[4:12], 16) % 2 ** 31, "steps": 4} for f, text in lands.items()},
                   saver(lambda name: folder(project_id) / f"{name}.jpg"), lambda _n, why: failed.append(why))
        todo = [s for s in todo if all("file" in r or _land(project_id, r).is_file() for r in s["refs"])]
    if todo:
        make().run({s["key"]: request(project_id, s) for s in todo}, saver(lambda name: folder(project_id) / f"{name}.jpg"), lambda _n, why: failed.append(why))
    return failed
