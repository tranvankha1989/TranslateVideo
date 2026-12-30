import { API_BASE_URL } from "@/constants/api";
import type {
  LyricsProgress,
  Meter,
  ReadSheetResult,
  SheetView,
  SongSheet,
  ModalGpu,
  ModalSetupStatus,
  SingerVoice,
  GenerateMusicPayload,
  MusicOptions,
  MusicSettings,
  MusicStyleSelection,
  MusicTrack,
  MusicWorkerHealth,
  SongLength,
  SongLines,
  WriteLyricsResult,
} from "./types";

const BASE = `${API_BASE_URL}/api/music`;

/** Gemini key dùng chung với trang Dịch Video (lưu ở trình duyệt). */
export const GEMINI_KEY_STORAGE = "gemini_api_key";

/** Các key dự phòng, mỗi dòng một key. */
export const GEMINI_BACKUP_STORAGE = "gemini_backup_keys";

export function getBackupKeys(): string[] {
  return (localStorage.getItem(GEMINI_BACKUP_STORAGE) || "").split("\n").map((k) => k.trim()).filter(Boolean);
}

/** Key chính rồi tới các key dự phòng, cách nhau bằng dấu phẩy. Backend tự đổi key khi hết lượt. */
export function getGeminiKey(): string {
  const main = (localStorage.getItem(GEMINI_KEY_STORAGE) || "").trim();
  return [...new Set([main, ...getBackupKeys()].filter(Boolean))].join(",");
}

/** Lỗi kèm mã HTTP, để nơi gọi biết lỗi nào có cách xử lý riêng. */
export class ApiError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

/** Người dùng tự bấm dừng: không phải lỗi. */
export class StoppedError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) {
    let detail = `Lỗi máy chủ (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
      else if (Array.isArray(data?.detail)) detail = "Dữ liệu nhập chưa hợp lệ.";
    } catch {
      /* phản hồi không phải JSON */
    }
    throw new ApiError(detail, res.status);
  }
  return res.json() as Promise<T>;
}

export const musicApi = {
  options: () => request<MusicOptions>("/options"),
  settings: () => request<MusicSettings>("/settings"),
  saveSettings: (worker_url: string, worker_key: string | null, notebook_url?: string | null) =>
    request<MusicSettings>("/settings", {
      method: "POST",
      body: JSON.stringify({ worker_url, worker_key, notebook_url: notebook_url ?? null }),
    }),
  testWorker: (worker_url: string | null, worker_key: string | null) =>
    request<MusicWorkerHealth>("/worker/test", {
      method: "POST",
      body: JSON.stringify({ worker_url, worker_key }),
    }),
  health: (force = false) => request<MusicWorkerHealth>(`/worker/health${force ? "?force=true" : ""}`),
  modalSetup: () => request<ModalSetupStatus>("/modal/setup"),
  startModalSetup: (name: string, password: string, gpu: ModalGpu, forFilm = false) =>
    request<ModalSetupStatus>("/modal/setup", {
      method: "POST",
      body: JSON.stringify({ name, password, gpu, for_film: forFilm }),
    }),
  cancelModalSetup: () => request<ModalSetupStatus>("/modal/setup/cancel", { method: "POST" }),
  modalLogout: () => request<ModalSetupStatus>("/modal/logout", { method: "POST" }),
  writeLyrics: (
    idea: string,
    length: SongLength,
    style: MusicStyleSelection,
    draft_lyrics: string,
    careful: boolean,
    job_id: string,
    signal: AbortSignal,
  ) =>
    request<WriteLyricsResult>("/lyrics", {
      method: "POST",
      signal,
      body: JSON.stringify({
        idea,
        length,
        style,
        draft_lyrics,
        careful,
        job_id,
        api_key: getGeminiKey() || null,
      }),
    }),
  lyricsProgress: (jobId: string) => request<LyricsProgress>(`/lyrics/progress/${jobId}`),
  stopLyrics: (jobId: string) => request<{ ok: boolean }>(`/lyrics/stop/${jobId}`, { method: "POST" }),
  composeSheet: (body: { lyrics: string; style: MusicStyleSelection; meter: Meter | null; mode: "major" | "minor" | null; wish: string; title: string }) =>
    request<SheetView>("/sheet/compose", { method: "POST", body: JSON.stringify({ ...body, api_key: getGeminiKey() || null }) }),
  /** images: base64 không kèm "data:...", theo thứ tự trang. */
  readSheet: (images: string[]) =>
    request<ReadSheetResult>("/sheet/read", { method: "POST", body: JSON.stringify({ images, mime: "image/jpeg", api_key: getGeminiKey() || null }) }),
  /** lyrics: thay chữ theo lời mới mà giữ nguyên nốt. */
  renderSheet: (sheet: SongSheet, transpose: number, lyrics?: string) =>
    request<SheetView>("/sheet/render", { method: "POST", body: JSON.stringify({ sheet, transpose, lyrics }) }),
  trackSheet: (id: string) => request<SongSheet>(`/tracks/${id}/sheet`),
  generate: (payload: GenerateMusicPayload) =>
    request<{ tracks: MusicTrack[] }>("/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  tracks: () => request<{ tracks: MusicTrack[] }>("/tracks"),
  updateTrack: (id: string, patch: { title?: string; favorite?: boolean }) =>
    request<MusicTrack>(`/tracks/${id}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  cancelTrack: (id: string) =>
    request<MusicTrack>(`/tracks/${id}/cancel`, { method: "POST" }),
  deleteTrack: (id: string) =>
    request<{ ok: boolean }>(`/tracks/${id}`, { method: "DELETE" }),
  lines: (id: string) => request<SongLines>(`/tracks/${id}/lines`),
  updateLine: (id: string, n: number, patch: { chosen?: string; ok?: boolean; start?: number; end?: number }) =>
    request<SongLines>(`/tracks/${id}/lines/${n}`, { method: "PATCH", body: JSON.stringify(patch) }),
  approveLines: (id: string) => request<SongLines>(`/tracks/${id}/lines/approve`, { method: "POST" }),
  singLine: (id: string, n: number, text: string, count: number) =>
    request<SongLines>(`/tracks/${id}/lines/${n}/sing`, { method: "POST", body: JSON.stringify({ text, count }) }),
  cancelLine: (id: string, n: number) => request<SongLines>(`/tracks/${id}/lines/${n}/cancel`, { method: "POST" }),
  /** Ghép giọng đã duyệt với nhạc nền thành bài hoàn chỉnh. */
  publishTrack: (id: string) => request<MusicTrack>(`/tracks/${id}/publish`, { method: "POST" }),
  singers: () => request<SingerVoice[]>("/singers"),
  /** Lưu giọng ca sĩ của bài đã tạo làm giọng hát clone (tách nhạc nền trên máy, 1–3 phút). */
  saveSingerFromTrack: (
    trackId: string,
    body: { name: string; gender: "male" | "female"; variant: "main" | "original" },
  ) =>
    request<SingerVoice>(`/tracks/${trackId}/singer`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  deleteSinger: (id: string) =>
    request<{ ok: boolean }>(`/singers/${id}`, { method: "DELETE" }),
};

export function audioSrc(url: string): string {
  return url.startsWith("http") ? url : `${API_BASE_URL}${url}`;
}
