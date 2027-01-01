"""Kho dự án phim: mỗi dự án một thư mục (mặc định trong outputs/films, hoặc nơi người dùng chọn), thông tin nằm ở project.json."""
import hashlib
import json
import os
import re
import shutil
import stat
import threading
import time
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import quote

from app.core.config import OUTPUTS_DIR, logger
from app.schemas.film import CharacterMemory, EpisodeMemory, FilmEpisode, FilmProject, FilmProof, FilmScene, SceneMusic

from . import flow, joins, places as places_of_film, timing
from .engine import props
from .engine.backgrounds import VIEWS, place_key
from .engine.director import AWAKE, EXTRA, FOE, HEADING, HONOR, ICE, MARKS, OLD, ORDER, PLACE, POSE, SIDE, SORE, STAGE, TEAM, VIEW, WOUND, infer_foes, line_up, next_weapons, plan, present, rested, settle

FILMS_DIR = OUTPUTS_DIR / "films"
CACHE_DIR = FILMS_DIR / "_cache"
NEW_SUB_SIZE = 75  # cỡ phụ đề của phim mới, phần trăm
ENGINE_VERSION = "23"  # tăng khi đổi cách dựng video: video cũ vẫn dùng được tới khi người dùng muốn dựng lại. Bản 23: đánh cả toán lính và hai toán giáp lá cà bằng người có khớp, chiêu có tên mạnh tay hơn, tiếng sấm mới. Bản 22: phim dọc quay gần hơn, hai người đứng gần nhau, bỏ góc quay khác trang phục. Bản 21: trận đánh và chiêu thức diễn bằng người có khớp với hiệu ứng mới (acted.py), chiêu trúng cuối tập là đòn quyết định. Bản 20: kề kiếm thì lưỡi nằm ngoài thân, đâm xuyên để lại lỗ thủng, có rút kiếm lướt qua, đứt đôi thân, mất phân thân (deadly.py, torn.py). Bản 19: trận đánh chọn cách dàn theo tình thế của truyện (craft.py), có đòn chí mạng. Bản 18: hình minh hoạ lời kể không còn người lạ dựng sẵn. Bản 17: hai cánh tay không còn nối đuôi nhau trông như một tay dài, trong nhà và hang động không còn vệt ráp ở mép tranh. Bản 16: có đống lửa trại, ngồi ra ngồi. Bản 15: quỳ thú nhận thì quỳ thật, hang đóng băng không còn làm người bị đóng băng. Bản 14: trúng chiêu là toé máu ngay, dáng bị thương khác dáng quỳ, cửa nằm đúng phía
PICTURE_VERSION = "8"  # chỉ tăng khi tranh tĩnh khác đi thấy rõ, vì tăng là mọi tranh phải vẽ lại
OUTRO_VERSION = 1
FRAMES_VERSION = 2  # tăng khi đổi cách dựng tập vẽ bằng AI (frames/play.py)
CLOSING_VERSION = 1  # tăng khi đổi cách khép tập: chỉ phải ghép lại tập
OLD_VERSIONS = ("22", "21", "20", "19", "18", "17", "16", "15", "14", "13", "12", "11", "10", "9", "8", "7", "6", "5", "4", "3", "2", "1")
UNHEALED = "unhealed"  # sổ như bản 13 trở về trước: được chữa thương mà vết thương vẫn còn
MUSIC_VERSION = "nhạc 4"  # tăng khi đổi cách trộn nhạc: chỉ phải ghép lại tập, không dựng lại cảnh
_lock = threading.RLock()
_places: dict[Path, dict[str, dict]] = {}  # sổ chỗ lưu, đọc một lần rồi nhớ
_looking: ContextVar[dict[str, Path]] = ContextVar("looking", default={})  # phim đang xem thử, chưa thêm vào danh sách


def wipe(folder: Path) -> bool:
    """Xoá cả thư mục. OneDrive hay gắn cờ chỉ đọc vào thư mục, Windows vì thế không cho xoá: gỡ cờ rồi xoá lại."""
    def unlock(func, path, _):
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except OSError:
            pass  # đang bị giữ: lượt sau thử lại, hoặc nơi gọi dùng tên khác

    for wait in (0, .15, .5):
        time.sleep(wait)
        if not folder.exists():
            return True
        shutil.rmtree(folder, onerror=unlock)
    return not folder.exists()


class FilmError(RuntimeError):
    """Lỗi hiển thị được cho người dùng."""


def digest(*parts) -> str:
    raw = json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def project_dir(project_id: str) -> Path:
    if not re.fullmatch(r"phim_[0-9a-f]{8}", project_id or ""):
        raise FilmError("Không tìm thấy dự án phim.")
    if project_id in _looking.get():
        return _looking.get()[project_id]
    where = places().get(project_id)
    return Path(where["path"]) if where else FILMS_DIR / project_id


def places() -> dict[str, dict]:
    """Những phim lưu ngoài chỗ mặc định: mã phim -> {path, name}."""
    book = FILMS_DIR / "cho_luu.json"
    if book not in _places:
        try:
            _places[book] = json.loads(book.read_text(encoding="utf-8")) if book.is_file() else {}
        except ValueError as exc:
            logger.error(f"🎬 [Phim] Sổ chỗ lưu hỏng, phim ở thư mục riêng phải mở lại: {exc}")
            os.replace(book, book.with_suffix(".hong"))
            _places[book] = {}
    return _places[book]


def placed(project_id: str) -> Optional[dict]:
    return places().get(project_id)


