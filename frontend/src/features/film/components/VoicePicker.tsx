import { useEffect, useState } from "react";
import { toast } from "sonner";
import { useTTSStore } from "@/store/useTTSStore";
import { playLine } from "../api";
import type { FilmVoice } from "../types";
import { Btn, Field, inputClass, Select } from "./ui";

interface VoicePickerProps {
  /** Bỏ trống khi phim chưa được tạo: chưa nghe thử được. */
  projectId?: string;
  value: FilmVoice;
  onChange: (v: FilmVoice) => void;
  sample?: string;
}

export function VoicePicker({ projectId, value, onChange, sample = "Ta đã tìm ngươi suốt mười năm." }: VoicePickerProps) {
  const voices = useTTSStore((s) => s.voices);
  const fetchVoices = useTTSStore((s) => s.fetchVoices);
  const [text, setText] = useState(sample);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!voices.length) void fetchVoices();
  }, [voices.length, fetchVoices]);

  const listen = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      await playLine(projectId, text.trim() || sample, value);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const options = voices.map((v) => ({ value: v.id, label: `${v.name}${v.type === "custom" ? " (giọng của bạn)" : ""}` }));
  if (!voices.some((v) => v.id === value.voice_id)) {
    options.unshift({ value: value.voice_id, label: value.voice_id ? "Giọng cũ không còn trong máy" : "Để app tự chọn khi lưu" });
  }

  return (
    <div className="flex flex-col gap-3">
      <Field label="Giọng đọc">
        <Select value={value.voice_id} options={options} onChange={(voice_id) => onChange({ ...value, voice_id })} />
      </Field>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field label={`Độ trầm bổng: ${value.pitch > 0 ? "+" : ""}${value.pitch}`} hint="Kéo sang trái cho giọng trầm, sang phải cho giọng cao.">
          <input
            type="range" min={-6} max={6} step={0.5} value={value.pitch}
            onChange={(e) => onChange({ ...value, pitch: Number(e.target.value) })}
            className="accent-primary h-8"
          />
        </Field>
        <Field label={`Tốc độ nói: ${value.speed.toFixed(2)}`} hint={value.speed > 1.2 ? "Nhanh quá, nghe như đọc vội và mất cảm xúc. Nên để 0,90–1,15." : "Người già nói chậm, trẻ con nói nhanh hơn."}>
          <input
            type="range" min={0.7} max={1.4} step={0.05} value={value.speed}
            onChange={(e) => onChange({ ...value, speed: Number(e.target.value) })}
            className="accent-primary h-8"
          />
        </Field>
      </div>
      {projectId && <div className="flex gap-2">
        <input className={inputClass} value={text} maxLength={200} aria-label="Câu nghe thử" onChange={(e) => setText(e.target.value)} />
        <Btn icon="volume_up" busy={busy} disabled={!value.voice_id} onClick={listen}>Nghe thử</Btn>
      </div>}
    </div>
  );
}
