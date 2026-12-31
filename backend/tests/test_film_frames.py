"""Phim vẽ từng khung: lập khung, vẽ, dựng thành video. Máy vẽ và giọng đọc đều là bản giả.

python -m tests.test_film_frames
"""
import json
import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
import soundfile as sf

from app.schemas.film import FilmBeat, FilmCharacter, FilmEpisode, FilmLook, FilmProject, FilmScene
from app.services.film import store
from app.services.film.engine import worker
from app.services.film.engine.situation import SITUATIONS
from app.services.film.frames import act, moves, paint, plan, play, rig
from app.services.film.voices import FFMPEG

TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
HOME = Path(TMP.name)
store.project_dir = lambda _pid: HOME
store.url = lambda path: f"/xem/{path.name}"


def beat(n, kind, **k):
    return FilmBeat(id=f"b{n}", type=kind, **k)


def film(painted=True, frames=()):
    files = store.files_dir("phim_00000000")
    files.mkdir(parents=True, exist_ok=True)
    people = []
    for k, name in enumerate(("An", "Bình", "Cường")):
        image = np.zeros((300, 160, 4), np.uint8)
        image[40:260, 50:110] = (40 * k + 60, 90, 200, 255)
        (files / f"nguoi_{k}.png").write_bytes(cv2.imencode(".png", image)[1].tobytes())
        people.append(FilmCharacter(id=f"nv{k}", name=name, weapon="sword" if k != 1 else "none", look=FilmLook(mode="body", body_image=f"nguoi_{k}.png")))
    a, b, c = (p.id for p in people)
    scene = FilmScene(id="c1", background="bamboo", hour="day", row=[a, b], caption="Rừng trúc", beats=[
        beat(1, "say", who=a, target=b, text="Đi thôi."), beat(2, "say", who=b, target=a, text="Đợi đã!", emotion="scared"), beat(3, "enter", who=c, side="right"),
        beat(4, "wait", seconds=.5), beat(5, "fight", who=a, target=c, result="hit", frames=list(frames)), beat(6, "special", who=a, target=c, result="block")])
    episode = FilmEpisode(id="tap_1", painted=painted, scenes=[scene])
    return FilmProject(id="phim_00000000", name="Thử", aspect="portrait" if os.environ.get("FILM_TALL") == "1" else "landscape", characters=people, episodes=[episode])


def shots_of(p):
    e = p.episodes[0]
    return plan.scene(p, e, e.scenes[0], store.start_weapons(p, e.id)["c1"])


class Fake:
    """Máy vẽ giả: trả về một hình trơn đúng cỡ."""
    asked: list = []
    fail = ""

    def run(self, todo, done, bad):
        for name, req in todo.items():
            Fake.asked.append((name, req))
            if name == Fake.fail:
                bad(name, "hỏng")
                continue
            image = np.full((req["height"], req["width"], 3), 80 + len(Fake.asked) * 9 % 150, np.uint8)
            done(name, cv2.imencode(".png", image)[1].tobytes(), "kaggle")


def test_plan():
    p = film()
    shots = shots_of(p)
    by = {}
    for s in shots:
        by.setdefault(s["beat"], []).append(s)
    assert by[""][0]["who"] == [] and "no people" in by[""][0]["prompt"].lower()
    assert by["b1"][0]["who"] == ["nv0", "nv1"] and "Facing right" in by["b1"][0]["prompt"]
    assert "Facing left" in by["b2"][0]["prompt"], "người bên phải nói một mình vẫn quay về bên trái"
    assert by["b4"][0].get("hold") and sum("act" in s for s in by["b5"]) == 1
    assert any(x[0] == "hit:slash" for s in by["b5"] for x in s["sfx"]) and by["b6"][-1]["sfx"][0][0].startswith("skill:")
    assert all(len(s.get("refs", [])) <= plan.MOST_REFS for s in shots)

    # đang nằm thì không diễn được, vẽ khung như người viết tả
    written = shots_of(kneeling(frames=["An: lunging forward, sword extended | Cường: body folded, thrown backward | va chạm: dust bursts | máy: toàn cảnh", "Cường: down on one knee, left hand on the ground | máy: cận mặt"]))
    mine = [s for s in written if s["beat"] == "b5"]
    assert [s["who"] for s in mine] == [["nv0", "nv2"], ["nv2"]] and "lunging forward" in mine[0]["prompt"] and "Dust bursts" in mine[0]["prompt"]
    assert "Wide shot" in mine[0]["prompt"] and "Close-up" in mine[1]["prompt"]
    assert mine[0]["sfx"][0][0] == "hit:slash" and mine[1]["sfx"][0][0] == "fall"


