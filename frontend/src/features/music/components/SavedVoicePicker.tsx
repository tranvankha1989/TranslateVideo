import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import { audioSrc } from "../api";
import { SingerDesigner } from "./SingerDesigner";

/** Một dòng trong danh sách ca sĩ. */
interface Option {
  key: string;
  kind: "auto" | "singer" | "voice";
  id: string | null;
  name: string;
  sub: string;
  icon: string;
  /** File nghe thử; startRatio: bắt đầu nghe từ đâu (bài hát thì bỏ đoạn dạo đầu). */
  preview?: { url: string; startRatio: number };
}

/**
 * Chọn ca sĩ cho bài mới (danh sách xổ xuống, rê chuột để nghe thử):
 * - AI tự chọn: YuE2 tự nghĩ ra giọng.
 * - Giọng hát clone (thu âm, hoặc lưu từ bài đã tạo): đổi giọng sau khi tạo nhạc.
 * - Giọng đã giữ từ bài trước (seed + mô tả giọng): hát gần giống, không cần đổi giọng.
 */
export function SavedVoicePicker() {
  const savedVoices = useMusicStore((s) => s.savedVoices);
  const voiceId = useMusicStore((s) => s.voiceId);
  const selectVoice = useMusicStore((s) => s.selectVoice);
  const removeVoice = useMusicStore((s) => s.removeVoice);
  const singers = useMusicStore((s) => s.singers);
  const singerId = useMusicStore((s) => s.singerId);
  const selectSinger = useMusicStore((s) => s.selectSinger);
  const removeSinger = useMusicStore((s) => s.removeSinger);
  const loadSingers = useMusicStore((s) => s.loadSingers);
  const tracks = useMusicStore((s) => s.tracks);
  const health = useMusicStore((s) => s.health);

  const [open, setOpen] = useState(false);
  const [designing, setDesigning] = useState(false);
  const [playing, setPlaying] = useState<string | null>(null);
  const [loading, setLoading] = useState<string | null>(null);
  const [confirmKey, setConfirmKey] = useState<string | null>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const hoverRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    loadSingers().catch(() => {});
  }, [loadSingers]);

  useEffect(() => {
    const audio = new Audio();
    audio.onended = audio.onerror = () => {
      setPlaying(null);
      setLoading(null);
    };
    audio.onplaying = () => setLoading(null);
    audioRef.current = audio;
    return () => {
      if (hoverRef.current) clearTimeout(hoverRef.current);
      audio.pause();
      audio.src = "";
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) {
        setOpen(false);
        stop();
      }
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, [open]);

  useEffect(() => {
    if (!confirmKey) return;
    const t = setTimeout(() => setConfirmKey(null), 3500);
    return () => clearTimeout(t);
  }, [confirmKey]);

  function stop() {
    if (hoverRef.current) clearTimeout(hoverRef.current);
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.currentTime = 0;
    }
    setPlaying(null);
    setLoading(null);
  }

  const play = (opt: Option) => {
    const audio = audioRef.current;
    if (!audio || !opt.preview) return;
    if (playing === opt.key) {
      stop();
      return;
    }
    stop();
    setPlaying(opt.key);
    setLoading(opt.key);
    const { url, startRatio } = opt.preview;
    audio.src = audioSrc(url);
    audio.onloadedmetadata = () => {
      if (startRatio > 0 && Number.isFinite(audio.duration)) audio.currentTime = audio.duration * startRatio;
    };
    audio.play().catch(() => {
      setPlaying(null);
      setLoading(null);
    });
  };

  const hover = (opt: Option) => {
    if (hoverRef.current) clearTimeout(hoverRef.current);
    if (!opt.preview) return;
    hoverRef.current = setTimeout(() => play(opt), 200);
  };

  const options: Option[] = [
    { key: "auto", kind: "auto", id: null, name: "AI tự chọn", sub: "Mỗi bài một giọng mới", icon: "shuffle" },
    ...singers.map<Option>((v) => ({
      key: v.id,
      kind: "singer",
      id: v.id,
      name: v.name,
      sub: `Giọng hát clone · ${v.gender === "female" ? "Nữ" : "Nam"} · mẫu ${v.duration.toFixed(0)} giây`,
      icon: v.gender === "female" ? "face_3" : "face",
      preview: { url: v.url, startRatio: 0 },
    })),
    ...savedVoices.map<Option>((v) => {
      const src = tracks.find((t) => t.id === v.sourceTrackId && t.audio_url);
      return {
        key: v.id,
        kind: "voice",
        id: v.id,
        name: v.name,
        sub: src ? "Giọng đã giữ từ bài trước · hát gần giống" : "Giọng đã giữ · bài gốc đã xóa nên không nghe thử được",
        icon: "mic",
        preview: src?.audio_url ? { url: src.audio_url, startRatio: 0.25 } : undefined,
      };
    }),
  ];

  const current =
    options.find((o) => (o.kind === "singer" && o.id === singerId) || (o.kind === "voice" && o.id === voiceId)) ??
    options[0];

  const choose = (opt: Option) => {
    stop();
    if (opt.kind === "auto") {
      selectVoice(null);
      selectSinger(null);
    } else if (opt.kind === "singer") selectSinger(opt.id);
    else selectVoice(opt.id);
    setOpen(false);
  };

  const remove = (opt: Option) => {
    if (confirmKey !== opt.key) {
      setConfirmKey(opt.key);
      return;
    }
    setConfirmKey(null);
    stop();
    if (opt.kind === "singer" && opt.id) {
      removeSinger(opt.id)
        .then(() => toast.success(`Đã xóa giọng hát "${opt.name}".`))
        .catch((e: Error) => toast.error(e.message || "Không xóa được giọng hát."));
    } else if (opt.kind === "voice" && opt.id) {
      removeVoice(opt.id);
      toast.success(`Đã xóa giọng "${opt.name}".`);
    }
  };

  const section = (title: string, icon: string, list: Option[]) =>
    list.length > 0 && (
      <div className="flex flex-col gap-0.5">
        <div className="px-2 pt-1.5 pb-1 text-[10px] font-bold text-primary uppercase tracking-wider flex items-center gap-1.5">
          <span className="material-symbols-outlined text-[14px]">{icon}</span>
          {title}
        </div>
        {list.map((opt) => {
          const selected = opt.key === current.key;
          const isPlaying = playing === opt.key;
          return (
            <div
              key={opt.key}
              onMouseEnter={() => hover(opt)}
              onClick={() => choose(opt)}
              className={cn(
                "group flex items-center gap-2 px-2.5 py-1.5 rounded-xl text-xs cursor-pointer border transition-colors",
                selected ? "bg-primary/15 border-primary/40 text-on-surface" : "border-transparent hover:bg-white/5",
              )}
            >
              {opt.preview ? (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    play(opt);
                  }}
                  title={isPlaying ? "Dừng" : "Nghe thử"}
                  className={cn(
                    "w-7 h-7 rounded-lg flex items-center justify-center shrink-0 border cursor-pointer transition-colors",
                    isPlaying
                      ? "bg-primary text-black border-primary"
                      : "bg-white/5 text-primary border-white/10 group-hover:border-primary/40",
                  )}
                >
                  <span className={cn("material-symbols-outlined text-[16px]", loading === opt.key && "animate-spin")}>
                    {loading === opt.key ? "progress_activity" : isPlaying ? "stop" : "play_arrow"}
                  </span>
                </button>
              ) : (
                <span className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0 bg-white/5 text-on-surface-variant border border-white/10">
                  <span className="material-symbols-outlined text-[16px]">{opt.icon}</span>
                </span>
              )}
              <div className="flex flex-col min-w-0 flex-1">
                <span className="truncate font-medium text-on-surface">{opt.name}</span>
                <span className="truncate text-[10px] text-on-surface-variant">{opt.sub}</span>
              </div>
              {selected && (
                <span className="text-[10px] px-1.5 py-0.5 rounded bg-primary/20 text-primary font-semibold shrink-0">
                  Đang chọn
                </span>
              )}
              {opt.kind !== "auto" && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    remove(opt);
                  }}
                  aria-label={`Xóa ${opt.name}`}
                  title={confirmKey === opt.key ? "Bấm lần nữa để xóa" : "Xóa"}
                  className={cn(
                    "h-6 rounded-md flex items-center justify-center cursor-pointer transition-colors shrink-0",
                    confirmKey === opt.key
                      ? "px-1.5 bg-error/20 text-error text-[11px]"
                      : "w-6 text-on-surface-variant opacity-0 group-hover:opacity-100 hover:bg-white/10",
                  )}
                >
                  {confirmKey === opt.key ? "Xóa?" : <span className="material-symbols-outlined text-[14px]">close</span>}
                </button>
              )}
            </div>
          );
        })}
      </div>
    );

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <span className="material-symbols-outlined text-[18px] text-primary">record_voice_over</span>
        <span className="text-sm font-semibold text-on-surface">Ca sĩ</span>
      </div>

      <div ref={boxRef} className="relative">
        <button
          type="button"
          onClick={() => {
            if (open) stop();
            setOpen((v) => !v);
          }}
          aria-expanded={open}
          className={cn(
            "w-full flex items-center justify-between gap-2 px-3.5 py-2.5 rounded-xl border text-left transition-colors cursor-pointer",
            open
              ? "bg-surface-variant/90 border-primary ring-1 ring-primary/30"
              : "bg-surface-variant/60 border-white/10 hover:border-white/20",
          )}
        >
          <span className="flex items-center gap-2.5 min-w-0">
            <span className="w-7 h-7 rounded-lg bg-primary/15 text-primary flex items-center justify-center shrink-0">
              <span className="material-symbols-outlined text-[16px]">{current.icon}</span>
            </span>
            <span className="flex flex-col min-w-0">
              <span className="text-sm font-medium text-on-surface truncate">{current.name}</span>
              <span className="text-[10px] text-on-surface-variant truncate">{current.sub}</span>
            </span>
          </span>
          <span
            className={cn(
              "material-symbols-outlined text-[18px] text-on-surface-variant transition-transform",
              open && "rotate-180 text-primary",
            )}
          >
            expand_more
          </span>
        </button>

        {open && (
          <div
            style={{
              backgroundColor: "rgba(14, 16, 24, 0.92)",
              backdropFilter: "blur(40px) saturate(180%)",
              WebkitBackdropFilter: "blur(40px) saturate(180%)",
            }}
            className="absolute left-0 right-0 top-full mt-2 z-50 border border-white/15 rounded-2xl shadow-[0_20px_60px_rgba(0,0,0,0.8)] overflow-hidden flex flex-col max-h-[340px]"
          >
            <div className="px-3.5 py-1.5 border-b border-white/10 flex items-center justify-between text-xs shrink-0">
              <span className="font-semibold text-on-surface">Chọn ca sĩ ({options.length - 1} giọng đã lưu)</span>
              <span className="text-[10px] text-primary flex items-center gap-1">
                <span className="material-symbols-outlined text-[13px] animate-pulse">volume_up</span>
                Rê chuột để nghe thử
              </span>
            </div>
            <div className="overflow-y-auto p-1.5 flex flex-col gap-1.5" onMouseLeave={stop}>
              {section("Mặc định", "auto_awesome", options.filter((o) => o.kind === "auto"))}
              {section("Giọng hát clone", "graphic_eq", options.filter((o) => o.kind === "singer"))}
              {section("Giọng đã giữ từ bài trước", "mic", options.filter((o) => o.kind === "voice"))}
            </div>
            <div className="border-t border-white/10 p-1.5 grid grid-cols-2 gap-1.5 shrink-0">
              <button
                type="button"
                onClick={() => {
                  stop();
                  setOpen(false);
                  setDesigning(true);
                }}
                className="h-9 rounded-lg bg-primary/10 border border-primary/30 text-primary text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer hover:bg-primary/20"
              >
                <span className="material-symbols-outlined text-[16px]">tune</span>
                Thiết kế giọng hát mới
              </button>
              <Link
                to="/cloning-voice"
                className="h-9 rounded-lg bg-white/5 border border-white/10 text-on-surface-variant text-xs flex items-center justify-center gap-1.5 hover:text-on-surface hover:bg-white/10"
              >
                <span className="material-symbols-outlined text-[16px]">upload_file</span>
                Từ file thu âm
              </Link>
            </div>
          </div>
        )}
      </div>

      {designing && <SingerDesigner onClose={() => setDesigning(false)} />}

      <p className="text-[11px] text-on-surface-variant leading-relaxed">
        {current.kind === "singer" ? (
          "AI tạo bài trước, sau đó đổi giọng hát sang giọng đã chọn (mất thêm vài phút). Bài xong vẫn giữ bản giọng AI gốc để so sánh."
        ) : current.kind === "voice" ? (
          "Các bài sau sẽ hát gần giống giọng này (AI tạo lại giọng mỗi bài nên không giống hệt). Bản 2 trở đi sẽ khác hơn bản 1."
        ) : (
          <>
            Muốn mọi bài cùng một ca sĩ: bấm <b>Thiết kế giọng hát mới</b>, hoặc bấm{" "}
            <span className="material-symbols-outlined text-[13px] align-middle">person_add</span>{" "}
            <b>Lưu làm Ca sĩ</b> trên một bài ưng ý ở danh sách bên phải.
          </>
        )}
      </p>
      {current.kind === "singer" && health?.ok && <VoiceCloneState />}
    </div>
  );
}

