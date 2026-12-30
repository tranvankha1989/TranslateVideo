import { toast } from "sonner";
import type { MusicOptions, MusicStyleSelection, MusicTrack, MusicWorkerHealth, StyleGroupKey } from "./types";

/** Tên nơi đang chạy worker kèm card nếu biết, ví dụ "Modal (Tesla T4)". */
export function hostLabel(health: MusicWorkerHealth | null): string {
  const name = health?.host && { modal: "Modal", huggingface: "Hugging Face", kaggle: "Kaggle" }[health.host];
  if (!name) return "máy chủ tạo nhạc";
  return health?.gpu_name ? `${name} (${health.gpu_name})` : name;
}

export type WorkerHost = "modal" | "kaggle" | "huggingface";

/** Đoán nơi đặt máy chủ theo địa chỉ (giống worker_client.py); chưa có địa chỉ thì gợi ý Modal. */
export function hostFromUrl(url: string): WorkerHost {
  const u = url.toLowerCase();
  if (!u.trim() || u.includes(".modal.run")) return "modal";
  return u.includes(".hf.space") ? "huggingface" : "kaggle";
}

/** Số bản hát tạo được cùng lúc: notebook Kaggle có 2 GPU, Modal và Hugging Face có 1. */
export function parallelGpus(health: MusicWorkerHealth | null): number {
  return health?.ready_gpus || (health?.host === "kaggle" ? 2 : 1);
}

/** Đo trên Kaggle T4 (torch-eager): 454 giây tính toán cho 87 giây nhạc. */
export const GEN_SECONDS_PER_SONG_SECOND = 5.2;
/** Đổi sang giọng clone (tách giọng + Seed-VC + ghép) trên T4: bài 163 giây có đổi giọng mất 1868 giây. */
export const VOICE_CLONE_SECONDS_PER_SONG_SECOND = 6.2;

/** Thời gian tạo (giây) cho một bài dài songSeconds, có/không đổi sang giọng clone. */
export function genSeconds(songSeconds: number, withSinger: boolean): number {
  return songSeconds * (GEN_SECONDS_PER_SONG_SECOND + (withSinger ? VOICE_CLONE_SECONDS_PER_SONG_SECOND : 0));
}

/**
 * Số giây còn lại của một bài đang tạo.
 * Lúc đầu dựa vào ước lượng theo độ dài lời; càng chạy xa càng dựa vào % thật worker báo về
 * (thời gian đã chạy × phần còn lại / phần đã xong), nên tự khớp dần với tốc độ GPU thực tế.
 */
export function etaSeconds(track: MusicTrack, now: number): number | null {
  if (track.status !== "running" || !track.started_at) return null;
  const elapsed = Math.max(0, now - track.started_at);
  const prior = track.estimated_song_seconds
    ? genSeconds(track.estimated_song_seconds, Boolean(track.singer_id)) - elapsed
    : null;
  const done = Math.min(Math.max((track.progress || 0) / 100, 0), 0.995);
  const measured = done >= 0.03 ? (elapsed * (1 - done)) / done : null;
  let left: number | null;
  if (measured === null) left = prior;
  else if (prior === null) left = measured;
  else {
    const trust = Math.min(1, done / 0.4); // từ 40% trở đi chỉ dùng % thật
    left = (1 - trust) * prior + trust * measured;
  }
  return left === null ? null : Math.max(0, left);
}

