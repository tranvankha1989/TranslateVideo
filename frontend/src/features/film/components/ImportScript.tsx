import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { isJobActive, useFilmStore } from "@/store/useFilmStore";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { DEFAULT_MINUTES, lengthOptions } from "../options";
import type { FilmOverview, ImportPlan } from "../types";
import { Btn, Confirm, Field, Icon, inputClass, Modal, Progress, Select } from "./ui";

const MODES = {
  full: "Giữ sát từng câu thoại",
  short: "Rút gọn (truyện dài, tiểu thuyết)",
};
const SPLITS = {
  auto: "Theo mục Tập / Chương có sẵn trong file",
  ai: "Để AI tự chia",
};
/** Quá mức này thì một tập phải lược bớt nhiều so với bản gốc. */
const CROWDED_CHARS_PER_MINUTE = 2000;
const MIN_CHARS = 200;

interface ImportScriptProps {
  film: FilmOverview;
  onDone: (film: FilmOverview) => void;
}

/** Nhập file kịch bản dài: chọn file → AI chia tập → người dùng xem lại → tạo các tập. */
export function ImportScript({ film, onDone }: ImportScriptProps) {
  const [open, setOpen] = useState<"form" | "review" | null>(null);
  const [plan, setPlan] = useState<ImportPlan | null>(null);
  const job = useFilmStore((s) => s.jobs.find((j) => j.kind === "import" && j.project_id === film.id && isJobActive(j)) ?? null);
  const running = !!job;

  const load = useCallback(() => filmApi.importPlan(film.id).then((r) => setPlan(r.plan)).catch(() => undefined), [film.id]);

  // Vào trang, hoặc AI vừa đọc xong: lấy bản chia đang chờ xem
  useEffect(() => {
    if (!running) void load();
  }, [running, load]);
  useEffect(() => {
    void useFilmStore.getState().refresh().catch(() => undefined);
  }, []);

  return (
    <>
      {!job && !plan && <Btn icon="upload_file" onClick={() => setOpen("form")}>Nhập kịch bản</Btn>}
      {job && (
        <div className="basis-full glass-card rounded-2xl border border-primary/30 p-6 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-4">
            <h3 className="font-semibold text-on-surface">{job.label}</h3>
            <Btn icon="stop_circle" onClick={() => void filmApi.cancel(job.id)}>Dừng</Btn>
          </div>
          <Progress value={job.progress} />
          <p className="text-sm text-on-surface-variant">File càng dài càng lâu. Bạn có thể sang trang khác, xong app sẽ báo.</p>
        </div>
      )}
      {!job && plan && (
        <div className="basis-full glass-card rounded-2xl border border-primary/30 p-6 flex flex-wrap items-center justify-between gap-4">
          <p className="text-sm text-on-surface">AI đã chia kịch bản thành <b>{plan.episodes.length} tập</b>, đang chờ bạn xem lại.</p>
          <Btn tone="primary" icon="checklist" onClick={() => setOpen("review")}>Xem bản chia tập</Btn>
        </div>
      )}
      {open === "form" && <ImportForm projectId={film.id} length={film.episodes.at(-1)?.minutes ?? DEFAULT_MINUTES} onClose={() => setOpen(null)} />}
      {open === "review" && plan && (
        <ImportReview
          film={film}
          plan={plan}
          onClose={() => setOpen(null)}
          onGone={() => { setOpen(null); setPlan(null); }}
          onDone={onDone}
        />
      )}
    </>
  );
}

