import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { conditionOf, CONDITIONS, EFFECT_STYLES, ELEMENTS, fillCharacter, formName, isSummon, MAX_FORMS, moveOf, MOVES, newForm, petSkillName, ROLE_IDEAS, roleName, SUMMONS } from "../options";
import type { CharacterDraft, EffectStyle, Element, FilmCharacter, FilmForm, FilmLook, FilmOverview, Move } from "../types";
import { AngleSheet } from "./AngleSheet";
import { CharacterSheet } from "./CharacterSheet";
import { CharacterReader } from "./ImportCharacters";
import { JointEditor } from "./JointEditor";
import { PetEditor } from "./PetEditor";
import { Btn, Check, Field, Icon, inputClass, Modal, Select } from "./ui";
import { WeaponPicker } from "./WeaponPicker";
import { GearEditor } from "./GearEditor";
import { SummonPicture } from "./SummonPicture";
import { VoicePicker } from "./VoicePicker";

const MODES = [
  { id: "design", label: "Thiết kế trong app", icon: "palette", hint: "Chọn màu, nón, tóc, khăn" },
  { id: "head", label: "Gắn hình vào đầu", icon: "face", hint: "Tải khuôn mặt bạn vẽ" },
  { id: "body", label: "Hình vẽ toàn thân", icon: "accessibility_new", hint: "App cho hình của bạn cử động" },
] as const;
const ELEMENT_NAMES = Object.fromEntries(Object.entries(ELEMENTS).map(([k, v]) => [k, v.label])) as Record<Element, string>;
const STYLE_OPTIONS = (Object.keys(EFFECT_STYLES) as EffectStyle[]).map((value) => ({ value, label: EFFECT_STYLES[value] }));
const ICON = "icon:";
const HAIR = { none: "Không tóc", white: "Tóc xoã", spiky: "Tóc dựng", top: "Tóc búi", fire: "Tóc lửa" };

interface CharacterEditorProps {
  film: FilmOverview;
  projectId: string;
  character: FilmCharacter;
  isNew: boolean;
  /** Phim thuyết minh: một giọng đọc hết nên không cần giọng riêng. */
  narration: boolean;
  onClose: () => void;
  onSaved: (p: FilmOverview) => void;
}

