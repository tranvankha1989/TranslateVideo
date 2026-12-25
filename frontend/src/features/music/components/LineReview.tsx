import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Btn, Confirm, Icon, inputClass, Modal, Progress } from "@/features/film/components/ui";
import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import { audioSrc, musicApi } from "../api";
import type { LineVersion, MusicTrack, SongLine, SongLines } from "../types";
import { formatDuration, STAGE_LABELS } from "../utils";

const POLL_MS = 3000;
const COUNTS = [1, 2, 3];
/** Mỗi lần bấm chỉnh mép câu thì dời chừng này giây. */
const NUDGE = 0.2;

const count = (text: string) => (text.match(/[\u4e00-\u9fff]|[^\s\p{P}\u4e00-\u9fff]+/gu) ?? []).length;

/** Nghe giọng hát từng câu, sửa chữ rồi hát lại riêng câu đó; ưng hết mới ghép với nhạc nền. */
export function LineReview({ track, onClose }: { track: MusicTrack; onClose: () => void }) {
  const upsertTrack = useMusicStore((s) => s.upsertTrack);
  const refreshTracks = useMusicStore((s) => s.refreshTracks);
  const [song, setSong] = useState<SongLines | null>(null);
  const [failed, setFailed] = useState("");
  const [withMusic, setWithMusic] = useState(false);
  const [open, setOpen] = useState<number | null>(null);
  const [asking, setAsking] = useState(false);
  const [publishing, setPublishing] = useState(false);
  // Đang phát gì: câu + bản; inOrder = nghe lần lượt cả bài
  const [playing, setPlaying] = useState<{ n: number; id: string; inOrder: boolean } | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);

  const load = useCallback(async () => {
    try {
      setSong(await musicApi.lines(track.id));
    } catch (e) {
      setFailed((e as Error).message);
    }
  }, [track.id]);

  useEffect(() => {
    void load();
  }, [load]);

  const working = !!song?.lines.some((l) => l.job && !l.job.done);
  useEffect(() => {
    if (!working) return;
    const id = setInterval(() => void load(), POLL_MS);
    return () => clearInterval(id);
  }, [working, load]);

  useEffect(() => {
    const player = new Audio();
    audio.current = player;
    return () => player.pause();
  }, []);

  const stop = () => {
    audio.current?.pause();
    setPlaying(null);
  };

  const play = (n: number, version: LineVersion, inOrder = false, music = withMusic) => {
    const player = audio.current;
    if (!player || !song) return;
    player.src = audioSrc(music ? version.song_url : version.voice_url);
    player.onended = () => {
      const next = inOrder ? song.lines[n + 1] : undefined;
      if (next) play(next.n, next.versions.find((v) => v.id === next.chosen)!, true, music);
      else setPlaying(null);
    };
    setPlaying({ n, id: version.id, inOrder });
    player.play().catch((e: Error) => {
      if (e.name === "AbortError") return; // vừa bấm sang câu khác
      setPlaying(null);
      toast.error("Chưa phát được câu này.");
    });
  };

  /** Gọi máy chủ rồi thay cả danh sách bằng bản mới trả về. */
  const run = async (call: Promise<SongLines>) => {
    try {
      setSong(await call);
      return true;
    } catch (e) {
      toast.error((e as Error).message);
      return false;
    }
  };

  const publish = async () => {
    stop();
    setPublishing(true);
    try {
      upsertTrack(await musicApi.publishTrack(track.id));
      toast.success(`Đã ghép nhạc xong bài "${track.title}".`);
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
      setPublishing(false);
    }
  };

  const lines = song?.lines ?? [];
  const approved = lines.filter((l) => l.ok).length;
  const left = lines.length - approved;

  return (
    <Modal
      wide
      title={`Duyệt từng câu: ${track.title}`}
      onClose={onClose}
      footer={
        <>
          <p className="mr-auto self-center text-sm text-on-surface-variant">
            Đã duyệt {approved}/{lines.length} câu
          </p>
          <Btn icon="done_all" disabled={!left || publishing} onClick={() => void run(musicApi.approveLines(track.id))}>
            Duyệt hết
          </Btn>
          <Btn
            tone="primary"
            icon="library_music"
            busy={publishing}
            disabled={!lines.length || working}
            title={working ? "Còn câu đang hát lại" : undefined}
            onClick={() => (left ? setAsking(true) : void publish())}
          >
            {publishing ? "Đang ghép nhạc..." : track.lines === "done" ? "Ghép lại và xuất bản" : "Ghép nhạc và xuất bản"}
          </Btn>
        </>
      }
    >
      {failed ? (
        <p className="text-sm text-error">{failed}</p>
      ) : !song ? (
        <div className="flex flex-col gap-2">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-16 rounded-xl bg-white/5 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <p className="flex-1 min-w-60 text-sm leading-relaxed text-on-surface-variant">
              {song.can_sing
                ? "Nghe từng câu. Câu nào chưa ưng thì bấm Sửa, đổi chữ hoặc giữ nguyên, rồi hát lại riêng câu đó."
                : "Bài này do máy hát bản cũ tạo ra nên chỉ nghe được từng câu, chưa hát lại được. Cập nhật máy hát ở nút Máy chủ rồi tạo bài mới."}
            </p>
            <div role="radiogroup" aria-label="Cách nghe" className="grid grid-cols-2 gap-1 rounded-lg bg-white/5 p-1">
              {[false, true].map((m) => (
                <button
                  key={String(m)}
                  type="button"
                  role="radio"
                  aria-checked={withMusic === m}
                  onClick={() => {
                    stop();
                    setWithMusic(m);
                  }}
                  className={cn(
                    "min-h-10 rounded-md px-3 text-sm cursor-pointer transition-colors",
                    withMusic === m ? "bg-primary text-black font-semibold" : "text-on-surface-variant hover:text-on-surface",
                  )}
                >
                  {m ? "Cùng nhạc nền" : "Chỉ giọng hát"}
                </button>
              ))}
            </div>
            {playing?.inOrder ? (
              <Btn icon="stop" onClick={stop}>Dừng</Btn>
            ) : (
              <Btn icon="playlist_play" onClick={() => lines[0] && play(0, lines[0].versions.find((v) => v.id === lines[0].chosen)!, true)}>
                Nghe lần lượt
              </Btn>
            )}
          </div>

          <ol className="flex flex-col gap-2">
            {lines.map((line, i) => (
              <Line
                key={line.n}
                line={line}
                heading={line.section !== lines[i - 1]?.section ? line.section : ""}
                canSing={song.can_sing}
                locked={publishing}
                open={open === line.n}
                playing={playing?.n === line.n ? playing.id : null}
                onOpen={() => setOpen(open === line.n ? null : line.n)}
                onPlay={(v) => (playing?.n === line.n && playing.id === v.id ? stop() : play(line.n, v))}
                onPatch={(patch) => run(musicApi.updateLine(track.id, line.n, patch))}
                onSing={async (text, takes) => {
                  const sent = await run(musicApi.singLine(track.id, line.n, text, takes));
                  if (sent) void refreshTracks().catch(() => {}); // để góc Đang chạy hiện việc này
                  return sent;
                }}
                onCancel={() => run(musicApi.cancelLine(track.id, line.n))}
              />
            ))}
          </ol>
        </div>
      )}
      {asking && (
        <Confirm
          title="Còn câu chưa duyệt"
          text={`Còn ${left} câu bạn chưa duyệt. Ghép bây giờ thì các câu đó dùng bản đang chọn. Ghép xong vẫn mở lại sửa tiếp được.`}
          action="Vẫn ghép nhạc"
          onYes={() => void publish()}
          onClose={() => setAsking(false)}
        />
      )}
    </Modal>
  );
}

