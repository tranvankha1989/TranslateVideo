"""Kho dự án phim: mỗi dự án một thư mục trong outputs/films, thông tin nằm ở project.json."""
import hashlib
import json
import os
import re
import shutil
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from app.core.config import OUTPUTS_DIR, logger
from app.schemas.film import FilmEpisode, FilmProject, FilmScene

from .engine.director import AWAKE, next_weapons

FILMS_DIR = OUTPUTS_DIR / "films"
CACHE_DIR = FILMS_DIR / "_cache"
ENGINE_VERSION = "1"  # tăng khi đổi cách vẽ để các cảnh được dựng lại
_lock = threading.RLock()


class FilmError(RuntimeError):
    """Lỗi hiển thị được cho người dùng."""


def digest(*parts) -> str:
    raw = json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def project_dir(project_id: str) -> Path:
    if not re.fullmatch(r"phim_[0-9a-f]{8}", project_id or ""):
        raise FilmError("Không tìm thấy dự án phim.")
    return FILMS_DIR / project_id


def files_dir(project_id: str) -> Path:
    d = project_dir(project_id) / "files"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _path(project_id: str) -> Path:
    return project_dir(project_id) / "project.json"


def load(project_id: str) -> FilmProject:
    path = _path(project_id)
    if not path.is_file():
        raise FilmError("Không tìm thấy dự án phim.")
    return FilmProject.model_validate_json(path.read_text(encoding="utf-8"))


