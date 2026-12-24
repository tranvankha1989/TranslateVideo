import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { GeminiBackupKeys } from "@/components/GeminiBackupKeys";
import { useMusicStore } from "@/store/useMusicStore";
import { useVideoTranslateStore } from "@/store/useVideoTranslateStore";
import { musicApi } from "../api";
import type { MusicSettings, MusicWorkerHealth } from "../types";
import { gpuStateLabel, hostFromUrl, normalizeKaggleLink, openKaggle, withScheme, type WorkerHost } from "../utils";
import { ModalGpuSetup } from "./ModalGpuSetup";

const HOSTS: { id: WorkerHost; label: string }[] = [
  { id: "modal", label: "Modal" },
  { id: "kaggle", label: "Kaggle" },
  { id: "huggingface", label: "Hugging Face" },
];

const URL_PLACEHOLDER: Record<WorkerHost, string> = {
  modal: "ten-ban--yue2-music-worker-serve.modal.run",
  kaggle: "ten-cua-ban.ngrok-free.dev",
  huggingface: "ten-ban-yue2-music.hf.space",
};

interface MusicWorkerSettingsProps {
  /** Gọi sau khi lưu thành công (vd: đóng hộp thoại). */
  onSaved?: () => void;
  className?: string;
}

export function MusicWorkerSettings({ onSaved, className }: MusicWorkerSettingsProps) {
  const refreshHealth = useMusicStore((s) => s.refreshHealth);
  const geminiApiKey = useVideoTranslateStore((s) => s.geminiApiKey);
  const setGeminiApiKey = useVideoTranslateStore((s) => s.setGeminiApiKey);
  const [settings, setSettings] = useState<MusicSettings | null>(null);
  const [host, setHost] = useState<WorkerHost>("modal");
  const [url, setUrl] = useState("");
  const [notebookUrl, setNotebookUrl] = useState("");
  const [key, setKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState<MusicWorkerHealth | null>(null);
  const notebookInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    musicApi
      .settings()
      .then((s) => {
        setSettings(s);
        setUrl(s.worker_url ?? "");
        setHost(hostFromUrl(s.worker_url ?? ""));
        setNotebookUrl(s.notebook_url ?? "");
      })
      .catch(() =>
        toast.error("Không đọc được cài đặt tạo nhạc: backend không phản hồi. Hãy tắt app rồi mở lại."),
      );
  }, []);

  // Tạo xong máy chủ Modal: backend đã lưu địa chỉ + mật khẩu, chỉ cần đọc lại
  const onModalReady = async () => {
    const saved = await musicApi.settings();
    setSettings(saved);
    setUrl(saved.worker_url ?? "");
    setKey("");
    setResult(null);
    await refreshHealth();
  };

  // Ô mật khẩu để trống = giữ mật khẩu đã lưu
  const keyToSend = key.trim() ? key.trim() : null;

  const test = async () => {
    const workerUrl = withScheme(url);
    if (!workerUrl) {
      toast.error("Hãy dán địa chỉ worker trước khi thử kết nối.");
      return;
    }
    setUrl(workerUrl);
    setTesting(true);
    setResult(null);
    try {
      const health = await musicApi.testWorker(workerUrl, keyToSend);
      setResult(health);
      if (health.ok) toast.success(`Kết nối được worker: ${health.ready_gpus} GPU sẵn sàng.`);
      else toast.error(health.error || "Chưa kết nối được worker.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setTesting(false);
    }
  };

  const save = async () => {
    setSaving(true);
    try {
      const saved = await musicApi.saveSettings(
        withScheme(url),
        keyToSend,
        normalizeKaggleLink(notebookUrl),
      );
      setSettings(saved);
      setUrl(saved.worker_url ?? "");
      setNotebookUrl(saved.notebook_url ?? "");
      setKey("");
      // Thử luôn với cài đặt vừa lưu; chỉ đóng hộp thoại khi kết nối được
      const health = await refreshHealth(true);
      if (health?.ok) {
        toast.success(`Đã lưu. Worker sẵn sàng với ${health.ready_gpus} GPU.`);
        onSaved?.();
      } else {
        setResult(health);
        toast.warning(
          `Đã lưu, nhưng chưa kết nối được worker${health?.error ? `: ${health.error}` : "."}`,
        );
      }
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const clearKey = async () => {
    setSaving(true);
    try {
      setSettings(await musicApi.saveSettings(withScheme(url), ""));
      setKey("");
      toast.success("Đã xóa mật khẩu worker.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className={cn("glass-card rounded-2xl border border-white/5 p-5 flex flex-col gap-4", className)}>
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-primary/15 text-primary flex items-center justify-center shrink-0">
          <span className="material-symbols-outlined">queue_music</span>
        </div>
        <div>
          <h3 className="font-semibold text-on-surface">Máy chủ tạo nhạc AI</h3>
          <p className="text-xs text-on-surface-variant mt-0.5 leading-relaxed">
            Bài hát được tạo trên GPU thuê qua mạng, máy này không cần card đồ họa mạnh. Chọn nơi bạn dùng:
          </p>
        </div>
      </div>

      <div role="tablist" aria-label="Nơi đặt máy chủ" className="grid grid-cols-3 gap-1 p-1 rounded-xl bg-surface-dim border border-white/10">
        {HOSTS.map((h) => (
          <button
            key={h.id}
            type="button"
            role="tab"
            aria-selected={host === h.id}
            onClick={() => setHost(h.id)}
            className={cn(
              "py-2 rounded-lg text-sm font-semibold cursor-pointer transition-colors",
              host === h.id ? "bg-primary text-black" : "text-on-surface-variant hover:text-on-surface",
            )}
          >
            {h.label}
          </button>
        ))}
      </div>

      {host === "modal" && <ModalGpuSetup onReady={onModalReady} />}

      {host === "kaggle" && <div className="flex flex-col gap-1.5">
        <span className="text-xs font-semibold text-on-surface-variant">Link notebook Kaggle</span>
        <div className="flex gap-2">
          <input
            ref={notebookInputRef}
            type="text"
            inputMode="url"
            spellCheck={false}
            value={notebookUrl}
            onChange={(e) => setNotebookUrl(e.target.value)}
            onBlur={() => setNotebookUrl(normalizeKaggleLink(notebookUrl))}
            placeholder="kaggle.com/code/ten-ban/yue2-music-worker"
            className="flex-1 min-w-0 bg-surface-dim border border-white/10 rounded-lg px-3 py-2.5 text-sm text-on-surface font-mono focus:outline-none focus:border-primary"
          />
          <button
            type="button"
            onClick={() => {
              if (!notebookUrl.trim()) {
                toast.info("Dán link notebook trước: mở notebook trên Kaggle, copy địa chỉ trên thanh trình duyệt rồi dán vào ô bên cạnh.");
                notebookInputRef.current?.focus();
                return;
              }
              openKaggle(notebookUrl);
            }}
            title="Mở notebook trên trình duyệt để bấm Run All"
            className="px-3 rounded-lg bg-white/5 border border-white/10 text-sm text-on-surface hover:bg-white/10 flex items-center gap-1.5 cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]">open_in_new</span>
            Mở
          </button>
        </div>
        <span className="text-[11px] text-on-surface-variant">
          Lưu một lần, lần sau bấm <b>Mở Kaggle</b> trên trang Tạo nhạc là vào thẳng notebook để bấm Run All.
        </span>
      </div>}

      <label className="flex flex-col gap-1.5">
        <span className="text-xs font-semibold text-on-surface-variant">Địa chỉ worker</span>
        <input
          type="text"
          inputMode="url"
          spellCheck={false}
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onBlur={() => setUrl(withScheme(url))}
          placeholder={URL_PLACEHOLDER[host]}
          className="bg-surface-dim border border-white/10 rounded-lg px-3 py-2.5 text-sm text-on-surface font-mono focus:outline-none focus:border-primary"
        />
        <span className="text-[11px] text-on-surface-variant">
          {host === "modal"
            ? "Tự điền khi tạo GPU ở trên. Đã có máy chủ sẵn thì dán địa chỉ và mật khẩu của nó vào đây."
            : "Dán tên miền là đủ, app tự thêm https://."}
        </span>
      </label>

      <label className="flex flex-col gap-1.5">
        <span className="text-xs font-semibold text-on-surface-variant flex items-center gap-2">
          Mật khẩu worker
          {settings?.worker_key_set && (
            <span className="text-[10px] font-normal text-emerald-400">
              đã lưu ({settings.worker_key_hint}) · để trống = giữ nguyên
            </span>
          )}
        </span>
        <div className="flex gap-2">
          <input
            type={showKey ? "text" : "password"}
            value={key}
            onChange={(e) => setKey(e.target.value)}
            autoComplete="off"
            placeholder={settings?.worker_key_set ? "••••••••" : "MUSIC_WORKER_KEY đã đặt trên máy chủ"}
            className="flex-1 bg-surface-dim border border-white/10 rounded-lg px-3 py-2.5 text-sm text-on-surface font-mono focus:outline-none focus:border-primary"
          />
          <button
            type="button"
            onClick={() => setShowKey((v) => !v)}
            aria-label={showKey ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
            className="w-10 rounded-lg bg-white/5 border border-white/10 text-on-surface-variant hover:text-on-surface flex items-center justify-center cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]">
              {showKey ? "visibility_off" : "visibility"}
            </span>
          </button>
        </div>
        {settings?.worker_key_set && (
          <button
            type="button"
            onClick={clearKey}
            disabled={saving}
            className="self-start text-[11px] text-on-surface-variant hover:text-error cursor-pointer"
          >
            Xóa mật khẩu đã lưu
          </button>
        )}
      </label>

      {result && (
        <div
          className={cn(
            "rounded-xl border px-3 py-2.5 text-xs flex flex-col gap-1",
            result.ok
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
              : "border-error/30 bg-error/10 text-error",
          )}
        >
          <span className="font-semibold">
            {result.ok
              ? `Kết nối tốt · ${result.ready_gpus} GPU sẵn sàng · ${result.latency_ms} ms`
              : result.error}
          </span>
          {result.gpus.length > 0 && (
            <span className="text-on-surface-variant">
              {result.gpus
                .map((g) => `GPU ${g.index}${g.name ? ` (${g.name})` : ""}: ${gpuStateLabel(g.state, g.job_id)}`)
                .join(" · ")}
            </span>
          )}
        </div>
      )}

      <label className="flex flex-col gap-1.5 pt-3 border-t border-white/5">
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
          placeholder={settings?.gemini_key_set ? "Đang dùng key trong file .env" : "AIza..."}
          className="bg-surface-dim border border-white/10 rounded-lg px-3 py-2.5 text-sm text-on-surface font-mono focus:outline-none focus:border-primary"
        />
        <span className="text-[11px] text-on-surface-variant">
          Dùng chung với trang Dịch Video, lưu ngay trên máy này. Không có key vẫn tự nhập lời được.
        </span>
      </label>
      <GeminiBackupKeys />

      <div className="flex flex-wrap gap-2 justify-end">
        <button
          type="button"
          onClick={test}
          disabled={testing || saving}
          className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-sm text-on-surface hover:bg-white/10 flex items-center gap-2 cursor-pointer disabled:opacity-50"
        >
          <span className={cn("material-symbols-outlined text-[18px]", testing && "animate-spin")}>
            {testing ? "progress_activity" : "network_check"}
          </span>
          Thử kết nối
        </button>
        <button
          type="button"
          onClick={save}
          disabled={saving || testing}
          className="px-5 py-2 rounded-xl bg-primary text-black font-semibold text-sm flex items-center gap-2 cursor-pointer disabled:opacity-50"
        >
          <span className="material-symbols-outlined text-[18px]">save</span>
          Lưu máy chủ nhạc
        </button>
      </div>
    </div>
  );
}