/** Trạng thái công cụ đổi giọng trên worker Kaggle. */
function VoiceCloneState() {
  const state = useMusicStore((s) => s.health?.voice_clone_state);
  const error = useMusicStore((s) => s.health?.voice_clone_error);
  if (state === "ready") return null;
  const msg =
    state === "installing"
      ? "Worker đang cài công cụ đổi giọng (lần đầu mất khoảng 10 phút). Bài vẫn tạo được, phần đổi giọng sẽ chờ cài xong."
      : state === "failed"
        ? `Worker cài công cụ đổi giọng bị lỗi${error ? `: ${error}` : ""}. Bài sẽ giữ giọng AI gốc.`
        : state === "disabled"
          ? "Worker đang tắt đổi giọng (VOICE_CLONE = False trong notebook). Bài sẽ giữ giọng AI gốc."
          : "Worker đang chạy notebook cũ chưa hỗ trợ đổi giọng. Hãy import lại notebook Worker mới rồi chạy lại.";
  return (
    <p
      className={cn(
        "text-[11px] leading-relaxed px-3 py-2 rounded-lg border",
        state === "installing"
          ? "bg-sky-500/10 border-sky-500/30 text-sky-200"
          : "bg-amber-500/10 border-amber-500/30 text-amber-200",
      )}
    >
      {msg}
    </p>
  );
}