def place(project_id: str, folder: Optional[Path], name: str = "") -> None:
    """Ghi chỗ lưu của phim; None là chỗ mặc định (hoặc bỏ khỏi danh sách)."""
    book = FILMS_DIR / "cho_luu.json"
    with _lock:
        new = {k: v for k, v in places().items() if k != project_id}
        if folder:
            new[project_id] = {"path": str(folder), "name": name}
        book.parent.mkdir(parents=True, exist_ok=True)
        tmp = book.with_suffix(".tmp")
        tmp.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, book)
        _places[book] = new


@contextmanager
def looking(project_id: str, folder: Path):
    """Xem thử một phim nằm ở thư mục khác mà chưa thêm vào danh sách."""
    token = _looking.set({**_looking.get(), project_id: folder})
    try:
        yield
    finally:
        _looking.reset(token)


def files_dir(project_id: str) -> Path:
    d = project_dir(project_id) / "files"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _path(project_id: str) -> Path:
    return project_dir(project_id) / "project.json"


def load(project_id: str) -> FilmProject:
    path = _path(project_id)
    if not path.is_file() and placed(project_id):
        raise FilmError(f"Không tìm thấy thư mục của phim: {path.parent}. Cắm lại ổ đĩa, hoặc mở phim từ chỗ mới nếu bạn đã dời thư mục.")
    if not path.is_file():
        raise FilmError("Không tìm thấy dự án phim.")
    return FilmProject.model_validate_json(path.read_text(encoding="utf-8"))


def save(project: FilmProject) -> FilmProject:
    with _lock:
        if project.places:
            places_of_film.sync(project)
        project.updated_at = datetime.now().isoformat(timespec="seconds")
        project.created_at = project.created_at or project.updated_at
        write(project_dir(project.id), project)
    return project


def write(folder: Path, project: FilmProject) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / "project.tmp"
    tmp.write_text(project.model_dump_json(indent=1), encoding="utf-8")
    os.replace(tmp, folder / "project.json")


def change(project_id: str, fn: Callable[[FilmProject], Optional[object]]) -> FilmProject:
    """Đọc, sửa, ghi trong cùng một lượt khoá."""
    with _lock:
        project = load(project_id)
        fn(project)
        return save(project)


def list_projects() -> list[FilmProject]:
    out, away = [], places()
    paths = [p for p in FILMS_DIR.glob("phim_*/project.json") if p.parent.name not in away]
    for path in paths + [p for v in away.values() if (p := Path(v["path"]) / "project.json").is_file()]:
        try:
            out.append(FilmProject.model_validate_json(path.read_text(encoding="utf-8")))
        except ValueError as exc:
            logger.warning(f"🎬 [Phim] Bỏ qua dự án hỏng {path.parent.name}: {exc}")
    return sorted(out, key=lambda p: p.updated_at, reverse=True)


def delete(project_id: str) -> None:
    load(project_id)
    with _lock:
        wipe(project_dir(project_id))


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
    data = scene.model_dump(exclude={"approved_hash", "music_file", "music_volume", "music_follow", "into"})
    for k in ("air_own", "extras", "stuck", "place"):  # người có mặt đã nằm trong sổ đầu cảnh; nơi riêng thể hiện qua tranh nền
        data.pop(k)
    if not data["spot"]:
        data.pop("spot")
    if data["ambient"] is None:
        data.pop("ambient")
    if not data["air"]:
        data.pop("air")
    for b in data["beats"]:
        b.pop("frames")  # cách dựng hiện tại chưa vẽ theo khung vẽ, nên sửa lời tả không phải dựng lại cảnh
        for k in ("how", "form", "sound", "way", "mood", "death"):  # mục thêm sau này, chưa dùng thì bỏ qua để cảnh cũ vẫn còn hiệu lực
            if b[k] is None:
                b.pop(k)
    if not scene.background_image and place_key(scene.background, scene.hour) == scene.background:
        data["hour"] = None  # nơi này vốn đã vẽ đúng giờ đó
    for k in ("background_frame", "hour", "row"):
        if not data[k]:
            data.pop(k)
    for b in data["beats"]:
        for k in ("shield", "area", "item", "doing", "obstacle"):
            if not b[k]:
                b.pop(k)
        pics = [{k: v for k, v in p.items() if v is not None} for p in b.pop("pics")]
        if len(pics) == 1 and pics[0].get("sign") in (None, "demon", "army", "seal"):
            b.update(pics[0])  # ghi như bản 3.19 để cảnh đã dựng từ bản đó vẫn dùng được
        elif pics:
            b["pics"] = pics
    return data


def english_key(text: str) -> str:
    return " ".join(text.split())


def spoken(scene: FilmScene) -> list:
    return [b for b in scene.beats if b.type in ("say", "narrate") and b.text.strip()]


def untranslated(episode: FilmEpisode, scene_ids=None) -> list[str]:
    """Các câu chưa có phụ đề tiếng Anh, theo thứ tự trong phim."""
    lines = [english_key(b.text) for s in episode.scenes if scene_ids is None or s.id in scene_ids for b in spoken(s)]
    return [x for x in dict.fromkeys(lines) if not episode.english.get(x, "").strip()]


def sub_of(episode: FilmEpisode, scene: FilmScene):
    """Phần phụ đề in lên hình của cảnh; bật tiếng Việt thì ghi như bản cũ để cảnh đã dựng vẫn dùng được."""
    if episode.subtitles and episode.sub_lang == "en":
        return {b.id: episode.english.get(english_key(b.text), "") for b in spoken(scene)}
    return episode.subtitles


