"""
app/routers/music.py
────────────────────
API Tạo nhạc AI (YuE2 trên Kaggle worker, Gemini viết lời).
"""
import os
import re
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.routers.settings.env_helper import update_env_file
from app.schemas.music import (
    ComposeSheetRequest,
    ReadSheetRequest,
    ReadSheetResponse,
    RenderSheetRequest,
    SheetView,
    SongSheet,
    SaveSingerFromTrackRequest,
    GenerateMusicRequest,
    GenerateMusicResponse,
    LyricsProgress,
    ModalSetupRequest,
    ModalSetupStatus,
    MusicOptionsResponse,
    MusicSettingsResponse,
    MusicTrack,
    MusicTrackListResponse,
    MusicWorkerGpu,
    MusicWorkerHealth,
    SingerVoice,
    SingLineRequest,
    SongLinesResponse,
    TestMusicWorkerRequest,
    UpdateLineRequest,
    UpdateMusicSettingsRequest,
    UpdateMusicTrackRequest,
    WriteLyricsRequest,
    WriteLyricsResponse,
)
from app.services.music.lyrics_writer import PROGRESS, LyricsError, stop_lyrics, write_lyrics
from app.services.music.sheet import SheetError, reword, transpose
from app.services.music.sheet_writer import compose, read_images, split_chords, view
from app.services.film.draw.hosts import remember
from app.services.music.modal_setup import ModalSetupError, modal_setup
from app.services.music.music_manager import MUSIC_DIR, music_manager
from app.services.music.singer_service import (
    create_singer_from_track,
    delete_singer,
    get_singer,
    list_singers,
)
from app.services.music.song_audio import SongAudioError
from app.services.music.song_lines import LineError
from app.services.music.style_builder import get_options
from app.services.music.worker_client import (
    MusicWorkerClient,
    WorkerError,
    get_notebook_url,
    get_worker_key,
    get_worker_url,
    normalize_worker_url,
)

router = APIRouter(prefix="/api/music", tags=["Music"])


KAGGLE_LINK = re.compile(r"^https://(www\.)?kaggle\.com/", re.I)


def _mask(secret: str) -> str:
    if not secret:
        return ""
    return f"••••{secret[-2:]}" if len(secret) > 4 else "••••"


def _settings() -> MusicSettingsResponse:
    key = get_worker_key()
    return MusicSettingsResponse(
        worker_url=get_worker_url(),
        worker_key_set=bool(key),
        worker_key_hint=_mask(key),
        gemini_key_set=bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_AI_STUDIO_API_KEY") or "").strip()),
        notebook_url=get_notebook_url(),
    )


_last_gpu: dict[str, str] = {}  # địa chỉ worker -> tên card đã thấy gần nhất


async def _health(client: MusicWorkerClient) -> MusicWorkerHealth:
    result = await _read_health(client)
    if client.configured:
        name = next((g.name for g in result.gpus if g.name), None)
        if name:
            _last_gpu[client.base_url] = name
        result.host = client.host
        result.gpu_name = name or _last_gpu.get(client.base_url)
    return result


async def _read_health(client: MusicWorkerClient) -> MusicWorkerHealth:
    if not client.configured:
        return MusicWorkerHealth(ok=False, configured=False,
                                 error="Chưa nhập địa chỉ worker tạo nhạc.")
    try:
        data = await client.health()
        auth_ok = await client.check_auth()
    except WorkerError as exc:
        return MusicWorkerHealth(ok=False, configured=True, error=str(exc))
    queue = data.get("queue") or {}
    ready = int(data.get("ready_gpus") or 0)
    error: Optional[str] = None
    if not auth_ok:
        error = "Sai mật khẩu worker. Kiểm tra lại MUSIC_WORKER_KEY (Secret trên Kaggle, Modal hoặc Space Hugging Face)."
    elif any(isinstance(g, dict) and g.get("state") == "drawing" for g in data.get("gpus") or []):
        ready = ready or 1  # đang vẽ phim: vẫn nhận bài hát, máy sẽ nhường một card
    elif ready == 0:
        error = "Worker đang nạp model, chờ thêm vài phút."
    return MusicWorkerHealth(
        ok=auth_ok and ready > 0,
        configured=True,
        auth_ok=auth_ok,
        latency_ms=data.get("latency_ms"),
        ready_gpus=ready,
        gpus=[MusicWorkerGpu(**g) for g in data.get("gpus") or [] if isinstance(g, dict) and "index" in g],
        queued=int(queue.get("queued") or 0),
        running=int(queue.get("running") or 0),
        idle_shutdown_in_seconds=data.get("idle_shutdown_in_seconds"),
        uptime_seconds=data.get("uptime_seconds"),
        version=data.get("version"),
        error=error,
        voice_clone_state=(data.get("voice_clone") or {}).get("state"),
        voice_clone_error=(data.get("voice_clone") or {}).get("error"),
    )


