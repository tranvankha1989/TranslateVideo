import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { playLine } from "../api";
import { BEATS, describeBeat, formNameOf } from "../options";
import type { FilmBase, FilmBeat, FrameImage, PanelImage } from "../types";
import { BeatForm } from "./BeatForm";
import { Btn, Icon, inputClass } from "./ui";

interface ComicPanelProps {
  beat: FilmBeat;
  project: FilmBase;
  image?: PanelImage;
  /** Tập vẽ bằng AI: các khung của bước này. Rỗng nghĩa là phim giữ nguyên hình trước đó. */
  frames?: FrameImage[];
  /** Vẽ khung này thành hình khác; đang bận vẽ thì để trống. */
  onRedraw?: (id: string) => void;
  /** Hình đã khớp với kịch bản hiện tại chưa (chưa thì đang vẽ lại). */
  fresh: boolean;
  /** Cảnh đã vẽ được mấy phần (0..1); chưa tới lượt thì để trống. */
  drawn?: number;
  locked: boolean;
  first: boolean;
  last: boolean;
  /** Phụ đề tiếng Anh của tập; không bật thì để trống. */
  english?: Record<string, string>;
  onEnglish: (text: string, line: string) => void;
  onChange: (patch: Partial<FilmBeat>) => void;
  /** Khung đang được kéo trong cảnh này, không có thì để trống. */
  dragging: string;
  onDrag: (id: string) => void;
  onDrop: () => void;
  onMove: (by: -1 | 1) => void;
  onRemove: () => void;
  /** Nhờ AI sửa theo lời tả: chỉ khung này hoặc cả phân cảnh. */
  onAsk: (wish: string, whole: boolean) => Promise<boolean>;
}

