import { useEffect, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { downloadAudioFile } from "@/utils/download";
import { useMusicStore } from "@/store/useMusicStore";
import { LineReview } from "./LineReview";
import { audioSrc, musicApi } from "../api";
import { isActive, type MusicTrack } from "../types";
import {
  formatDuration,
  etaSeconds,
  formatMinutes,
  STAGE_LABELS,
} from "../utils";

interface TrackCardProps {
  track: MusicTrack;
  now: number;
}

function safeFileName(title: string): string {
  return title.replace(/[\\/:*?"<>|]+/g, "").trim().slice(0, 120) || "bai-hat";
}

export function TrackCard({ track, now }: TrackCardProps) {
  const upsertTrack = useMusicStore((s) => s.upsertTrack);
  const removeTrack = useMusicStore((s) => s.removeTrack);
  const reuseTrack = useMusicStore((s) => s.reuseTrack);
  const saveVoice = useMusicStore((s) => s.saveVoice);
  const selectVoice = useMusicStore((s) => s.selectVoice);
  const voiceSaved = useMusicStore((s) => s.savedVoices.some((v) => v.sourceTrackId === track.id));
  const loadSingers = useMusicStore((s) => s.loadSingers);
  const selectSinger = useMusicStore((s) => s.selectSinger);

  const [editing, setEditing] = useState(false);
  const [titleDraft, setTitleDraft] = useState(track.title);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [showLyrics, setShowLyrics] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [busy, setBusy] = useState(false);
  // Bài đổi sang giọng clone: cho nghe/tải cả bản giọng AI gốc
  const [showOriginal, setShowOriginal] = useState(false);
  const playUrl = showOriginal && track.original_audio_url ? track.original_audio_url : track.audio_url;
  // Lưu giọng ca sĩ của bài này làm giọng hát clone
  const [singerForm, setSingerForm] = useState(false);
  const [singerName, setSingerName] = useState("");
  const [singerGender, setSingerGender] = useState<"male" | "female" | null>(null);
  const [savingSinger, setSavingSinger] = useState(false);

  useEffect(() => {
    if (!confirmDelete) return;
    const t = setTimeout(() => setConfirmDelete(false), 4000);
    return () => clearTimeout(t);
  }, [confirmDelete]);

  const active = isActive(track.status);

  const patch = async (body: { title?: string; favorite?: boolean }) => {
    try {
      upsertTrack(await musicApi.updateTrack(track.id, body));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const saveTitle = async () => {
    setEditing(false);
    const title = titleDraft.trim();
    if (title && title !== track.title) await patch({ title });
  };

  const cancel = async () => {
    setBusy(true);
    try {
      upsertTrack(await musicApi.cancelTrack(track.id));
      toast.success("Đã gửi lệnh hủy bài đang tạo.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    setBusy(true);
    try {
      await musicApi.deleteTrack(track.id);
      removeTrack(track.id);
      toast.success("Đã xóa bài hát.");
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  };

  const download = () => {
    if (!playUrl) return;
    const ext = playUrl.split(".").pop() || "mp3";
    const suffix = playUrl === track.original_audio_url ? " (giọng AI gốc)" : "";
    downloadAudioFile(audioSrc(playUrl), `${safeFileName(track.title)}${suffix}.${ext}`);
  };

  const openSingerForm = () => {
    const vocal = track.style?.vocal;
    setSingerName(`Ca sĩ ${track.title}`.slice(0, 60));
    setSingerGender(vocal === "male" || vocal === "female" ? vocal : null);
    setSingerForm(true);
  };

  const saveSinger = async () => {
    if (!singerName.trim()) {
      toast.error("Hãy đặt tên cho ca sĩ.");
      return;
    }
    if (!singerGender) {
      toast.error("Hãy chọn giọng Nam hoặc Nữ để AI soạn bài đúng tông.");
      return;
    }
    setSavingSinger(true);
    try {
      const singer = await musicApi.saveSingerFromTrack(track.id, {
        name: singerName.trim(),
        gender: singerGender,
        variant: showOriginal && track.original_audio_url ? "original" : "main",
      });
      await loadSingers();
      selectSinger(singer.id);
      setSingerForm(false);
      toast.success(`Đã lưu ca sĩ "${singer.name}" (${singer.duration.toFixed(0)} giây mẫu) và chọn cho bài tiếp theo.`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setSavingSinger(false);
    }
  };

  // Thời gian còn lại ước tính (chỉ khi đang chạy)
  let etaText = "";
  const left = etaSeconds(track, now);
  if (left !== null) {
    etaText = left > 30 ? `còn khoảng ${formatMinutes(left)}` : "sắp xong";
  } else if (track.status === "queued" && track.queue_position) {
    etaText = `đứng thứ ${track.queue_position} trong hàng chờ`;
  }

  return (
    <div
      className={cn(
        "glass-card rounded-2xl border p-4 flex flex-col gap-3 transition-colors",
        active ? "border-primary/30" : "border-white/5",
        track.status === "failed" && "border-error/30",
      )}
    >
      <div className="flex items-start gap-3">
        <div
          className={cn(
            "w-11 h-11 rounded-xl flex items-center justify-center shrink-0 border border-white/5",
            track.status === "completed" ? "bg-primary/15 text-primary" : "bg-surface-variant text-on-surface-variant",
          )}
        >
          <span className={cn("material-symbols-outlined", active && "animate-pulse")}>
            {track.status === "failed"
              ? "error"
              : track.status === "cancelled"
                ? "block"
                : active
                  ? "graphic_eq"
                  : "music_note"}
          </span>
        </div>

        <div className="flex-1 min-w-0">
          {editing ? (
            <input
              autoFocus
              value={titleDraft}
              maxLength={200}
              onChange={(e) => setTitleDraft(e.target.value)}
              onBlur={saveTitle}
              onKeyDown={(e) => {
                if (e.key === "Enter") e.currentTarget.blur();
                if (e.key === "Escape") {
                  setTitleDraft(track.title);
                  setEditing(false);
                }
              }}
              className="w-full bg-surface-dim border border-primary/50 rounded-md px-2 py-1 text-sm text-on-surface focus:outline-none"
            />
          ) : (
            <button
              type="button"
              onClick={() => {
                setTitleDraft(track.title);
                setEditing(true);
              }}
              title="Bấm để đổi tên"
              className="text-left w-full font-semibold text-sm text-on-surface truncate hover:text-primary transition-colors cursor-text"
            >
              {track.title}
            </button>
          )}
          <p className="text-[11px] text-on-surface-variant truncate mt-0.5" title={track.style_text}>
            {track.singer_name && (
              <span className="inline-flex items-center gap-0.5 mr-1.5 px-1.5 rounded bg-primary/15 text-primary font-semibold align-middle">
                <span className="material-symbols-outlined text-[12px]">record_voice_over</span>
                {track.singer_name}
              </span>
            )}
            {track.style_text}
          </p>
        </div>

        <button
          type="button"
          onClick={() => patch({ favorite: !track.favorite })}
          aria-label={track.favorite ? "Bỏ yêu thích" : "Yêu thích"}
          className={cn(
            "w-8 h-8 rounded-lg flex items-center justify-center transition-colors cursor-pointer shrink-0",
            track.favorite ? "text-amber-400" : "text-on-surface-variant hover:text-amber-300",
          )}
        >
          <span
            className="material-symbols-outlined text-[20px]"
            style={track.favorite ? { fontVariationSettings: "'FILL' 1" } : undefined}
          >
            star
          </span>
        </button>
      </div>

      {active && (
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between text-[11px] text-on-surface-variant">
            <span>
              {STAGE_LABELS[track.stage] || track.stage}
              {etaText && ` · ${etaText}`}
            </span>
            <span className="font-mono">{track.progress.toFixed(0)}%</span>
          </div>
          <div className="h-1.5 rounded-full bg-white/5 overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-primary/70 to-primary transition-[width] duration-700"
              style={{ width: `${Math.max(2, track.progress)}%` }}
            />
          </div>
        </div>
      )}

      {track.status === "completed" && track.original_audio_url && (
        <div className="flex p-0.5 rounded-lg bg-white/[0.04] border border-white/5 text-[11px] self-start">
          {[
            { orig: false, label: `Giọng ${track.singer_name || "clone"}` },
            { orig: true, label: "Giọng AI gốc" },
          ].map((o) => (
            <button
              key={o.label}
              type="button"
              onClick={() => setShowOriginal(o.orig)}
              className={cn(
                "h-7 px-3 rounded-md transition-colors cursor-pointer",
                showOriginal === o.orig ? "bg-primary/20 text-primary font-semibold" : "text-on-surface-variant hover:text-on-surface",
              )}
            >
              {o.label}
            </button>
          ))}
        </div>
      )}

      {track.status === "completed" && playUrl && (
        <audio key={playUrl} controls preload="none" src={audioSrc(playUrl)} className="w-full h-10" />
      )}

      {track.status === "completed" && track.lines === "review" && (
        <button
          type="button"
          onClick={() => setReviewing(true)}
          className="min-h-11 px-4 rounded-xl bg-primary text-black text-sm font-semibold flex items-center justify-center gap-2 cursor-pointer hover:brightness-110"
        >
          <span className="material-symbols-outlined text-[20px]">mic</span>
          Nghe và duyệt từng câu
        </button>
      )}
      {track.singing != null && !active && (
        <p className="text-xs text-primary">Đang hát lại câu bạn sửa, {Math.round(track.singing)}%</p>
      )}
      {reviewing && <LineReview track={track} onClose={() => setReviewing(false)} />}

      {track.error && (
        <p className={cn("text-xs", track.status === "failed" ? "text-error" : "text-amber-400")}>
          {track.error}
        </p>
      )}

      {singerForm && (
        <div className="rounded-xl border border-primary/30 bg-primary/5 p-3 flex flex-col gap-2.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-on-surface">
            <span className="material-symbols-outlined text-[18px] text-primary">person_add</span>
            Lưu giọng hát bài này làm Ca sĩ
          </div>
          <p className="text-[11px] text-on-surface-variant leading-relaxed">
            App lấy khoảng 45 giây giữa bài
            {track.original_audio_url ? (showOriginal ? " (bản giọng AI gốc)" : ` (bản giọng ${track.singer_name || "clone"})`) : ""},
            tách nhạc nền rồi lưu ~25 giây tiếng hát. Các bài sau chọn ca sĩ này sẽ được đổi sang đúng giọng này.
          </p>
          <input
            type="text"
            value={singerName}
            maxLength={60}
            disabled={savingSinger}
            onChange={(e) => setSingerName(e.target.value)}
            placeholder="Tên ca sĩ"
            className="bg-surface-dim border border-white/10 rounded-lg px-3 py-2 text-sm text-on-surface focus:outline-none focus:border-primary disabled:opacity-60"
          />
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                { id: "female", label: "Giọng nữ", icon: "face_3" },
                { id: "male", label: "Giọng nam", icon: "face" },
              ] as const
            ).map((g) => (
              <button
                key={g.id}
                type="button"
                disabled={savingSinger}
                onClick={() => setSingerGender(g.id)}
                aria-pressed={singerGender === g.id}
                className={cn(
                  "h-8 px-3 rounded-lg text-xs border flex items-center gap-1.5 cursor-pointer transition-colors",
                  singerGender === g.id
                    ? "bg-primary/15 border-primary/60 text-primary font-semibold"
                    : "bg-white/[0.03] border-white/10 text-on-surface-variant hover:text-on-surface",
                )}
              >
                <span className="material-symbols-outlined text-[16px]">{g.icon}</span>
                {g.label}
              </button>
            ))}
            <div className="ml-auto flex gap-1.5">
              <button
                type="button"
                onClick={() => setSingerForm(false)}
                disabled={savingSinger}
                className="h-8 px-3 rounded-lg bg-white/5 border border-white/10 text-xs text-on-surface-variant hover:text-on-surface cursor-pointer disabled:opacity-50"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={saveSinger}
                disabled={savingSinger}
                className="h-8 px-3.5 rounded-lg bg-primary text-black text-xs font-semibold flex items-center gap-1.5 cursor-pointer disabled:opacity-70 disabled:cursor-wait"
              >
                <span className={cn("material-symbols-outlined text-[16px]", savingSinger && "animate-spin")}>
                  {savingSinger ? "progress_activity" : "save"}
                </span>
                {savingSinger ? "Đang tách giọng hát (1–3 phút)..." : "Lưu ca sĩ"}
              </button>
            </div>
          </div>
        </div>
      )}

      {showLyrics && (
        <pre className="text-xs text-on-surface-variant whitespace-pre-wrap font-mono-data bg-surface-dim/60 rounded-lg p-3 max-h-60 overflow-y-auto border border-white/5">
          {track.lyrics}
        </pre>
      )}

      <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-white/5">
        <span className="text-[11px] text-on-surface-variant mr-auto">
          {track.status === "completed"
            ? `${formatDuration(track.duration_seconds)} · tạo trong ${formatMinutes(track.gen_seconds || 0)}`
            : new Date(track.created_at * 1000).toLocaleString("vi-VN", {
                hour: "2-digit",
                minute: "2-digit",
                day: "2-digit",
                month: "2-digit",
              })}
        </span>

        <IconButton icon="lyrics" label={showLyrics ? "Ẩn lời" : "Xem lời"} onClick={() => setShowLyrics((v) => !v)} />
        <IconButton
          icon="edit_note"
          label="Dùng lại lời & phong cách"
          onClick={() => {
            reuseTrack(track);
            toast.success("Đã đưa lời và phong cách vào tab Soạn nhạc.");
          }}
        />
        {track.status === "completed" && track.seed != null && !track.singer_id && (
          <IconButton
            icon="record_voice_over"
            label={voiceSaved ? "Đã giữ giọng này (bấm để chọn làm ca sĩ)" : "Giữ giọng này cho các bài sau"}
            active={voiceSaved}
            onClick={() => {
              const voice = saveVoice(track);
              if (!voice) return;
              selectVoice(voice.id);
              toast.success(
                voiceSaved
                  ? `Đã chọn giọng "${voice.name}" làm ca sĩ cho bài tiếp theo.`
                  : `Đã giữ giọng "${voice.name}". Bài tiếp theo sẽ hát gần giống giọng này (mục Ca sĩ).`,
              );
            }}
          />
        )}
        {track.status === "completed" && track.audio_url && (
          <IconButton
            icon="person_add"
            label="Lưu giọng hát bài này làm Ca sĩ"
            active={singerForm}
            onClick={() => (singerForm ? setSingerForm(false) : openSingerForm())}
          />
        )}
        {track.lines === "done" && <IconButton icon="mic" label="Sửa giọng hát từng câu" onClick={() => setReviewing(true)} />}
        {track.status === "completed" && track.audio_url && (
          <IconButton icon="download" label="Tải về" onClick={download} />
        )}
        {active ? (
          <IconButton
            icon="stop_circle"
            label="Hủy tạo"
            onClick={cancel}
            disabled={busy || track.stage === "cancelling"}
            danger
          />
        ) : (
          <button
            type="button"
            onClick={remove}
            disabled={busy}
            className={cn(
              "h-8 rounded-lg flex items-center gap-1 transition-colors cursor-pointer disabled:opacity-50",
              confirmDelete
                ? "px-2.5 bg-error/20 text-error text-xs font-semibold"
                : "w-8 justify-center text-on-surface-variant hover:bg-error/15 hover:text-error",
            )}
            aria-label="Xóa bài hát"
            title="Xóa bài hát"
          >
            <span className="material-symbols-outlined text-[18px]">delete</span>
            {confirmDelete && "Bấm lần nữa để xóa"}
          </button>
        )}
      </div>
    </div>
  );
}

function IconButton({
  icon,
  label,
  onClick,
  disabled,
  danger,
  active,
}: {
  icon: string;
  label: string;
  onClick: () => void;
  disabled?: boolean;
  danger?: boolean;
  active?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      title={label}
      className={cn(
        "w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed",
        danger ? "hover:bg-error/15 hover:text-error" : "hover:bg-white/10 hover:text-on-surface",
        active && "text-primary",
      )}
    >
      <span className="material-symbols-outlined text-[18px]">{icon}</span>
    </button>
  );
}
