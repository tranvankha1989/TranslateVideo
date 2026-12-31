import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { isJobActive, useFilmStore } from "@/store/useFilmStore";
import { filmApi } from "./api";
import type { EpisodeView, FilmEpisode, FilmJob, FilmScene, PanelImage, ScriptDraft } from "./types";

const SAVE_DELAY_MS = 700;

/** Trạng thái một tập: sửa tại chỗ ngay, tự lưu sau khi ngừng gõ, tự gọi vẽ lại các khung đã đổi. */
export function useEpisode(projectId: string, episodeId: string) {
  const [view, setView] = useState<EpisodeView | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  // Khung tranh gần nhất của từng bước: giữ hình cũ (mờ đi) trong lúc chờ hình mới
  const [lastPanels, setLastPanels] = useState<Record<string, PanelImage>>({});
  const scenes = useRef<FilmScene[]>([]);
  const dirty = useRef(false);
  const proofedNow = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const saveChain = useRef<Promise<unknown>>(Promise.resolve());
  const track = useFilmStore((s) => s.track);
  const allJobs = useFilmStore((s) => s.jobs);
  const jobs = allJobs.filter((j) => j.episode_id === episodeId);

  const accept = useCallback((v: EpisodeView) => {
    if (dirty.current) v = { ...v, episode: { ...v.episode, scenes: scenes.current } }; // đang có chữ mới gõ: không đè lên
    else scenes.current = v.episode.scenes;
    proofedNow.current = v.proofed;
    setView(v);
    setLastPanels((old) => Object.assign({}, old, ...v.states.map((s) => s.panels)));
  }, []);

  const drawPanels = useCallback(
    async (v: EpisodeView) => {
      if (v.episode.painted || v.states.every((s) => s.panels_ready)) return; // tập vẽ bằng AI chỉ vẽ khi người dùng bấm
      const { job } = await filmApi.panels(projectId, episodeId);
      if (job) track(job);
    },
    [projectId, episodeId, track],
  );

  const reload = useCallback(async () => {
    try {
      const v = await filmApi.episode(projectId, episodeId);
      accept(v);
      setError("");
      return v;
    } catch (e) {
      setError((e as Error).message);
      return null;
    }
  }, [projectId, episodeId, accept]);

  /** Đổi tranh bối cảnh thì đọc lại tập rồi vẽ lại truyện tranh của các cảnh đó. */
  const refresh = useCallback(async () => {
    const v = await reload();
    if (v) await drawPanels(v).catch(() => undefined);
  }, [reload, drawPanels]);

  /** Lưu ngay các sửa đổi còn chờ. Trả về false nếu không lưu được. */
  const flush = useCallback(async (): Promise<boolean> => {
    clearTimeout(timer.current);
    const work = async () => {
      if (!dirty.current) return true;
      dirty.current = false;
      setSaving(true);
      try {
        const v = await filmApi.updateEpisode(projectId, episodeId, { scenes: scenes.current });
        accept(v);
        if (!dirty.current) await drawPanels(v);
        return true;
      } catch (e) {
        dirty.current = true;
        toast.error(`Chưa lưu được: ${(e as Error).message}`);
        return false;
      } finally {
        setSaving(false);
      }
    };
    const next = saveChain.current.then(work);
    saveChain.current = next;
    return next;
  }, [projectId, episodeId, accept, drawPanels]);

  const setScenes = useCallback(
    (change: (list: FilmScene[]) => FilmScene[]) => {
      scenes.current = change(scenes.current);
      dirty.current = true;
      setView((v) => v && { ...v, episode: { ...v.episode, scenes: scenes.current } });
      clearTimeout(timer.current);
      timer.current = setTimeout(() => void flush(), SAVE_DELAY_MS);
    },
    [flush],
  );

  const setMeta = useCallback(
    async (patch: Partial<Pick<FilmEpisode, "title" | "summary" | "source" | "painted" | "title_card" | "soft_end" | "end_text" | "subtitles" | "sub_lang" | "sub_size" | "sub_pos" | "english" | "minutes">>) => {
      try {
        accept(await filmApi.updateEpisode(projectId, episodeId, patch));
      } catch (e) {
        toast.error((e as Error).message);
      }
    },
    [projectId, episodeId, accept],
  );

  /** Lưu trước rồi mới bắt đầu một việc chạy nền. */
  const start = useCallback(
    async (call: () => Promise<FilmJob>) => {
      if (!(await flush())) return false;
      try {
        track(await call());
        return true;
      } catch (e) {
        toast.error((e as Error).message);
        return false;
      }
    },
    [flush, track],
  );

  /** Vẽ các khung còn thiếu của những cảnh này, hoặc vẽ lại một khung. */
  const drawFrames = useCallback(
    async (ids: string[], again = "") => {
      if (!(await flush())) return;
      try {
        const { job } = await filmApi.frames(projectId, episodeId, ids, again);
        if (job) track(job);
        else toast.success("Các khung đã vẽ đủ rồi.");
        await reload();
      } catch (e) {
        toast.error((e as Error).message);
      }
    },
    [flush, projectId, episodeId, track, reload],
  );

  /** Đưa kịch bản đọc từ AI ngoài vào tập. */
  const applyDraft = useCallback(
    async (draft: ScriptDraft, idea: string, minutes: number) => {
      if (!(await flush())) return false;
      try {
        const { title, summary, scenes: list, memory, places } = draft;
        const v = await filmApi.updateEpisode(projectId, episodeId, { scenes: list, places, idea, minutes, ...(title && { title }), ...(summary && { summary }), ...(memory && { memory }) });
        accept(v);
        toast.success("Đã đưa kịch bản vào tập. Xem từng cảnh bên dưới nhé.");
        if (v.unpainted.length) toast.warning(`Tập này có ${v.unpainted.length} nơi cần vẽ tranh: ${v.unpainted.map((p) => p.name).join(", ")}.`, { duration: 12000 });
        void drawPanels(v).catch(() => undefined);
        return true;
      } catch (e) {
        toast.error((e as Error).message);
        return false;
      }
    },
    [flush, projectId, episodeId, accept, drawPanels],
  );

  const approve = useCallback(
    async (ids: string[], approved: boolean) => {
      if (!(await flush())) return;
      try {
        accept(await filmApi.approve(projectId, episodeId, ids, approved));
      } catch (e) {
        toast.error((e as Error).message);
      }
    },
    [flush, projectId, episodeId, accept],
  );

  /** Nhận các câu sửa trong lần soát lời; tranh của khung nào có tiếng hay lời mới thì tự cập nhật. */
  const applyProof = useCallback(
    async (ids: string[]) => {
      if (!(await flush())) return false;
      try {
        accept(await filmApi.applyProof(projectId, episodeId, ids));
        return true;
      } catch (e) {
        toast.error((e as Error).message);
        return false;
      }
    },
    [flush, projectId, episodeId, accept],
  );

  useEffect(() => {
    void useFilmStore.getState().refresh().catch(() => undefined);
    void reload().then((v) => (v ? drawPanels(v) : undefined)).catch(() => undefined);
    return () => void flush(); // rời trang giữa chừng vẫn lưu nốt
  }, [reload, drawPanels, flush]);

  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => dirty.current && e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);

  // Mỗi lần một việc nhích sang bước mới thì lấy lại trạng thái cảnh
  const pulse = jobs.map((j) => `${j.id}${j.status}${j.kind === "panels" || j.kind === "frames" ? j.progress : j.scene_id}`).join("|");
  const seen = useRef("");
  useEffect(() => {
    if (seen.current === pulse) return;
    const first = !seen.current;
    seen.current = pulse;
    if (first && !jobs.some(isJobActive)) return;
    const idle = !jobs.some((j) => isJobActive(j) || (j.kind === "panels" && j.status === "error"));
    const sync = async () => {
      const v = await reload();
      if (v && idle) await drawPanels(v);
    };
    sync().catch(() => undefined);
  }, [pulse, jobs, reload, drawPanels]);

  const job = (...kinds: FilmJob["kind"][]) => jobs.find((j) => kinds.includes(j.kind) && isJobActive(j)) ?? null;
  return { view, error, saving, lastPanels, jobs, job, setScenes, setMeta, start, approve, applyProof, proofed: () => proofedNow.current, applyDraft, drawFrames, flush, reload, refresh };
}

export type EpisodeApi = ReturnType<typeof useEpisode>;