def _track_or_404(track_id: str) -> None:
    if music_manager.get(track_id) is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài hát.")


# ── Tùy chọn & cài đặt ──────────────────────────────────────────────────────
@router.get("/options", response_model=MusicOptionsResponse)
async def music_options():
    return get_options()


@router.get("/settings", response_model=MusicSettingsResponse)
async def music_settings():
    return _settings()


@router.post("/settings", response_model=MusicSettingsResponse)
async def update_music_settings(body: UpdateMusicSettingsRequest):
    updates = {"MUSIC_WORKER_URL": normalize_worker_url(body.worker_url)}
    if body.worker_key is not None:
        key = body.worker_key.strip()
        if any(c in key for c in "\r\n"):
            raise HTTPException(status_code=400, detail="Mật khẩu worker không hợp lệ.")
        updates["MUSIC_WORKER_KEY"] = key
    if body.notebook_url is not None:
        link = body.notebook_url.strip()
        # Dán thiếu https:// (hoặc dán http://) thì tự sửa thành https://
        if link:
            link = re.sub(r"^https?://", "", link, flags=re.I).lstrip("/")
            link = f"https://{link}"
        # Chỉ nhận link Kaggle: app sẽ mở link này trong trình duyệt
        if link and (not KAGGLE_LINK.match(link) or any(c.isspace() for c in link)):
            raise HTTPException(status_code=400, detail="Link notebook phải là link Kaggle, ví dụ kaggle.com/code/ten-ban/ten-notebook")
        updates["MUSIC_NOTEBOOK_URL"] = link
    update_env_file(remember(updates))
    return _settings()


@router.post("/worker/test", response_model=MusicWorkerHealth)
async def test_music_worker(body: TestMusicWorkerRequest):
    """Thử kết nối với địa chỉ/mật khẩu đang nhập (chưa lưu). Bỏ trống = dùng giá trị đã lưu."""
    url = body.worker_url if body.worker_url is not None else None
    key = body.worker_key if body.worker_key is not None else None
    return await _health(MusicWorkerClient(base_url=url, key=key))


@router.get("/worker/health", response_model=MusicWorkerHealth)
async def music_worker_health(force: bool = False):
    client = MusicWorkerClient()
    # Mọi request tới Modal đều bật máy GPU và dời giờ tự tắt (tốn tiền). Trang Tạo nhạc hỏi trạng thái định kỳ,
    # nên khi không có bài đang tạo thì trả lời ngay tại đây; chỉ gọi thật khi người dùng chủ động kiểm tra (force).
    if client.is_modal and not force and not music_manager.has_active():
        return MusicWorkerHealth(ok=True, configured=True, on_demand=True, host=client.host,
                                 gpu_name=_last_gpu.get(client.base_url))
    return await _health(client)


def _save_film_modal(got: dict[str, str]) -> None:
    """Cài Modal từ trang Làm phim: chỉ để dành cho phần vẽ, máy tạo nhạc đang chọn giữ nguyên (trừ khi chính nó cũng là Modal)."""
    music = MusicWorkerClient()
    if music.configured and not music.is_modal:
        got = {"DRAW_MODAL_URL": got["MUSIC_WORKER_URL"], "DRAW_MODAL_KEY": got["MUSIC_WORKER_KEY"]}
        update_env_file(got)
    else:
        update_env_file(remember(got))


