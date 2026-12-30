"""
app/routers/film.py
───────────────────
API Làm phim người que theo dự án: nhân vật, kịch bản, truyện tranh, dựng từng cảnh, ghép tập.
"""
import asyncio
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse

from app.services import gemini_keys
from app.schemas.film import (
    HideWeaponsRequest,
    AiRequest,
    ApproveRequest,
    CharacterDraftsRequest,
    CharacterPreviewRequest,
    CreateEpisodeRequest,
    CreateFilmRequest,
    FilmCharacter,
    FilmEpisode,
    FilmProject,
    FilmVoice,
    FolderRequest,
    ImportApplyRequest,
    ReadLineRequest,
    PicturesRequest,
    PosesRequest,
    ReadScriptRequest,
    SaveVoicesRequest,
    SaveWeaponsRequest,
    SceneIdsRequest,
    SceneMusic,
    ScriptFormRequest,
    ProofApplyRequest,
    UpdateEpisodeRequest,
    UpdateFilmRequest,
    VoiceSuggestRequest,
    WeaponSuggestRequest,
    new_id,
)
from app.services.film import armory, arsenal, casting, folders, importer, pictures, places, profiles, script_form, songs, store
from app.services.film.engine import angles, fitting, sheet, weather
from app.services.film.engine.deep import file_name as deep_file
from app.services.film.engine.puppet import DEFAULT_JOINTS, save_clean_png
from app.services.film.manager import film_manager
from app.services.film.sample import sample_project
from app.services.film.store import FilmError
from app.routers.settings.env_helper import update_env_file
from app.services.film.draw import hosts as draw_hosts
from app.services.film.draw import local as draw_local
from app.services.film.voices import default_voices, read_line
from app.services.music.worker_client import normalize_worker_url
from app.services.film.writer import Writer
from app.services.folder_dialog import pick_folder

router = APIRouter(prefix="/api/film", tags=["Film"])
MAX_IMAGE = 15 * 1024 * 1024
MAX_SONG = 80 * 1024 * 1024
MAX_SCRIPT = 5 * 1024 * 1024
MEDIA = {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".wav", ".ogg"}


@contextmanager
def friendly():
    try:
        yield
    except FilmError as exc:
        raise HTTPException(status_code=404 if "Không tìm thấy" in str(exc) else 400, detail=str(exc)) from exc


def _card(p: FilmProject) -> dict:
    """Thông tin gọn cho danh sách dự án."""
    cover = None
    for e in p.episodes:
        for s in e.scenes:
            cover = cover or next(iter(sorted(store.scene_dir(p.id, s.id).glob("tranh-*/*.jpg"))), None)
    return {"id": p.id, "name": p.name, "story": p.story, "updated_at": p.updated_at, "characters": len(p.characters),
            "episodes": len(p.episodes), "finished": sum(folders.finished(p, e) for e in p.episodes), "cover_url": store.url(cover) if cover else None,
            "progress": folders.progress(p)["text"], **_place(p.id)}


def _place(pid: str) -> dict:
    """Phim nằm ở đâu. missing: người dùng đã chọn thư mục mà giờ không thấy (rút ổ đĩa, dời thư mục)."""
    folder = store.project_dir(pid)
    return {"folder": str(folder), "own_folder": bool(store.placed(pid)), "missing": not (folder / "project.json").is_file()}


def _overview(p: FilmProject) -> dict:
    """Trang của một dự án: mọi thứ trừ chi tiết từng cảnh."""
    episodes = []
    for e in p.episodes:
        states = store.scene_states(p, e)
        out = e.output and (store.project_dir(p.id) / e.output.file)
        episodes.append({"id": e.id, "title": e.title, "idea": e.idea, "summary": e.summary, "scenes": len(e.scenes),
                         "approved": sum(s["approved"] for s in states), "rendered": sum(bool(s["video_url"]) for s in states),
                         "has_source": bool(e.source.strip()), "minutes": e.minutes,
                         "output_url": store.url(out) if out and out.is_file() else None})
    seen = {c.id: [k + 1 for k, e in enumerate(p.episodes) if any(c.id in store.cast_ids(s) for s in e.scenes)] for c in p.characters}
    return {**p.model_dump(exclude={"episodes"}), "episodes": episodes, "seen": seen, "progress": folders.progress(p)["text"], **_place(p.id)}


