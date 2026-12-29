import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import { musicApi, StoppedError } from "@/features/music/api";
import {
  EMPTY_STYLE,
  type CotMode,
  type LyricsProgress,
  type LyricsReview,
  type Meter,
  type SheetView,
  type SongSheet,
  type MusicOptions,
  type MusicStyleSelection,
  type MusicTrack,
  type MusicWorkerHealth,
  type SingerVoice,
  type SongLength,
  type WriteLyricsResult,
} from "@/features/music/types";

export type MusicTab = "idea" | "custom";

/** Giọng hát giữ lại từ một bài đã tạo: seed + mô tả giọng, dùng cho các bài sau. */
export interface SavedVoice {
  id: string;
  name: string;
  seed: number;
  vocal: string | null;
  timbres: string[];
  techniques: string[];
  sourceTrackId: string;
  createdAt: number;
}

/** Prompt phong cách nhạc người dùng tự lưu để dùng lại. */
export interface SavedStyle {
  id: string;
  name: string;
  prompt: string;
  createdAt: number;
}

/** Phần phong cách thuộc về giọng (nhóm khác như thể loại, cảm xúc vẫn theo từng bài). */
function voiceStyle(v: SavedVoice): Partial<MusicStyleSelection> {
  return { vocal: v.vocal, timbres: [...v.timbres], techniques: [...v.techniques] };
}

interface MusicDraft {
  tab: MusicTab;
  idea: string;
  length: SongLength;
  /** Viết kỹ: 2 bản nháp + giám khảo AI chấm chéo (chậm hơn, tốn nhiều lượt Gemini hơn). */
  careful: boolean;
  /** Hát xong thì dừng cho người dùng duyệt giọng từng câu, chưa ghép nhạc. */
  byLine: boolean;
  title: string;
  lyrics: string;
  /** Hợp âm và giai điệu đã soạn; null = để máy hát tự đặt giai điệu. */
  sheet: SheetView | null;
  /** Nhịp và giọng muốn AI dùng khi soạn; null = AI tự chọn. */
  meter: Meter | null;
  mode: "major" | "minor" | null;
  /** AI viết lời xong thì soạn luôn hợp âm, giai điệu. */
  autoSheet: boolean;
  style: MusicStyleSelection;
  variants: number;
  cot: CotMode;
  seed: number | null;
  /** Giọng đã giữ đang được chọn; vẫn giữ sau khi gửi bài để các bài sau hát cùng giọng. */
  voiceId: string | null;
  /** Giọng hát clone đang chọn làm ca sĩ (worker đổi giọng sau khi tạo bài); vẫn giữ cho các bài sau. */
  singerId: string | null;
}

interface PersistedMusic extends MusicDraft {
  savedVoices: SavedVoice[];
  savedStyles: SavedStyle[];
}

interface MusicState extends PersistedMusic {
  options: MusicOptions | null;
  tracks: MusicTrack[];
  tracksLoaded: boolean;
  health: MusicWorkerHealth | null;
  isWritingLyrics: boolean;
  /** Bước viết lời đang chạy và số giây đã chờ. */
  lyricsProgress: (LyricsProgress & { seconds: number }) | null;
  isGenerating: boolean;
  /** Đang đọc ảnh tờ nhạc hoặc đang soạn giai điệu. */
  sheetBusy: "read" | "compose" | null;
  /** Lời và phong cách ở tab Soạn nhạc vừa được AI soạn từ ý tưởng. */
  aiDrafted: boolean;
  /** Kết quả chấm của lần AI viết lời gần nhất; `lyrics` là đúng bản đã chấm (sửa lời thì không còn hiện). */
  lyricsCheck: {
    lyrics: string;
    careful: boolean;
    review: LyricsReview | null;
    warnings: string[];
    story: string;
  } | null;
  singers: SingerVoice[];

