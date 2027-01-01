"""
app/schemas/film.py
───────────────────
Schema cho tính năng Làm phim anime: dự án → nhân vật + các tập → phân cảnh → từng bước.
"""
from typing import Annotated, Literal, Optional
from uuid import uuid4

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator
from typing_extensions import TypedDict


def _weapon(value: str) -> str:
    from app.services.film.engine.arms import ARMS, base  # nạp muộn vì gói film cần schema này

    if base(value) not in ARMS and value not in ("none", "guns"):
        raise ValueError("Vũ khí này không có trong kho.")
    return value


Color = str
Weapon = Annotated[str, AfterValidator(_weapon)]
BeatType = Literal["say", "narrate", "enter", "leave", "fight", "shoot", "special", "finish", "fall", "get_up",
                   "kneel", "break_weapon", "get_weapon", "awaken", "calm_down", "wait", "hurt", "heal", "train", "give", "act", "pet", "mob"]  # pet: thú cưng của who tung chiêu form, result hit = đánh target, block = đỡ chiêu của target, trống = chữa cho target
Emotion = Literal["normal", "calm", "angry", "sad", "scared", "surprised"]
Hour = Literal["day", "dusk", "night"]
Background = Literal["sunset", "dawn", "night", "harbor", "bamboo", "snow", "red", "abyss", "ruins", "storm",
                     "forest", "village", "street", "camp", "hall", "cave", "peak", "river", "desert"]
Sign = Literal["demon", "army", "seal", "village", "burning", "sect", "dragon", "rift", "relic", "war", "omen",
               "heroes", "faceoff", "duel", "spell", "power", "journey", "fly", "train", "wounded", "mourn", "stand"]  # dòng đầu là tranh, dòng sau do nhân vật diễn
MAX_PICS = 4
Air = Literal["wind", "snow", "leaves", "petals", "fog", "thunder", "embers", "fireflies", "dust"]  # mưa và chùa cháy lưu ở rain, prop như bản cũ
Music = Literal["none", "sad", "tense", "battle", "memory", "epic", "hope", "love", "intro"]
Face = Literal["normal", "talk", "closed", "angry", "angry_talk", "sad", "sad_talk", "scared", "surprised"]
Move = Literal["beam", "bolt", "ball", "bind", "sky", "rain", "spikes", "tornado", "wave", "slash", "summon", "drop", "clone", "array"]
Thing = Literal["table", "stool", "crate", "jar"]
Gender = Literal["", "male", "female"]
Condition = Literal["", "alive", "hurt", "dead", "missing"]
HEX = r"^#[0-9a-fA-F]{6}$"
MAX_FORMS = 20
MAX_SOURCE = 60_000  # ký tự nguyên văn tối đa của một tập
FILE_NAME = r"^[a-z0-9_]+\.(png|jpg)$"
SONG_NAME = r"^nhac_[a-z0-9]+\.ogg$"


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


class FilmVoice(_Model):
    voice_id: str = Field(default="", max_length=120)
    pitch: float = Field(default=0, ge=-6, le=6)
    speed: float = Field(default=1.0, ge=.7, le=1.4)


class FilmForm(_Model):
    """Một hình thái sau khi thức tỉnh, mỗi cái một hệ sức mạnh."""
    id: str = Field(default_factory=lambda: new_id("ht"), max_length=40, pattern=r"^[A-Za-z0-9_]+$")
    name: str = Field(default="", max_length=40)
    element: Literal["lightning", "fire", "wind", "water", "earth", "ice", "poison", "light", "dark", "custom"] = "lightning"
    style: Optional[Literal["lightning", "fire", "wind", "water", "earth"]] = None  # kiểu hiệu ứng; trống là kiểu vốn có của hệ
    color: str = Field(default="#35e0ff", pattern=HEX)
    image: Optional[str] = Field(default=None, pattern=FILE_NAME)  # hình riêng; không có thì lấy awake_image đổi màu dấu ấn
    move: Optional[Move] = None  # cách tung chiêu; trống là theo hệ
    describe: str = Field(default="", max_length=300)  # diễn giải chiêu tung ra như thế nào
    icon: Optional[str] = Field(default=None, pattern=FILE_NAME)   # biểu tượng riêng: làm dấu ấn và bay quanh người
    thing: Optional[str] = Field(default=None, pattern=FILE_NAME)  # hình linh thú, thần binh hay cột trận mà chiêu gọi ra, xem conjure.py


