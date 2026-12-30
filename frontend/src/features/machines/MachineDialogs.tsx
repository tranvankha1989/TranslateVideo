import { useState } from "react";
import { toast } from "sonner";
import { Btn, Field, inputClass, Modal } from "@/features/film/components/ui";
import { ModalGpuSetup } from "@/features/music/components/ModalGpuSetup";
import { useTTSStore } from "@/store/useTTSStore";
import { machinesApi, type Machine, type MachinesInfo } from "./api";
import { MACHINES, MOVED } from "./machines";

const COLAB = "https://colab.research.google.com/github/tranvankha1989/VoxCPM-TTS/blob/main/notebooks/OmniVoice_Colab_T4.ipynb";

/** Cài hoặc sửa một máy: địa chỉ và mật khẩu dùng chung cho mọi việc. */
export function MachineDialog({ machine, onClose, onSaved }: { machine: Machine; onClose: () => void; onSaved: (next: MachinesInfo) => Promise<void> }) {
  const { kind } = machine;
  const about = MACHINES[kind];
  const [url, setUrl] = useState(machine.url);
  const [key, setKey] = useState("");
  const [seen, setSeen] = useState(false);
  const [notebook, setNotebook] = useState(machine.notebook_url);
  const [busy, setBusy] = useState(false);

  const save = async (address: string) => {
    setBusy(true);
    try {
      const next = await machinesApi.save(kind, { url: address, key: address ? key.trim() || undefined : "", ...(kind === "kaggle" ? { notebook_url: notebook } : {}) });
      toast.success(next.moved ? MOVED : address ? `Đã lưu máy ${about.name}.` : `Đã gỡ máy ${about.name} khỏi app.`);
      onClose();
      await onSaved(next);
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  };

  const address = (
    <>
      <Field label="Địa chỉ máy" hint="Dán tên miền là đủ.">
        <input className={inputClass} value={url} maxLength={300} spellCheck={false} inputMode="url" placeholder={about.url} onChange={(e) => setUrl(e.target.value)} />
      </Field>
      <Field label="Mật khẩu">
        <span className="flex items-center gap-2">
          <input type={seen ? "text" : "password"} autoComplete="off" spellCheck={false} className={inputClass} value={key} maxLength={200} placeholder={machine.key_set ? "Đã lưu, để trống nếu không đổi" : ""} onChange={(e) => setKey(e.target.value)} />
          <Btn icon={seen ? "visibility_off" : "visibility"} aria-label={seen ? "Che mật khẩu" : "Xem mật khẩu"} disabled={!key} onClick={() => setSeen(!seen)} />
        </span>
        {/\s/.test(key.trim()) && <span className="text-xs text-amber-200">Mật khẩu đang có dấu cách. Bấm hình con mắt để xem có dán nhầm không.</span>}
      </Field>
    </>
  );

  return (
    <Modal
      title={`Máy ${about.name}`}
      onClose={onClose}
      footer={
        <>
          {machine.url && <Btn tone="danger" className="mr-auto" disabled={busy} onClick={() => save("")}>Gỡ khỏi app</Btn>}
          <Btn onClick={onClose}>Đóng</Btn>
          <Btn tone="primary" icon="check" busy={busy} disabled={!url.trim()} onClick={() => save(url.trim())}>Lưu</Btn>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {kind === "kaggle" && (
          <>
            <ol className="text-sm text-on-surface-variant leading-relaxed list-decimal pl-5 flex flex-col gap-1">
              <li>Mở notebook máy chủ trên Kaggle, bấm Run All.</li>
              <li>Chờ nó in ra địa chỉ máy.</li>
              <li>Chép địa chỉ và mật khẩu MUSIC_WORKER_KEY vào đây. Lần sau chỉ cần bật máy.</li>
            </ol>
            {address}
            <Field label="Link notebook (không bắt buộc)" hint="Lưu lại thì có nút Mở Kaggle để bật máy cho nhanh.">
              <input className={inputClass} value={notebook} maxLength={300} spellCheck={false} inputMode="url" placeholder="kaggle.com/code/ten-ban/ten-notebook" onChange={(e) => setNotebook(e.target.value)} />
            </Field>
          </>
        )}
        {kind === "modal" && (
          <>
            <ModalGpuSetup
              forFilm
              onReady={async () => {
                const next = await machinesApi.get();
                onClose();
                await onSaved(next);
              }}
            />
            <details open={!!machine.url}>
              <summary className="cursor-pointer text-sm text-on-surface-variant min-h-10 flex items-center">Đã có máy sẵn: nhập địa chỉ</summary>
              <div className="flex flex-col gap-4 pt-2">{address}</div>
            </details>
          </>
        )}
        {kind === "huggingface" && (
          <>
            {address}
            <TokenField hint="Chỉ cần khi Space của bạn để ở chế độ riêng tư." />
          </>
        )}
      </div>
    </Modal>
  );
}

/** Máy chỉ để đọc giọng: notebook Google Colab hoặc Space Hugging Face, không có mật khẩu. */
export function VoiceMachineDialog({ onClose, onSaved }: { onClose: () => void; onSaved: () => Promise<void> }) {
  const hardware = useTTSStore((s) => s.hardwareConfig);
  const update = useTTSStore((s) => s.updateHardwareSettings);
  const test = useTTSStore((s) => s.testRemoteGpuConnection);
  const [url, setUrl] = useState(hardware.remote_gpu_url || "");
  const [busy, setBusy] = useState(false);

  const save = async (address: string) => {
    setBusy(true);
    const using = hardware.use_remote_gpu && !hardware.remote_gpu_shared;
    const ok = await update({
      use_remote_gpu: address ? hardware.use_remote_gpu : hardware.use_remote_gpu && !using,
      remote_gpu_url: address, remote_gpu_shared: !!hardware.remote_gpu_shared, remote_concurrency: hardware.remote_concurrency || 2,
    });
    if (!ok) {
      toast.error("Chưa lưu được, hãy thử lại.");
      setBusy(false);
      return;
    }
    await onSaved();
    if (address) {
      const got = await test(address);
      if (got.ok) toast.success("Đã lưu, máy đang bật. Chọn máy này ở mục Đọc giọng để dùng.");
      else toast.warning(`Đã lưu, nhưng chưa kết nối được: ${got.error || "máy đang tắt"}`);
    } else toast.success("Đã gỡ máy đọc giọng riêng.");
    onClose();
  };

  return (
    <Modal
      title="Máy đọc giọng riêng"
      onClose={onClose}
      footer={
        <>
          {hardware.remote_gpu_url && <Btn tone="danger" className="mr-auto" disabled={busy} onClick={() => save("")}>Gỡ khỏi app</Btn>}
          <Btn onClick={onClose}>Đóng</Btn>
          <Btn tone="primary" icon="check" busy={busy} disabled={!url.trim()} onClick={() => save(url.trim())}>Lưu</Btn>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        <p className="text-sm text-on-surface-variant leading-relaxed">Dùng khi bạn muốn vừa tạo nhạc vừa đọc giọng cùng lúc. Đã có Kaggle hoặc Modal thì không cần máy này.</p>
        <Field label="Địa chỉ máy" hint="Link Hugging Face Space, hoặc địa chỉ mà notebook Colab in ra.">
          <input className={inputClass} value={url} maxLength={300} spellCheck={false} inputMode="url" onChange={(e) => setUrl(e.target.value)} />
        </Field>
        <a href={COLAB} target="_blank" rel="noreferrer" className="text-sm text-primary hover:underline self-start">Mở notebook Google Colab</a>
        <TokenField hint="Có token thì Hugging Face tính theo hạn mức tài khoản của bạn, được nhiều phút hơn. Tạo miễn phí ở huggingface.co/settings/tokens, chọn quyền Read." />
      </div>
    </Modal>
  );
}

function TokenField({ hint }: { hint: string }) {
  const hardware = useTTSStore((s) => s.hardwareConfig);
  const update = useTTSStore((s) => s.updateHardwareSettings);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);

  const save = async (hf_token: string) => {
    setBusy(true);
    try {
      if (hf_token) {
        const got = await machinesApi.checkToken(hf_token);
        if (!got.ok) throw new Error(got.error || "Token không dùng được.");
      }
      const ok = await update({
        use_remote_gpu: hardware.use_remote_gpu, remote_gpu_url: hardware.remote_gpu_url || "", remote_gpu_shared: !!hardware.remote_gpu_shared,
        remote_concurrency: hardware.remote_concurrency || 2, hf_token,
      });
      if (!ok) throw new Error("Chưa lưu được, hãy thử lại.");
      setToken("");
      toast.success(hf_token ? "Token dùng được, đã lưu." : "Đã xoá token.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-wrap items-start gap-2 pt-4 border-t border-white/10">
      <div className="flex-1 min-w-56">
        <Field label="Hugging Face Token" hint={hint}>
          <input type="password" autoComplete="off" className={inputClass} value={token} placeholder={hardware.hf_token_set ? `Đã lưu (${hardware.hf_token_hint})` : "hf_..."} onChange={(e) => setToken(e.target.value)} />
        </Field>
      </div>
      <Btn className="mt-5" busy={busy} disabled={!token.trim()} onClick={() => save(token.trim())}>Lưu token</Btn>
      {hardware.hf_token_set && <Btn className="mt-5" tone="danger" disabled={busy} onClick={() => save("")}>Xoá</Btn>}
    </div>
  );
}