# ── Dự án ───────────────────────────────────────────────────────────────────
@router.get("/projects")
def list_films():
    cards = [_card(p) for p in store.list_projects()]
    seen = {c["id"] for c in cards}
    lost = [{"id": k, "name": v["name"] or "Phim", "story": "", "updated_at": "", "characters": 0, "episodes": 0, "finished": 0, "cover_url": None,
             "progress": "Không tìm thấy thư mục của phim", **_place(k), "missing": True} for k, v in store.places().items() if k not in seen]
    return cards + lost


@router.post("/folders/pick")
def choose_folder(req: FolderRequest):
    """Mở hộp chọn thư mục của Windows."""
    try:
        return {"folder": pick_folder("Chọn thư mục cho phim", req.folder if os.path.isdir(req.folder) else "")}
    except (OSError, subprocess.SubprocessError) as exc:
        raise HTTPException(500, "Không mở được hộp chọn thư mục. Bạn dán đường dẫn vào ô giúp nhé.") from exc


@router.post("/folders/inspect")
def inspect_folder(req: FolderRequest):
    """Xem trong thư mục có phim nào, mỗi phim làm tới đâu. Chưa thêm gì vào app."""
    with friendly():
        out = []
        for folder, p in folders.find(req.folder):
            state = folders.status_in_list(folder, p)
            with store.looking(p.id, folder):
                view = _overview(p)
                out.append({**_card(p), "folder": str(folder), "state": state,
                            "list": [{k: e[k] for k in ("title", "scenes", "approved", "rendered", "has_source")} | {"finished": bool(e["output_url"])} for e in view["episodes"]]})
    return {"films": out}


@router.post("/folders/open")
def open_folder(req: FolderRequest):
    """Thêm một phim có sẵn trong thư mục vào danh sách."""
    with friendly():
        return _overview(store.load(folders.open_film(req.folder)))


@router.get("/files/{pid}/{name:path}", include_in_schema=False)
def film_file(pid: str, name: str):
    """Tranh, video, giọng đọc của phim, dù phim nằm ở thư mục nào."""
    with friendly():
        root = store.project_dir(pid)
    path = Path(os.path.abspath(root / name))
    if not path.is_relative_to(root) or path.suffix.lower() not in MEDIA or not path.is_file():
        raise HTTPException(404, "Không tìm thấy file.")
    return FileResponse(path)


@router.get("/sounds/{name}", include_in_schema=False)
def film_sound(name: str):
    """Nghe thử một tiếng động hay tiếng nền, đúng như sẽ nghe trong phim."""
    from app.services.film.engine import mixer, noises

    if name not in noises.NAMES and name.removeprefix("bed_") not in noises.BEDS:
        raise HTTPException(404, "Không có tiếng này.")
    out = store.CACHE_DIR / f"tieng_{name}.wav"
    if not out.is_file():
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(f"{out.stem}.{new_id('t')}.wav")
        mixer.sample(name, tmp)
        os.replace(tmp, out)
    return FileResponse(out)


@router.post("/projects")
def create_film(req: CreateFilmRequest):
    male, _ = default_voices()
    if req.sample:
        project = sample_project(male)
    else:
        if not req.name.strip():
            raise HTTPException(400, "Hãy đặt tên cho phim.")
        project = FilmProject(name=req.name.strip(), story=req.story, narrator=FilmVoice(voice_id=male))
    project.aspect, project.genre, project.voice_mode = req.aspect, req.genre, req.voice_mode
    if req.narrator and req.narrator.voice_id:
        project.narrator = req.narrator
    with friendly():
        if req.folder.strip():
            store.place(project.id, folders.new_place(project, req.folder), project.name)
        try:
            return _overview(store.save(project))
        except OSError as exc:
            store.place(project.id, None)
            raise FilmError(f"Không ghi được vào thư mục đã chọn: {exc}") from exc


@router.get("/projects/{pid}")
def get_film(pid: str):
    with friendly():
        return _overview(store.load(pid))


@router.put("/projects/{pid}")
def update_film(pid: str, req: UpdateFilmRequest):
    def put(p: FilmProject):
        for k in req.model_fields_set:
            if getattr(req, k) is not None or k in ("logo", "outro"):
                setattr(p, k, getattr(req, k))

    with friendly():
        return _overview(store.change(pid, put))