class FilmGear(_Model):
    """Một món phụ kiện: loại, màu, cỡ và chỗ đặt (lệch so với chỗ vốn có)."""
    kind: str
    color: Optional[str] = Field(default=None, pattern=HEX)
    size: float = Field(default=1, ge=.4, le=2.2)
    x: float = Field(default=0, ge=-2, le=2)
    y: float = Field(default=0, ge=-2, le=2)

    @field_validator("kind")
    @classmethod
    def _known(cls, value):
        from app.services.film.engine.gear import GEAR

        if value not in GEAR:
            raise ValueError("Phụ kiện này không có trong kho.")
        return value


class PetSkill(_Model):
    """Một chiêu của thú cưng: đánh địch, che chắn cho chủ hoặc chữa thương."""
    id: str = Field(default_factory=lambda: new_id("tc"), max_length=40, pattern=r"^[A-Za-z0-9_]+$")
    name: str = Field(default="", max_length=40)
    does: Literal["attack", "guard", "heal"] = "attack"
    element: Literal["lightning", "fire", "wind", "water", "earth", "ice", "poison", "light", "dark", "custom"] = "light"
    style: Optional[Literal["lightning", "fire", "wind", "water", "earth"]] = None
    color: str = Field(default="#ffd633", pattern=HEX)
    move: Optional[Move] = None  # cách tung chiêu khi đánh địch; trống là theo hệ
    describe: str = Field(default="", max_length=300)


class FilmPet(_Model):
    """Thú cưng đi theo nhân vật, xem pets.py. Chưa có hình thì chỉ có trong kịch bản, chưa hiện trong phim."""
    name: str = Field(default="", max_length=40)
    way: Literal["run", "fly", "shoulder"] = "run"
    describe: str = Field(default="", max_length=400)
    image: Optional[str] = Field(default=None, pattern=FILE_NAME)
    size: float = Field(default=1, ge=.5, le=2.5)
    skills: list[PetSkill] = Field(default_factory=list, max_length=4)
    since: int = Field(default=1, ge=1, le=999)  # có mặt từ tập mấy; các tập trước đó giữ nguyên, không vẽ nó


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
    arm_image: Optional[str] = Field(default=None, pattern=FILE_NAME)  # tấm năm góc nhìn của vũ khí, xem weapon_art.py
    arm_kind: Optional[str] = Field(default=None, max_length=24)  # tấm đó vẽ món nào trong kho
    cape: Optional[str] = Field(default=None, pattern=HEX)            # màu áo choàng app tự vẽ
    cape_style: Optional[Literal["plain", "royal", "feather", "split", "bat", "flame", "star", "short"]] = None  # trống là gấu rách như bản cũ
    cape_trim: Optional[str] = Field(default=None, pattern=HEX)       # màu viền, hoa văn
    gear: list[FilmGear] = Field(default_factory=list, max_length=6)
    pet: Optional[FilmPet] = None
    awake_image: Optional[str] = Field(default=None, pattern=FILE_NAME)  # hình có dấu ấn, dùng chung cho các hình thái, cùng dáng với hình thường
    forms: list[FilmForm] = Field(default_factory=list, max_length=MAX_FORMS)
    joints: dict[str, tuple[float, float]] = Field(default_factory=dict)
    faces: dict[Face, Annotated[str, Field(pattern=FILE_NAME)]] = Field(default_factory=dict)  # các nét mặt thay cho đầu của body_image
    angles: dict[Literal["front", "back", "low", "high"], Annotated[str, Field(pattern=FILE_NAME)]] = Field(default_factory=dict)  # hình các góc quay, xem angles.py
    angles_of: Optional[str] = Field(default=None, pattern=FILE_NAME)  # các góc quay vẽ theo body_image nào, để nhắc khi hình chính đã đổi


