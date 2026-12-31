"""Dựng một cảnh từ các khung hình đã vẽ: xếp giờ theo giọng đọc, chuyển động máy quay, tiếng động. Chạy trong tiến trình vẽ riêng."""
import json
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

FPS, TAIL, FADED, MIX = 30, .45, 8, 6
SOFT = ("in", "out", "still", "left", "right", "up")
ROOM = 1.12  # hình phóng to hơn khung phim chừng này để máy quay tiến lại gần vẫn nét


def timeline(shots: list[dict], voices: dict[str, float]) -> tuple[list[dict], list[tuple], list[tuple]]:
    """(đoạn hình, tiếng động, lời đọc); thời gian tính bằng khung hình phim. voices: {mã câu: dài mấy giây}."""
    groups: list[list[dict]] = []
    for s in shots:
        if s.get("prop"):  # dáng người, nền trơn: chỉ để cắt ra dùng, không chiếu
            continue
        if groups and groups[-1][0]["beat"] == s["beat"]:
            groups[-1].append(s)
        else:
            groups.append([s])
    parts, sounds, says, t, waiting = [], [], [], 0., None
    for g in groups:
        key = g[0]["beat"] or "caption"
        spoken = voices.get(key)
        need = (spoken or 0) + TAIL if spoken else 0
        fixed = sum(s["seconds"] for s in g)
        free = [s for s in g if not s["seconds"]]
        if spoken:
            says.append((round((t + (.5 if key == "caption" else .1)) * FPS), key))
            need += .5 if key == "caption" else .1
        if free:
            each = max(need - fixed, (.9 if len(free) > 1 else 1.2) * len(free) if need or len(free) > 1 else 0) / len(free)
        stretch = max(1., need / fixed) if not free and fixed else 1.
        for s in g:
            long = s["seconds"] * stretch if s["seconds"] else each
            for name, at in s["sfx"]:
                sounds.append((round((t + at) * FPS), name))
            a, b = round(t * FPS), round((t + long) * FPS)
            t += long
            if b <= a:
                continue
            if "picture" not in s and "act" not in s:  # giữ hình trước; đầu cảnh chưa có hình nào thì mượn hình sắp tới
                if parts:
                    parts[-1]["b"] = b
                else:
                    waiting = a if waiting is None else waiting
                continue
            if "act" in s:
                parts.append({"picture": s["id"], "act": s["act"], "a": a if waiting is None else waiting, "b": b, "move": "act"})
                waiting = None
                continue
            if parts and parts[-1]["picture"] == s["picture"] and s["move"] in SOFT:
                parts[-1]["b"] = b
                continue
            parts.append({"picture": s["picture"], "a": a if waiting is None else waiting, "b": b, "move": s["move"]})
            waiting = None
    return parts, sounds, says


def camera(move: str, k: int, n: int) -> tuple[float, float, float, float]:
    """(độ phóng, lệch ngang, lệch dọc tính theo phần chừa sẵn, độ loá sáng) ở khung thứ k trong n khung."""
    u, slow = k / max(1, n - 1), min(1., n / 150)  # đoạn ngắn thì đi ít, để tốc độ máy lúc nào cũng êm
    if move == "in":
        return 1 + .09 * slow * u, 0, 0, 0
    if move == "out":
        return 1 + .09 * slow * (1 - u), 0, 0, 0
    if move in ("left", "right"):
        return 1.12, max(.4, slow) * (2 * u - 1) * (1 if move == "right" else -1), 0, 0
    if move == "up":
        return 1.12, 0, max(.4, slow) * (2 * u - 1), 0
    if move == "rush":
        return 1 + .13 * (1 - (1 - u) ** 3), 0, 0, 0
    if move == "hit":
        fade = np.exp(-k / 5)
        return 1.04 + .10 * fade, .55 * fade * np.sin(k * 2.7), .45 * fade * np.cos(k * 3.3), (0, .75, .35, .12)[k + 1] if k < 3 else 0
    if move == "shake":
        fade = np.exp(-k / 14)
        return 1.03, .3 * fade * np.sin(k * 2.1), .25 * fade * np.cos(k * 2.9), 0
    return 1 + .02 * slow * u, 0, 0, 0


