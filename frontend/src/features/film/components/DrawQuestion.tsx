import { useState } from "react";
import { toast } from "sonner";
import { useFilmStore } from "@/store/useFilmStore";
import { filmApi } from "../api";
import { Btn, Icon, Modal } from "./ui";

const NAMES: Record<string, string> = { kaggle: "Kaggle", modal: "Modal", local: "Máy của bạn" };

/** Kaggle và Modal đều không kết nối được: app dừng lại, để người dùng chọn có vẽ trên máy mình không. */
export function DrawQuestion() {
  const job = useFilmStore((s) => s.jobs.find((j) => j.status === "running" && j.ask));
  const refresh = useFilmStore((s) => s.refresh);
  const [busy, setBusy] = useState(false);
  const [hidden, setHidden] = useState("");
  if (!job?.ask) return null;
  if (hidden === job.id) {
    return <Btn tone="primary" icon="cloud_off" className="fixed bottom-20 md:bottom-6 left-1/2 -translate-x-1/2 z-40 shadow-lg" onClick={() => setHidden("")}>Máy vẽ đang chờ bạn chọn</Btn>;
  }
  const { tried, local } = job.ask;

  const answer = async (choice: "local" | "retry" | "stop") => {
    setBusy(true);
    try {
      await filmApi.answerJob(job.id, choice);
      await refresh();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title="Chưa kết nối được máy vẽ"
      onClose={() => setHidden(job.id)}
      footer={
        <>
          <Btn tone="ghost" disabled={busy} onClick={() => answer("stop")}>Dừng vẽ</Btn>
          <Btn icon="refresh" disabled={busy} onClick={() => answer("retry")}>Thử kết nối lại</Btn>
          <Btn tone="primary" icon="computer" busy={busy} disabled={!local.ok} onClick={() => answer("local")}>Vẽ trên máy này</Btn>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        <ul className="flex flex-col gap-2">
          {tried.map((t) => (
            <li key={t.host} className="flex items-start gap-2 text-sm text-on-surface">
              <Icon name="cloud_off" className="text-red-300" />
              <span className="min-w-0"><strong className="font-semibold">{NAMES[t.host] ?? t.host}:</strong> {t.reason}</span>
            </li>
          ))}
        </ul>
        <p className="text-sm text-on-surface-variant leading-relaxed">
          Bật lại máy Kaggle rồi bấm Thử kết nối lại, hoặc cho app vẽ ngay trên máy này. Hình đã vẽ xong vẫn được giữ.
        </p>
        <p className="text-sm text-on-surface-variant leading-relaxed">
          {local.ok
            ? `Vẽ trên máy này miễn phí nhưng chậm, khoảng ${Math.round(local.seconds / 10) * 10} giây một hình, và máy sẽ nặng hơn trong lúc vẽ.${local.installed ? "" : ` Lần đầu phải tải ${String(local.download_gb).replace(".", ",")} GB.`}`
            : `Máy này chưa vẽ được: ${local.reason}`}
        </p>
      </div>
    </Modal>
  );
}