@router.delete("/projects/{pid}")
def delete_film(pid: str, keep: bool = False):
    """keep: chỉ bỏ khỏi danh sách, giữ nguyên file trong thư mục người dùng chọn."""
    with friendly():
        film_manager.stop_project(pid)
        folders.delete(pid, keep)
    return {"ok": True}


@router.post("/projects/{pid}/move")
def move_film(pid: str, req: FolderRequest):
    """Chuyển phim sang thư mục khác; để trống là về chỗ mặc định."""
    with friendly():
        with film_manager.moving(pid):
            folders.move(pid, req.folder)
        return _overview(store.load(pid))


@router.post("/projects/{pid}/show")
def show_folder(pid: str):
    """Mở thư mục của phim trong File Explorer."""
    with friendly():
        store.load(pid)
        folder = store.project_dir(pid)
    if sys.platform == "win32":
        os.startfile(folder)
    return {"folder": str(folder)}


# ── Nhân vật ────────────────────────────────────────────────────────────────
@router.put("/projects/{pid}/characters")
def save_character(pid: str, character: FilmCharacter):
    """Thêm mới hoặc cập nhật (theo id). Chưa có giọng thì chọn giúp."""
    voices = [] if character.voice.voice_id else casting.catalog()

    def put(p: FilmProject):
        k = next((k for k, c in enumerate(p.characters) if c.id == character.id), None)
        if k is not None:
            p.characters[k] = character
        elif len(p.characters) >= 60:
            raise FilmError("Mỗi phim tối đa 60 nhân vật.")
        else:
            p.characters.append(character)
        if voices:
            casting.fill_missing(p, voices)

    with friendly():
        return _overview(store.change(pid, put))


@router.post("/projects/{pid}/characters/read")
async def read_characters(pid: str, file: Optional[UploadFile] = File(None), text: str = Form(""), api_key: str = Form("")):
    """Đọc hồ sơ nhân vật từ file hoặc chữ dán vào, chưa lưu gì."""
    with friendly():
        store.load(pid)
        if file:
            data = await file.read(MAX_SCRIPT + 1)
            if len(data) > MAX_SCRIPT:
                raise FilmError("File lớn quá 5 MB.")
            text = importer.decode(data)
        drafts = await profiles.read(text, lambda: Writer(api_key or None, lambda *_: None))
    return {"characters": [d.model_dump() for d in drafts]}


@router.post("/projects/{pid}/characters/import")
def import_characters(pid: str, req: CharacterDraftsRequest):
    """Thêm nhân vật mới và điền vào nhân vật trùng tên."""
    with friendly():
        return _overview(profiles.apply(pid, req.characters))


@router.post("/projects/{pid}/voices/suggest")
def suggest_voices(pid: str, req: VoiceSuggestRequest):
    """Đề xuất giọng, chưa lưu gì. Người đã tự chọn giọng thì giữ, trừ khi người dùng bảo đổi."""
    with friendly():
        p = store.load(pid)
    voices = casting.catalog()
    if req.character:
        p.characters = [c for c in p.characters if c.id != req.character.id] + [req.character]
        rows = casting.suggest(p, {req.character.id}, voices)
        own: set[str] = set()
    else:
        defaults = default_voices()
        own = {c.id for c in p.characters if casting.is_own(c, p, defaults)}
        rows = casting.suggest(p, {c.id for c in p.characters} - own, voices)
        for c in p.characters:  # vẫn đưa sẵn đề xuất cho người đã tự chọn, phòng khi muốn đổi
            if c.id in own:
                others = [v for k, (v, _) in rows.items() if k != c.id] + [o.voice for o in p.characters if o.id in own and o.id not in rows and o.id != c.id]
                rows[c.id] = casting.choose(c, others, p.narrator.voice_id, voices)
    return {"voices": [{"id": c.id, "voice": rows[c.id][0].model_dump(), "why": rows[c.id][1], "own": c.id in own} for c in p.characters if c.id in rows]}


@router.put("/projects/{pid}/voices")
def save_voices(pid: str, req: SaveVoicesRequest):
    """Lưu các giọng app đề xuất mà người dùng đã đồng ý."""
    new = {v.id: v.voice for v in req.voices}

    def put(p: FilmProject):
        for c in p.characters:
            if c.id in new:
                c.voice, c.own_voice = new[c.id], False

    with friendly():
        return _overview(store.change(pid, put))