def kneeling(frames):
    p = film(frames=frames)
    p.episodes[0].scenes[0].beats.insert(4, beat(9, "fall", who="nv0"))
    return p


def test_acts():
    """Đánh nhau và chiêu thức: dáng vẽ một lần dùng chung, người thứ ba vẫn có khung riêng, tập nào cũng chỉ một đòn quyết định."""
    p = film(frames=["An: lunging | Cường: thrown", "Bình: shocked, hands on the mouth | máy: nửa người"])
    shots = shots_of(p)
    props = [s for s in shots if s.get("prop")]
    assert [s["who"] for s in props] == [[]], "chỉ cần thêm một tấm nền không người; người lấy từ hình nhân vật"
    b5 = [s for s in shots if s["beat"] == "b5" and not s.get("prop")]
    assert "act" in b5[0] and [s["who"] for s in b5[1:]] == [["nv1"]], "khung có người đứng ngoài vẫn được vẽ"
    fight, skill = (s["act"] for s in shots if "act" in s)
    assert fight["left"] and not fight["final"] and skill["result"] == "block" and not skill["final"], "bị đỡ thì không phải đòn quyết định"
    beats = p.episodes[0].scenes[0].beats
    beats[-1].result = "hit"
    beats.append(beat(7, "special", who="nv0", target="nv2", result="hit"))
    ends = [s["act"]["final"] for s in shots_of(p) if "act" in s and s["act"]["kind"] == "special"]
    assert ends == [False, True]
    for mood in SITUATIONS:
        for count in (3, 4, 5, 10):
            for result in ("hit", "block", "miss"):
                for seed in range(8):
                    plan_ = moves.fight(seed, count, result, mood)
                    rounds = plan_["rounds"]
                    assert len(rounds) == count and rounds[-1]["by"] == 0 and plan_["end"] > rounds[-1]["at"] + moves.CONTACT
                    assert sum(r["end"] == "hit" for r in rounds[:-1]) == (mood == "comeback"), "chỉ lội ngược dòng thì người thắng mới bị đánh ngã giữa trận"
                    assert mood != "fury" or all(r["by"] == 0 for r in rounds)


def test_draw_acts():
    """Vẽ thử mọi kiểu chiêu ở cả hai khổ hình, và người có khớp phải chuyển dáng liền mạch."""
    film()
    files, land = store.files_dir("phim_00000000"), HOME / "dat.png"
    who = lambda k, tool: {"look": {"mode": "body", "body_image": f"nguoi_{k}.png", "cape": "#5c2470" if k else None}, "weapon": tool, "arts": {}, "files": str(files)}
    land.write_bytes(cv2.imencode(".png", np.full((500, 500, 3), 120, np.uint8))[1].tobytes())
    base = {"kind": "special", "element": "fire", "result": "hit", "final": False, "down": "", "mood": "even", "kneels": False, "rounds": 5, "armed": [True, False], "seed": 5, "left": False, "inside": False, "colour": "#ff5522", "foe_colour": "#223344", "place": str(land), "me": who(0, "sword"), "foe": who(1, "none")}
    from app.services.film.engine.elements import MOVES
    assert set(MOVES) == set(moves.TRAVEL)
    tall = os.environ.get("FILM_TALL") == "1"
    w, h = (90, 160) if tall else (160, 90)
    jobs = [base | {"move": m, "result": r} for m, r in zip(MOVES, ("hit", "block", "miss") * 5)] + [base | {"move": "slash", "final": True}] + [base | {"kind": "fight", "move": "", "result": r} for r in ("hit", "block", "miss")]
    for job in jobs:
        stage, end = act.Stage(job, not tall), act.seconds(job) * moves.BEAT
        still = act.frame(stage, end - .1, w, h)
        seen = [act.frame(stage, t, w, h) for t in (0, end * .3, end * .5)]
        assert all(f.shape == (h, w, 3) for f in seen) and max(np.abs(f.astype(int) - still).max() for f in seen) > 25, (job["kind"], job["move"], job["result"])
    person = rig.of(base["foe"], 500)
    alpha = lambda names: person.figure(names)[..., 3]
    whole = np.abs(alpha(("strike",)) - alpha(("windup",))).sum()
    chain = ["windup"] * 5
    before = alpha(chain)
    for _ in range(5):
        chain = ["strike", *chain[:4]]
        now = alpha(chain)
        assert np.abs(now - before).sum() < whole * .75, "một nhịp không được nhảy hết cả dáng"
        before = now


