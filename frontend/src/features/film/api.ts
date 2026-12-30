import { API_BASE_URL } from "@/constants/api";
import { getGeminiKey } from "@/features/music/api";
import { globalAudio } from "@/utils/audioCoordinator";
import type {
  DrawHost, DrawMachinesInfo, Related,
  AiAction, Arsenal, Aspect, CharacterDraft, EpisodeMemory, EpisodeView, FilmBase, FilmCard, FilmCharacter, FilmEpisode, FilmJob, FilmOverview, FilmSong, FilmVoice, FoundFilm, Genre, ImportPlan, PastEpisode, Picture, Point, SceneMusic, SceneryPlace, ScenerySlot, ScriptDraft, VoiceMode, VoiceSuggestion, Weapon, WeaponSuggestion,
} from "./types";

const BASE = `${API_BASE_URL}/api/film`;

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: body && !form ? { "Content-Type": "application/json" } : undefined,
    body: form ? body : body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : Array.isArray(data?.detail)
          ? "Có ô nhập chưa hợp lệ hoặc quá dài."
          : `Lỗi máy chủ (HTTP ${res.status})`,
    );
  }
  // Đường dẫn file trong phản hồi bắt đầu bằng /outputs hoặc /api/film/files: ghép địa chỉ máy chủ vào
  return JSON.parse((await res.text()).replace(/"(\/outputs\/|\/api\/film\/files\/)/g, (_, path: string) => `"${API_BASE_URL}${path}`)) as T;
}

/** Nghe thử một tiếng động hay tiếng nền, đúng như sẽ nghe trong phim. */
export async function playSound(name: string) {
  const audio = new Audio(`${BASE}/sounds/${name}`);
  globalAudio.play(audio);
  try {
    await audio.play();
  } catch (err) {
    if ((err as DOMException).name !== "AbortError") throw err; // bấm sang tiếng khác khi tiếng này chưa kịp phát thì không phải lỗi
  }
}

const ep = (pid: string, eid: string) => `/projects/${pid}/episodes/${eid}`;

export const filmApi = {
  list: () => request<FilmCard[]>("/projects"),
  create: (body: { name?: string; story?: string; sample?: boolean; aspect?: Aspect; genre?: Genre; voice_mode?: VoiceMode; narrator?: FilmVoice; folder?: string }) => request<FilmOverview>("/projects", "POST", body),
  get: (pid: string) => request<FilmOverview>(`/projects/${pid}`),
  update: (pid: string, body: Partial<Pick<FilmBase, "name" | "story" | "threads" | "narrator" | "voice_mode" | "aspect" | "genre" | "logo" | "outro">>) =>
    request<FilmOverview>(`/projects/${pid}`, "PUT", body),
  /** keep: chỉ bỏ khỏi danh sách, giữ nguyên file trong thư mục người dùng chọn. */
  remove: (pid: string, keep = false) => request<{ ok: boolean }>(`/projects/${pid}${keep ? "?keep=true" : ""}`, "DELETE"),
  /** Mở hộp chọn thư mục của Windows; bấm Huỷ thì trả về chuỗi rỗng. */
  pickFolder: (folder: string) => request<{ folder: string }>("/folders/pick", "POST", { folder }),
  inspectFolder: (folder: string) => request<{ films: FoundFilm[] }>("/folders/inspect", "POST", { folder }),
  openFolder: (folder: string) => request<FilmOverview>("/folders/open", "POST", { folder }),
  /** Chuyển phim sang thư mục khác; để trống là về chỗ mặc định. */
  move: (pid: string, folder: string) => request<FilmOverview>(`/projects/${pid}/move`, "POST", { folder }),
  show: (pid: string) => request<{ folder: string }>(`/projects/${pid}/show`, "POST"),

  saveCharacter: (pid: string, c: FilmCharacter) => request<FilmOverview>(`/projects/${pid}/characters`, "PUT", c),
  suggestVoices: (pid: string, character?: FilmCharacter) =>
    request<{ voices: VoiceSuggestion[] }>(`/projects/${pid}/voices/suggest`, "POST", { character: character ?? null }),
  saveVoices: (pid: string, voices: { id: string; voice: FilmVoice }[]) => request<FilmOverview>(`/projects/${pid}/voices`, "PUT", { voices }),
  suggestWeapons: (pid: string) =>
    request<{ weapons: WeaponSuggestion[] }>(`/projects/${pid}/weapons/suggest`, "POST", { api_key: getGeminiKey() || null }),
  saveWeapons: (pid: string, weapons: { id: string; weapon: Weapon }[]) => request<FilmOverview>(`/projects/${pid}/weapons`, "PUT", { weapons }),
  suggestPictures: (pid: string, text: string) => request<{ pics: Picture[]; related: Related }>(`/projects/${pid}/pictures`, "POST", { text }),
  removeCharacter: (pid: string, cid: string) => request<FilmOverview>(`/projects/${pid}/characters/${cid}`, "DELETE"),
  readCharacters: (pid: string, from: File | string) => {
    const form = new FormData();
    form.append(typeof from === "string" ? "text" : "file", from);
    form.append("api_key", getGeminiKey());
    return request<{ characters: CharacterDraft[] }>(`/projects/${pid}/characters/read`, "POST", form);
  },
  importCharacters: (pid: string, characters: CharacterDraft[]) =>
    request<FilmOverview>(`/projects/${pid}/characters/import`, "POST", { characters }),
  previewCharacter: (pid: string, character: FilmCharacter, form: string, act = false) =>
    request<{ url: string }>(`/projects/${pid}/character-preview`, "POST", { character, form, act }),
  /** Nhân vật ở vài tư thế theo các khớp đang kéo, kèm khớp app thật sự dùng. */
  poses: (pid: string, image: string, joints: Record<string, Point>, cape: string | null) =>
    request<{ joints: Record<string, Point>; poses: { label: string; image: string }[] }>(`/projects/${pid}/poses`, "POST", { image, joints, cape }),
  joints: () => request<Record<string, Point>>("/joints"),
  upload: (pid: string, kind: "head" | "body" | "icon" | "logo" | "background" | "thing", file: File, keep = false) => {
    const form = new FormData();
    form.append("kind", kind);
    form.append("keep", String(keep));
    form.append("file", file);
    return request<{ file: string }>(`/projects/${pid}/images`, "POST", form);
  },
  places: (pid: string) => request<{ places: SceneryPlace[] }>(`/projects/${pid}/places`),
  putPlaceImage: (pid: string, place: string, hour: ScenerySlot["hour"], file: File) => {
    const form = new FormData();
    form.append("hour", hour);
    form.append("file", file);
    return request<{ places: SceneryPlace[] }>(`/projects/${pid}/places/${place}/image`, "POST", form);
  },
  dropPlaceImage: (pid: string, place: string, hour: ScenerySlot["hour"]) => request<{ places: SceneryPlace[] }>(`/projects/${pid}/places/${place}/image?hour=${hour}`, "DELETE"),
  cutSheet: (pid: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ files: string[]; joints: Record<string, Point> }>(`/projects/${pid}/sheet`, "POST", form);
  },
  /** Cắt tấm góc quay thành bốn hình, theo thứ tự ANGLE_ORDER. */
  arsenal: () => request<Arsenal>("/arsenal"),
  addWeapon: (name: string, base: Weapon, file: File) => {
    const form = new FormData();
    form.append("name", name);
    form.append("base", base);
    form.append("file", file);
    return request<Arsenal>("/arsenal", "POST", form);
  },
  hideWeapons: (ids: Weapon[]) => request<Arsenal>("/arsenal/hidden", "PUT", { ids }),
  weaponUrl: (id: Weapon) => `${BASE}/arsenal/${id}.png`,
  cutAngles: (pid: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ files: string[] }>(`/projects/${pid}/angles`, "POST", form);
  },
  /** Đưa một bài nhạc vào phim: file trên máy hoặc bài đã làm ở trang Tạo nhạc. */
  addSong: (pid: string, from: File | { track_id: string }) => {
    const form = new FormData();
    if (from instanceof File) form.append("file", from);
    else form.append("track_id", from.track_id);
    return request<FilmSong>(`/projects/${pid}/songs`, "POST", form);
  },
  removeSong: (pid: string, file: string) => request<{ ok: boolean }>(`/projects/${pid}/songs/${file}`, "DELETE"),
  /** Video của một cảnh đã dựng, có nhạc nền như lúc ghép. */
  sceneWithMusic: (pid: string, eid: string, sid: string, music: SceneMusic) =>
    request<{ url: string }>(`${ep(pid, eid)}/scenes/${sid}/with-music`, "POST", music),
  fileUrl: (pid: string, file: string) => `${BASE}/files/${pid}/files/${file}`,

  importScript: (pid: string, o: { file: File | null; text: string; minutes: string; mode: string; use_headings: boolean }) => {
    const form = new FormData();
    if (o.file) form.append("file", o.file);
    else form.append("text", o.text);
    form.append("minutes", o.minutes);
    form.append("mode", o.mode);
    form.append("use_headings", String(o.use_headings));
    form.append("api_key", getGeminiKey());
    return request<FilmJob>(`/projects/${pid}/import`, "POST", form);
  },
  importPlan: (pid: string) => request<{ plan: ImportPlan | null }>(`/projects/${pid}/import`),
  applyImport: (pid: string, body: { episodes: { title: string; parts: number[] }[]; characters: number[] }) =>
    request<FilmOverview>(`/projects/${pid}/import/apply`, "POST", body),
  dropImport: (pid: string) => request<{ ok: boolean }>(`/projects/${pid}/import`, "DELETE"),

  createEpisode: (pid: string, title: string, idea: string) =>
    request<EpisodeView>(`/projects/${pid}/episodes`, "POST", { title, idea, can_translate: !!getGeminiKey() }),
  episode: (pid: string, eid: string) => request<EpisodeView>(ep(pid, eid)),
  updateEpisode: (pid: string, eid: string, body: Partial<Omit<FilmEpisode, "id" | "review" | "output">> & { memory?: EpisodeMemory; places?: ScriptDraft["places"] }) =>
    request<EpisodeView>(ep(pid, eid), "PUT", body),
  /** Câu lệnh kèm mẫu kịch bản để dán vào ChatGPT, Gemini... */
  scriptForm: (pid: string, eid: string, body: { idea: string; minutes: number; revise: boolean }) =>
    request<{ text: string; past: PastEpisode[] }>(`${ep(pid, eid)}/form`, "POST", body),
  readScript: (pid: string, eid: string, text: string, minutes = 0) => request<ScriptDraft>(`${ep(pid, eid)}/form/read`, "POST", { text, minutes }),
  removeEpisode: (pid: string, eid: string) => request<FilmOverview>(ep(pid, eid), "DELETE"),
  approve: (pid: string, eid: string, scene_ids: string[], approved: boolean) =>
    request<EpisodeView>(`${ep(pid, eid)}/approve`, "POST", { scene_ids, approved }),

  ai: (pid: string, eid: string, action: AiAction, more: { instruction?: string; scene_id?: string; beat_id?: string; minutes?: number } = {}) =>
    request<FilmJob>(`${ep(pid, eid)}/ai`, "POST", { action, ...more, api_key: getGeminiKey() || null }),
  applyProof: (pid: string, eid: string, beat_ids: string[]) => request<EpisodeView>(`${ep(pid, eid)}/proof`, "POST", { beat_ids }),
  panels: (pid: string, eid: string) => request<{ job: FilmJob | null }>(`${ep(pid, eid)}/panels`, "POST"),
  render: (pid: string, eid: string, scene_ids: string[]) => request<FilmJob>(`${ep(pid, eid)}/render`, "POST", { scene_ids, api_key: getGeminiKey() || null }),
  join: (pid: string, eid: string) => request<FilmJob>(`${ep(pid, eid)}/join`, "POST"),
  jobs: () => request<FilmJob[]>("/jobs"),
  cancel: (id: string) => request<{ ok: boolean }>(`/jobs/${id}/cancel`, "POST"),
  answerJob: (id: string, answer: "local" | "retry" | "stop") => request<{ ok: boolean }>(`/jobs/${id}/answer`, "POST", { answer }),
  drawMachines: () => request<DrawMachinesInfo>("/draw/hosts"),
  setDrawMachine: (host: DrawHost["host"], url: string, key?: string) => request<DrawMachinesInfo>(`/draw/hosts/${host}`, "PUT", { url, key }),
  drawSample: (pid: string, cid: string) => request<FilmJob>(`/projects/${pid}/draw/sample/${cid}`, "POST"),

  read: (pid: string, text: string, voice: FilmVoice, emotion: string, take: number) =>
    request<{ url: string }>(`/projects/${pid}/read`, "POST", { text, voice, emotion, take }),
};

/** Đọc một câu rồi phát ngay; trả về khi bắt đầu phát. */
export async function playLine(pid: string, text: string, voice: FilmVoice, emotion = "normal", take = 0) {
  const { url } = await filmApi.read(pid, text, voice, emotion, take);
  const audio = new Audio(url);
  globalAudio.play(audio);
  await audio.play();
}