function ImportForm({ projectId, length, onClose }: { projectId: string; length: number; onClose: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [minutes, setMinutes] = useState(String(length));
  const [mode, setMode] = useState<keyof typeof MODES>("full");
  const [split, setSplit] = useState<keyof typeof SPLITS>("auto");
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const ready = !!file || text.trim().length >= MIN_CHARS;

  const choose = (f?: File) => {
    if (!f) return;
    if (!/\.(txt|md|docx)$/i.test(f.name)) {
      toast.error("App nhận file .txt và Word .docx. File khác thì chép chữ rồi dán vào ô bên dưới.");
      return;
    }
    setFile(f);
  };

  const start = async () => {
    setBusy(true);
    try {
      useFilmStore.getState().track(await filmApi.importScript(projectId, { file, text, minutes, mode, use_headings: split === "auto" }));
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <Modal
      title="Nhập kịch bản dài"
      onClose={onClose}
      footer={<><Btn onClick={onClose}>Thôi</Btn><Btn tone="primary" icon="auto_awesome" disabled={!ready} busy={busy} onClick={start}>Chia thành từng tập</Btn></>}
    >
      <div className="flex flex-col gap-4">
        <input ref={picker} type="file" accept=".txt,.md,.docx" className="hidden" onChange={(e) => { choose(e.target.files?.[0]); e.target.value = ""; }} />
        <button
          type="button"
          onClick={() => picker.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); choose(e.dataTransfer.files[0]); }}
          className={cn(
            "flex flex-col items-center gap-2 rounded-2xl border border-dashed p-6 text-sm cursor-pointer transition-colors focus-visible:outline-2 focus-visible:outline-primary",
            over || file ? "border-primary bg-primary/5" : "border-white/20 hover:border-primary/60",
          )}
        >
          <Icon name={file ? "description" : "upload_file"} className="text-3xl text-primary" />
          <span className="text-on-surface font-medium break-all">{file ? file.name : "Bấm để chọn file .txt hoặc Word, hoặc kéo file vào đây"}</span>
          {file && <span className="text-xs text-on-surface-variant">Bấm để chọn file khác</span>}
        </button>
        {file ? (
          <Btn tone="ghost" icon="close" className="self-start" onClick={() => setFile(null)}>Bỏ file, dán chữ thay vào</Btn>
        ) : (
          <Field label="Hoặc dán kịch bản vào đây">
            <textarea rows={5} className={inputClass} value={text} onChange={(e) => setText(e.target.value)} />
          </Field>
        )}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field label="Độ dài mỗi tập"><Select value={minutes} options={lengthOptions(minutes)} onChange={setMinutes} /></Field>
          <Field label="Mức bám sát"><Select value={mode} options={MODES} onChange={setMode} /></Field>
        </div>
        <Field label="Cách chia tập" hint={split === "auto" ? "File không có mục nào thì AI tự chia theo độ dài và mức bám sát ở trên." : "AI cắt ở chỗ chuyển cảnh, theo độ dài và mức bám sát ở trên."}>
          <Select value={split} options={SPLITS} onChange={setSplit} />
        </Field>
        <p className="text-xs text-on-surface-variant leading-relaxed">
          Chữ trong file được gửi tới Gemini của Google để đọc. Chỉ nhập truyện bạn viết hoặc được phép dùng.
        </p>
      </div>
    </Modal>
  );
}

interface Row { title: string; parts: number[] }

