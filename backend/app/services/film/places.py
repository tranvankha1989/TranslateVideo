"""Bối cảnh riêng của phim: mỗi nơi một bức tranh do người dùng nhờ AI vẽ, mọi cảnh ở nơi đó dùng chung bức ấy.

Nơi do AI viết kịch bản tự thiết kế nằm trong project.places. Phim chưa khai nơi nào thì mỗi nơi chốn có sẵn của app cũng tính là một nơi (mã "noi_..."), nên phim cũ dùng được ngay.
"""
import hashlib
from collections import Counter
from typing import Optional

from app.schemas.film import FilmEpisode, FilmPlace, FilmProject, FilmScene

from .engine.deep import is_place

BAY = ("sunset", "dawn", "night")
UNTIMED = ("red", "abyss", "storm", "harbor", "cave", "hall")  # trời ở đây lúc nào cũng vậy nên chỉ cần một bức
NATURAL = {"sunset": "dusk", "night": "night"}
SLOTS = {"any": "", "day": "ban ngày", "dusk": "chiều tối", "night": "ban đêm"}
THINGS = {"table": "bàn", "stool": "ghế", "crate": "thùng gỗ", "jar": "vò"}
MOST = 40

# Nơi có sẵn: (tên, trong nhà, đồ vỡ được, lời tả cho AI vẽ)
PRESETS = {
    "bay": ("Vịnh đá bên biển", False, (), "a rocky sea bay: a flat grassy cliff top in front, calm sea and layered rock islands behind, one crooked old pine at the left side"),
    "harbor": ("Bến thuyền đêm", False, ("crate", "jar"), "an old wooden fishing harbour at night: a wide plank pier in front, moored wooden boats with lanterns at both sides, dark calm water and distant hills behind"),
    "bamboo": ("Rừng trúc", False, (), "a deep bamboo forest: a wide clearing of packed earth and fallen bamboo leaves in front, tall thick bamboo stalks at both sides, misty bamboo rows fading into the distance"),
    "snow": ("Núi tuyết", False, (), "a snowy mountain pass: a flat field of packed snow in front, snow-covered pines and rocks at both sides, jagged white peaks behind"),
    "red": ("Vùng trời đỏ máu", False, (), "a cursed wasteland under a blood-red sky: flat cracked dark ground in front, twisted dead trees and black rocks at both sides, a huge dim red sun and black mountains behind"),
    "abyss": ("Ma vực dung nham", False, (), "a demonic lava chasm: a wide flat platform of dark basalt in front, jagged black rock spires at both sides, glowing lava rivers and falls far behind"),
    "ruins": ("Chiến trường tàn", False, (), "an abandoned ancient battlefield: flat trampled earth in front, broken stone walls, torn banners and old swords stuck in the ground at both sides, a ruined fortress on the horizon"),
    "storm": ("Nơi giông bão", False, (), "a windswept highland in a violent storm: flat wet grass and stone in front, bent trees at both sides, heavy black clouds with distant lightning behind"),
    "forest": ("Rừng già", False, (), "an ancient forest: a flat mossy clearing in front, giant old trees with thick roots at both sides, layers of misty trunks behind"),
    "village": ("Làng quê", False, ("jar",), "a quiet ancient village: a wide dirt yard in front, thatched wooden houses, bamboo fences and haystacks at both sides, rice fields and green hills behind"),
    "street": ("Phố cổ", False, ("crate", "jar"), "an ancient town street: a wide stone-paved road in front, two-storey wooden shops with tiled roofs and hanging lanterns at both sides, a town gate far behind"),
    "camp": ("Doanh trại", False, ("crate", "jar"), "an ancient army camp: flat trampled earth in front, leather tents, weapon racks and banners at both sides, a wooden palisade and mountains behind"),
    "hall": ("Đại điện", True, ("table", "jar"), "inside a grand ancient palace hall: a wide polished floor in front, thick red wooden pillars in two rows, carved beams and hanging lanterns, tall lattice doors at the far end"),
    "cave": ("Hang động", False, (), "inside a huge crystal cave: a flat stone floor in front, stalagmites and faint blue glowing crystals at both sides, a tall dark passage with a shaft of light far behind"),
    "peak": ("Đỉnh núi trên mây", False, (), "a mountain summit above the clouds: a flat stone terrace in front, twisted pines and boulders at both sides, a sea of clouds with other peaks behind"),
    "river": ("Bờ suối", False, (), "a forest stream bank: flat grass in front, big trees and mossy rocks at both sides, a clear stream crossing behind and a small waterfall in the distance"),
    "desert": ("Sa mạc", False, (), "a vast desert: flat wind-rippled sand in front, weathered rock pillars and dry shrubs at both sides, tall dunes and a far broken watchtower behind"),
}
LIGHT = {"any": "", "day": " Clear daytime light.", "dusk": " Late dusk: warm orange horizon, long shadows, sky turning purple.", "night": " Night: deep blue sky, a full moon, cool moonlight, still easy to see."}


