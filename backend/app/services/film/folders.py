"""Chỗ lưu của từng phim: tạo phim trong thư mục người dùng chọn, chuyển chỗ, mở lại phim có sẵn trong một thư mục.

Thư mục người dùng chọn có thể đang chứa đồ của họ: app luôn làm việc trong một thư mục con riêng cho phim,
và khi xoá chỉ xoá những gì app tạo ra.
"""
import os
import re
import shutil
from pathlib import Path

from app.core.config import logger
from app.schemas.film import FilmProject, new_id

from . import store
from .store import FilmError

OWN_DIRS = ("files", "voices", "scenes")
OWN_FILES = re.compile(r"project\.(json|tmp)|import\.json|tap\d+_[0-9a-f]{8}\.mp4")
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)", re.I)
MAX_PATH = 130  # Windows giới hạn đường dẫn 260 ký tự, bên trong phim còn cần chừng 100
MAX_LOOK = 300  # số thư mục con xem khi tìm phim


def _folder(text: str) -> Path:
    text = (text or "").strip().strip('"').strip()
    if not text or not os.path.isabs(text) or not Path(text).drive and os.name == "nt":
        raise FilmError("Hãy chọn thư mục bằng nút Chọn thư mục, hoặc dán đường dẫn đầy đủ, ví dụ D:\\Phim.")
    return Path(os.path.abspath(text))


def _writable(parent: Path) -> None:
    probe = parent / f".thu-{new_id('x')}"
    try:
        parent.mkdir(parents=True, exist_ok=True)
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as exc:
        raise FilmError(f"Không ghi được vào thư mục {parent}. Kiểm tra ổ đĩa còn cắm không, hoặc chọn thư mục khác.") from exc


def _name(project: FilmProject) -> str:
    name = re.sub(r"[\\/:*?\"<>|%'\x00-\x1f]+", " ", project.name)
    name = " ".join(name.split())[:60].strip(" .")
    return f"Phim {name}".strip() if not name or RESERVED.fullmatch(name.split(".")[0]) else name


def new_place(project: FilmProject, parent_text: str) -> Path:
    """Thư mục con còn trống dành cho phim, nằm trong thư mục người dùng chọn."""
    parent = _folder(parent_text)
    if parent == store.FILMS_DIR or store.FILMS_DIR in parent.parents:
        raise FilmError("Đây là thư mục riêng của app. Muốn lưu ở đây thì chọn chỗ lưu mặc định.")
    if any(parent == p or p in parent.parents for p in (Path(v["path"]) for v in store.places().values())):
        raise FilmError("Thư mục này đang là thư mục của một phim khác. Hãy chọn thư mục bên ngoài nó.")
    base = _name(project)
    place = next(p for k in range(1, 1000) if not (p := parent / (base if k == 1 else f"{base} ({k})")).exists())
    if len(str(place)) > MAX_PATH:
        raise FilmError("Đường dẫn thư mục dài quá, Windows sẽ không lưu được. Hãy chọn thư mục ngắn hơn, ví dụ D:\\Phim.")
    _writable(parent)
    return place


# ── Chuyển chỗ ──────────────────────────────────────────────────────────────
def _own(folder: Path) -> list[Path]:
    """Những thứ app tạo ra trong thư mục phim."""
    return [p for p in folder.iterdir() if (p.is_dir() and (p.name in OWN_DIRS or p.name.startswith("ghep-"))) or (p.is_file() and OWN_FILES.fullmatch(p.name))]


def _files(folder: Path) -> dict[str, os.stat_result]:
    """Mọi file cần mang theo. Bỏ hình xem trước nhân vật (xem_, tam_): sinh ra và bị dọn liên tục, thiếu thì app tự vẽ lại."""
    def broken(exc: OSError):
        if not isinstance(exc, FileNotFoundError):  # thư mục app vừa tự dọn thì thôi, lỗi đọc thật thì phải báo
            raise exc

    out = {}
    for top in _own(folder):
        found = [top] if top.is_file() else []
        for root, dirs, names in os.walk(top, onerror=broken) if not found else ():
            dirs[:] = [d for d in dirs if not d.startswith("tam_")]
            found += [Path(root) / n for n in names if not n.startswith("xem_")]
        for f in found:
            try:
                out[f.relative_to(folder).as_posix()] = f.stat()
            except FileNotFoundError:
                pass
    return out


def _same(a: os.stat_result, b: os.stat_result | None) -> bool:
    return b is not None and a.st_size == b.st_size and abs(a.st_mtime - b.st_mtime) < 2.1  # ổ USB ghi giờ tròn 2 giây


def _sync(src: Path, dst: Path) -> None:
    have = _files(dst) if dst.is_dir() else {}
    for name, stat in _files(src).items():
        if name == "project.json" or not _same(stat, have.get(name)):
            (dst / name).parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(src / name, dst / name)
            except FileNotFoundError:
                if (src / name).exists():
                    raise
                # App vừa tự dọn file này trong lúc đang chép: không còn gì để chép


def clear(folder: Path) -> None:
    """Xoá phần của app; thư mục chỉ mất khi không còn gì khác bên trong."""
    if not folder.is_dir():
        return
    for p in _own(folder):
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    try:
        folder.rmdir()
    except OSError:
        pass  # còn đồ của người dùng