@router.post("/projects/{pid}/weapons/suggest")
async def suggest_weapons(pid: str, req: WeaponSuggestRequest):
    """AI chọn vũ khí hợp từng người, chưa lưu gì."""
    with friendly():
        return {"weapons": await armory.suggest(store.load(pid), Writer(req.api_key or None, lambda *_: None))}


@router.put("/projects/{pid}/weapons")
def save_weapons(pid: str, req: SaveWeaponsRequest):
    with friendly():
        return _overview(store.change(pid, lambda p: armory.swap(p, {w.id: w.weapon for w in req.weapons})))


@router.post("/projects/{pid}/pictures")
def suggest_pictures(pid: str, req: PicturesRequest):
    """Chọn hình minh hoạ theo chữ trong câu kể, không cần AI."""
    with friendly():
        return {"pics": pictures.guess(req.text, store.load(pid)), "related": pictures.related(req.text)}


@router.delete("/projects/{pid}/characters/{cid}")
def delete_character(pid: str, cid: str):
    def put(p: FilmProject):
        used = [k + 1 for k, e in enumerate(p.episodes) if any(cid in store.cast_ids(s) for s in e.scenes)]
        if used:
            raise FilmError(f"Nhân vật này đang có trong tập {', '.join(map(str, used))} nên chưa xoá được.")
        p.characters = [c for c in p.characters if c.id != cid]

    with friendly():
        return _overview(store.change(pid, put))


@router.post("/projects/{pid}/character-preview")
async def preview_character(pid: str, req: CharacterPreviewRequest):
    with friendly():
        store.load(pid)
        try:
            return {"url": await asyncio.to_thread(film_manager.character_preview, pid, req.character, req.form, req.act)}
        except RuntimeError as exc:
            raise HTTPException(500, f"Không vẽ được nhân vật: {exc}") from exc


@router.post("/projects/{pid}/poses")
async def preview_poses(pid: str, req: PosesRequest):
    """Vẽ nhân vật ở vài tư thế theo các khớp đang kéo, kèm các khớp app thật sự dùng."""
    with friendly():
        store.load(pid)
        image = store.files_dir(pid) / req.image
    if not image.is_file():
        raise HTTPException(404, "Không thấy hình nhân vật.")
    joints = {k: v for k, v in req.joints.items() if k in DEFAULT_JOINTS}
    cape = tuple(int(req.cape[i:i + 2], 16) for i in (5, 3, 1)) if req.cape else None
    try:
        return await asyncio.to_thread(fitting.poses, image, joints, cape)
    except Exception as exc:
        raise HTTPException(400, "Các chấm đang đặt chưa vẽ được. Hãy kéo chúng về đúng tay chân trên hình.") from exc


@router.get("/joints")
def default_joints():
    return DEFAULT_JOINTS


@router.post("/projects/{pid}/images")
async def upload_image(pid: str, kind: Literal["head", "body", "icon", "logo", "background", "thing"] = Form(...), keep: bool = Form(False), file: UploadFile = File(...)):
    """Hình khuôn mặt / hình vẽ toàn thân / biểu tượng kỹ năng, logo (tự bỏ nền, keep = giữ nền) hoặc ảnh bối cảnh."""
    data = await file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        raise HTTPException(400, "Hình lớn quá 15 MB.")
    with friendly():
        store.load(pid)
        folder = store.files_dir(pid)

    def work():
        name = f"{new_id({'head': 'mat', 'body': 'nguoi', 'icon': 'bieutuong', 'logo': 'logo', 'background': 'nen', 'thing': 'trieuhoi'}[kind])}"
        if kind == "thing":
            piece = sheet.single(data)
            (folder / f"{name}.png").write_bytes(sheet.encode(piece))
            return f"{name}.png", piece.shape[1], piece.shape[0]
        if kind != "background":
            w, h = save_clean_png(data, folder / f"{name}.png", keep)
            return f"{name}.png", w, h
        import cv2
        import numpy as np

        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Không đọc được hình. Hãy dùng file JPG hoặc PNG.")
        k = min(1, 3000 / max(img.shape[:2]))
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img
        (folder / f"{name}.jpg").write_bytes(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tobytes())
        return f"{name}.jpg", img.shape[1], img.shape[0]

    try:
        name, w, h = await asyncio.to_thread(work)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"file": name, "width": w, "height": h}