class FilmCharacter(_Model):
    id: str = Field(default_factory=lambda: new_id("nv"), max_length=40)
    name: str = Field(min_length=1, max_length=60)
    personality: str = Field(default="", max_length=600)
    appearance: str = Field(default="", max_length=600)  # ngoại hình, để viết câu lệnh vẽ
    address: str = Field(default="", max_length=600)  # cách xưng hô
    status: str = Field(default="", max_length=600)   # tình trạng tới tập gần nhất
    role: str = Field(default="", max_length=60)  # viết tự do; bản cũ lưu main, ally, villain, side
    gender: Gender = ""                                # để chọn giọng; trống thì đoán theo tên, vai trò
    condition: Condition = ""                          # trống thì giao diện tự nhận theo lời ghi ở status
    weapon: Weapon = "none"                            # vũ khí lúc bắt đầu phim
    look: FilmLook = Field(default_factory=FilmLook)
    voice: FilmVoice = Field(default_factory=FilmVoice)
    own_voice: Optional[bool] = None  # người dùng tự chọn giọng; None là phim làm từ bản cũ, chưa ghi lại


class ImageFrame(_Model):
    """Cách đặt ảnh vào khung: phóng to bao nhiêu và lấy phần nào của ảnh."""
    x: float = Field(default=.5, ge=0, le=1)
    y: float = Field(default=.5, ge=0, le=1)
    zoom: float = Field(default=1, ge=1, le=3)


class Picture(_Model):
    """Một hình minh hoạ chiếu trong lúc người kể chuyện nói."""
    place: Optional[Background] = None
    sign: Optional[Sign] = None  # điều diễn ra ở nơi đó
    who: Optional[str] = Field(default=None, max_length=40)  # nhân vật diễn; trống thì app lấy nhóm nhân vật chính
    target: Optional[str] = Field(default=None, max_length=40)
    image: Optional[str] = Field(default=None, pattern=FILE_NAME)  # ảnh của người dùng, thay cho tất cả mục trên
    image_frame: Optional[ImageFrame] = None


Sound = Literal["thunder", "gale", "rock", "boom", "clang", "drum", "step", "splash",
                "wolf", "dog", "owl", "crow", "rooster", "horse", "gallop", "wings", "bats", "ghost", "zombie", "roar", "growl", "laugh", "scream", "baby", "door", "gong", "bell", "heart", "quake", "dark", "glow"]  # xem engine/noises.py
Ambient = Literal["birds", "insects", "frogs", "stream", "falls", "sea", "leaves", "breeze", "cave", "crowd", "fire", "spooky"]


Item = Literal["shard", "letter", "scroll", "book", "medicine", "token", "stone", "key", "food", "water", "coin", "box", "pouch"]  # xem engine/props.py

