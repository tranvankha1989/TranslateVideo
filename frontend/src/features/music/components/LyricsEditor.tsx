import { useRef } from "react";
import { SECTION_TAGS } from "../types";
import { addTags, hasChords, mergeChordLines, stripChords } from "../chords";
import { estimateSongSeconds, formatDuration } from "../utils";

interface LyricsEditorProps {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  /** Độ dài thật theo bản nhạc, nếu có. */
  seconds?: number;
  /** Dán hoặc thả ảnh tờ nhạc vào ô lời. */
  onImages: (files: File[]) => void;
}

export function LyricsEditor({ value, onChange, disabled, seconds, onImages }: LyricsEditorProps) {
  const ref = useRef<HTMLTextAreaElement>(null);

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

  const images = (data: DataTransfer) => [...data.files].filter((f) => f.type.startsWith("image/"));

  const paste = (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
    const files = images(e.clipboardData);
    if (files.length && !e.clipboardData.getData("text/plain").trim()) {
      e.preventDefault();
      onImages(files);
      return;
    }
    // Lời có hợp âm nằm dòng trên: đưa hợp âm vào đúng tiếng, và thêm nhãn đoạn nếu ô đang trống
    const text = e.clipboardData.getData("text/plain");
    const merged = mergeChordLines(text);
    if (merged === null && !hasChords(text)) return;
    e.preventDefault();
    const el = e.currentTarget;
    const before = value.slice(0, el.selectionStart);
    const after = value.slice(el.selectionEnd);
    const body = merged ?? text.replace(/\r\n/g, "\n");
    onChange(`${before}${before.trim() || after.trim() ? body : addTags(body)}${after}`.slice(0, 6000));
  };

  const songSeconds = seconds ? seconds : value.trim() ? estimateSongSeconds(stripChords(value)) : 0;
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
        onPaste={paste}
        onDragOver={(e) => e.dataTransfer.types.includes("Files") && e.preventDefault()}
        onDrop={(e) => {
          const files = images(e.dataTransfer);
          if (!files.length) return;
          e.preventDefault();
          onImages(files);
        }}
        spellCheck={false}
        placeholder={"[Verse]\nCâu hát thứ nhất\nCâu hát thứ hai\n\n[Chorus]\nĐiệp khúc...\n\nDán được cả lời có hợp âm ([Dm]Đêm nay...) hoặc ảnh tờ nhạc (Ctrl+V)"}
        className="min-h-[240px] h-[36vh] bg-surface-dim border border-white/10 rounded-xl px-4 py-3 text-sm leading-relaxed text-on-surface font-mono-data focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/40 resize-y disabled:opacity-60"
      />
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-on-surface-variant">
        {songSeconds > 0 ? (
          <span>
            Bài dài khoảng <b className="text-on-surface">{formatDuration(songSeconds)}</b>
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
