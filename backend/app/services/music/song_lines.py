"""
app/services/music/song_lines.py
────────────────────────────────
Duyệt bài theo từng câu trước khi ghép nhạc: nghe riêng giọng hát từng câu, sửa chữ, hát lại câu đó, chọn bản ưng ý,
rồi mới ghép với nhạc nền thành bài hoàn chỉnh.

Mỗi bài một thư mục outputs/music/<id>_cau/:
  mix.wav, vocals.wav   Bài gốc và giọng hát đã tách (44.1 kHz)
  score.json            Mã âm thanh của bài trên worker, cần để hát lại (bài từ worker cũ thì không có)
  lines.json            Các câu, các bản hát lại, bản đang chọn
  <câu hoặc bản>.wav    Giọng của bản hát lại; *_giong.flac / *_nhac.flac: đoạn để nghe thử
"""
import asyncio
import json
import os
import random
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from app.core.config import logger
from app.services.music import song_audio as audio
from app.services.music.style_builder import detect_language
from app.services.music.worker_client import MusicWorkerClient, WorkerError

ORIGINAL = "goc"
BACK = 15 * audio.FPS       # nghe lại 15 giây phía trước để nối cùng giọng, cùng nhịp
AROUND = 1.5                # nghe cùng nhạc thì thêm chừng này giây trước và sau câu
POLL_SECONDS = 3.0
LOST_SECONDS = 15 * 60
SPEECH = {"Vietnamese": "vi", "Mandarin Chinese": "zh", "English": "en"}
TAG = re.compile(r"^\s*\[([^\]]+)\]\s*$")


class LineError(RuntimeError):
    pass


