import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { WEAPONS } from "../options";
import type { FilmCharacter, FilmLook, FilmOverview } from "../types";
import { JointEditor } from "./JointEditor";
import { Btn, Check, Field, Icon, inputClass, Modal, Select } from "./ui";
import { VoicePicker } from "./VoicePicker";

const MODES = [
  { id: "design", label: "Thiết kế trong app", icon: "palette", hint: "Chọn màu, nón, tóc, khăn" },
  { id: "head", label: "Gắn hình vào đầu", icon: "face", hint: "Tải khuôn mặt bạn vẽ" },
  { id: "body", label: "Hình vẽ toàn thân", icon: "accessibility_new", hint: "App cho hình của bạn cử động" },
] as const;
const HAIR = { none: "Không tóc", white: "Tóc xoã", spiky: "Tóc dựng", top: "Tóc búi", fire: "Tóc lửa" };

interface CharacterEditorProps {
  projectId: string;
  character: FilmCharacter;
  isNew: boolean;
  onClose: () => void;
  onSaved: (p: FilmOverview) => void;
}

export function CharacterEditor({ projectId, character, isNew, onClose, onSaved }: CharacterEditorProps) {
  const [c, setC] = useState(character);
  const [preview, setPreview] = useState("");
  const [drawing, setDrawing] = useState(false);
  const [busy, setBusy] = useState<"" | "save" | "upload">("");
  const file = useRef<HTMLInputElement>(null);
  const look = c.look;

  const set = (patch: Partial<FilmCharacter>) => setC((v) => ({ ...v, ...patch }));
  const setLook = (patch: Partial<FilmLook>) => setC((v) => ({ ...v, look: { ...v.look, ...patch } }));

  // Vẽ lại hình xem thử sau khi ngừng chỉnh một chút
  const key = JSON.stringify([look, c.weapon]);
  const latest = useRef(c);
  useEffect(() => {
    latest.current = c;
  });
  useEffect(() => {
    let stopped = false;
    const id = setTimeout(async () => {
      setDrawing(true);
      try {
        const { url } = await filmApi.previewCharacter(projectId, latest.current);
        if (!stopped) setPreview(url);
      } catch (e) {
        if (!stopped) toast.error((e as Error).message);
      } finally {
        if (!stopped) setDrawing(false);
      }
    }, 500);
    return () => {
      stopped = true;
      clearTimeout(id);
    };
  }, [key, projectId]);

  const upload = async (f: File | undefined) => {
    if (!f) return;
    const kind = look.mode === "body" ? "body" : "head";
    setBusy("upload");
    try {
      const { file: name } = await filmApi.upload(projectId, kind, f);
      setLook(kind === "body" ? { body_image: name, joints: {} } : { head_image: name });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const save = async () => {
    if (!c.name.trim()) {
      toast.error("Hãy đặt tên cho nhân vật.");
      return;
    }
    setBusy("save");
    try {
      onSaved(await filmApi.saveCharacter(projectId, { ...c, name: c.name.trim() }));
      toast.success(`Đã lưu ${c.name.trim()}.`);
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const image = look.mode === "head" ? look.head_image : look.mode === "body" ? look.body_image : null;

  return (
    <Modal
      wide
      title={isNew ? "Thêm nhân vật" : `Sửa ${character.name}`}
      onClose={onClose}
      footer={
        <>
          <Btn onClick={onClose}>Thôi</Btn>
          <Btn tone="primary" icon="check" busy={busy === "save"} onClick={save}>Lưu nhân vật</Btn>
        </>
      }
    >
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="flex flex-col gap-4 lg:sticky lg:top-0 self-start w-full">
          <div className="relative aspect-[1280/600] rounded-xl overflow-hidden border border-white/10 bg-surface-dim">
            {preview && <img src={preview} alt="Hình xem thử nhân vật: đứng, đánh, chạy" className="size-full object-cover" />}
            {drawing && (
              <span className="absolute right-2 top-2 inline-flex items-center gap-1 rounded-full bg-black/70 px-3 py-1 text-xs text-white">
                <Icon name="progress_activity" className="animate-spin text-base" /> Đang vẽ
              </span>
            )}
          </div>
          {look.mode === "body" && look.body_image && (
            <JointEditor imageUrl={filmApi.fileUrl(projectId, look.body_image)} joints={look.joints} onChange={(joints) => setLook({ joints })} />
          )}
        </div>

        <div className="flex flex-col gap-6">
          <section className="flex flex-col gap-3">
            <Field label="Tên nhân vật">
              <input className={inputClass} value={c.name} maxLength={60} autoFocus={isNew} placeholder="Ví dụ: Khôi" onChange={(e) => set({ name: e.target.value })} />
            </Field>
            <Field label="Tính cách">
              <input className={inputClass} value={c.personality} maxLength={400} placeholder="Ví dụ: nóng nảy, giữ lời" onChange={(e) => set({ personality: e.target.value })} />
            </Field>
            <Field label="Cách xưng hô" hint="Biên kịch AI dựa vào đây để không gọi lẫn lộn giữa các tập.">
              <input className={inputClass} value={c.address} maxLength={200} placeholder="Ví dụ: xưng ta, gọi sư phụ xưng con" onChange={(e) => set({ address: e.target.value })} />
            </Field>
            <Field label="Tình trạng hiện tại">
              <input className={inputClass} value={c.status} maxLength={400} placeholder="Ví dụ: còn sống, bị thương ở tay" onChange={(e) => set({ status: e.target.value })} />
            </Field>
          </section>

          <section className="flex flex-col gap-3">
            <h3 className="text-sm font-semibold text-on-surface">Ngoại hình</h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              {MODES.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  aria-pressed={look.mode === m.id}
                  onClick={() => setLook({ mode: m.id })}
                  className={cn(
                    "flex flex-col gap-1 rounded-xl border p-3 text-left cursor-pointer",
                    look.mode === m.id ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5 hover:bg-white/10",
                  )}
                >
                  <Icon name={m.icon} className="text-primary" />
                  <span className="text-sm font-medium text-on-surface">{m.label}</span>
                  <span className="text-xs text-on-surface-variant">{m.hint}</span>
                </button>
              ))}
            </div>

            {look.mode !== "design" && (
              <div className="flex flex-wrap items-center gap-3">
                <input ref={file} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} />
                <Btn icon="upload" tone={image ? "soft" : "primary"} busy={busy === "upload"} onClick={() => file.current?.click()}>
                  {image ? "Đổi hình khác" : "Tải hình lên"}
                </Btn>
                <span className="text-xs text-on-surface-variant flex-1 min-w-48 leading-relaxed">
                  {look.mode === "body"
                    ? "Hình vẽ một người đứng thẳng, nền trắng hoặc trong suốt. App tự bỏ nền."
                    : "Hình khuôn mặt nhìn sang phải, nền trắng hoặc trong suốt. App tự bỏ nền."}
                </span>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
              <Field label="Vóc dáng">
                <Select value={look.size} options={{ adult: "Người lớn", child: "Trẻ em" }} onChange={(size) => setLook({ size })} />
              </Field>
              <Field label="Vũ khí lúc đầu phim">
                <Select value={c.weapon} options={WEAPONS} onChange={(weapon) => set({ weapon })} />
              </Field>
              {look.mode !== "body" && (
                <Color label="Màu người" value={look.color} onChange={(color) => setLook({ color })} />
              )}
            </div>
            {look.mode !== "body" && (
              <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
                {look.mode === "design" && (
                  <Field label="Tóc">
                    <Select value={look.hair} options={HAIR} onChange={(hair) => setLook({ hair })} />
                  </Field>
                )}
                {look.mode === "design" && look.hair !== "none" && look.hair !== "fire" && (
                  <Color label="Màu tóc" value={look.hair_color} onChange={(hair_color) => setLook({ hair_color })} />
                )}
                <Check checked={look.hat} onChange={(hat) => setLook({ hat })}>Đội nón</Check>
                {look.mode === "design" && <Check checked={look.beard} onChange={(beard) => setLook({ beard })}>Có râu</Check>}
                <Check checked={!!look.scarf} onChange={(on) => setLook({ scarf: on ? "#c23a3a" : null })}>Khăn choàng</Check>
                {look.scarf && <Color label="Màu khăn" value={look.scarf} onChange={(scarf) => setLook({ scarf })} />}
              </div>
            )}
          </section>

          <section className="flex flex-col gap-3">
            <h3 className="text-sm font-semibold text-on-surface">Lồng tiếng</h3>
            <VoicePicker projectId={projectId} value={c.voice} onChange={(voice) => set({ voice })} />
            <p className="text-xs text-on-surface-variant leading-relaxed">
              Mỗi nhân vật một giọng riêng nghe thật hơn hẳn. Bạn có thể thêm giọng ở trang Tạo giọng mới.
            </p>
          </section>
        </div>
      </div>
    </Modal>
  );
}

function Color({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <Field label={label}>
      <input type="color" value={value} onChange={(e) => onChange(e.target.value)} className="h-10 w-16 rounded-lg bg-surface-dim border border-white/10 p-1 cursor-pointer" />
    </Field>
  );
}
