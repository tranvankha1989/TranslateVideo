"""Hình thử dáng: con rối của một nhân vật ở vài tư thế, để người dùng xem khớp xương đặt đúng chưa."""
import base64
from pathlib import Path

import cv2
import numpy as np

from .motion import HIP, _key, fit, pose, shape
from .puppet import _settled, build, draw_puppet, key

POSES = (("stand", "Đứng yên"), ("walk", "Bước đi"), ("guard", "Thủ thế"), ("kneel", "Quỳ một gối"), ("salute_low", "Cúi chào"), ("hit", "Trúng đòn"))
WIDE, HIGH = 300, 400


class _View:
    z = 1.1

    def p(self, x, y):
        return x * self.z + WIDE / 2, HIGH - 28 - y * self.z


def poses(image: Path, joints: dict, cape=None) -> dict:
    """{"joints": khớp app thật sự dùng, "poses": [{"label", "image"}]}."""
    src = str(image)
    look = {"body_image": src, "joints": joints}
    size, view, out = build(look), _View(), []
    for name, label in POSES:
        p = pose("02_01", 40).copy() if name == "walk" else shape(_key(name))
        p[:, 0] -= p[HIP, 0]
        im = np.full((HIGH, WIDE, 3), 226, np.uint8)
        draw_puppet(im, view, fit(p, size), 1., 1, src, joints, None, cape)
        ok, buf = cv2.imencode(".webp", im, [cv2.IMWRITE_WEBP_QUALITY, 88])
        out.append({"label": label, "image": "data:image/webp;base64," + base64.b64encode(buf.tobytes()).decode()})
    return {"joints": dict(_settled(src, key(joints))), "poses": out}