def sub_scale(episode: FilmEpisode) -> list:
    """Cỡ hoặc chỗ đặt phụ đề khác mặc định thì cảnh phải dựng lại; tắt phụ đề thì thế nào cũng như nhau."""
    if not episode.subtitles:
        return []
    return [f"sub{episode.sub_size}"] * (episode.sub_size != 100) + [f"pos{episode.sub_pos}"] * (episode.sub_pos > 0)


def approval_hash(scene: FilmScene) -> str:
    """Đổi chữ hay đổi bước nào là phải duyệt lại; "đọc lại" giọng thì không cần."""
    data = scene_content(scene)
    for b in data["beats"]:
        b.pop("take", None)
    return digest(data)


def keep_approval(old: FilmScene, new: FilmScene) -> None:
    """Giữ dấu duyệt cũ; nếu chỉ đổi nhạc nền thì cảnh vẫn được coi là đã duyệt."""
    new.approved_hash = old.approved_hash
    if old.music != new.music and old.approved_hash == approval_hash(old) == approval_hash(new.model_copy(update={"music": old.music})):
        new.approved_hash = approval_hash(new)


STRANGERS = re.compile(r"cao thủ|môn phái|chiến binh|binh (?:sĩ|lính)|anh hùng|dũng sĩ|tiền bối|cường giả|vị thần|thiên hạ|giang hồ|năm xưa|ngày xưa|thuở|(?:nghìn|ngàn|trăm|vạn) năm|thế hệ|tổ tiên|truyền thuyết|đệ tử|môn đồ|dân làng|kẻ lạ")
TEAMED = ("heroes", "faceoff", "duel", "spell", "power", "journey", "fly", "train", "stand")


def team(project: FilmProject, scenes: list[FilmScene], k: int) -> list[str]:
    """Lời kể có hình diễn mà không gọi tên ai: đó là nhóm nhân vật đang có mặt quanh cảnh này, không phải người lạ."""
    pics = [p for b in scenes[k].beats if b.type == "narrate" and not STRANGERS.search(b.text.lower()) for p in b.pics]
    if not any(p.sign in TEAMED and not p.image and not p.who for p in pics):
        return []
    foes, order = {c.id for c in project.characters if is_foe(c.role)}, [c.id for c in project.characters]
    for j in (k, k + 1, k - 1, k + 2):
        if 0 <= j < len(scenes):
            here = {*cast_ids(scenes[j]), *scenes[j].row} - foes
            if len(here) > 1 or here and j == k:
                return sorted(here & set(order), key=order.index)[:4]
    return [c.id for c in project.characters if c.role in ("main", "ally")][:4]


def start_weapons(project: FilmProject, episode_id: str) -> dict[str, dict[str, str]]:
    """Sổ đầu mỗi cảnh. Kèm theo sổ ghi như bản 3.27 để video dựng từ các bản trước vẫn được nhận ra."""
    out, past, sore = (_book(project, episode_id, n) for n in (0, 1, 2))
    return {k: v | {OLD: past[k]} | ({UNHEALED: sore[k] | {OLD: past[k]}} if sore[k] != v else {}) for k, v in out.items()}


def _book(project: FilmProject, episode_id: str, old: int) -> dict[str, dict[str, str]]:
    """Vũ khí mỗi người đang cầm khi bắt đầu từng cảnh của tập (nối từ tập 1 tới đây)."""
    now = ({OLD: old} if old else {}) | {c.id: c.weapon for c in project.characters} | {c.id + FOE: 1 for c in project.characters if is_foe(c.role)}
    out: dict[str, dict[str, str]] = {}
    names, seen = {c.name: c.id for c in project.characters}, Counter()
    bowed: set[str] = set()  # kịch bản ghi quỳ nhưng app cho cúi chào: lời tả cảnh sau còn nhắc "đang quỳ" thì bỏ qua
    for e in project.episodes:
        now, heading = rested(now), 1
        for n, s in enumerate(e.scenes):
            heading = flow.heading(s, heading)
            spot = now.get(PLACE)
            now = settle(now, s.model_dump())
            now = {k: v for k, v in now.items() if k not in STAGE and not k.endswith(ICE) and v != "sleep"}  # ngủ thì chỉ tính trong cảnh đó
            here, ice, side = flow.staging(s, names, now.get(ORDER) or [], now.get(PLACE) != spot or bool(s.caption.strip()))
            place = joins.place(s)[0]
            for who, how in flow.postures(s.context, names).items():  # lời tả nói rõ thì theo lời tả, đừng giữ dáng của cảnh trước
                if how == "kneel" and who in bowed and old != 1:
                    continue
                now.pop(who + POSE, None)
                if how != "kneel":
                    now.pop(who + HONOR, None)
                if how != "stand" and who not in ice:
                    now[who + POSE] = how
            now |= {k: v for k, v in ((EXTRA, here), (SIDE, side), (VIEW, 0 if s.background_image else seen[place] % VIEWS)) if v} | {i + ICE: 1 for i in ice}
            if old != 1 and (group := team(project, e.scenes, n)):
                now[TEAM] = group
            if any(b.doing == "walk" for b in s.beats if b.type == "act"):
                now[HEADING] = heading
            heading = next(({"left": -1, "right": 1}[b.way] for b in reversed(s.beats) if b.type == "act" and b.way), heading)
            if e.id == episode_id:
                out[s.id] = {k: v for k, v in now.items() if k != OLD}
            seen[place] += 1
            now = next_weapons(now, s.model_dump())
            up = {b.who for b in s.beats if b.type == "get_up"}
            here = {b.who for b in s.beats if b.who}
            bowed = {w for w in bowed - here | {b.who for b in s.beats if b.type == "kneel"} | (bowed & here) if w not in up and w + POSE not in now}
        if e.id == episode_id:
            break
    return out


