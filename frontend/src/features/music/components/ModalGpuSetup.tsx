import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { musicApi } from "../api";
import type { ModalGpu, ModalSetupStatus } from "../types";
import { formatDuration } from "../utils";

interface ModalGpuSetupProps {
  /** Gọi khi máy chủ tạo xong và backend đã lưu địa chỉ + mật khẩu. */
  onReady: () => Promise<void>;
  /** Cài từ trang Làm phim: máy tạo nhạc đang chọn giữ nguyên. */
  forFilm?: boolean;
}

const NAME_RULE = /^[a-z][a-z0-9-]{1,28}[a-z0-9]$/;
const PASSWORD_RULE = /^[A-Za-z0-9_-]{12,64}$/;
const POLL_MS = 1500;

function randomPassword(): string {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";
  return Array.from(crypto.getRandomValues(new Uint32Array(24)), (n) => chars[n % chars.length]).join("");
}

async function copyText(text: string, label: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast.success(`Đã sao chép ${label}.`);
  } catch {
    toast.error("Không sao chép được, hãy bôi đen rồi nhấn Ctrl+C.");
  }
}

const inputClass =
  "w-full min-w-0 bg-surface-dim border border-white/10 rounded-lg px-3 py-2.5 text-sm text-on-surface font-mono focus:outline-none focus:border-primary disabled:opacity-60";
const smallButton =
  "px-3 py-2 rounded-lg bg-white/5 border border-white/10 text-xs text-on-surface hover:bg-white/10 cursor-pointer disabled:opacity-50";