Doing = Literal["look", "search", "tend", "lift", "ready", "bow", "walk", "shield", "touch", "soak", "tremble", "hide", "clench", "droop"]  # việc nhỏ không phải đánh nhau, xem engine/doings.py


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
    mood: Optional[Literal["even", "test", "crush", "comeback", "guard", "fury", "mercy"]] = None  # tình thế của trận "fight"; trống thì app tự hiểu theo câu chuyện
    death: Optional[Literal["pierce", "behead", "halve", "flash", "flash_halve", "slain", "clone"]] = None  # "mob": có ghi là hạ sát cả toán, trống là chỉ đánh gục. "finish": truyện định cho target chết ngay ở đây, và chết kiểu gì; trống là chỉ bị đánh gục
    # "mob": who đánh dẹp shots người của vai quần chúng target
    seconds: float = Field(default=1.2, ge=.3, le=6)
    sound: Optional[Sound] = None  # tiếng động vang lên trong khoảng lặng
    how: Optional[Literal["sword", "sky", "blink", "leap"]] = None  # cách tới/đi: ngự kiếm, từ trời, dịch chuyển, khinh công; trống là đi bộ
    form: Optional[str] = Field(default=None, max_length=40)  # hình thái khi "awaken", chiêu dùng khi "special"
    take: int = Field(default=0, ge=0, le=999)  # số lần "đọc lại"
    item: Optional[Item] = None  # món đồ đưa tận tay khi "give"
    doing: Optional[Doing] = None  # làm việc gì khi "act"
    way: Optional[Literal["left", "right"]] = None  # "walk": đi về phía nào; trống là theo hướng của cả chuyến đi
    obstacle: Optional[Literal["rock", "door", "trees", "fog"]] = None  # "train": đánh vào vật gì; trống thì app tự hiểu theo lời thoại
    shield: Optional[str] = Field(default=None, max_length=40)  # chiêu "special": ai lao ra đỡ thay cho target
    area: bool = False  # chiêu "special": đánh trúng cả nhóm đứng quanh target
    pics: list[Picture] = Field(default_factory=list, max_length=MAX_PICS)  # hình chiếu lần lượt trong lời kể; trống thì giữ nguyên cảnh đang có
    frames: list[Annotated[str, Field(max_length=600)]] = Field(default_factory=list, max_length=8)  # khung vẽ: lời tả từng hình cho máy vẽ, xem draw/shots.py

    @model_validator(mode="before")
    @classmethod
    def _one_picture(cls, data):
        """Bản 3.19 chỉ có một hình cho mỗi câu kể, ghi thẳng vào bước."""
        if isinstance(data, dict) and not data.get("pics") and any(data.get(k) for k in ("place", "sign", "image")):
            return {**data, "pics": [{k: data.get(k) for k in ("place", "sign", "image", "image_frame")}]}
        return data


class SceneMusic(_Model):
    """Nhạc nền của một cảnh. Đổi nhạc không phải dựng lại hình."""
    music: Music = "tense"
    music_file: Optional[str] = Field(default=None, pattern=SONG_NAME)  # bài riêng của người dùng, thay cho nhạc có sẵn
    music_volume: float = Field(default=1, ge=0, le=2)
    music_follow: bool = True  # dồn lên khi đánh, lặng trước đòn quyết định rồi bùng lại


class Spot(TypedDict, total=False):
    floor: Literal["ground", "water"]
    things: list[Thing]
    pics: dict[Background, str]  # tranh dùng cho hình minh hoạ lời kể


class FilmPlace(_Model):
    """Một nơi của phim, thường do AI viết kịch bản tự thiết kế, có tranh riêng."""
    id: str = Field(max_length=40, pattern=r"^[A-Za-z0-9_]+$")
    name: str = Field(min_length=1, max_length=60)
    base: Background = "forest"  # nơi có sẵn giống nhất: cho tiếng nền, ánh sáng, và để vẽ tạm khi chưa có tranh
    inside: bool = False
    water: bool = False  # nhân vật đứng trên mặt nước
    things: list[Thing] = Field(default_factory=list, max_length=4)  # đồ đạc đánh trúng thì vỡ
    text: str = Field(default="", max_length=600)
    prompt: str = Field(default="", max_length=1500)  # lời tả cho AI vẽ, tiếng Anh
    images: dict[Literal["any", "day", "dusk", "night"], Annotated[str, Field(pattern=FILE_NAME)]] = Field(default_factory=dict)


