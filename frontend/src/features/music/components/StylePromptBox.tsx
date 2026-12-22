import { useEffect, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import { buildStylePrompt } from "../utils";

const MAX_CHARS = 1000;

/**
 * Ô "Phong cách nhạc" giống ô Style of Music: hiện đúng chuỗi tiếng Anh sẽ gửi YuE2.
 * Chưa sửa thì tự ghép từ các nút chọn; sửa hoặc dán prompt (vd từ Gemini) thì dùng nguyên văn.
 * Lưu được thành "phong cách của tôi" để dùng lại; lưu trùng tên thì ghi đè (sửa rồi lưu lại).
 */
export function StylePromptBox() {
  const style = useMusicStore((s) => s.style);
  const options = useMusicStore((s) => s.options);
  const lyrics = useMusicStore((s) => s.lyrics);
  const setStyle = useMusicStore((s) => s.setStyle);
  const isWriting = useMusicStore((s) => s.isWritingLyrics);
  const savedStyles = useMusicStore((s) => s.savedStyles);
  const saveStyle = useMusicStore((s) => s.saveStyle);
  const removeStyle = useMusicStore((s) => s.removeStyle);
  // Xóa trắng ô khi đang gõ (để dán prompt mới): giữ ô trống, không nhảy về chuỗi tự ghép giữa chừng
  const [cleared, setCleared] = useState(false);
  const [naming, setNaming] = useState(false);
  const [name, setName] = useState("");
  const [lastApplied, setLastApplied] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);

  useEffect(() => {
    if (!confirmId) return;
    const t = setTimeout(() => setConfirmId(null), 3500);
    return () => clearTimeout(t);
  }, [confirmId]);

  const custom = style.prompt ?? "";
  const isCustom = custom.trim().length > 0;
  const auto = buildStylePrompt({ ...style, prompt: "" }, options, lyrics);
  const value = isCustom ? custom : cleared ? "" : auto;
  const active = savedStyles.find((v) => v.prompt.trim() === custom.trim() && isCustom);

  const useAuto = () => {
    setCleared(false);
    setStyle({ prompt: "" });
  };

  const startSave = () => {
    if (!value.trim()) {
      toast.error("Ô phong cách đang trống, chưa có gì để lưu.");
      return;
    }
    const genre = options?.groups.find((g) => g.key === "genre")?.options.find((o) => o.id === style.genre);
    setName(active?.name ?? lastApplied ?? genre?.label ?? "Phong cách của tôi");
    setNaming(true);
  };

  const confirmSave = () => {
    const overwrite = savedStyles.some((v) => v.name.toLowerCase() === name.trim().toLowerCase());
    const saved = saveStyle(name, value);
    // Sau khi lưu, dùng đúng prompt đã lưu (để nút phong cách hiện đang chọn)
    setStyle({ prompt: saved.prompt });
    setLastApplied(saved.name);
    setNaming(false);
    toast.success(overwrite ? `Đã cập nhật phong cách "${saved.name}".` : `Đã lưu phong cách "${saved.name}".`);
  };

  const apply = (id: string) => {
    const v = savedStyles.find((x) => x.id === id);
    if (!v) return;
    setCleared(false);
    setStyle({ prompt: v.prompt });
    setLastApplied(v.name);
  };

  const remove = (id: string, label: string) => {
    if (confirmId !== id) {
      setConfirmId(id);
      return;
    }
    setConfirmId(null);
    removeStyle(id);
    if (lastApplied === label) setLastApplied(null);
    toast.success(`Đã xóa phong cách "${label}".`);
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide">
          Phong cách nhạc (prompt gửi cho AI)
        </span>
        <span
          className={cn(
            "text-[10px] px-2 py-0.5 rounded-full border truncate max-w-[55%]",
            isCustom
              ? "text-primary border-primary/40 bg-primary/10"
              : "text-on-surface-variant border-white/10 bg-white/5",
          )}
        >
          {active ? `Đã lưu: ${active.name}` : isCustom ? "Bạn tự viết" : "Tự ghép từ lựa chọn"}
        </span>
      </div>

      {savedStyles.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {savedStyles.map((v) => {
            const on = active?.id === v.id;
            return (
              <div
                key={v.id}
                className={cn(
                  "h-7 pl-2.5 pr-1 rounded-full text-[11px] border flex items-center gap-1 transition-colors",
                  on
                    ? "bg-primary/15 border-primary/60 text-primary font-semibold"
                    : "bg-white/[0.03] border-white/10 text-on-surface-variant hover:border-white/25 hover:text-on-surface",
                )}
              >
                <button
                  type="button"
                  onClick={() => apply(v.id)}
                  title={v.prompt}
                  className="flex items-center gap-1 cursor-pointer max-w-[200px]"
                >
                  <span className="material-symbols-outlined text-[14px]">bookmark</span>
                  <span className="truncate">{v.name}</span>
                </button>
                <button
                  type="button"
                  onClick={() => remove(v.id, v.name)}
                  aria-label={`Xóa phong cách ${v.name}`}
                  title={confirmId === v.id ? "Bấm lần nữa để xóa" : "Xóa"}
                  className={cn(
                    "h-5 rounded-full flex items-center justify-center cursor-pointer transition-colors",
                    confirmId === v.id ? "px-1.5 bg-error/20 text-error text-[10px]" : "w-5 hover:bg-white/10",
                  )}
                >
                  {confirmId === v.id ? "Xóa?" : <span className="material-symbols-outlined text-[13px]">close</span>}
                </button>
              </div>
            );
          })}
        </div>
      )}

      <textarea
        value={value}
        maxLength={MAX_CHARS}
        disabled={isWriting}
        spellCheck={false}
        rows={3}
        onChange={(e) => {
          setCleared(e.target.value === "");
          setStyle({ prompt: e.target.value });
        }}
        onBlur={() => {
          setCleared(false);
          // Không sửa gì so với chuỗi tự ghép thì vẫn để app tự ghép theo nút chọn
          if (!custom.trim() || custom.trim() === auto.trim()) setStyle({ prompt: "" });
        }}
        placeholder="vd: Vietnamese Bolero, slow tempo 72 BPM, acoustic nylon-string guitar, warm male baritone vocal"
        className={cn(
          "bg-surface-dim border rounded-xl px-4 py-3 text-sm leading-relaxed font-mono focus:outline-none focus:border-primary resize-y disabled:opacity-60",
          isCustom ? "border-primary/40 text-on-surface" : "border-white/10 text-on-surface-variant",
        )}
      />

      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-on-surface-variant">
        {isCustom ? (
          <span>
            Đang dùng nguyên văn prompt này, các nút chọn phía trên tạm không dùng.{" "}
            <button type="button" onClick={useAuto} className="text-primary hover:underline cursor-pointer">
              Dùng lại theo lựa chọn
            </button>
          </span>
        ) : (
          <span>Sửa trực tiếp, hoặc dán prompt tiếng Anh từ Gemini/ChatGPT để dùng nguyên văn.</span>
        )}
        <span className="font-mono">
          {value.length}/{MAX_CHARS}
        </span>
      </div>

      {naming ? (
        <div className="flex flex-wrap items-center gap-2">
          <input
            autoFocus
            type="text"
            value={name}
            maxLength={48}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") confirmSave();
              if (e.key === "Escape") setNaming(false);
            }}
            placeholder="Tên phong cách, vd: Bolero buồn giọng nữ"
            className="flex-1 min-w-[200px] bg-surface-dim border border-white/10 rounded-lg px-3 py-2 text-sm text-on-surface focus:outline-none focus:border-primary"
          />
          <button
            type="button"
            onClick={confirmSave}
            className="h-9 px-4 rounded-lg bg-primary text-black text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <span className="material-symbols-outlined text-[16px]">save</span>
            {savedStyles.some((v) => v.name.toLowerCase() === name.trim().toLowerCase()) ? "Ghi đè" : "Lưu"}
          </button>
          <button
            type="button"
            onClick={() => setNaming(false)}
            className="h-9 px-3 rounded-lg bg-white/5 border border-white/10 text-xs text-on-surface-variant hover:text-on-surface cursor-pointer"
          >
            Hủy
          </button>
        </div>
      ) : (
        <button
          type="button"
          onClick={startSave}
          className="self-start h-8 px-3 rounded-lg bg-white/5 border border-white/10 text-xs text-on-surface hover:bg-white/10 flex items-center gap-1.5 cursor-pointer"
        >
          <span className="material-symbols-outlined text-[16px]">bookmark_add</span>
          {active ? "Lưu thay đổi / lưu tên khác" : "Lưu phong cách này"}
        </button>
      )}
    </div>
  );
}