def save(project: FilmProject) -> FilmProject:
    with _lock:
        project.updated_at = datetime.now().isoformat(timespec="seconds")
        project.created_at = project.created_at or project.updated_at
        path = _path(project.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(project.model_dump_json(indent=1), encoding="utf-8")
        os.replace(tmp, path)
    return project


def change(project_id: str, fn: Callable[[FilmProject], Optional[object]]) -> FilmProject:
    """Đọc, sửa, ghi trong cùng một lượt khoá."""
    with _lock:
        project = load(project_id)
        fn(project)
        return save(project)


def list_projects() -> list[FilmProject]:
    out = []
    for path in FILMS_DIR.glob("phim_*/project.json"):
        try:
            out.append(FilmProject.model_validate_json(path.read_text(encoding="utf-8")))
        except ValueError as exc:
            logger.warning(f"🎬 [Phim] Bỏ qua dự án hỏng {path.parent.name}: {exc}")
    return sorted(out, key=lambda p: p.updated_at, reverse=True)


def delete(project_id: str) -> None:
    load(project_id)
    with _lock:
        shutil.rmtree(project_dir(project_id), ignore_errors=True)


def episode_of(project: FilmProject, episode_id: str) -> FilmEpisode:
    for e in project.episodes:
        if e.id == episode_id:
            return e
    raise FilmError("Không tìm thấy tập phim.")


def scene_of(episode: FilmEpisode, scene_id: str) -> FilmScene:
    for s in episode.scenes:
        if s.id == scene_id:
            return s
    raise FilmError("Không tìm thấy phân cảnh.")


# ── Trạng thái suy ra từ nội dung ───────────────────────────────────────────
def scene_content(scene: FilmScene) -> dict:
    data = scene.model_dump(exclude={"approved_hash"})
    for b in data["beats"]:
        if b["form"] is None:  # mục thêm sau này, chưa dùng thì bỏ qua để cảnh cũ vẫn còn hiệu lực
            b.pop("form")
    return data


def approval_hash(scene: FilmScene) -> str:
    """Đổi chữ hay đổi bước nào là phải duyệt lại; "đọc lại" giọng thì không cần."""
    data = scene_content(scene)
    for b in data["beats"]:
        b.pop("take", None)
    return digest(data)


def start_weapons(project: FilmProject, episode_id: str) -> dict[str, dict[str, str]]:
    """Vũ khí mỗi người đang cầm khi bắt đầu từng cảnh của tập (nối từ tập 1 tới đây)."""
    now = {c.id: c.weapon for c in project.characters}
    out: dict[str, dict[str, str]] = {}
    for e in project.episodes:
        for s in e.scenes:
            if e.id == episode_id:
                out[s.id] = dict(now)
            now = next_weapons(now, s.model_dump())
        if e.id == episode_id:
            break
    return out


def cast_ids(scene: FilmScene) -> list[str]:
    return sorted({w for b in scene.beats for w in (b.who, b.target) if w})


def _cast(project: FilmProject, scene: FilmScene, voices: bool) -> list:
    ids = set(cast_ids(scene))
    keep = {"id", "look"} | ({"voice"} if voices else set())
    out = [c.model_dump(include=keep) for c in project.characters if c.id in ids]
    for c in out:  # mục ngoại hình thêm sau này mà chưa dùng thì bỏ qua, để cảnh đã dựng từ bản cũ không phải dựng lại
        c["look"] = {k: v for k, v in c["look"].items() if v or k not in ("cape", "forms", "awake_image", "faces")}
        for f in c["look"].get("forms", []):
            f.pop("describe")  # lời tả chỉ để biên kịch và người dùng đọc
            for k in ("style", "icon", "move"):
                if f[k] is None:
                    f.pop(k)
    return out


def _carried(weapons: dict, ids: list[str]) -> dict:
    return {k: weapons.get(k) for k in ids} | {k + AWAKE: weapons[k + AWAKE] for k in ids if k + AWAKE in weapons}


def panels_hash(project: FilmProject, scene: FilmScene, weapons: dict) -> str:
    data = scene_content(scene)
    for k in ("title", "context", "caption", "music"):
        data.pop(k)
    for b in data["beats"]:  # lời thoại nằm trong bong bóng, đổi chữ không phải vẽ lại
        b.update(text=bool(b["text"].strip()), take=0)
    ids = cast_ids(scene)
    return digest(ENGINE_VERSION, data, _cast(project, scene, False), _carried(weapons, ids), *shape(project))


def shape(project: FilmProject) -> list:
    """Khổ dọc thì cảnh phải dựng khác; khổ ngang bỏ trống để cảnh dựng từ bản cũ vẫn dùng được."""
    return ["portrait"] if project.aspect == "portrait" else []


def video_hash(project: FilmProject, episode: FilmEpisode, scene: FilmScene, weapons: dict) -> str:
    data = scene_content(scene)
    for k in ("title", "context", "music"):
        data.pop(k)
    ids = cast_ids(scene)
    narrator = project.narrator.model_dump() if any(b.type == "narrate" for b in scene.beats) else None
    return digest(ENGINE_VERSION, data, _cast(project, scene, True), _carried(weapons, ids), narrator, episode.subtitles, *shape(project))


def scene_dir(project_id: str, scene_id: str) -> Path:
    return project_dir(project_id) / "scenes" / scene_id


def url(path: Path) -> str:
    return f"/outputs/{path.relative_to(OUTPUTS_DIR).as_posix()}"  # giao diện tự ghép địa chỉ máy chủ


def scene_states(project: FilmProject, episode: FilmEpisode) -> list[dict]:
    weapons = start_weapons(project, episode.id)
    out = []
    for s in episode.scenes:
        base, ph, vh = scene_dir(project.id, s.id), panels_hash(project, s, weapons[s.id]), video_hash(project, episode, s, weapons[s.id])
        panels, video, info = base / f"tranh-{ph}", base / f"phim-{vh}" / "scene.mp4", {}
        if (panels / "panels.json").is_file():
            heads = json.loads((panels / "panels.json").read_text(encoding="utf-8"))
            info = {b: {"url": url(panels / f"{b}.jpg"), "heads": h} for b, h in heads.items()}
        seconds = 0.0
        if video.is_file():
            seconds = json.loads((video.parent / "info.json").read_text(encoding="utf-8"))["frames"] / 30
        out.append({
            "id": s.id, "approved": bool(s.approved_hash) and s.approved_hash == approval_hash(s),
            "panels_ready": bool(info) or not s.beats, "panels": info,
            "video_url": url(video) if video.is_file() else None, "seconds": round(seconds, 1),
            "has_old_video": not video.is_file() and any(base.glob("phim-*/scene.mp4")),
            "weapons": {k: v for k, v in weapons[s.id].items() if k in cast_ids(s)},
            "awake": {k: weapons[s.id][k + AWAKE] for k in cast_ids(s) if k + AWAKE in weapons[s.id]},
        })
    return out


def episode_hash(project: FilmProject, episode: FilmEpisode) -> str:
    weapons = start_weapons(project, episode.id)
    number = project.episodes.index(episode) + 1
    return digest([[video_hash(project, episode, s, weapons[s.id]), s.music] for s in episode.scenes],
                  [project.name, episode.title, number] if episode.title_card else None,
                  *([project.logo.model_dump()] if project.logo else []))


def script_hash(episode: FilmEpisode) -> str:
    return digest([approval_hash(s) for s in episode.scenes])


def episode_view(project: FilmProject, episode: FilmEpisode) -> dict:
    """Mọi thứ trang làm việc của một tập cần."""
    out = episode.output
    ready = out and (project_dir(project.id) / out.file).is_file()
    return {
        "project": project.model_dump(exclude={"episodes"}),
        "number": project.episodes.index(episode) + 1,
        "episode": episode.model_dump(),
        "states": scene_states(project, episode),
        "review_stale": bool(episode.review) and episode.review.content_hash != script_hash(episode),
        "output_url": url(project_dir(project.id) / out.file) if ready else None,
        "output_stale": bool(ready) and out.content_hash != episode_hash(project, episode),
    }