def recap(e: FilmEpisode) -> str:
    """Tóm tắt một tập; chưa có thì ghép tạm từ tên và ngữ cảnh các cảnh."""
    if e.summary.strip():
        return e.summary.strip()
    rows = [": ".join(x for x in (s.title, s.context) if x) for s in e.scenes]
    text = "; ".join(r.strip(" .") for r in rows if r) or " ".join((e.source or e.idea).split())
    return text[:1200].strip() or "chưa có tóm tắt"


def people_at(project: FilmProject, number: int) -> list:
    """Nhân vật như ở tập số này: thú cưng về sau mới có thì chưa có."""
    return [c.model_copy(update={"look": c.look.model_copy(update={"pet": None})}) if c.look.pet and c.look.pet.since > number else c for c in project.characters]


def next_number(project: FilmProject) -> int:
    """Tập sắp viết: tập đầu tiên chưa có cảnh nào sau những tập đã viết."""
    return next((i + 1 for i in range(len(project.episodes), 0, -1) if project.episodes[i - 1].scenes), 1)


def before(project: FilmProject, episode: FilmEpisode) -> FilmProject:
    """Phim như lúc sắp vào tập này: viết lại tập cũ thì nhân vật chưa biết, chưa bị gì của các tập về sau."""
    k = next((i for i, e in enumerate(project.episodes) if e.id == episode.id), len(project.episodes))
    start = next((e.start for e in project.episodes[k:] if e.start), None)
    project = project.model_copy(update={"characters": people_at(project, k + 1)})
    if start is None:
        return project
    out = project.model_copy(update={"characters": [c.model_copy() for c in project.characters], "threads": list(start.threads or [])})
    old = {c.id: c for c in start.characters}
    for c in out.characters:
        if c.id in old:
            c.status, c.condition = old[c.id].status, old[c.id].condition
    return out


def remember(project: FilmProject, episode: FilmEpisode, memory: EpisodeMemory) -> None:
    """Lưu điều cần nhớ sau tập này. Tập về sau đã có ghi nhớ thì tình trạng hiện tại của phim giữ nguyên."""
    now = {c.id: c for c in project.characters}
    last, episode.memory = episode.memory, memory
    if episode.start is None:
        base = before(project, episode)
        episode.start = EpisodeMemory(characters=[CharacterMemory(id=c.id, status=c.status, condition=c.condition) for c in base.characters], threads=base.threads)
    if any(e.memory for e in project.episodes[project.episodes.index(episode) + 1:]):
        return
    first, new = {c.id: c for c in episode.start.characters}, {c.id: c for c in memory.characters}
    for c in last.characters if last else ():  # lần ghi trước đặt vào mà lần này không nhắc thì trả về như đầu tập
        if c.id in now and c.id not in new and c.id in first and now[c.id].status == c.status:
            now[c.id].status, now[c.id].condition = first[c.id].status, first[c.id].condition
    for cid, c in new.items():
        if cid in now:
            now[cid].status, now[cid].condition = c.status, c.condition or now[cid].condition
    if memory.threads is not None:
        project.threads = [t.strip() for t in memory.threads if t.strip()]


def forget(project: FilmProject, episode: FilmEpisode) -> None:
    """Xoá tập cuối để viết lại thì phim quên hết chuyện của tập đó: nhân vật, chuyện dang dở trở về đúng cuối tập trước. Chỗ người dùng sửa tay sau tập thì giữ."""
    k = project.episodes.index(episode)
    if not episode.memory or any(e.start or e.memory for e in project.episodes[k + 1:]):
        return
    last = next((e for e in reversed(project.episodes[:k]) if e.memory), None)
    first, base = episode.start or EpisodeMemory(), {}
    for m in (last.start, last.memory) if last else (first,):  # đầu tập này có thể còn dính bản đã xoá trước đó nên lấy cuối tập trước
        base |= {c.id: c for c in m.characters} if m else {}
    left = {(c.id, c.status) for m in (first, episode.memory) for c in m.characters}
    for c in project.characters:
        if c.id in base and (c.id, c.status) in left:
            c.status, c.condition = base[c.id].status, base[c.id].condition or c.condition
    threads = last.memory.threads if last else first.threads
    same = lambda rows: project.threads == [t.strip() for t in rows or [] if t.strip()]
    if threads is not None and (same(episode.memory.threads) or same(first.threads)):
        project.threads = list(threads)


def is_foe(role: str) -> bool:
    """Vai trò viết tự do có phải phe phản diện không."""
    return bool(re.search(r"villain|phản diện|phản phái|trùm|kẻ (?:thù|ác|địch|xấu)|ma (?:đầu|tôn|tướng|vương)|tà phái|boss", role.lower()))


