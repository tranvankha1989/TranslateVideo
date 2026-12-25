import { useState } from "react";
import { Btn, Check, Field, Modal, inputClass } from "./ui";

interface EndingStyleProps {
  soft: boolean;
  text: string;
  onSave: (soft: boolean, text: string) => Promise<void>;
  onClose: () => void;
}

/** Cách tập phim khép lại sau câu cuối cùng. Đổi thì chỉ phải ghép lại tập. */
export function EndingStyle({ soft, text, onSave, onClose }: EndingStyleProps) {
  const [on, setOn] = useState(soft);
  const [words, setWords] = useState(text);
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    await onSave(on, words.trim());
    setBusy(false);
    onClose();
  };
  return (
    <Modal
      title="Đoạn kết của tập"
      onClose={onClose}
      footer={<><Btn onClick={onClose}>Thôi</Btn><Btn tone="primary" icon="check" busy={busy} disabled={on === soft && words.trim() === text} onClick={() => void save()}>Dùng kiểu này</Btn></>}
    >
      <div className="flex flex-col gap-4">
        <Check checked={on} onChange={setOn}>Khép tập từ từ</Check>
        <p className="text-sm text-on-surface-variant">
          {on ? "Sau câu cuối, hình ở lại với nhân vật một nhịp, nhạc dâng lên rồi cả hai tắt dần. Thêm khoảng 3–5 giây." : "Phim tối ngay khi câu cuối vừa dứt."}
        </p>
        {on && (
          <div className="flex flex-col gap-2">
            <Field label="Chữ hiện lúc khép tập">
              <input className={inputClass} maxLength={40} placeholder="Để trống nếu không cần chữ" value={words} onChange={(e) => setWords(e.target.value)} />
            </Field>
            <div className="flex flex-wrap gap-2">
              {["Còn tiếp", "Hết tập", "Hết phim"].map((t) => (
                <Btn key={t} onClick={() => setWords(t)}>{t}</Btn>
              ))}
            </div>
          </div>
        )}
        <p className="text-xs text-on-surface-variant">Các cảnh đã dựng giữ nguyên, chỉ cần ghép lại tập.</p>
      </div>
    </Modal>
  );
}
