import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import { CustomTab, IdeaTab } from "@/features/music/components/ComposeTabs";
import { GeminiKeys } from "@/features/music/components/GeminiKeys";
import { GpuPanel } from "@/features/machines/GpuPanel";
import { hostLabel, openKaggle } from "@/features/music/utils";
import { musicApi } from "@/features/music/api";
import { TrackCard } from "@/features/music/components/TrackCard";
import { isActive } from "@/features/music/types";

const ACTIVE_POLL_MS = 3000;
const IDLE_POLL_MS = 20000;
const HEALTH_POLL_MS = 30000;

export default function MusicStudio() {
  const tab = useMusicStore((s) => s.tab);
  const setDraft = useMusicStore((s) => s.setDraft);
  const tracks = useMusicStore((s) => s.tracks);
  const tracksLoaded = useMusicStore((s) => s.tracksLoaded);
  const health = useMusicStore((s) => s.health);
  const loadOptions = useMusicStore((s) => s.loadOptions);
  const refreshTracks = useMusicStore((s) => s.refreshTracks);
  const refreshHealth = useMusicStore((s) => s.refreshHealth);

  const newSong = useMusicStore((s) => s.newSong);
  const writing = useMusicStore((s) => s.isWritingLyrics || s.isGenerating);
  const drafted = useMusicStore((s) => !!(s.idea.trim() || s.lyrics.trim() || s.title.trim()));

  const [showSettings, setShowSettings] = useState(false);
  const [notebookUrl, setNotebookUrl] = useState("");
  const backdropPressed = useRef(false);
  const [filter, setFilter] = useState<"all" | "favorite">("all");
  const [now, setNow] = useState(() => Date.now() / 1000);

  // Thanh nút dưới đáy: bám màn hình, rộng đúng bằng khung soạn bài (thanh bên có thể thu gọn)
  const [barSlot, setBarSlot] = useState<HTMLElement | null>(null);
  const [barBox, setBarBox] = useState<{ left: number; width: number }>();
  const composeRef = useCallback((el: HTMLDivElement | null) => {
    if (!el) return;
    const measure = () => {
      const r = el.getBoundingClientRect();
      setBarBox({ left: r.left, width: r.width });
    };
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    watch.observe(document.body);
    return () => watch.disconnect();
  }, []);

  const hasActive = tracks.some((t) => isActive(t.status) || t.singing != null);

  useEffect(() => {
    loadOptions().catch(() => toast.error("Không tải được danh sách phong cách nhạc. Backend có đang chạy không?"));
    refreshHealth();
  }, [loadOptions, refreshHealth]);

  // Link notebook Kaggle cho nút "Mở Kaggle" (đọc lại mỗi lần đóng hộp Máy chủ)
  useEffect(() => {
    if (showSettings) return;
    musicApi
      .settings()
      .then((s) => setNotebookUrl(s.notebook_url ?? ""))
      .catch(() => {});
  }, [showSettings]);

  // Danh sách bài: hỏi nhanh khi có bài đang tạo, thưa hơn khi rảnh
  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        await refreshTracks();
      } catch {
        /* backend tạm thời không phản hồi: thử lại ở lượt sau */
      }
      if (!stopped) timer = setTimeout(tick, hasActive ? ACTIVE_POLL_MS : IDLE_POLL_MS);
    };
    tick();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [refreshTracks, hasActive]);

  useEffect(() => {
    const id = setInterval(() => refreshHealth(), HEALTH_POLL_MS);
    return () => clearInterval(id);
  }, [refreshHealth]);

  // Đồng hồ cho thời gian còn lại
  useEffect(() => {
    if (!hasActive) return;
    const id = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(id);
  }, [hasActive]);

  // Chưa cấu hình thì vẫn gợi ý Kaggle như trước
  const onKaggle = !health?.host || health.host === "kaggle";

  const visible = useMemo(
    () => (filter === "favorite" ? tracks.filter((t) => t.favorite) : tracks),
    [tracks, filter],
  );

  return (
    <div className="w-full max-w-[1600px] 2k:max-w-[2000px] mx-auto pb-32 flex flex-col gap-6 animate-in fade-in duration-500">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="material-symbols-outlined text-primary text-3xl">music_note</span>
          <div>
            <h1 className="text-2xl 2k:text-3xl font-bold tracking-tight text-on-surface">Tạo nhạc AI</h1>
            <p className="text-xs text-on-surface-variant">
              AI viết lời, YuE2 hát tiếng Việt kèm nhạc nền{health?.configured && ` · chạy trên ${hostLabel(health)}`}
              {health?.host === "kaggle" && ", miễn phí"}
              {health?.host === "modal" && ", tính tiền theo thời gian máy chạy"}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {drafted && (
            <button
              type="button"
              disabled={writing}
              onClick={() => toast.success("Đã dọn chỗ cho bài mới.", { duration: 8000, action: { label: "Lấy lại", onClick: newSong() } })}
              className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white/5 border border-white/10 text-sm text-on-surface hover:bg-white/10 cursor-pointer disabled:opacity-50"
            >
              <span className="material-symbols-outlined text-[18px]">note_add</span>
              Bài mới
            </button>
          )}
          <SessionClock notebookUrl={notebookUrl} />
          <WorkerBadge />
          {notebookUrl && !health?.ok && onKaggle && (
            <button
              type="button"
              onClick={() => openKaggle(notebookUrl)}
              title="Mở notebook YuE2 Music Worker trên Kaggle để bấm Run All"
              className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-primary text-black text-sm font-semibold hover:brightness-110 cursor-pointer"
            >
              <span className="material-symbols-outlined text-[18px]">open_in_new</span>
              Mở Kaggle
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowSettings(true)}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white/5 border border-white/10 text-sm text-on-surface hover:bg-white/10 cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]">settings</span>
            Máy chủ
          </button>
        </div>
      </div>

      {health && !health.configured && (
        <div className="glass-card rounded-2xl border border-amber-500/30 bg-amber-500/5 p-4 flex flex-col sm:flex-row sm:items-center gap-3">
          <span className="material-symbols-outlined text-amber-400">info</span>
          <p className="text-sm text-on-surface flex-1">
            Chưa kết nối máy chủ tạo nhạc. Chạy notebook <b>YuE2 Music Worker</b> trên Kaggle rồi dán địa
            chỉ worker vào đây (xem hướng dẫn trong thư mục HDSD).
          </p>
          <button
            type="button"
            onClick={() => setShowSettings(true)}
            className="px-4 py-2 rounded-lg bg-primary text-black text-sm font-semibold cursor-pointer"
          >
            Kết nối
          </button>
        </div>
      )}

      {health && health.configured && !health.ok && (
        <div className="glass-card rounded-2xl border border-amber-500/30 bg-amber-500/5 p-4 flex flex-col sm:flex-row sm:items-center gap-3">
          <span className="material-symbols-outlined text-amber-400">power_off</span>
          <p className="text-sm text-on-surface flex-1">
            Worker tạo nhạc đang tắt.{" "}
            {!onKaggle
              ? health.error || `Kiểm tra lại máy chủ trên ${hostLabel(health)}.`
              : notebookUrl
              ? "Bấm Mở Kaggle, chọn Run All, đợi notebook in địa chỉ worker (vài phút) rồi quay lại đây."
              : "Lưu link notebook Kaggle trong mục Máy chủ để lần sau bật nhanh bằng một nút."}
          </p>
          <button
            type="button"
            onClick={() => (onKaggle && notebookUrl ? openKaggle(notebookUrl) : setShowSettings(true))}
            className="px-4 py-2 rounded-lg bg-primary text-black text-sm font-semibold cursor-pointer flex items-center gap-1.5"
          >
            <span className="material-symbols-outlined text-[18px]">{!onKaggle ? "settings" : notebookUrl ? "open_in_new" : "link"}</span>
            {!onKaggle ? "Mở Máy chủ" : notebookUrl ? "Mở Kaggle" : "Thêm link notebook"}
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_minmax(360px,440px)] gap-6 items-start">
        {/* Soạn bài */}
        <div ref={composeRef} className="glass-card rounded-2xl border border-white/5 p-4 md:p-6 flex flex-col gap-4">
          <div role="tablist" className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-white/5 border border-white/5">
            {(
              [
                ["idea", "Ý tưởng", "lightbulb"],
                ["custom", "Soạn nhạc", "piano"],
              ] as const
            ).map(([id, label, icon]) => (
              <button
                key={id}
                role="tab"
                type="button"
                aria-selected={tab === id}
                onClick={() => setDraft({ tab: id })}
                className={cn(
                  "flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm transition-all cursor-pointer",
                  tab === id
                    ? "bg-primary text-black font-semibold shadow-md shadow-primary/20"
                    : "text-on-surface-variant hover:text-on-surface",
                )}
              >
                <span className="material-symbols-outlined text-[18px]">{icon}</span>
                {label}
              </button>
            ))}
          </div>
          {tab === "idea" ? <IdeaTab bar={barSlot} /> : <CustomTab bar={barSlot} />}
        </div>

        {/* Danh sách bài */}
        <div className="flex flex-col gap-3 lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)]">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-on-surface flex items-center gap-2">
              Bài hát của bạn
              <span className="text-xs font-normal text-on-surface-variant">{tracks.length}</span>
            </h2>
            <div className="flex gap-1 p-0.5 rounded-lg bg-white/5 border border-white/5">
              {(
                [
                  ["all", "Tất cả"],
                  ["favorite", "Yêu thích"],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setFilter(id)}
                  className={cn(
                    "px-2.5 py-1 rounded-md text-xs cursor-pointer",
                    filter === id ? "bg-white/10 text-on-surface" : "text-on-surface-variant hover:text-on-surface",
                  )}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-col gap-3 lg:overflow-y-auto lg:pr-1 pb-2">
            {!tracksLoaded ? (
              [0, 1].map((i) => <div key={i} className="h-36 rounded-2xl bg-white/5 animate-pulse" />)
            ) : visible.length === 0 ? (
              <div className="glass-card rounded-2xl border border-dashed border-white/10 p-10 text-center text-sm text-on-surface-variant flex flex-col items-center gap-3">
                <span className="material-symbols-outlined text-4xl opacity-50">library_music</span>
                {filter === "favorite"
                  ? "Chưa có bài yêu thích. Bấm ngôi sao trên bài hát để lưu vào đây."
                  : "Chưa có bài nào. Kể ý tưởng ở bên trái để AI sáng tác bài đầu tiên."}
              </div>
            ) : (
              visible.map((t) => <TrackCard key={t.id} track={t} now={now} />)
            )}
          </div>
        </div>
      </div>

      {/* Nút chính (Phân tích ý tưởng / Tạo nhạc) luôn thấy được, không phải kéo xuống cuối trang */}
      <div
        ref={setBarSlot}
        style={barBox}
        className="fixed bottom-16 md:bottom-0 z-30 rounded-t-2xl border border-b-0 border-white/10 bg-[#0d1322]/95 backdrop-blur shadow-2xl p-4 md:px-6"
      />

      {showSettings && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          // Chỉ đóng khi cả nhấn và thả chuột đều ở nền tối (kéo chọn chữ ra ngoài không làm đóng)
          onMouseDown={(e) => {
            backdropPressed.current = e.target === e.currentTarget;
          }}
          onClick={(e) => {
            if (backdropPressed.current && e.target === e.currentTarget) setShowSettings(false);
            backdropPressed.current = false;
          }}
          onKeyDown={(e) => e.key === "Escape" && setShowSettings(false)}
          role="dialog"
          aria-modal="true"
          aria-label="Cài đặt máy chủ tạo nhạc"
        >
          <div className="w-full max-w-3xl relative animate-in fade-in zoom-in-95">
            <button
              type="button"
              onClick={() => setShowSettings(false)}
              aria-label="Đóng"
              className="absolute top-3 right-3 z-10 w-8 h-8 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-white/10 flex items-center justify-center cursor-pointer"
            >
              <span className="material-symbols-outlined text-[20px]">close</span>
            </button>
            <div className="bg-surface rounded-3xl shadow-2xl max-h-[92vh] overflow-y-auto flex flex-col gap-4">
              <GpuPanel />
              <GeminiKeys />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function formatSpan(seconds: number): string {
  const m = Math.max(0, Math.round(seconds / 60));
  if (m < 60) return `${m} phút`;
  return `${Math.floor(m / 60)} giờ ${String(m % 60).padStart(2, "0")} phút`;
}

/**
 * Thời gian GPU của phiên này + thời điểm worker tự tắt.
 * Kaggle không cho đọc quota tuần từ bên ngoài: bấm vào để mở notebook xem quota còn lại.
 */
function SessionClock({ notebookUrl }: { notebookUrl: string }) {
  const health = useMusicStore((s) => s.health);
  if (!health?.ok || health.uptime_seconds == null) return null;
  const idle = health.idle_shutdown_in_seconds;
  const busy = health.running + health.queued > 0;
  const text = (
    <>
      <span className="material-symbols-outlined text-[16px]">timer</span>
      <span>
        Phiên GPU: {formatSpan(health.uptime_seconds)}
        {!busy && idle != null && <span className="text-on-surface-variant/70"> · tự tắt sau {formatSpan(idle)}</span>}
      </span>
    </>
  );
  const cls =
    "flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs bg-white/5 border border-white/10 text-on-surface-variant";
  const onKaggle = !health.host || health.host === "kaggle";
  const title = !onKaggle
    ? `Máy ${hostLabel(health)} đã bật bao lâu. Hết việc thì máy tự tắt.`
    : "Kaggle tính quota GPU cho cả thời gian phiên đang bật (kể cả lúc không tạo nhạc). " +
    "Quota tuần còn lại chỉ xem được trên Kaggle" +
    (notebookUrl ? ": bấm để mở notebook, xem ở khung Session bên phải." : ".");
  if (!notebookUrl || !onKaggle) {
    return (
      <span className={cls} title={title}>
        {text}
      </span>
    );
  }
  return (
    <button type="button" onClick={() => openKaggle(notebookUrl)} title={title} className={cn(cls, "hover:bg-white/10 cursor-pointer")}>
      {text}
    </button>
  );
}

function WorkerBadge() {
  const health = useMusicStore((s) => s.health);
  if (!health) return null;
  if (!health.configured) {
    return (
      <span className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs bg-white/5 border border-white/10 text-on-surface-variant">
        <span className="w-2 h-2 rounded-full bg-on-surface-variant/50" />
        Chưa kết nối máy chủ
      </span>
    );
  }
  if (!health.ok) {
    return (
      <span
        title={health.error || undefined}
        className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs bg-amber-500/10 border border-amber-500/30 text-amber-300 max-w-[280px]"
      >
        <span className="w-2 h-2 rounded-full bg-amber-400 shrink-0" />
        <span className="truncate">{health.error || "Worker chưa sẵn sàng"}</span>
      </span>
    );
  }
  if (health.on_demand) {
    return (
      <span
        title="Máy GPU Modal đang nghỉ, không tính tiền. Khi bấm Tạo nhạc, máy tự bật (chờ thêm khoảng 1–2 phút)."
        className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs bg-white/5 border border-white/10 text-on-surface-variant"
      >
        <span className="w-2 h-2 rounded-full bg-emerald-400" />
        Modal · tự bật khi tạo nhạc
      </span>
    );
  }
  const idle = health.idle_shutdown_in_seconds;
  return (
    <span
      title={idle != null ? `Worker tự tắt sau ${Math.ceil(idle / 60)} phút nếu không dùng` : undefined}
      className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs bg-emerald-500/10 border border-emerald-500/30 text-emerald-300"
    >
      <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
      {hostLabel(health)} sẵn sàng · {health.ready_gpus} GPU
      {health.running + health.queued > 0 && ` · ${health.running + health.queued} bài đang tạo`}
    </span>
  );
}