class FilmScene(SceneMusic):
    id: str = Field(default_factory=lambda: new_id("c"), max_length=40, pattern=r"^[A-Za-z0-9_]+$")
    title: str = Field(default="", max_length=120)
    context: str = Field(default="", max_length=800)  # mô tả ngữ cảnh
    background: Background = "sunset"
    background_image: Optional[str] = Field(default=None, pattern=FILE_NAME)
    background_frame: Optional[ImageFrame] = None
    place: Optional[str] = Field(default=None, max_length=40)  # nơi riêng của phim (FilmProject.places); trống thì là nơi có sẵn ghi ở background
    spot: Optional[Spot] = None  # app tự điền khi nơi này đã có tranh, xem places.py
    hour: Optional[Hour] = None  # giờ trong ngày; trống thì theo bức vẽ gốc của nơi chốn
    row: list[str] = Field(default_factory=list, max_length=5)  # chỗ đứng đầu cảnh, từ trái sang phải; trống thì app xếp. Ai đang đứng bên nào từ cảnh trước vẫn đứng bên đó
    extras: Optional[list[str]] = Field(default=None, max_length=5)  # người có mặt mà không làm gì; trống thì app đọc trong lời tả
    stuck: Optional[list[str]] = Field(default=None, max_length=5)  # người đang bị đóng băng lúc mở cảnh; trống thì app đọc trong lời tả
    rain: bool = False
    prop: Literal["none", "burning_temple"] = "none"
    air: list[Air] = Field(default_factory=list, max_length=12)  # không khí: gió, tuyết, sương...
    ambient: Optional[list[Ambient]] = Field(default=None, max_length=3)  # tiếng nền suốt cảnh; trống thì app tự chọn, danh sách rỗng là không có
    air_own: bool = False  # người dùng tự chọn hiệu ứng thì không đổi theo lời tả nữa
    caption: str = Field(default="", max_length=60)
    into: Literal["auto", "cut", "dissolve", "black", "bridge"] = "auto"  # cách chuyển từ cảnh trước sang cảnh này, xem joins.py
    beats: list[FilmBeat] = Field(default_factory=list, max_length=40)
    approved_hash: str = Field(default="", max_length=64)


class ReviewNote(_Model):
    scene_id: str = ""
    severity: Literal["high", "low"] = "low"
    problem: str = Field(max_length=500)
    fix: str = Field(default="", max_length=500)
    auto: bool = False  # lỗi máy tự thấy, tính lại mỗi lần
    late: bool = False  # lỗi có sẵn từ trước, lần này mới thấy ở chỗ không ai đụng tới: báo nhưng không trừ điểm


class FilmReview(_Model):
    score: float = 0
    verdict: str = ""
    notes: list[ReviewNote] = Field(default_factory=list)
    content_hash: str = ""
    ruler: int = 0  # 0 = AI tự cho điểm (bản cũ), 1 = điểm tính từ số lỗi còn lại
    context_hash: str = ""  # nhân vật, cốt truyện lúc chấm
    scene_hashes: dict[str, str] = Field(default_factory=dict)
    change: str = ""  # so với lần chấm trước


class ProofItem(_Model):
    """Một chỗ nên sửa trong lời, kèm câu thay thế để người dùng bấm nhận hoặc bỏ qua."""
    beat_id: str
    kind: Literal["spelling", "unclear", "name", "promise", "style", "sound"] = "unclear"
    problem: str = Field(max_length=300)
    old: str = Field(default="", max_length=400)
    text: str = Field(default="", max_length=400)
    sound: Optional[Sound] = None


class FilmProof(_Model):
    content_hash: str  # lời lúc soát; sửa lời sau đó thì phải soát lại
    items: list[ProofItem] = Field(default_factory=list)


class FilmOutput(_Model):
    file: str
    content_hash: str
    seconds: float = 0
    created_at: str = ""


class CharacterMemory(_Model):
    id: str = Field(max_length=40)
    status: str = Field(default="", max_length=600)
    condition: Condition = ""


class EpisodeMemory(_Model):
    """Những điều phải nhớ sau một tập để tập sau nối đúng."""
    characters: list[CharacterMemory] = Field(default_factory=list, max_length=60)
    threads: Optional[list[Annotated[str, Field(max_length=300)]]] = Field(default=None, max_length=30)  # None là không nói tới


