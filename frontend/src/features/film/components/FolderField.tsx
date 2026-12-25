import { useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import { Btn, inputClass } from "./ui";

interface FolderFieldProps {
  label: string;
  value: string;
  onChange: (folder: string) => void;
  hint?: string;
  placeholder?: string;
}

/** Ô đường dẫn: chọn bằng hộp thoại của Windows hoặc dán vào. */
export function FolderField({ label, value, onChange, hint, placeholder }: FolderFieldProps) {
  const [busy, setBusy] = useState(false);

  const pick = async () => {
    setBusy(true);
    try {
      const { folder } = await filmApi.pickFolder(value);
      if (folder) onChange(folder);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-1 min-w-0">
      <span className="text-xs font-medium text-on-surface-variant">{label}</span>
      <div className="flex flex-wrap gap-2">
        <input aria-label={label} className={`${inputClass} flex-1 basis-56`} value={value} maxLength={400} placeholder={placeholder} spellCheck={false} onChange={(e) => onChange(e.target.value)} />
        <Btn icon="folder_open" busy={busy} onClick={pick}>Chọn thư mục</Btn>
      </div>
      {hint && <span className="text-xs text-on-surface-variant/80 leading-relaxed">{hint}</span>}
    </div>
  );
}
