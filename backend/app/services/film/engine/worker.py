"""Tiến trình vẽ riêng (không làm đứng máy chủ). Nhận một file JSON mô tả việc cần làm.

python -c "from app.services.film.engine.worker import main; main()" <việc.json> [phần]
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np


def _load_scene(job, stills=False):
    from .backgrounds import cached, load_background
    from .director import Director, card
    from .mixer import SR, read_mono

    if job.get("card"):
        return card(job["card"]["title"], job["card"].get("subtitle", "")), {}, {}
    scene, files = job["scene"], Path(job["files_dir"])
    image = files / scene["background_image"] if scene.get("background_image") else None
    art = load_background(scene.get("background") or "sunset", Path(job["cache_dir"]), image if image and image.is_file() else None, scene.get("background_frame"))
    for b in scene.get("beats") or []:  # nền của các hình minh hoạ: vẽ sẵn vào đĩa một lần cho các tiến trình cùng dùng
        for p in b.get("pics") or []:
            if p.get("place") and not p.get("image") and not cached(p["place"], Path(job["cache_dir"])):
                load_background(p["place"], Path(job["cache_dir"]))
    voices, files_by_beat = {}, {}
    for b in scene.get("beats") or []:
        if b.get("type") not in ("say", "narrate"):
            continue
        path = (job.get("voices") or {}).get(b["id"])
        if stills or not path:
            voices[b["id"]] = (2.4, None)
            continue
        x = read_mono(path)
        files_by_beat[b["id"]] = path
        hop = SR // 30
        rms = np.sqrt([(x[i:i + hop] ** 2).mean() for i in range(0, max(1, len(x)), hop)])
        voices[b["id"]] = (len(x) / SR, None if b["type"] == "narrate" else np.clip(rms / (np.percentile(rms, 92) + 1e-6), 0, 1))
    d = Director(scene, job["characters"], job.get("weapons") or {}, voices, art, files, job.get("subtitles", True), job["cache_dir"], job.get("genre"))
    return d.build(), files_by_beat, d.marks


def render_stills(job):
    """Khung truyện tranh: mỗi bước một hình, kèm vị trí đầu người nói để đặt bong bóng."""
    from .draw import Ht, W
    from .motion import HEAD
    from .stage import V2, frame, last

    S, _, marks = _load_scene(job, stills=True)
    S.bar, S.fin, S.fout, S.phude = [(0, 0)], 0, 0, False
    out, info = Path(job["out_dir"]), {}
    S.txt = []
    for beat, q in marks.items():
        i = min(S.N - 1, S.real(q))
        q = S.CLK[i]
        img = cv2.resize(frame(S, i), (W * 2 // 3, Ht * 2 // 3), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 86])
        (out / f"{beat}.jpg").write_bytes(buf.tobytes())
        dx, dy = S.shake(i)
        v = V2(*S.CAM[i], dx, dy)
        info[beat] = {c.id: [round(k, 3) for k in (np.array(v.p(*c.at(q)[HEAD])) / (W, Ht)).tolist()] for c in S.nv if last(c.vis, q)}
        print("PANEL", beat, flush=True)
    (out / "panels.json").write_text(json.dumps(info), encoding="utf-8")


def render_part(job, k):
    from .draw import Ht, W
    from .stage import frame

    S, _, _ = _load_scene(job)
    n = job["parts"]
    a, b = S.N * k // n, S.N * (k + 1) // n
    out = Path(job["out_dir"]) / f"part{k}.mp4"
    cmd = [job["ffmpeg"], "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{Ht}", "-r", "30", "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-threads", "2", str(out)]
    pipe = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(a, b):
            pipe.stdin.write(frame(S, i).tobytes())
            print("FRAME", flush=True)
    finally:
        pipe.stdin.close()
        code = pipe.wait()
    if code:
        raise RuntimeError("ffmpeg không ghi được phần video")


def render_audio(job):
    from .mixer import cue_sheet, preview_mix, scene_audio

    S, voices, _ = _load_scene(job)
    out = Path(job["out_dir"])
    print("TOTAL", S.N, flush=True)
    scene_audio(S, voices, out / "scene.wav", out / "duck.npy")
    preview_mix(out / "scene.wav", out / "preview.wav")
    (out / "info.json").write_text(json.dumps({"frames": S.N}), encoding="utf-8")
    (out / "cues.json").write_text(json.dumps(cue_sheet(S)), encoding="utf-8")


def find_cues(job):
    """Mốc nhạc cho cảnh dựng từ bản cũ, tính lại từ kịch bản nên không phải dựng lại hình."""
    from .mixer import cue_sheet

    S, _, _ = _load_scene(job)
    Path(job["out"]).write_text(json.dumps(cue_sheet(S)), encoding="utf-8")


def render_character(job):
    """Hình xem thử nhân vật (đứng, đánh, chạy)."""
    from .backgrounds import load_background
    from .director import actor_look, form_of
    from .stage import NV, Canh, cape, frame

    art = load_background("sunset", Path(job["cache_dir"]))
    S = Canh("thu", "sunset", art)
    look = actor_look(job["character"], Path(job["files_dir"]), False)
    w = job["character"].get("weapon")
    w = None if w in (None, "none", "") else w
    for x, seg in ((-330, ("111_19", 120, 150, .3, "pp")), (0, ("02_09", 58, 68, .05, "pp")), (330, ("49_04", 12, 20, .05, "pp"))):
        a = NV(str(x), x, 1, look, w)
        a.play(-60, *seg)
        a.hot = [(-99, 99)] if x == 0 else []
        a.awake = [(0, form_of(look, job.get("form")) if x > 0 and look["forms"] else None)]  # người bên phải: hình thái đang xem
        if look.get("faces"):
            a.eye = [(0, "angry" if x == 0 else "normal")]
        S.add(a)
    S.cams, S.end, S.bar, S.fin = [(0, "cat", (0, 160, 1.35))], 6, [(0, 0)], 0
    S.end = 40 if look.get("cape") else 6  # áo choàng cần vài nhịp để rũ xuống tự nhiên
    S.xong()
    for a in S.nv:
        a.cape = cape(a, S.CLK) if look.get("cape") else None
    img = cv2.resize(frame(S, S.N - 2 if look.get("cape") else 2), (1280, 720), interpolation=cv2.INTER_AREA)[60:660]
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    Path(job["out"]).write_bytes(buf.tobytes())


def render_skill(job):
    """Đoạn phim ngắn không tiếng: nhân vật tung một chiêu vào người tập."""
    from PIL import Image

    from .stage import frame

    dummy = {"id": "nguoi_tap", "look": {"mode": "design", "color": "#5a1430"}}
    scene = {"id": "thu", "background": "night", "beats": [
        {"id": "b1", "type": "special", "who": job["character"]["id"], "target": dummy["id"], "result": "hit", "form": job["form"]}]}
    S, _, _ = _load_scene({**job, "scene": scene, "characters": [job["character"], dummy],
                           "weapons": {job["character"]["id"]: job["character"].get("weapon") or "none"}, "subtitles": False})
    S.bar, S.fin, S.fout = [(0, 0)], 0, 0
    shot = lambda i: Image.fromarray(cv2.resize(frame(S, i), (640, 360), interpolation=cv2.INTER_AREA)[..., ::-1])
    with ThreadPoolExecutor(4) as pool:
        shots = list(pool.map(shot, range(34, S.N - 14, 4)))
    shots[0].save(job["out"], save_all=True, append_images=shots[1:], duration=133, loop=0, quality=70, method=0)


def join_audio(job):
    from .mixer import episode_audio

    episode_audio(job["scenes"], Path(job["out"]))


def main():
    cv2.setNumThreads(2)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    kind = job["kind"]
    if kind == "part":
        render_part(job, int(sys.argv[2]))
    else:
        {"stills": render_stills, "audio": render_audio, "character": render_character, "skill": render_skill, "cues": find_cues, "join": join_audio}[kind](job)


if __name__ == "__main__":
    main()