class FilmEpisode(_Model):
    id: str = Field(default_factory=lambda: new_id("tap"))
    title: str = Field(default="", max_length=120)
    idea: str = Field(default="", max_length=3000)
    summary: str = Field(default="", max_length=1500)
    source: str = Field(default="", max_length=MAX_SOURCE)  # nguyên văn kịch bản nhập từ file
    memory: Optional[EpisodeMemory] = None  # tình trạng sau tập này
    start: Optional[EpisodeMemory] = None   # tình trạng ngay trước khi ghi nhớ tập này lần đầu, để viết lại tập không bị lẫn chuyện về sau
    minutes: float = Field(default=5, ge=.5, le=12)
    title_card: bool = True
    soft_end: bool = True  # hết câu cuối còn ở lại với nhân vật một nhịp rồi mới tối dần
    end_text: str = Field(default="Còn tiếp", max_length=40)  # chữ hiện lúc khép tập, trống là không hiện
    subtitles: bool = True
    sub_lang: Literal["vi", "en"] = "vi"
    sub_size: int = Field(default=100, ge=40, le=130)  # phần trăm; tập cũ giữ 100 để cảnh đã dựng vẫn dùng được
    sub_pos: int = Field(default=0, ge=0, le=100)  # chỗ đặt phụ đề, phần trăm từ mép trên tới giữa dòng chữ; 0 là chỗ mặc định
    painted: bool = False  # máy vẽ AI vẽ từng khung hình, xem services/film/frames; tập làm từ trước vẫn dựng theo cách cũ
    redraw: dict[Annotated[str, Field(max_length=60)], int] = Field(default_factory=dict)  # khung nào đã bấm vẽ lại mấy lần
    english: dict[str, str] = Field(default_factory=dict)  # câu tiếng Việt -> phụ đề tiếng Anh; đổi lời thì câu cũ tự hết hiệu lực
    scenes: list[FilmScene] = Field(default_factory=list, max_length=30)
    review: Optional[FilmReview] = None
    proof: Optional[FilmProof] = None
    output: Optional[FilmOutput] = None


class FilmSong(_Model):
    """Bài nhạc người dùng đưa vào phim, dùng được cho mọi cảnh."""
    file: str = Field(pattern=SONG_NAME)
    name: str = Field(default="", max_length=120)
    seconds: float = 0


class FilmLogo(_Model):
    """Logo bản quyền in lên mọi tập của phim."""
    file: str = Field(pattern=FILE_NAME)
    corner: Literal["tl", "tr", "bl", "br", "random"] = "tr"  # random: lần lượt đổi góc trong lúc phim chạy
    size: int = Field(default=12, ge=4, le=35)  # phần trăm bề ngang phim
    opacity: float = Field(default=.9, ge=.2, le=1)


Aspect = Literal["landscape", "portrait"]
VoiceMode = Literal["dub", "narration"]  # lồng tiếng: mỗi người một giọng; thuyết minh: một giọng đọc hết
Genre = Literal["wuxia", "action", "horror", "comedy", "drama", "detective", "scifi", "fairy"]


class FilmOutro(_Model):
    """Lời mời bấm thích, đăng ký; chỉ hiện sau cảnh cuối của mỗi tập."""
    title: str = Field(default="Cảm ơn bạn đã xem!", min_length=1, max_length=40)
    text: str = Field(default="", max_length=160)
    voiced: bool = True  # người kể đọc lời mời


class FilmProject(_Model):
    id: str = Field(default_factory=lambda: new_id("phim"))
    name: str = Field(min_length=1, max_length=120)
    story: str = Field(default="", max_length=3000)
    threads: list[str] = Field(default_factory=list, max_length=30)  # chuyện còn dang dở
    narrator: FilmVoice = Field(default_factory=FilmVoice)
    voice_mode: VoiceMode = "dub"
    aspect: Aspect = "landscape"
    genre: Genre = "wuxia"  # quyết định màu phim, nhịp máy quay, có máu hay không và cách AI viết
    logo: Optional[FilmLogo] = None
    outro: Optional[FilmOutro] = None
    songs: list[FilmSong] = Field(default_factory=list, max_length=60)
    characters: list[FilmCharacter] = Field(default_factory=list, max_length=60)
    places: list[FilmPlace] = Field(default_factory=list, max_length=60)
    episodes: list[FilmEpisode] = Field(default_factory=list, max_length=100)
    created_at: str = ""
    updated_at: str = ""