  setDraft: (patch: Partial<MusicDraft>) => void;
  setStyle: (patch: Partial<MusicStyleSelection>) => void;
  /** Lưu prompt phong cách; trùng tên thì ghi đè (sửa rồi lưu lại). */
  saveStyle: (name: string, prompt: string) => SavedStyle;
  removeStyle: (id: string) => void;
  loadOptions: () => Promise<void>;
  refreshTracks: () => Promise<void>;
  /** force = gọi thật tới máy chủ, kể cả khi việc đó bật máy Modal (tính tiền). */
  refreshHealth: (force?: boolean) => Promise<MusicWorkerHealth | null>;
  writeLyrics: (useDraftLyrics: boolean) => Promise<WriteLyricsResult>;
  /** Dừng lần viết lời đang chạy; lời đang có giữ nguyên. */
  stopLyrics: () => void;
  analyzeIdea: () => Promise<WriteLyricsResult>;
  composeSheet: () => Promise<SheetView>;
  renderSheet: (sheet: SongSheet, transpose?: number, lyrics?: string) => Promise<void>;
  /** Đọc ảnh tờ nhạc rồi thay lời, tên bài và bản nhạc đang có. Trả về ghi chú và hàm lấy lại phần cũ. */
  readSheet: (images: string[]) => Promise<{ hasNotes: boolean; note: string; undo: () => void }>;
  /** withSheet = false: bỏ qua bản nhạc, để máy hát tự đặt giai điệu. */
  generate: (withSheet?: boolean) => Promise<MusicTrack[]>;
  /** Xoá phần đang soạn để làm bài khác. Trả về hàm lấy lại phần vừa xoá. */
  newSong: () => () => void;
  reuseTrack: (track: MusicTrack) => void;
  upsertTrack: (track: MusicTrack) => void;
  /** Thêm các bài vừa gửi đi (vd: thử giọng) lên đầu danh sách. */
  addTracks: (tracks: MusicTrack[]) => void;
  removeTrack: (id: string) => void;
  saveVoice: (track: MusicTrack) => SavedVoice | null;
  removeVoice: (id: string) => void;
  /** Chọn một giọng đã giữ (null = để AI tự chọn giọng như trước). */
  selectVoice: (id: string | null) => void;
  loadSingers: () => Promise<void>;
  /** Chọn giọng hát clone làm ca sĩ (null = không đổi giọng). */
  selectSinger: (id: string | null) => void;
  removeSinger: (id: string) => Promise<void>;
}

/** Dừng lần viết lời đang chạy; null là không có. */
let stopWriting: (() => void) | null = null;

