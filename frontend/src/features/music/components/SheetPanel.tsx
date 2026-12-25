import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import { hasChords, isChord, sameLyrics } from "../chords";
import { playSheet } from "../sheetPlayer";
import type { Meter, SheetNote } from "../types";
import { formatDuration } from "../utils";

const METERS: { id: Meter | null; label: string }[] = [
  { id: null, label: "AI chọn" },
  { id: "2/4", label: "2/4" },
  { id: "3/4", label: "3/4" },
  { id: "4/4", label: "4/4" },
  { id: "6/8", label: "6/8" },
];
const MODES: { id: "major" | "minor" | null; label: string }[] = [
  { id: null, label: "AI chọn" },
  { id: "minor", label: "Thứ (buồn)" },
  { id: "major", label: "Trưởng (vui)" },
];
const NAMES: Record<string, string> = { C: "Đô", D: "Rê", E: "Mi", F: "Fa", G: "Sol", A: "La", B: "Si" };

const keyName = (key: string) =>
  `${NAMES[key[0]]}${key.includes("#") ? " thăng" : key.includes("b") ? " giáng" : ""} ${key.endsWith("m") ? "thứ" : "trưởng"} (${key})`;

const button =
  "min-h-9 px-3 rounded-lg text-xs border border-white/10 bg-white/5 text-on-surface hover:border-white/25 flex items-center gap-1.5 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed";

function Choice<T>({ label, items, value, onChange }: { label: string; items: { id: T; label: string }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div role="radiogroup" aria-label={label} className="flex flex-wrap items-center gap-1">
      <span className="w-12 text-xs text-on-surface-variant">{label}</span>
      {items.map((x) => (
        <button
          key={x.label}
          type="button"
          role="radio"
          aria-checked={value === x.id}
          onClick={() => onChange(x.id)}
          className={cn(
            "min-h-8 px-3 rounded-lg border text-xs cursor-pointer transition-colors",
            value === x.id ? "border-primary/60 bg-primary/10 text-primary font-semibold" : "border-white/10 bg-white/5 text-on-surface-variant hover:border-white/25",
          )}
        >
          {x.label}
        </button>
      ))}
    </div>
  );
}

/** Khuông nhạc có hợp âm ở trên và lời ở dưới. */
function Staff({ abc, onReady }: { abc: string; onReady: (el: HTMLDivElement | null) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let alive = true;
    import("abcjs").then(({ default: abcjs }) => {
      if (!alive || !ref.current) return;
      abcjs.renderAbc(ref.current, abc, {
        responsive: "resize",
        staffwidth: 760,
        paddingtop: 0,
        format: { vocalfont: "Arial 13", gchordfont: "Arial 14 bold", partsfont: "Arial 12", tempofont: "Arial 12" },
      });
      onReady(ref.current);
    });
    return () => {
      alive = false;
    };
  }, [abc, onReady]);
  return (
    <div className="max-h-[480px] overflow-y-auto rounded-xl bg-white px-2 py-4 text-black">
      <div ref={ref} />
    </div>
  );
}

/** Lời với hợp âm ở trên từng tiếng, bấm vào tiếng nào cũng sửa được hợp âm. */
function ChordLines({ notes, onChange }: { notes: SheetNote[]; onChange: (index: number, chord: string | null) => void }) {
  const [open, setOpen] = useState<number | null>(null);
  const [draft, setDraft] = useState("");
  const rows: { r: number; items: { n: SheetNote; i: number }[] }[] = [];
  notes.forEach((n, i) => {
    if (!n.w && !n.c) return;
    if (rows.at(-1)?.r !== n.r) rows.push({ r: n.r, items: [] });
    rows.at(-1)!.items.push({ n, i });
  });
  const save = (i: number) => {
    const chord = draft.trim();
    if (chord && !isChord(chord)) {
      toast.error(`"${chord}" không phải hợp âm. Ví dụ đúng: Dm, G7, Bb, F#m.`);
      return;
    }
    setOpen(null);
    if ((notes[i].c ?? "") !== chord) onChange(i, chord || null);
  };
  return (
    <div className="max-h-[480px] overflow-y-auto rounded-xl border border-white/10 bg-surface-dim px-4 py-3 flex flex-col gap-3">
      <p className="text-xs text-on-surface-variant">Bấm vào một tiếng để đặt hoặc sửa hợp âm. Xóa trống là bỏ hợp âm đó.</p>
      {rows.map((row, k) => (
        <div key={k} className="flex flex-wrap items-end gap-x-1 gap-y-2">
          {row.items.map(({ n, i }) =>
            open === i ? (
              <input
                key={i}
                autoFocus
                value={draft}
                maxLength={12}
                aria-label={`Hợp âm ở tiếng ${n.w || "nhạc dạo"}`}
                onChange={(e) => setDraft(e.target.value)}
                onBlur={() => save(i)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") save(i);
                  if (e.key === "Escape") setOpen(null);
                }}
                className="w-16 h-10 rounded-lg border border-primary bg-black/40 px-2 text-sm font-bold text-primary focus:outline-none"
              />
            ) : (
              <button
                key={i}
                type="button"
                onClick={() => {
                  setDraft(n.c ?? "");
                  setOpen(i);
                }}
                className="min-w-6 rounded-lg px-1 py-0.5 text-left hover:bg-white/10 cursor-pointer"
              >
                <span className="block h-5 text-xs font-bold text-primary">{n.c}</span>
                <span className="block text-sm text-on-surface">{n.w || "♪"}</span>
              </button>
            ),
          )}
        </div>
      ))}
    </div>
  );
}

