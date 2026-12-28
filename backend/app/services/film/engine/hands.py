"""Bàn tay có đốt ngón: đặt lên vai, nắm chuôi binh khí. Vẽ sau cùng để tay nằm đúng trên thứ đang chạm."""
import cv2
import numpy as np

from .motion import LE, LH, NECK, RE, RH, ss


def shoulder(c, q, side):
    """Đỉnh bờ vai phía người kia đang đứng. side: người kia nhìn sang phía nào (1 phải, -1 trái)."""
    p = c.at(q, False)
    out = 6
    if c.look.get("body_image"):  # hình vẽ có bờ vai rộng: lùi ra tới mỏm vai
        from .puppet import frame_of, key

        out = max(out, 1.05 * max(abs(at[0]) for at in frame_of(c.look["body_image"], key(c.look.get("joints")))[3].values()))
    return p[NECK] + np.array([-side * out, -25]) * c.k


def cuff(c, far, tone):
    """Màu cổ tay: theo tay áo, băng quấn trong hình vẽ cho liền với cẳng tay."""
    if not c.look.get("body_image"):
        return tone
    from .puppet import _strips, key

    S = _strips(c.look["body_image"], key(c.look.get("joints")), c.look.get("cape"))[0]
    return np.array(S["fist"]["b" if far else "a"][1], float) * (.84 if far else 1)


def skin(c, far=False):
    """(bán kính nắm tay, màu tay, màu viền) theo hình vẽ của nhân vật."""
    if c.look.get("body_image"):
        from .puppet import _strips, frame_of, key

        joints = key(c.look.get("joints"))
        S = _strips(c.look["body_image"], joints, c.look.get("cape"))[0]
        r, _, ink = S["fist"]["b" if far else "a"]
        tone = S["hand"]["b" if far else "a"]
        return r * frame_of(c.look["body_image"], joints)[0], np.array(tone, float) * (.84 if far else 1), np.array(ink, float)
    tone = np.array(c.c2 if far else c.c, float)
    return 10., tone, tone * .45 if tone.sum() > 240 else np.minimum(255, tone * .5 + 90)


_dot = lambda q: tuple(int(round(float(k) * 16)) for k in q)


def finger(im, pts, wide, tone, ink, pen):
    """Một ngón: các đốt nối nhau, có viền và nếp gấp ở mỗi khớp."""
    for w, col in ((wide + 2 * pen, ink), (wide, tone)):
        for a, b in zip(pts, pts[1:]):
            cv2.line(im, _dot(a), _dot(b), tuple(map(float, col)), max(1, int(round(w))), cv2.LINE_AA, 4)
        cv2.circle(im, _dot(pts[-1]), int(w * 8), tuple(map(float, col)), -1, cv2.LINE_AA, 4)
    soft = tuple(map(float, tone * .5 + ink * .5))
    for a, b in zip(pts, pts[1:-1]):  # nếp ở khớp
        d = (np.asarray(b) - a) / (np.linalg.norm(np.asarray(b) - a) + 1e-6)
        n = np.array([-d[1], d[0]]) * wide * .38
        cv2.line(im, _dot(b - n), _dot(b + n), soft, max(1, int(round(pen * .7))), cv2.LINE_AA, 4)


def _palm(im, o, d, long, wide, tone, ink, pen):
    ang = float(np.degrees(np.arctan2(d[1], d[0])))
    for g, col in ((pen, ink), (0, tone)):
        cv2.ellipse(im, _dot(o), _dot((long + g, wide + g)), ang, 0, 360, tuple(map(float, col)), -1, cv2.LINE_AA, 4)