@router.get("/projects/{pid}/places")
def film_places(pid: str):
    """Các bối cảnh của phim, nơi nào đã có tranh, kèm câu lệnh vẽ từng bức."""
    with friendly():
        return {"places": places.table(store.load(pid))}


@router.post("/projects/{pid}/places/{place_id}/image")
async def put_place_image(pid: str, place_id: str, hour: Literal["any", "day", "dusk", "night"] = Form(...), file: UploadFile = File(...)):
    """Thả tranh của một nơi vào: mọi cảnh ở đó dùng ngay."""
    data = await file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        raise HTTPException(400, "Hình lớn quá 15 MB.")
    with friendly():
        place = places.find(store.load(pid), place_id)
        if place is None:
            raise FilmError("Không tìm thấy nơi này trong phim.")
        folder = store.files_dir(pid)

    def work():
        import cv2
        import numpy as np

        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Không đọc được hình. Hãy dùng file JPG hoặc PNG.")
        if min(img.shape[:2]) < 500:
            raise ValueError("Hình này nhỏ quá nên lên phim sẽ mờ. Hãy tải bản gốc từ Gemini (nút tải xuống trên hình), đừng chụp màn hình.")
        k = min(1, 3072 / max(img.shape[:2]))
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img
        name = deep_file(None if hour == "any" else hour, place.inside, new_id(place_id.lower()))
        (folder / name).write_bytes(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 94])[1].tobytes())
        film_manager.prepare_place(pid, name)
        return name

    try:
        name = await asyncio.to_thread(work)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return _set_place(pid, place_id, hour, name)


@router.delete("/projects/{pid}/places/{place_id}/image")
def drop_place_image(pid: str, place_id: str, hour: Literal["any", "day", "dusk", "night"]):
    return _set_place(pid, place_id, hour, None)


def _set_place(pid: str, place_id: str, hour: str, name):
    def put(p: FilmProject):
        for e in p.episodes:
            store.note_pictures(p, e)
        places.put_image(p, place_id, hour, name)
        if not p.places:  # vừa bỏ bức cuối cùng: trả các cảnh về nền có sẵn
            places.sync(p)

    with friendly():
        return {"places": places.table(store.change(pid, put))}


@router.post("/projects/{pid}/sheet")
async def cut_sheet(pid: str, file: UploadFile = File(...)):
    """Cắt tấm hình AI vẽ thành dáng đứng (mảnh đầu), các khuôn mặt và biểu tượng, kèm khớp xương đoán sẵn."""
    data = await file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        raise HTTPException(400, "Hình lớn quá 15 MB.")
    with friendly():
        store.load(pid)
        folder = store.files_dir(pid)

    def work():
        pieces, joints = sheet.cut(data)
        names = [f"{new_id('manh')}.png" for _ in pieces]
        for name, piece in zip(names, pieces):
            (folder / name).write_bytes(sheet.encode(piece))
        return {"files": names, "joints": joints}

    try:
        return await asyncio.to_thread(work)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/projects/{pid}/angles")
async def cut_angles(pid: str, file: UploadFile = File(...)):
    """Cắt tấm góc quay thành bốn hình: chính diện, sau lưng, máy thấp, máy cao."""
    data = await file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        raise HTTPException(400, "Hình lớn quá 15 MB.")
    with friendly():
        store.load(pid)
        folder = store.files_dir(pid)

    def work():
        names = []
        for piece in angles.cut(data):
            names.append(f"{new_id('goc')}.png")
            (folder / names[-1]).write_bytes(sheet.encode(piece))
        return {"files": names}

    try:
        return await asyncio.to_thread(work)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/arsenal")
def get_arsenal():
    """Kho vũ khí: món riêng đã thêm, món đã xóa, các cách đánh chọn được."""
    return arsenal.view()


@router.post("/arsenal")
async def add_weapon(name: str = Form(..., max_length=40), base: str = Form(..., max_length=24), file: UploadFile = File(...)):
    data = await file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        raise HTTPException(400, "Hình lớn quá 15 MB.")
    with friendly():
        return await asyncio.to_thread(arsenal.add, name, base, data)


@router.put("/arsenal/hidden")
def hide_weapons(req: HideWeaponsRequest):
    return arsenal.hide(req.ids)


