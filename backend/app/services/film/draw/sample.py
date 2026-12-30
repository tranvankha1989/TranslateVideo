"""Vẽ thử một hình của nhân vật, để biết máy vẽ có chạy và vẽ có giống không."""
from pathlib import Path

import cv2
import numpy as np

from app.schemas.film import FilmCharacter

from ..store import FilmError

PROMPT = ("The exact same character as image 1: keep the same head, face, colors, clothes and accessories. New pose: a powerful low fighting stance seen from "
          "the side facing right, knees bent wide, body leaning forward, cloth blowing back in the wind, determined eyes. Anime action illustration, bold ink "
          "lines, dramatic light, swirling wind energy and flying leaves, bamboo forest, full body, one single character, no text.")


def reference(files: Path, character: FilmCharacter) -> bytes:
    """Hình toàn thân trên nền trắng, vừa cỡ để gửi đi."""
    name = character.look.body_image
    path = files / name if name else None
    image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED) if path and path.is_file() else None
    if image is None:
        raise FilmError(f"{character.name} chưa có hình toàn thân. Hãy thêm hình cho nhân vật trước đã.")
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:
        alpha = image[..., 3:] / 255
        image = (image[..., :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
    scale = min(1, 768 / max(image.shape[:2]))
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".png", image)[1].tobytes()


def request(files: Path, character: FilmCharacter, seed: int) -> dict:
    return {"prompt": PROMPT, "refs": [reference(files, character)], "width": 512, "height": 512, "seed": seed, "steps": 4}
