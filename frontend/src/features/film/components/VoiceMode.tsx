import { useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import type { FilmBase, FilmOverview, VoiceMode } from "../types";
import { Btn, Confirm, Icon } from "./ui";
import { VoicePicker } from "./VoicePicker";

const MODES: Record<VoiceMode, { label: string; hint: string; icon: string }> = {
  dub: { label: "Lồng tiếng", hint: "Mỗi nhân vật một giọng riêng", icon: "groups" },
  narration: { label: "Thuyết minh", hint: "Một giọng đọc hết cả phim", icon: "record_voice_over" },
};

export function VoiceModePicker({ value, onChange }: { value: VoiceMode; onChange: (v: VoiceMode) => void }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" role="group" aria-label="Cách đọc thoại">
      {(Object.keys(MODES) as VoiceMode[]).map((id) => (
        <button
          key={id}
          type="button"
          aria-pressed={value === id}
          onClick={() => onChange(id)}
          className={cn(
            "flex items-center gap-3 rounded-xl border p-3 text-left cursor-pointer focus-visible:outline-2 focus-visible:outline-primary",
            value === id ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5 hover:bg-white/10",
          )}
        >
          <Icon name={MODES[id].icon} className={cn("text-2xl", value === id ? "text-primary" : "text-on-surface-variant")} />
          <span className="flex flex-col min-w-0">
            <span className="text-sm font-medium text-on-surface">{MODES[id].label}</span>
            <span className="text-xs text-on-surface-variant">{MODES[id].hint}</span>
          </span>
        </button>
      ))}
    </div>
  );
}

/** Khung giọng đọc ở trang phim: chọn cách đọc và giọng người kể. */
export function FilmVoices({ film, onSave }: { film: FilmOverview; onSave: (patch: Partial<Pick<FilmBase, "narrator" | "voice_mode">>) => Promise<void> }) {
  const [voice, setVoice] = useState(film.narrator);
  const [asking, setAsking] = useState<VoiceMode | null>(null);
  const changed = JSON.stringify(voice) !== JSON.stringify(film.narrator);
  const one = film.voice_mode === "narration";

  const turn = (mode: VoiceMode) => {
    if (mode === film.voice_mode) return;
    if (film.episodes.some((e) => e.rendered)) setAsking(mode);
    else void onSave({ voice_mode: mode });
  };

  return (
    <div className="glass-card rounded-2xl border border-white/5 p-6 flex flex-col gap-4">
      <h2 className="text-lg font-semibold text-on-surface">Giọng đọc của phim</h2>
      <VoiceModePicker value={film.voice_mode} onChange={turn} />
      <p className="text-xs text-on-surface-variant leading-relaxed">
        {one
          ? "Giọng bên dưới đọc cả lời kể lẫn lời thoại của mọi nhân vật. Không cần chọn giọng cho từng người."
          : "Giọng bên dưới đọc lời kể. Giọng của từng nhân vật chọn trong phần Nhân vật."}
      </p>
      <VoicePicker projectId={film.id} value={voice} onChange={setVoice} sample="Mười năm trước, ngôi chùa cháy trong đêm mưa." />
      {changed && (
        <Btn tone="primary" icon="check" className="self-start" onClick={() => onSave({ narrator: voice }).then(() => toast.success("Đã lưu giọng đọc."))}>Lưu giọng</Btn>
      )}
      {asking && (
        <Confirm
          title={`Đổi sang ${MODES[asking].label.toLowerCase()}?`}
          text="Các cảnh đã dựng có lời thoại đang dùng cách đọc cũ nên phải dựng lại. Kịch bản, giọng đã chọn cho từng nhân vật và dấu duyệt giữ nguyên."
          action={`Dùng ${MODES[asking].label.toLowerCase()}`}
          onYes={() => void onSave({ voice_mode: asking })}
          onClose={() => setAsking(null)}
        />
      )}
    </div>
  );
}
