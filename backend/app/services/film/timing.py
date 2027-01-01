"""Ước tính thời lượng từ kịch bản, trước khi đọc giọng và dựng hình.

Các con số đo từ phim đã dựng thật; sai lệch cả tập khoảng một phần mười.
"""
from app.schemas.film import FilmEpisode, FilmProject, FilmScene

from . import joins

WORDS = 3.6  # tiếng mỗi giây ở tốc độ đọc 1,0
FIXED = {"enter": 2.1, "leave": 1.7, "special": 5.3, "finish": 4.0, "awaken": 3.9, "fall": 2.4, "get_up": 1.8, "kneel": 1.2,
         "break_weapon": 2.5, "get_weapon": 1.6, "calm_down": 1.4, "hurt": 1.8, "heal": 2.0, "train": 3.9, "give": 3.0, "pet": 4.6}
DOING = {"look": 2.2, "search": 3.0, "tend": 3.4, "lift": 2.8, "ready": 1.6, "bow": 1.8, "walk": 3.2, "shield": 1.8, "touch": 2.6, "soak": 3.4, "tremble": 2.4, "hide": 3.0, "clench": 2.0, "droop": 2.2}
SCENE = 1.0


def closing_seconds(text: str) -> float:
    """Đoạn khép tập: ở lại với nhân vật một nhịp rồi tối dần; có chữ thì thêm lúc để đọc."""
    return 5.2 if text.strip() else 3.2


def beat_seconds(b, speeds: dict[str, float], narrator: float) -> float:
    if b.type in ("say", "narrate"):
        n = len(b.text.split())
        speed = narrator if b.type == "narrate" else speeds.get(b.who or "", 1.0)
        return n / (WORDS * speed) + .75 if n else 0
    if b.type == "fight":
        return 13.4 if b.length == "long" else 7.6
    if b.type == "mob":
        return 4.4 + .55 * b.shots + (1.6 if b.form else 0) + (2.6 if b.death and b.shots > 1 else 0)
    if b.type == "shoot":
        return 3.4 + .47 * b.shots
    if b.type == "wait":
        return b.seconds
    if b.type == "act":
        return DOING.get(b.doing or "look", 2.2)
    return FIXED.get(b.type, 1.5)


def scene_seconds(project: FilmProject, scene: FilmScene) -> float:
    speeds = {c.id: project.narrator.speed if project.voice_mode == "narration" else c.voice.speed for c in project.characters}
    told = max(0, len(scene.caption.split()) / (WORDS * project.narrator.speed) - .7) if scene.caption.strip() else 0  # người kể đọc dòng chữ hiện
    return SCENE + told + sum(beat_seconds(b, speeds, project.narrator.speed) for b in scene.beats)


def episode_seconds(project: FilmProject, episode: FilmEpisode) -> float:
    return sum(scene_seconds(project, s) for s in episode.scenes) + joins.added_seconds(episode.scenes) + (3 if episode.title_card else 0) + (closing_seconds(episode.end_text) if episode.soft_end and episode.scenes else 0) + (max(5.5, 2 + len(project.outro.text.split()) / 3.4) if project.outro else 0)
