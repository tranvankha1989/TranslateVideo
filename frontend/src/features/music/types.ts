export type SongLength = "short" | "medium" | "full";
export type CotMode = "full" | "melody" | "off";
export type TrackStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface MusicStyleSelection {
  genre: string | null;
  vocal: string | null;
  timbres: string[];
  techniques: string[];
  emotions: string[];
  arc: string | null;
  tempo: string | null;
  bpm: number | null;
  instruments: string;
  extra: string;
  /** Prompt phong cách tự viết/dán (tiếng Anh): có thì dùng thay cho các nút chọn. */
  prompt: string;
}

export type StyleGroupKey =
  | "genre"
  | "vocal"
  | "timbres"
  | "techniques"
  | "emotions"
  | "arc"
  | "tempo";

export interface MusicOption {
  id: string;
  label: string;
  hint: string;
  /** Đoạn tiếng Anh ghép vào style gửi YuE2 (backend cũ không trả về). */
  prompt?: string;
  /** Nhạc cụ đi kèm (tiếng Việt), chỉ có ở nhóm Dòng nhạc. */
  detail?: string;
  /** Dòng nhạc: chất giọng mặc định, dùng khi không chọn Chất giọng. */
  vocal_prompt?: string;
  /** Dòng nhạc: BPM mặc định, dùng khi không chọn Nhịp độ / BPM. */
  bpm?: number | null;
  /** Cảm xúc: nhóm sad / bright / calm / intense, để không ghép 2 cảm xúc trái ngược. */
  mood?: string;
}

export interface MusicOptionGroup {
  key: StyleGroupKey;
  label: string;
  multi: boolean;
  options: MusicOption[];
  /** Số lựa chọn tối đa của nhóm chọn nhiều (backend cũ không trả về). */
  limit?: number;
}

export interface MusicOptions {
  groups: MusicOptionGroup[];
  lengths: MusicOption[];
}

export interface MusicSettings {
  worker_url: string;
  worker_key_set: boolean;
  worker_key_hint: string;
  gemini_key_set: boolean;
  /** Link notebook YuE2 Music Worker trên Kaggle (nút "Mở Kaggle"). */
  notebook_url: string;
}

export type ModalGpu = "T4" | "L4";

/** Tiến độ tạo máy chủ nhạc trên Modal (backend chạy nền, đóng hộp thoại vẫn chạy tiếp). */
export interface ModalSetupStatus {
  state: "idle" | "running" | "done" | "error" | "cancelled";
  /** Bước đang chạy, đếm từ 0. */
  step: number;
  steps: string[];
  detail: string;
  elapsed_seconds: number;
  login_url: string | null;
  login_code: string | null;
  /** Tài khoản Modal đã đăng nhập trong app. */
  account: string | null;
  worker_url: string | null;
  error: string | null;
}

export interface MusicWorkerGpu {
  index: number;
  state: string;
  name?: string | null;
  backend?: string | null;
  job_id?: string | null;
  error?: string | null;
}

export interface MusicWorkerHealth {
  ok: boolean;
  configured: boolean;
  auth_ok: boolean;
  /** Máy Modal đang nghỉ, tự bật khi tạo nhạc (app không hỏi để khỏi tốn tiền). */
  on_demand?: boolean;
  /** Nơi worker đang chạy; null = chưa cấu hình. */
  host?: "modal" | "huggingface" | "kaggle" | null;
  gpu_name?: string | null;
  latency_ms: number | null;
  ready_gpus: number;
  gpus: MusicWorkerGpu[];
  queued: number;
  running: number;
  idle_shutdown_in_seconds: number | null;
  /** Worker đã chạy bao lâu trong phiên Kaggle này (giây) */
  uptime_seconds: number | null;
  version: string | null;
  error: string | null;
  /** Bộ đổi giọng hát clone trên worker; null = worker cũ chưa hỗ trợ. */
  voice_clone_state: "disabled" | "installing" | "ready" | "failed" | null;
  voice_clone_error: string | null;
}

/** Giọng hát clone (mẫu đang hát) để đổi giọng ca sĩ của bài. */
export interface SingerVoice {
  id: string;
  name: string;
  gender: "male" | "female";
  duration: number;
  samples_count: number;
  separated: boolean;
  url: string;
  created_at: number;
}

/** Điểm giám khảo AI chấm bản lời cuối. */
export interface LyricsReview {
  score: number;
  scores: Record<string, number>;
  problems: { line: string; why: string }[];
  comment: string;
}

/** Bước AI viết lời đang chạy; step = 0 là chưa bắt đầu hoặc đã xong. */
export interface LyricsProgress {
  step: number;
  total: number;
  label: string;
  note: string;
}