export function CharacterEditor({ film, projectId, character, isNew, narration, onClose, onSaved }: CharacterEditorProps) {
  const [c, setC] = useState(character);
  const [preview, setPreview] = useState("");
  const [found, setFound] = useState<CharacterDraft[]>([]); // đọc được nhiều người: chờ chọn
  const [filling, setFilling] = useState(false);
  const [drawing, setDrawing] = useState(false);
  const [busy, setBusy] = useState("");
  const [clip, setClip] = useState<{ name: string; url: string } | null>(null); // đoạn phim ngắn xem chiêu
  const file = useRef<HTMLInputElement>(null);
  const awakeFile = useRef<HTMLInputElement>(null);
  const awakeFor = useRef(""); // đang tải hình cho hình thái nào, trống là hình dùng chung
  const [shown, setShown] = useState(character.look.forms[0]?.id ?? "");
  const look = c.look;

  const set = (patch: Partial<FilmCharacter>) => setC((v) => ({ ...v, ...patch }));
  const setLook = (patch: Partial<FilmLook>) => setC((v) => ({ ...v, look: { ...v.look, ...patch } }));

  const setForm = (id: string, patch: Partial<FilmForm>) => {
    setC((v) => ({ ...v, look: { ...v.look, forms: v.look.forms.map((f) => (f.id === id ? { ...f, ...patch } : f)) } }));
    setShown(id);
  };
  const addForm = () => {
    const form = newForm(look.forms);
    setLook({ forms: [...look.forms, form] });
    setShown(form.id);
  };
  const removeForm = (id: string) => {
    const forms = look.forms.filter((f) => f.id !== id);
    setLook({ forms, ...(forms.length ? {} : { awake_image: null }) });
    if (shown === id) setShown(forms[0]?.id ?? "");
  };

  // Vẽ lại hình xem thử sau khi ngừng chỉnh một chút
  const key = JSON.stringify([{ ...look, forms: look.forms.map((f) => ({ ...f, name: "", describe: "", move: null })), pet: look.pet && { ...look.pet, name: "", describe: "", skills: [], since: 1 } }, c.weapon, shown]);
  const latest = useRef({ c, shown });
  useEffect(() => {
    latest.current = { c, shown };
  });
  useEffect(() => {
    let stopped = false;
    const id = setTimeout(async () => {
      setDrawing(true);
      try {
        const { url } = await filmApi.previewCharacter(projectId, latest.current.c, latest.current.shown);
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

  const upload = async (f: File | undefined, awake?: string) => {
    if (!f) return;
    const icon = awake?.startsWith(ICON) ? awake.slice(ICON.length) : "";
    const kind = icon ? "icon" : look.mode === "body" ? "body" : "head";
    setBusy(awake === undefined ? "upload" : `awake${awake}`);
    try {
      const { file: name } = await filmApi.upload(projectId, kind, f);
      if (icon) setForm(icon, { icon: name });
      else if (awake) setForm(awake, { image: name });
      else if (awake === "") setLook({ awake_image: name });
      else setLook(kind === "body" ? { body_image: name, joints: {}, faces: {} } : { head_image: name });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const playSkill = async (f: Pick<FilmForm, "id">, name: string) => {
    setBusy(`play${f.id}`);
    if (look.forms.some((x) => x.id === f.id)) setShown(f.id);
    try {
      const { url } = await filmApi.previewCharacter(projectId, c, f.id, true);
      setClip({ name, url });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const autoVoice = async () => {
    setBusy("voice");
    try {
      const { voices } = await filmApi.suggestVoices(projectId, { ...c, name: c.name.trim() || "Nhân vật mới" });
      set({ voice: voices[0].voice, own_voice: false });
      toast.success(voices[0].why ? `Đã chọn giọng (${voices[0].why}). Bấm Nghe thử nhé.` : "Đã chọn giọng. Bấm Nghe thử nhé.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const pickAwake = (id: string) => {
    awakeFor.current = id;
    awakeFile.current?.click();
  };

  const fill = (d: CharacterDraft) => {
    setC((v) => fillCharacter(v, d));
    setFound([]);
    setFilling(false);
    if (!shown) setShown(d.forms[0]?.id ?? "");
    toast.success(`Đã điền thông tin của ${d.name}. Xem lại rồi bấm Lưu.`);
  };
  const onRead = (list: CharacterDraft[]) => {
    const same = list.find((d) => d.name.toLowerCase() === c.name.trim().toLowerCase());
    if (same || list.length === 1) fill(same ?? list[0]);
    else setFound(list);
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
          {clip && (
            <div className="relative rounded-xl overflow-hidden border border-white/10 bg-surface-dim">
              <img src={clip.url} alt={`Nhân vật tung chiêu ${clip.name}`} className="w-full" />
              <span className="absolute left-2 top-2 rounded-full bg-black/70 px-3 py-1 text-xs text-white">{clip.name}</span>
              <Btn icon="close" aria-label="Đóng đoạn xem chiêu" className="absolute right-2 top-2 bg-black/60" onClick={() => setClip(null)} />
            </div>
          )}
          {look.mode === "body" && look.body_image && (
            <JointEditor key={look.body_image} projectId={projectId} image={look.body_image} cape={look.cape} joints={look.joints} onChange={(joints) => setLook({ joints })} />
          )}
        </div>

        <div className="flex flex-col gap-6">
          <section className="flex flex-col gap-3">
            <Btn icon="bolt" className="self-start" aria-expanded={filling} onClick={() => setFilling(!filling)}>{filling ? "Đóng điền nhanh" : "Điền nhanh"}</Btn>
            {filling && (
              <div className="rounded-xl border border-white/10 bg-white/5 p-4">
                <CharacterReader film={film} onRead={onRead} />
              </div>
            )}
            {!!found.length && (
              <div className="flex flex-col gap-2 rounded-xl border border-primary/40 bg-primary/10 p-3">
                <p className="text-sm text-on-surface">Đọc được {found.length} nhân vật. Chọn người cần điền:</p>
                <div className="flex flex-wrap gap-2">
                  {found.map((d) => <Btn key={d.name} onClick={() => fill(d)}>{d.name}</Btn>)}
                </div>
              </div>
            )}
            <Field label="Tên nhân vật">
              <input className={inputClass} value={c.name} maxLength={60} autoFocus={isNew} placeholder="Ví dụ: Khôi" onChange={(e) => set({ name: e.target.value })} />
            </Field>
            <Field label="Vai trò" hint="Chọn gợi ý hoặc tự gõ vai bất kỳ. Biên kịch AI viết theo vai này.">
              <input className={inputClass} list="vai-tro" value={roleName(c.role)} maxLength={60} placeholder="Ví dụ: Nhân vật chính" onChange={(e) => set({ role: e.target.value })} />
              <datalist id="vai-tro">{ROLE_IDEAS.map((r) => <option key={r} value={r} />)}</datalist>
            </Field>
            <Field label="Giới tính" hint="Dùng để chọn giọng đọc.">
              <Select
                value={c.gender}
                options={[{ value: "", label: "Để app tự đoán" }, { value: "male", label: "Nam" }, { value: "female", label: "Nữ" }]}
                onChange={(v) => set({ gender: v as FilmCharacter["gender"] })}
              />
            </Field>
            <Field label="Tính cách">
              <textarea rows={3} className={inputClass} value={c.personality} maxLength={600} placeholder="Ví dụ: nóng nảy, giữ lời" onChange={(e) => set({ personality: e.target.value })} />
            </Field>
            <Field label="Ngoại hình" hint="Dùng để viết câu lệnh vẽ. Bỏ trống thì AI tự thiết kế.">
              <textarea rows={2} className={inputClass} value={c.appearance} maxLength={600} placeholder="Ví dụ: thân xanh đen, băng trán trắng, khăn quàng xám" onChange={(e) => set({ appearance: e.target.value })} />
            </Field>
            <Field label="Cách xưng hô" hint="Biên kịch AI dựa vào đây để không gọi lẫn lộn giữa các tập.">
              <textarea rows={3} className={inputClass} value={c.address} maxLength={600} placeholder="Ví dụ: xưng ta, gọi sư phụ xưng con" onChange={(e) => set({ address: e.target.value })} />
            </Field>
            <Field label="Trạng thái" hint="Hiện thành nhãn trên thẻ nhân vật. Biên kịch AI không cho người đã chết sống lại vô cớ.">
              <Select
                value={c.condition}
                options={[{ value: "", label: `Tự nhận theo lời ghi bên dưới (${CONDITIONS[conditionOf({ ...c, condition: "" })].toLowerCase()})` }, ...Object.entries(CONDITIONS).map(([value, label]) => ({ value, label }))]}
                onChange={(v) => set({ condition: v as FilmCharacter["condition"] })}
              />
            </Field>
            <Field label="Tình trạng hiện tại">
              <textarea rows={3} className={inputClass} value={c.status} maxLength={600} placeholder="Ví dụ: còn sống, bị thương ở tay" onChange={(e) => set({ status: e.target.value, ...(conditionOf({ condition: "", status: e.target.value }) !== "alive" && { condition: "" }) })} />
            </Field>
          </section>

          <section className="flex flex-col gap-3">
            <h3 className="text-sm font-semibold text-on-surface">Hình nhân vật</h3>
            <CharacterSheet projectId={projectId} character={c} onApply={setLook} />
            {look.mode === "body" && image && <AngleSheet projectId={projectId} character={c} onApply={setLook} />}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              {MODES.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  aria-pressed={look.mode === m.id}
                  onClick={() => m.id !== look.mode && setLook({ mode: m.id, awake_image: null, forms: look.forms.map((f) => ({ ...f, image: null })) })}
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
                <WeaponPicker value={c.weapon} onChange={(weapon) => set({ weapon })} />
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
            <GearEditor character={c} onChange={setLook} />
            <PetEditor projectId={projectId} episodes={film.episodes} pet={look.pet} playing={busy.startsWith("play") ? busy.slice(4) : ""} onPlay={(s) => void playSkill(s, petSkillName(s))} onChange={(pet) => setLook({ pet })} />
          </section>

          <section className="flex flex-col gap-3">
            <h3 className="text-sm font-semibold text-on-surface">Thức tỉnh và các hình thái</h3>
            <p className="text-xs text-on-surface-variant leading-relaxed">
              Mỗi kỹ năng là một hình thái, có màu và hiệu ứng riêng. Trước khi thức tỉnh, nhân vật dùng hình thường ở trên.
              Trong truyện tranh, thêm khung "Thức tỉnh / đổi hình thái" vào lúc bạn muốn.
            </p>
            {!!look.forms.length && look.mode !== "design" && image && (
              <div className="flex flex-wrap items-center gap-3">
                <Btn icon="upload" busy={busy === "awake"} onClick={() => pickAwake("")}>
                  {look.awake_image ? "Đổi hình có dấu ấn" : "Tải hình có dấu ấn"}
                </Btn>
                {look.awake_image && <Btn icon="close" onClick={() => setLook({ awake_image: null })}>Bỏ hình này</Btn>}
                <span className="text-xs text-on-surface-variant flex-1 min-w-48 leading-relaxed">
                  Chỉ cần một hình, cùng dáng và cùng khổ với hình thường. App tự đổi màu dấu ấn theo từng hình thái.
                </span>
              </div>
            )}
            <input
              ref={awakeFile}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              className="hidden"
              onChange={(e) => {
                void upload(e.target.files?.[0], awakeFor.current);
                e.target.value = "";
              }}
            />
            {look.forms.map((f) => (
              <div key={f.id} className={cn("flex flex-col gap-3 rounded-xl border p-3", f.id === shown ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5")}>
                <div className="flex flex-wrap items-end gap-3">
                  <Field label="Hệ">
                    <Select value={f.element} options={ELEMENT_NAMES} onChange={(element) => setForm(f.id, { element, color: ELEMENTS[element].color, style: element === "custom" ? (f.style ?? "lightning") : null })} />
                  </Field>
                  <Field label="Kiểu hiệu ứng">
                    <Select
                      value={f.style ?? (f.element === "custom" ? "lightning" : "")}
                      options={[...(f.element === "custom" ? [] : [{ value: "" as const, label: "Theo hệ" }]), ...STYLE_OPTIONS]}
                      onChange={(style) => setForm(f.id, { style: style || null })}
                    />
                  </Field>
                  <Color label="Màu" value={f.color} onChange={(color) => setForm(f.id, { color })} />
                  <div className="flex-1 min-w-40">
                    <Field label="Tên hình thái">
                      <input className={inputClass} value={f.name} maxLength={40} placeholder="Ví dụ: Lôi Long" onChange={(e) => setForm(f.id, { name: e.target.value })} />
                    </Field>
                  </div>
                </div>
                <Field label="Cách tung chiêu">
                  <Select
                    value={f.move ?? ""}
                    options={[{ value: "" as const, label: `Theo hệ: ${MOVES[moveOf({ ...f, move: null })]}` }, ...(Object.keys(MOVES) as Move[]).map((value) => ({ value, label: MOVES[value] }))]}
                    onChange={(move) => setForm(f.id, { move: move || null })}
                  />
                </Field>
                {isSummon(moveOf(f)) && <SummonPicture projectId={projectId} form={f} move={moveOf(f) as keyof typeof SUMMONS} onChange={(thing) => setForm(f.id, { thing })} />}
                <Field label="Diễn giải" hint="Biên kịch AI đọc phần này để đưa chiêu vào đúng lúc.">
                  <textarea rows={2} className={inputClass} value={f.describe} maxLength={300} placeholder="Ví dụ: đập tay xuống đất, đá trồi lên siết chân đối thủ" onChange={(e) => setForm(f.id, { describe: e.target.value })} />
                </Field>
                <div className="flex flex-wrap items-center gap-2">
                  <Btn icon="play_circle" busy={busy === `play${f.id}`} disabled={!!busy} onClick={() => void playSkill(f, formName(f))}>Xem tung chiêu</Btn>
                  <Btn icon="visibility" disabled={f.id === shown} onClick={() => setShown(f.id)}>{f.id === shown ? "Đang xem" : "Xem thử"}</Btn>
                  <Btn icon="add_reaction" busy={busy === `awake${ICON}${f.id}`} onClick={() => pickAwake(ICON + f.id)}>{f.icon ? "Đổi biểu tượng" : "Tải biểu tượng"}</Btn>
                  {f.icon && <Btn icon="close" onClick={() => setForm(f.id, { icon: null })}>Bỏ biểu tượng</Btn>}
                  {look.mode !== "design" && image && (
                    <Btn icon="upload" busy={busy === `awake${f.id}`} onClick={() => pickAwake(f.id)}>{f.image ? "Đổi hình riêng" : "Tải hình riêng"}</Btn>
                  )}
                  {f.image && <Btn icon="close" onClick={() => setForm(f.id, { image: null })}>Bỏ hình riêng</Btn>}
                  <Btn tone="danger" icon="delete" aria-label="Xoá hình thái" onClick={() => removeForm(f.id)} />
                </div>
              </div>
            ))}
            {look.forms.length < MAX_FORMS && (
              <div><Btn icon="add" onClick={addForm}>Thêm hình thái</Btn></div>
            )}
            {!!look.forms.length && (
              <p className="text-xs text-on-surface-variant">Người bên phải trong hình xem thử là hình thái đang xem. Biểu tượng bạn tải lên sẽ thành dấu ấn trên trán và bay quanh người, vào cả chưởng.
                Muốn kỹ năng ngoài các hệ có sẵn thì chọn hệ Tự tạo.</p>
            )}
          </section>

          {!narration && <section className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-on-surface mr-auto">Lồng tiếng</h3>
              <Btn icon="auto_awesome" busy={busy === "voice"} onClick={autoVoice}>Tự chọn giọng</Btn>
            </div>
            <VoicePicker projectId={projectId} value={c.voice} onChange={(voice) => set({ voice, own_voice: true })} />
            <p className="text-xs text-on-surface-variant leading-relaxed">
              Mỗi nhân vật một giọng riêng nghe thật hơn hẳn. Bạn có thể thêm giọng ở trang Tạo giọng mới.
            </p>
          </section>}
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
