import { useEffect, useState } from "react";
import { GeminiBackupKeys } from "@/components/GeminiBackupKeys";
import { useVideoTranslateStore } from "@/store/useVideoTranslateStore";
import { musicApi } from "../api";

/** Key Gemini để AI viết lời, dùng chung cho Dịch Video, Tạo nhạc và Làm phim. */
export function GeminiKeys() {
  const geminiApiKey = useVideoTranslateStore((s) => s.geminiApiKey);
  const setGeminiApiKey = useVideoTranslateStore((s) => s.setGeminiApiKey);
  const [inFile, setInFile] = useState(false);
  useEffect(() => {
    musicApi.settings().then((s) => setInFile(s.gemini_key_set)).catch(() => undefined);
  }, []);

  return (
    <section className="p-6 rounded-3xl bg-surface-variant/20 border border-white/10 flex flex-col gap-4">
      <h2 className="text-lg font-bold text-on-surface">Key Gemini</h2>
      <label className="flex flex-col gap-1.5">
        <span className="text-xs font-semibold text-on-surface-variant flex items-center justify-between gap-2">
          Gemini API Key (cho AI viết lời)
          <a
            href="https://aistudio.google.com/app/apikey"
            target="_blank"
            rel="noreferrer"
            className="text-[11px] font-normal text-primary hover:underline"
          >
            Lấy key miễn phí
          </a>
        </span>
        <input
          type="password"
          value={geminiApiKey}
          onChange={(e) => setGeminiApiKey(e.target.value.trim())}
          autoComplete="off"
          placeholder={inFile ? "Đang dùng key trong file .env" : "AIza..."}
          className="bg-surface-dim border border-white/10 rounded-lg px-3 py-2.5 text-sm text-on-surface font-mono focus:outline-none focus:border-primary"
        />
        <span className="text-[11px] text-on-surface-variant">
          Dùng chung với trang Dịch Video, lưu ngay trên máy này. Không có key vẫn tự nhập lời được.
        </span>
      </label>
      <GeminiBackupKeys />
    </section>
  );
}