interface LineProps {
  line: SongLine;
  heading: string;
  canSing: boolean;
  locked: boolean;
  open: boolean;
  /** Bản đang phát của câu này. */
  playing: string | null;
  onOpen: () => void;
  onPlay: (version: LineVersion) => void;
  onPatch: (patch: { chosen?: string; ok?: boolean; start?: number; end?: number }) => Promise<boolean>;
  onSing: (text: string, takes: number) => Promise<boolean>;
  onCancel: () => void;
}

function Line({ line, heading, canSing, locked, open, playing, onOpen, onPlay, onPatch, onSing, onCancel }: LineProps) {
  const [text, setText] = useState(line.text);
  const [takes, setTakes] = useState(2);
  const [sending, setSending] = useState(false);
  const chosen = line.versions.find((v) => v.id === line.chosen)!;
  const singing = !!line.job && !line.job.done;
  const extra = count(text) - count(line.versions[0].text);

  const sing = async () => {
    setSending(true);
    await onSing(text.trim(), takes);
    setSending(false);
  };

  return (
    <li className="flex flex-col gap-2">
      {heading && <h3 className="pt-2 text-xs font-semibold text-on-surface-variant">{heading}</h3>}
      <div className={cn("rounded-xl border bg-white/[0.03] p-3 flex flex-col gap-3", line.ok ? "border-emerald-400/30" : "border-white/10")}>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <Btn
            icon={playing === chosen.id ? "stop" : "play_arrow"}
            aria-label={playing === chosen.id ? "Dừng" : `Nghe câu ${line.n + 1}`}
            className={cn(playing === chosen.id && "bg-primary text-black")}
            onClick={() => onPlay(chosen)}
          />
          <div className="flex-1 min-w-48">
            <p className="text-sm text-on-surface leading-relaxed">{line.text}</p>
            <p className="text-xs text-on-surface-variant tabular-nums">
              {formatDuration(line.start)} đến {formatDuration(line.end)}
              {!line.sure && <span className="text-amber-400"> · App chưa chắc chỗ cắt, nghe lại câu này nhé</span>}
            </p>
          </div>
          <Btn tone="ghost" icon="edit" aria-expanded={open} disabled={locked} onClick={onOpen}>{open ? "Xong" : "Sửa"}</Btn>
          <Btn tone={line.ok ? "good" : "soft"} icon={line.ok ? "check_circle" : "check"} aria-pressed={line.ok} disabled={locked} onClick={() => void onPatch({ ok: !line.ok })}>
            {line.ok ? "Đã duyệt" : "Duyệt"}
          </Btn>
        </div>

        {line.versions.length > 1 && (
          <div role="radiogroup" aria-label="Chọn bản hát" className="flex flex-wrap gap-2">
            {line.versions.map((v, i) => (
              <span key={v.id} className={cn("inline-flex items-center rounded-lg border", v.id === line.chosen ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5")}>
                <Btn tone="ghost" icon={playing === v.id ? "stop" : "play_arrow"} aria-label={i ? `Nghe bản hát lại ${i}` : "Nghe bản đầu"} onClick={() => onPlay(v)} />
                <button
                  type="button"
                  role="radio"
                  aria-checked={v.id === line.chosen}
                  disabled={locked}
                  title={v.heard ? `Máy nghe ra: ${v.heard}` : undefined}
                  onClick={() => void onPatch({ chosen: v.id })}
                  className={cn("min-h-10 pr-3 text-sm cursor-pointer", v.id === line.chosen ? "text-primary font-semibold" : "text-on-surface")}
                >
                  {i ? `Hát lại ${i}` : "Bản đầu"}
                  {v.clear !== null && <span className="ml-2 text-xs font-normal text-on-surface-variant">rõ chữ {Math.round(v.clear * 100)}%</span>}
                </button>
              </span>
            ))}
          </div>
        )}

        {singing && line.job && (
          <div className="flex items-center gap-4" role="status">
            <div className="flex-1 min-w-0 flex flex-col gap-2">
              <p className="text-xs text-on-surface-variant">
                Đang hát lại, xong {line.job.finished}/{line.job.total} bản · {STAGE_LABELS[line.job.stage] ?? "Đang chờ"} · {Math.round(line.job.progress)}%
              </p>
              <Progress value={line.job.progress / 100} />
            </div>
            <Btn icon="stop_circle" disabled={line.job.stage === "cancelling"} onClick={onCancel}>Dừng</Btn>
          </div>
        )}
        {line.job?.error && <p className="text-xs text-error">{line.job.error}</p>}

        {open && !locked && (
          <div className="flex flex-col gap-3 border-t border-white/10 pt-3">
            {canSing && (
              <>
                <label className="flex flex-col gap-1 text-xs text-on-surface-variant">
                  Chữ của câu này
                  <input type="text" value={text} maxLength={300} onChange={(e) => setText(e.target.value)} className={inputClass} />
                </label>
                {Math.abs(extra) > 2 && (
                  <p className="text-xs text-amber-400">
                    Câu mới {extra > 0 ? "dài" : "ngắn"} hơn câu đầu {Math.abs(extra)} tiếng mà thời gian hát vẫn như cũ, nên dễ bị {extra > 0 ? "hát vội hoặc thiếu chữ" : "kéo dài chữ"}.
                  </p>
                )}
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs text-on-surface-variant">Số bản</span>
                  {COUNTS.map((c) => (
                    <Btn key={c} tone={takes === c ? "good" : "soft"} aria-pressed={takes === c} onClick={() => setTakes(c)}>{c}</Btn>
                  ))}
                  <Btn tone="primary" icon="mic" busy={sending} disabled={singing || !count(text)} className="ml-auto" onClick={() => void sing()}>
                    Hát lại câu này
                  </Btn>
                </div>
              </>
            )}
            {line.versions.length === 1 && !singing && (
              <div className="flex flex-wrap items-center gap-2 text-xs text-on-surface-variant">
                <Icon name="content_cut" className="text-base" />
                Bị cắt lệch chữ?
                <Btn onClick={() => void onPatch({ start: line.start - NUDGE })}>Đầu sớm hơn</Btn>
                <Btn onClick={() => void onPatch({ start: line.start + NUDGE })}>Đầu muộn hơn</Btn>
                <Btn onClick={() => void onPatch({ end: line.end - NUDGE })}>Cuối sớm hơn</Btn>
                <Btn onClick={() => void onPatch({ end: line.end + NUDGE })}>Cuối muộn hơn</Btn>
              </div>
            )}
          </div>
        )}
      </div>
    </li>
  );
}