export function ModalGpuSetup({ onReady, forFilm = false }: ModalGpuSetupProps) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("yue2-music-worker");
  const [password, setPassword] = useState("");
  const [gpu, setGpu] = useState<ModalGpu>("T4");
  const [status, setStatus] = useState<ModalSetupStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const onReadyRef = useRef(onReady);
  useEffect(() => {
    onReadyRef.current = onReady;
  });

  const running = status?.state === "running";

  // Mở lại hộp thoại giữa chừng vẫn thấy tiến độ, vì việc tạo chạy ở backend
  useEffect(() => {
    musicApi
      .modalSetup()
      .then((s) => {
        setStatus(s);
        if (s.state === "running") setOpen(true);
      })
      .catch(() => undefined); // backend chưa chạy: phần cài đặt bên ngoài đã báo lỗi
  }, []);

  useEffect(() => {
    if (!running) return;
    const timer = setInterval(async () => {
      try {
        const next = await musicApi.modalSetup();
        setStatus(next);
        if (next.state === "done") {
          await onReadyRef.current();
          toast.success("Đã tạo xong máy chủ trên Modal.");
        } else if (next.state === "error") {
          toast.error(next.error || "Chưa tạo được máy chủ.");
        }
      } catch {
        /* mất một nhịp hỏi: lần sau hỏi lại */
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [running]);

  const act = async (call: () => Promise<ModalSetupStatus>) => {
    setBusy(true);
    try {
      setStatus(await call());
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const start = () => {
    if (!NAME_RULE.test(name)) {
      toast.error("Tên GPU chỉ gồm chữ thường không dấu, số và dấu gạch ngang (3 đến 30 ký tự).");
      return;
    }
    if (!PASSWORD_RULE.test(password)) {
      toast.error("Mật khẩu cần từ 12 ký tự, chỉ gồm chữ không dấu, số, dấu - hoặc _.");
      return;
    }
    void act(() => musicApi.startModalSetup(name, password, gpu, forFilm));
  };

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="rounded-xl border border-primary/30 bg-primary/10 px-4 py-3 text-left flex items-center gap-3 hover:bg-primary/15 cursor-pointer"
      >
        <span className="material-symbols-outlined text-primary">add_circle</span>
        <span className="flex flex-col">
          <span className="text-sm font-semibold text-on-surface">Tạo GPU trên Modal</span>
          <span className="text-xs text-on-surface-variant">
            Chưa có máy chủ, hoặc quên mật khẩu: app tự cài và tự điền địa chỉ, không phải gõ lệnh.
          </span>
        </span>
      </button>
    );
  }

  return (
    <section className="rounded-xl border border-primary/30 bg-primary/5 p-4 flex flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h4 className="text-sm font-semibold text-on-surface">Tạo GPU trên Modal</h4>
          <p className="text-xs text-on-surface-variant mt-0.5 leading-relaxed">
            Cần tài khoản{" "}
            <a href="https://modal.com/signup" target="_blank" rel="noreferrer" className="text-primary hover:underline">
              modal.com
            </a>
            . Nếu cần thêm thẻ thanh toán, hãy tự thêm trên web Modal: app này không hỏi và không lưu thông tin thẻ. Modal
            tính tiền theo thời gian máy chạy, máy tự tắt sau 5 phút không dùng.
          </p>
        </div>
        {!running && (
          <button type="button" onClick={() => setOpen(false)} className={smallButton}>
            Thu gọn
          </button>
        )}
      </div>

      {status?.account && (
        <div className="flex items-center justify-between gap-2 text-xs text-on-surface-variant">
          <span>
            Tài khoản Modal: <b className="text-on-surface">{status.account}</b>
          </span>
          {!running && (
            <button
              type="button"
              disabled={busy}
              onClick={() => act(musicApi.modalLogout)}
              className="text-primary hover:underline cursor-pointer disabled:opacity-50"
            >
              Đổi tài khoản
            </button>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-[2fr_1fr] gap-3">
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold text-on-surface-variant">Tên GPU</span>
          <input
            type="text"
            spellCheck={false}
            value={name}
            disabled={running}
            onChange={(e) => setName(e.target.value.toLowerCase().replace(/\s+/g, "-"))}
            className={inputClass}
          />
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold text-on-surface-variant">Loại GPU</span>
          <select
            value={gpu}
            disabled={running}
            onChange={(e) => setGpu(e.target.value as ModalGpu)}
            className={inputClass}
          >
            <option value="T4">T4 (nên dùng)</option>
            <option value="L4">L4 (chưa thử)</option>
          </select>
        </label>
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="modal-gpu-password" className="text-xs font-semibold text-on-surface-variant">
          Mật khẩu mới cho máy chủ
        </label>
        <div className="flex gap-2">
          <input
            id="modal-gpu-password"
            type="text"
            spellCheck={false}
            autoComplete="off"
            value={password}
            disabled={running}
            onChange={(e) => setPassword(e.target.value.trim())}
            placeholder="Từ 12 ký tự, không dấu"
            className={inputClass}
          />
          <button
            type="button"
            disabled={running}
            onClick={() => setPassword(randomPassword())}
            className={cn(smallButton, "shrink-0")}
          >
            Tạo giúp tôi
          </button>
          <button
            type="button"
            disabled={!password}
            onClick={() => copyText(password, "mật khẩu")}
            className={cn(smallButton, "shrink-0")}
          >
            Sao chép
          </button>
        </div>
        <span className="text-[11px] text-on-surface-variant">
          Hãy cất mật khẩu này lại: Modal không cho xem lại, máy khác muốn dùng chung GPU phải nhập đúng nó. Nếu tên GPU
          đã có trên tài khoản, mật khẩu cũ sẽ bị thay.
        </span>
      </div>

      {status && status.state !== "idle" && (
        <ol className="flex flex-col gap-1.5" aria-live="polite">
          {status.steps.map((label, i) => {
            const done = i < status.step;
            const current = i === status.step && status.state !== "done";
            const failed = current && !running;
            return (
              <li
                key={label}
                className={cn(
                  "flex items-center gap-2 text-xs",
                  done ? "text-emerald-400" : failed ? "text-error" : current ? "text-on-surface" : "text-on-surface-variant/60",
                )}
              >
                <span className={cn("material-symbols-outlined text-[18px]", current && running && "animate-spin")}>
                  {done ? "check_circle" : failed ? "error" : current ? "progress_activity" : "radio_button_unchecked"}
                </span>
                {label}
                {current && running && (
                  <span className="text-on-surface-variant">· {formatDuration(status.elapsed_seconds)}</span>
                )}
              </li>
            );
          })}
        </ol>
      )}

      {running && status?.detail && (
        <p className="text-[11px] text-on-surface-variant break-words">{status.detail}</p>
      )}
      {running && status?.login_url && (
        <div className="rounded-lg border border-white/10 bg-surface-dim px-3 py-2.5 text-xs text-on-surface flex flex-col gap-1">
          <span>
            Trình duyệt chưa mở?{" "}
            <a href={status.login_url} target="_blank" rel="noreferrer" className="text-primary hover:underline">
              Mở trang đăng nhập Modal
            </a>
          </span>
          {status.login_code && (
            <span>
              Mã xác nhận: <b className="font-mono">{status.login_code}</b>
            </span>
          )}
        </div>
      )}
      {status?.state === "error" && <p className="text-xs text-error break-words">{status.error}</p>}
      {status?.state === "cancelled" && <p className="text-xs text-on-surface-variant">Đã hủy.</p>}
      {status?.state === "done" && status.worker_url && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2.5 text-xs text-emerald-300 flex flex-col gap-2">
          <span className="font-semibold">Đã tạo xong, địa chỉ và mật khẩu đã lưu vào app này.</span>
          <span className="font-mono break-all">{status.worker_url}</span>
          <button
            type="button"
            onClick={() => copyText(status.worker_url ?? "", "địa chỉ")}
            className={cn(smallButton, "self-start")}
          >
            Sao chép địa chỉ
          </button>
        </div>
      )}

      <div className="flex justify-end">
        {running ? (
          <button type="button" disabled={busy} onClick={() => act(musicApi.cancelModalSetup)} className={smallButton}>
            Hủy
          </button>
        ) : (
          <button
            type="button"
            disabled={busy}
            onClick={start}
            className="px-5 py-2 rounded-xl bg-primary text-black font-semibold text-sm flex items-center gap-2 cursor-pointer disabled:opacity-50"
          >
            <span className="material-symbols-outlined text-[18px]">rocket_launch</span>
            {status?.state === "error" ? "Thử lại" : status?.state === "done" ? "Tạo lại" : "Tạo GPU"}
          </button>
        )}
      </div>
    </section>
  );
}
