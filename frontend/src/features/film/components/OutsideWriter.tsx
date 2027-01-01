import { useEffect, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useDraft } from "@/hooks/useDraft";
import { filmApi } from "../api";
import { BEATS, CONDITIONS, formatSeconds } from "../options";
import type { EpisodeView, PastEpisode, ScriptDraft } from "../types";
import { UnpaintedList } from "./FilmScenery";
import { Btn, Check, Icon, inputClass, Modal } from "./ui";

interface OutsideWriterProps {
  view: EpisodeView;
  idea: string;
  minutes: number;
  /** Lưu kịch bản đã đọc vào tập. */
  onUse: (draft: ScriptDraft) => Promise<boolean>;
  /** Chữ không theo mẫu: để làm kịch bản gốc cho AI trong app chuyển thành phân cảnh. */
  onAsSource: (text: string) => Promise<void>;
}

/** Nhờ AI bên ngoài viết: chép câu lệnh kèm mẫu → dán câu trả lời → xem lại → dùng. */
export function OutsideWriter({ view, idea, minutes, onUse, onAsSource }: OutsideWriterProps) {
  const { project, episode } = view;
  const [past, setPast] = useState<PastEpisode[]>([]);
  const [revise, setRevise] = useState(false);
  const [text, setText] = useDraft(`film_paste_${episode.id}`);
  const [busy, setBusy] = useState<"" | "copy" | "read">("");
  const [draft, setDraft] = useState<ScriptDraft | null>(null);
  const [odd, setOdd] = useState(false);

  useEffect(() => {
    if (view.number > 1) filmApi.scriptForm(project.id, episode.id, { idea: "", minutes: 2, revise: false }).then((r) => setPast(r.past)).catch(() => undefined);
  }, [project.id, episode.id, view.number]);

  const copy = async () => {
    setBusy("copy");
    try {
      await navigator.clipboard.writeText((await filmApi.scriptForm(project.id, episode.id, { idea, minutes, revise })).text);
      toast.success("Đã chép. Dán vào ChatGPT, Gemini hoặc AI bạn quen dùng.");
    } catch (e) {
      toast.error((e as Error).message || "Không chép được. Hãy thử lại.");
    } finally {
      setBusy("");
    }
  };

  const read = async () => {
    setBusy("read");
    try {
      const found = await filmApi.readScript(project.id, episode.id, text, minutes);
      setOdd(!found.scenes.length);
      if (found.scenes.length) setDraft(found);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const remember = async (e: PastEpisode, summary: string) => {
    if (summary === (e.summary || e.guess)) return;
    try {
      await filmApi.updateEpisode(project.id, e.id, { summary });
      setPast((list) => list.map((x) => (x.id === e.id ? { ...x, summary } : x)));
      toast.success(`Đã lưu tóm tắt tập ${e.number}.`);
    } catch (err) {
      toast.error((err as Error).message);
    }
  };

  return (
    <div className="flex flex-col gap-6">
      {!!past.length && (
        <details className="rounded-xl border border-white/10 p-4">
          <summary className="cursor-pointer text-sm text-on-surface">
            Chuyện các tập trước, app tự chép kèm để phim liền mạch
            {past.some((e) => !e.summary) && <span className="text-amber-200"> (có tập chưa có tóm tắt, nên xem lại)</span>}
          </summary>
          <div className="mt-4 flex flex-col gap-4">
            {past.map((e) => (
              <label key={e.id} className="flex flex-col gap-1">
                <span className="text-xs font-medium text-on-surface-variant">
                  Tập {e.number}{e.title && `: ${e.title}`}{!e.summary && <span className="text-amber-200"> – app ghép tạm từ các cảnh, bạn sửa lại cho gọn</span>}
                </span>
                <textarea rows={3} maxLength={1500} defaultValue={e.summary || e.guess} className={cn(inputClass, "resize-y leading-relaxed")} onBlur={(ev) => void remember(e, ev.target.value.trim())} />
              </label>
            ))}
            <p className="text-xs text-on-surface-variant">Kèm theo còn có tình trạng, vũ khí từng người, chuyện còn dang dở và cảnh cuối của tập trước.</p>
          </div>
        </details>
      )}

      <div className="flex flex-col items-start gap-2">
        <p className="text-sm text-on-surface max-w-prose leading-relaxed"><b>1.</b> Chép câu lệnh rồi dán vào ChatGPT, Gemini hoặc AI khác. Trong đó có sẵn nhân vật, tính cách, chuyện đã qua và mẫu kịch bản.</p>
        {!!episode.scenes.length && <Check checked={revise} onChange={setRevise}>Kèm kịch bản hiện tại để AI sửa lại, không viết mới</Check>}
        <Btn tone={text.trim() ? "soft" : "primary"} icon="content_copy" busy={busy === "copy"} onClick={() => void copy()}>Chép câu lệnh cho AI</Btn>
      </div>

      <div className="flex flex-col items-start gap-2">
        <label className="flex w-full flex-col gap-2 text-sm text-on-surface">
          <span><b>2.</b> Chép toàn bộ câu trả lời của AI, dán vào đây.</span>
          <textarea
            rows={10}
            value={text}
            maxLength={200000}
            className={cn(inputClass, "resize-y leading-relaxed")}
            placeholder={"TÊN TẬP: Gió trên đỉnh Lạc Nhật\n\nBỐI CẢNH:\nNƠI 1: Rừng trúc sau núi\n...\n\nCẢNH 1: Cuộc hẹn\nNơi chốn: rừng trúc\nKhông khí: gió thổi, lá bay\nNgữ cảnh: gió lùa qua rừng trúc, tóc bay phấp phới\nKể: Mười năm rồi, chàng mới quay lại nơi này.\n[Vào] Tiểu Lôi, khinh công, bên trái\nTiểu Lôi (buồn): Sư phụ, con về rồi."}
            onChange={(e) => { setText(e.target.value); setOdd(false); }}
          />
        </label>
        <Btn tone={text.trim() ? "primary" : "soft"} icon="description" busy={busy === "read"} disabled={!text.trim()} onClick={() => void read()}>Đọc kịch bản</Btn>
        {odd && (
          <div className="flex flex-col items-start gap-3 rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm text-amber-100 leading-relaxed">
            <p className="max-w-prose">Chữ này không theo mẫu nên app chưa chia được thành khung. Bạn nhắn AI kia "trả lời lại đúng mẫu", hoặc giữ làm kịch bản gốc để AI trong app chuyển giúp (cần Gemini API Key).</p>
            <Btn icon="auto_awesome" onClick={() => void onAsSource(text)}>Dùng làm kịch bản gốc</Btn>
          </div>
        )}
      </div>

      {draft && <Review view={view} draft={draft} onClose={() => setDraft(null)} onUse={onUse} />}
    </div>
  );
}

function Review({ view, draft, onClose, onUse }: { view: EpisodeView; draft: ScriptDraft; onClose: () => void; onUse: OutsideWriterProps["onUse"] }) {
  const { project, episode } = view;
  const [keep, setKeep] = useState(true);
  const [busy, setBusy] = useState(false);
  const name = (id: string | null) => project.characters.find((c) => c.id === id)?.name ?? "";
  const frames = draft.scenes.reduce((n, s) => n + s.beats.length, 0);
  const memory = draft.memory;

  const copyFix = async () => {
    const list = draft.problems.map((x, i) => `${i + 1}. ${x}`).join("\n");
    try {
      await navigator.clipboard.writeText(`Sửa kịch bản vừa viết theo các góp ý sau. Phần không bị góp ý thì giữ nguyên từng chữ. Trả về TRỌN kịch bản đúng mẫu cũ, không giải thích.\n\n${list}`);
      toast.success("Đã chép. Dán vào cuộc trò chuyện với AI đã viết kịch bản.");
    } catch {
      toast.error("Không chép được. Hãy thử lại.");
    }
  };

  const use = async () => {
    setBusy(true);
    if (await onUse({ ...draft, memory: keep ? memory : null })) onClose();
    else setBusy(false);
  };

  return (
    <Modal
      wide
      title={draft.title || "Kịch bản đọc được"}
      onClose={onClose}
      footer={<><Btn onClick={onClose}>Quay lại</Btn><Btn tone="primary" icon="check" busy={busy} onClick={() => void use()}>{episode.scenes.length ? "Thay kịch bản cũ" : "Dùng kịch bản này"}</Btn></>}
    >
      <div className="flex flex-col gap-6">
        <p className="text-sm text-on-surface">{draft.scenes.length} cảnh, {frames} khung, dài khoảng {formatSeconds(draft.seconds)}.</p>
        {!!episode.scenes.length && <p className="text-sm text-amber-200">Tập này đang có kịch bản. Bấm Thay kịch bản cũ thì bản hiện tại mất; cảnh nào giống hệt thì vẫn giữ hình và dấu duyệt.</p>}
        {!!draft.unpainted.length && (
          <div className="flex flex-col gap-2 rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm leading-relaxed text-amber-100">
            <p className="font-medium">Kịch bản này có {draft.unpainted.length} nơi cần vẽ tranh:</p>
            <UnpaintedList places={draft.unpainted} />
            <p className="max-w-prose text-xs opacity-80">Dùng kịch bản xong, bấm Thêm tranh để chép câu lệnh cho Gemini vẽ và thả tranh vào.</p>
          </div>
        )}
        {!!draft.problems.length && (
          <div className="flex flex-col items-start gap-3 rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm text-amber-100">
            <p className="font-medium">App góp ý {draft.problems.length} chỗ, không bắt buộc sửa, bạn vẫn dùng được kịch bản này:</p>
            <ul className="flex max-h-60 w-full list-disc flex-col gap-2 overflow-y-auto pl-4 leading-relaxed">{draft.problems.map((x, i) => <li key={i}>{x}</li>)}</ul>
            <Btn icon="content_copy" onClick={() => void copyFix()}>Chép yêu cầu sửa cho AI</Btn>
            <p className="max-w-prose text-xs leading-relaxed opacity-80">Dán vào đúng cuộc trò chuyện với AI đã viết kịch bản, rồi dán câu trả lời mới vào đây. Thấy không cần sửa thì cứ dùng luôn.</p>
          </div>
        )}
        {!!draft.notes.length && (
          <div className="rounded-lg border border-white/10 bg-white/5 p-4 text-xs leading-relaxed text-on-surface-variant">
            <p className="font-medium text-on-surface">App tự hiểu {draft.notes.length} chỗ, bạn xem có đúng ý không:</p>
            <ul className="mt-2 flex flex-col gap-1">{draft.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
          </div>
        )}
        {!!draft.skipped.length && (
          <div className="flex flex-col gap-2 rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm text-amber-100">
            <p className="font-medium">{draft.skipped.length} dòng app chưa hiểu nên bỏ qua hoặc dùng mặc định:</p>
            <ul className="flex max-h-48 flex-col gap-1 overflow-y-auto text-xs leading-relaxed">
              {draft.skipped.map((s, i) => <li key={i}><span className="opacity-80">{s.line}</span> → {s.why}</li>)}
            </ul>
          </div>
        )}
        {!!draft.places.length && (
          <div className="flex flex-col gap-2 rounded-xl border border-white/10 p-4 text-sm leading-relaxed text-on-surface-variant">
            <p className="font-medium text-on-surface">{draft.places.length} bối cảnh AI thiết kế cho tập này</p>
            <ul className="flex flex-col gap-1">{draft.places.map((p) => <li key={p.id}><b className="font-medium text-on-surface">{p.name}:</b> {p.text || (p.inside ? "trong nhà" : "ngoài trời")}</li>)}</ul>
          </div>
        )}
        <ol className="flex flex-col gap-2">
          {draft.scenes.map((s, i) => (
            <li key={s.id}>
              <details className="rounded-xl border border-white/10 bg-white/5 p-4">
                <summary className="cursor-pointer text-sm font-medium text-on-surface">Cảnh {i + 1}{s.title && `: ${s.title}`} <span className="font-normal text-on-surface-variant">({s.beats.length} khung)</span></summary>
                <div className="mt-3 flex flex-col gap-2 text-sm leading-relaxed text-on-surface-variant">
                  {s.context && <p className="italic">{s.context}</p>}
                  {s.beats.map((b) => (
                    <p key={b.id} className="flex gap-2">
                      <Icon name={BEATS[b.type].icon} className="mt-1 text-base text-primary" />
                      <span>{b.type === "narrate" ? b.text : b.type === "say" ? <><b className="text-on-surface">{name(b.who)}:</b> {b.text}</> : `${BEATS[b.type].label}: ${[name(b.who), name(b.target)].filter(Boolean).join(" → ")}`}</span>
                    </p>
                  ))}
                </div>
              </details>
            </li>
          ))}
        </ol>
        {memory ? (
          <div className="flex flex-col gap-2 rounded-xl border border-white/10 p-4 text-sm leading-relaxed text-on-surface-variant">
            <Check checked={keep} onChange={setKeep}>Ghi nhớ cho tập sau</Check>
            {draft.summary && <p><b className="text-on-surface">Tóm tắt:</b> {draft.summary}</p>}
            {memory.characters.map((c) => <p key={c.id}><b className="text-on-surface">{name(c.id)}:</b> {[c.condition && CONDITIONS[c.condition], c.status].filter(Boolean).join(" – ")}</p>)}
            {!!memory.threads?.length && <p><b className="text-on-surface">Còn dang dở:</b> {memory.threads.join("; ")}</p>}
          </div>
        ) : (
          <p className="text-sm text-on-surface-variant">AI chưa ghi tình trạng sau tập này. Dùng kịch bản xong, bấm Ghi nhớ cho tập sau để app ghi giúp.</p>
        )}
      </div>
    </Modal>
  );
}
