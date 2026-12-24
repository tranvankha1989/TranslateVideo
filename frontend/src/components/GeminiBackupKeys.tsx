import { useState } from "react";
import { KeyRound, Loader2, Plus, X } from "lucide-react";
import { toast } from "sonner";
import { API_BASE_URL } from "@/constants/api";
import { GEMINI_BACKUP_STORAGE, getBackupKeys } from "@/features/music/api";

const MAX_KEYS = 5;

/** Key Gemini dự phòng: key chính hết lượt miễn phí thì app tự chuyển sang key kế tiếp. Lưu ở trình duyệt. */
export function GeminiBackupKeys() {
  const [keys, setKeys] = useState<string[]>(getBackupKeys);
  const [checking, setChecking] = useState(-1);

  const save = (next: string[]) => {
    setKeys(next);
    localStorage.setItem(GEMINI_BACKUP_STORAGE, next.map((k) => k.trim()).filter(Boolean).join("\n"));
  };

  const check = async (index: number) => {
    setChecking(index);
    try {
      const res = await fetch(`${API_BASE_URL}/api/video-translate/verify-gemini-key`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: keys[index].trim() }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Không kiểm tra được key");
      if (data.valid) toast.success(`Key dự phòng ${index + 1} dùng được.`);
      else toast.error(`Key dự phòng ${index + 1}: ${data.message}`, { duration: 7000 });
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không kiểm tra được key");
    } finally {
      setChecking(-1);
    }
  };

  return (
    <div className="flex flex-col gap-2">
      <span className="text-xs font-semibold text-on-surface-variant flex items-center gap-2">
        <KeyRound className="size-4 text-primary" /> Key Gemini dự phòng
      </span>
      {keys.map((key, i) => (
        <div key={i} className="flex gap-2">
          <input
            type="password"
            value={key}
            onChange={(e) => save(keys.map((k, j) => (j === i ? e.target.value.replace(/[\s,;]/g, "") : k)))}
            autoComplete="off"
            aria-label={`Key dự phòng ${i + 1}`}
            placeholder={`Key dự phòng ${i + 1}`}
            className="flex-1 min-w-0 bg-surface-dim border border-white/10 rounded-lg px-3 py-2 text-xs text-on-surface font-mono focus:outline-none focus:border-primary"
          />
          <button
            type="button"
            disabled={!key.trim() || checking >= 0}
            onClick={() => void check(i)}
            className="px-3 py-2 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold text-on-surface flex items-center gap-2 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
          >
            {checking === i && <Loader2 className="size-4 animate-spin" />} Kiểm tra
          </button>
          <button
            type="button"
            aria-label={`Xóa key dự phòng ${i + 1}`}
            onClick={() => save(keys.filter((_, j) => j !== i))}
            className="px-2 rounded-lg text-on-surface-variant hover:text-rose-300 cursor-pointer"
          >
            <X className="size-4" />
          </button>
        </div>
      ))}
      {keys.length < MAX_KEYS && (
        <button
          type="button"
          onClick={() => setKeys([...keys, ""])}
          className="self-start px-3 py-2 rounded-lg border border-dashed border-white/20 hover:border-primary text-xs font-semibold text-on-surface flex items-center gap-2 cursor-pointer"
        >
          <Plus className="size-4" /> Thêm key dự phòng
        </button>
      )}
      <span className="text-[11px] text-on-surface-variant leading-relaxed">
        Key đang dùng hết lượt thì app tự đổi sang key kế tiếp. Dùng chung cho Dịch Video, Tạo nhạc và Làm phim. Google tính lượt
        theo dự án (project), nên các key cùng một dự án hết lượt cùng lúc.
      </span>
    </div>
  );
}
