"""Tiến trình vẽ riêng (không làm đứng máy chủ). Nhận một file JSON mô tả việc cần làm.

python -c "from app.services.film.engine.worker import main; main()" <việc.json> [phần]
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
from pathlib import Path

import cv2
import numpy as np


def _load_scene(job, stills=False):
    from . import story
    from .backgrounds import cached, load_background, place_key
    from .director import Director, card
    from .mixer import SR, read_mono

    if job.get("card"):
        return card(job["card"]["title"], job["card"].get("subtitle", "")), {}, {}
    if job.get("outro"):
        from .outro import build as invite

        path = (job.get("voices") or {}).get("loi")
        return invite(job["outro"]["title"], job["outro"]["text"], len(read_mono(path)) / SR if path else 0), {"loi": path} if path else {}, {}
    if job.get("bridge"):
        from .bridge import build

        def side(s):
            image = Path(job["files_dir"]) / s["image"] if s["image"] else None
            return {**s, "art": load_background(s["key"], Path(job["cache_dir"]), image if image and image.is_file() else None, s["frame"], s.get("hour"), s.get("view") or 0)}

        return build(side(job["bridge"]["from"]), side(job["bridge"]["to"]), job.get("genre")), {}, {}
    scene, files = job["scene"], Path(job["files_dir"])
    image = files / scene["background_image"] if scene.get("background_image") else None
    art = load_background(place_key(scene.get("background") or "sunset", scene.get("hour")), Path(job["cache_dir"]), image if image and image.is_file() else None, scene.get("background_frame"), scene.get("hour"), (job.get("weapons") or {}).get("$", 0))
    painted = {k: files / v for k, v in ((scene.get("spot") or {}).get("pics") or {}).items()}
    story.PAINTED.update({k: v for k, v in painted.items() if v.is_file()})
    for b in scene.get("beats") or []:  # nền của các hình minh hoạ: vẽ sẵn vào đĩa một lần cho các tiến trình cùng dùng
        for p in b.get("pics") or []:
            if p.get("place") and not p.get("image") and p["place"] not in story.PAINTED and not cached(p["place"], Path(job["cache_dir"])):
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
    told = (job.get("voices") or {}).get("caption")  # giọng người kể đọc dòng chữ hiện trên hình
    if told and (scene.get("caption") or "").strip():
        voices["caption"] = (len(read_mono(told)) / SR, None)
        files_by_beat["caption"] = told
    d = Director(scene, job["characters"], job.get("weapons") or {}, voices, art, files, job.get("subtitles", True), job["cache_dir"], job.get("genre"), job.get("sub_size", 100), job.get("sub_pos", 0))
    d.closing = job.get("closing")
    S = d.build()
    if "deep" in art:
        art["deep"].follow(S)
    return S, files_by_beat, d.marks


def _clear_enough(pic) -> float:
    """Hình có nhìn ra được không: từ 1 trở lên là rõ. Đo độ tương phản; hình càng gần trắng hay đen thì càng phải tương phản hơn."""
    g = cv2.cvtColor(cv2.resize(pic, (72, 96), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
    mean, spread = float(g.mean()), float(g.std())
    return spread / (34 if mean > 165 else 7)


def render_stills(job):
    """Khung truyện tranh: mỗi bước một hình, kèm vị trí đầu người nói để đặt bong bóng."""
    from .draw import Ht, W
    from .motion import HEAD
    from . import angles
    from .stage import frame, last, view

    S, _, marks = _load_scene(job, stills=True)
    S.bar, S.fin, S.fout, S.phude = [(0, 0)], 0, 0, False
    out, info = Path(job["out_dir"]), dict(job.get("keep") or {})  # keep: khung dùng lại hình cũ
    S.txt, S.flash = [], []  # chớp sáng chỉ thoáng qua trong phim, vào truyện tranh thì thành khung trắng xoá
    ids, late = [b["id"] for b in job["scene"]["beats"] if b.get("id")], 0
    for k, beat in enumerate(ids):  # động tác diễn chung với câu nói bên cạnh thì không có mốc riêng: lấy hình của câu đó, đừng để khung đen
        if beat not in marks:
            marks[beat] = next((marks[x] for x in ids[k + 1:] if x in marks), late)
        late = marks[beat]
    for shot in S.story:
        if shot.get("act"):
            shot["act"][0].flash = []
    for beat, q in marks.items():
        if beat in info:
            continue
        shot = next((s for s in S.story if s["t0"] <= q < s["t1"]), None)
        if shot and min(q - shot["t0"], shot["t1"] - q) < 16:  # đúng lúc hai hình lời kể đang hoà vào nhau thì chụp lùi vào giữa hình
            q = shot["t0"] + .6 * (shot["t1"] - shot["t0"])
        best = None
        for step in (0, 10, -10, 20, -20, 32):  # tự nhìn lại hình vừa chụp: trắng xoá, đen kịt hay nhoè thì chụp lúc khác
            k = max(0, min(S.N - 1, S.real(q + step)))
            pic = frame(S, k)
            clear = _clear_enough(pic)
            if best is None or clear > best[0]:
                best = (clear, k, pic)
            if clear >= 1:
                break
        i, img = best[1], cv2.resize(best[2], (W * 2 // 3, Ht * 2 // 3), interpolation=cv2.INTER_AREA)
        q = S.CLK[i]
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 86])
        (out / f"{beat}.jpg").write_bytes(buf.tobytes())
        v = view(S, i)
        info[beat] = {c.id: [round(k, 3) for k in (np.array(v.p(*c.at(q)[HEAD])) / (W, Ht)).tolist()] for c in S.nv if last(c.vis, q)}
        if cut := angles.active(S, q):
            info[beat] = angles.heads(S, q, cut)
        print("PANEL", beat, flush=True)
    (out / "panels.json").write_text(json.dumps(info), encoding="utf-8")
    (out / "du.txt").touch()  # đã vẽ theo cách mới: không thiếu khung nào nữa


def render_fx(job):
    """Vẽ trước lớp hiệu ứng 3D của các chiêu trong cảnh, một lần cho mọi tiến trình vẽ dùng chung."""
    from . import fx3d

    S, _, _ = _load_scene(job)
    print("TOTAL3D", sum(S.real(k["c2"]) + fx3d.AFTER - S.real(k["c0"]) for k in S.spells), flush=True)
    fx3d.render(S, job["ffmpeg"], Path(job["out_dir"]))


def render_part(job, k):
    from . import fx3d
    from .draw import Ht, W
    from .stage import frame

    S, _, _ = _load_scene(job)
    fx3d.attach(S, job["ffmpeg"], Path(job["out_dir"]))
    n = job["parts"]
    first = S.closing[0] if S.closing else 0  # đoạn khép tập chỉ vẽ phần sau cảnh cuối
    a, b = (first + (S.N - first) * j // n for j in (k, k + 1))
    out = Path(job["out_dir"]) / f"part{k}.mp4"

    def frames():
        for i in range(a, b):
            yield frame(S, i)
            print("FRAME", flush=True)

    _encode(job["ffmpeg"], out, frames(), W, Ht)


def _encode(ffmpeg, out, frames, w, h):
    """Mọi đoạn nén cùng một kiểu thì mới nối được mà không phải nén lại."""
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", "30", "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-threads", "2", str(out)]
    pipe = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in frames:
            pipe.stdin.write(f.tobytes())
    finally:
        pipe.stdin.close()
        code = pipe.wait()
    if code:
        raise RuntimeError("ffmpeg không ghi được phần video")


FADED = 8  # mỗi cảnh dựng ra đều sáng dần từ đen trong 8 khung đầu


def _entry(how, last, frames):
    """Các khung của một cảnh, phần đầu sửa lại cho nối êm với khung cuối của cảnh trước."""
    first = []
    for f in frames:
        first.append(f)
        if len(first) > FADED:
            break
    clear = first[-1]
    for i, f in enumerate(chain([clear] * len(first), frames)):
        if how == "black":
            f = cv2.convertScaleAbs(last, alpha=1 - (i + 1) / 12) if i < 12 else cv2.convertScaleAbs(f, alpha=min(1, (i - 11) / 14))
        elif how == "dissolve" and i < 12:
            g = (i + 1) / 13
            f = cv2.addWeighted(last, 1 - g, f, g, 0)
        yield f


def _frames(*paths):
    for path in paths:
        cap = cv2.VideoCapture(str(path))
        while (got := cap.read())[0]:
            yield got[1]
        cap.release()


def _ending(frames, n):
    fade = min(30, n // 3)
    for i, f in enumerate(frames):
        yield f if n - i > fade else cv2.convertScaleAbs(f, alpha=max(0, n - i - 1) / fade)


def splice(job):
    """Sửa đoạn đầu mỗi cảnh cho chuyển cảnh êm và làm tối dần cuối tập; phần còn lại của video giữ nguyên, không nén lại."""
    d, lines, last = Path(job["out_dir"]), [], None
    for k, item in enumerate(job["clips"]):
        src, n, how, new = Path(item["mp4"]), item["frames"], item["how"], d / f"dau{k}.mp4"
        cap = cv2.VideoCapture(str(src))
        size = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.set(cv2.CAP_PROP_POS_FRAMES, n - 1)
        end = cap.read()[1]
        cap.release()
        enter = lambda frames: frames if how == "none" else _entry(how, last, frames)
        if k == len(job["clips"]) - 1 and not item.get("closing"):  # cảnh cuối tối dần rồi hết nên phải vẽ lại cả cảnh
            _encode(job["ffmpeg"], new, _ending(enter(_frames(src)), n), *size)
            lines.append((new, n))
        elif how == "none":
            lines.append((src, n))
        else:  # cắt ở khung hình khoá đầu tiên sau 1 giây: đoạn đầu vẽ lại, đoạn sau chép nguyên
            subprocess.run([job["ffmpeg"], "-y", "-loglevel", "error", "-i", str(src), "-map", "0:v", "-c", "copy", "-f", "segment", "-segment_times", "1",
                            "-reset_timestamps", "1", str(d / f"c{k}_%d.mp4")], check=True)
            head, tail, count = d / f"c{k}_0.mp4", d / f"c{k}_1.mp4", [0]

            def counted(frames):
                for f in frames:
                    count[0] += 1
                    yield f

            _encode(job["ffmpeg"], new, counted(enter(_frames(head))), *size)
            lines.append((new, count[0]))
            if n > count[0]:
                lines.append((tail, n - count[0]))
        if end is None:
            raise RuntimeError(f"Không đọc được khung cuối của {src.name}")
        last = end
    from app.services.film.joins import concat_line
    (d / "list.txt").write_text("".join(concat_line(p, n) for p, n in lines), encoding="utf-8")


def render_audio(job):
    from .mixer import cue_sheet, preview_mix, scene_audio

    S, voices, _ = _load_scene(job)
    out = Path(job["out_dir"])
    n = S.N - (S.closing[0] if S.closing else 0)
    print("TOTAL", n, flush=True)
    scene_audio(S, voices, out / "scene.wav", out / "duck.npy")
    preview_mix(out / "scene.wav", out / "preview.wav")
    (out / "info.json").write_text(json.dumps({"frames": n}), encoding="utf-8")
    (out / "cues.json").write_text(json.dumps(cue_sheet(S)), encoding="utf-8")


def prepare_place(job):
    """Dựng sẵn chiều sâu cho một bức tranh bối cảnh, để lúc dựng cảnh khỏi phải đợi."""
    from . import deep

    deep.prepare(Path(job["image"]), Path(job["cache_dir"]))


def find_cues(job):
    """Mốc nhạc cho cảnh dựng từ bản cũ, tính lại từ kịch bản nên không phải dựng lại hình."""
    from .mixer import cue_sheet

    S, _, _ = _load_scene(job)
    Path(job["out"]).write_text(json.dumps(cue_sheet(S)), encoding="utf-8")


def render_character(job):
    """Hình xem thử nhân vật (đứng, đánh, chạy)."""
    from .backgrounds import load_background
    from .director import actor_look, form_of
    from . import arms, gear, pets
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
        a.drawn = [[-99, 1e9, True]] if x == 0 and w in arms.STOW else []
        a.awake = [(0, form_of(look, job.get("form")) if x > 0 and look["forms"] else None)]  # người bên phải: hình thái đang xem
        if look.get("faces"):
            a.eye = [(0, "angry" if x == 0 else "normal")]
        S.add(a)
    S.cams, S.end, S.bar, S.fin = [(0, "cat", (0, 160, 1.35))], 6, [(0, 0)], 0
    flies = bool(look.get("cape")) or any(g["kind"] in gear.FLY for g in look["gear"])
    S.end = 40 if flies else 6  # áo choàng, dải lụa cần vài nhịp để rũ xuống tự nhiên
    S.xong()
    for a in S.nv:
        a.cape = cape(a, S.CLK) if look.get("cape") else None
        gear.setup(a, S.CLK)
        if a is S.nv[0]:  # một con là đủ, đi sau người bên trái
            pets.setup(a, S.CLK)
    img = cv2.resize(frame(S, S.N - 2 if flies else 2), (1280, 720), interpolation=cv2.INTER_AREA)[60:660]
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    Path(job["out"]).write_bytes(buf.tobytes())


def render_skill(job):
    """Đoạn phim ngắn không tiếng: nhân vật tung một chiêu vào một người khác trong phim."""
    from PIL import Image

    from . import fx3d
    from .stage import frame

    dummy = {**(job.get("partner") or job["character"]), "id": "nguoi_tap"}
    me = job["character"]["id"]
    trick = next((s for s in (job["character"]["look"].get("pet") or {}).get("skills") or [] if s["id"] == job["form"]), None)
    beat = {"id": "b1", "type": "special", "who": me, "target": dummy["id"], "result": "hit", "form": job["form"]}
    if trick:  # chiêu của thú cưng: chữa thương thì chủ phải đang bị thương
        beat.update(type="pet", result={"attack": "hit", "guard": "block"}.get(trick["does"]), target=None if trick["does"] == "heal" else dummy["id"])
    beats = [{"id": "b0", "type": "hurt", "who": me}, beat] if trick and trick["does"] == "heal" else [beat]
    scene = {"id": "thu", "background": "night", "beats": beats}
    S, _, _ = _load_scene({**job, "scene": scene, "characters": [job["character"], dummy],
                           "weapons": {job["character"]["id"]: job["character"].get("weapon") or "none"}, "subtitles": False})
    S.bar, S.fin, S.fout = [(0, 0)], 0, 0
    shot = lambda i: Image.fromarray(cv2.resize(frame(S, i), (640, 360), interpolation=cv2.INTER_AREA)[..., ::-1])
    picks, folder = range(34, S.N - 14, 4), Path(job["out"]).parent
    fx3d.render(S, job["ffmpeg"], folder, set(picks))
    if fx3d.attach(S, job["ffmpeg"], folder):  # lớp 3D đọc lần lượt từng khung nên không vẽ song song được
        shots = [shot(i) for i in picks]
    else:
        with ThreadPoolExecutor(4) as pool:
            shots = list(pool.map(shot, picks))
    shots[0].save(job["out"], save_all=True, append_images=shots[1:], duration=133, loop=0, quality=70, method=0)


def join_audio(job):
    from .mixer import episode_audio

    episode_audio(job["scenes"], Path(job["out"]))


def painted(job):
    """Cảnh dựng từ các khung hình máy vẽ đã vẽ sẵn."""
    from app.services.film.frames import play

    play.close(job) if job.get("closing") else play.render(job)


def main():
    cv2.setNumThreads(2)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    kind = job["kind"]
    if kind == "part":
        render_part(job, int(sys.argv[2]))
    else:
        {"stills": render_stills, "audio": render_audio, "fx": render_fx, "character": render_character, "skill": render_skill, "cues": find_cues, "place": prepare_place, "join": join_audio, "splice": splice, "painted": painted}[kind](job)


if __name__ == "__main__":
    main()