def test_gesture_matches_the_line():
    from app.services.film.frames import words as w
    for line, part in (("Ta chỉ muốn tìm sư huynh. Xin các hạ nhường đường.", w.SALUTE), ("Đứng lại! Không ai được bước qua.", "open palm raised to stop"), ("Muốn gặp hắn thì hãy thắng được ta trước đã.", "pointing straight at the opponent"),
                       ("Đa tạ tiền bối đã cứu mạng.", w.SALUTE), ("Suỵt, có người tới.", "finger"), ("Ta không thể bỏ mặc họ.", "refusal")):
        assert part in w.speaking(line, "normal"), line
    assert "refusal" not in w.speaking("Không thể nào...", "surprised") and w.speaking("Đêm nay trăng sáng quá.", "sad") == w.SAY["sad"]
    assert "shouting" in w.speaking("Đứng lại!", "angry")
    p = film()
    beat = next(b for b in p.episodes[0].scenes[0].beats if b.type == "say")
    beat.text, beat.emotion = "Xin các hạ nhường đường.", "angry"
    shots = [s for s in shots_of(p) if s["beat"] == beat.id]
    assert w.SALUTE in shots[0]["prompt"] and not any("Close-up" in s["prompt"] for s in shots_of(p)[:3])


def test_paint_and_redraw():
    p = film()
    shots = shots_of(p)
    seen = []
    Fake.asked.clear()
    left = paint.missing(p.id, shots)
    assert not paint.draw(p.id, shots, Fake, lambda *x: seen.append(x))
    assert Fake.asked[0][0].startswith("noi_") and not Fake.asked[0][1]["refs"], "nơi chưa có tranh thì vẽ tranh nơi đó trước"
    assert len(Fake.asked) == len(left) + 1 and seen[-1][0] == seen[-1][1] == len(left) + 1
    assert not paint.missing(p.id, shots) and store.painted_part(p.id, shots) == 1
    Fake.asked.clear()
    paint.draw(p.id, shots, Fake, lambda *_: None)
    assert not Fake.asked, "đủ hình rồi thì không gọi máy vẽ"

    p.episodes[0].redraw["b2-0"] = 1
    again = paint.missing(p.id, shots_of(p))
    assert len(again) == 1 and again[0]["beat"] == "b2", "vẽ lại một khung không đụng khung khác"
    Fake.fail = again[0]["key"]
    assert paint.draw(p.id, shots_of(p), Fake, lambda *_: None) == ["hỏng"]
    Fake.fail = ""


def test_old_episodes_untouched():
    p = film(painted=False)
    e, w = p.episodes[0], store.start_weapons(p, "tap_1")["c1"]
    before = store.video_hash(p, e, e.scenes[0], w)
    e.redraw["b1-0"] = 2
    assert store.video_hash(p, e, e.scenes[0], w) == before
    state = store.scene_states(p, p.episodes[0])[0]
    assert state["frames"] is None
    e.painted = True
    assert store.video_hash(p, e, e.scenes[0], w) != before


def test_timeline():
    shot = lambda beat, move="in", seconds=0., **k: {"beat": beat, "move": move, "seconds": seconds, "sfx": [], **k}
    parts, _, says = play.timeline([shot("", seconds=2., picture="a"), shot("b1", picture="b"), shot("b2", hold=True, seconds=1.), shot("b3", picture="c", move="hit", seconds=1.)], {"b1": 3.})
    assert says == [(63, "b1")] and [(x["picture"], x["a"]) for x in parts] == [("a", 0), ("b", 60), ("c", parts[1]["b"])]
    assert abs(parts[1]["b"] - 60 - 4.55 * 30) <= 1, "hình giữ thêm lúc im lặng"
    assert parts[-1]["b"] - parts[-1]["a"] == 30
    parts, _, _ = play.timeline([shot("b1", hold=True), shot("b2", picture="x", seconds=1.)], {"b1": 2.})
    assert parts[0]["a"] == 0, "chưa có hình nào thì mượn hình sắp tới"
    for move in ("in", "out", "left", "right", "up", "rush", "hit", "shake", "still"):
        for k in range(40):
            z, dx, dy, light = play.camera(move, k, 40)
            assert z >= 1 and 0 <= light < 1 and np.isfinite([dx, dy]).all()