function ImportReview({ film, plan, onClose, onGone, onDone }: {
  film: FilmOverview; plan: ImportPlan; onClose: () => void; onGone: () => void; onDone: (f: FilmOverview) => void;
}) {
  const [rows, setRows] = useState<Row[]>(() => plan.episodes.map((e, i) => ({ title: e.title, parts: [i] })));
  const [people, setPeople] = useState<number[]>(() => plan.characters.map((_, i) => i));
  const [busy, setBusy] = useState(false);
  const [dropping, setDropping] = useState(false);

  const merge = (i: number) =>
    setRows((list) => list.flatMap((r, k) => (k === i ? [] : k === i - 1 ? [{ ...r, parts: [...r.parts, ...list[i].parts] }] : [r])));

  const apply = async () => {
    setBusy(true);
    try {
      const next = await filmApi.applyImport(film.id, { episodes: rows, characters: people });
      toast.success(`Đã tạo ${rows.length} tập. Mở từng tập để viết phân cảnh.`);
      onDone(next);
      onGone();
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  };

  const drop = async () => {
    try {
      await filmApi.dropImport(film.id);
      onGone();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <Modal
      wide
      title={`Xem bản chia: ${rows.length} tập`}
      onClose={onClose}
      footer={
        <>
          <Btn tone="danger" icon="delete" className="mr-auto" disabled={busy} onClick={() => setDropping(true)}>Bỏ bản này</Btn>
          <Btn onClick={onClose}>Để sau</Btn>
          <Btn tone="primary" icon="check" busy={busy} onClick={apply}>Tạo {rows.length} tập</Btn>
        </>
      }
    >
      <div className="flex flex-col gap-8">
        {!!plan.characters.length && (
          <section className="flex flex-col gap-2">
            <h3 className="font-semibold text-on-surface">Nhân vật mới</h3>
            <p className="text-sm text-on-surface-variant">Bỏ chọn người không cần. Hình dáng và giọng đọc chỉnh sau trong trang phim.</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
              {plan.characters.map((c, i) => (
                <label key={i} className="flex items-start gap-3 rounded-lg border border-white/10 p-3 cursor-pointer hover:bg-white/5">
                  <input
                    type="checkbox"
                    className="size-4 mt-1 accent-primary shrink-0"
                    checked={people.includes(i)}
                    onChange={(e) => setPeople((p) => (e.target.checked ? [...p, i].sort((a, b) => a - b) : p.filter((x) => x !== i)))}
                  />
                  <span className="min-w-0">
                    <span className="block text-sm font-medium text-on-surface">{c.name}</span>
                    <span className="block text-xs text-on-surface-variant line-clamp-2">{c.personality}</span>
                  </span>
                </label>
              ))}
            </div>
            {!!plan.left_out.length && (
              <p className="text-xs text-amber-200">Mỗi phim tối đa 20 nhân vật nên chưa thêm: {plan.left_out.join(", ")}. Người kể chuyện sẽ nhắc tới họ.</p>
            )}
          </section>
        )}
        <section className="flex flex-col gap-2">
          <h3 className="font-semibold text-on-surface">Các tập</h3>
          <p className="text-sm text-on-surface-variant">
            {plan.by_headings ? "Chia theo các mục có sẵn trong file." : "AI chia theo chỗ chuyển cảnh."} Chữ gốc được giữ nguyên trong từng tập.
          </p>
          <ol className="flex flex-col gap-2">
            {rows.map((r, i) => {
              const length = r.parts.reduce((n, k) => n + plan.episodes[k].length, 0);
              return (
                <li key={r.parts[0]} className="rounded-lg border border-white/10 p-4 flex flex-col gap-2">
                  <div className="flex items-center gap-3">
                    <span className="text-sm text-on-surface-variant whitespace-nowrap">Tập {film.episodes.length + i + 1}</span>
                    <input
                      aria-label={`Tên tập ${film.episodes.length + i + 1}`}
                      className={inputClass}
                      maxLength={120}
                      value={r.title}
                      placeholder="Chưa đặt tên"
                      onChange={(e) => setRows((list) => list.map((x, k) => (k === i ? { ...x, title: e.target.value } : x)))}
                    />
                    {i > 0 && <Btn tone="ghost" icon="merge" onClick={() => merge(i)}>Gộp lên tập trên</Btn>}
                  </div>
                  <p className="text-sm text-on-surface-variant leading-relaxed">{r.parts.map((k) => plan.episodes[k].summary).filter(Boolean).join(" ")}</p>
                  <p className="text-xs text-on-surface-variant">
                    {length.toLocaleString("vi-VN")} ký tự
                    {length > plan.minutes * CROWDED_CHARS_PER_MINUTE && (
                      <span className="text-amber-200"> · khá dài so với phim {plan.minutes} phút, AI sẽ lược bớt chi tiết phụ</span>
                    )}
                  </p>
                </li>
              );
            })}
          </ol>
        </section>
      </div>
      {dropping && (
        <Confirm title="Bỏ bản chia này?" text="Các tập chưa được tạo. Muốn dùng lại thì phải nhập file lại từ đầu." action="Bỏ" onYes={drop} onClose={() => setDropping(false)} />
      )}
    </Modal>
  );
}