export function ComicPanel({ beat, project, image: drawnImage, frames, onRedraw, fresh: allDrawn, drawn, locked, first, last, english, onEnglish, dragging, onDrag, onDrop, onChange, onMove, onRemove, onAsk }: ComicPanelProps) {
  const [open, setOpen] = useState(false);
  const [reading, setReading] = useState(false);
  const [asking, setAsking] = useState(false);
  const [over, setOver] = useState(false);
  const [page, setPage] = useState(0);
  const card = useRef<HTMLElement>(null);
  const target = !!dragging && dragging !== beat.id;
  const name = (id: string | null) => project.characters.find((c) => c.id === id)?.name ?? "…";
  const told = describeBeat(beat, name, formNameOf(project.characters.find((c) => c.id === beat.who), beat.form));
  const shot = frames?.[Math.min(page, frames.length - 1)];
  const image = frames ? (shot?.url ? { url: shot.url, heads: {} } : undefined) : drawnImage;
  const fresh = frames ? !shot || !!shot.url : allDrawn;
  const spoken = beat.type === "say" || beat.type === "narrate";
  const voice = beat.type === "narrate" || (project.voice_mode === "narration" && beat.who) ? project.narrator : project.characters.find((c) => c.id === beat.who)?.voice;
  const head = beat.who ? image?.heads[beat.who] : undefined;

  const line = beat.text.trim().replace(/\s+/g, " ");
  const sub = english?.[line] ?? "";

  const listen = async (take: number) => {
    if (!voice || !beat.text.trim()) {
      toast.error(voice ? "Câu này chưa có lời." : "Hãy chọn người nói trước.");
      return;
    }
    setReading(true);
    try {
      await playLine(project.id, beat.text, voice, beat.emotion, take);
      if (take !== beat.take) onChange({ take });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setReading(false);
    }
  };

  return (
    <article
      ref={card}
      data-beat={beat.id}
      onDragOver={(e) => { if (target) { e.preventDefault(); setOver(true); } }}
      onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(false); }}
      onDrop={(e) => { if (target) { e.preventDefault(); setOver(false); onDrop(); } }}
      className={cn(
        "flex flex-col rounded-xl border-2 bg-[#0b101c] transition-opacity",
        target && over ? "border-primary ring-4 ring-primary/40" : open ? "border-primary/60" : "border-black",
        dragging === beat.id && "opacity-40",
      )}
    >
      <div className={cn("relative overflow-hidden rounded-t-[10px] bg-surface-dim", project.aspect === "portrait" ? "aspect-[9/16]" : "aspect-video")}>
        {image ? (
          <img src={image.url} alt={told} className={cn("size-full object-cover transition-opacity", !fresh && "opacity-80")} />
        ) : (
          <div className="size-full flex flex-col items-center justify-center gap-2">
            <Icon name={BEATS[beat.type].icon} className="text-5xl text-white/15" />
            {frames && !frames.length && <span className="text-xs text-white/50">Giữ hình trước</span>}
          </div>
        )}
        {!fresh && (
          <span className="absolute right-2 bottom-2 inline-flex items-center gap-1 rounded-full bg-black/70 px-3 py-1 text-xs text-white">
            {(!frames || drawn !== undefined) && <Icon name="progress_activity" className="animate-spin text-base" />} {drawn === undefined ? (frames ? "Chưa vẽ" : "Chờ vẽ") : `Đang vẽ ${Math.round(drawn * 100)}%`}
          </span>
        )}
        {shot?.prop && (
          <span className="absolute inset-x-2 top-2 mx-auto w-fit rounded-full bg-black/70 px-3 py-1 text-xs text-white">Nền để diễn trận đánh, dùng lại cho các trận sau</span>
        )}
        {frames && frames.length > 1 && (
          <div className="absolute inset-x-2 bottom-2 flex items-center justify-start gap-1">
            <PageBtn icon="chevron_left" label="Khung trước" disabled={page === 0} onClick={() => setPage(page - 1)} />
            <span className="rounded-full bg-black/70 px-3 py-1 text-xs text-white tabular-nums">{Math.min(page, frames.length - 1) + 1}/{frames.length}</span>
            <PageBtn icon="chevron_right" label="Khung sau" disabled={page >= frames.length - 1} onClick={() => setPage(page + 1)} />
          </div>
        )}
        {spoken && (
          <Bubble
            tall={project.aspect === "portrait"}
            text={beat.text}
            narrate={beat.type === "narrate"}
            loud={beat.emotion === "angry" || beat.emotion === "scared"}
            tail={head}
            locked={locked}
            onChange={(text) => onChange({ text })}
          />
        )}
      </div>

      <div className="flex flex-col gap-2 p-3">
        <div className="flex items-start gap-2">
          <Icon name={BEATS[beat.type].icon} className="text-primary mt-1 text-lg" />
          <p className="text-sm text-on-surface flex-1 min-w-0 leading-relaxed">{told}</p>
          {!locked && !(first && last) && (
            <span
              draggable
              title="Giữ và kéo khung này thả vào chỗ khác"
              onDragStart={(e) => {
                e.dataTransfer.effectAllowed = "move";
                e.dataTransfer.setData("text/plain", beat.id);
                if (card.current) e.dataTransfer.setDragImage(card.current, 40, 40);
                onDrag(beat.id);
              }}
              onDragEnd={() => onDrag("")}
              className="size-10 -mt-2 -mr-2 shrink-0 flex items-center justify-center rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-white/5 cursor-grab active:cursor-grabbing"
            >
              <Icon name="drag_indicator" />
            </span>
          )}
        </div>
        {spoken && english && !!line && (
          <textarea
            key={line + sub}
            defaultValue={sub}
            rows={2}
            maxLength={300}
            readOnly={locked}
            aria-label="Phụ đề tiếng Anh"
            placeholder="Phụ đề tiếng Anh, để trống thì app tự dịch"
            onBlur={(e) => e.target.value.trim() !== sub && onEnglish(line, e.target.value.trim())}
            className={cn(inputClass, "resize-y")}
          />
        )}
        <div className="flex flex-wrap items-center gap-1 -mx-1">
          {spoken && (
            <>
              <Btn tone="ghost" icon="volume_up" busy={reading} onClick={() => listen(beat.take)}>Nghe</Btn>
              <Btn tone="ghost" icon="refresh" disabled={locked || reading} title="Đọc lại câu này theo cách khác" onClick={() => listen(beat.take + 1)}>Đọc lại</Btn>
            </>
          )}
          {shot?.url && !shot.own && <Btn tone="ghost" icon="brush" disabled={locked || !onRedraw} title="Vẽ khung đang xem thành một hình khác" onClick={() => onRedraw?.(shot.id)}>Vẽ lại hình này</Btn>}
          <Btn tone="ghost" icon="tune" disabled={locked} aria-expanded={open} onClick={() => setOpen((v) => !v)}>{open ? "Xong" : "Sửa"}</Btn>
          <Btn tone="ghost" icon="auto_awesome" disabled={locked} aria-expanded={asking} title="Viết yêu cầu để AI sửa khung này hoặc cả phân cảnh" onClick={() => setAsking((v) => !v)}>AI sửa</Btn>
          {open && (
            <span className="ml-auto flex">
              <Btn tone="ghost" icon="arrow_back" aria-label="Chuyển lên trước" title="Chuyển lên trước" disabled={locked || first} onClick={() => onMove(-1)} />
              <Btn tone="ghost" icon="arrow_forward" aria-label="Chuyển ra sau" title="Chuyển ra sau" disabled={locked || last} onClick={() => onMove(1)} />
              <Btn tone="danger" icon="delete" aria-label="Xoá khung này" title="Xoá khung này" disabled={locked} onClick={onRemove} />
            </span>
          )}
        </div>
        {asking && !locked && <AskBox onAsk={onAsk} onClose={() => setAsking(false)} />}
        {open && !locked && <BeatForm beat={beat} project={project} onChange={onChange} />}
      </div>
    </article>
  );
}

function PageBtn({ icon, label, ...rest }: { icon: string; label: string; disabled: boolean; onClick: () => void }) {
  return (
    <button type="button" aria-label={label} title={label} className="size-10 rounded-full bg-black/70 text-white flex items-center justify-center cursor-pointer disabled:opacity-30 disabled:cursor-default hover:bg-black" {...rest}>
      <Icon name={icon} />
    </button>
  );
}

