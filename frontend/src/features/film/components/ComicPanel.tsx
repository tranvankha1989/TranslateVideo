import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { playLine } from "../api";
import { BEATS, describeBeat, formNameOf } from "../options";
import type { FilmBase, FilmBeat, PanelImage } from "../types";
import { BeatForm } from "./BeatForm";
import { Btn, Icon } from "./ui";

interface ComicPanelProps {
  beat: FilmBeat;
  project: FilmBase;
  image?: PanelImage;
  /** Hình đã khớp với kịch bản hiện tại chưa (chưa thì đang vẽ lại). */
  fresh: boolean;
  locked: boolean;
  first: boolean;
  last: boolean;
  onChange: (patch: Partial<FilmBeat>) => void;
  onMove: (by: -1 | 1) => void;
  onRemove: () => void;
}

export function ComicPanel({ beat, project, image, fresh, locked, first, last, onChange, onMove, onRemove }: ComicPanelProps) {
  const [open, setOpen] = useState(false);
  const [reading, setReading] = useState(false);
  const name = (id: string | null) => project.characters.find((c) => c.id === id)?.name ?? "…";
  const told = describeBeat(beat, name, formNameOf(project.characters.find((c) => c.id === beat.who), beat.form));
  const spoken = beat.type === "say" || beat.type === "narrate";
  const voice = beat.type === "narrate" ? project.narrator : project.characters.find((c) => c.id === beat.who)?.voice;
  const head = beat.who ? image?.heads[beat.who] : undefined;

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
    <article className={cn("flex flex-col rounded-xl border-2 bg-[#0b101c]", open ? "border-primary/60" : "border-black")}>
      <div className={cn("relative overflow-hidden rounded-t-[10px] bg-surface-dim", project.aspect === "portrait" ? "aspect-[9/16]" : "aspect-video")}>
        {image ? (
          <img src={image.url} alt={told} className={cn("size-full object-cover transition-opacity", !fresh && "opacity-40")} />
        ) : (
          <div className="size-full flex items-center justify-center"><Icon name={BEATS[beat.type].icon} className="text-5xl text-white/15" /></div>
        )}
        {!fresh && (
          <span className="absolute right-2 bottom-2 inline-flex items-center gap-1 rounded-full bg-black/70 px-3 py-1 text-xs text-white">
            <Icon name="progress_activity" className="animate-spin text-base" /> Đang vẽ
          </span>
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
        </div>
        <div className="flex flex-wrap items-center gap-1 -mx-1">
          {spoken && (
            <>
              <Btn tone="ghost" icon="volume_up" busy={reading} onClick={() => listen(beat.take)}>Nghe</Btn>
              <Btn tone="ghost" icon="refresh" disabled={locked || reading} title="Đọc lại câu này theo cách khác" onClick={() => listen(beat.take + 1)}>Đọc lại</Btn>
            </>
          )}
          <Btn tone="ghost" icon="tune" disabled={locked} aria-expanded={open} onClick={() => setOpen((v) => !v)}>{open ? "Xong" : "Sửa"}</Btn>
          {open && (
            <span className="ml-auto flex">
              <Btn tone="ghost" icon="arrow_back" aria-label="Chuyển lên trước" title="Chuyển lên trước" disabled={locked || first} onClick={() => onMove(-1)} />
              <Btn tone="ghost" icon="arrow_forward" aria-label="Chuyển ra sau" title="Chuyển ra sau" disabled={locked || last} onClick={() => onMove(1)} />
              <Btn tone="danger" icon="delete" aria-label="Xoá khung này" title="Xoá khung này" disabled={locked} onClick={onRemove} />
            </span>
          )}
        </div>
        {open && !locked && <BeatForm beat={beat} characters={project.characters} onChange={onChange} />}
      </div>
    </article>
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