def cast_ids(scene: FilmScene, weapons: Optional[dict] = None) -> list[str]:
    """Người có mặt trong cảnh; đưa thêm sổ vũ khí thì tính cả người bị thương nằm lại từ cảnh trước."""
    ids = {w for b in scene.beats for w in (b.who, b.target, b.shield, *(x for p in b.pics for x in (p.who, p.target))) if w}
    weapons = weapons or {}
    down = {k[:-1] for k in weapons if k.endswith(POSE) and (not scene.row or k[:-1] in scene.row or OLD not in weapons)}  # sổ kiểu cũ không kèm sổ cũ hơn
    return sorted(ids | down | {*(weapons.get(EXTRA) or []), *(weapons.get(TEAM) or [])})


def lines(project: FilmProject, scene: FilmScene) -> list[tuple]:
    """Mọi câu phải đọc của một cảnh: (mã, chữ, giọng, cảm xúc, lần đọc). Dòng chữ hiện đầu cảnh do người kể đọc."""
    out = [("caption", scene.caption.strip(), project.narrator, "calm", 0)] if scene.caption.strip() else []
    return out + [(b.id, b.text, speaker(project, b), b.emotion, b.take) for b in spoken(scene)]


def speaker(project: FilmProject, beat):
    """Giọng đọc của một câu. Thuyết minh thì mọi câu đều do người kể đọc."""
    if beat.type == "narrate" or beat.type == "say" and project.voice_mode == "narration":
        return project.narrator
    return next((c.voice for c in project.characters if c.id == beat.who), None) if beat.type == "say" else None


def _cast(project: FilmProject, ids: list[str], voices: bool, scene: Optional[FilmScene] = None) -> list:
    keep = {"id", "look"} | ({"voice"} if voices else set())
    number = next((i for i, e in enumerate(project.episodes, 1) if any(s.id == scene.id for s in e.scenes)), 999) if scene else 999
    out = [c.model_dump(include=keep) for c in (people_at(project, number) if scene else project.characters) if c.id in ids]
    for c in out:  # mục ngoại hình thêm sau này mà chưa dùng thì bỏ qua, để cảnh đã dựng từ bản cũ không phải dựng lại
        c["look"] = {k: v for k, v in c["look"].items() if v or k not in ("cape", "cape_style", "cape_trim", "gear", "forms", "awake_image", "faces", "angles", "pet")}
        c["look"].pop("angles_of", None)
        if c["look"].get("pet"):  # tên và lời tả không đổi hình vẽ; chưa có hình thì coi như chưa có
            mate, used = c["look"]["pet"], {b.form for b in scene.beats if b.type == "pet"} if scene else set()
            c["look"]["pet"] = {k: mate[k] for k in ("way", "image", "size")}
            tricks = [{k: v for k, v in s.items() if k not in ("name", "describe")} for s in mate["skills"] if s["id"] in used]  # chiêu không dùng trong cảnh thì không liên quan
            if tricks:
                c["look"]["pet"]["skills"] = tricks
            elif not mate["image"]:
                c["look"].pop("pet")
        for f in c["look"].get("forms", []):
            f.pop("describe")  # lời tả chỉ để biên kịch và người dùng đọc
            for k in ("style", "icon", "move", "thing"):
                if f[k] is None:
                    f.pop(k)
    return out


def _carried(weapons: dict, ids: list[str], marks=MARKS, seats=True) -> dict:
    row = [w for w in weapons.get(ORDER) or [] if w in ids]
    told = {k: weapons[k] for k in STAGE if k in weapons} if seats else {}
    return {k: weapons.get(k) for k in ids} | {k + m: weapons[k + m] for k in ids for m in marks if k + m in weapons} | ({ORDER: row} if len(row) > 1 and seats else {}) | told


def bare(weapons: dict) -> dict:
    """Sổ đầu cảnh như các bản trước 3.26 vẫn ghi: chưa có người đứng ngoài, băng, bên trái bên phải."""
    return {k: v for k, v in weapons.items() if k not in STAGE and not k.endswith((ICE, SORE))}


def strange(beat, weapons: dict) -> bool:
    """Hình minh hoạ thiếu người diễn: các bản trước dựng người lạ vào chỗ đó."""
    return any(not p.image and (p.sign in ("faceoff", "duel", "spell") and not (p.who and p.target) or p.sign in TEAMED and not p.who and not weapons.get(TEAM)) for p in beat.pics)


def panels_hash(project: FilmProject, scene: FilmScene, weapons: dict) -> str:
    weapons = weapons.get(UNHEALED, weapons)  # tranh đã vẽ thì giữ, không vẽ lại chỉ vì một vết xước
    data = scene_content(scene)
    for k in ("title", "context", "caption", "music"):
        data.pop(k)
    for b in data["beats"]:  # lời thoại nằm trong bong bóng, đổi chữ không phải vẽ lại
        b.update(text=bool(b["text"].strip()), take=0)
        b.pop("sound", None)
    ids = cast_ids(scene, weapons)
    redo = ["vai"] * any(b.doing == "touch" for b in scene.beats)  # tranh vỗ vai cũ bị kéo dài tay: chỉ các cảnh này vẽ lại
    if any(b.type in ("heal", "calm_down") or len(b.pics) > 1 for b in scene.beats):
        redo.append("chớp")  # tranh cũ chụp đúng lúc chớp sáng hay lúc chuyển hình nên trắng xoá, mờ nhoè
    if any(b.type in ("fight", "special", "finish", "train", "mob") or b.doing == "ready" for b in scene.beats):
        redo.append("thế")  # tranh cũ thủ kiếm khom lưng, gối trùng
    if "_in_" in (scene.background_image or "") and any(b.type in ("fight", "special", "shoot", "finish", "train", "leave", "mob") for b in scene.beats):
        redo.append("mép")  # tranh cũ trong hang, trong nhà lùi máy quá mép tranh nên lộ vệt ráp
    if "_in_" in (scene.background_image or ""):
        redo.append("sàn")  # tranh cũ trong nhà có người đứng lên bệ, lên lan can
    if any(strange(b, weapons) for b in scene.beats):
        redo.append("người lạ")  # tranh cũ có nhân vật vô danh app tự chèn vào
    names = {c.name: c.id for c in project.characters}
    if props.campfire({"context": scene.context}) or flow.seated(scene.context, names) or props.held(scene.context, names):
        redo.append("ngồi, tách tay")  # tranh cũ thiếu đống lửa, thiếu đồ cầm trên tay, người ngồi thì vẽ thành quỳ: chỉ các cảnh này vẽ lại
    return digest(PICTURE_VERSION, data, _cast(project, ids, False, scene), _carried(weapons, ids), *shape(project), *redo)


