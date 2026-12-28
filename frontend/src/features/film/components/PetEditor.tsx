import { useRef, useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import { clipboardImage } from "../clipboard";
import { PET_WAYS, petPrompt } from "../options";
import type { FilmPet } from "../types";
import { Btn, Field, inputClass, Select } from "./ui";

interface PetEditorProps {
  projectId: string;
  pet: FilmPet | null | undefined;
  onChange: (pet: FilmPet | null) => void;
}

const SIZES = { "0.7": "Nhỏ", "1": "Vừa", "1.5": "Lớn", "2.2": "Rất lớn" };

/** Thú cưng đi theo nhân vật: tả con vật → chép câu lệnh cho AI vẽ → dán hình. */
export function PetEditor({ projectId, pet, onChange }: PetEditorProps) {
  const [busy, setBusy] = useState(false);
  const picker = useRef<HTMLInputElement>(null);

  if (!pet) {
    return (
      <Btn icon="pets" className="self-start" onClick={() => onChange({ name: "", way: "run", describe: "", image: null, size: 1 })}>Thêm thú cưng</Btn>
    );
  }
  const set = (patch: Partial<FilmPet>) => onChange({ ...pet, ...patch });

  const take = async (file: File | undefined) => {
    if (!file || busy) return;
    setBusy(true);
    try {
      set({ image: (await filmApi.upload(projectId, "thing", file)).file });
      toast.success("Đã nhận hình thú cưng. Bấm Lưu để dùng trong phim.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(petPrompt(pet));
      toast.success("Đã chép câu lệnh. Dán vào Gemini hoặc ChatGPT.");
    } catch {
      toast.error("Không chép được. Hãy thử lại.");
    }
  };

  return (
    <div
      tabIndex={-1}
      className="flex flex-col gap-4 rounded-xl border border-white/10 bg-white/5 p-4 outline-none focus:border-primary/40"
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
      <div className="flex items-start gap-4">
        {pet.image && <img src={filmApi.fileUrl(projectId, pet.image)} alt={pet.name || "Thú cưng"} className="h-24 w-24 shrink-0 rounded-lg bg-white/80 object-contain" />}
        <div className="flex flex-col gap-1">
          <p className="text-sm font-medium text-on-surface">Thú cưng</p>
          <p className="text-xs text-on-surface-variant leading-relaxed">
            Luôn đi theo nhân vật trong mọi cảnh, và được nhắc tới khi viết kịch bản. {pet.image ? "" : "Chưa có hình thì chưa hiện trong phim."}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-end gap-4">
        <Field label="Tên"><input className={inputClass} value={pet.name} maxLength={40} placeholder="Ví dụ: Tiểu Bạch" onChange={(e) => set({ name: e.target.value })} /></Field>
        <Field label="Cách đi theo"><Select value={pet.way} options={PET_WAYS} onChange={(way) => set({ way })} /></Field>
        <Field label="Cỡ"><Select value={String(pet.size)} options={SIZES} onChange={(v) => set({ size: Number(v) })} /></Field>
      </div>
      <Field label="Loài và ngoại hình" hint="Dùng để viết câu lệnh vẽ. Đổi cách đi theo thì nên vẽ lại cho đúng tư thế.">
        <textarea rows={2} className={inputClass} value={pet.describe} maxLength={400} placeholder="Ví dụ: cáo trắng nhỏ, tai to, đuôi xù có chóp xanh lam" onChange={(e) => set({ describe: e.target.value })} />
      </Field>
      <div className="flex flex-wrap gap-2">
        <Btn icon="content_copy" onClick={() => void copy()}>Chép câu lệnh vẽ</Btn>
        <Btn tone="primary" icon="content_paste" busy={busy} onClick={() => void clipboardImage().then(take)}>{pet.image ? "Dán hình khác" : "Dán hình"}</Btn>
        <input ref={picker} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void take(e.target.files?.[0]); e.target.value = ""; }} />
        <Btn icon="image" disabled={busy} onClick={() => picker.current?.click()}>Hoặc chọn file hình</Btn>
        <Btn icon="close" onClick={() => onChange(null)}>Bỏ thú cưng</Btn>
      </div>
    </div>
  );
}