def preset(background: str) -> str:
    return "noi_" + ("bay" if background in BAY else background)


def virtual(pid: str) -> Optional[FilmPlace]:
    row = PRESETS.get(pid.removeprefix("noi_")) if pid.startswith("noi_") else None
    if not row:
        return None
    key = pid.removeprefix("noi_")
    return FilmPlace(id=pid, name=row[0], base="sunset" if key == "bay" else key, inside=row[1], things=list(row[2]), prompt=row[3])


def code(name: str) -> str:
    """Mã tính từ tên nên đọc lại cùng một kịch bản vẫn ra đúng nơi đó."""
    from .profiles import _fold
    return "n_" + hashlib.md5(_fold(name).encode()).hexdigest()[:10]


def find(project: FilmProject, pid: Optional[str]) -> Optional[FilmPlace]:
    return next((p for p in project.places if p.id == pid), None) or virtual(pid or "")


def of(project: FilmProject, scene: FilmScene) -> FilmPlace:
    """Cảnh này diễn ra ở nơi nào."""
    mine = find(project, scene.place) if scene.place else None
    return mine or find(project, preset(scene.background))


def slot(place: FilmPlace, background: str, hour: Optional[str]) -> str:
    """Cần bức vẽ vào giờ nào."""
    if place.inside or background in UNTIMED:
        return "any"
    return hour or NATURAL.get(background, "day")


def picture(place: FilmPlace, want: str) -> Optional[str]:
    """Đúng giờ thì dùng ngay; thiếu bức chiều, đêm thì lấy bức ban ngày để app tự làm tối. Bức đêm thì không giả làm ngày được."""
    have = place.images
    return have.get(want) or (have.get("any") or have.get("day") or (have.get("dusk") if want == "night" else None) if want != "any" else next(iter(have.values()), None))


def sync(project: FilmProject) -> None:
    """Cảnh nào ở nơi đã có tranh thì dùng tranh đó. Ảnh nền người dùng tự chọn riêng cho cảnh thì để nguyên."""
    from .store import approval_hash

    for e in project.episodes:
        for s in e.scenes:
            mine = find(project, s.place) if s.place else None
            if s.place and (mine is None or mine.base != s.background):  # người dùng đã đổi sang nơi khác
                s.place = mine = None
            own = bool(s.background_image) and not is_place(s.background_image)
            p = mine or find(project, preset(s.background))
            name = None if own or p is None else picture(p, slot(p, s.background, s.hour))
            pics = {}
            for k in sorted({x.place for b in s.beats if b.type == "narrate" for x in b.pics if x.place and not x.image}):
                at = [find(project, preset(k)), *([mine] if mine and mine.base == k else []), *(x for x in project.places if x.base == k)]
                got = next((g for x in at if x and (g := picture(x, slot(x, k, None)))), None)
                if got:
                    pics[k] = got
            spot = ({"floor": "water" if p.water else "ground", "things": list(p.things)} if name else {}) | ({"pics": pics} if pics else {})
            image = s.background_image if own else name
            if (image, spot or None) == (s.background_image, s.spot):
                continue
            kept = s.approved_hash and s.approved_hash == approval_hash(s)
            if image != s.background_image:
                s.background_frame = None
            s.background_image, s.spot = image, spot or None
            if kept:  # thêm tranh nền không phải là sửa kịch bản
                s.approved_hash = approval_hash(s)


# ── Câu lệnh vẽ ─────────────────────────────────────────────────────────────
STYLE = ("Style: high-end Chinese manhua / anime film background, crisp confident black ink outlines, clean cel shading with rich detail, every part sharp from front to back. "
         "Not watercolor, not blurry, no soft focus, no photo look, no 3D render look.")


