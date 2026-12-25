import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { playSound } from "../api";
import { AMBIENT, AMBIENT_MOST } from "../options";
import type { Ambient } from "../types";
import { Btn, Icon } from "./ui";

interface AmbientPickerProps {
  /** null là để app tự chọn. */
  value: Ambient[] | null;
  disabled?: boolean;
  onChange: (value: Ambient[] | null) => void;
}

/** Chọn tiếng nền nghe suốt cảnh: chim, suối, sóng biển... Bấm chọn thì nghe thử luôn. */
export function AmbientPicker({ value, disabled, onChange }: AmbientPickerProps) {
  const picked = value ?? [];
  const toggle = (k: Ambient) => {
    if (picked.includes(k)) return onChange(picked.filter((x) => x !== k));
    if (picked.length >= AMBIENT_MOST) return void toast.error(`Mỗi cảnh nhiều nhất ${AMBIENT_MOST} tiếng nền, hãy bỏ bớt một tiếng.`);
    onChange([...picked, k]);
    playSound(`bed_${k}`).catch(() => toast.error("Chưa phát được tiếng này."));
  };
  return (
    <div className="flex flex-col gap-2">
      <span className="text-xs font-medium text-on-surface-variant">Tiếng nền trong cảnh</span>
      <div className="flex flex-wrap gap-2">
        {(Object.keys(AMBIENT) as Ambient[]).map((k) => {
          const on = picked.includes(k);
          return (
            <button
              key={k}
              type="button"
              aria-pressed={on}
              disabled={disabled}
              onClick={() => toggle(k)}
              className={cn("inline-flex items-center gap-2 min-h-10 rounded-full border px-3 text-sm transition-colors disabled:opacity-50", on ? "border-primary/60 bg-primary/15 text-primary" : "border-white/10 text-on-surface-variant hover:text-on-surface hover:bg-white/5")}
            >
              <Icon name={AMBIENT[k].icon} className="text-lg" /> {AMBIENT[k].label}
            </button>
          );
        })}
      </div>
      <p className="text-xs text-on-surface-variant leading-relaxed">
        {value === null ? "App tự chọn theo nơi chốn, giờ giấc và lời tả. Bấm một tiếng để tự chọn và nghe thử." : picked.length ? "Bạn đang tự chọn tiếng nền cho cảnh này." : "Cảnh này không có tiếng nền."}
      </p>
      {value === null ? (
        <Btn icon="volume_off" className="self-start" disabled={disabled} onClick={() => onChange([])}>Không dùng tiếng nền</Btn>
      ) : (
        <Btn icon="auto_awesome" className="self-start" disabled={disabled} onClick={() => onChange(null)}>Để app tự chọn</Btn>
      )}
    </div>
  );
}