def panels_dir(project: FilmProject, scene: FilmScene, weapons: dict) -> Path:
    return scene_dir(project.id, scene.id) / f"tranh-{panels_hash(project, scene, weapons)}"


def pictured(folder: Path, scene: FilmScene) -> bool:
    """Truyện tranh của cảnh đã vẽ đủ chưa. Bản cũ có khi bỏ sót một khung (hiện ô đen): cảnh đó vẽ lại một lần."""
    try:
        have = json.loads((folder / "panels.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (folder / "du.txt").is_file() or all(b.id in have for b in scene.beats)


def picture_keys(project: FilmProject, scene: FilmScene, weapons: dict) -> dict[str, str]:
    """Khung lời kể có hình riêng không phụ thuộc khung bên cạnh: khoá chưa đổi thì dùng lại hình đã vẽ, dù khung đã dời chỗ."""
    group = weapons.get(TEAM) or []
    weapons = bare(weapons.get(UNHEALED, weapons)) | {OLD: 2}
    data, ids = scene_content(scene), sorted({*cast_ids(scene, weapons), *group})
    beats = data.pop("beats")
    for k in ("title", "context", "caption", "music"):
        data.pop(k)
    look, out = _cast(project, ids, False, scene), {}
    for n, (b, now) in enumerate(zip(scene.beats, beats)):
        if b.type == "narrate" and b.text.strip() and any(p.place or p.sign or p.image for p in b.pics):
            state = next_weapons(weapons, {"beats": [x.model_dump() for x in scene.beats[:n]]})
            out[b.id] = digest(PICTURE_VERSION, group, data, {**now, "text": True, "take": 0}, look, _carried(state, ids, seats=False), *shape(project), *(["rõ"] if len(b.pics) > 1 else []), *(["người lạ"] if strange(b, weapons) else []))
    return out


def note_pictures(project: FilmProject, episode: FilmEpisode) -> None:
    """Ghi khoá cho các hình vẽ từ bản cũ, gọi trước khi sửa kịch bản."""
    weapons = start_weapons(project, episode.id)
    for s in episode.scenes:
        folder = panels_dir(project, s, weapons[s.id])
        if (folder / "panels.json").is_file() and not (folder / "keys.json").is_file():
            (folder / "keys.json").write_text(json.dumps(picture_keys(project, s, weapons[s.id])), encoding="utf-8")


def drawn_pictures(project: FilmProject, scene: FilmScene, weapons: dict) -> dict[str, tuple[Path, dict]]:
    """Những khung còn dùng lại được: mã khung -> (file hình, vị trí đầu nhân vật)."""
    want, out = picture_keys(project, scene, weapons), {}
    for file in scene_dir(project.id, scene.id).glob("tranh-*/keys.json") if want else ():
        try:
            keys, heads = (json.loads((file.parent / n).read_text(encoding="utf-8")) for n in ("keys.json", "panels.json"))
        except (OSError, ValueError):
            continue
        out |= {b: (file.parent / f"{b}.jpg", heads[b]) for b, k in want.items() if keys.get(b) == k and b in heads and (file.parent / f"{b}.jpg").is_file()}
    return out


def shape(project: FilmProject) -> list:
    """Khổ dọc thì cảnh phải dựng khác; khổ ngang bỏ trống để cảnh dựng từ bản cũ vẫn dùng được."""
    return ["portrait"] * (project.aspect == "portrait") + [project.genre] * (project.genre != "wuxia")


def finale(episode: FilmEpisode) -> str:
    """Bước tung đòn quyết định: chiêu trúng đích cuối cùng ở nửa sau của tập, mỗi tập nhiều nhất một lần."""
    late = [b.id for s in episode.scenes[len(episode.scenes) // 2:] for b in s.beats if b.type == "special" and b.target and not b.shield and (b.result or "hit") == "hit"]
    return late[-1] if late else ""


def video_hash(project: FilmProject, episode: FilmEpisode, scene: FilmScene, weapons: dict, version: str = ENGINE_VERSION) -> str:
    if episode.painted:  # dựng từ khung vẽ: chỉ phụ thuộc các khung, lời đọc và phụ đề
        from .frames import plan as painter

        shots = [{k: s[k] for k in ("id", "key", "file", "move", "seconds", "sfx", "act") if k in s} for s in painter.scene(project, episode, scene, weapons)] if scene.beats else []
        lines_ = [[a, b, c.model_dump() if c else None, *rest] for a, b, c, *rest in lines(project, scene)]
        look = [scene.background, scene.hour, scene.rain, scene.air, scene.ambient, scene.caption.strip()]
        return digest("khung", FRAMES_VERSION, shots, lines_, look, sub_of(episode, scene), *shape(project), *sub_scale(episode))
    recent = version in (ENGINE_VERSION, "22", "21", "20", "19", "18", "17", "16", "15", "14", "13", "12", "11", "10", "9", "8")
    if not recent:
        weapons = weapons.get(OLD, weapons)
    elif version not in (ENGINE_VERSION, "22", "21", "20", "19", "18", "17", "16", "15", "14"):
        weapons = weapons.get(UNHEALED, weapons)
    seated = recent or version in ("7", "6")  # từ bản 6 mới nhớ chỗ đứng
    if version == "6":  # bản 6 chưa nhớ hướng đi của cả chuyến
        weapons = {k: v for k, v in weapons.items() if k != HEADING}
    elif not seated:
        weapons = bare(weapons)
    data = scene_content(scene)
    for k in ("title", "context", "music"):
        data.pop(k)
    old = version == "1"  # bản trước chưa nhớ vết thương và phe
    ids = cast_ids(scene, None if old else weapons)
    one = project.voice_mode == "narration"  # một giọng: đổi giọng nhân vật không ảnh hưởng gì
    told = recent and bool(scene.caption.strip())  # từ bản 8 người kể đọc cả dòng chữ hiện trên hình
    narrator = project.narrator.model_dump() if told or any(b.type == "narrate" or one and b.type == "say" for b in scene.beats) else None
    last = finale(episode)
    return digest(version, data, _cast(project, ids, not one, scene), _carried(weapons, ids, (AWAKE,) if old else MARKS, seated), *([last] if version == ENGINE_VERSION and any(b.id == last for b in scene.beats) else []), narrator, sub_of(episode, scene), *shape(project), *sub_scale(episode))


def video_dir(project: FilmProject, episode: FilmEpisode, scene: FilmScene, weapons: dict) -> Path:
    """Thư mục video của cảnh. Chưa dựng bằng cách vẽ mới mà còn bản dựng từ cách vẽ trước thì dùng tạm bản đó."""
    all_ = [scene_dir(project.id, scene.id) / f"phim-{video_hash(project, episode, scene, weapons, v)}" for v in ((ENGINE_VERSION,) if episode.painted else (ENGINE_VERSION, *OLD_VERSIONS))]
    return next((d for d in all_ if (d / "scene.mp4").is_file()), all_[0])


def scene_dir(project_id: str, scene_id: str) -> Path:
    return project_dir(project_id) / "scenes" / scene_id


def url(path: Path) -> str:
    """Địa chỉ xem file; giao diện tự ghép địa chỉ máy chủ."""
    if path.is_relative_to(OUTPUTS_DIR):
        return f"/outputs/{path.relative_to(OUTPUTS_DIR).as_posix()}"
    for pid, folder in [*_looking.get().items(), *((k, Path(v["path"])) for k, v in places().items())]:
        if path.is_relative_to(folder):
            return f"/api/film/files/{pid}/{quote(path.relative_to(folder).as_posix())}"
    raise FilmError("Không tìm thấy file của phim.")


def seats(scene: FilmScene, weapons: dict) -> list[str]:
    """Những người đứng sẵn lúc mở cảnh, từ trái sang phải."""
    beats, known = plan([b.model_dump() for b in scene.beats], weapons, scene.model_dump(exclude={"beats"})), set(cast_ids(scene, weapons))
    foes = {k[:-1] for k in weapons if k.endswith(FOE)} & known or infer_foes(beats, known, weapons.get(ORDER) or [])
    return line_up(present(beats, known, weapons, (), scene.row), beats, weapons, foes, known, scene.row)


def painted_part(project_id: str, shots: list[dict]) -> float:
    """Cảnh đã vẽ được mấy phần, 1 là đủ hình."""
    from .frames import paint

    keys = {s["key"] for s in shots if "key" in s}
    return round(1 - len(paint.missing(project_id, shots)) / len(keys), 3) if keys else 1.0


def painted_view(project: FilmProject, episode: FilmEpisode, scene: FilmScene, weapons: dict) -> list[dict]:
    """Các khung của cảnh cho trang làm việc: thuộc bước nào, đã có hình chưa."""
    from .frames import paint, plan as painter

    out = []
    for s in painter.scene(project, episode, scene, weapons) if scene.beats else []:
        file = paint.picture(project.id, s)
        if file:
            out.append({"id": s["id"], "beat": s["beat"], "url": url(file) if file.is_file() else None, "own": "file" in s, "prop": bool(s.get("prop"))})
    return out


def scene_states(project: FilmProject, episode: FilmEpisode) -> list[dict]:
    weapons, links, leaps = start_weapons(project, episode.id), flow.mend(episode.scenes), flow.jumps(episode.scenes, {p.id: p.name for p in project.places})
    out = []
    for s in episode.scenes:
        base, folder = scene_dir(project.id, s.id), video_dir(project, episode, s, weapons[s.id])
        panels, video, info = panels_dir(project, s, weapons[s.id]), folder / "scene.mp4", {}
        if (panels / "panels.json").is_file():
            heads = json.loads((panels / "panels.json").read_text(encoding="utf-8"))
            info = {b: {"url": url(panels / f"{b}.jpg"), "heads": h} for b, h in heads.items()}
        frames = painted_view(project, episode, s, weapons[s.id]) if episode.painted else None
        if frames is not None:
            info = {x["beat"]: {"url": x["url"], "heads": {}} for x in sorted(reversed(frames), key=lambda x: not x["prop"]) if x["url"] and x["beat"]}
        seconds = 0.0
        if video.is_file():
            seconds = json.loads((video.parent / "info.json").read_text(encoding="utf-8"))["frames"] / 30
        out.append({
            "id": s.id, "guess": round(timing.scene_seconds(project, s), 1), "approved": bool(s.approved_hash) and s.approved_hash == approval_hash(s),
            "panels_ready": not s.beats or (all(x["url"] for x in frames) if episode.painted else pictured(panels, s)), "panels": info, "frames": frames,
            "video_url": url(video) if video.is_file() else None, "seconds": round(seconds, 1),
            "old_look": video.is_file() and folder.name != f"phim-{video_hash(project, episode, s, weapons[s.id])}",
            "has_old_video": not video.is_file() and any(base.glob("phim-*/scene.mp4")),
            "weapons": {k: v for k, v in weapons[s.id].items() if k in cast_ids(s)},
            "wounds": {k: weapons[s.id][k + WOUND] for k in cast_ids(s) if weapons[s.id].get(k + WOUND)},
            "place_fix": links.get(s.id), "place_note": leaps.get(s.id) or "", "row": seats(s, weapons[s.id]),
            "awake": {k: weapons[s.id][k + AWAKE] for k in cast_ids(s) if k + AWAKE in weapons[s.id]},
        })
    return out


def music_of(scene: SceneMusic) -> dict:
    return {k: getattr(scene, k) for k in SceneMusic.model_fields}


def episode_hash(project: FilmProject, episode: FilmEpisode) -> str:
    weapons = start_weapons(project, episode.id)
    number = project.episodes.index(episode) + 1
    return digest(MUSIC_VERSION, joins.VERSION, [joins.how(a, b) for a, b in zip(episode.scenes, episode.scenes[1:])], [[video_dir(project, episode, s, weapons[s.id]).name, music_of(s)] for s in episode.scenes],
                  [project.name, episode.title, number] if episode.title_card else None,
                  *([project.logo.model_dump()] if project.logo else []), *([outro_key(project)] if project.outro else []),
                  *([[CLOSING_VERSION, episode.end_text.strip()]] if episode.soft_end else []))


def outro_key(project: FilmProject) -> list:
    """Những gì làm đoạn mời đăng ký ở cuối tập khác đi."""
    o = project.outro
    return [OUTRO_VERSION, o.model_dump(), project.narrator.model_dump() if o.voiced and o.text.strip() else None]


def lines_hash(episode: FilmEpisode) -> str:
    """Dấu của mọi điều người xem nghe được, để biết lời đã đổi từ lần soát trước chưa."""
    return digest([[b.id, b.type, b.who, b.text.strip(), b.sound] for s in episode.scenes for b in s.beats if b.text.strip() or b.type == "wait"])


def apply_proof(episode: FilmEpisode, beat_ids: list[str]) -> None:
    """Nhận các câu sửa đã chọn. Người dùng vừa xem từng câu nên cảnh đã duyệt vẫn giữ dấu duyệt."""
    if not episode.proof or episode.proof.content_hash != lines_hash(episode):
        raise FilmError("Lời thoại đã đổi sau lần soát này. Hãy soát lại nhé.")
    picked = {i.beat_id: i for i in episode.proof.items if i.beat_id in beat_ids}
    for s in episode.scenes:
        approved = s.approved_hash and s.approved_hash == approval_hash(s)
        for b in s.beats:
            if b.id in picked:
                b.text, b.sound = picked[b.id].text or b.text, picked[b.id].sound or b.sound
        if approved:
            s.approved_hash = approval_hash(s)
    episode.proof = FilmProof(content_hash=lines_hash(episode))


def swap_in(tmp: Path, folder: Path) -> None:
    """Đưa thư mục vừa làm xong vào chỗ chính thức. OneDrive hay trình diệt virus có thể giữ file trong chốc lát nên phải thử lại."""
    for wait in (.1, .3, .6, 1.2, 2.4, 0):
        wipe(folder)
        try:
            os.replace(tmp, folder)
            return
        except PermissionError:
            time.sleep(wait)
    shutil.copytree(tmp, folder, dirs_exist_ok=True)
    wipe(tmp)


def script_hash(episode: FilmEpisode) -> str:
    return digest([approval_hash(s) for s in episode.scenes])


def episode_view(project: FilmProject, episode: FilmEpisode) -> dict:
    """Mọi thứ trang làm việc của một tập cần."""
    from .newcomers import cards  # newcomers dùng lại store

    out = episode.output
    ready = out and (project_dir(project.id) / out.file).is_file()
    return {
        "project": project.model_dump(exclude={"episodes"}),
        "number": project.episodes.index(episode) + 1,
        "episode": episode.model_dump(),
        "states": scene_states(project, episode),
        "newcomers": cards(project, episode),
        "unpainted": places_of_film.unpainted(project, episode),
        "proofed": bool(episode.proof) and episode.proof.content_hash == lines_hash(episode),
        "review_stale": bool(episode.review) and episode.review.content_hash != script_hash(episode),
        "output_url": url(project_dir(project.id) / out.file) if ready else None,
        "output_stale": bool(ready) and out.content_hash != episode_hash(project, episode),
    }
