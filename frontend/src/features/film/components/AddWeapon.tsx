import { useRef, useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import { putArsenal, useArsenal } from "../arsenal";
import { clipboardImage } from "../clipboard";
import type { Weapon } from "../types";
import { FIGHT_STYLES, weaponPrompt } from "../weaponPrompts";
import { Btn, Field, inputClass, Modal } from "./ui";

/** Thêm vũ khí: đặt tên, chọn cách đánh, chép câu lệnh cho AI vẽ, dán hình vào. */
export function AddWeapon({ onClose, onAdded }: { onClose: () => void; onAdded: (id: Weapon) => void }) {
  const { styles } = useArsenal();
  const [name, setName] = useState("");
  const [base, setBase] = useState<Weapon>("sword");
  const [wish, setWish] = useState("");
  const [busy, setBusy] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const list = styles.filter((k) => FIGHT_STYLES[k]);
  const groups = [...new Set(list.map((k) => FIGHT_STYLES[k].group))];

  const take = async (file: File | undefined) => {
    if (!file || busy) return;
    if (!name.trim()) return void toast.error("Hãy đặt tên cho vũ khí trước.");
    setBusy(true);
    try {
      const next = await filmApi.addWeapon(name.trim(), base, file);
      putArsenal(next);
      toast.success(`Đã thêm ${name.trim()} vào kho.`);
      onAdded(next.own[next.own.length - 1].id);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(weaponPrompt(name, base, wish));
      toast.success("Đã chép câu lệnh. Dán vào Gemini hoặc ChatGPT.");
    } catch {
      toast.error("Không chép được. Hãy thử lại.");
    }
  };

  return (
    <Modal title="Thêm vũ khí" onClose={onClose}>
      <div
        className="flex flex-col gap-6"
        onPaste={(e) => {
          const file = [...e.clipboardData.files].find((f) => f.type.startsWith("image/"));
          if (!file) return;
          e.preventDefault();
          e.nativeEvent.stopPropagation(); // không để khung hình nhân vật phía sau nhận nhầm
          e.stopPropagation();
          void take(file);
        }}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); e.stopPropagation(); void take(e.dataTransfer.files[0]); }}
      >
        <Field label="Tên vũ khí" hint="Kịch bản gọi đúng tên này thì nhân vật cầm đúng món này.">
          <input autoFocus className={inputClass} value={name} maxLength={40} placeholder="Ví dụ: Lôi Thần Kiếm" onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Cách đánh" hint={`Nhân vật sẽ ${FIGHT_STYLES[base].how}.`}>
          <select className={inputClass} value={base} onChange={(e) => setBase(e.target.value)}>
            {groups.map((g) => (
              <optgroup key={g} label={g} className="bg-[#0d1322]">
                {list.filter((k) => FIGHT_STYLES[k].group === g).map((k) => <option key={k} value={k}>{FIGHT_STYLES[k].label}: {FIGHT_STYLES[k].how}</option>)}
              </optgroup>
            ))}
          </select>
        </Field>
        <Field label="Muốn trông thế nào?" hint="Không bắt buộc. Bỏ trống thì AI tự nghĩ theo tên.">
          <textarea rows={2} className={inputClass} value={wish} maxLength={400} placeholder="Ví dụ: chắn tay đầu rồng bằng đồng, lưỡi thép có vân sét xanh" onChange={(e) => setWish(e.target.value)} />
        </Field>
        <div className="flex flex-col items-start gap-2">
          <p className="text-sm text-on-surface"><b>1.</b> Chép câu lệnh, dán vào Gemini, rồi tải hình về.</p>
          <Btn icon="content_copy" onClick={() => void copy()}>Chép câu lệnh vẽ</Btn>
        </div>
        <div className="flex flex-col items-start gap-2">
          <p className="text-sm text-on-surface"><b>2.</b> Đưa hình vào đây. Món mới hiện ngay trong kho.</p>
          <div className="flex flex-wrap gap-2">
            <Btn tone="primary" icon="image" busy={busy} onClick={() => picker.current?.click()}>Chọn file hình</Btn>
            <Btn icon="content_paste" disabled={busy} onClick={() => void clipboardImage().then(take)}>Dán hình</Btn>
            <input ref={picker} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void take(e.target.files?.[0]); e.target.value = ""; }} />
          </div>
          <p className="text-xs text-on-surface-variant leading-relaxed">Đổi cách đánh thì phải chép lại câu lệnh, vì mỗi loại cần một kiểu hình khác nhau.</p>
        </div>
      </div>
    </Modal>
  );
}
