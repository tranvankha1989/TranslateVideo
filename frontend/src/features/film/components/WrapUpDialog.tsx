import { useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import { CONDITIONS, conditionOf } from "../options";
import type { EpisodeView, Known, WrapUp } from "../types";
import { Btn, Field, inputClass, Modal, Select } from "./ui";

const STATES = Object.entries(CONDITIONS).map(([value, label]) => ({ value, label }));

interface WrapUpDialogProps {
  view: EpisodeView;
  proposal: WrapUp;
  onClose: () => void;
  onSaved: () => void;
}

/** Chốt tập: người dùng xem và sửa phần ghi nhớ trước khi lưu cho tập sau. */
export function WrapUpDialog({ view, proposal, onClose, onSaved }: WrapUpDialogProps) {
  const { project, episode } = view;
  const [summary, setSummary] = useState(proposal.summary);
  const [threads, setThreads] = useState(proposal.threads.join("\n"));
  const [status, setStatus] = useState<Record<string, string>>(Object.fromEntries(proposal.characters.map((c) => [c.id, c.status])));
  const [condition, setCondition] = useState<Record<string, Known>>(Object.fromEntries(proposal.characters.map((c) => [c.id, conditionOf(c)])));
  const [busy, setBusy] = useState(false);

  const save = async () => {
    setBusy(true);
    try {
      await filmApi.updateEpisode(project.id, episode.id, { summary });
      await filmApi.update(project.id, { threads: threads.split("\n").map((t) => t.trim()).filter(Boolean).slice(0, 30) });
      for (const c of project.characters) {
        const next = status[c.id];
        if (next !== undefined && (next !== c.status || condition[c.id] !== c.condition)) {
          await filmApi.saveCharacter(project.id, { ...c, status: next, condition: condition[c.id] });
        }
      }
      toast.success("Đã ghi nhớ cho tập sau.");
      onSaved();
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <Modal
      title={`Chốt tập ${view.number}`}
      onClose={onClose}
      footer={<><Btn onClick={onClose}>Để sau</Btn><Btn tone="primary" icon="check" busy={busy} onClick={save}>Lưu cho tập sau</Btn></>}
    >
      <div className="flex flex-col gap-4">
        <p className="text-sm text-on-surface-variant leading-relaxed">AI đề xuất các ghi nhớ dưới đây để tập sau không bị sai. Bạn sửa chỗ nào chưa đúng rồi lưu.</p>
        <Field label="Tóm tắt tập này"><textarea rows={4} maxLength={1500} className={inputClass} value={summary} onChange={(e) => setSummary(e.target.value)} /></Field>
        {project.characters.filter((c) => c.id in status).map((c) => (
          <div key={c.id} className="grid grid-cols-1 sm:grid-cols-[1fr_10rem] gap-2">
            <Field label={`${c.name} bây giờ`}>
              <input className={inputClass} maxLength={400} value={status[c.id]} onChange={(e) => setStatus((s) => ({ ...s, [c.id]: e.target.value }))} />
            </Field>
            <Field label="Trạng thái">
              <Select value={condition[c.id]} options={STATES} onChange={(v) => setCondition((s) => ({ ...s, [c.id]: v as Known }))} />
            </Field>
          </div>
        ))}
        <Field label="Chuyện còn dang dở (mỗi dòng một chuyện)"><textarea rows={4} className={inputClass} value={threads} onChange={(e) => setThreads(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}