def fit(image, w: int, h: int):
    """Phóng hình phủ kín khung phim, làm nét lại đường viền."""
    k = ROOM * max(w / image.shape[1], h / image.shape[0])
    big = cv2.resize(image, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4)
    return cv2.addWeighted(big, 1.5, cv2.GaussianBlur(big, (0, 0), 2.2), -.5, 0)


def look(big, w: int, h: int, zoom: float, dx: float, dy: float):
    """Cắt phần máy quay đang nhìn. zoom 1 là thấy cả hình; dx, dy từ -1 tới 1 là hai mép."""
    H, W = big.shape[:2]
    s = min(W / w, H / h) / zoom
    x, y = (W - w * s) / 2 * (1 + np.clip(dx, -1, 1)), (H - h * s) / 2 * (1 + np.clip(dy, -1, 1))
    return cv2.warpAffine(big, np.float32([[s, 0, x], [0, s, y]]), (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def _stage(job: dict, n: int):
    """Phần sân khấu mà bộ phối tiếng, bộ vẽ mưa gió cần biết."""
    from app.services.film.engine import genres, noises, weather
    from app.services.film.engine.backgrounds import place_key

    scene = job["scene"]
    S = SimpleNamespace(N=n, sfx=[], HIT=[], say=[], drops=[], nv=[], gusts=[], cued=[], bolts=[], air=[], thin=[], nen=place_key(scene.get("background") or "sunset", scene.get("hour")), wind=0., thick=0,
                        rain=int(bool(scene.get("rain"))), CLK=np.arange(n + 2, dtype=float), CAM=np.zeros((n + 2, 4)), real=lambda q: int(round(q)), genre=genres.style(job.get("genre")), closing=None)
    for k, name in enumerate(noises.beds(scene)):
        S.sfx.append((0, "bed_" + name, noises.BEDS[name][2] * (1 if k == 0 else .7), 0))
    if n > 420:
        for k, name in enumerate(noises.distant(scene)):
            S.sfx.append((n * (.3 + .45 * k), name, .3, -.6 if k % 2 else .6))
    weather.setup(S, scene)
    if S.rain:
        S.sfx.append((0, "rain", .8, 0))
    return S


def _caption(f, words: str, i: int, last: int):
    from app.services.film.engine.draw import TALL, text

    if 8 <= i < last:
        text(f, words.upper(), min(1, (i - 8) / 12, (last - i) / 12), 470 if TALL else 250, 64, (255, 244, 222))


def _subtitle(f, job, words: str, i: int, a: int, n: int):
    from app.services.film.engine.draw import TALL, Ht, text

    if words and a - 2 <= i < a + n:
        pos = job.get("sub_pos") or 0
        text(f, words, min(1, (i - a + 2) / 5, (n - i + a) / 6), Ht * pos // 100 if pos else 1540 if TALL else 962, round((56 if TALL else 48) * job.get("sub_size", 100) / 100), centred=TALL or pos > 0)


def _pictures(parts: list[dict], w: int, h: int):
    """Hình của phim theo từng khung, chưa có mưa gió và chữ."""
    held = {}  # hình vừa dùng, phòng khi quay lại góc cũ

    def load(path):
        if path not in held:
            if len(held) > 3:
                held.pop(next(iter(held)))
            image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise RuntimeError(f"Không đọc được hình {Path(path).name}")
            held[path] = fit(image, w, h)
        return held[path]

    def view(part, k):
        z, dx, dy, light = camera(part["move"], k, part["b"] - part["a"])
        f = look(load(part["picture"]), w, h, z, dx, dy)
        return cv2.addWeighted(f, 1 - light, np.full_like(f, 255), light, 0) if light else f

    before = None
    for part in parts:
        n = part["b"] - part["a"]
        if "act" in part:
            from . import act

            yield from act.frames(part["act"], n, w, h, FPS)
            before = part
            continue
        melt = before and before["move"] in SOFT and part["move"] in SOFT and n > 2 * MIX
        for k in range(n):
            f = view(part, k)
            if melt and k < MIX:  # cảnh êm thì hoà hình, đánh nhau thì cắt thẳng
                f = cv2.addWeighted(view(before, before["b"] - before["a"] - 1), 1 - (k + 1) / (MIX + 1), f, (k + 1) / (MIX + 1), 0)
            yield f
        before = part


def render(job: dict) -> None:
    from app.services.film.engine import weather
    from app.services.film.engine.draw import Ht, W
    from app.services.film.engine.mixer import SR, cue_sheet, preview_mix, read_mono, scene_audio
    from app.services.film.engine.stage import rain
    from app.services.film.engine.worker import _encode

    scene, out, voices = job["scene"], Path(job["out_dir"]), job.get("voices") or {}
    long = {k: len(read_mono(v)) / SR for k, v in voices.items()}
    parts, sounds, says = timeline(job["shots"], long)
    n = parts[-1]["b"]
    print("TOTAL", n, flush=True)
    S = _stage(job, n)
    away = SimpleNamespace(x=lambda _t: 0)
    for t, name in sounds:
        if name.startswith("hit:"):
            S.HIT.append((t, name[4:], None, away, 0))
        else:
            S.sfx.append((t, name, 1., 0))
        if name.startswith(("hit:", "skill:")):
            S.gusts.append((t, t + 45))
        if name in ("thunder",):
            S.bolts.append((t, .5))
        if name == "hit:final":
            S.drops.append((max(0, t - 18), t, .8))
    S.say = [(t, k, None, None) for t, k in says]
    scene_audio(S, voices, out / "scene.wav", out / "duck.npy")
    preview_mix(out / "scene.wav", out / "preview.wav")
    lines = {b["id"]: b.get("text", "") for b in scene["beats"]}
    subs = job.get("subtitles", True)
    shown = [(t, round(long[k] * FPS) + 8, (subs.get(k) or lines.get(k, "")) if isinstance(subs, dict) else lines.get(k, "")) for t, k in says if subs and k != "caption"]
    told = max(100, round((long.get("caption") or 0) * FPS) + 30)

    def frames():
        for i, f in enumerate(_pictures(parts, W, Ht)):
            if S.air or S.bolts:
                f = weather.draw(S, f, i, None)
            if S.rain:
                got = rain(f, i, S.rain)
                f = f if got is None else got
            for t, long_, words in shown:
                _subtitle(f, job, words, i, t, long_)
            if (scene.get("caption") or "").strip():
                _caption(f, scene["caption"].strip(), i, min(told, n))
            yield cv2.convertScaleAbs(f, alpha=(i + 1) / FADED) if i < FADED else f
            print("FRAME", flush=True)

    _encode(job["ffmpeg"], out / "part0.mp4", frames(), W, Ht)
    (out / "info.json").write_text(json.dumps({"frames": n}), encoding="utf-8")
    (out / "cues.json").write_text(json.dumps(cue_sheet(S)), encoding="utf-8")


def close(job: dict) -> None:
    """Khép tập: ở lại với khung cuối của cảnh cuối một nhịp, tiến gần lại rồi tối dần."""
    from app.services.film.engine import closing
    from app.services.film.engine.draw import Ht, W
    from app.services.film.engine.mixer import cue_sheet, preview_mix, scene_audio
    from app.services.film.engine.worker import _encode

    out, words, n = Path(job["out_dir"]), job["closing"]["text"].strip(), round(job["closing"]["seconds"] * FPS)
    film = cv2.VideoCapture(job["closing"]["after"])
    film.set(cv2.CAP_PROP_POS_FRAMES, film.get(cv2.CAP_PROP_FRAME_COUNT) - 1)
    ok, last = film.read()
    film.release()
    if not ok:
        raise RuntimeError("Không đọc được khung cuối của cảnh cuối")
    print("TOTAL", n, flush=True)
    S = _stage(job, n)
    if words:
        S.sfx.append((closing.HOLD + 14, "drum", .45, 0))
        if S.genre.name in closing.OLD:
            S.sfx.append((closing.HOLD + 20, "zither", .7, 0))
    scene_audio(S, {}, out / "scene.wav", out / "duck.npy")
    preview_mix(out / "scene.wav", out / "preview.wav")
    S.closing = (0, words)

    def frames():
        for i in range(n):
            yield closing.draw(S, look(last, W, Ht, 1 + .06 * i / n, 0, 0), i)
            print("FRAME", flush=True)

    _encode(job["ffmpeg"], out / "part0.mp4", frames(), W, Ht)
    (out / "info.json").write_text(json.dumps({"frames": n}), encoding="utf-8")
    (out / "cues.json").write_text(json.dumps(cue_sheet(S)), encoding="utf-8")