# ── Tạo máy chủ trên Modal ──────────────────────────────────────────────────
@router.get("/modal/setup", response_model=ModalSetupStatus)
async def modal_setup_status():
    return modal_setup.status()


@router.post("/modal/setup", response_model=ModalSetupStatus)
async def modal_setup_start(body: ModalSetupRequest):
    # Cài lại sẽ thay máy đang chạy -> bài đang tạo dở sẽ mất
    if music_manager.has_active():
        raise HTTPException(status_code=409, detail="Đang có bài hát tạo dở. Chờ bài xong rồi hãy tạo máy chủ mới.")
    try:
        return modal_setup.start(body.name, body.password, body.gpu, save=_save_film_modal if body.for_film else lambda got: update_env_file(remember(got)))
    except ModalSetupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/modal/setup/cancel", response_model=ModalSetupStatus)
async def modal_setup_cancel():
    return modal_setup.cancel()


@router.post("/modal/logout", response_model=ModalSetupStatus)
async def modal_logout():
    """Quên tài khoản Modal đã đăng nhập trong app (máy chủ trên Modal vẫn giữ nguyên)."""
    try:
        return modal_setup.logout()
    except ModalSetupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


# ── Viết lời ────────────────────────────────────────────────────────────────
@router.post("/lyrics", response_model=WriteLyricsResponse)
async def music_write_lyrics(body: WriteLyricsRequest):
    try:
        return await write_lyrics(body.idea, body.length, body.style, split_chords(body.draft_lyrics)[0], body.api_key,
                                  careful=body.careful, job_id=body.job_id)
    except LyricsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/lyrics/progress/{job_id}", response_model=LyricsProgress)
async def music_lyrics_progress(job_id: str):
    return LyricsProgress(**PROGRESS.get(job_id, {}))


@router.post("/lyrics/stop/{job_id}")
async def music_stop_lyrics(job_id: str):
    return {"ok": stop_lyrics(job_id)}


# ── Bản nhạc: hợp âm, giai điệu ─────────────────────────────────────────────
@router.post("/sheet/compose", response_model=SheetView)
async def music_compose_sheet(body: ComposeSheetRequest):
    """AI phổ nhạc cho lời; lời có sẵn hợp âm trong ngoặc vuông thì giữ đúng hợp âm đó."""
    try:
        return await compose(body)
    except LyricsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/sheet/read", response_model=ReadSheetResponse)
async def music_read_sheet(body: ReadSheetRequest):
    """Đọc ảnh tờ nhạc thành lời, hợp âm và nốt."""
    try:
        return await read_images(body.images, body.mime, body.api_key)
    except LyricsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/sheet/render", response_model=SheetView)
async def music_render_sheet(body: RenderSheetRequest):
    """Vẽ lại sau khi sửa hợp âm, tốc độ, đổi giọng hoặc thay chữ."""
    sheet = body.sheet
    if body.lyrics is not None:
        try:
            sheet = reword(sheet, split_chords(body.lyrics)[0])
        except SheetError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return view(transpose(sheet, body.transpose) if body.transpose else sheet)


# ── Bài hát ─────────────────────────────────────────────────────────────────
@router.post("/generate", response_model=GenerateMusicResponse)
async def music_generate(body: GenerateMusicRequest):
    body.lyrics = split_chords(body.lyrics)[0]  # hợp âm viết trong lời không phải chữ để hát
    if body.sheet and body.sheet.lyrics.strip() != body.lyrics.strip():
        raise HTTPException(status_code=400, detail="Lời đã đổi so với bản nhạc. Hãy soạn lại giai điệu hoặc bỏ bản nhạc.")
    if "[" not in body.lyrics:
        raise HTTPException(status_code=400,
                            detail="Lời bài hát cần có nhãn đoạn như [Verse], [Chorus].")
    singer = None
    if body.singer_id:
        singer = get_singer(body.singer_id)
        if singer is None:
            raise HTTPException(status_code=400, detail="Không tìm thấy giọng hát clone đã chọn (có thể đã bị xóa).")
    try:
        tracks = await music_manager.generate(body, singer=singer)
    except WorkerError as exc:
        raise HTTPException(status_code=409 if exc.status == 409 else 503, detail=str(exc)) from exc
    return GenerateMusicResponse(tracks=tracks)