@router.get("/arsenal/{kid}.png", include_in_schema=False)
def weapon_icon(kid: str):
    with friendly():
        return FileResponse(arsenal.icon(kid), headers={"Cache-Control": "public, max-age=31536000, immutable"})


@router.post("/projects/{pid}/songs")
async def add_song(pid: str, file: Optional[UploadFile] = File(None), track_id: str = Form("")):
    """Đưa một bài nhạc vào phim: file của người dùng hoặc bài đã làm ở trang Tạo nhạc."""
    data = await file.read(MAX_SONG + 1) if file else b""
    if len(data) > MAX_SONG:
        raise HTTPException(400, "File nhạc lớn quá 80 MB.")
    with friendly():
        return (await asyncio.to_thread(songs.add, pid, data, file.filename or "" if file else "", track_id)).model_dump()


@router.delete("/projects/{pid}/songs/{name}")
def remove_song(pid: str, name: str):
    with friendly():
        if any(j["status"] in ("queued", "running") and j["kind"] == "join" for j in film_manager.views(pid)):
            raise FilmError("Phim đang được ghép. Đợi xong rồi hãy xoá nhạc nhé.")
        songs.remove(pid, name)
    return {"ok": True}


@router.post("/projects/{pid}/read")
async def read_text(pid: str, req: ReadLineRequest):
    """Đọc thử một câu bằng giọng của nhân vật."""
    with friendly():
        store.load(pid)
        try:
            path = await asyncio.to_thread(read_line, pid, req.text, req.voice, req.emotion, req.take)
        except (FilmError, HTTPException):
            raise
        except Exception as exc:
            raise HTTPException(502, f"Máy đọc giọng đang gặp lỗi: {exc}") from exc
    return {"url": store.url(path)}


# ── Nhập kịch bản từ file ───────────────────────────────────────────────────
@router.post("/projects/{pid}/import")
async def import_script(pid: str, file: Optional[UploadFile] = File(None), text: str = Form(""), minutes: float = Form(5, ge=.5, le=12),
                        mode: Literal["full", "short"] = Form("full"), use_headings: bool = Form(True), api_key: str = Form("")):
    """Đọc file .txt (hoặc chữ dán vào) rồi nhờ AI chia thành từng tập."""
    with friendly():
        if file:
            data = await file.read(MAX_SCRIPT + 1)
            if len(data) > MAX_SCRIPT:
                raise FilmError("File lớn quá 5 MB. Hãy tách file rồi nhập từng phần.")
            text = importer.decode(data)
        return film_manager.start_import(pid, text, minutes, mode, use_headings, api_key or None).view()


@router.get("/projects/{pid}/import")
def get_import(pid: str):
    with friendly():
        store.load(pid)
        plan = importer.load_plan(pid)
    if not plan:
        return {"plan": None}
    data = plan.model_dump()
    for e in data["episodes"]:
        e["length"] = len(e["source"])
    return {"plan": data}


@router.post("/projects/{pid}/import/apply")
def apply_import(pid: str, req: ImportApplyRequest):
    with friendly():
        return _overview(importer.apply_plan(pid, req))


@router.delete("/projects/{pid}/import")
def drop_import(pid: str):
    with friendly():
        importer.drop_plan(pid)
    return {"ok": True}


# ── Tập phim ────────────────────────────────────────────────────────────────
@router.post("/projects/{pid}/episodes")
def create_episode(pid: str, req: CreateEpisodeRequest):
    episode = FilmEpisode(title=req.title.strip(), idea=req.idea.strip())
    with friendly():
        def put(p: FilmProject):
            last = p.episodes[-1] if p.episodes else None
            if last:
                episode.subtitles, episode.sub_lang, episode.sub_size, episode.sub_pos = last.subtitles, last.sub_lang, last.sub_size, last.sub_pos
                episode.soft_end, episode.minutes = last.soft_end, last.minutes  # tập mới theo độ dài đã chọn ở tập trước
            else:
                episode.sub_size = store.NEW_SUB_SIZE
                if req.can_translate or gemini_keys.resolve(None):
                    episode.sub_lang = "en"
            p.episodes.append(episode)

        p = store.change(pid, put)
        return store.episode_view(p, store.episode_of(p, episode.id))


