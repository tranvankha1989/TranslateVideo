import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import { EMPTY_STYLE, type MusicOptionGroup, type MusicStyleSelection, type StyleGroupKey } from "../types";
import { moodsClash } from "../utils";

const MULTI_LIMIT = 3;

/** Nút chọn nhạc cụ bằng tên tiếng Việt, ghép tên tiếng Anh vào ô Nhạc cụ. */
const INSTRUMENTS: { label: string; en: string }[] = [
  { label: "Piano", en: "piano" },
  { label: "Guitar mộc", en: "acoustic guitar" },
  { label: "Guitar cổ điển", en: "nylon-string classical guitar" },
  { label: "Guitar điện", en: "electric guitar" },
  { label: "Violin / dàn dây", en: "strings" },
  { label: "Cello", en: "cello" },
  { label: "Sáo trúc", en: "bamboo flute" },
  { label: "Đàn tranh", en: "dan tranh zither" },
  { label: "Đàn bầu", en: "dan bau monochord" },
  { label: "Accordion", en: "accordion" },
  { label: "Saxophone", en: "saxophone" },
  { label: "Kèn đồng", en: "brass section" },
  { label: "Trống", en: "live drums" },
  { label: "Bass", en: "bass guitar" },
  { label: "Synth", en: "synthesizer" },
  { label: "Hợp xướng", en: "choir" },
];

const splitInstruments = (text: string) =>
  text
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);

interface StylePanelProps {
  /** Chỉ hiện các nhóm này (mặc định: tất cả). */
  only?: StyleGroupKey[];
  /** Hiện thêm ô BPM, nhạc cụ, mô tả thêm. */
  showAdvanced?: boolean;
}

