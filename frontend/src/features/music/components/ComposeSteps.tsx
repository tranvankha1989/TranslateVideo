import { createPortal } from "react-dom";
import { cn } from "@/lib/utils";

export interface ComposeStep {
  title: string;
  /** Đang chọn gì ở bước này, để không phải mở ra xem. */
  now: string;
  icon: string;
  done?: boolean;
}

/** Thanh chuyển bước của tab Soạn nhạc, cùng kiểu với trang Dịch Video. Bấm bước nào cũng được, không cần theo thứ tự. */
export function ComposeSteps({ steps, current, onChange }: { steps: ComposeStep[]; current: number; onChange: (i: number) => void }) {
  const arrow = (to: number, icon: string, label: string) => (
    <button
      type="button"
      disabled={to < 0 || to >= steps.length}
      onClick={() => onChange(to)}
      aria-label={label}
      title={label}
      className="hidden min-[1440px]:flex w-8 shrink-0 self-stretch items-center justify-center rounded-xl border border-white/10 bg-white/5 text-on-surface-variant transition-colors cursor-pointer hover:bg-white/15 hover:text-on-surface disabled:opacity-20 disabled:cursor-not-allowed"
    >
      <span className="material-symbols-outlined text-[20px]">{icon}</span>
    </button>
  );

  return (
    <nav aria-label="Các bước soạn nhạc" className="flex gap-2">
      {arrow(current - 1, "chevron_left", "Bước trước")}
      <div className="flex-1 min-w-0 grid grid-cols-2 min-[1440px]:grid-cols-4 gap-2">
        {steps.map((s, i) => {
          const on = i === current;
          return (
            <button
              key={s.title}
              type="button"
              onClick={() => onChange(i)}
              aria-current={on ? "step" : undefined}
              title={`${s.title}: ${s.now}`}
              className={cn(
                "min-h-12 px-2 py-2 rounded-xl border text-left flex items-center gap-2 transition-colors cursor-pointer",
                on
                  ? "bg-primary border-primary text-black"
                  : "bg-surface-variant/40 border-white/10 text-on-surface-variant hover:bg-surface-variant/70 hover:text-on-surface",
              )}
            >
              <span
                className={cn(
                  "material-symbols-outlined shrink-0 text-[20px]",
                  on ? "text-black" : s.done ? "text-green-400" : "text-on-surface-variant",
                )}
              >
                {s.done && !on ? "check_circle" : s.icon}
              </span>
              <span className="min-w-0 flex-1">
                <span className={cn("block truncate text-xs", on ? "font-bold" : "font-semibold text-on-surface")}>{s.title}</span>
                <span className={cn("block truncate text-[11px]", on ? "text-black/75" : "text-on-surface-variant")}>{s.now}</span>
              </span>
            </button>
          );
        })}
      </div>
      {arrow(current + 1, "chevron_right", "Bước tiếp theo")}
    </nav>
  );
}

/** Đưa nội dung xuống thanh nút luôn hiện ở đáy màn hình (MusicStudio giữ khung thanh này). */
export function ActionBar({ slot, summary, children }: { slot: HTMLElement | null; summary: React.ReactNode; children: React.ReactNode }) {
  if (!slot) return null;
  return createPortal(
    <div className="flex flex-col sm:flex-row sm:items-center gap-x-6 gap-y-2">
      <div className="flex-1 min-w-0 text-xs leading-relaxed text-on-surface-variant">{summary}</div>
      <div className="flex flex-col shrink-0 sm:w-64">{children}</div>
    </div>,
    slot,
  );
}
