import { useState } from "react";
import type { FilmOutro } from "../types";
import { Btn, Check, Field, inputClass } from "./ui";

const START: FilmOutro = { title: "Cảm ơn bạn đã xem!", text: "Thấy hay thì bấm thích và đăng ký kênh để đón xem tập tiếp theo nhé.", voiced: true };

/** Lời mời bấm thích, đăng ký: chỉ hiện sau khi chuyện đã hết. */
export function Outro({ saved, onSave }: { saved: FilmOutro | null; onSave: (outro: FilmOutro | null) => Promise<void> }) {
  const [outro, setOutro] = useState(saved);
  const [busy, setBusy] = useState(false);
  const patch = (p: Partial<FilmOutro>) => setOutro((v) => v && { ...v, ...p });
  const changed = JSON.stringify(outro) !== JSON.stringify(saved);
  const save = async () => {
    setBusy(true);
    await onSave(outro);
    setBusy(false);
  };
  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-lg font-semibold text-on-surface">Mời thích và đăng ký ở cuối phim</h2>
      <Check checked={!!outro} onChange={(on) => setOutro(on ? (saved ?? START) : null)}>Thêm lời mời sau cảnh cuối của mỗi tập</Check>
      {outro && (
        <>
          <Field label="Dòng chữ lớn">
            <input className={inputClass} maxLength={40} value={outro.title} onChange={(e) => patch({ title: e.target.value })} />
          </Field>
          <Field label="Lời mời">
            <textarea className={inputClass} rows={2} maxLength={160} value={outro.text} onChange={(e) => patch({ text: e.target.value })} />
          </Field>
          <Check checked={outro.voiced} onChange={(voiced) => patch({ voiced })}>Giọng người kể đọc lời mời</Check>
        </>
      )}
      {changed && <Btn tone="primary" icon="check" className="self-start" busy={busy} disabled={!!outro && !outro.title.trim()} onClick={() => void save()}>Lưu lời mời</Btn>}
      <p className="text-xs text-on-surface-variant leading-relaxed">
        Đoạn này dài khoảng 6 đến 8 giây, đứng riêng khi chuyện đã hết nên không chen vào phim. Thêm hay sửa thì chỉ cần ghép lại tập, không phải dựng lại cảnh.
      </p>
    </div>
  );
}
