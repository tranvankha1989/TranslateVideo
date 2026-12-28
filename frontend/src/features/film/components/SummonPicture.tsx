import { useRef, useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import { clipboardImage } from "../clipboard";
import { summonPrompt, SUMMONS } from "../options";
import type { FilmForm } from "../types";
import { Btn } from "./ui";

interface SummonPictureProps {
  projectId: string;
  form: FilmForm;
  move: keyof typeof SUMMONS;
  onChange: (thing: string | null) => void;
}

/** Hình linh thú, thần binh hay cột trận của một chiêu: chép câu lệnh → AI vẽ → dán vào. Không có hình thì app tự vẽ. */
export function SummonPicture({ projectId, form, move, onChange }: SummonPictureProps) {
  const [busy, setBusy] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const kind = SUMMONS[move];

  const take = async (file: File | undefined) => {
    if (!file || busy) return;
    setBusy(true);
    try {
      onChange((await filmApi.upload(projectId, "thing", file)).file);
      toast.success("Đã nhận hình. Bấm Xem tung chiêu để xem thử, rồi bấm Lưu.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(summonPrompt(form, move));
      toast.success("Đã chép câu lệnh. Dán vào Gemini hoặc ChatGPT.");
    } catch {
      toast.error("Không chép được. Hãy thử lại.");
    }
  };

  return (
    <div
      tabIndex={-1}
      className="flex flex-col gap-3 rounded-lg border border-white/10 bg-white/5 p-3 outline-none focus:border-primary/40"
      onPaste={(e) => {
        const file = [...e.clipboardData.files].find((f) => f.type.startsWith("image/"));
        if (!file) return;
        e.preventDefault();
        e.nativeEvent.stopPropagation(); // không để khung hình nhân vật nhận nhầm hình này
        void take(file);
      }}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => { e.preventDefault(); e.stopPropagation(); void take(e.dataTransfer.files[0]); }}
    >
      <div className="flex items-start gap-3">
        {form.thing && <img src={filmApi.fileUrl(projectId, form.thing)} alt={kind.label} className="h-24 w-24 shrink-0 rounded-lg bg-white/80 object-contain" />}
        <div className="flex flex-col gap-1">
          <p className="text-sm font-medium text-on-surface">{kind.label}</p>
          <p className="text-xs text-on-surface-variant leading-relaxed">
            {kind.hint} Hãy ghi rõ trong ô Diễn giải rồi chép câu lệnh cho AI vẽ. Chưa có hình thì app tự vẽ {kind.own}.
          </p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Btn icon="content_copy" onClick={() => void copy()}>Chép câu lệnh vẽ</Btn>
        <Btn tone="primary" icon="content_paste" busy={busy} onClick={() => void clipboardImage().then(take)}>{form.thing ? "Dán hình khác" : "Dán hình"}</Btn>
        <input ref={picker} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void take(e.target.files?.[0]); e.target.value = ""; }} />
        <Btn icon="image" disabled={busy} onClick={() => picker.current?.click()}>Hoặc chọn file hình</Btn>
        {form.thing && <Btn icon="close" onClick={() => onChange(null)}>Bỏ hình</Btn>}
      </div>
    </div>
  );
}
