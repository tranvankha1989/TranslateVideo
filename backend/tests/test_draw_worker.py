"""Máy GPU dùng chung: hình vẽ, bài hát và đọc giọng nhường card cho nhau. Dùng máy vẽ và card giả, không cần GPU."""
import base64
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from unittest import TestCase, main, mock

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kaggle_music_worker"))
import draw_worker as dw  # noqa: E402
import music_worker as mw  # noqa: E402

PNG = b"\x89PNG-gia"
BODY = {"prompt": "a hero", "refs": [base64.b64encode(PNG).decode()], "width": 512, "height": 512}


class FakeProc:
    exitcode = 0

    def __init__(self):
        self.on = True

    def is_alive(self):
        return self.on

    def terminate(self):
        self.on = False

    def join(self, *_):
        pass


class FakePainter:
    live: set = set()
    peak = 0
    slow = 0.05

    def __init__(self, gpu):
        assert gpu not in self.live
        self.gpu, self.proc = gpu, type("P", (), {"poll": lambda s: None})()
        self.live.add(gpu)
        FakePainter.peak = max(FakePainter.peak, len(self.live))

    def wait(self):
        pass

    def draw(self, req):
        time.sleep(self.slow)
        if "lỗi" in req["prompt"]:
            raise RuntimeError("hỏng")
        return PNG

    def stop(self):
        self.live.discard(self.gpu)


@contextmanager
def machine():
    def spawn(self, index):
        gpu = self.gpus[index]
        assert index not in FakePainter.live, "nạp nhạc khi máy vẽ còn giữ card"
        gpu.update(proc=FakeProc(), state="loading", job_q=self.ctx.Queue(), cancel_ev=self.ctx.Event())
        threading.Timer(0.05, lambda: self._handle(("ready", index, {"name": "T4", "backend": "x", "load_seconds": 1}))).start()

    FakePainter.live, FakePainter.peak, FakePainter.slow = set(), 0, 0.05
    patches = [mock.patch.object(*p) for p in ((mw, "detect_gpu_count", lambda: 2), (mw, "ENABLE_VOICE_CLONE", False), (mw, "ENABLE_TTS", False),
                             (mw, "API_KEY", "khoa"), (mw.Gateway, "_spawn", spawn), (dw, "Painter", FakePainter),
                             (dw, "install_program", lambda: None), (dw, "_try_program", lambda: None), (dw, "download_models", lambda: None), (dw, "IDLE_SECONDS", 0.6))]
    for patch in patches:
        patch.start()
    try:
        app = mw.create_app()
        with TestClient(app, headers={"X-Worker-Key": "khoa"}) as client:
            gateway = app.state.gateway
            until(lambda: all(g["state"] == "ready" for g in gateway.gpus) and gateway.draw.state == "ready")
            yield client, gateway
    finally:
        for patch in patches:
            patch.stop()


