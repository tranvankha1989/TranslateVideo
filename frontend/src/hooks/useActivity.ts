import { useEffect, useRef, useState } from "react";
import { isActive } from "@/features/music/types";
import { STAGE_LABELS } from "@/features/music/utils";
import { STEP_LABELS } from "@/features/video-translate/types";
import { useActivityStore } from "@/store/useActivityStore";
import { isJobActive, useFilmStore } from "@/store/useFilmStore";
import { useMusicStore } from "@/store/useMusicStore";
import { useTTSStore } from "@/store/useTTSStore";
import { useVideoTranslateStore } from "@/store/useVideoTranslateStore";

export interface Activity {
  id: string;
  label: string;
  /** 0..100; null là chưa đo được. */
  percent: number | null;
  /** Đã chờ bao nhiêu giây. */
  seconds: number;
  to?: string;
}

/** Việc nào xong trong chốc lát thì không cần báo. */
const SHOW_AFTER = 1;

/** Mọi việc app đang làm, gom từ tất cả các trang. */
export function useActivity(): Activity[] {
  const film = useFilmStore((s) => s.jobs);
  const tracks = useMusicStore((s) => s.tracks);
  const writing = useMusicStore((s) => s.isWritingLyrics);
  const lyrics = useMusicStore((s) => s.lyricsProgress);
  const speaking = useTTSStore((s) => s.isLoading);
  const spoken = useTTSStore((s) => s.generationProgress);
  const translating = useVideoTranslateStore((s) => s.isProcessing);
  const video = useVideoTranslateStore((s) => s.taskStatus);
  const pending = useActivityStore((s) => s.pending);

  const found: Omit<Activity, "seconds">[] = film
    .filter(isJobActive)
    .map((j) => ({ id: j.id, label: j.label, percent: Math.round(j.progress * 100), to: `/film/${j.project_id}${j.episode_id ? `/${j.episode_id}` : ""}` }));
  for (const t of tracks)
    if (isActive(t.status)) found.push({ id: t.id, label: `Bài hát "${t.title}"${t.stage ? `: ${STAGE_LABELS[t.stage] ?? t.stage}` : ""}`, percent: Math.round(t.progress), to: "/music" });
  for (const t of tracks)
    if (t.singing != null) found.push({ id: `line-${t.id}`, label: `Hát lại câu trong bài "${t.title}"`, percent: Math.round(t.singing), to: "/music" });
  if (writing) found.push({ id: "lyrics", label: lyrics?.label || "AI đang viết lời", percent: lyrics?.total ? Math.round((lyrics.step / lyrics.total) * 100) : null, to: "/music" });
  if (speaking)
    found.push({ id: "speech", label: spoken.total ? `Đang tạo giọng đọc, câu ${spoken.current}/${spoken.total}` : "Đang tạo giọng đọc", percent: spoken.total ? Math.round((spoken.current / spoken.total) * 100) : null, to: "/" });
  if (translating)
    found.push({ id: "video", label: (video && STEP_LABELS[video.current_step]?.label) || "Đang dịch video", percent: video ? Math.round(video.progress) : null, to: "/video-translate" });
  // Việc đã có dòng riêng ở trên thì không báo thêm lời gọi máy chủ của chính nó
  if (!found.length) for (const p of pending.slice(0, 1)) found.push({ id: `call-${p.id}`, label: p.label, percent: null });

  const since = useRef(new Map<string, number>());
  const [now, setNow] = useState(() => Date.now());
  const ids = found.map((f) => f.id).join("|");
  useEffect(() => {
    const live = ids ? ids.split("|") : [];
    const begun = since.current;
    for (const id of begun.keys()) if (!live.includes(id)) begun.delete(id);
    for (const id of live) if (!begun.has(id)) begun.set(id, Date.now());
    if (!live.length) return;
    const tick = () => setNow(Date.now());
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [ids]);

  return found
    .map((f) => ({ ...f, seconds: Math.max(0, Math.floor((now - (since.current.get(f.id) ?? now)) / 1000)) }))
    .filter((f) => f.seconds >= SHOW_AFTER);
}