interface AskBoxProps {
  onAsk: ComicPanelProps["onAsk"];
  onClose: () => void;
}

const SCOPES = [
  { whole: false, label: "Chỉ khung này", hint: "Các khung khác giữ nguyên.", example: "Ví dụ: nói lạnh lùng hơn, hoặc đổi thành bay xuống từ trên trời" },
  { whole: true, label: "Cả phân cảnh", hint: "AI viết lại mọi khung của cảnh này, đổi được cả nơi chốn và thời tiết.", example: "Ví dụ: cho trời mưa, đánh nhau dài hơn và sư phụ tới cứu ở cuối cảnh" },
];

/** Ô viết yêu cầu cho AI ngay dưới khung tranh. */
function AskBox({ onAsk, onClose }: AskBoxProps) {
  const [wish, setWish] = useState("");
  const [whole, setWhole] = useState(false);
  const [sending, setSending] = useState(false);
  const scope = SCOPES[whole ? 1 : 0];

  const send = async () => {
    if (!wish.trim() || sending) return;
    setSending(true);
    if (await onAsk(wish.trim(), whole)) onClose();
    else setSending(false);
  };

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-emerald-400/20 bg-emerald-500/5 p-3">
      <div role="radiogroup" aria-label="Phạm vi sửa" className="grid grid-cols-2 gap-1 rounded-lg bg-white/5 p-1">
        {SCOPES.map((s) => (
          <button
            key={s.label}
            type="button"
            role="radio"
            aria-checked={s.whole === whole}
            onClick={() => setWhole(s.whole)}
            className={cn("min-h-10 rounded-md px-2 text-sm transition-colors", s.whole === whole ? "bg-primary/20 text-primary font-medium" : "text-on-surface-variant hover:text-on-surface")}
          >
            {s.label}
          </button>
        ))}
      </div>
      <textarea
        autoFocus
        rows={3}
        value={wish}
        maxLength={3000}
        aria-label="Yêu cầu cho AI"
        placeholder={scope.example}
        className={cn(inputClass, "resize-y")}
        onChange={(e) => setWish(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && (e.ctrlKey || e.metaKey) && void send()}
      />
      <p className="text-xs text-on-surface-variant">{scope.hint}</p>
      <div className="flex flex-wrap gap-2">
        <Btn tone="primary" icon="auto_awesome" busy={sending} disabled={!wish.trim()} onClick={() => void send()}>{whole ? "Sửa cả cảnh" : "Sửa khung này"}</Btn>
        <Btn onClick={onClose}>Thôi</Btn>
      </div>
    </div>
  );
}

interface BubbleProps {
  /** Khung dọc hẹp nên bong bóng rộng hơn. */
  tall: boolean;
  text: string;
  narrate: boolean;
  loud: boolean;
  tail?: [number, number];
  locked: boolean;
  onChange: (text: string) => void;
}

/** Bong bóng thoại đặt phía trên đầu người nói; bấm vào là gõ sửa lời ngay. */
function Bubble({ tall, text, narrate, loud, tail, locked, onChange }: BubbleProps) {
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "0";
    el.style.height = `${el.scrollHeight}px`;
  }, [text]);

  const x = tail && tail[0] > 0.02 && tail[0] < 0.98 ? tail[0] : 0.5;
  const half = tall ? 0.42 : 0.3;
  const left = Math.min(1 - half, Math.max(half, x));
  return (
    <div className={cn("absolute top-2", tall ? "w-[80%]" : "w-[56%]", narrate && "left-2")} style={narrate ? undefined : { left: `${left * 100}%`, transform: "translateX(-50%)" }}>
      <textarea
        ref={box}
        value={text}
        readOnly={locked}
        maxLength={400}
        rows={1}
        aria-label={narrate ? "Lời người kể chuyện" : "Lời thoại"}
        placeholder="Bấm để gõ lời…"
        onChange={(e) => onChange(e.target.value.replace(/\n/g, " "))}
        onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), e.currentTarget.blur())}
        className={cn(
          "block w-full resize-none overflow-hidden border-2 border-black px-3 py-2 text-center text-sm leading-snug text-black placeholder:text-black/50 focus:outline-none focus:ring-2 focus:ring-primary",
          narrate ? "bg-[#ffe9a8] rounded-md text-left italic" : "bg-white rounded-2xl",
          loud && "font-bold",
        )}
      />
      {!narrate && tail && (
        <svg viewBox="0 0 24 16" className="absolute top-full -mt-0.5 h-4 w-6 -translate-x-1/2" style={{ left: `${Math.min(88, Math.max(12, 50 + ((x - left) / (tall ? 0.8 : 0.56)) * 100))}%` }} aria-hidden>
          <path d="M3 0 L13 15 L20 0" fill="white" stroke="black" strokeWidth="2" strokeLinejoin="round" />
        </svg>
      )}
    </div>
  );
}
