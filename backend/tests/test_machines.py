"""Một chỗ cài máy GPU: địa chỉ nhập một lần, đổi việc sang máy khác không làm mất máy cũ. Không gọi máy thật, không ghi .env thật."""
import os
import unittest
from unittest import mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

import model_handler
from app.routers.settings import machines
from app.services.film.draw import hosts
from app.services.music import worker_client as wc

NAMES = [f"DRAW_{k.upper()}_{x}" for k in hosts.KINDS for x in ("URL", "KEY")] + ["MUSIC_WORKER_URL", "MUSIC_WORKER_KEY", "MUSIC_NOTEBOOK_URL", "USE_REMOTE_GPU",
                                                                                 "REMOTE_GPU_SHARED", "REMOTE_GPU_URL", "HUGGINGFACE_GPU_URL", "COLAB_API_URL"]
KAGGLE, MODAL = "https://a.ngrok-free.dev", "https://b--x-serve.modal.run"


class Machines(unittest.TestCase):
    def setUp(self):
        clean = {k: v for k, v in os.environ.items() if k not in NAMES}
        for p in (mock.patch.dict(os.environ, clean, clear=True), mock.patch.object(machines, "update_env_file", lambda d: os.environ.update(d)),
                  mock.patch.object(wc, "_reload_env", lambda: None), mock.patch.object(model_handler, "_safe_reload_dotenv", lambda: None)):
            p.start()
            self.addCleanup(p.stop)
        app = FastAPI()
        app.include_router(machines.router)
        self.c = TestClient(app)

    def url(self, view, kind):
        return next(m["url"] for m in view["machines"] if m["kind"] == kind)

    def save(self, kind, url, key="k"):
        return self.c.put(f"/machines/{kind}", json={"url": url, "key": key})

    def test_first_machine_is_used_for_music_and_switching_forgets_nothing(self):
        self.assertEqual(self.save("modal", MODAL, "m").json()["music"], "modal")
        view = self.save("kaggle", "a.ngrok-free.dev/", "g").json()
        self.assertEqual((view["music"], self.url(view, "kaggle")), ("modal", KAGGLE))
        self.assertEqual(self.c.put("/machine-use", json={"music": "kaggle"}).json()["music"], "kaggle")
        self.assertEqual((os.environ["MUSIC_WORKER_URL"], os.environ["MUSIC_WORKER_KEY"]), (KAGGLE, "g"))
        view = self.c.put("/machine-use", json={"music": "modal"}).json()
        self.assertEqual((view["music"], self.url(view, "kaggle"), os.environ["MUSIC_WORKER_KEY"]), ("modal", KAGGLE, "m"))

    def test_a_machine_from_the_old_settings_is_shown(self):
        os.environ.update(MUSIC_WORKER_URL=MODAL, MUSIC_WORKER_KEY="m", USE_REMOTE_GPU="true", REMOTE_GPU_SHARED="true")
        view = self.c.get("/machines").json()
        self.assertEqual((self.url(view, "modal"), view["music"], view["voice"]), (MODAL, "modal", "shared"))
        self.assertNotIn('"m"', self.c.get("/machines").text)
        self.save("kaggle", KAGGLE)
        self.c.put("/machine-use", json={"music": "kaggle"})
        self.assertEqual(hosts.address("modal"), (MODAL, "m"))

    def test_empty_password_keeps_the_old_one_and_removal_clears_it(self):
        self.save("kaggle", KAGGLE, "g")
        self.c.put("/machines/kaggle", json={"url": KAGGLE})
        self.assertEqual(hosts.address("kaggle"), (KAGGLE, "g"))
        view = self.save("kaggle", "", "").json()
        self.assertEqual((view["music"], self.url(view, "kaggle"), os.environ["DRAW_KAGGLE_KEY"]), (None, "", ""))

    def test_wrong_choices_are_refused(self):
        self.assertEqual(self.save("kaggle", MODAL).status_code, 400)
        self.assertEqual(self.c.put("/machine-use", json={"music": "kaggle"}).status_code, 400)
        self.assertEqual(self.c.put("/machine-use", json={"voice": "shared"}).status_code, 400)
        self.assertEqual(self.c.put("/machine-use", json={"voice": "own"}).status_code, 400)
        self.assertEqual(self.c.put("/machine-use", json={"voice": "local"}).json()["voice"], "local")

    def test_pasted_password_is_cleaned_and_errors_name_the_field(self):
        east = "https://b--x-serve.us-east.modal.run"
        for text in ("matkhau1", " matkhau1\n", "MUSIC_WORKER_KEY: matkhau1", "MUSIC_WORKER_KEY = matkhau1", "\U0001f511 Mật khẩu       : matkhau1", "\u200bmatkhau1\ufeff"):
            self.assertEqual(self.save("modal", east + "\u200b", text).status_code, 200, text)
            self.assertEqual(hosts.address("modal"), (east, "matkhau1"), text)
        self.save("modal", east, "mot hai")
        self.assertEqual(hosts.address("modal")[1], "mot hai")
        self.assertIn("Mật khẩu", self.save("modal", east, "một hai").json()["detail"])
        self.assertIn("Địa chỉ", self.save("modal", "b--x serve.modal.run").json()["detail"])

    def test_a_voice_only_space_goes_to_the_voice_slot(self):
        space = "https://ten-doc.hf.space"
        old = {"DRAW_HUGGINGFACE_URL": space, "MUSIC_WORKER_URL": space, "MUSIC_WORKER_KEY": "h", "DRAW_KAGGLE_URL": KAGGLE, "DRAW_KAGGLE_KEY": "g",
               "USE_REMOTE_GPU": "true", "REMOTE_GPU_SHARED": "true"}

        async def html(_):
            raise wc.WorkerError("Worker chưa sẵn sàng.")

        def fine(view):
            self.assertEqual((view["voice"], view["music"], self.url(view, "huggingface"), model_handler.get_own_gpu_url()), ("own", "kaggle", "", space))
            self.assertEqual(os.environ["MUSIC_WORKER_KEY"], "g")

        os.environ.update(old)  # đã lỡ lưu nhầm từ trước: bấm Kiểm tra là về đúng chỗ
        with mock.patch.object(wc.MusicWorkerClient, "health", html), mock.patch.object(machines, "_is_voice_space", lambda url: True):
            self.assertTrue(self.c.post("/machines/huggingface/check").json()["moved"])
            fine(self.c.get("/machines").json())
            os.environ.update(old)
            fine(self.save("huggingface", "https://huggingface.co/spaces/ten/doc", "").json())
        with mock.patch.object(wc.MusicWorkerClient, "health", html), mock.patch.object(machines, "_is_voice_space", lambda url: False):
            self.assertNotIn("moved", self.save("huggingface", space, "h").json())
            self.assertFalse(self.c.post("/machines/huggingface/check").json()["ok"])

    def test_check_tells_what_each_machine_can_do(self):
        self.save("modal", MODAL)
        health = {"ready_gpus": 1, "gpus": [{"name": "Tesla T4", "state": "ready"}], "tts": {"state": "off"}}

        async def ask(_):
            return health

        async def key(_):
            return True

        with mock.patch.object(wc.MusicWorkerClient, "health", ask), mock.patch.object(wc.MusicWorkerClient, "check_auth", key):
            got = self.c.post("/machines/modal/check").json()
            health.update(ready_gpus=0, gpus=[{"state": "loading"}], draw={"state": "installing"})
            early = self.c.post("/machines/modal/check").json()
            health["gpus"] = [{"state": "failed"}]
            broken = self.c.post("/machines/modal/check").json()
        self.assertEqual([got[k]["ok"] for k in ("music", "voice", "draw")], [True, True, False])
        self.assertIn("cài lại", got["draw"]["text"])
        self.assertEqual([early[k].get("wait") for k in ("music", "voice", "draw")], [True, False, True])
        self.assertFalse(broken["music"]["ok"] or broken["music"].get("wait"))


if __name__ == "__main__":
    unittest.main()