def move(project_id: str, parent_text: str) -> None:
    """Chép sang chỗ mới, đối chiếu đủ file rồi mới bỏ chỗ cũ. Để trống là về chỗ mặc định."""
    project, src = store.load(project_id), store.project_dir(project_id)
    home = not parent_text.strip()
    if home and not store.placed(project_id):
        raise FilmError("Phim đang ở chỗ lưu mặc định rồi.")
    dst = store.FILMS_DIR / project_id if home else new_place(project, parent_text)
    if home and (dst / "project.json").exists():
        raise FilmError("Chỗ mặc định đang có một bản khác của phim này. App không ghi đè lên.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    need = sum(s.st_size for s in _files(src).values())
    if shutil.disk_usage(dst.parent).free < need * 1.05 + 50_000_000:
        raise FilmError(f"Ổ đĩa mới không đủ chỗ: phim này cần khoảng {need / 1e9:.1f} GB.")
    try:
        _sync(src, dst)
        with store._lock:  # trong lúc chép có thể vừa sửa phim: chép bù phần mới rồi mới đổi chỗ
            _sync(src, dst)
            there = _files(dst)
            if any(n not in there or there[n].st_size != s.st_size for n, s in _files(src).items()):
                raise FilmError("Chép chưa đủ file sang chỗ mới nên app giữ nguyên chỗ cũ. Thử lại nhé.")
            store.place(project_id, None if home else dst, project.name)
    except (OSError, FilmError) as exc:
        clear(dst)
        if isinstance(exc, FilmError):
            raise
        raise FilmError(f"Không chép được sang chỗ mới nên phim vẫn ở chỗ cũ: {exc}") from exc
    clear(src)


def delete(project_id: str, keep: bool = False) -> None:
    """keep: chỉ bỏ khỏi danh sách, file vẫn nằm trong thư mục người dùng chọn."""
    where = store.placed(project_id)
    if not where:
        store.delete(project_id)
        return
    if not keep:
        if not (Path(where["path"]) / "project.json").is_file():
            raise FilmError("Không thấy thư mục của phim nên không xoá file được. Cắm lại ổ đĩa, hoặc chỉ bỏ phim khỏi danh sách.")
        clear(Path(where["path"]))
    store.place(project_id, None)


# ── Mở phim có sẵn ──────────────────────────────────────────────────────────
def _read(folder: Path) -> FilmProject | None:
    path = folder / "project.json"
    try:
        project = FilmProject.model_validate_json(path.read_text(encoding="utf-8")) if path.is_file() else None
    except (ValueError, OSError) as exc:
        logger.warning(f"🎬 [Phim] Không đọc được {path}: {exc}")
        return None
    # File lạ: tên nào sẽ thành đường dẫn thì phải là tên thường
    names = [project.id, *(x.id for e in project.episodes for x in (e, *e.scenes, *(b for s in e.scenes for b in s.beats)))] if project else []
    if not project or not re.fullmatch(r"phim_[0-9a-f]{8}", project.id) or not all(re.fullmatch(r"[\w-]{1,60}", n) for n in names):
        return None
    if any(e.output and not OWN_FILES.fullmatch(e.output.file) for e in project.episodes):
        return None
    return project


def find(path_text: str) -> list[tuple[Path, FilmProject]]:
    """Phim nằm ngay trong thư mục này hoặc trong các thư mục con của nó."""
    root = _folder(path_text)
    if not root.is_dir():
        raise FilmError("Không thấy thư mục này. Kiểm tra lại đường dẫn hoặc ổ đĩa.")
    folders = [root]
    if not (root / "project.json").is_file():
        try:
            folders = sorted(p for p in root.iterdir() if p.is_dir())[:MAX_LOOK]
        except OSError as exc:
            raise FilmError(f"Không mở được thư mục này: {exc}") from exc
    return [(f, p) for f in folders if (p := _read(f))]


def status_in_list(folder: Path, project: FilmProject) -> str:
    """'known': đã có trong danh sách, 'copy': app đang có một bản khác của phim này, 'new': chưa có."""
    current = store.project_dir(project.id)
    if not (current / "project.json").is_file():
        return "new"
    return "known" if os.path.samefile(current, folder) else "copy"


def open_film(path_text: str) -> str:
    folder = _folder(path_text)
    project = _read(folder)
    if not project:
        raise FilmError("Thư mục này không có phim nào của app, hoặc file phim đã hỏng.")
    with store._lock:
        state = status_in_list(folder, project)
        if state == "known":
            return project.id
        _writable(folder)
        if state == "copy":  # hai bản cùng mã sẽ ghi đè nhau: cho bản này một mã riêng
            project.id = new_id("phim")
            store.write(folder, project)
        store.place(project.id, folder, project.name)
    return project.id


# ── Đang làm tới đâu ────────────────────────────────────────────────────────
def progress(p: FilmProject) -> dict:
    """Tập đang làm dở: tập cuối cùng đã có phân cảnh, hoặc tập kế tiếp nếu tập đó đã ghép xong."""
    last = max((k for k, e in enumerate(p.episodes) if e.scenes), default=-1)
    if last >= 0:
        e = p.episodes[last]
        if not finished(p, e):
            states = store.scene_states(p, e)
            n, approved, made = len(states), sum(s["approved"] for s in states), sum(bool(s["video_url"]) for s in states)
            text = "đã dựng đủ cảnh, chờ ghép phim" if made == n else f"đã dựng {made}/{n} cảnh" if made else f"có kịch bản {n} cảnh, đã duyệt {approved}"
            return {"number": last + 1, "text": f"Đang ở Tập {last + 1}: {text}"}
    now = last + 1
    done = f"Đã xong tới Tập {now}" if now else ""
    if now < len(p.episodes):
        e = p.episodes[now]
        text = f"Tập {now + 1} " + ("có kịch bản gốc, chưa chia cảnh" if e.source.strip() else "chưa có kịch bản")
        return {"number": now + 1, "text": f"{done}. {text}" if done else text}
    return {"number": max(now, 1), "text": done or "Chưa có tập nào"}


def finished(p: FilmProject, e) -> bool:
    return bool(e.output and (store.project_dir(p.id) / e.output.file).is_file())
