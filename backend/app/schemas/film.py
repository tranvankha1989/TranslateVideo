"""
app/schemas/film.py
───────────────────
Schema cho tính năng Làm phim người que: dự án → nhân vật + các tập → phân cảnh → từng bước.
"""
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

Color = str
Weapon = Literal["none", "sword", "broken", "staff", "guns"]
BeatType = Literal["say", "narrate", "enter", "leave", "fight", "shoot", "special", "finish", "fall", "get_up",
                   "kneel", "break_weapon", "get_weapon", "wait"]
Emotion = Literal["normal", "calm", "angry", "sad", "scared", "surprised"]
Background = Literal["sunset", "dawn", "night", "harbor", "bamboo", "snow", "red"]
Music = Literal["none", "sad", "tense", "battle", "memory", "epic", "hope"]
HEX = r"^#[0-9a-fA-F]{6}$"
FILE_NAME = r"^[a-z0-9_]+\.(png|jpg)$"


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


class FilmVoice(_Model):
    voice_id: str = Field(default="", max_length=120)
    pitch: float = Field(default=0, ge=-6, le=6)
    speed: float = Field(default=1.0, ge=.7, le=1.4)


class FilmLook(_Model):
    mode: Literal["design", "head", "body"] = "design"
    size: Literal["adult", "child"] = "adult"
    color: Color = Field(default="#1c2032", pattern=HEX)
    hat: bool = False
    hair: Literal["none", "white", "spiky", "top", "fire"] = "none"
    hair_color: Color = Field(default="#dedee6", pattern=HEX)
    beard: bool = False
    scarf: Optional[str] = Field(default=None, pattern=HEX)
    head_image: Optional[str] = Field(default=None, pattern=FILE_NAME)
    body_image: Optional[str] = Field(default=None, pattern=FILE_NAME)
    joints: dict[str, tuple[float, float]] = Field(default_factory=dict)


class FilmCharacter(_Model):
    id: str = Field(default_factory=lambda: new_id("nv"), max_length=40)
    name: str = Field(min_length=1, max_length=60)
    personality: str = Field(default="", max_length=400)
    address: str = Field(default="", max_length=200)  # cách xưng hô
    status: str = Field(default="", max_length=400)   # tình trạng tới tập gần nhất
    weapon: Weapon = "none"                            # vũ khí lúc bắt đầu phim
    look: FilmLook = Field(default_factory=FilmLook)
    voice: FilmVoice = Field(default_factory=FilmVoice)


class FilmBeat(_Model):
    id: str = Field(default_factory=lambda: new_id("b"), max_length=40, pattern=r"^[A-Za-z0-9_]+$")
    type: BeatType
    who: Optional[str] = Field(default=None, max_length=40)
    target: Optional[str] = Field(default=None, max_length=40)
    text: str = Field(default="", max_length=400)
    emotion: Emotion = "normal"
    side: Literal["left", "right"] = "left"
    run: bool = False
    weapon: Weapon = "none"
    result: Optional[Literal["hit", "miss", "block"]] = None
    shots: int = Field(default=5, ge=1, le=10)
    length: Literal["short", "long"] = "short"
    seconds: float = Field(default=1.2, ge=.3, le=6)
    take: int = Field(default=0, ge=0, le=999)  # số lần "đọc lại"


class FilmScene(_Model):
    id: str = Field(default_factory=lambda: new_id("c"), max_length=40, pattern=r"^[A-Za-z0-9_]+$")
    title: str = Field(default="", max_length=120)
    context: str = Field(default="", max_length=800)  # mô tả ngữ cảnh
    background: Background = "sunset"
    background_image: Optional[str] = Field(default=None, pattern=FILE_NAME)
    rain: bool = False
    prop: Literal["none", "burning_temple"] = "none"
    caption: str = Field(default="", max_length=60)
    music: Music = "tense"
    beats: list[FilmBeat] = Field(default_factory=list, max_length=40)
    approved_hash: str = Field(default="", max_length=64)


class ReviewNote(_Model):
    scene_id: str = ""
    severity: Literal["high", "low"] = "low"
    problem: str = Field(max_length=500)
    fix: str = Field(default="", max_length=500)


class FilmReview(_Model):
    score: float = 0
    verdict: str = ""
    notes: list[ReviewNote] = Field(default_factory=list)
    content_hash: str = ""


class FilmOutput(_Model):
    file: str
    content_hash: str
    seconds: float = 0
    created_at: str = ""


class FilmEpisode(_Model):
    id: str = Field(default_factory=lambda: new_id("tap"))
    title: str = Field(default="", max_length=120)
    idea: str = Field(default="", max_length=3000)
    summary: str = Field(default="", max_length=1500)
    title_card: bool = True
    subtitles: bool = True
    scenes: list[FilmScene] = Field(default_factory=list, max_length=30)
    review: Optional[FilmReview] = None
    output: Optional[FilmOutput] = None


class FilmProject(_Model):
    id: str = Field(default_factory=lambda: new_id("phim"))
    name: str = Field(min_length=1, max_length=120)
    story: str = Field(default="", max_length=3000)
    threads: list[str] = Field(default_factory=list, max_length=30)  # chuyện còn dang dở
    narrator: FilmVoice = Field(default_factory=FilmVoice)
    characters: list[FilmCharacter] = Field(default_factory=list, max_length=20)
    episodes: list[FilmEpisode] = Field(default_factory=list, max_length=100)
    created_at: str = ""
    updated_at: str = ""


# ── Yêu cầu từ giao diện ────────────────────────────────────────────────────
class CreateFilmRequest(_Model):
    name: str = Field(default="", max_length=120)
    story: str = Field(default="", max_length=3000)
    sample: bool = False


class UpdateFilmRequest(_Model):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    story: Optional[str] = Field(default=None, max_length=3000)
    threads: Optional[list[str]] = None
    narrator: Optional[FilmVoice] = None


class UpdateEpisodeRequest(_Model):
    title: Optional[str] = Field(default=None, max_length=120)
    idea: Optional[str] = Field(default=None, max_length=3000)
    summary: Optional[str] = Field(default=None, max_length=1500)
    title_card: Optional[bool] = None
    subtitles: Optional[bool] = None
    scenes: Optional[list[FilmScene]] = Field(default=None, max_length=30)


class CreateEpisodeRequest(_Model):
    title: str = Field(default="", max_length=120)
    idea: str = Field(default="", max_length=3000)


class ApproveRequest(_Model):
    scene_ids: list[str]
    approved: bool = True


class SceneIdsRequest(_Model):
    scene_ids: list[str] = Field(default_factory=list)


class AiRequest(_Model):
    action: Literal["write", "rewrite_scene", "fix", "review", "wrap_up"]
    instruction: str = Field(default="", max_length=3000)
    scene_id: Optional[str] = None
    minutes: float = Field(default=2, ge=.5, le=8)
    api_key: Optional[str] = None


class CharacterPreviewRequest(_Model):
    character: FilmCharacter

    @field_validator("character", mode="before")
    @classmethod
    def _name(cls, v):
        return {**v, "name": v.get("name") or "x"} if isinstance(v, dict) else v


class ReadLineRequest(_Model):
    text: str = Field(min_length=1, max_length=400)
    voice: FilmVoice
    emotion: Emotion = "normal"
    take: int = Field(default=0, ge=0, le=999)