@router.get("/projects/{pid}/episodes/{eid}")
def get_episode(pid: str, eid: str):
    with friendly():
        p = store.load(pid)
        return store.episode_view(p, store.episode_of(p, eid))


@router.put("/projects/{pid}/episodes/{eid}")
def update_episode(pid: str, eid: str, req: UpdateEpisodeRequest):
    def put(p: FilmProject):
        e = store.episode_of(p, eid)
        ids = {c.id for c in p.characters}
        if req.places:
            places.merge(p, req.places)
        if req.scenes is not None:
            if film_manager.busy(eid, "ai"):
                raise FilmError("Biên kịch đang sửa tập này. Đợi xong rồi hãy chỉnh tiếp nhé.")
            store.note_pictures(p, e)
            # Dấu duyệt chỉ đổi qua nút Duyệt, không nhận từ bản đang sửa
            old, songs = {s.id: s for s in e.scenes}, {m.file for m in p.songs}
            for s in req.scenes:
                s.approved_hash = ""
                weather.follow(s, old.get(s.id))
                if s.id in old:
                    store.keep_approval(old[s.id], s)
                s.music_file = s.music_file if s.music_file in songs else None
                for b in s.beats:
                    b.who = b.who if b.who in ids else None
                    b.target = b.target if b.target in ids else None
        if req.english:
            e.english |= {store.english_key(k): " ".join(v.split())[:300] for k, v in req.english.items()}
        for k in req.model_fields_set - {"memory", "english", "places"}:
            if getattr(req, k) is not None:
                setattr(e, k, getattr(req, k))
        if req.memory:
            store.remember(p, e, req.memory)

    with friendly():
        p = store.change(pid, put)
        if req.scenes is not None:
            film_manager.reuse_panels(pid, eid)
        return store.episode_view(p, store.episode_of(p, eid))


@router.post("/projects/{pid}/episodes/{eid}/form")
def script_form_text(pid: str, eid: str, req: ScriptFormRequest):
    """Câu lệnh kèm mẫu kịch bản để dán vào AI bên ngoài."""
    with friendly():
        p = store.load(pid)
        e = store.episode_of(p, eid)
        if not p.characters:
            raise FilmError("Phim chưa có nhân vật nào. Hãy tạo nhân vật trước khi viết kịch bản.")
        past = [{"id": x.id, "number": k, "title": x.title, "summary": x.summary, "guess": store.recap(x)}
                for k, x in enumerate(p.episodes[:p.episodes.index(e)], 1)]
        return {"text": script_form.build(p, e, req.idea.strip(), req.minutes, req.revise and bool(e.scenes)), "past": past}


@router.post("/projects/{pid}/episodes/{eid}/form/read")
def read_script_form(pid: str, eid: str, req: ReadScriptRequest):
    """Đọc câu trả lời theo mẫu thành phân cảnh, chưa lưu gì."""
    with friendly():
        p = store.load(pid)
        return script_form.read(req.text, p, store.episode_of(p, eid), req.minutes)


@router.delete("/projects/{pid}/episodes/{eid}")
def delete_episode(pid: str, eid: str):
    def put(p: FilmProject):
        e = store.episode_of(p, eid)
        if film_manager.busy(eid, "ai", "render", "join", "panels"):
            raise FilmError("Tập này đang có việc chạy. Hãy dừng lại trước khi xoá.")
        p.episodes.remove(e)
        if e.output:
            (store.project_dir(pid) / e.output.file).unlink(missing_ok=True)

    with friendly():
        return _overview(store.change(pid, put))


@router.post("/projects/{pid}/episodes/{eid}/proof")
def apply_proof(pid: str, eid: str, req: ProofApplyRequest):
    """Nhận các câu sửa người dùng đã đồng ý trong lần soát lời gần nhất."""
    with friendly():
        p = store.change(pid, lambda p: store.apply_proof(store.episode_of(p, eid), req.beat_ids))
        return store.episode_view(p, store.episode_of(p, eid))


