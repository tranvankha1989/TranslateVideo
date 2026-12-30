import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { ModalGpuSetup } from "@/features/music/components/ModalGpuSetup";
import { isJobActive, useFilmStore } from "@/store/useFilmStore";
import { filmApi } from "../api";
import type { DrawHost, DrawMachinesInfo, DrawSample, FilmOverview } from "../types";
import { Btn, Field, Icon, inputClass, Modal, Select } from "./ui";

const STATE: Record<DrawHost["state"], { text: string; icon: string; tone: string }> = {
  ready: { text: "Sẵn sàng", icon: "check_circle", tone: "text-emerald-300" },
  installing: { text: "Đang cài phần vẽ, đợi vài phút", icon: "hourglass_top", tone: "text-amber-300" },
  standby: { text: "Đã có địa chỉ, app gọi khi cần", icon: "bedtime", tone: "text-on-surface-variant" },
  off: { text: "Chưa kết nối được", icon: "cloud_off", tone: "text-red-300" },
  none: { text: "Chưa cài", icon: "add_circle", tone: "text-on-surface-variant" },
};
const PLACE: Record<string, string> = { kaggle: "Kaggle", modal: "Modal", local: "máy của bạn" };

/** Các máy vẽ theo thứ tự app gọi: xem máy nào dùng được, cài thêm hoặc sửa. Dùng ở trang phim và trang Cài đặt. */
export function DrawHosts() {
  const [info, setInfo] = useState<DrawMachinesInfo | null>(null);
  const [checking, setChecking] = useState(false);
  const [editing, setEditing] = useState<DrawHost | null>(null);

  const load = useCallback(async () => {
    setChecking(true);
    try {
      setInfo(await filmApi.drawMachines());
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setChecking(false);
    }
  }, []);
  useEffect(() => {
    filmApi.drawMachines().then(setInfo).catch(() => undefined);
  }, []);

  return (
    <div className="flex flex-col gap-3">
        <ol className="flex flex-col gap-2">
          {(info?.hosts ?? []).map((h, i) => {
            const s = STATE[h.state];
            return (
              <li key={h.host} className="glass-card rounded-xl border border-white/5 p-4 flex items-center gap-4">
                <span className="text-sm text-on-surface-variant">{i + 1}</span>
                <div className="flex-1 min-w-0">
                  <h3 className="font-semibold text-on-surface">{h.label}</h3>
                  <p className={`text-sm flex items-center gap-1 ${s.tone}`}><Icon name={s.icon} className="text-base" />{h.reason ? `${s.text}: ${h.reason}` : s.text}</p>
                </div>
                <Btn onClick={() => setEditing(h)}>{h.state === "none" ? "Cài đặt" : h.host === "modal" && h.reason.includes("cài lại") ? "Cài lại" : "Sửa"}</Btn>
              </li>
            );
          })}
          <li className="glass-card rounded-xl border border-white/5 p-4 flex items-center gap-4">
            <span className="text-sm text-on-surface-variant">3</span>
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-on-surface">Máy của bạn</h3>
              <p className="text-sm text-on-surface-variant">
                {!info ? "Đang xem…" : !info.local.ok ? info.local.reason : info.local.installed ? "Đã cài. Chỉ dùng khi bạn đồng ý." : `Dùng được, lần đầu tải ${String(info.local.download_gb).replace(".", ",")} GB. Chỉ dùng khi bạn đồng ý.`}
              </p>
            </div>
          </li>
        </ol>

      <Btn icon="refresh" className="self-start" busy={checking} onClick={load}>Kiểm tra lại</Btn>
      {editing && <EditMachine host={editing} onClose={() => setEditing(null)} onSaved={load} />}
    </div>
  );
}