const SECTION_TAG = /^\s*\[[^\]]+\]\s*$/;
const INSTRUMENTAL_TAG = /^\s*\[\s*(intro|outro|interlude|instrumental|inst|solo|break)/i;

/** Giống công thức ước lượng trong music_worker.py. */
export function estimateSongSeconds(lyrics: string): number {
  let sung = 0;
  let instrumental = 0;
  for (const raw of lyrics.split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    if (SECTION_TAG.test(line)) {
      if (INSTRUMENTAL_TAG.test(line)) instrumental += 1;
      continue;
    }
    sung += 1;
  }
  return Math.min(Math.max(15 + sung * 8 + instrumental * 10, 30), 420);
}

export function formatDuration(seconds: number | null | undefined): string {
  if (!seconds || seconds < 0) return "0:00";
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function formatMinutes(seconds: number): string {
  if (seconds < 60) return "dưới 1 phút";
  return `${Math.round(seconds / 60)} phút`;
}

export function gpuStateLabel(state: string, jobId?: string | null): string {
  if (state === "ready") return jobId ? "đang tạo nhạc" : "sẵn sàng";
  if (state === "loading") return "đang nạp model";
  if (state === "drawing") return "đang vẽ phim";
  if (state === "failed") return "lỗi";
  return state;
}

export const STAGE_LABELS: Record<string, string> = {
  queued: "Đang chờ",
  planning: "Lên ý tưởng giai điệu",
  composing: "Soạn nhạc",
  synthesizing: "Thu âm giọng hát",
  decoding: "Hoàn thiện âm thanh",
  downloading: "Tải bài về máy",
  splitting: "Tách giọng hát theo từng câu",
  waiting_worker: "Mất kết nối worker, đang thử lại",
  waiting_voice_tools: "Chờ worker cài xong bộ đổi giọng",
  separating: "Tách giọng hát khỏi nhạc nền",
  converting: "Đổi sang giọng clone",
  mixing: "Ghép giọng mới với nhạc nền",
  cancelling: "Đang hủy",
  completed: "Hoàn tất",
  failed: "Lỗi",
  cancelled: "Đã hủy",
};

const KAGGLE_LINK = /^https:\/\/(www\.)?kaggle\.com\//i;

/** Thêm https:// khi người dùng chỉ dán tên miền; đã có http(s):// thì giữ nguyên. */
export function withScheme(link: string): string {
  const url = link.trim();
  if (!url) return "";
  return /^https?:\/\//i.test(url) ? url : `https://${url.replace(/^\/+/, "")}`;
}

/** Link Kaggle luôn dùng https, kể cả khi dán thiếu hoặc dán http://. */
export function normalizeKaggleLink(link: string): string {
  return withScheme(link).replace(/^http:\/\//i, "https://");
}

/** Mở notebook Kaggle trên trình duyệt ngoài (Electron chuyển link sang trình duyệt mặc định). */
export function openKaggle(link: string): void {
  const url = normalizeKaggleLink(link);
  if (!KAGGLE_LINK.test(url)) {
    toast.error("Link notebook phải là link Kaggle, ví dụ kaggle.com/code/ten-ban/ten-notebook");
    return;
  }
  window.open(url, "_blank", "noopener,noreferrer");
}

const VIETNAMESE_CHARS = /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]/i;
const CJK_CHARS = /[\u4e00-\u9fff]/;
const MAX_STYLE_CHARS = 1000;
const DEFAULT_STYLE = "heartfelt pop ballad, expressive lead vocal, natural vibrato, emotional chorus";
const MAX_EMOTIONS = 2;
const OPPOSITE_MOODS = new Set(["sad|bright", "bright|sad", "calm|intense", "intense|calm"]);

/** Hai cảm xúc này có trái ngược nhau không (buồn ↔ vui, bình yên ↔ cháy bỏng). */
export function moodsClash(a?: string, b?: string): boolean {
  return !!a && !!b && OPPOSITE_MOODS.has(`${a}|${b}`);
}

/** Giữ tối đa 2 cảm xúc hợp nhau theo thứ tự đã chọn, giống coherent_emotions ở backend. */
export function coherentEmotions(ids: string[], options: MusicOptions | null): string[] {
  const moodOf = (id: string) =>
    options?.groups.find((g) => g.key === "emotions")?.options.find((o) => o.id === id)?.mood ?? "";
  const kept: string[] = [];
  for (const id of ids) {
    if (kept.length >= MAX_EMOTIONS || kept.includes(id)) continue;
    if (kept.some((k) => moodsClash(moodOf(id), moodOf(k)))) continue;
    kept.push(id);
  }
  return kept;
}

/** Ngôn ngữ hát YuE2 cần biết, giống detect_language ở backend. */
export function detectSongLanguage(lyrics: string): string {
  if (VIETNAMESE_CHARS.test(lyrics)) return "Vietnamese";
  if (CJK_CHARS.test(lyrics)) return "Mandarin Chinese";
  return "English";
}

/** Chuỗi style tiếng Anh sẽ gửi YuE2 từ các nút chọn, giống build_style ở backend. */
export function buildStylePrompt(style: MusicStyleSelection, options: MusicOptions | null, lyrics: string): string {
  // Chưa có lời thì chưa biết ngôn ngữ hát: backend sẽ tự thêm khi tạo bài
  const language = lyrics.trim() ? detectSongLanguage(lyrics) : "";
  const custom = (style.prompt ?? "").split(/\s+/).join(" ").replace(/^[\s,]+|[\s,]+$/g, "");
  if (custom) {
    const text = !language || custom.toLowerCase().includes(language.toLowerCase()) ? custom : `${language}, ${custom}`;
    return text.slice(0, MAX_STYLE_CHARS);
  }
  const pick = (key: StyleGroupKey) => {
    const group = options?.groups.find((g) => g.key === key);
    const value = style[key];
    const ids = Array.isArray(value) ? value : value ? [value] : [];
    return ids
      .map((id) => group?.options.find((o) => o.id === id)?.prompt ?? "")
      .filter(Boolean);
  };
  const genre = options?.groups.find((g) => g.key === "genre")?.options.find((o) => o.id === style.genre);
  const genrePrompt = genre?.prompt ?? "";
  // Dòng nhạc đã nêu ngôn ngữ (vd "Vietnamese bolero") thì không lặp lại ở đầu
  const skipLanguage = !!genrePrompt && !!language && genrePrompt.toLowerCase().includes(language.toLowerCase());
  const timbres = pick("timbres");
  const emotionsGroup = options?.groups.find((g) => g.key === "emotions");
  const emotions = coherentEmotions(style.emotions, options)
    .map((id) => emotionsGroup?.options.find((o) => o.id === id)?.prompt ?? "")
    .filter(Boolean);
  const parts = [skipLanguage ? "" : language, genrePrompt, ...pick("vocal"),
    // Chọn Chất giọng thì dùng lựa chọn đó, không thì dùng chất giọng hợp với dòng nhạc
    ...(timbres.length ? timbres : [genre?.vocal_prompt ?? ""]),
    ...pick("techniques"), ...emotions, ...pick("arc")];
  if (style.instruments.trim()) parts.push(style.instruments.trim());
  if (style.extra.trim()) parts.push(style.extra.trim());
  if (style.bpm) parts.push(`${style.bpm} BPM`);
  else if (style.tempo) parts.push(...pick("tempo"));
  else if (genre?.bpm) parts.push(`${genre.bpm} BPM`); // nhịp chuẩn của dòng nhạc
  if (!genre && parts.filter(Boolean).length <= 1) parts.push(DEFAULT_STYLE); // chưa chọn gì ngoài ngôn ngữ
  return parts
    .map((p) => p.trim().replace(/^,+|,+$/g, ""))
    .filter(Boolean)
    .join(", ")
    .slice(0, MAX_STYLE_CHARS);
}
