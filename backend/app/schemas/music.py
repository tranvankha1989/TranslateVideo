"""
app/schemas/music.py
────────────────────
Schema cho tính năng Tạo nhạc AI (YuE2 chạy trên Kaggle worker).
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field

SongLength = Literal["short", "medium", "full"]
CotMode = Literal["full", "melody", "off"]
TrackStatus = Literal["queued", "running", "completed", "failed", "cancelled"]


class MusicStyleSelection(BaseModel):
    """Các lựa chọn trên bảng "Giọng & cảm xúc" (giá trị là id trong /api/music/options)."""
    genre: Optional[str] = None
    vocal: Optional[str] = None
    timbres: list[str] = Field(default_factory=list)
    techniques: list[str] = Field(default_factory=list)
    emotions: list[str] = Field(default_factory=list)
    arc: Optional[str] = None
    tempo: Optional[str] = None
    bpm: Optional[int] = Field(default=None, ge=40, le=220)
    instruments: str = Field(default="", max_length=300)
    extra: str = Field(default="", max_length=400)
    # Prompt phong cách tự viết/dán (tiếng Anh, kiểu "Style of Music"): có thì dùng thay cho các nút chọn
    prompt: str = Field(default="", max_length=1000)


class MusicOption(BaseModel):
    id: str
    label: str
    hint: str = ""
    # Đoạn tiếng Anh ghép vào style gửi YuE2 (để app xem trước prompt)
    prompt: str = ""
    # Nhạc cụ đi kèm (tiếng Việt), chỉ có ở nhóm Dòng nhạc
    detail: str = ""
    # Dòng nhạc: chất giọng mặc định (dùng khi không chọn Chất giọng) và BPM mặc định (khi không chọn Nhịp độ/BPM)
    vocal_prompt: str = ""
    bpm: Optional[int] = None
    # Cảm xúc: nhóm "sad" / "bright" / "calm" / "intense" để không ghép 2 cảm xúc trái ngược
    mood: str = ""


class MusicOptionGroup(BaseModel):
    key: str
    label: str
    multi: bool
    options: list[MusicOption]
    # Số lựa chọn tối đa của nhóm chọn nhiều (0 = không áp dụng)
    limit: int = 0


class MusicOptionsResponse(BaseModel):
    groups: list[MusicOptionGroup]
    lengths: list[MusicOption]


class SingerVoice(BaseModel):
    """Giọng hát clone (mẫu đang hát) dùng để đổi giọng ca sĩ của bài."""
    id: str
    name: str
    gender: str
    duration: float
    samples_count: int = 1
    separated: bool = True
    url: str
    created_at: float


class MusicSettingsResponse(BaseModel):
    worker_url: str
    worker_key_set: bool
    worker_key_hint: str = ""
    gemini_key_set: bool
    notebook_url: str = ""


class UpdateMusicSettingsRequest(BaseModel):
    worker_url: str = Field(default="", max_length=500)
    # None = giữ nguyên mật khẩu đang lưu; "" = xóa
    worker_key: Optional[str] = Field(default=None, max_length=200)
    # None = giữ nguyên; "" = xóa
    notebook_url: Optional[str] = Field(default=None, max_length=500)


class TestMusicWorkerRequest(BaseModel):
    worker_url: Optional[str] = Field(default=None, max_length=500)
    worker_key: Optional[str] = Field(default=None, max_length=200)


class MusicWorkerGpu(BaseModel):
    index: int
    state: str
    name: Optional[str] = None
    backend: Optional[str] = None
    job_id: Optional[str] = None
    error: Optional[str] = None


class MusicWorkerHealth(BaseModel):
    ok: bool
    configured: bool
    auth_ok: bool = True
    # Máy tính tiền theo thời gian bật (Modal): đang nghỉ, tự bật khi tạo nhạc; app không gọi tới để khỏi giữ máy chạy
    on_demand: bool = False
    # Nơi worker chạy: modal | huggingface | kaggle (None = chưa cấu hình)
    host: Optional[str] = None
    # Tên card của lần kết nối thật gần nhất (máy Modal đang nghỉ thì không hỏi được)
    gpu_name: Optional[str] = None
    latency_ms: Optional[int] = None
    ready_gpus: int = 0
    gpus: list[MusicWorkerGpu] = Field(default_factory=list)
    queued: int = 0
    running: int = 0
    idle_shutdown_in_seconds: Optional[int] = None
    uptime_seconds: Optional[int] = None
    version: Optional[str] = None
    error: Optional[str] = None
    # Bộ đổi giọng hát clone trên worker: disabled | installing | ready | failed (None = worker cũ chưa hỗ trợ)
    voice_clone_state: Optional[str] = None
    voice_clone_error: Optional[str] = None


class WriteLyricsRequest(BaseModel):
    idea: str = Field(..., min_length=2, max_length=1500)
    length: SongLength = "full"
    style: MusicStyleSelection = Field(default_factory=MusicStyleSelection)
    draft_lyrics: str = Field(default="", max_length=6000)
    # Viết kỹ: 2 bản nháp + giám khảo chấm chéo (chậm hơn, tốn nhiều lượt Gemini hơn)
    careful: bool = True
    # Giao diện tự đặt để hỏi bước đang chạy qua GET /lyrics/progress/{job_id}
    job_id: Optional[str] = Field(default=None, pattern=r"^[a-z0-9]{6,40}$")
    # Key Gemini lưu ở trình duyệt (dùng chung với trang Dịch Video); bỏ trống = dùng GEMINI_API_KEY trong .env
    api_key: Optional[str] = Field(default=None, max_length=2000)


class LyricsProgress(BaseModel):
    step: int = 0  # 0 = chưa bắt đầu hoặc đã xong
    total: int = 0
    label: str = ""
    note: str = ""


class LyricsProblem(BaseModel):
    line: str
    why: str


class LyricsReview(BaseModel):
    score: float
    scores: dict[str, float]
    problems: list[LyricsProblem] = Field(default_factory=list)
    comment: str = ""


class WriteLyricsResponse(BaseModel):
    title: str
    lyrics: str
    style_hint: str = ""
    # Phong cách AI chọn cho bài (phần người dùng đã chọn được giữ nguyên)
    style: Optional[MusicStyleSelection] = None
    model: Optional[str] = None
    # Giám khảo chấm bản lời cuối (None = viết nhanh hoặc giám khảo không phản hồi)
    review: Optional[LyricsReview] = None
    # Các đoạn vẫn còn nhịp đều như thơ
    warnings: list[str] = Field(default_factory=list)
    # Câu chuyện AI dựng trước khi viết lời, để người dùng đối chiếu
    story: str = ""


class SheetNote(BaseModel):
    """Một nốt (hoặc dấu nghỉ) trong bản nhạc."""
    p: Optional[str] = Field(default=None, pattern=r"^[A-G][#b]?[1-8]$")  # cao độ; None = nghỉ
    d: int = Field(..., ge=1, le=256)                                      # độ dài, tính bằng móc kép
    w: str = Field(default="", max_length=30)                              # tiếng hát; trống = luyến theo tiếng trước
    c: Optional[str] = Field(default=None, max_length=12)                  # hợp âm đổi từ nốt này
    t: bool = False                                                        # ngân nối từ nốt trước
    i: bool = False                                                        # nốt nhạc dạo, không phải giọng hát
    r: int = Field(default=0, ge=0)                                        # thuộc dòng nào của lời


class SongSheet(BaseModel):
    """Bản nhạc: giai điệu cho từng tiếng, hợp âm, nhịp, giọng."""
    key: str = Field(..., pattern=r"^[A-G][#b]?m?$")
    meter: Literal["2/4", "3/4", "4/4", "6/8"] = "4/4"
    bpm: int = Field(default=80, ge=40, le=200)
    lyrics: str = Field(..., max_length=6000)  # đúng bản lời đã phổ nhạc: lời đổi thì bản nhạc hết khớp
    notes: list[SheetNote] = Field(..., min_length=1, max_length=4000)
    hook: list[int] = Field(default_factory=list, max_length=100)  # các dòng lời là câu móc
    own: bool = False  # app tự phổ nhạc (được chỉnh nốt, gợi ý đổi chữ); False = chép từ tờ nhạc có sẵn


class SheetView(BaseModel):
    sheet: SongSheet
    abc: str  # để giao diện vẽ khuông nhạc
    seconds: float
    tips: list[str] = Field(default_factory=list)  # chữ trong câu móc nên đổi vì ngược nốt


class RenderSheetRequest(BaseModel):
    sheet: SongSheet
    transpose: int = Field(default=0, ge=-11, le=11)
    lyrics: Optional[str] = Field(default=None, max_length=6000)  # lời mới, thay chữ mà giữ nguyên nốt


class ComposeSheetRequest(BaseModel):
    lyrics: str = Field(..., min_length=1, max_length=6000)
    style: MusicStyleSelection = Field(default_factory=MusicStyleSelection)
    meter: Optional[Literal["2/4", "3/4", "4/4", "6/8"]] = None  # None = AI tự chọn
    mode: Optional[Literal["major", "minor"]] = None
    wish: str = Field(default="", max_length=1500)
    title: str = Field(default="", max_length=200)  # để nhận ra câu móc: câu chứa tên bài
    seed: Optional[int] = Field(default=None, ge=0, lt=2**31)  # cùng seed thì cùng khung tiết tấu
    api_key: Optional[str] = Field(default=None, max_length=2000)


class ReadSheetRequest(BaseModel):
    """Ảnh tờ nhạc (base64, không kèm tiền tố data:), theo thứ tự trang."""
    images: list[str] = Field(..., min_length=1, max_length=4)
    mime: Literal["image/jpeg", "image/png", "image/webp"] = "image/jpeg"
    api_key: Optional[str] = Field(default=None, max_length=2000)


class ReadSheetResponse(BaseModel):
    title: str
    lyrics: str
    # None = ảnh chỉ có lời, hoặc không đọc được nốt
    view: Optional[SheetView] = None
    note: str = ""


class GenerateMusicRequest(BaseModel):
    title: str = Field(default="", max_length=200)
    lyrics: str = Field(..., min_length=1, max_length=6000)
    style: MusicStyleSelection = Field(default_factory=MusicStyleSelection)
    idea: str = Field(default="", max_length=1500)
    cot: CotMode = "full"
    variants: int = Field(default=2, ge=1, le=4)
    seed: Optional[int] = Field(default=None, ge=0, lt=2**31)
    # Giọng hát clone (presets/singing): worker đổi giọng ca sĩ sang giọng này sau khi tạo bài
    singer_id: Optional[str] = Field(default=None, pattern=r"^sing_[a-f0-9]{8}$")
    # Hát xong thì dừng cho người dùng duyệt giọng từng câu, chưa ghép nhạc
    by_line: bool = False
    # Bản nhạc tự soạn hoặc đọc từ ảnh: máy hát theo đúng nốt và hợp âm này
    sheet: Optional[SongSheet] = None


class SaveSingerFromTrackRequest(BaseModel):
    """Lưu giọng ca sĩ trong một bài đã tạo thành giọng hát clone."""
    name: str = Field(..., min_length=1, max_length=60)
    gender: Literal["male", "female"]
    # "original" = bản giọng AI gốc (bài có đổi giọng), mặc định là bản đang nghe chính
    variant: Literal["main", "original"] = "main"


class MusicTrack(BaseModel):
    id: str
    batch_id: str
    variant: int
    title: str
    status: TrackStatus
    stage: str = ""
    progress: float = 0.0
    queue_position: Optional[int] = None
    style_text: str
    style: MusicStyleSelection
    lyrics: str
    idea: str = ""
    cot: CotMode = "full"
    seed: Optional[int] = None
    favorite: bool = False
    error: Optional[str] = None
    audio_url: Optional[str] = None
    duration_seconds: Optional[float] = None
    gen_seconds: Optional[float] = None
    estimated_song_seconds: Optional[float] = None
    created_at: float
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    singer_id: Optional[str] = None
    singer_name: Optional[str] = None
    # Bản giọng AI gốc (trước khi đổi sang giọng clone) để nghe so sánh
    original_audio_url: Optional[str] = None
    # Duyệt từng câu: "review" = chờ duyệt, chưa ghép nhạc; "done" = đã ghép, vẫn sửa tiếp được
    lines: Optional[Literal["review", "done"]] = None
    has_sheet: bool = False  # bài hát theo bản nhạc soạn sẵn
    singing: Optional[float] = None  # phần trăm các câu đang hát lại; None là không có câu nào


class SingLineRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=300)
    count: int = Field(default=2, ge=1, le=3)


class UpdateLineRequest(BaseModel):
    chosen: Optional[str] = Field(default=None, max_length=20)
    ok: Optional[bool] = None
    start: Optional[float] = Field(default=None, ge=0)
    end: Optional[float] = Field(default=None, ge=0)


class LineVersion(BaseModel):
    id: str  # "goc" là bản hát lần đầu
    text: str
    voice_url: str
    song_url: str
    # Máy nghe lại câu vừa hát: chữ nghe được và phần chữ nghe ra đúng (0–1)
    heard: str = ""
    clear: Optional[float] = None


class LineJob(BaseModel):
    done: bool
    total: int
    finished: int
    progress: float
    stage: str
    error: Optional[str] = None


class SongLine(BaseModel):
    n: int
    section: str
    text: str
    ok: bool
    sure: bool  # False: không nghe ra chữ của câu này nên chỗ cắt chỉ là phỏng đoán
    start: float
    end: float
    chosen: str
    versions: list[LineVersion]
    job: Optional[LineJob] = None


class SongLinesResponse(BaseModel):
    lines: list[SongLine]
    can_sing: bool
    publishing: bool = False


class MusicTrackListResponse(BaseModel):
    tracks: list[MusicTrack]


class GenerateMusicResponse(BaseModel):
    tracks: list[MusicTrack]


class UpdateMusicTrackRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    favorite: Optional[bool] = None


class ModalSetupRequest(BaseModel):
    """Tạo máy chủ nhạc trên tài khoản Modal của người dùng."""
    # Tên nằm trong địa chỉ https://<tài khoản>--<tên>-serve...modal.run nên chỉ nhận chữ thường, số, gạch ngang
    name: str = Field("yue2-music-worker", pattern=r"^[a-z][a-z0-9-]{1,28}[a-z0-9]$")
    password: str = Field(..., pattern=r"^[A-Za-z0-9_-]{12,64}$")
    gpu: Literal["T4", "L4"] = "T4"
    for_film: bool = False   # cài từ trang Làm phim: không đổi máy tạo nhạc đang chọn


class ModalSetupStatus(BaseModel):
    state: Literal["idle", "running", "done", "error", "cancelled"] = "idle"
    step: int = 0
    steps: list[str] = []
    detail: str = ""
    elapsed_seconds: int = 0
    login_url: Optional[str] = None
    login_code: Optional[str] = None
    account: Optional[str] = None
    worker_url: Optional[str] = None
    error: Optional[str] = None
