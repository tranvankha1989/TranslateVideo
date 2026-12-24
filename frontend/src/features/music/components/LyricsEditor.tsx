import { useRef } from "react";
import { SECTION_TAGS } from "../types";
import { useMusicStore } from "@/store/useMusicStore";
import { estimateSongSeconds, formatDuration, genSeconds, hostLabel } from "../utils";

interface LyricsEditorProps {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}

export function LyricsEditor({ value, onChange, disabled }: LyricsEditorProps) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const health = useMusicStore((s) => s.health);
  const withSinger = useMusicStore((s) => Boolean(s.singerId));

  const insertTag = (tag: string) => {
    const el = ref.current;
    const text = `[${tag}]\n`;
    if (!el) {
      onChange(`${value}${value && !value.endsWith("\n") ? "\n\n" : ""}${text}`);
      return;
    }
    const start = el.selectionStart;
    const before = value.slice(0, start);
    const after = value.slice(el.selectionEnd);
    // Nhãn đoạn luôn đứng đầu dòng, cách đoạn trước một dòng trống
    const prefix = before === "" || before.endsWith("\n\n") ? "" : before.endsWith("\n") ? "\n" : "\n\n";
    const next = `${before}${prefix}${text}${after}`;
    onChange(next);
    requestAnimationFrame(() => {
      const pos = before.length + prefix.length + text.length;
      el.focus();
      el.setSelectionRange(pos, pos);
    });
  };

  const songSeconds = value.trim() ? estimateSongSeconds(value) : 0;
  const hasTags = /^\s*\[[^\]]+\]\s*$/m.test(value);

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-1.5">
        {SECTION_TAGS.map((tag) => (
          <button
            key={tag}
            type="button"
            disabled={disabled}
            onClick={() => insertTag(tag)}
            className="px-2.5 py-1 rounded-md text-[11px] font-mono bg-white/5 border border-white/10 text-on-surface-variant hover:text-primary hover:border-primary/40 transition-colors cursor-pointer disabled:opacity-50"
          >
            [{tag}]
          </button>
        ))}
      </div>
      <textarea
        ref={ref}
        value={value}
        disabled={disabled}
        maxLength={6000}
        onChange={(e) => onChange(e.target.value)}
        spellCheck={false}
        placeholder={"[Verse]\nCâu hát thứ nhất\nCâu hát thứ hai\n\n[Chorus]\nĐiệp khúc..."}
        className="min-h-[300px] bg-surface-dim border border-white/10 rounded-xl px-4 py-3 text-sm leading-relaxed text-on-surface font-mono-data focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/40 resize-y disabled:opacity-60"
      />
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-on-surface-variant">
        {songSeconds > 0 ? (
          <span>
            Bài dài khoảng <b className="text-on-surface">{formatDuration(songSeconds)}</b>
            {" · "}tạo mất khoảng{" "}
            <b className="text-on-surface">
              {Math.ceil(genSeconds(songSeconds, withSinger) / 60)} phút
            </b>{" "}
            trên {hostLabel(health)}, tính theo card T4
          </span>
        ) : (
          <span>Độ dài bài phụ thuộc vào lời: càng nhiều câu hát, bài càng dài.</span>
        )}
        <span className={value.length > 5500 ? "text-amber-400" : ""}>{value.length}/6000</span>
      </div>
      {value.trim() && !hasTags && (
        <p className="text-[11px] text-amber-400">
          Lời cần có nhãn đoạn như [Verse], [Chorus] (bấm các nút phía trên để chèn).
        </p>
      )}
    </div>
  );
}
