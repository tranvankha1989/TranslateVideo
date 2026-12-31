"""Xếp hàng và chạy việc: viết kịch bản, vẽ truyện tranh, đọc thoại, dựng từng cảnh, ghép cả tập."""
import asyncio
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Optional
from uuid import uuid4

from app.core.config import BASE_DIR, export_file_to_custom_directory, logger
from app.schemas.film import AiRequest, FilmCharacter, FilmOutput, FilmProject, SceneMusic

from . import armory, arsenal, flow, joins, load, store, timing
from .draw import sample
from .draw.chain import Chain
from .draw.hosts import Stopped
from .engine import arms, props
from .engine.director import VIEW
from .frames import paint, plan
from .importer import MAX_TEXT, Importer, save_plan
from .store import FilmError, digest, project_dir, scene_dir
from .voices import FFMPEG, line_path, read_line
from .writer import Writer

KEEP_JOBS = 40


def logo_moves(seed: str, seconds: float) -> list[tuple[float, str]]:
    """Logo đổi góc ngẫu nhiên: [(giây bắt đầu, góc)]. Cùng seed thì ghép lại vẫn ra y như cũ."""
    rnd = random.Random(seed)
    moves = [(0.0, rnd.choice(("tl", "tr", "bl", "br")))]
    while (at := round(moves[-1][0] + rnd.uniform(8, 15), 2)) < seconds - 4:
        moves.append((at, rnd.choice([c for c in ("tl", "tr", "bl", "br") if c != moves[-1][1]])))
    return moves


def give_magic(project: FilmProject) -> None:
    """Hồ sơ tả là cầm gậy phép hay rìu mà kho cũ chỉ có gậy thường thì đổi sang đúng món."""
    for c in project.characters:
        kind = arms.find(c.appearance)
        if kind in (*arms.MAGIC, "great_axe") and c.weapon == "staff":
            armory.swap(project, {c.id: kind})


PROOF_LIMIT = 150.0  # giây


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, kind: str, project_id: str, episode_id: str, scene_ids: Optional[list[str]] = None):
        self.id, self.kind = uuid4().hex[:10], kind
        self.project_id, self.episode_id, self.scene_ids = project_id, episode_id, scene_ids or []
        self.status, self.label, self.progress, self.error = "queued", "Đang chờ tới lượt", 0.0, ""
        self.scene_id, self.result, self.created = "", None, time.time()
        self.drawn: dict[str, float] = {}  # vẽ truyện tranh: mỗi cảnh đã xong mấy phần
        self.cancel, self.procs = threading.Event(), []
        self.ask: Optional[dict] = None   # đang dừng lại chờ người dùng chọn
        self._answer, self._answered = "", threading.Event()

    def report(self, label: str, progress: float) -> None:
        self.label, self.progress = label, round(min(1, max(0, progress)), 3)

    def wait_answer(self, question: dict) -> str:
        """Hiện câu hỏi rồi đợi (gọi trong luồng phụ). Bấm dừng việc cũng là trả lời "stop"."""
        self._answered.clear()
        self.ask, label, self.label = question, self.label, "Chưa kết nối được máy vẽ, đang chờ bạn chọn"
        while not self._answered.wait(.3):
            if self.cancel.is_set():
                self._answer = "stop"
                break
        self.ask, self.label = None, label
        return self._answer

    def reply(self, answer: str) -> None:
        if self.ask:
            self._answer = answer
            self._answered.set()

    @property
    def active(self) -> bool:
        return self.status in ("queued", "running")

    def view(self) -> dict:
        return {k: getattr(self, k) for k in ("id", "kind", "project_id", "episode_id", "scene_ids", "scene_id", "status",
                                              "label", "progress", "drawn", "error", "result", "ask")}


