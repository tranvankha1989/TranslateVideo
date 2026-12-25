import { useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { isJobActive } from "@/store/useFilmStore";
import { filmApi } from "../api";
import { SOUNDS } from "../options";
import type { FilmJob, FilmScene, ProofItem } from "../types";
import { Btn, Modal, Progress } from "./ui";

const KINDS: Record<ProofItem["kind"], string> = {
  spelling: "Sai chữ", unclear: "Khó hiểu", name: "Chưa giới thiệu", promise: "Bỏ quên", style: "Lạc văn phong", sound: "Thiếu tiếng",
};

interface ProofDialogProps {
  scenes: FilmScene[];
  /** Kết quả soát lời hiện tại; null là chưa soát hoặc lời đã đổi. */
  items: ProofItem[] | null;
  job?: FilmJob;
  /** Mở từ nút dựng video: soát xong thì dựng luôn. */
  rendering: boolean;
  onCheck: () => Promise<boolean>;
  onApply: (beatIds: string[]) => Promise<boolean>;
  onRender: () => void;
  onClose: () => void;
}

/** Soát lời trước khi dựng: AI chỉ ra chỗ sai kèm câu thay, người dùng chọn nhận câu nào. */
export function ProofDialog({ scenes, items, job, rendering, onCheck, onApply, onRender, onClose }: ProofDialogProps) {
  const [skipped, setSkipped] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const running = !!job && isJobActive(job);
  const failed = !!job && !running && job.status !== "done";
  const found = job?.status === "done" ? items : null;
  const picked = found?.filter((i) => !skipped.includes(i.beat_id)) ?? [];
  const finish = () => {
    onClose();
    if (rendering) onRender();
  };
  const apply = async () => {
    setBusy(true);
    if (!picked.length || (await onApply(picked.map((i) => i.beat_id)))) finish();
    setBusy(false);
  };
  const check = async () => {
    setBusy(true);
    await onCheck();
    setBusy(false);
  };
  const stop = () => job && void filmApi.cancel(job.id).catch((e: Error) => toast.error(e.message));
  const place = (id: string) => scenes.findIndex((s) => s.beats.some((b) => b.id === id)) + 1;

  return (
    <Modal
      title="Soát lời trước khi dựng"
      wide={!!found?.length}
      onClose={onClose}
      footer={
        found ? (
          <>
            {!!found.length && <Btn onClick={onClose}>Để sau</Btn>}
            <Btn tone="primary" icon={rendering ? "movie" : "check"} busy={busy} onClick={() => void apply()}>
              {picked.length ? `Sửa ${picked.length} chỗ${rendering ? " rồi dựng" : ""}` : rendering ? "Dựng video" : "Xong"}
            </Btn>
          </>
        ) : running || busy ? (
          <>
            {running && <Btn icon="stop_circle" onClick={stop}>Dừng soát</Btn>}
            <Btn onClick={onClose}>Đóng</Btn>
          </>
        ) : (
          <>
            {rendering && <Btn onClick={finish}>Dựng luôn, không soát</Btn>}
            <Btn tone="primary" icon="spellcheck" onClick={() => void check()}>{failed ? "Soát lại" : "Soát lời"}</Btn>
          </>
        )
      }
    >
      {found?.length ? (
        <div className="flex flex-col gap-3">
          <p className="text-sm text-on-surface-variant leading-relaxed">Bỏ dấu chọn ở chỗ bạn muốn giữ nguyên. Cảnh đã duyệt vẫn giữ dấu duyệt.</p>
          {found.map((i) => {
            const on = !skipped.includes(i.beat_id);
            return (
              <label key={i.beat_id} className={cn("flex gap-3 rounded-xl border p-4 cursor-pointer transition-colors", on ? "border-primary/40 bg-primary/5" : "border-white/10 bg-white/5")}>
                <input
                  type="checkbox"
                  checked={on}
                  className="size-4 mt-1 shrink-0 accent-primary"
                  onChange={() => setSkipped((list) => (on ? [...list, i.beat_id] : list.filter((x) => x !== i.beat_id)))}
                />
                <span className="flex flex-col gap-2 min-w-0 text-sm leading-relaxed">
                  <span className="text-on-surface-variant">
                    <b className="text-amber-200 font-medium">{KINDS[i.kind]}</b> · Cảnh {place(i.beat_id)} · {i.problem}
                  </span>
                  {i.sound ? (
                    <span className="text-on-surface">Thêm vào khoảng lặng: {SOUNDS[i.sound].toLowerCase()}</span>
                  ) : (
                    <>
                      <span className="text-on-surface-variant line-through decoration-white/30">{i.old}</span>
                      <span className="text-on-surface">{i.text}</span>
                    </>
                  )}
                </span>
              </label>
            );
          })}
        </div>
      ) : found ? (
        <p className="text-sm text-on-surface leading-relaxed">Không thấy chỗ nào sai. Lời thoại sẵn sàng để dựng.</p>
      ) : running ? (
        <div className="flex flex-col gap-3">
          <p className="text-sm text-on-surface">AI đang đọc cả tập, thường mất dưới một phút. Lúc máy chủ Google bận thì lâu nhất khoảng hai phút rưỡi.</p>
          <Progress value={job.progress} />
          <p className="text-sm text-on-surface-variant" aria-live="polite">{job.label}</p>
        </div>
      ) : (
        <p className="text-sm text-on-surface-variant leading-relaxed">
          {failed
            ? job.error || (job.status === "cancelled" ? "Đã dừng soát lời." : "Chưa soát được.")
            : "Lời thoại đã đổi từ lần soát gần nhất. Giọng đọc và phụ đề làm đúng theo từng chữ, nên AI sẽ tìm chữ sai, nhân vật chưa giới thiệu, lời hứa bị bỏ quên và tiếng động còn thiếu."}
        </p>
      )}
    </Modal>
  );
}