function printSheet(svg: string, title: string) {
  const frame = document.createElement("iframe");
  frame.style.cssText = "position:fixed;width:0;height:0;border:0";
  document.body.appendChild(frame);
  const doc = frame.contentDocument!;
  doc.title = title;
  const h = doc.createElement("h1");
  h.textContent = title;
  h.style.cssText = "font:700 24px Arial;text-align:center;margin:0 0 16px";
  const box = doc.createElement("div");
  box.innerHTML = svg;
  // Khuông nhạc co giãn theo khung nên để chiều cao tự tính khi in
  box.querySelectorAll("svg").forEach((s) => s.setAttribute("style", "width:100%;height:auto;position:static"));
  doc.body.append(h, box);
  const old = document.title;
  document.title = title; // tên file PDF gợi ý
  frame.contentWindow!.onafterprint = () => {
    document.title = old;
    frame.remove();
  };
  setTimeout(() => frame.contentWindow!.print(), 100);
}

/** Hợp âm và giai điệu của bài: AI soạn theo lời, hoặc đọc từ ảnh tờ nhạc. */
export function SheetPanel({ onPickImage }: { onPickImage: () => void }) {
  const { lyrics, title, sheet, sheetBusy, meter, mode, setDraft, composeSheet, renderSheet } = useMusicStore();
  const [view, setView] = useState<"staff" | "chords">("staff");
  const [playing, setPlaying] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const stop = useRef<(() => void) | null>(null);
  const staff = useRef<HTMLDivElement | null>(null);
  const keep = useRef((el: HTMLDivElement | null) => {
    staff.current = el;
  });

  useEffect(() => () => stop.current?.(), [sheet]);
  useEffect(() => {
    if (!sheetBusy) return;
    setSeconds(0);
    setView("staff"); // bản mới thì mở khuông nhạc trước
    const t = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [sheetBusy]);

  const compose = async () => {
    try {
      const made = await composeSheet();
      toast.success(`Đã soạn xong: giọng ${keyName(made.sheet.key)}, nhịp ${made.sheet.meter}. Bấm Nghe thử để nghe giai điệu.`);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const change = async (next: Parameters<typeof renderSheet>[0], transpose = 0, words?: string) => {
    try {
      await renderSheet(next, transpose, words);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  if (sheetBusy) {
    return (
      <div role="status" className="rounded-xl border border-primary/30 bg-primary/10 px-4 py-4 flex items-center gap-3 text-sm text-on-surface">
        <span className="material-symbols-outlined animate-spin text-primary text-[20px]">progress_activity</span>
        <span className="flex-1">{sheetBusy === "read" ? "AI đang đọc ảnh tờ nhạc: lời, hợp âm và nốt" : "AI đang soạn hợp âm và giai điệu cho lời"}</span>
        <span className="text-xs tabular-nums text-on-surface-variant">{seconds} giây</span>
      </div>
    );
  }

  if (!sheet) {
    return (
      <div className="rounded-xl border border-white/10 bg-white/[0.02] px-4 py-4 flex flex-col gap-3">
        <div>
          <p className="text-sm font-semibold text-on-surface">Hợp âm và giai điệu</p>
          <p className="mt-1 text-xs leading-relaxed text-on-surface-variant">
            {hasChords(lyrics)
              ? "Lời có sẵn hợp âm. AI sẽ giữ đúng hợp âm của bạn và soạn giai điệu theo."
              : "Chưa có bản nhạc: để vậy thì máy hát tự đặt giai điệu. Có bản nhạc thì bạn xem, nghe thử và sửa được trước khi hát."}
          </p>
        </div>
        <Choice label="Nhịp" items={METERS} value={meter} onChange={(v) => setDraft({ meter: v })} />
        <Choice label="Giọng" items={MODES} value={mode} onChange={(v) => setDraft({ mode: v })} />
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={compose} disabled={!lyrics.trim()} className={cn(button, "border-primary/40 bg-primary/10 text-primary font-semibold")}>
            <span className="material-symbols-outlined text-[16px]">piano</span>
            {hasChords(lyrics) ? "Soạn giai điệu theo hợp âm" : "AI soạn hợp âm, giai điệu"}
          </button>
          <button type="button" onClick={onPickImage} className={button}>
            <span className="material-symbols-outlined text-[16px]">add_photo_alternate</span>
            Chọn ảnh tờ nhạc
          </button>
        </div>
      </div>
    );
  }

  const s = sheet.sheet;
  const stale = !sameLyrics(lyrics, s.lyrics);
  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.02] px-4 py-4 flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-on-surface">Hợp âm và giai điệu</p>
          <p className="mt-1 text-xs text-on-surface-variant">
            {keyName(s.key)} · nhịp {s.meter} · {s.bpm} nhịp/phút · dài {formatDuration(sheet.seconds)}
          </p>
        </div>
        <div className="flex gap-1" role="tablist" aria-label="Cách xem bản nhạc">
          {(["staff", "chords"] as const).map((v) => (
            <button
              key={v}
              type="button"
              role="tab"
              aria-selected={view === v}
              onClick={() => setView(v)}
              className={cn(button, view === v && "border-primary/60 bg-primary/10 text-primary font-semibold")}
            >
              {v === "staff" ? "Khuông nhạc" : "Sửa hợp âm"}
            </button>
          ))}
        </div>
      </div>

      {stale && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 flex flex-wrap items-center gap-2 text-xs text-amber-200">
          <span className="flex-1 min-w-48">Lời đã đổi nên bản nhạc này không còn khớp.</span>
          <button type="button" onClick={() => change(s, 0, lyrics)} title="Dùng khi chỉ đổi chữ, mỗi câu vẫn đúng số tiếng" className={button}>
            Giữ nốt, thay chữ
          </button>
          <button type="button" onClick={compose} className={button}>
            Soạn lại theo lời mới
          </button>
        </div>
      )}
      {!stale && !!sheet.tips?.length && (
        <details className="rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-on-surface-variant">
          <summary className="cursor-pointer text-on-surface">Gợi ý đổi {sheet.tips.length} chữ để hát rõ lời hơn</summary>
          <ul className="mt-2 flex list-disc flex-col gap-1 pl-4 leading-relaxed">
            {sheet.tips.map((tip) => (
              <li key={tip}>{tip}</li>
            ))}
          </ul>
          <p className="mt-2">Sửa chữ trong ô lời rồi bấm “Giữ nốt, thay chữ”, giai điệu sẽ không đổi.</p>
        </details>
      )}

      {view === "staff" ? (
        <Staff abc={sheet.abc} onReady={keep.current} />
      ) : (
        <ChordLines notes={s.notes} onChange={(i, chord) => change({ ...s, notes: s.notes.map((n, k) => (k === i ? { ...n, c: chord } : n)) })} />
      )}

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => {
            if (playing) return stop.current?.();
            setPlaying(true);
            stop.current = playSheet(s, () => {
              setPlaying(false);
              stop.current = null;
            });
          }}
          className={cn(button, "border-primary/40 bg-primary/10 text-primary font-semibold")}
        >
          <span className="material-symbols-outlined text-[16px]">{playing ? "stop" : "play_arrow"}</span>
          {playing ? "Dừng" : "Nghe thử"}
        </button>
        <div className="flex items-center gap-1" title="Đổi giọng cao hơn hoặc thấp hơn nửa cung">
          <button type="button" aria-label="Hạ giọng nửa cung" onClick={() => change(s, -1)} className={button}>
            −
          </button>
          <span className="px-1 text-xs text-on-surface-variant">Giọng {s.key}</span>
          <button type="button" aria-label="Nâng giọng nửa cung" onClick={() => change(s, 1)} className={button}>
            +
          </button>
        </div>
        <div className="flex items-center gap-1" title="Tốc độ bài hát">
          <button type="button" aria-label="Chậm lại" disabled={s.bpm <= 44} onClick={() => change({ ...s, bpm: s.bpm - 4 })} className={button}>
            −
          </button>
          <span className="px-1 text-xs text-on-surface-variant">Tốc độ {s.bpm}</span>
          <button type="button" aria-label="Nhanh hơn" disabled={s.bpm >= 196} onClick={() => change({ ...s, bpm: s.bpm + 4 })} className={button}>
            +
          </button>
        </div>
        {view === "staff" && (
          <button type="button" onClick={() => staff.current && printSheet(staff.current.innerHTML, title.trim() || "Bài hát mới")} className={button}>
            <span className="material-symbols-outlined text-[16px]">print</span>
            In, lưu PDF
          </button>
        )}
        <button type="button" onClick={compose} className={button}>
          <span className="material-symbols-outlined text-[16px]">refresh</span>
          Soạn bản khác
        </button>
        <button
          type="button"
          onClick={() => {
            setDraft({ sheet: null });
            toast("Đã bỏ bản nhạc. Máy hát sẽ tự đặt giai điệu.", { action: { label: "Lấy lại", onClick: () => setDraft({ sheet }) } });
          }}
          className={button}
        >
          <span className="material-symbols-outlined text-[16px]">close</span>
          Bỏ bản nhạc
        </button>
      </div>
    </div>
  );
}