# ── Yêu cầu từ giao diện ────────────────────────────────────────────────────
class CreateFilmRequest(_Model):
    name: str = Field(default="", max_length=120)
    story: str = Field(default="", max_length=3000)
    sample: bool = False
    aspect: Aspect = "landscape"
    genre: Genre = "wuxia"
    voice_mode: VoiceMode = "dub"
    narrator: Optional[FilmVoice] = None  # bỏ trống thì app chọn sẵn
    folder: str = Field(default="", max_length=400)  # thư mục người dùng chọn, bỏ trống là chỗ mặc định


class HideWeaponsRequest(_Model):
    ids: list[str] = Field(default_factory=list, max_length=200)


class FolderRequest(_Model):
    folder: str = Field(default="", max_length=400)


class UpdateFilmRequest(_Model):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    story: Optional[str] = Field(default=None, max_length=3000)
    threads: Optional[list[str]] = None
    narrator: Optional[FilmVoice] = None
    voice_mode: Optional[VoiceMode] = None
    aspect: Optional[Aspect] = None
    genre: Optional[Genre] = None
    logo: Optional[FilmLogo] = None  # gửi null là bỏ logo
    outro: Optional[FilmOutro] = None  # gửi null là bỏ lời mời


class UpdateEpisodeRequest(_Model):
    title: Optional[str] = Field(default=None, max_length=120)
    idea: Optional[str] = Field(default=None, max_length=3000)
    summary: Optional[str] = Field(default=None, max_length=1500)
    source: Optional[str] = Field(default=None, max_length=MAX_SOURCE)
    painted: Optional[bool] = None
    title_card: Optional[bool] = None
    soft_end: Optional[bool] = None
    end_text: Optional[str] = Field(default=None, max_length=40)
    subtitles: Optional[bool] = None
    sub_lang: Optional[Literal["vi", "en"]] = None
    sub_size: Optional[int] = Field(default=None, ge=40, le=130)
    sub_pos: Optional[int] = Field(default=None, ge=0, le=100)
    english: Optional[dict[str, str]] = None  # chỉ gửi các câu vừa sửa
    minutes: Optional[float] = Field(default=None, ge=.5, le=12)
    memory: Optional[EpisodeMemory] = None
    scenes: Optional[list[FilmScene]] = Field(default=None, max_length=30)
    places: Optional[list[FilmPlace]] = Field(default=None, max_length=20)  # nơi kịch bản mới khai


class CreateEpisodeRequest(_Model):
    can_translate: bool = False  # người dùng có Gemini key: phim nói tiếng Việt thì mặc định phụ đề tiếng Anh
    title: str = Field(default="", max_length=120)
    idea: str = Field(default="", max_length=3000)


class ImportEpisode(_Model):
    title: str = Field(default="", max_length=120)
    summary: str = Field(default="", max_length=1500)
    source: str = Field(default="", max_length=MAX_SOURCE)


class ImportCharacter(_Model):
    name: str = Field(min_length=1, max_length=60)
    gender: Literal["male", "female"] = "male"
    size: Literal["adult", "child"] = "adult"
    personality: str = Field(default="", max_length=400)
    address: str = Field(default="", max_length=200)
    weapon: Weapon = "none"
    hair: Literal["none", "white", "spiky", "top", "fire"] = "none"
    hat: bool = False
    beard: bool = False


class CharacterDraft(_Model):
    """Hồ sơ đọc từ file, chờ người dùng xem; mục để trống là file không nhắc tới."""
    name: str = Field(min_length=1, max_length=60)
    role: str = Field(default="", max_length=60)  # viết tự do; bản cũ lưu main, ally, villain, side
    gender: Gender = ""
    size: Literal["", "adult", "child"] = ""
    personality: str = Field(default="", max_length=600)
    appearance: str = Field(default="", max_length=600)
    address: str = Field(default="", max_length=600)
    status: str = Field(default="", max_length=600)
    weapon: Optional[Weapon] = None
    pet: Optional[FilmPet] = None
    forms: list[FilmForm] = Field(default_factory=list, max_length=MAX_FORMS)


class CharacterDraftsRequest(_Model):
    characters: list[CharacterDraft] = Field(min_length=1, max_length=60)


class VoiceSuggestRequest(_Model):
    character: Optional[FilmCharacter] = None  # nhân vật đang sửa, chưa lưu; trống là cả phim