def until(check, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return
        time.sleep(0.02)
    raise AssertionError("chờ quá lâu")


def finish(client, ids):
    until(lambda: all(client.get(f"/api/draw/jobs/{i}").json()["status"] in ("completed", "failed") for i in ids))


class SharedCards(TestCase):
    def test_draws_on_both_cards_then_gives_them_back(self):
        with machine() as (client, gateway):
            ids = [client.post("/api/draw/jobs", json=BODY).json()["id"] for _ in range(12)]
            finish(client, ids)
            assert FakePainter.peak == 2
            got = client.get(f"/api/draw/jobs/{ids[0]}/image")
            assert got.content == PNG and got.headers["content-type"] == "image/png"
            assert client.delete(f"/api/draw/jobs/{ids[0]}").status_code == 200
            assert client.get(f"/api/draw/jobs/{ids[0]}").status_code == 404
            until(lambda: all(g["state"] == "ready" for g in gateway.gpus))   # nghỉ vẽ thì nhạc có lại đủ hai card
            assert not FakePainter.live

    def test_a_song_gets_a_card_while_drawing_goes_on(self):
        with machine() as (client, gateway):
            FakePainter.slow = 0.15
            ids = [client.post("/api/draw/jobs", json=BODY).json()["id"] for _ in range(30)]
            until(lambda: len(FakePainter.live) == 2)
            song = client.post("/api/music/jobs", json={"style": "pop", "lyrics": "la la"}).json()
            until(lambda: gateway.jobs[song["id"]]["status"] == "running")
            assert gateway.draw.queue, "bài hát phải được chen vào trước khi vẽ xong hết"
            gateway._handle(("done", song["id"], {"audio_path": "x"}))
            finish(client, ids)

    def test_reading_aloud_gets_its_card_back(self):
        with machine() as (client, gateway):
            FakePainter.slow = 0.15
            for _ in range(30):
                client.post("/api/draw/jobs", json=BODY)
            until(lambda: len(FakePainter.live) == 2)
            gateway.tts.state = "ready"
            with gateway.lock:
                gateway.tts.waiting += 1
            until(lambda: gateway.gpus[gateway.tts.gpu]["state"] != "drawing")
            assert gateway.draw.queue and gateway.gpus[0]["state"] == "drawing"

    def test_a_bad_picture_does_not_stop_the_rest(self):
        with machine() as (client, _):
            ids = [client.post("/api/draw/jobs", json={**BODY, "prompt": p}).json()["id"] for p in ("tốt", "lỗi", "tốt")]
            finish(client, ids)
            assert [client.get(f"/api/draw/jobs/{i}").json()["status"] for i in ids] == ["completed", "failed", "completed"]

    def test_refuses_strangers_and_nonsense(self):
        with machine() as (client, _):
            assert client.get("/api/draw/health", headers={"X-Worker-Key": "sai"}).status_code == 401
            assert client.post("/api/draw/jobs", json={**BODY, "width": 500}).status_code == 400
            assert client.post("/api/draw/jobs", json={"prompt": "x"}).status_code == 400
            info = client.get("/api/draw/health").json()
            assert info["service"] == "film-draw" and info["slots"] == 2


class Kit(TestCase):
    """Bộ cài chuẩn bị sẵn: có thì không tải AI nữa, khác bản AI thì bỏ qua."""

    def test_kit_replaces_the_download(self):
        import hashlib
        import json
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            kit, home, asked = Path(tmp, "kit"), Path(tmp, "nha"), []

            noble = {n: hashlib.sha256((dw.MIRRORS[0] + n).encode()).hexdigest() for n in dw.NOBLE}

            def fetch(url, dest, tries=4):
                if not dest.is_file():
                    asked.append(url)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(url)

            with mock.patch.object(dw, "_download", fetch), mock.patch.object(dw, "MODEL_DIR", home), \
                    mock.patch.object(dw, "NOBLE", noble), \
                    mock.patch.dict(os.environ, {"DRAW_KIT": str(kit)}):
                dw.build_kit(kit)
                self.assertEqual(len(asked), len(dw.MODELS) + 1 + len(dw.NOBLE))
                asked.clear()
                dw.download_models()
                dw._from_kit(dw.SD_URL, home / "sd.zip", "sd.zip")
                self.assertEqual((asked, dw.MODEL_DIR), ([], kit))
                self.assertEqual((home / "sd.zip").read_text(), dw.SD_URL)
                (kit / "kit.json").write_text(json.dumps({"models": {"flux.gguf": "bản cũ"}}))
                dw.MODEL_DIR = home
                dw.download_models()
                self.assertEqual((sorted(asked), dw.MODEL_DIR), (sorted(dw.MODELS.values()), home))


class Packages(TestCase):
    """Một kho Ubuntu chặn tải (403) hay đưa sai file thì lấy ở kho khác."""

    def test_moves_on_to_the_next_place(self):
        import hashlib
        import tempfile
        name, asked = "glibc/goi.deb", []

        def fetch(url, dest, tries=4):
            asked.append(url)
            if "chan" in url:
                raise RuntimeError("HTTP Error 403: Forbidden")
            dest.write_bytes(b"sai" if "sai" in url else b"dung")

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(dw, "_download", fetch), \
                mock.patch.object(dw, "NOBLE", {name: hashlib.sha256(b"dung").hexdigest()}):
            dest = Path(tmp, "0.deb")
            with mock.patch.object(dw, "MIRRORS", ("chan/", "sai/", "launchpad/", "thua/")):
                dw._download_deb(name, dest)
            self.assertEqual((dest.read_bytes(), asked), (b"dung", ["chan/" + name, "sai/" + name, "launchpad/goi.deb"]))
            dest.unlink()
            with mock.patch.object(dw, "MIRRORS", ("chan/",)), self.assertRaisesRegex(RuntimeError, "403"):
                dw._download_deb(name, dest)


class Unpack(TestCase):
    def test_shortcuts_in_the_archive_become_real_libraries_again(self):
        import subprocess
        import tempfile
        import zipfile
        links = {"libggml.so": "libggml.so.1", "libggml.so.1": "libggml.so.1.3.0", "libcudart.so.12": "libcudart.so.12.8.90"}
        with tempfile.TemporaryDirectory() as tmp:
            bundle, folder = Path(tmp, "sd.zip"), Path(tmp, "bin")

            def pack(more):
                with zipfile.ZipFile(bundle, "w") as z:
                    for name, to in {**links, **more}.items():
                        info = zipfile.ZipInfo(name)
                        info.create_system, info.external_attr = 3, 0o120777 << 16
                        z.writestr(info, to)
                    z.writestr("libggml.so.1.3.0", b"G" * 5000)
                    z.writestr("libcudart.so.12.8.90", b"C" * 7000)
                subprocess.run([sys.executable, "-m", "zipfile", "-e", str(bundle), str(folder)], check=True)

            pack({})
            self.assertLess((folder / "libcudart.so.12").stat().st_size, 100)  # đúng lỗi gặp trên Kaggle
            dw._restore_links(bundle, folder)
            self.assertEqual([(folder / n).stat().st_size for n in links], [5000, 5000, 7000])
            for bad in ("../ngoai.so", "khong-co.so"):
                pack({"x.so": bad})
                with self.assertRaises(RuntimeError):
                    dw._restore_links(bundle, folder)

    def test_a_program_that_cannot_open_is_reported_at_start(self):
        said = mock.Mock(stderr="sd-server: error while loading shared libraries: libcudart.so.12: file too short")
        with mock.patch.object(dw, "_program", lambda: Path("sd-server")), mock.patch.object(dw, "_program_env", lambda gpu: {}), \
                mock.patch.object(dw, "_sh", lambda *a, **k: said):
            with self.assertRaisesRegex(RuntimeError, "không mở được"):
                dw._try_program()
            said.stderr = "usage: sd-server"
            dw._try_program()


if __name__ == "__main__":
    main()