export function StylePanel({ only, showAdvanced = false }: StylePanelProps) {
  const options = useMusicStore((s) => s.options);
  const style = useMusicStore((s) => s.style);
  const setStyle = useMusicStore((s) => s.setStyle);

  if (!options) {
    return (
      <div className="flex flex-col gap-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="h-9 rounded-lg bg-white/5 animate-pulse" />
        ))}
      </div>
    );
  }

  const groups = only
    ? options.groups.filter((g) => only.includes(g.key))
    : options.groups;

  const isSelected = (group: MusicOptionGroup, id: string) => {
    const value = style[group.key];
    return Array.isArray(value) ? value.includes(id) : value === id;
  };

  const toggle = (group: MusicOptionGroup, id: string) => {
    const value = style[group.key];
    if (Array.isArray(value)) {
      if (value.includes(id)) {
        setStyle({ [group.key]: value.filter((v) => v !== id) });
      } else {
        // Cảm xúc: bỏ cảm xúc trái ngược với cái vừa chọn (vui ↔ buồn), giọng hát mới rõ cảm xúc
        const mood = group.options.find((o) => o.id === id)?.mood;
        const kept = value.filter((v) => !moodsClash(mood, group.options.find((o) => o.id === v)?.mood));
        // Giữ tối đa số lựa chọn của nhóm: bỏ lựa chọn cũ nhất
        setStyle({ [group.key]: [...kept, id].slice(-(group.limit || MULTI_LIMIT)) });
      }
    } else {
      setStyle({ [group.key]: value === id ? null : id });
    }
  };

  // Chỉ bỏ những gì đang hiện ở đây: lựa chọn ở bước khác thì giữ nguyên
  const shown: (keyof MusicStyleSelection)[] = [
    ...groups.map((g) => g.key),
    ...(showAdvanced ? (["bpm", "instruments", "extra"] as const) : []),
  ];
  const hasAny = shown.some((k) => {
    const v = style[k];
    return Array.isArray(v) || typeof v === "string" ? v.length > 0 : !!v;
  });
  const clearShown = () => setStyle(Object.fromEntries(shown.map((k) => [k, EMPTY_STYLE[k]])));

  return (
    <div className="flex flex-col gap-4">
      {groups.map((group) => {
        const picked = group.key === "genre" ? group.options.find((o) => o.id === style.genre) : undefined;
        return (
        <div key={group.key} className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide">
              {group.label}
            </span>
            {group.multi && (
              <span className="text-[10px] text-on-surface-variant/60">
                chọn tối đa {group.limit || MULTI_LIMIT}
                {group.key === "emotions" && ", không chọn 2 cảm xúc trái nhau"}
              </span>
            )}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {group.options.map((opt) => {
              const active = isSelected(group, opt.id);
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => toggle(group, opt.id)}
                  title={opt.hint || undefined}
                  aria-pressed={active}
                  className={cn(
                    "px-3 py-1.5 rounded-full text-xs border transition-all cursor-pointer",
                    active
                      ? "bg-primary/20 border-primary/60 text-primary font-semibold"
                      : "bg-white/5 border-white/10 text-on-surface-variant hover:text-on-surface hover:border-white/25",
                  )}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
          {group.key === "genre" && (
            <p className="text-[11px] text-on-surface-variant">
              {picked?.detail ? (
                <>
                  Nhạc cụ đi kèm: <span className="text-on-surface">{picked.detail}</span>. Không cần chọn thêm
                  nhạc cụ.
                </>
              ) : (
                "Chọn một dòng nhạc là đã có sẵn nhạc cụ phù hợp, không cần rành nhạc cụ."
              )}
            </p>
          )}
        </div>
        );
      })}

      {showAdvanced && (
        <div className="grid grid-cols-1 sm:grid-cols-[110px_1fr] gap-3">
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide">
              BPM
            </span>
            <input
              type="number"
              min={40}
              max={220}
              placeholder="Tự động"
              value={style.bpm ?? ""}
              onChange={(e) => {
                const n = parseInt(e.target.value, 10);
                setStyle({ bpm: Number.isFinite(n) ? n : null });
              }}
              onBlur={() => {
                if (style.bpm !== null) {
                  setStyle({ bpm: Math.min(220, Math.max(40, style.bpm)) });
                }
              }}
              className="bg-surface-dim border border-white/10 rounded-lg px-3 py-2 text-sm text-on-surface focus:outline-none focus:border-primary"
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide">
              Nhạc cụ thêm (không bắt buộc)
            </span>
            <input
              type="text"
              maxLength={300}
              placeholder="Bấm các nút bên dưới, hoặc gõ tiếng Anh: piano, cello..."
              value={style.instruments}
              onChange={(e) => setStyle({ instruments: e.target.value })}
              className="bg-surface-dim border border-white/10 rounded-lg px-3 py-2 text-sm text-on-surface focus:outline-none focus:border-primary"
            />
          </label>
          <div className="flex flex-wrap gap-1.5 sm:col-span-2">
            {INSTRUMENTS.map((ins) => {
              const current = splitInstruments(style.instruments);
              const active = current.some((t) => t.toLowerCase() === ins.en);
              return (
                <button
                  key={ins.en}
                  type="button"
                  aria-pressed={active}
                  onClick={() => {
                    const next = active
                      ? current.filter((t) => t.toLowerCase() !== ins.en)
                      : [...current, ins.en];
                    setStyle({ instruments: next.join(", ").slice(0, 300) });
                  }}
                  className={cn(
                    "px-2.5 py-1 rounded-full text-[11px] border transition-all cursor-pointer",
                    active
                      ? "bg-primary/20 border-primary/60 text-primary font-semibold"
                      : "bg-white/5 border-white/10 text-on-surface-variant hover:text-on-surface hover:border-white/25",
                  )}
                >
                  {ins.label}
                </button>
              );
            })}
          </div>
          <label className="flex flex-col gap-1.5 sm:col-span-2">
            <span className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide">
              Mô tả thêm
            </span>
            <input
              type="text"
              maxLength={400}
              placeholder="vd: rainy night mood, reverb heavy, 90s vibe"
              value={style.extra}
              onChange={(e) => setStyle({ extra: e.target.value })}
              className="bg-surface-dim border border-white/10 rounded-lg px-3 py-2 text-sm text-on-surface focus:outline-none focus:border-primary"
            />
          </label>
        </div>
      )}

      {hasAny && (
        <button
          type="button"
          onClick={clearShown}
          className="self-start text-xs text-on-surface-variant hover:text-error transition-colors cursor-pointer flex items-center gap-1"
        >
          <span className="material-symbols-outlined text-[16px]">restart_alt</span>
          Bỏ chọn tất cả
        </button>
      )}
    </div>
  );
}