@router.get("/tracks/{track_id}/sheet", response_model=SongSheet)
async def music_track_sheet(track_id: str):
    _track_or_404(track_id)
    sheet = music_manager.get(track_id).get("sheet")
    if not sheet:
        raise HTTPException(status_code=404, detail="Bài này không có bản nhạc soạn sẵn.")
    return sheet


@router.get("/singers", response_model=list[SingerVoice])
async def singers():
    """Giọng hát clone (tạo ở trang Clone giọng, loại Giọng hát)."""
    return list_singers()


@router.delete("/singers/{singer_id}")
async def remove_singer(singer_id: str):
    delete_singer(singer_id)
    return {"ok": True}


@router.post("/tracks/{track_id}/singer", response_model=SingerVoice)
async def music_save_track_singer(track_id: str, body: SaveSingerFromTrackRequest):
    """Lưu giọng ca sĩ của bài đã tạo làm giọng hát clone (tách nhạc nền trên máy này, 1–3 phút)."""
    _track_or_404(track_id)
    track = music_manager.get(track_id) or {}
    if track.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Bài chưa tạo xong nên chưa lấy được giọng hát.")
    key = "original_file" if body.variant == "original" else "audio_file"
    name = track.get(key)
    if not name:
        raise HTTPException(status_code=404, detail="Bài này không có bản giọng đã chọn.")
    return await create_singer_from_track(MUSIC_DIR / name, body.name, body.gender)


@router.get("/tracks", response_model=MusicTrackListResponse)
async def music_tracks():
    return MusicTrackListResponse(tracks=music_manager.list_tracks())


@router.patch("/tracks/{track_id}", response_model=MusicTrack)
async def music_update_track(track_id: str, body: UpdateMusicTrackRequest):
    _track_or_404(track_id)
    return music_manager.update(track_id, body.title, body.favorite)


# ── Duyệt từng câu ──────────────────────────────────────────────────────────
@router.get("/tracks/{track_id}/lines", response_model=SongLinesResponse)
async def music_lines(track_id: str):
    _track_or_404(track_id)
    try:
        return music_manager.lines.view(track_id)
    except LineError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/tracks/{track_id}/lines/{n}", response_model=SongLinesResponse)
def music_update_line(track_id: str, n: int, body: UpdateLineRequest):
    _track_or_404(track_id)
    try:
        music_manager.lines.update(track_id, n, body.chosen, body.ok, body.start, body.end)
        return music_manager.lines.view(track_id)
    except LineError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tracks/{track_id}/lines/approve", response_model=SongLinesResponse)
def music_approve_lines(track_id: str):
    _track_or_404(track_id)
    try:
        music_manager.lines.approve_all(track_id)
        return music_manager.lines.view(track_id)
    except LineError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tracks/{track_id}/lines/{n}/sing", response_model=SongLinesResponse)
async def music_sing_line(track_id: str, n: int, body: SingLineRequest):
    _track_or_404(track_id)
    try:
        await music_manager.lines.sing(music_manager.get(track_id), n, body.text, body.count)
        return music_manager.lines.view(track_id)
    except LineError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except WorkerError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/tracks/{track_id}/lines/{n}/cancel", response_model=SongLinesResponse)
async def music_cancel_line(track_id: str, n: int):
    _track_or_404(track_id)
    await music_manager.lines.cancel(track_id, n)
    return music_manager.lines.view(track_id)


@router.post("/tracks/{track_id}/publish", response_model=MusicTrack)
async def music_publish(track_id: str):
    """Ghép giọng đã duyệt với nhạc nền thành bài hoàn chỉnh."""
    _track_or_404(track_id)
    try:
        return await music_manager.publish(track_id)
    except (LineError, SongAudioError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tracks/{track_id}/cancel", response_model=MusicTrack)
async def music_cancel_track(track_id: str):
    _track_or_404(track_id)
    try:
        return await music_manager.cancel(track_id)
    except WorkerError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.delete("/tracks/{track_id}")
async def music_delete_track(track_id: str):
    _track_or_404(track_id)
    await music_manager.delete(track_id)
    return {"ok": True}