class SongLines:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._lock = threading.RLock()
        self._jobs: dict[tuple[str, int], dict[str, Any]] = {}
        self._tasks: set[asyncio.Task] = set()
        self._publishing: set[str] = set()

    # ── Lưu trữ ─────────────────────────────────────────────────────────────
    def folder(self, track_id: str) -> Path:
        return self.root / f"{track_id}_cau"

    def has(self, track_id: str) -> bool:
        return (self.folder(track_id) / "lines.json").is_file()

    def _load(self, track_id: str) -> dict[str, Any]:
        path = self.folder(track_id) / "lines.json"
        if not path.is_file():
            raise LineError("Bài này chưa được tách theo từng câu.")
        return json.loads(path.read_text(encoding="utf-8"))

    def _save(self, track_id: str, data: dict[str, Any]) -> None:
        path = self.folder(track_id) / "lines.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)

    def busy(self, track_id: Optional[str] = None) -> bool:
        """Có câu nào đang hát lại không (của một bài, hoặc của mọi bài)."""
        return any(not j["done"] and track_id in (None, key[0]) for key, j in self._jobs.items())

    def progress(self, track_id: str) -> Optional[float]:
        live = [j["progress"] for key, j in self._jobs.items() if key[0] == track_id and not j["done"]]
        return round(sum(live) / len(live), 1) if live else None

    def delete(self, track_id: str) -> None:
        for key, job in self._jobs.items():
            if key[0] == track_id:
                job["stop"] = True
        shutil.rmtree(self.folder(track_id), ignore_errors=True)

    # ── Tách bài thành từng câu ─────────────────────────────────────────────
    def split(self, track_id: str, song: Path, lyrics: str, score: Optional[dict]) -> None:
        """Chạy ở luồng riêng: 1–2 phút tùy máy."""
        rows = lyrics.split("\n")
        lines, section = [], ""
        for row, text in enumerate(rows):
            tag = TAG.match(text)
            if tag:
                section = tag[1]
            elif audio.syllables(text):
                lines.append({"row": row, "section": section, "text": text.strip()})
        if not lines:
            raise LineError("Bài không có câu hát nào để tách.")
        folder = self.folder(track_id)
        folder.mkdir(parents=True, exist_ok=True)
        audio.to_wav(song, folder / "mix.wav")
        vocals = audio.split_vocals(folder / "mix.wav")
        audio.write(folder / "vocals.wav", vocals)
        words = audio.hear([folder / "vocals.wav"], SPEECH[detect_language(lyrics)])[0]
        if score and score.get("tokens"):
            (folder / "score.json").write_text(json.dumps(score), encoding="utf-8")
        for n, (line, place) in enumerate(zip(lines, audio.locate([x["text"] for x in lines], words, vocals))):
            line.update(n=n, **place, ok=False, chosen=ORIGINAL, takes=[])
        data = {"lyrics": lyrics, "lines": lines}
        self._save(track_id, data)
        self._clips(track_id, data, [(line, ORIGINAL) for line in lines])

    def _voice(self, track_id: str) -> tuple[Any, Any]:
        folder = self.folder(track_id)
        return audio.read(folder / "mix.wav"), audio.read(folder / "vocals.wav")

    def _take(self, track_id: str, take_id: str):
        return audio.read(self.folder(track_id) / f"{take_id}.wav")

    def _chosen(self, track_id: str, data: dict, skip: Optional[int] = None) -> list[tuple[int, Any]]:
        """Các câu đang dùng bản hát lại."""
        out = []
        for line in data["lines"]:
            take = next((t for t in line["takes"] if t["id"] == line["chosen"]), None)
            if take and line["n"] != skip:
                out.append((take["a"], self._take(track_id, take["id"])))
        return out

    def _clips(self, track_id: str, data: dict, wanted: list[tuple[dict, str]]) -> None:
        """Cắt sẵn đoạn nghe thử: chỉ giọng, và cùng nhạc."""
        mix, vocals = self._voice(track_id)
        folder, extra = self.folder(track_id), int(AROUND * audio.SR)
        for line, which in wanted:
            take = next((t for t in line["takes"] if t["id"] == which), None)
            put = [(take["a"], self._take(track_id, which))] if take else []
            a, b = audio.at((take or line)["a"]), audio.at((take or line)["b"])
            name = which if take else f"cau{line['n']}"
            for base, kind, pad in ((vocals, "giong", 0), (mix, "nhac", extra)):
                lo, hi = max(0, a - pad), b + pad
                audio.write(folder / f"{name}_{kind}.flac", audio.lay(base[lo:hi], vocals[lo:hi], []) if not put
                            else audio.lay(base, vocals, put)[lo:hi])

    # ── Xem ─────────────────────────────────────────────────────────────────
    def view(self, track_id: str) -> dict[str, Any]:
        with self._lock:
            data = self._load(track_id)
        url = f"/outputs/music/{track_id}_cau"
        lines = []
        for line in data["lines"]:
            job = self._jobs.get((track_id, line["n"]))
            stamp = f"?v={line['a']}-{line['b']}"
            versions = [{"id": ORIGINAL, "text": line["text"], "clear": None, "heard": "",
                         "voice_url": f"{url}/cau{line['n']}_giong.flac{stamp}", "song_url": f"{url}/cau{line['n']}_nhac.flac{stamp}"}]
            versions += [{"id": t["id"], "text": t["text"], "clear": t["clear"], "heard": t["heard"],
                          "voice_url": f"{url}/{t['id']}_giong.flac", "song_url": f"{url}/{t['id']}_nhac.flac"} for t in line["takes"]]
            now = next(v for v in versions if v["id"] == line["chosen"])
            lines.append({"n": line["n"], "section": line["section"], "text": now["text"], "ok": line["ok"], "sure": line["sure"],
                          "start": line["a"] / audio.FPS, "end": line["b"] / audio.FPS, "chosen": line["chosen"], "versions": versions,
                          "job": {k: job[k] for k in ("done", "total", "finished", "progress", "stage", "error")} if job else None})
        return {"lines": lines, "can_sing": (self.folder(track_id) / "score.json").is_file(),
                "publishing": track_id in self._publishing}

    # ── Sửa ─────────────────────────────────────────────────────────────────
    def _line(self, data: dict, n: int) -> dict:
        if not 0 <= n < len(data["lines"]):
            raise LineError("Không tìm thấy câu hát này.")
        return data["lines"][n]

    def update(self, track_id: str, n: int, chosen: Optional[str], ok: Optional[bool],
               start: Optional[float], end: Optional[float]) -> None:
        with self._lock:
            data = self._load(track_id)
            line = self._line(data, n)
            if chosen is not None:
                if chosen != ORIGINAL and all(t["id"] != chosen for t in line["takes"]):
                    raise LineError("Bản hát này không còn nữa.")
                line["chosen"] = chosen
            if ok is not None:
                line["ok"] = ok
            if start is not None or end is not None:
                if line["takes"]:
                    raise LineError("Câu đã có bản hát lại nên không đổi được chỗ cắt nữa.")
                a = line["a"] if start is None else round(start * audio.FPS)
                b = line["b"] if end is None else round(end * audio.FPS)
                lo = data["lines"][n - 1]["b"] if n else 0
                hi = data["lines"][n + 1]["a"] if n + 1 < len(data["lines"]) else b
                if not lo <= a < b <= hi or b - a < 10:
                    raise LineError("Mép câu chạm sang câu bên cạnh. Hãy chỉnh câu bên cạnh trước.")
                line.update(a=a, b=b)
                self._clips(track_id, data, [(line, ORIGINAL)])
            self._save(track_id, data)

    def approve_all(self, track_id: str) -> None:
        with self._lock:
            data = self._load(track_id)
            for line in data["lines"]:
                line["ok"] = True
            self._save(track_id, data)

    @staticmethod
    def _lyrics(data: dict, change: Optional[tuple[int, str]] = None) -> str:
        """Lời cả bài theo các bản đang chọn; change = (câu, chữ mới)."""
        rows = data["lyrics"].split("\n")
        for line in data["lines"]:
            take = next((t for t in line["takes"] if t["id"] == line["chosen"]), None)
            rows[line["row"]] = take["text"] if take else line["text"]
            if change and change[0] == line["n"]:
                rows[line["row"]] = change[1]
        return "\n".join(rows)

    # ── Hát lại một câu ─────────────────────────────────────────────────────
    async def sing(self, track: dict[str, Any], n: int, text: str, count: int) -> None:
        track_id = track["id"]
        text = " ".join(text.split())
        if not audio.syllables(text) or TAG.match(text):
            raise LineError("Câu hát đang trống.")
        key = (track_id, n)
        if key in self._jobs and not self._jobs[key]["done"]:
            raise LineError("Câu này đang được hát lại.")
        if track_id in self._publishing:
            raise LineError("Đang ghép nhạc, chờ xong rồi hãy sửa.")
        with self._lock:
            data = self._load(track_id)
            line = self._line(data, n)
            path = self.folder(track_id) / "score.json"
            if not path.is_file():
                raise LineError("Bài này được tạo bằng máy hát bản cũ nên không hát lại từng câu được.")
            score = json.loads(path.read_text(encoding="utf-8"))
            tokens = list(score["tokens"])
            for other in data["lines"]:
                take = next((t for t in other["takes"] if t["id"] == other["chosen"]), None)
                if take:
                    tokens[take["a"]:take["b"]] = take["tokens"]
            a, b = line["a"], min(line["b"], len(tokens))
            if b - a < 10:
                raise LineError("Câu này nằm ngoài phần đã thu nên không hát lại được.")
            lyrics = self._lyrics(data, (n, text))
        job = {"done": False, "stop": False, "total": count, "finished": 0, "progress": 0.0, "stage": "queued", "error": None, "ids": []}
        self._jobs[key] = job
        order = {"tokens": tokens[:a], "abc_ids": score.get("abc_ids") or [], "frames": b - a, "back": min(BACK, a)}
        client = MusicWorkerClient()
        try:
            for _ in range(count):
                sent = await client.submit(style=track["style_text"], lyrics=lyrics, cot=track["cot"], seed=random.randrange(2 ** 31),
                                           title=f"{track['title']} - câu {n + 1}"[:200], line=order)
                job["ids"].append(sent["id"])
        except WorkerError as exc:
            await self._drop(client, job["ids"])
            self._jobs.pop(key, None)
            if exc.status == 422 or "line" in str(exc).lower():
                raise LineError("Máy hát đang là bản cũ. Hãy cập nhật ở Máy chủ rồi thử lại.") from exc
            raise
        task = asyncio.get_running_loop().create_task(self._follow(track_id, n, text, a, b, order["back"], client, job))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    @staticmethod
    async def _drop(client: MusicWorkerClient, ids: list[str]) -> None:
        for job_id in ids:
            try:
                await client.delete(job_id)
            except WorkerError:
                pass

    async def cancel(self, track_id: str, n: int) -> None:
        job = self._jobs.get((track_id, n))
        if job and not job["done"]:
            job.update(stop=True, stage="cancelling")

    async def _follow(self, track_id: str, n: int, text: str, a: int, b: int, back: int, client: MusicWorkerClient, job: dict) -> None:
        waiting, share, lost = list(job["ids"]), {}, 0.0
        try:
            while waiting and not job["stop"]:
                for job_id in list(waiting):
                    try:
                        state = await client.status(job_id)
                        lost = 0.0
                    except WorkerError as exc:
                        if exc.status == 404:
                            raise LineError("Máy hát vừa khởi động lại nên câu đang hát bị mất. Hãy bấm hát lại.") from exc
                        lost = lost or time.time()
                        if time.time() - lost > LOST_SECONDS:
                            raise
                        job["stage"] = "waiting_worker"
                        break
                    if state["status"] in ("queued", "running"):
                        share[job_id] = float(state.get("progress") or 0) * .9
                        if state["status"] == "running" or job["stage"] == "waiting_worker":
                            job["stage"] = state.get("stage") or "queued"
                    elif state["status"] == "completed":
                        share[job_id] = 92.0
                        job.update(stage="separating", progress=sum(share.values()) / job["total"])
                        await self._receive(track_id, n, text, a, b, back, client, job_id)
                        share[job_id] = 100.0
                        waiting.remove(job_id)
                        job["finished"] += 1
                        await self._drop(client, [job_id])
                    else:
                        raise LineError(state.get("error") or "Máy hát báo lỗi khi hát lại câu này.")
                    job["progress"] = max(job["progress"], sum(share.values()) / job["total"])
                if waiting:
                    await asyncio.sleep(POLL_SECONDS)
        except Exception as exc:
            if not job["stop"]:
                logger.warning(f"🎵 Hát lại câu {n + 1} của bài {track_id} lỗi: {exc}")
                job["error"] = str(exc) if isinstance(exc, (LineError, WorkerError, audio.SongAudioError)) else "Hát lại không thành công. Hãy thử lại."
        finally:
            job["done"] = True
            await self._drop(client, waiting)

    async def _receive(self, track_id: str, n: int, text: str, a: int, b: int, back: int, client: MusicWorkerClient, job_id: str) -> None:
        folder = self.folder(track_id)
        take_id = f"ban{uuid.uuid4().hex[:8]}"
        flac = folder / f"{take_id}.tai.flac"
        try:
            await client.download_audio(job_id, flac)
            tokens = (await client.score(job_id))["tokens"]
            await asyncio.to_thread(self._keep, track_id, n, text, a, b, back, take_id, flac, tokens)
        finally:
            for path in folder.glob(f"{take_id}.tai*"):
                path.unlink(missing_ok=True)

    def _keep(self, track_id: str, n: int, text: str, a: int, b: int, back: int, take_id: str, flac: Path, tokens: list[int]) -> None:
        if len(tokens) != b - a:
            raise LineError("Máy hát trả về câu không đủ độ dài. Hãy thử lại.")
        folder = self.folder(track_id)
        wav = folder / f"{take_id}.tai.wav"
        audio.to_wav(flac, wav)
        voice = audio.split_vocals(wav)
        _, vocals = self._voice(track_id)
        with self._lock:
            around = self._chosen(track_id, self._load(track_id), skip=n)
        audio.write(folder / f"{take_id}.wav", audio.fit_take(voice, audio.lay(vocals, vocals, around), a, b, back))
        words = [w[0] for w in audio.hear([folder / f"{take_id}.wav"], SPEECH[detect_language(self._load(track_id)["lyrics"])])[0]]
        with self._lock:
            data = self._load(track_id)
            line = data["lines"][n]
            line["takes"].append({"id": take_id, "text": text, "a": a, "b": b, "tokens": [int(t) for t in tokens],
                                  "heard": " ".join(words), "clear": round(audio.clarity(text, words), 2), "at": time.time()})
            self._clips(track_id, data, [(line, take_id)])
            self._save(track_id, data)

    # ── Ghép và xuất bản ────────────────────────────────────────────────────
    async def publish(self, track_id: str, dest: Path) -> tuple[str, bool]:
        """Ghép giọng đã chọn với nhạc nền vào `dest` (WAV). Trả về lời của bài và có câu nào đã đổi không."""
        if self.busy(track_id):
            raise LineError("Còn câu đang hát lại. Chờ xong hoặc bấm dừng rồi hãy ghép.")
        if track_id in self._publishing:
            raise LineError("Bài đang được ghép.")
        self._publishing.add(track_id)
        try:
            return await asyncio.to_thread(self._mix, track_id, dest)
        finally:
            self._publishing.discard(track_id)

    def _mix(self, track_id: str, dest: Path) -> tuple[str, bool]:
        import numpy as np

        with self._lock:
            data = self._load(track_id)
        takes = self._chosen(track_id, data)
        mix, vocals = self._voice(track_id)
        song = audio.lay(mix, vocals, takes)
        peak = float(np.abs(song).max()) if takes else 0.0
        audio.write(dest, song * (.98 / peak) if peak > .98 else song)
        return self._lyrics(data), bool(takes)