/** Máy vẽ khung hình: xem máy nào dùng được, cài thêm, và vẽ thử một hình. */
export function DrawMachines({ film }: { film: FilmOverview }) {
  const drawable = film.characters.filter((c) => c.look.body_image);
  const [picked, setPicked] = useState("");
  const who = drawable.find((c) => c.id === picked) ?? drawable[0];
  const track = useFilmStore((s) => s.track);
  const job = useFilmStore((s) => s.jobs.filter((j) => j.kind === "draw" && j.project_id === film.id).at(-1));
  const drawing = !!job && isJobActive(job);
  const sample = job?.status === "done" ? (job.result as DrawSample | null) : null;

  const draw = async () => {
    try {
      track(await filmApi.drawSample(film.id, who.id));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <section className="flex flex-col gap-4">
      <h2 className="text-lg font-semibold text-on-surface">Máy vẽ khung hình</h2>
      <p className="text-sm text-on-surface-variant leading-relaxed">App gọi Kaggle trước, không được thì sang Modal. Cả hai không được thì app hỏi bạn có muốn vẽ trên máy này không.</p>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        <DrawHosts />
        <div className="glass-card rounded-xl border border-white/5 p-4 flex flex-col gap-4">
          {who ? (
            <div className="flex flex-wrap items-end gap-2">
              <div className="flex-1 min-w-40">
                <Field label="Vẽ thử một hình của"><Select value={who.id} options={drawable.map((c) => ({ value: c.id, label: c.name }))} onChange={setPicked} disabled={drawing} /></Field>
              </div>
              {drawing ? <Btn icon="stop" onClick={() => filmApi.cancel(job.id)}>Dừng</Btn> : <Btn tone="primary" icon="brush" onClick={draw}>Vẽ thử</Btn>}
            </div>
          ) : (
            <p className="text-sm text-on-surface-variant">Thêm hình toàn thân cho một nhân vật thì mới vẽ thử được.</p>
          )}
          {drawing && <p className="text-sm text-on-surface-variant" role="status">{job.label}…</p>}
          {job?.status === "error" && <p className="text-sm text-red-300">{job.error}</p>}
          {sample && (
            <figure className="flex flex-col gap-2">
              <img src={sample.url} alt="Hình AI vừa vẽ thử" className="w-full max-w-md rounded-lg" />
              <figcaption className="text-sm text-on-surface-variant">Vẽ trên {PLACE[sample.host] ?? sample.host}, hết {sample.seconds} giây.</figcaption>
            </figure>
          )}
        </div>
      </div>
    </section>
  );
}

function EditMachine({ host, onClose, onSaved }: { host: DrawHost; onClose: () => void; onSaved: () => Promise<void> }) {
  const [url, setUrl] = useState(host.url);
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await filmApi.setDrawMachine(host.host, url, key || undefined);
      await onSaved();
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  };
  const kaggle = host.host === "kaggle";
  return (
    <Modal title={`Máy vẽ trên ${host.label}`} onClose={onClose} footer={<><Btn onClick={onClose}>Đóng</Btn><Btn tone="primary" icon="check" busy={busy} disabled={!url.trim()} onClick={save}>Lưu</Btn></>}>
      <div className="flex flex-col gap-4">
        <p className="text-sm text-on-surface-variant leading-relaxed">
          {kaggle ? "Chạy notebook máy chủ trên Kaggle, chờ nó in ra địa chỉ, rồi chép địa chỉ và mật khẩu vào đây. Phần tạo nhạc đang dùng máy khác vẫn giữ nguyên." : "Bấm tạo máy, app tự cài và tự điền hai ô bên dưới. Modal tính tiền theo thời gian máy chạy."}
        </p>
        {!kaggle && <ModalGpuSetup forFilm onReady={async () => { await onSaved(); onClose(); }} />}
        <Field label="Địa chỉ máy"><input className={inputClass} value={url} maxLength={300} placeholder={kaggle ? "ten-cua-ban.ngrok-free.dev" : "ten-ban--yue2-music-worker-serve.modal.run"} onChange={(e) => setUrl(e.target.value)} /></Field>
        <Field label="Mật khẩu"><input type="password" autoComplete="off" className={inputClass} value={key} maxLength={200} placeholder={host.key_set ? "Đã lưu, để trống nếu không đổi" : ""} onChange={(e) => setKey(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}