export const useMusicStore = create<MusicState>()(
  persist(
    (set, get) => ({
      tab: "idea",
      idea: "",
      length: "full",
      careful: true,
      byLine: true,
      title: "",
      lyrics: "",
      sheet: null,
      meter: null,
      mode: null,
      autoSheet: false,
      style: EMPTY_STYLE,
      variants: 2,
      cot: "full",
      seed: null,
      voiceId: null,
      savedVoices: [],
      savedStyles: [],
      singerId: null,
      singers: [],

      options: null,
      tracks: [],
      tracksLoaded: false,
      health: null,
      isWritingLyrics: false,
      lyricsProgress: null,
      isGenerating: false,
      sheetBusy: null,
      aiDrafted: false,
      lyricsCheck: null,

      setDraft: (patch) => set(patch),
      setStyle: (patch) => set((s) => ({ style: { ...s.style, ...patch } })),

      saveStyle: (name, prompt) => {
        const cleanName = name.trim().slice(0, 48) || "Phong cách của tôi";
        const cleanPrompt = prompt.trim().slice(0, 1000);
        const existing = get().savedStyles.find((v) => v.name.toLowerCase() === cleanName.toLowerCase());
        const saved: SavedStyle = existing
          ? { ...existing, name: cleanName, prompt: cleanPrompt }
          : { id: `st_${Date.now().toString(36)}`, name: cleanName, prompt: cleanPrompt, createdAt: Date.now() };
        set((s) => ({
          savedStyles: existing
            ? s.savedStyles.map((v) => (v.id === existing.id ? saved : v))
            : [saved, ...s.savedStyles].slice(0, 50),
        }));
        return saved;
      },

      removeStyle: (id) => set((s) => ({ savedStyles: s.savedStyles.filter((v) => v.id !== id) })),

      loadOptions: async () => {
        if (get().options) return;
        set({ options: await musicApi.options() });
      },

      refreshTracks: async () => {
        const { tracks } = await musicApi.tracks();
        set({ tracks, tracksLoaded: true });
      },

      refreshHealth: async (force = false) => {
        try {
          const health = await musicApi.health(force);
          set({ health });
          return health;
        } catch {
          set({ health: null });
          return null;
        }
      },

      writeLyrics: async (useDraftLyrics) => {
        const { idea, length, style, lyrics, careful } = get();
        const jobId = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
        const startedAt = Date.now();
        let active = true;
        const stopper = new AbortController();
        stopWriting = () => {
          stopper.abort(new StoppedError("Đã dừng soạn lời."));
          musicApi.stopLyrics(jobId).catch(() => {});
        };
        set({ isWritingLyrics: true, lyricsProgress: { step: 0, total: 0, label: "", note: "", seconds: 0 } });
        const timer = setInterval(async () => {
          // Không hỏi được bước thì vẫn đếm giây, giữ bước đã biết
          const next = await musicApi.lyricsProgress(jobId).catch(() => null);
          if (!active) return;
          const seconds = Math.round((Date.now() - startedAt) / 1000);
          set((s) => ({ lyricsProgress: { ...(next?.step ? next : s.lyricsProgress!), seconds } }));
        }, 1000);
        try {
          const result = await musicApi.writeLyrics(
            idea,
            length,
            style,
            useDraftLyrics ? lyrics : "",
            careful,
            jobId,
            stopper.signal,
          );
          set({
            lyrics: result.lyrics,
            title: result.title,
            sheet: null,
            lyricsCheck: {
              lyrics: result.lyrics,
              careful,
              review: result.review,
              warnings: result.warnings,
              story: result.story,
            },
          });
          return result;
        } finally {
          active = false;
          stopWriting = null;
          clearInterval(timer);
          set({ isWritingLyrics: false, lyricsProgress: null });
        }
      },

      stopLyrics: () => stopWriting?.(),

      analyzeIdea: async () => {
        // Bài mới từ ý tưởng: không dùng lời cũ đang có ở tab Soạn nhạc
        const result = await get().writeLyrics(false);
        set((s) => ({
          style: result.style ? { ...EMPTY_STYLE, ...result.style } : s.style,
          tab: "custom",
          aiDrafted: true,
        }));
        return result;
      },

      composeSheet: async () => {
        const { lyrics, title, style, meter, mode, idea } = get();
        set({ sheetBusy: "compose" });
        try {
          const sheet = await musicApi.composeSheet({ lyrics, style, meter, mode, wish: idea.slice(0, 1500), title });
          set({ sheet });
          return sheet;
        } finally {
          set({ sheetBusy: null });
        }
      },

      renderSheet: async (sheet, transpose = 0, lyrics) => {
        set({ sheet: await musicApi.renderSheet(sheet, transpose, lyrics) });
      },

      readSheet: async (images) => {
        const { title, lyrics, sheet, aiDrafted } = get();
        set({ sheetBusy: "read" });
        try {
          const found = await musicApi.readSheet(images);
          set({ lyrics: found.lyrics, title: found.title || title, sheet: found.view, aiDrafted: false });
          return { hasNotes: Boolean(found.view), note: found.note, undo: () => set({ title, lyrics, sheet, aiDrafted }) };
        } finally {
          set({ sheetBusy: null });
        }
      },

      generate: async (withSheet = true) => {
        const { sheet, title, lyrics, style, idea, cot, variants, seed, singerId, byLine } = get();
        set({ isGenerating: true });
        try {
          const res = await musicApi.generate({
            title,
            lyrics,
            style,
            idea,
            cot,
            variants,
            seed,
            singer_id: singerId,
            by_line: byLine,
            sheet: withSheet ? (sheet?.sheet ?? null) : null,
          });
          // Lời và phong cách giữ nguyên để sửa rồi tạo lại; soạn bài khác thì bấm "Bài mới"
          set((s) => ({ tracks: [...res.tracks, ...s.tracks], aiDrafted: false }));
          return res.tracks;
        } finally {
          set({ isGenerating: false });
        }
      },

      newSong: () => {
        const { tab, idea, title, lyrics, sheet, style, seed, voiceId, aiDrafted, savedVoices, singers, singerId } = get();
        // Đang giữ giọng: bài mới vẫn mang sẵn giọng đó
        const voice = savedVoices.find((v) => v.id === voiceId);
        const singer = singers.find((v) => v.id === singerId);
        const base = voice ? { ...EMPTY_STYLE, ...voiceStyle(voice) } : EMPTY_STYLE;
        set({ aiDrafted: false, tab: "idea", idea: "", title: "", lyrics: "", sheet: null, style: singer ? { ...base, vocal: singer.gender } : base, seed: voice ? voice.seed : null });
        return () => set({ tab, idea, title, lyrics, sheet, style, seed, voiceId, aiDrafted });
      },

      reuseTrack: (track) => {
        set({
          tab: "custom",
          aiDrafted: false,
          title: track.title.replace(/\s*\(bản \d+\)$/, ""),
          lyrics: track.lyrics,
          idea: track.idea,
          style: { ...EMPTY_STYLE, ...track.style },
          cot: track.cot,
          sheet: null,
        });
        if (track.has_sheet) {
          musicApi
            .trackSheet(track.id)
            .then((sheet) => get().renderSheet(sheet))
            .catch(() => undefined); // mất bản nhạc thì vẫn dùng lại được lời
        }
      },

      upsertTrack: (track) =>
        set((s) => ({
          tracks: s.tracks.map((t) => (t.id === track.id ? track : t)),
        })),

      addTracks: (tracks) => set((s) => ({ tracks: [...tracks, ...s.tracks.filter((t) => !tracks.some((n) => n.id === t.id))] })),

      removeTrack: (id) =>
        set((s) => ({ tracks: s.tracks.filter((t) => t.id !== id) })),

      saveVoice: (track) => {
        if (track.seed == null) return null;
        const existing = get().savedVoices.find((v) => v.sourceTrackId === track.id);
        if (existing) return existing;
        const voice: SavedVoice = {
          id: `v_${Date.now().toString(36)}`,
          name: track.title.trim().slice(0, 48) || "Giọng đã giữ",
          seed: track.seed,
          vocal: track.style?.vocal ?? null,
          timbres: [...(track.style?.timbres ?? [])],
          techniques: [...(track.style?.techniques ?? [])],
          sourceTrackId: track.id,
          createdAt: Date.now(),
        };
        set((s) => ({ savedVoices: [voice, ...s.savedVoices] }));
        return voice;
      },

      removeVoice: (id) =>
        set((s) => ({
          savedVoices: s.savedVoices.filter((v) => v.id !== id),
          ...(s.voiceId === id ? { voiceId: null, seed: null } : {}),
        })),

      selectVoice: (id) =>
        set((s) => {
          const voice = s.savedVoices.find((v) => v.id === id);
          if (!voice) {
            // Bỏ giữ giọng: trả phần giọng và seed về tự chọn, giữ nguyên thể loại/cảm xúc đang chọn
            return s.voiceId
              ? { voiceId: null, seed: null, style: { ...s.style, vocal: null, timbres: [], techniques: [] } }
              : {};
          }
          return { voiceId: voice.id, singerId: null, seed: voice.seed, style: { ...s.style, ...voiceStyle(voice) } };
        }),

      loadSingers: async () => {
        const singers = await musicApi.singers();
        set((s) => ({
          singers,
          // Giọng đang chọn đã bị xóa ở trang Clone giọng -> bỏ chọn
          singerId: s.singerId && singers.some((v) => v.id === s.singerId) ? s.singerId : null,
        }));
      },

      selectSinger: (id) =>
        set((s) => {
          const singer = s.singers.find((v) => v.id === id);
          if (!singer) return s.singerId ? { singerId: null, style: { ...s.style, vocal: null } } : {};
          // YuE2 hát cùng giới tính với giọng clone; bỏ "giọng đã giữ" vì hai cách chọn ca sĩ loại trừ nhau
          return {
            singerId: singer.id,
            voiceId: null,
            seed: s.voiceId ? null : s.seed,
            style: { ...s.style, vocal: singer.gender },
          };
        }),

      removeSinger: async (id) => {
        await musicApi.deleteSinger(id);
        set((s) => ({
          singers: s.singers.filter((v) => v.id !== id),
          singerId: s.singerId === id ? null : s.singerId,
        }));
      },
    }),
    {
      name: "music-studio-draft",
      storage: createJSONStorage(() => localStorage),
      partialize: (s): PersistedMusic => ({
        tab: s.tab,
        idea: s.idea,
        length: s.length,
        careful: s.careful,
        byLine: s.byLine,
        title: s.title,
        lyrics: s.lyrics,
        sheet: s.sheet,
        meter: s.meter,
        mode: s.mode,
        autoSheet: s.autoSheet,
        style: s.style,
        variants: s.variants,
        cot: s.cot,
        seed: s.seed,
        voiceId: s.voiceId,
        savedVoices: s.savedVoices,
        savedStyles: s.savedStyles,
        singerId: s.singerId,
      }),
    },
  ),
);