def drawing(place: FilmPlace, want: str, aspect: str, again: bool = False) -> str:
    """Câu lệnh hoàn chỉnh để dán vào Gemini. again: đã có một bức của nơi này, vẽ lại đúng nơi đó vào giờ khác."""
    shape = "Square 1:1 image" if aspect == "portrait" else "Wide 16:9 image"
    light = LIGHT[want]
    if again:
        return (f"Look at the picture I attached. Draw exactly the same place again: same camera, same layout, same trees, rocks and buildings, same line style, same {shape.lower()}. "
                f"Change only the time of day.{light} No people, no animals, no text, no watermark, no border. Highest resolution.")
    scene = place.prompt.strip().rstrip(".") or place.text.strip() or place.name
    scene = scene[0].upper() + scene[1:]
    ground = "The lower 40% is open calm water seen from just above, empty" if place.water else "The lower 40% is flat empty floor" if place.inside else "The lower 40% is flat empty ground"
    room = " Straight-on view into the room with one central vanishing point, side walls, ceiling and far wall all visible. Every window and door is closed or covered with paper: no sky, no sun and no outdoors can be seen, because the same picture is used for day and night." if place.inside else ""
    return (f"Background art for an animated film, no characters. {scene}.{light}\n{STYLE}\n"
            f"Composition: {shape}, eye-level camera looking straight ahead, horizon slightly below the middle.{room} {ground}, so characters can stand and fight there later. "
            "Tall things stand only at the left and right sides, the middle stays open and shows depth: near, middle and far layers clearly separated.\n"
            "No people, no animals, no text, no letters, no watermark, no border, no frame. Highest resolution.")


def unpainted(project: FilmProject, episode: FilmEpisode, scenes: Optional[list[FilmScene]] = None) -> list[dict]:
    """Nơi của tập này còn thiếu tranh, ở những cảnh nào, tập trước đã tới chưa: để báo cho người dùng biết mà vẽ."""
    before = project.episodes[:next((k for k, e in enumerate(project.episodes) if e.id == episode.id), len(project.episodes))]
    known = {of(project, s).id for e in before for s in e.scenes}
    painted = any(p.images for p in project.places)
    rows: dict[str, dict] = {}
    for n, s in enumerate(episode.scenes if scenes is None else scenes, 1):
        p = of(project, s)
        if s.background_image and not is_place(s.background_image) or picture(p, slot(p, s.background, s.hour)):
            continue
        if p.id.startswith("noi_") and not painted:  # phim chỉ dùng nền có sẵn của app thì không nhắc
            continue
        rows.setdefault(p.id, {"id": p.id, "name": p.name, "scenes": [], "new": p.id not in known})["scenes"].append(n)
    return list(rows.values())


def table(project: FilmProject) -> list[dict]:
    """Danh sách nơi của phim cho trang Bối cảnh: nơi nào dùng ở cảnh nào, cần bức giờ nào, câu lệnh vẽ từng bức."""
    uses: dict[str, Counter] = {}
    seen: dict[str, dict[int, list[int]]] = {}
    for k, e in enumerate(project.episodes, 1):
        for n, s in enumerate(e.scenes, 1):
            if s.background_image and not is_place(s.background_image):
                continue
            p = of(project, s)
            uses.setdefault(p.id, Counter())[slot(p, s.background, s.hour)] += 1
            seen.setdefault(p.id, {}).setdefault(k, []).append(n)
    rows = []
    for pid in [*uses, *(p.id for p in project.places if p.id not in uses)]:
        p, need = find(project, pid), uses.get(pid) or Counter()
        order = [k for k in SLOTS if need[k] or k in p.images] or ["any" if p.inside or p.base in UNTIMED else "day"]
        first = next((k for k in order if k in p.images), max(order, key=lambda k: need[k]))
        order = [first, *(k for k in order if k != first)]
        rows.append({"id": pid, "name": p.name, "text": p.text, "inside": p.inside, "own": not pid.startswith("noi_"),
                     "scenes": sum(need.values()), "where": "; ".join(f"Tập {k}: cảnh {', '.join(map(str, v))}" for k, v in seen.get(pid, {}).items()),
                     "slots": [{"hour": k, "label": SLOTS[k], "scenes": need[k], "image": p.images.get(k), "prompt": drawing(p, k, project.aspect, k != first), "again": k != first,
                                "covered": bool(picture(p, k))} for k in order]})
    return sorted(rows, key=lambda r: -r["scenes"])


def put_image(project: FilmProject, pid: str, want: str, name: Optional[str]) -> None:
    from .store import FilmError

    p = next((x for x in project.places if x.id == pid), None)
    if p is None:
        p = virtual(pid)
        if p is None or len(project.places) >= MOST:
            raise FilmError("Không tìm thấy nơi này trong phim.")
        project.places.append(p)
    if name:
        p.images[want] = name
    else:
        p.images.pop(want, None)
        if not p.images and pid.startswith("noi_"):
            project.places.remove(p)


def merge(project: FilmProject, new: list[FilmPlace]) -> None:
    """Thêm nơi kịch bản mới khai. Nơi đã có thì giữ hình; đã có hình rồi thì lời tả cũng giữ cho khớp hình."""
    for n in new:
        old = next((p for p in project.places if p.id == n.id), None)
        if old is None:
            if len(project.places) < MOST:
                project.places.append(n.model_copy(update={"images": {}}))
        elif not old.images:
            project.places[project.places.index(old)] = n.model_copy(update={"images": {}})
