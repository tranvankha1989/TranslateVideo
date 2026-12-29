"""
Bài thử nút Dừng lại khi AI đang viết lời. Không gọi Gemini thật.
Chạy từ thư mục backend: python -m unittest tests.test_lyrics_stop
"""
import asyncio
import unittest
from unittest import mock

import httpx
from fastapi import FastAPI

from app.routers.music import router
from app.services.music import lyrics_writer as w

BODY = {"idea": "nhớ mẹ ở quê", "job_id": "abcdef123456", "api_key": "k"}


class StopTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls = 0
        app = FastAPI()
        app.include_router(router)
        self.http = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")

    async def asyncTearDown(self):
        await self.http.aclose()

    async def busy(self, *_):
        self.calls += 1
        return httpx.Response(503)

    async def test_stop_while_waiting_to_retry(self):
        with mock.patch.object(w.gemini_keys, "post", self.busy), mock.patch.object(w, "RETRY_WAITS", (0, 0.3, 0.3)):
            writing = asyncio.create_task(self.http.post("/api/music/lyrics", json=BODY))
            await asyncio.sleep(0.15)
            self.assertIn(BODY["job_id"], w.RUNNING)
            before = self.calls
            self.assertGreater(before, 0)
            self.assertEqual((await self.http.get(f"/api/music/lyrics/progress/{BODY['job_id']}")).json()["step"], 1)
            self.assertTrue((await self.http.post(f"/api/music/lyrics/stop/{BODY['job_id']}")).json()["ok"])
            resp = await asyncio.wait_for(writing, 1)
            self.assertEqual((resp.status_code, resp.json()["detail"]), (400, "Đã dừng soạn lời."))
            await asyncio.sleep(0.8)
            self.assertEqual(self.calls, before)  # không gọi Gemini thêm sau khi dừng
        self.assertFalse(w.RUNNING or w.PROGRESS)

    async def test_error_still_reported_and_unknown_job(self):
        with mock.patch.object(w.gemini_keys, "post", self.busy), mock.patch.object(w, "RETRY_WAITS", (0,)):
            resp = await self.http.post("/api/music/lyrics", json=BODY)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("quá tải", resp.json()["detail"])
        self.assertFalse((await self.http.post("/api/music/lyrics/stop/khongco123")).json()["ok"])


if __name__ == "__main__":
    unittest.main()
