"""Chuyển máy vẽ: Kaggle, rồi Modal, rồi hỏi người dùng trước khi vẽ trên máy. Không gọi mạng thật."""
import os
import threading
import time
import unittest
from unittest import mock

from app.services.film.draw import chain, hosts
from app.services.film.draw.chain import Chain
from app.services.film.draw.hosts import DrawBad, DrawOff, Stopped
from app.services.film.manager import Job


class Host:
    """Máy giả: off = lý do không mở được; dies = vẽ được chừng đó hình rồi tắt."""

    def __init__(self, kind, off="", dies=99, slots=2):
        self.kind, self.label, self.off, self.dies, self.slots, self.drawn, self.opened, self.closed = kind, kind, off, dies, slots, [], 0, 0

    def open(self, report, stopped):
        self.opened += 1
        if self.off:
            raise DrawOff(self.off)

    def draw(self, req, stopped):
        time.sleep(.01)
        if req == "hỏng":
            raise DrawBad("không vẽ được")
        if len(self.drawn) >= self.dies:
            raise DrawOff("máy đang tắt")
        self.drawn.append(req)
        return f"{self.kind}:{req}".encode()

    def close(self):
        self.closed += 1


class ChainTests(unittest.TestCase):
    def go(self, machines, answers=(), todo=None):
        self.asked, self.got, self.bad, answers = [], {}, {}, list(answers)

        def ask(question):
            self.asked.append(question)
            return answers.pop(0)

        with mock.patch.object(chain, "make", lambda kind: machines[kind]), mock.patch.object(chain.local, "status", lambda: {"ok": True}):
            Chain(lambda _s: None, ask, lambda: False).run(todo or {f"h{i}": f"r{i}" for i in range(6)},
                                                           lambda n, im, host: self.got.__setitem__(n, (host, im)), self.bad.__setitem__)

    def test_kaggle_first_and_nobody_else_is_woken(self):
        k, m = Host("kaggle"), Host("modal")
        self.go({"kaggle": k, "modal": m})
        self.assertEqual({h for h, _ in self.got.values()}, {"kaggle"})
        self.assertEqual((len(self.got), m.opened, self.asked, k.closed), (6, 0, [], 1))

    def test_modal_when_kaggle_is_off(self):
        self.go({"kaggle": Host("kaggle", "đang tắt"), "modal": Host("modal")})
        self.assertEqual({h for h, _ in self.got.values()}, {"modal"})
        self.assertFalse(self.asked)

    def test_asks_before_drawing_on_this_computer(self):
        machine = Host("local", slots=1)
        self.go({"kaggle": Host("kaggle", "đang tắt"), "modal": Host("modal", "chưa cài"), "local": machine}, ["local"])
        self.assertEqual(self.asked[0]["tried"], [{"host": "kaggle", "reason": "đang tắt"}, {"host": "modal", "reason": "chưa cài"}])
        self.assertEqual(({h for h, _ in self.got.values()}, len(self.asked)), ({"local"}, 1))

    def test_stop_means_nothing_runs_here(self):
        machine = Host("local")
        with self.assertRaises(Stopped):
            self.go({"kaggle": Host("kaggle", "đang tắt"), "modal": Host("modal", "chưa cài"), "local": machine}, ["stop"])
        self.assertEqual(machine.opened, 0)

    def test_retry_calls_kaggle_again(self):
        k = Host("kaggle", "đang tắt")
        real = k.open

        def wakes(report, stopped):
            if k.opened:
                k.off = ""
            real(report, stopped)

        k.open = wakes
        self.go({"kaggle": k, "modal": Host("modal", "chưa cài")}, ["retry"])
        self.assertEqual(({h for h, _ in self.got.values()}, k.opened), ({"kaggle"}, 2))

    def test_dying_halfway_keeps_finished_pictures(self):
        k, m = Host("kaggle", dies=3, slots=1), Host("modal")
        self.go({"kaggle": k, "modal": m})
        self.assertEqual((len(self.got), len(k.drawn), len(m.drawn), self.asked), (6, 3, 3, []))

    def test_a_bad_picture_is_reported_not_repeated(self):
        self.go({"kaggle": Host("kaggle")}, todo={"a": "x", "b": "hỏng", "c": "y"})
        self.assertEqual((set(self.got), self.bad), ({"a", "c"}, {"b": "không vẽ được"}))


class QuestionTests(unittest.TestCase):
    def ask(self, act):
        job, out = Job("draw", "p", ""), []
        t = threading.Thread(target=lambda: out.append(job.wait_answer({"tried": []})))
        t.start()
        time.sleep(.05)
        self.assertEqual(job.view()["ask"], {"tried": []})
        act(job)
        t.join(2)
        self.assertIsNone(job.view()["ask"])
        return out[0]

    def test_answer_reaches_the_job(self):
        self.assertEqual(self.ask(lambda j: j.reply("local")), "local")

    def test_cancelling_does_not_hang(self):
        self.assertEqual(self.ask(lambda j: j.cancel.set()), "stop")


class AddressTests(unittest.TestCase):
    def setUp(self):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("DRAW_", "MUSIC_"))}
        for p in (mock.patch.dict(os.environ, clean, clear=True), mock.patch.object(hosts.wc, "_reload_env", lambda: None)):
            p.start()
            self.addCleanup(p.stop)

    def test_kaggle_music_address_is_reused(self):
        os.environ |= {"MUSIC_WORKER_URL": "https://a.ngrok-free.dev", "MUSIC_WORKER_KEY": "k1"}
        self.assertEqual((hosts.address("kaggle"), hosts.address("modal")), (("https://a.ngrok-free.dev", "k1"), ("", "")))

    def test_moving_music_to_modal_keeps_the_way_to_kaggle(self):
        os.environ |= {"MUSIC_WORKER_URL": "https://a.ngrok-free.dev", "MUSIC_WORKER_KEY": "k1"}
        os.environ |= hosts.remember({"MUSIC_WORKER_URL": "https://b--x-serve.modal.run", "MUSIC_WORKER_KEY": "k2"})
        self.assertEqual((hosts.address("kaggle"), hosts.address("modal")), (("https://a.ngrok-free.dev", "k1"), ("https://b--x-serve.modal.run", "k2")))

    def test_old_worker_without_drawing_says_so(self):
        os.environ |= {"MUSIC_WORKER_URL": "https://a.ngrok-free.dev"}
        reply = hosts.httpx.Response(404, json={"detail": "Not Found"}, request=hosts.httpx.Request("GET", "https://a"))
        with mock.patch.object(hosts.httpx, "request", return_value=reply), self.assertRaisesRegex(DrawOff, "bản cũ"):
            hosts.Remote("kaggle").health()


if __name__ == "__main__":
    unittest.main()