export interface WriteLyricsResult {
  title: string;
  lyrics: string;
  style_hint: string;
  style: MusicStyleSelection | null;
  model: string | null;
  review: LyricsReview | null;
  /** Các đoạn vẫn còn nhịp đều như thơ. */
  warnings: string[];
  /** Câu chuyện AI dựng trước khi viết lời. */
  story: string;
}

export type Meter = "2/4" | "3/4" | "4/4" | "6/8";

export interface SheetNote {
  /** Cao độ như "A4", "C#5"; null = nghỉ. */
  p: string | null;
  /** Độ dài tính bằng móc kép. */
  d: number;
  /** Tiếng hát; trống = luyến theo tiếng trước. */
  w: string;
  /** Hợp âm đổi từ nốt này. */
  c: string | null;
  /** Ngân nối từ nốt trước. */
  t: boolean;
  /** Nốt nhạc dạo. */
  i: boolean;
  r: number;
}

export interface SongSheet {
  key: string;
  meter: Meter;
  bpm: number;
  /** Đúng bản lời đã phổ nhạc. */
  lyrics: string;
  notes: SheetNote[];
  /** Các dòng lời là câu móc. */
  hook?: number[];
  /** App tự phổ nhạc; false = chép từ tờ nhạc. */
  own?: boolean;
}

export interface SheetView {
  sheet: SongSheet;
  abc: string;
  seconds: number;
  /** Chữ nên đổi vì đi ngược nốt nhạc. */
  tips?: string[];
}

export interface ReadSheetResult {
  title: string;
  lyrics: string;
  /** null = ảnh chỉ có lời hoặc không đọc được nốt. */
  view: SheetView | null;
  note: string;
}

export interface GenerateMusicPayload {
  title: string;
  lyrics: string;
  style: MusicStyleSelection;
  idea: string;
  cot: CotMode;
  variants: number;
  seed: number | null;
  singer_id: string | null;
  /** Hát xong thì dừng cho người dùng duyệt giọng từng câu. */
  by_line: boolean;
  /** Bản nhạc soạn sẵn: máy hát theo đúng nốt và hợp âm này. */
  sheet: SongSheet | null;
}

export interface MusicTrack {
  id: string;
  batch_id: string;
  variant: number;
  title: string;
  status: TrackStatus;
  stage: string;
  progress: number;
  queue_position: number | null;
  style_text: string;
  style: MusicStyleSelection;
  lyrics: string;
  idea: string;
  cot: CotMode;
  seed: number | null;
  favorite: boolean;
  error: string | null;
  audio_url: string | null;
  duration_seconds: number | null;
  gen_seconds: number | null;
  estimated_song_seconds: number | null;
  created_at: number;
  started_at: number | null;
  finished_at: number | null;
  singer_id: string | null;
  singer_name: string | null;
  /** Bản giọng AI gốc trước khi đổi sang giọng clone. */
  original_audio_url: string | null;
  /** "review" = chờ duyệt từng câu, chưa ghép nhạc; "done" = đã ghép, vẫn sửa tiếp được. */
  lines?: "review" | "done" | null;
  /** Bài hát theo bản nhạc soạn sẵn. */
  has_sheet?: boolean;
  /** Phần trăm các câu đang hát lại; null là không có câu nào. */
  singing?: number | null;
}

export interface LineVersion {
  /** "goc" là bản hát lần đầu. */
  id: string;
  text: string;
  voice_url: string;
  song_url: string;
  heard: string;
  clear: number | null;
}

export interface SongLine {
  n: number;
  section: string;
  text: string;
  ok: boolean;
  /** false: app không nghe ra chữ của câu này nên chỗ cắt chỉ là phỏng đoán. */
  sure: boolean;
  start: number;
  end: number;
  chosen: string;
  versions: LineVersion[];
  job: { done: boolean; total: number; finished: number; progress: number; stage: string; error: string | null } | null;
}

export interface SongLines {
  lines: SongLine[];
  can_sing: boolean;
  publishing: boolean;
}

export const EMPTY_STYLE: MusicStyleSelection = {
  genre: null,
  vocal: null,
  timbres: [],
  techniques: [],
  emotions: [],
  arc: null,
  tempo: null,
  bpm: null,
  instruments: "",
  extra: "",
  prompt: "",
};

export const SECTION_TAGS = [
  "Intro",
  "Verse",
  "Pre-Chorus",
  "Chorus",
  "Bridge",
  "Interlude",
  "Outro",
] as const;

export function isActive(status: TrackStatus): boolean {
  return status === "queued" || status === "running";
}