@router.post("/projects/{pid}/episodes/{eid}/approve")
def approve(pid: str, eid: str, req: ApproveRequest):
    """Người dùng duyệt (hoặc bỏ duyệt) phân cảnh."""
    def put(p: FilmProject):
        e = store.episode_of(p, eid)
        for sid in req.scene_ids:
            s = store.scene_of(e, sid)
            if req.approved and not s.beats:
                raise FilmError("Cảnh trống thì chưa duyệt được.")
            if req.approved and any(b.type in ("say", "narrate") and not b.text.strip() for b in s.beats):
                raise FilmError("Còn câu thoại trống, điền xong hãy duyệt.")
            s.approved_hash = store.approval_hash(s) if req.approved else ""

    with friendly():
        p = store.change(pid, put)
        return store.episode_view(p, store.episode_of(p, eid))


# ── Việc chạy nền ───────────────────────────────────────────────────────────
@router.post("/projects/{pid}/episodes/{eid}/ai")
async def run_ai(pid: str, eid: str, req: AiRequest):
    with friendly():
        return film_manager.start_ai(pid, eid, req).view()


@router.post("/projects/{pid}/episodes/{eid}/panels")
async def draw_panels(pid: str, eid: str):
    with friendly():
        job = film_manager.start_panels(pid, eid)
        return {"job": job.view() if job else None}


@router.post("/projects/{pid}/episodes/{eid}/render")
async def render_scenes(pid: str, eid: str, req: SceneIdsRequest):
    with friendly():
        return film_manager.start_render(pid, eid, req.scene_ids, req.api_key).view()


@router.post("/projects/{pid}/episodes/{eid}/scenes/{sid}/with-music")
async def scene_with_music(pid: str, eid: str, sid: str, req: SceneMusic):
    """Xem thử một cảnh đã dựng cùng nhạc nền, không cần ghép cả tập."""
    with friendly():
        return {"url": await asyncio.to_thread(film_manager.scene_with_music, pid, eid, sid, req)}


@router.post("/projects/{pid}/episodes/{eid}/join")
async def join_episode(pid: str, eid: str):
    with friendly():
        return film_manager.start_join(pid, eid).view()


@router.get("/jobs")
def jobs(project_id: str = ""):
    return film_manager.views(project_id)


class AnswerRequest(BaseModel):
    answer: Literal["local", "retry", "stop"]


@router.post("/jobs/{job_id}/answer")
def answer(job_id: str, req: AnswerRequest):
    """Trả lời bảng hỏi khi không kết nối được máy vẽ nào."""
    job = film_manager.jobs.get(job_id)
    if job:
        job.reply(req.answer)
    return {"ok": True}


# ── Máy vẽ khung hình ───────────────────────────────────────────────────────
class DrawAddress(BaseModel):
    url: str = Field(max_length=300)
    key: Optional[str] = Field(default=None, max_length=200)


def _draw_hosts(check: bool) -> dict:
    """Hỏi Kaggle thật; Modal thì chỉ hỏi khi người dùng bấm, vì hỏi là bật máy và tính tiền."""
    out = []
    for kind in draw_hosts.ORDER:
        host, state, reason = draw_hosts.Remote(kind), "off", ""
        if not host.url:
            state = "none"
        elif kind == "modal" and not check:
            state = "standby"
        else:
            try:
                state = "installing" if host.health()["state"] == "installing" else "ready"
            except draw_hosts.DrawOff as exc:
                reason = str(exc)
        out.append({"host": kind, "label": host.label, "url": host.url, "key_set": bool(host.key), "state": state, "reason": reason})
    return {"hosts": out, "local": draw_local.status()}


@router.get("/draw/hosts")
def get_draw_hosts(check: bool = False):
    return _draw_hosts(check)


@router.put("/draw/hosts/{kind}")
def set_draw_host(kind: Literal["kaggle", "modal"], req: DrawAddress):
    url = normalize_worker_url(req.url)
    key = req.key.strip() if req.key is not None else None
    if any(c in url + (key or "") for c in "\r\n "):
        raise HTTPException(400, "Địa chỉ hoặc mật khẩu có khoảng trắng thừa.")
    name = f"DRAW_{kind.upper()}"
    update_env_file({f"{name}_URL": url} | ({f"{name}_KEY": key} if key is not None else {}))
    return _draw_hosts(False)


@router.post("/projects/{pid}/draw/sample/{cid}")
async def draw_sample(pid: str, cid: str):
    with friendly():
        return film_manager.start_draw_sample(pid, cid).view()


@router.post("/jobs/{job_id}/cancel")
def cancel(job_id: str):
    film_manager.stop(job_id)
    return {"ok": True}