class FilmManager:
    def __init__(self):
        self.jobs: dict[str, Job] = {}
        self._tasks: set[asyncio.Task] = set()
        self._locks: dict[str, asyncio.Lock] = {}
        self._moving: set[str] = set()

    # ── Hàng đợi ────────────────────────────────────────────────────────────
    def views(self, project_id: str = "") -> list[dict]:
        return [j.view() for j in self.jobs.values() if not project_id or j.project_id == project_id]

    def busy(self, episode_id: str, *kinds: str) -> Optional[Job]:
        return next((j for j in self.jobs.values() if j.active and j.episode_id == episode_id and j.kind in kinds), None)

    def stop(self, job_id: str) -> None:
        job = self.jobs.get(job_id)
        if job and job.active:
            job.cancel.set()
            job.label = "Đang dừng"
            for p in job.procs:
                p.kill()

    def stop_project(self, project_id: str) -> None:
        for j in list(self.jobs.values()):
            if j.project_id == project_id:
                self.stop(j.id)

    @contextmanager
    def moving(self, project_id: str):
        """Trong lúc chuyển thư mục không việc nào được chạy trên phim đó."""
        if any(j.active and j.project_id == project_id for j in self.jobs.values()):
            raise FilmError("Phim đang có việc chạy dở. Đợi xong hoặc bấm dừng rồi hãy chuyển thư mục nhé.")
        if project_id in self._moving:
            raise FilmError("Phim đang được chuyển thư mục rồi.")
        self._moving.add(project_id)
        try:
            yield
        finally:
            self._moving.discard(project_id)

    def _start(self, job: Job, lane: str, work) -> Job:
        if job.project_id in self._moving:
            raise FilmError("Phim đang được chuyển sang thư mục khác. Đợi xong đã nhé.")
        for old in [j for j in self.jobs.values() if not j.active][:-KEEP_JOBS]:
            self.jobs.pop(old.id, None)
        self.jobs[job.id] = job

        async def run():
            async with self._locks.setdefault(lane, asyncio.Lock()):
                try:
                    if job.cancel.is_set():
                        raise Cancelled
                    job.status = "running"
                    if job.kind in ("ai", "import"):  # chờ AI có thể lâu: bấm Dừng là dừng ngay, không đợi AI trả lời
                        task = asyncio.create_task(work(job))
                        try:
                            while not task.done():
                                if job.cancel.is_set():
                                    raise Cancelled
                                await asyncio.wait({task}, timeout=.3)
                            await task
                        finally:
                            task.cancel()
                    else:
                        await work(job)
                    if job.cancel.is_set():
                        raise Cancelled
                    job.status, job.progress = "done", 1.0
                except Cancelled:
                    job.status, job.label = "cancelled", "Đã dừng"
                except Exception as exc:
                    if job.cancel.is_set():
                        job.status, job.label = "cancelled", "Đã dừng"
                        return
                    known = isinstance(exc, FilmError) or hasattr(exc, "detail")
                    job.status, job.error = "error", str(getattr(exc, "detail", exc)) if known else f"Có lỗi khi xử lý: {exc}"
                    (logger.warning if known else logger.exception)(f"🎬 [Phim] {job.kind} lỗi: {exc}")

        task = asyncio.create_task(run())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return job

    # ── Biên kịch ───────────────────────────────────────────────────────────
    def start_ai(self, project_id: str, episode_id: str, req: AiRequest) -> Job:
        project = store.load(project_id)
        episode = store.episode_of(project, episode_id)
        if self.busy(episode_id, "ai"):
            raise FilmError("Biên kịch đang làm việc với tập này rồi. Đợi xong đã nhé.")
        if req.action == "write" and not project.characters:
            raise FilmError("Phim chưa có nhân vật nào. Hãy tạo nhân vật trước khi viết kịch bản.")
        if req.action != "write" and not episode.scenes:
            raise FilmError("Tập này chưa có phân cảnh nào.")
        if req.action in ("rewrite_scene", "rewrite_beat"):
            scene = store.scene_of(episode, req.scene_id or "")
            if not req.instruction.strip():
                raise FilmError("Hãy tả điều bạn muốn trước đã.")
            if (req.beat_id or req.action == "rewrite_beat") and not any(b.id == req.beat_id for b in scene.beats):
                raise FilmError("Khung này không còn trong cảnh. Hãy tải lại trang.")
        job = Job("ai", project_id, episode_id, [req.scene_id] if req.scene_id else [])

        async def work(job: Job):
            if req.action == "translate":
                await self._translate(job, project_id, episode_id, req.api_key)
                return
            writer = Writer(req.api_key, job.report)
            if req.action == "write":
                new = await writer.write(project, episode, req.instruction.strip(), req.minutes)
            elif req.action == "rewrite_scene":
                new = await writer.rewrite_scene(project, episode, req.scene_id, req.instruction.strip(), req.beat_id)
            elif req.action == "rewrite_beat":
                new = await writer.rewrite_beat(project, episode, req.scene_id, req.beat_id, req.instruction.strip())
            elif req.action in ("fix", "polish"):
                polish = req.action == "polish"
                job.report("Trau chuốt lời thoại" if polish else "Biên kịch đang sửa theo góp ý", .2)
                new = episode.model_copy(deep=True)
                draft = project.model_copy(deep=True)
                draft.episodes[project.episodes.index(episode)] = new
                await writer.improve(draft, new, .65, writer.polish if polish else None)
            elif req.action == "illustrate":
                job.report("Đang chọn hình cho lời kể và cách xuất hiện", .3)
                new = episode.model_copy(deep=True)
                await writer.illustrate(project, new)
            elif req.action == "extend":
                new = episode.model_copy(deep=True)
                new.minutes = req.minutes
                draft = project.model_copy(deep=True)
                draft.episodes[project.episodes.index(episode)] = new
                await writer.lengthen(draft, new, req.minutes)
                if new.scenes == episode.scenes:
                    raise FilmError("AI chưa viết thêm được gì. Bấm lại lần nữa, hoặc viết thêm ý vào ô ý tưởng.")
            elif req.action == "proof":
                new = await self._proof(job, writer, project, episode)
            elif req.action == "review":
                job.report("Người kiểm duyệt đang đọc", .3)
                new = await writer.review(project, episode)
            else:
                job.result = await writer.wrap_up(project, episode)
                return
            if job.cancel.is_set():
                raise Cancelled

            def put(p: FilmProject):
                e = store.episode_of(p, episode_id)
                if req.action in ("illustrate", "extend"):
                    e.scenes, e.minutes = new.scenes, new.minutes
                    if req.action == "illustrate":
                        give_magic(p)
                elif req.action in ("write", "fix", "polish"):
                    e.title, e.idea, e.summary, e.scenes, e.review = new.title, new.idea, new.summary, new.scenes, new.review
                    e.minutes = new.minutes
                elif req.action == "review":
                    e.review = new
                elif req.action == "proof":
                    e.proof = new
                else:
                    e.scenes[e.scenes.index(store.scene_of(e, req.scene_id))] = new

            store.change(project_id, put)

        return self._start(job, f"ai-{episode_id}", work)

    @staticmethod
    async def _proof(job: Job, writer: Writer, project: FilmProject, episode):
        """Soát lời có báo đã chờ bao lâu, và không chờ Google quá PROOF_LIMIT giây."""
        task, begun = asyncio.create_task(writer.proof(project, episode)), time.monotonic()
        try:
            while not task.done():
                past = time.monotonic() - begun
                if past > PROOF_LIMIT:
                    raise FilmError("Máy chủ Gemini của Google đang quá tải nên chưa soát được. Đợi vài phút rồi bấm Soát lại.")
                job.report(f"Đang soát lời thoại, đã {past:.0f} giây" + (". Máy chủ Google đang bận, app vẫn đang thử" if past > 30 else ""), .1 + .8 * past / PROOF_LIMIT)
                await asyncio.wait({task}, timeout=.5)
            return task.result()
        finally:
            task.cancel()

    def start_import(self, project_id: str, text: str, minutes: float, mode: str, use_headings: bool, api_key: Optional[str]) -> Job:
        """Đọc kịch bản dài và chia thành từng tập; kết quả chờ người dùng xem lại."""
        project = store.load(project_id)
        if any(j.active and j.kind == "import" and j.project_id == project_id for j in self.jobs.values()):
            raise FilmError("Đang đọc một file kịch bản cho phim này rồi. Đợi xong đã nhé.")
        text = text.strip()
        if len(text) < 200:
            raise FilmError("Kịch bản quá ngắn để chia tập. Hãy tạo một tập rồi gõ thẳng vào ô ý tưởng.")
        if len(text) > MAX_TEXT:
            size, most = (f"{n:,}".replace(",", ".") for n in (len(text), MAX_TEXT))
            raise FilmError(f"Kịch bản dài {size} ký tự, app nhận tối đa {most} mỗi lần. Hãy tách file rồi nhập từng phần.")
        job = Job("import", project_id, "")
        writer = Writer(api_key, job.report)

        async def work(job: Job):
            plan = await Importer(writer._ask, job.report, job.cancel.is_set).plan(project, text, minutes, mode, use_headings)
            if job.cancel.is_set():
                raise Cancelled
            save_plan(project_id, plan)

        return self._start(job, f"import-{project_id}", work)

    # ── Tiến trình vẽ ───────────────────────────────────────────────────────
    def _worker(self, job: Optional[Job], spec: dict, work_dir: Path, part: Optional[int] = None, on_line=None) -> None:
        """Chạy một tiến trình vẽ tới khi xong (gọi trong luồng phụ)."""
        spec = arsenal.resolve(spec)
        path = work_dir / f"viec-{spec['kind']}.json"
        if part in (None, 0):
            path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        code = f"import sys; sys.path.insert(0, {str(BASE_DIR)!r}); from app.services.film.engine.worker import main; main()"
        cmd = [sys.executable, "-c", code, str(path)] + ([str(part)] if part is not None else [])
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                             creationflags=load.QUIET, cwd=str(BASE_DIR), env={**os.environ, "OPENBLAS_NUM_THREADS": "2", "PYTHONUTF8": "1", "FILM_TALL": "1" if spec.get("tall") else "0"})
        if job:
            job.procs.append(p)
            if job.cancel.is_set():
                p.kill()
        tail: list[str] = []
        for line in p.stdout:
            line = line.strip()
            if on_line:
                on_line(line)
            if not line.startswith(("FRAME", "PANEL", "FX")):
                tail = (tail + [line])[-12:]
        p.wait()
        if job:
            job.procs.remove(p)
            if job.cancel.is_set():
                raise Cancelled
        if p.returncode:
            logger.error("🎬 [Phim] Tiến trình vẽ lỗi:\n" + "\n".join(tail))
            raise RuntimeError(tail[-1] if tail else "tiến trình vẽ dừng đột ngột")

    def _spec(self, project: FilmProject, episode, scene, weapons: dict, **more) -> dict:
        cast = set(store.cast_ids(scene, weapons))
        weapons = {k: v for k, v in weapons.items() if k not in (store.OLD, store.UNHEALED)}
        names = {c.name: c.id for c in project.characters}
        sitting = flow.seated(scene.context, names)
        told = bool(props.EMBER.search(props.norm(" ".join([s.context + " " + " ".join(b.text for b in s.beats) for s in episode.scenes]))))
        return {"scene": scene.model_dump() | {"seated": sitting, "held": props.held(scene.context, names), "ember": told, "finale": store.finale(episode)}, "characters": [c.model_dump() for c in store.people_at(project, project.episodes.index(episode) + 1) if c.id in cast],
                "weapons": weapons, "files_dir": str(store.files_dir(project.id)), "cache_dir": str(store.CACHE_DIR),
                "ffmpeg": FFMPEG, "subtitles": store.sub_of(episode, scene) if scene else episode.subtitles, "sub_size": episode.sub_size, "sub_pos": episode.sub_pos, "tall": project.aspect == "portrait", "genre": project.genre, **more}

    @staticmethod
    def _fresh(folder: Path) -> Path:
        tmp = folder.with_name(folder.name + ".tam")
        if not store.wipe(tmp):  # thư mục dở của lần trước còn bị giữ: làm ở chỗ khác, dọn sau
            tmp = folder.with_name(f"{folder.name}-{uuid4().hex[:6]}.tam")
        tmp.mkdir(parents=True)
        return tmp

    @staticmethod
    def _publish(tmp: Path, folder: Path) -> None:
        """Đưa thư mục vừa làm xong vào chỗ chính thức rồi bỏ các bản cũ cùng loại."""
        store.swap_in(tmp, folder)
        kind = folder.name.split("-")[0]
        for old in folder.parent.glob(f"{kind}-*"):
            if old != folder:
                store.wipe(old)

    def character_preview(self, project_id: str, character: FilmCharacter, form: str = "", act: bool = False) -> str:
        files = store.files_dir(project_id)
        partner = None
        if act:  # người đỡ chiêu là người trong phim: phe kia trước, không có ai thì chính hình của nhân vật
            others = [c for c in store.load(project_id).characters if c.id != character.id]
            partner = next((c for c in others if store.is_foe(c.role) != store.is_foe(character.role)), next(iter(others), None))
        key = digest(store.ENGINE_VERSION, character.look.model_dump(), character.weapon, form, act, partner.look.model_dump() if partner else None)
        name = "xem.webp" if act else "xem.jpg"
        out = files / name.replace("xem", f"xem_{key}")
        if not out.is_file():
            store.CACHE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = files / f"tam_{uuid4().hex[:8]}"  # hai yêu cầu cùng lúc không giẫm lên nhau
            tmp.mkdir(exist_ok=True)
            try:
                self._worker(None, {"kind": "skill" if act else "character", "character": character.model_dump(), "partner": partner.model_dump() if partner else None, "form": form, "files_dir": str(files),
                                    "cache_dir": str(store.CACHE_DIR), "ffmpeg": FFMPEG, "out": str(tmp / name)}, tmp)
                os.replace(tmp / name, out)
            finally:
                store.wipe(tmp)
            for old in sorted(files.glob("xem_*"), key=lambda f: f.stat().st_mtime)[:-40]:
                old.unlink(missing_ok=True)
        return store.url(out)

    def start_draw_sample(self, project_id: str, character_id: str) -> Job:
        """Vẽ thử một hình qua đúng đường sẽ dùng khi vẽ phim."""
        project = store.load(project_id)
        person = next((c for c in project.characters if c.id == character_id), None)
        if person is None:
            raise FilmError("Không tìm thấy nhân vật này nữa. Hãy tải lại trang.")
        if any(j.active and j.kind == "draw" for j in self.jobs.values()):
            raise FilmError("Đang vẽ thử một hình rồi. Đợi xong đã nhé.")
        files = store.files_dir(project_id)
        todo = {person.id: sample.request(files, person, random.randrange(2 ** 31))}

        async def work(job: Job):
            failed: list[str] = []

            def done(_name: str, image: bytes, host: str) -> None:
                for old in files.glob("ve_thu_*.png"):
                    old.unlink(missing_ok=True)
                out = files / f"ve_thu_{job.id}.png"
                out.write_bytes(image)
                job.result = {"url": store.url(out), "host": host, "seconds": round(time.time() - begun)}

            def report(label: str) -> None:
                nonlocal begun
                job.report(label, .1)
                begun = time.time()

            begun = time.time()
            chain = Chain(report, job.wait_answer, job.cancel.is_set, on_open=lambda label: job.report(f"Đang vẽ trên {label}", .3))
            try:
                await asyncio.to_thread(chain.run, todo, done, lambda _n, why: failed.append(why))
            except Stopped:
                raise Cancelled from None
            if failed:
                raise FilmError(f"Chưa vẽ được: {failed[0]}")

        return self._start(Job("draw", project_id, ""), "draw", work)

    def prepare_place(self, project_id: str, name: str) -> None:
        """Dựng chiều sâu cho tranh bối cảnh vừa thả vào. Hỏng thì thôi, lúc dựng cảnh app tự làm lại."""
        image, tmp = store.files_dir(project_id) / name, store.CACHE_DIR / f"viec_{uuid4().hex[:8]}"
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            self._worker(None, {"kind": "place", "image": str(image), "cache_dir": str(store.CACHE_DIR)}, tmp)
        except (RuntimeError, OSError) as exc:
            logger.warning(f"🎬 [Phim] Chưa dựng được chiều sâu cho {name}: {exc}")
        finally:
            store.wipe(tmp)

    # ── Truyện tranh ────────────────────────────────────────────────────────
    def start_panels(self, project_id: str, episode_id: str) -> Optional[Job]:
        store.episode_of(store.load(project_id), episode_id)
        running = self.busy(episode_id, "panels")
        if running:  # việc đang chạy tự đọc lại kịch bản mới nhất sau mỗi cảnh
            return running
        if not self._missing_panels(project_id, episode_id):
            return None

        async def work(job: Job):
            tried: set[Path] = set()
            while True:
                missing = [m for m in self._missing_panels(project_id, episode_id) if m[-1] not in tried]
                if not missing:
                    return
                total = max(len(missing) + len(tried), 1)
                batch = missing[:1 if self._drawing_film() else 2]  # đang dựng phim thì vẽ tranh từ từ
                job.report(f"Đang vẽ truyện tranh ({len(tried) + 1}/{total} cảnh)", len(tried) / total)
                tried.update(m[-1] for m in batch)
                await asyncio.gather(*(asyncio.to_thread(self._draw_panels, job, *m) for m in batch))
                if job.cancel.is_set():
                    raise Cancelled

        return self._start(Job("panels", project_id, episode_id), "panels", work)

    def _drawing_film(self) -> bool:
        return any(j.status == "running" and j.kind in ("render", "join") for j in self.jobs.values())

    @staticmethod
    def _missing_panels(project_id, episode_id):
        project = store.load(project_id)
        episode = store.episode_of(project, episode_id)
        weapons, out = store.start_weapons(project, episode_id), []
        for s in [] if episode.painted else episode.scenes:
            folder = store.panels_dir(project, s, weapons[s.id])
            if s.beats and not store.pictured(folder, s):
                out.append((project, episode, s, weapons[s.id], folder))
        return out

    def reuse_panels(self, project_id: str, episode_id: str) -> None:
        """Cảnh chỉ đổi thứ tự các khung lời kể có hình riêng thì lấy lại hình cũ ngay, không phải vẽ."""
        for project, _, scene, weapons, folder in self._missing_panels(project_id, episode_id):
            old = store.drawn_pictures(project, scene, weapons)
            if len(old) < len(scene.beats):
                continue
            tmp = folder.with_name(f"{folder.name}.{uuid4().hex[:6]}")
            try:
                tmp.mkdir()
                self._keep(tmp, old, store.picture_keys(project, scene, weapons))
                (tmp / "panels.json").write_text(json.dumps({b: heads for b, (_, heads) in old.items()}), encoding="utf-8")
                os.replace(tmp, folder)
            except OSError as exc:  # việc vẽ đang chạy vừa dọn mất hình cũ: cứ để nó vẽ lại
                logger.warning(f"🎬 [Phim] Không dùng lại được hình cũ: {exc}")
                store.wipe(tmp)

    @staticmethod
    def _keep(tmp: Path, old: dict, keys: dict) -> None:
        for file, _ in old.values():
            shutil.copy2(file, tmp / file.name)
        (tmp / "keys.json").write_text(json.dumps(keys), encoding="utf-8")

    def _draw_panels(self, job, project, episode, scene, weapons, folder):
        store.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp, old = self._fresh(folder), store.drawn_pictures(project, scene, weapons)
        done = set(old)
        job.drawn[scene.id] = 0.0

        def on_line(line):
            if line.startswith("PANEL"):
                done.add(line)
                job.drawn[scene.id] = round(min(1, len(done) / len(scene.beats)), 3)

        try:
            self._keep(tmp, old, store.picture_keys(project, scene, weapons))
            self._worker(job, self._spec(project, episode, scene, weapons, kind="stills", out_dir=str(tmp), keep={b: heads for b, (_, heads) in old.items()}), tmp, on_line=on_line)
            self._publish(tmp, folder)
        finally:
            store.wipe(tmp)

    # ── Khung hình do máy vẽ AI ─────────────────────────────────────────────
    def start_frames(self, project_id: str, episode_id: str, scene_ids: list[str], again: str = "") -> Optional[Job]:
        """Vẽ các khung còn thiếu của những cảnh này. again: mã khung người dùng muốn vẽ lại một hình khác."""
        project = store.load(project_id)
        episode = store.episode_of(project, episode_id)
        if not episode.painted:
            raise FilmError("Tập này đang dựng theo cách cũ. Hãy bật vẽ bằng AI ở đầu trang.")
        if self.busy(episode_id, "frames"):
            raise FilmError("Đang vẽ các khung của tập này rồi. Đợi xong hoặc bấm Dừng đã nhé.")
        if again:
            def put(p: FilmProject):
                e = store.episode_of(p, episode_id)
                e.redraw[again] = e.redraw.get(again, 0) + 1

            store.change(project_id, put)
        wanted = [s.id for s in episode.scenes if not scene_ids or s.id in scene_ids]
        if not any(paint.missing(project_id, shots) for sid, shots in self._shots(project_id, episode_id).items() if sid in wanted):
            return None

        async def work(job: Job):
            await self._paint(job, project_id, episode_id, wanted, lambda a: a)

        return self._start(Job("frames", project_id, episode_id, wanted), "frames", work)

    @staticmethod
    def _shots(project_id: str, episode_id: str) -> dict[str, list[dict]]:
        project = store.load(project_id)
        episode = store.episode_of(project, episode_id)
        weapons = store.start_weapons(project, episode_id)
        return {s.id: plan.scene(project, episode, s, weapons[s.id]) for s in episode.scenes if s.beats}

    async def _paint(self, job: Job, project_id: str, episode_id: str, scene_ids: list[str], span, name: str = "") -> None:
        by_scene = {sid: shots for sid, shots in self._shots(project_id, episode_id).items() if sid in scene_ids}
        for sid, shots in by_scene.items():
            job.drawn[sid] = store.painted_part(project_id, shots)
        begun, first = time.monotonic(), []

        def count(done: int, total: int, key: str) -> None:
            if key:
                first.append(time.monotonic())
            left = ""
            if len(first) > 2:
                minutes = (first[-1] - first[0]) / (len(first) - 1) * (total - done) / 60
                left = f", còn khoảng {minutes:.0f} phút" if minutes >= 1.5 else ", sắp xong"
            job.report(f"{name}Đang vẽ khung hình {min(done + 1, total)}/{total}{left}", span(done / max(1, total)))
            for sid, shots in by_scene.items():
                if any(s.get("key") == key for s in shots):
                    job.drawn[sid] = store.painted_part(project_id, shots)

        make = lambda: Chain(lambda label: job.report(label, job.progress), job.wait_answer, job.cancel.is_set)
        try:
            failed = await asyncio.to_thread(paint.draw, project_id, [s for shots in by_scene.values() for s in shots], make, count)
        except Stopped:
            raise Cancelled from None
        logger.info(f"🎬 [Phim] Vẽ khung xong sau {time.monotonic() - begun:.0f} giây, {len(failed)} hình hỏng")
        if failed:
            raise FilmError(f"Còn {len(failed)} hình chưa vẽ được: {failed[0]}")

    # ── Dựng video ──────────────────────────────────────────────────────────
    def start_render(self, project_id: str, episode_id: str, scene_ids: list[str], api_key: Optional[str] = None) -> Job:
        project = store.load(project_id)
        episode = store.episode_of(project, episode_id)
        states = {s["id"]: s for s in store.scene_states(project, episode)}
        ids = scene_ids or [k for k, s in states.items() if not s["video_url"]]
        if not ids:
            raise FilmError("Mọi cảnh đều đã dựng xong.")
        for k in ids:
            store.scene_of(episode, k)
            if not states[k]["approved"]:
                raise FilmError("Có cảnh chưa được duyệt. Hãy xem truyện tranh và bấm Duyệt trước khi dựng video.")
        if self.busy(episode_id, "render", "join"):
            raise FilmError("Tập này đang được dựng rồi.")

        async def work(job: Job):
            await self._translate(job, project_id, episode_id, api_key, ids)
            for n, sid in enumerate(ids):
                span = lambda a, n=n: (n + a) / len(ids)
                job.scene_id = sid
                await self._render_scene(job, project_id, episode_id, sid, f"Cảnh {n + 1}/{len(ids)}", span)

        return self._start(Job("render", project_id, episode_id, ids), "render", work)

    async def _translate(self, job: Job, project_id: str, episode_id: str, api_key: Optional[str], ids: Optional[list[str]] = None):
        """Dịch những câu còn thiếu phụ đề tiếng Anh; câu người dùng đã sửa thì giữ nguyên."""
        project = store.load(project_id)
        episode = store.episode_of(project, episode_id)
        if not (episode.subtitles and episode.sub_lang == "en"):
            return
        missing = store.untranslated(episode, ids)
        if not missing:
            return
        job.report("Đang dịch phụ đề sang tiếng Anh", 0)
        found = await Writer(api_key, job.report).translate(project, episode, missing)
        if job.cancel.is_set():
            raise Cancelled

        def put(p: FilmProject):
            e = store.episode_of(p, episode_id)
            e.english = found | {k: v for k, v in e.english.items() if v.strip()}

        store.change(project_id, put)

    async def _render_scene(self, job, project_id, episode_id, scene_id, name, span):
        project = store.load(project_id)  # đọc lại lúc tới lượt, phòng khi vừa sửa
        episode = store.episode_of(project, episode_id)
        scene = next((s for s in episode.scenes if s.id == scene_id), None)
        if scene is None:
            return
        weapons = store.start_weapons(project, episode_id)[scene_id]
        folder = scene_dir(project_id, scene_id) / f"phim-{store.video_hash(project, episode, scene, weapons)}"
        if (folder / "scene.mp4").is_file():
            return
        voices, people, lines = {}, {c.id for c in project.characters}, store.lines(project, scene)
        if any(b.type == "say" and b.who not in people for b in store.spoken(scene)) or any(voice is None for _, _, voice, *_ in lines):
            raise FilmError("Có câu thoại chưa chọn người nói.")
        for k, (key, text, voice, emotion, take) in enumerate(lines):
            job.report(f"{name}: đọc thoại {k + 1}/{len(lines)}", span(.25 * k / len(lines)))
            voices[key] = str(await asyncio.to_thread(read_line, project_id, text, voice, emotion, take))
            if job.cancel.is_set():
                raise Cancelled
        spec = self._spec(project, episode, scene, weapons, voices=voices)
        if episode.painted:
            await self._paint(job, project_id, episode_id, [scene_id], lambda a: span(.25 + .5 * a), f"{name}: ")
            shots = plan.scene(project, episode, scene, weapons)
            spec["shots"] = paint.staged(project_id, shots)
            await self._film(job, spec, folder, name, lambda a: span(.75 + .25 * a))
            return
        await self._film(job, spec, folder, name, lambda a: span(.25 + .75 * a))

    async def _film(self, job, spec, folder: Path, name: str, span):
        """Dựng một cảnh (hoặc thẻ tên tập): tiếng + các đoạn hình chạy song song rồi nối."""
        store.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = self._fresh(folder)
        parts = 1 if "shots" in spec else await asyncio.to_thread(load.parts)
        spec = {**spec, "out_dir": str(tmp), "parts": parts}
        count = {"total": 0, "done": 0}
        magic = {"total": 0, "done": 0}

        def on_line(line):
            if line.startswith("TOTAL "):
                count["total"] = int(line.split()[1])
            elif line.startswith("TOTAL3D"):
                magic["total"] = int(line.split()[1])
            elif line == "FX":
                magic["done"] += 1
                job.report(f"{name}: vẽ hiệu ứng 3D {min(magic['done'], magic['total'])}/{magic['total']}", span(0))
                return
            elif line == "FRAME":
                count["done"] += 1
            if count["total"]:
                job.report(f"{name}: vẽ hình {min(count['done'], count['total'])}/{count['total']}", span(.96 * count["done"] / count["total"]))

        try:
            job.report(f"{name}: chuẩn bị bối cảnh", span(0))
            if "shots" in spec:
                await asyncio.to_thread(self._worker, job, {**spec, "kind": "painted"}, tmp, None, on_line)
                await asyncio.to_thread(self._finish, tmp, folder, 1)
                return
            # Tiếng chạy trước một mình để bối cảnh được cất vào đĩa, tránh 6 tiến trình cùng vẽ lại một nền
            await asyncio.to_thread(self._worker, job, {**spec, "kind": "audio"}, tmp, None, on_line)
            if any(b.get("type") in ("special", "train", "pet") for b in (spec.get("scene") or {}).get("beats") or []):
                try:
                    await asyncio.to_thread(self._worker, job, {**spec, "kind": "fx"}, tmp, None, on_line)
                except RuntimeError as exc:  # thiếu lớp 3D thì cảnh dùng hiệu ứng phẳng, không bỏ dở cả tập
                    logger.warning(f"🎬 [Phim] Không vẽ được hiệu ứng 3D: {exc}")
            (tmp / "viec-part.json").write_text(json.dumps({**spec, "kind": "part"}, ensure_ascii=False), encoding="utf-8")
            await self._all(*(asyncio.to_thread(self._worker, job, {**spec, "kind": "part"}, tmp, k, on_line) for k in range(parts)))
            await asyncio.to_thread(self._finish, tmp, folder, parts)
        finally:
            store.wipe(tmp)

    def _finish(self, tmp: Path, folder: Path, parts: int) -> None:
        self._mux_scene(tmp, parts)
        for f in [*tmp.glob("part*.mp4"), *tmp.glob("viec-*.json"), *tmp.glob("fx*"), tmp / "list.txt", tmp / "preview.wav"]:
            f.unlink(missing_ok=True)
        self._publish(tmp, folder)

    @staticmethod
    async def _all(*tasks):
        """Đợi hết mọi việc rồi mới báo lỗi, để không xoá thư mục khi còn tiến trình đang ghi."""
        for r in await asyncio.gather(*tasks, return_exceptions=True):
            if isinstance(r, BaseException):
                raise r

    @staticmethod
    def _ffmpeg(*args, cwd: Optional[Path] = None) -> str:
        done = subprocess.run([FFMPEG, "-y", "-hide_banner", *map(str, args)], capture_output=True, creationflags=load.QUIET, cwd=cwd)
        log = done.stderr.decode("utf-8", "replace")
        if done.returncode:
            raise RuntimeError("ffmpeg: " + log[-400:])
        return log

    def _mux_scene(self, tmp: Path, parts: int):
        (tmp / "list.txt").write_text("".join(f"file 'part{k}.mp4'\n" for k in range(parts)), encoding="utf-8")
        self._ffmpeg("-f", "concat", "-safe", "0", "-i", tmp / "list.txt", "-i", tmp / "preview.wav", "-c:v", "copy",
                     "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp / "scene.mp4")

    # ── Ghép cả tập ─────────────────────────────────────────────────────────
    def start_join(self, project_id: str, episode_id: str) -> Job:
        project = store.load(project_id)
        episode = store.episode_of(project, episode_id)
        states = store.scene_states(project, episode)
        if not states:
            raise FilmError("Tập này chưa có phân cảnh nào.")
        if any(not s["video_url"] for s in states):
            raise FilmError("Còn cảnh chưa dựng video. Dựng đủ các cảnh rồi mới ghép được.")
        if any(not s["approved"] for s in states):
            raise FilmError("Còn cảnh chưa được duyệt.")
        if self.busy(episode_id, "render", "join"):
            raise FilmError("Tập này đang được dựng rồi.")

        async def work(job: Job):
            weapons = store.start_weapons(project, episode_id)
            number, final = project.episodes.index(episode) + 1, store.episode_hash(project, episode)
            scenes = [(s, store.video_dir(project, episode, s, weapons[s.id])) for s in episode.scenes]
            folders = [(folder, s) for s, folder in scenes]
            if episode.title_card:
                title = {"title": project.name, "subtitle": f"Tập {number}" + (f": {name}" if (name := re.sub(r"^\s*tập\s*\d+\s*[:.–-]*\s*", "", episode.title, flags=re.I)) else "")}
                folder = scene_dir(project_id, f"the_{episode_id}") / f"phim-{digest(store.ENGINE_VERSION, title, *store.shape(project))}"
                if not (folder / "scene.mp4").is_file():
                    await self._film(job, {"card": title, "ffmpeg": FFMPEG, "tall": project.aspect == "portrait"}, folder, "Thẻ tên tập", lambda a: .5 * a)
                folders.insert(0, (folder, episode.scenes[0]))
            last = None
            if project.outro:
                last = scene_dir(project_id, "loi_moi") / f"phim-{digest(store.ENGINE_VERSION, *store.outro_key(project), *store.shape(project))}"
                if not (last / "scene.mp4").is_file():
                    o, voices = project.outro, {}
                    if o.voiced and o.text.strip():
                        job.report("Đọc lời mời cuối phim", 0)
                        voices["loi"] = str(await asyncio.to_thread(read_line, project_id, o.text.strip(), project.narrator, "normal", 0))
                    await self._film(job, {"outro": {"title": o.title, "text": o.text.strip()}, "voices": voices, "ffmpeg": FFMPEG, "tall": project.aspect == "portrait"},
                                     last, "Lời mời cuối phim", lambda a: .5 * a)
            hows = ["none"] * (len(folders) - len(scenes) + 1)  # thẻ tên tập và cảnh đầu tự sáng dần từ đen
            for k, (a, b) in enumerate(zip(episode.scenes, episode.scenes[1:])):
                how = joins.how(a, b)
                if episode.painted and how == "bridge":  # mỗi cảnh đã mở bằng hình toàn cảnh nơi mới, không cần đoạn trời đất chuyển dần
                    how = "dissolve"
                hows.append("dissolve" if how == "bridge" else how)
                if how != "bridge":
                    continue
                sky = joins.spec(a, b, tuple(weapons[s.id].get(VIEW, 0) for s in (a, b)))
                folder = scene_dir(project_id, f"noi_{b.id}") / f"phim-{digest(store.ENGINE_VERSION, joins.VERSION, sky, *store.shape(project))}"
                if not (folder / "scene.mp4").is_file():
                    await self._film(job, {"bridge": sky, "ffmpeg": FFMPEG, "tall": project.aspect == "portrait", "genre": project.genre, "cache_dir": str(store.CACHE_DIR),
                                           "files_dir": str(store.files_dir(project_id))}, folder, "Đoạn chuyển cảnh", lambda a, k=k: .5 * (k + a) / len(scenes))
                folders.insert(len(hows) - 1, (folder, b))
                hows.append("dissolve")
            if episode.soft_end:
                end, before = episode.scenes[-1], scenes[-1][1]
                spec = {"seconds": timing.closing_seconds(episode.end_text), "text": episode.end_text.strip()}
                more = {"shots": [], "closing": {**spec, "after": str(before / "scene.mp4")}} if episode.painted else {"closing": spec}
                folder = scene_dir(project_id, f"ket_{episode_id}") / f"phim-{digest(store.ENGINE_VERSION, store.CLOSING_VERSION, before.name, spec, *store.shape(project))}"
                if not (folder / "scene.mp4").is_file():
                    voices = {key: str(await asyncio.to_thread(read_line, project_id, *rest)) for key, *rest in store.lines(project, end)}
                    await self._film(job, self._spec(project, episode, end, weapons[end.id], voices=voices, **more), folder, "Đoạn khép tập", lambda a: .5 * a)
                folders.append((folder, end))
                now = store.video_hash(project, episode, end, weapons[end.id])
                hows.append("none" if before.name == f"phim-{now}" else "dissolve")  # cảnh dựng bằng cách vẽ cũ thì hoà hình cho khỏi giật
            if last:  # chuyện đã hết, hình tối hẳn rồi mới tới lời mời
                folders.append((last, episode.scenes[-1]))
                hows.append("black")
            for k, (s, folder) in enumerate(scenes):
                job.report("Tìm cao trào để đặt nhạc", .5 + .05 * k / len(scenes))
                await asyncio.to_thread(self._find_cues, job, project, episode, s, weapons[s.id], folder)
            job.report("Ghép nhạc nền", .55)
            work_dir = self._fresh(project_dir(project_id) / f"ghep-{episode_id}")
            try:
                items = [{**self._audio_part(project_id, f, s), "closing": f.parent.name.startswith("ket_")} for f, s in folders]
                await asyncio.to_thread(self._worker, job, {"kind": "join", "scenes": items, "out": str(work_dir / "mix.wav")}, work_dir)
                job.report("Nối các cảnh", .85)
                name = f"tap{number}_{final[:8]}.mp4"
                clips = [{"mp4": str(f / "scene.mp4"), "frames": i["frames"], "how": how, "closing": i["closing"]} for (f, _), i, how in zip(folders, items, hows)]
                await asyncio.to_thread(self._worker, job, {"kind": "splice", "clips": clips, "out_dir": str(work_dir), "ffmpeg": FFMPEG}, work_dir)
                await asyncio.to_thread(self._mux_episode, work_dir, sum(i["frames"] for i in items) / 30)
                if project.logo:
                    job.report("Gắn logo", .9)
                    await asyncio.to_thread(self._stamp, job, work_dir, project, episode_id, sum(i["frames"] for i in items) / 30)
                os.replace(work_dir / "tap.mp4", project_dir(project_id) / name)
            finally:
                store.wipe(work_dir)

            def put(p: FilmProject):
                e = store.episode_of(p, episode_id)
                old = e.output.file if e.output else ""
                e.output = FilmOutput(file=name, content_hash=final, seconds=round(sum(i["frames"] for i in items) / 30, 1),
                                      created_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
                if old and old != name:
                    with suppress(OSError):  # bản cũ đang mở xem thì để đó, bản mới vẫn dùng được
                        (project_dir(project_id) / Path(old).name).unlink(missing_ok=True)

            store.change(project_id, put)
            label = re.sub(r'[\\/:*?"<>|]+', " ", f"{project.name} - Tap {number}").strip()
            await asyncio.to_thread(export_file_to_custom_directory, project_dir(project_id) / name, "films", f"{label}.mp4")

        return self._start(Job("join", project_id, episode_id), "render", work)

    def _find_cues(self, job, project, episode, scene, weapons, folder: Path):
        """Cảnh dựng từ bản cũ chưa có mốc nhạc: tính bù. Không tính được thì nhạc chạy đều như trước."""
        if episode.painted or (folder / "cues.json").is_file() or not scene.music_follow:
            return
        voices = {key: str(line_path(project.id, text, voice, *rest)) for key, text, voice, *rest in store.lines(project, scene) if voice}
        if folder.name != f"phim-{store.video_hash(project, episode, scene, weapons)}":  # cảnh dựng từ bản cũ chưa có câu đọc dòng chữ
            voices.pop("caption", None)
        if not all(Path(v).is_file() for v in voices.values()):
            return
        tmp = self._fresh(folder.with_name(f"moc-{uuid4().hex[:8]}"))
        try:
            self._worker(job, self._spec(project, episode, scene, weapons, kind="cues", voices=voices, out=str(tmp / "cues.json")), tmp)
            os.replace(tmp / "cues.json", folder / "cues.json")
        except (RuntimeError, OSError) as exc:
            logger.warning(f"🎬 [Phim] Không tính được mốc nhạc của cảnh {scene.id}: {exc}")
        finally:
            store.wipe(tmp)

    @staticmethod
    def _audio_part(project_id: str, folder: Path, music: SceneMusic) -> dict:
        frames = json.loads((folder / "info.json").read_text(encoding="utf-8"))["frames"]
        cues = json.loads((folder / "cues.json").read_text(encoding="utf-8")) if (folder / "cues.json").is_file() else None
        if cues and cues["frames"] != frames:
            cues = None
        part = {"wav": str(folder / "scene.wav"), "duck": str(folder / "duck.npy"), "frames": frames, "cues": cues, **store.music_of(music)}
        if music.music_file:
            part["music_file"] = str(store.files_dir(project_id) / music.music_file)
        return part

    def scene_with_music(self, project_id: str, episode_id: str, scene_id: str, music: SceneMusic) -> str:
        """Bản xem thử của một cảnh đã dựng, có nhạc nền như khi ghép cả tập (gọi trong luồng phụ)."""
        project = store.load(project_id)
        episode = store.episode_of(project, episode_id)
        scene, weapons = store.scene_of(episode, scene_id), store.start_weapons(project, episode_id)[scene_id]
        folder = store.video_dir(project, episode, scene, weapons)
        if not (folder / "scene.mp4").is_file():
            raise FilmError("Cảnh này chưa dựng video. Dựng xong mới nghe cùng nhạc được.")
        out = folder / f"nhac-{digest(store.MUSIC_VERSION, store.music_of(music))}.mp4"
        if not out.is_file():
            self._find_cues(None, project, episode, scene.model_copy(update={"music_follow": music.music_follow}), weapons, folder)
            tmp = self._fresh(folder.with_name(f"nghe-{uuid4().hex[:8]}"))
            try:
                item = self._audio_part(project_id, folder, music)
                self._worker(None, {"kind": "join", "scenes": [item], "out": str(tmp / "mix.wav")}, tmp)
                # Ghi rõ độ dài: phần tiếng xem thử trong scene.mp4 có thể dài hơn hình vài mili giây
                (tmp / "list.txt").write_text(joins.concat_line(folder / "scene.mp4", item["frames"]), encoding="utf-8")
                self._mux_episode(tmp)
                os.replace(tmp / "tap.mp4", out)
            finally:
                store.wipe(tmp)
            for old in sorted(folder.glob("nhac-*.mp4"), key=lambda f: f.stat().st_mtime)[:-3]:
                old.unlink(missing_ok=True)
        return store.url(out)

    def _mux_episode(self, d: Path, fade_at: float = 0):
        """Nối các đoạn trong list.txt với mix.wav. fade_at: cả tập dài bao nhiêu giây, để tiếng nhỏ dần ở cuối."""
        log = self._ffmpeg("-i", d / "mix.wav", "-af", "loudnorm=I=-15:TP=-2:LRA=14:print_format=json", "-f", "null", "-")
        gain = max(-12.0, min(14.0, -15 - float(json.loads(log[log.rindex("{"):log.rindex("}") + 1])["input_i"])))
        self._ffmpeg("-f", "concat", "-safe", "0", "-i", d / "list.txt", "-i", d / "mix.wav", "-map", "0:v", "-map", "1:a",
                     "-c:v", "copy", "-af", (f"afade=t=out:st={fade_at - 1:.3f}:d=1," if fade_at > 2 else "") + f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.72:level=false,aresample=44100",
                     "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart", d / "tap.mp4")

    def _stamp(self, job: Job, d: Path, project: FilmProject, episode_id: str, seconds: float):
        """In logo bản quyền lên cả tập, hình được nén lại một lần, tiếng giữ nguyên."""
        logo = project.logo
        image = store.files_dir(project.id) / logo.file
        if not image.is_file():
            raise FilmError("Không thấy file logo. Hãy tải logo lên lại ở trang phim.")
        w, h = (1080, 1920) if project.aspect == "portrait" else (1920, 1080)
        gap, size = round(w * .03), round(w * logo.size / 100)
        x = gap if logo.corner in ("tl", "bl") else f"W-w-{gap}"
        y = gap if logo.corner in ("tl", "tr") else f"H-h-{gap}"
        fit = f"[1:v]scale={size}:{round(h * .3)}:force_original_aspect_ratio=decrease:flags=lanczos,format=rgba"
        moves = logo_moves(f"{project.id}{episode_id}{logo.file}", seconds) if logo.corner == "random" else []
        if moves:
            ends = [t for t, _ in moves[1:]] + [seconds + 9]
            on = {side: "+".join(f"gte(t,{a})*lt(t,{b})" for (a, c), b in zip(moves, ends) if side in c) or "0" for side in "rb"}
            x, y = f"'{gap}+(W-w-{2 * gap})*({on['r']})'", f"'{gap}+(H-h-{2 * gap})*({on['b']})'"
            # Mờ dần trong nửa giây, đổi góc lúc đã tắt hẳn, rồi hiện dần
            fades = [f"{t + k / 30:.3f} colorchannelmixer aa {logo.opacity * min(1, abs(k) / 15):.3f};" for t, _ in moves[1:] for k in range(-15, 16)]
            (d / "logo.txt").write_text("\n".join(fades) or "0 colorchannelmixer aa " + f"{logo.opacity:.3f};", encoding="utf-8")
            graph = (f"{fit},loop=loop=-1:size=1,setpts=N/30/TB,sendcmd=f=logo.txt,colorchannelmixer=aa={logo.opacity:.2f}[l];"
                     f"[0:v][l]overlay=x={x}:y={y}:shortest=1:format=auto,format=yuv420p[v]")
        else:
            graph = f"{fit},colorchannelmixer=aa={logo.opacity:.2f}[l];[0:v][l]overlay={x}:{y}:format=auto,format=yuv420p[v]"
        self._ffmpeg("-i", d / "tap.mp4", "-i", image, "-filter_complex", graph, "-map", "[v]", "-map", "0:a", "-c:v", "libx264",
                     "-preset", "veryfast", "-crf", "18", "-c:a", "copy", "-movflags", "+faststart", d / "logo.mp4", cwd=d)
        if job.cancel.is_set():
            raise Cancelled
        os.replace(d / "logo.mp4", d / "tap.mp4")


film_manager = FilmManager()