def rest(im, v, c, p, hand, spot, q, t0):
    """Bàn tay úp trên bờ vai: lòng bàn tay áp đỉnh vai, bốn ngón khum xuống phía trước, ngón cái ở sau."""
    far = hand == "L"
    r, tone, ink = skin(c, far)
    z = c.k * v.z
    r, pen = r * z * .95, max(1.2, 2.2 * z)
    wrist, s = np.array(v.p(*p[LH if far else RH])), np.array(v.p(*spot))
    away = np.linalg.norm(s - wrist)
    if away > r * 2.2:  # tay chưa với tới thì bàn tay ở nguyên đầu tay, không nối dài cổ tay ra cho tới vai
        s = wrist + (s - wrist) / away * r * 2.2
    d = np.array([np.sign(s[0] - wrist[0]) or 1., .18])
    d /= np.linalg.norm(d)
    down = np.array([d[0] * .16, 1.])
    press = .10 * np.sin(min(np.pi, max(0, (q - t0 - 14) / 16 * np.pi)))  # bóp nhẹ một cái
    o = s + np.array([-d[0] * r * .30, -r * .42])
    fore = np.array(v.p(*p[LE if far else RE]))
    way = (wrist - fore) / (np.linalg.norm(wrist - fore) + 1e-6)
    finger(im, [wrist - way * r * .4, o], r * 1.05, cuff(c, far, tone), ink, pen)  # cổ tay
    thumb = o + np.array([-d[0] * r * .35, r * .15])
    finger(im, [thumb, thumb + np.array([-d[0] * r * .20, r * .62]), thumb + np.array([d[0] * r * .02, r * 1.05])], r * .40, tone, ink, pen)
    for n in range(3, -1, -1):
        base = o + d * r * (-.42 + .46 * n)
        long = r * (.74, .84, .82, .66)[n]
        a = base + down * long * .62 + d * r * .16
        b = a + np.array([-d[0] * r * (.10 + press), long * .60])
        finger(im, [base, a, b], r * .40, tone, ink, pen)
    _palm(im, o, d, r * .88, r * .40, tone, ink, pen * .8)
    soft = tuple(map(float, tone * .55 + ink * .45))
    for n in range(4):  # khớp gốc ngón
        k = o + d * r * (-.42 + .46 * n) + np.array([0, r * .20])
        cv2.ellipse(im, _dot(k), _dot((r * .15, r * .10)), 0, 180, 360, soft, max(1, int(round(pen * .6))), cv2.LINE_AA, 4)


def fist(im, o, d, r, tone, ink, pen):
    """Bốn ngón quặp quanh chuôi, mỗi ngón hai đốt; ngón cái khoá lại phía trên. d: hướng chuôi trên màn hình."""
    n = np.array([-d[1], d[0]])
    _palm(im, o - n * r * .12, d, r * 1.02, r * .86, tone, ink, pen)
    for u in (-.68, -.24, .20, .62):
        a = o + d * r * u - n * r * .42
        finger(im, [a, a + n * r * .62 + d * r * .03, a + n * r * 1.18], r * .36, tone, ink, pen * .75)
    a = o + d * r * .80 - n * r * .55
    finger(im, [a, a + n * r * .55 + d * r * .12, a + n * r * 1.0 - d * r * .10], r * .34, tone, ink, pen * .75)


def clasp(im, v, c, p, way):
    """Ôm quyền: nắm tay gần áp vào lòng bàn tay kia dựng đứng phía trước."""
    r, tone, ink = skin(c)
    _, dark, _ = skin(c, True)
    z = c.k * v.z
    r, pen = r * z * .95, max(1.2, 2.2 * z)
    o = (np.array(v.p(*p[LH])) + np.array(v.p(*p[RH]))) / 2
    for e, h, t, dx in ((LE, LH, dark, .5), (RE, RH, tone, -.2)):  # cổ tay
        elbow = np.array(v.p(*p[e]))
        d = (o - elbow) / (np.linalg.norm(o - elbow) + 1e-6)
        finger(im, [o - d * r * 1.1, o + np.array([way * r * dx, r * .2])], r * 1.1, t, ink, pen)
    palm = o + np.array([way * r * .72, -r * .1])
    for n in (1, 0):  # các ngón tay kia khép lại, dựng thẳng
        a = palm + np.array([way * r * (.10 + .22 * n), -r * .3])
        finger(im, [a, a + np.array([way * r * .03, -r * .45]), a + np.array([way * r * .05, -r * (.92 - .14 * n)])], r * .50, dark, ink, pen * .8)
    _palm(im, palm, np.array([0., 1.]), r * .85, r * .42, dark, ink, pen)
    fist(im, o + np.array([-way * r * .22, 0]), np.array([0., -1.]), r * .92, tone, ink, pen)


def draw(im, v, c, p, q):
    for t0, t1, hand, spot in c.palms:
        if t0 <= q < t1:
            if hand == "own":  # bàn tay có sẵn trong hình, người kia vẽ phía trước che các ngón
                continue
            if hand == "LR":
                clasp(im, v, c, p, c.f(q))
            else:
                rest(im, v, c, p, hand, spot(q), q, t0)


def busy(c, q) -> str:
    """Tay nào đang vẽ riêng nên bỏ các ngón có sẵn trong hình: "a" gần, "b" xa."""
    return "".join({"L": "b", "R": "a", "own": ""}.get(h, "ab") for t0, t1, h, _ in c.palms if t0 <= q < t1)