def test_video():
    p = film()
    shots = shots_of(p)
    paint.draw(p.id, shots, Fake, lambda *_: None)
    e = p.episodes[0]
    voices = {}
    for key, *_ in store.lines(p, e.scenes[0]):
        voices[key] = str(HOME / f"{key}.wav")
        sf.write(voices[key], .3 * np.sin(np.arange(13000) / 30), 44100)
    out = HOME / "ra"
    out.mkdir(exist_ok=True)
    scene = e.scenes[0].model_dump() | {"rain": True, "air": ["leaves"]}
    job = {"scene": scene, "shots": paint.staged(p.id, shots), "voices": voices, "out_dir": str(out), "ffmpeg": FFMPEG, "genre": "wuxia", "subtitles": True}
    worker.painted(job)
    n = json.loads((out / "info.json").read_text())["frames"]
    film_ = cv2.VideoCapture(str(out / "part0.mp4"))
    assert int(film_.get(cv2.CAP_PROP_FRAME_COUNT)) == n
    wave, rate = sf.read(str(out / "scene.wav"))
    assert abs(len(wave) / rate - n / 30) < .05 and np.abs(wave).max() > .05
    assert json.loads((out / "cues.json").read_text())["beats"]
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(out / "part0.mp4"), "-c", "copy", str(out / "scene.mp4")], check=True)
    end = HOME / "ket"
    end.mkdir(exist_ok=True)
    worker.painted({**job, "out_dir": str(end), "closing": {"seconds": 3.2, "text": "Còn tiếp", "after": str(out / "scene.mp4")}})
    assert json.loads((end / "info.json").read_text())["frames"] == 96


def test_whole_way():
    """Bấm vẽ, duyệt, dựng, ghép: đi đúng đường người dùng đi."""
    import asyncio

    from app.schemas.film import SceneMusic
    from app.services.film import manager as m

    p = film()
    e = p.episodes[0]
    e.scenes[0].beats = e.scenes[0].beats[:3]
    e.scenes.append(e.scenes[0].model_copy(deep=True, update={"id": "c2", "background": "forest", "caption": "", "beats": [beat(9, "say", who="nv0", text="Hết đường rồi.")]}))
    store.save(p)
    voice = HOME / "giong.wav"
    sf.write(voice, .3 * np.sin(np.arange(13000) / 30), 44100)
    m.read_line, m.Chain, m.export_file_to_custom_directory = lambda *_: voice, lambda *_a, **_k: Fake(), lambda *_: None
    film_manager = m.FilmManager()

    async def go(job):
        while job.active:
            await asyncio.sleep(.05)
        assert job.status == "done", job.error

    async def all_():
        await go(film_manager.start_frames(p.id, e.id, []))
        assert film_manager.start_frames(p.id, e.id, []) is None, "đủ hình thì thôi"
        assert film_manager.start_panels(p.id, e.id) is None, "tập vẽ bằng AI không vẽ truyện tranh kiểu cũ"
        await go(film_manager.start_frames(p.id, e.id, ["c1"], "b2-0"))
        now = store.load(p.id)
        assert now.episodes[0].redraw == {"b2-0": 1} and all(s["panels_ready"] and s["frames"] for s in store.scene_states(now, now.episodes[0]))

        def approve(x):
            for s in x.episodes[0].scenes:
                s.approved_hash = store.approval_hash(s)
        store.change(p.id, approve)
        await go(film_manager.start_render(p.id, e.id, []))
        await go(film_manager.start_join(p.id, e.id))

    asyncio.run(all_())
    done = store.load(p.id).episodes[0]
    assert done.output and (HOME / done.output.file).is_file() and done.output.seconds > 6
    assert film_manager.scene_with_music(p.id, e.id, "c1", SceneMusic(music="tense"))


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("OK", name)