class VoiceChoice(_Model):
    id: str = Field(max_length=40)
    voice: FilmVoice


class SaveVoicesRequest(_Model):
    voices: list[VoiceChoice] = Field(min_length=1, max_length=60)


class WeaponSuggestRequest(_Model):
    api_key: Optional[str] = None


class WeaponChoice(_Model):
    id: str = Field(max_length=40)
    weapon: Weapon


class SaveWeaponsRequest(_Model):
    weapons: list[WeaponChoice] = Field(min_length=1, max_length=60)


class ScriptFormRequest(_Model):
    idea: str = Field(default="", max_length=3000)
    minutes: float = Field(default=2, ge=.5, le=12)
    revise: bool = False  # chép kèm kịch bản hiện tại để AI sửa lại


class ReadScriptRequest(_Model):
    text: str = Field(min_length=1, max_length=200_000)
    minutes: float = Field(default=0, ge=0, le=60)  # độ dài đã yêu cầu; 0 = không soát


class PicturesRequest(_Model):
    text: str = Field(max_length=2000)


class ImportPlan(_Model):
    """Cách AI chia file kịch bản, chờ người dùng xem lại."""
    minutes: float = Field(default=2, ge=.5, le=12)
    by_headings: bool = False
    story: str = Field(default="", max_length=3000)
    episodes: list[ImportEpisode]
    characters: list[ImportCharacter] = Field(default_factory=list)
    left_out: list[str] = Field(default_factory=list)  # nhân vật phụ vượt quá số tối đa


class ImportApplyEpisode(_Model):
    title: str = Field(default="", max_length=120)
    parts: list[int] = Field(min_length=1)  # các phần liền nhau trong bản chia, gộp thành một tập


class ImportApplyRequest(_Model):
    episodes: list[ImportApplyEpisode] = Field(min_length=1)
    characters: list[int] = Field(default_factory=list)


class ApproveRequest(_Model):
    scene_ids: list[str]
    approved: bool = True


class FramesRequest(_Model):
    scene_ids: list[str] = Field(default_factory=list)  # trống là mọi cảnh
    again: str = Field(default="", max_length=60)  # mã khung cần vẽ lại một hình khác


class SceneIdsRequest(_Model):
    scene_ids: list[str] = Field(default_factory=list)
    api_key: Optional[str] = None  # để dịch phụ đề còn thiếu


class AiRequest(_Model):
    action: Literal["write", "rewrite_scene", "rewrite_beat", "fix", "polish", "illustrate", "extend", "review", "wrap_up", "translate", "proof"]
    instruction: str = Field(default="", max_length=3000)
    scene_id: Optional[str] = None
    beat_id: Optional[str] = None  # khung người dùng đang chỉ vào (rewrite_beat bắt buộc, rewrite_scene thì tuỳ)
    minutes: float = Field(default=2, ge=.5, le=12)
    api_key: Optional[str] = None


class ProofApplyRequest(_Model):
    beat_ids: list[str] = Field(max_length=100)  # những chỗ người dùng đồng ý sửa


class PosesRequest(_Model):
    """Xem thử vài tư thế theo các khớp đang kéo."""
    image: str = Field(pattern=FILE_NAME)
    joints: dict[str, tuple[Annotated[float, Field(ge=0, le=1)], Annotated[float, Field(ge=0, le=1)]]] = Field(default_factory=dict, max_length=20)
    cape: Optional[str] = Field(default=None, pattern=HEX)


class CharacterPreviewRequest(_Model):
    character: FilmCharacter
    form: str = Field(default="", max_length=40)
    act: bool = False  # xem đoạn phim ngắn nhân vật tung chiêu của hình thái đó

    @field_validator("character", mode="before")
    @classmethod
    def _name(cls, v):
        return {**v, "name": v.get("name") or "x"} if isinstance(v, dict) else v


class ReadLineRequest(_Model):
    text: str = Field(min_length=1, max_length=400)
    voice: FilmVoice
    emotion: Emotion = "normal"
    take: int = Field(default=0, ge=0, le=999)
