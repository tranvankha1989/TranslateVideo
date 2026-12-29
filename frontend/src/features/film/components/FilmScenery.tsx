import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import type { Aspect, SceneryPlace, ScenerySlot, UnpaintedPlace } from "../types";
import { Btn, Icon, Modal } from "./ui";

interface FilmSceneryProps {
  projectId: string;
  aspect: Aspect;
  /** Đổi giá trị thì đọc lại danh sách, ví dụ khi phim có thêm cảnh. */
  stamp?: string;
  onChanged?: () => void;
}

/** Bối cảnh của phim: mỗi nơi chép câu lệnh cho Gemini vẽ, thả tranh vào là mọi cảnh ở đó dùng ngay. */
export function FilmScenery({ projectId, aspect, stamp, onChanged }: FilmSceneryProps) {
  const [places, setPlaces] = useState<SceneryPlace[] | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    filmApi.places(projectId).then((r) => { setPlaces(r.places); setError(""); }).catch((e: Error) => setError(e.message));
  }, [projectId]);
  useEffect(load, [load, stamp]);

  if (error) return <div className="flex flex-wrap items-center gap-3 text-sm text-red-300">{error}<Btn icon="refresh" onClick={load}>Thử lại</Btn></div>;
  if (!places) return <p className="text-sm text-on-surface-variant">Đang tải…</p>;
  if (!places.length) return <p className="text-sm text-on-surface-variant">Phim chưa có cảnh nào. Viết kịch bản xong, các nơi trong phim sẽ hiện ở đây.</p>;

  const missing = places.reduce((n, p) => n + p.slots.filter((s) => !s.covered).length, 0);
  const done = (list: SceneryPlace[]) => { setPlaces(list); onChanged?.(); };
  return (
    <div className="flex flex-col gap-4">
      <p className="max-w-prose text-sm text-on-surface-variant leading-relaxed">
        {missing ? `Còn ${missing} bức chưa có tranh. ` : "Mọi nơi đều đã có tranh. "}
        Bấm chép câu lệnh, dán vào Gemini, tải tranh về rồi thả vào ô. Nơi chưa có tranh thì phim dùng nền có sẵn của app.
      </p>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {places.map((p) => (
          <article key={p.id} className="flex min-w-0 flex-col gap-3 rounded-xl border border-white/10 bg-white/5 p-4">
            <div className="flex flex-col gap-1">
              <h3 className="text-sm font-semibold text-on-surface">{p.name}</h3>
              {p.text && <p className="text-xs leading-relaxed text-on-surface-variant">{p.text}</p>}
              <p className="text-xs leading-relaxed text-on-surface-variant">{p.where || "Chưa có cảnh nào ở đây"}</p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {p.slots.map((s) => <Slot key={s.hour} projectId={projectId} aspect={aspect} place={p} slot={s} onDone={done} />)}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}

function Slot({ projectId, aspect, place, slot, onDone }: { projectId: string; aspect: Aspect; place: SceneryPlace; slot: ScenerySlot; onDone: (list: SceneryPlace[]) => void }) {
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const title = [place.name, slot.label].filter(Boolean).join(", ");

  const work = async (fn: () => Promise<{ places: SceneryPlace[] }>, said: string) => {
    setBusy(true);
    try {
      onDone((await fn()).places);
      toast.success(said);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const put = (f?: File) => {
    if (!f || busy) return;
    if (!f.type.startsWith("image/")) return void toast.error("Hãy thả một file hình.");
    void work(() => filmApi.putPlaceImage(projectId, place.id, slot.hour, f), `Đã gắn tranh cho ${title}.`);
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(slot.prompt);
      toast.success(slot.again ? "Đã chép. Trong Gemini, đính kèm bức đầu tiên của nơi này rồi mới dán, để hai bức giống hệt nhau." : "Đã chép. Dán vào Gemini để vẽ.");
    } catch {
      toast.error("Không chép được. Hãy thử lại.");
    }
  };

  return (
    <div className="flex min-w-0 flex-col gap-1">
      <button
        type="button"
        disabled={busy}
        aria-label={`${slot.image ? "Đổi tranh" : "Chọn tranh"} cho ${title}`}
        onClick={() => file.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); put(e.dataTransfer.files[0]); }}
        className={cn(
          "relative flex flex-col items-center justify-center gap-1 overflow-hidden rounded-lg border-2 p-2 text-center text-xs text-on-surface cursor-pointer disabled:cursor-wait focus-visible:outline-2 focus-visible:outline-primary",
          aspect === "portrait" ? "aspect-square" : "aspect-video",
          over ? "border-primary bg-primary/10" : slot.image ? "border-transparent hover:border-white/40" : "border-dashed border-white/20 hover:border-white/40",
        )}
      >
        {slot.image && <img src={filmApi.fileUrl(projectId, slot.image)} alt={title} loading="lazy" className={cn("absolute inset-0 size-full object-cover", busy && "opacity-40")} />}
        {(busy || !slot.image) && <Icon name={busy ? "progress_activity" : "add_photo_alternate"} className={cn("relative", busy && "animate-spin")} />}
        {busy ? <span className="relative">Đang dựng chiều sâu, chừng nửa phút</span> : !slot.image && <span>Thả tranh vào đây</span>}
      </button>
      <p className="text-xs leading-relaxed text-on-surface-variant">
        {slot.label && <span className="text-on-surface first-letter:uppercase inline-block">{slot.label}</span>}{slot.label && " · "}{slot.scenes} cảnh
        {slot.again && !slot.image && !slot.covered && ". Vẽ sau bức đầu, nhớ đính kèm bức đầu"}
        {!slot.image && slot.covered && ". App tự chỉnh từ bức đã có, không vẽ thêm cũng được"}
      </p>
      <Btn icon="content_copy" tone={slot.image || slot.covered ? "ghost" : "soft"} className="px-2 text-xs" onClick={() => void copy()}>Chép câu lệnh</Btn>
      {slot.image && <Btn icon="delete" tone="ghost" className="px-2 text-xs" disabled={busy} onClick={() => void work(() => filmApi.dropPlaceImage(projectId, place.id, slot.hour), "Đã bỏ tranh, cảnh dùng lại nền có sẵn.")}>Bỏ tranh</Btn>}
      <input ref={file} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { put(e.target.files?.[0]); e.target.value = ""; }} />
    </div>
  );
}

function SceneryModal({ onClose, ...props }: FilmSceneryProps & { onClose: () => void }) {
  return <Modal wide title="Bối cảnh của phim" onClose={onClose} footer={<Btn tone="primary" onClick={onClose}>Xong</Btn>}><FilmScenery {...props} /></Modal>;
}

/** Danh sách nơi còn thiếu tranh, kèm số cảnh. */
export function UnpaintedList({ places }: { places: UnpaintedPlace[] }) {
  return (
    <ul className="flex flex-col gap-1">
      {places.map((p) => <li key={p.id}><b className="font-medium">{p.name}</b>{p.new && " (nơi mới)"}: cảnh {p.scenes.join(", ")}</li>)}
    </ul>
  );
}

/** Báo tập này có nơi chưa có tranh. Thả đủ tranh thì tự mất, nhưng bảng đang mở vẫn giữ tới khi bấm Xong. */
export function SceneryNotice({ places, ...props }: FilmSceneryProps & { places: UnpaintedPlace[] }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      {!!places.length && (
        <div role="status" className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm leading-relaxed text-amber-100">
          <div className="flex min-w-56 flex-1 flex-col gap-2">
            <p className="font-medium">Tập này có {places.length} nơi chưa có tranh</p>
            <UnpaintedList places={places} />
            <p className="max-w-prose text-xs opacity-80">Nên thả tranh vào trước khi dựng. Nơi chưa có tranh thì phim dùng nền có sẵn của app.</p>
          </div>
          <Btn tone="primary" icon="landscape" onClick={() => setOpen(true)}>Thêm tranh</Btn>
        </div>
      )}
      {open && <SceneryModal {...props} onClose={() => setOpen(false)} />}
    </>
  );
}

/** Nút mở bảng bối cảnh ngay trong trang của tập. */
export function SceneryButton(props: FilmSceneryProps) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Btn icon="landscape" onClick={() => setOpen(true)}>Bối cảnh</Btn>
      {open && <SceneryModal {...props} onClose={() => setOpen(false)} />}
    </>
  );
}
