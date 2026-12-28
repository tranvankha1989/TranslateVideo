import { useRef, useState } from "react";
import { toast } from "sonner";
import { filmApi } from "../api";
import { clipboardImage } from "../clipboard";
import { ELEMENTS, MAX_PET_SKILLS, MOVES, newPetSkill, PET_DOES, PET_MOVES, PET_WAYS, petPrompt } from "../options";
import type { EpisodeCard, FilmPet, PetSkill } from "../types";
import { Btn, Field, inputClass, Select } from "./ui";

interface PetEditorProps {
  projectId: string;
  episodes: EpisodeCard[];
  pet: FilmPet | null | undefined;
  /** Mã chiêu đang vẽ đoạn xem thử. */
  playing: string;
  onPlay: (skill: PetSkill) => void;
  onChange: (pet: FilmPet | null) => void;
}

const SIZES = { "0.7": "Nhỏ", "1": "Vừa", "1.5": "Lớn", "2.2": "Rất lớn" };

const ELEMENT_NAMES = Object.fromEntries(Object.entries(ELEMENTS).map(([k, e]) => [k, e.label])) as Record<PetSkill["element"], string>;

/** Thú cưng đi theo nhân vật: tả con vật → chép câu lệnh cho AI vẽ → dán hình. */
export function PetEditor({ projectId, episodes, pet, playing, onPlay, onChange }: PetEditorProps) {
  const [busy, setBusy] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  // Tập sắp viết: ngay sau tập cuối cùng đã có cảnh
  const next = episodes.reduce((n, e, i) => (e.scenes ? i + 2 : n), 1);

  if (!pet) {
    return (
      <Btn icon="pets" className="self-start" onClick={() => onChange({ name: "", way: "run", describe: "", image: null, size: 1, skills: [], since: next })}>Thêm thú cưng</Btn>
    );
  }
  const last = Math.max(next, episodes.length, pet.since);
  const starts = Object.fromEntries(Array.from({ length: last }, (_, i) => [String(i + 1), `Tập ${i + 1}`]));
  const set = (patch: Partial<FilmPet>) => onChange({ ...pet, ...patch });

  const setSkill = (id: string, patch: Partial<PetSkill>) => set({ skills: pet.skills.map((s) => (s.id === id ? { ...s, ...patch } : s)) });

  const take = async (file: File | undefined) => {
    if (!file || busy) return;
    setBusy(true);
    try {
      set({ image: (await filmApi.upload(projectId, "thing", file)).file });
      toast.success("Đã nhận hình thú cưng. Bấm Lưu để dùng trong phim.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(petPrompt(pet));
      toast.success("Đã chép câu lệnh. Dán vào Gemini hoặc ChatGPT.");
    } catch {
      toast.error("Không chép được. Hãy thử lại.");
    }
  };

  return (
    <div
      tabIndex={-1}
      className="flex flex-col gap-4 rounded-xl border border-white/10 bg-white/5 p-4 outline-none focus:border-primary/40"
      onPaste={(e) => {
        const file = [...e.clipboardData.files].find((f) => f.type.startsWith("image/"));
        if (!file) return;
        e.preventDefault();
        e.nativeEvent.stopPropagation(); // không để khung hình nhân vật nhận nhầm hình này
        void take(file);
      }}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => { e.preventDefault(); e.stopPropagation(); void take(e.dataTransfer.files[0]); }}
    >
      <div className="flex items-start gap-4">
        {pet.image && <img src={filmApi.fileUrl(projectId, pet.image)} alt={pet.name || "Thú cưng"} className="h-24 w-24 shrink-0 rounded-lg bg-white/80 object-contain" />}
        <div className="flex flex-col gap-1">
          <p className="text-sm font-medium text-on-surface">Thú cưng</p>
          <p className="text-xs text-on-surface-variant leading-relaxed">
            Đi theo nhân vật trong mọi cảnh kể từ tập đã chọn, các tập trước giữ nguyên. {pet.image ? "" : "Chưa có hình thì chưa hiện trong phim."}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-end gap-4">
        <Field label="Tên"><input className={inputClass} value={pet.name} maxLength={40} placeholder="Ví dụ: Tiểu Bạch" onChange={(e) => set({ name: e.target.value })} /></Field>
        <Field label="Cách đi theo"><Select value={pet.way} options={PET_WAYS} onChange={(way) => set({ way })} /></Field>
        <Field label="Cỡ"><Select value={String(pet.size)} options={SIZES} onChange={(v) => set({ size: Number(v) })} /></Field>
        {last > 1 && <Field label="Có mặt từ"><Select value={String(pet.since)} options={starts} onChange={(v) => set({ since: Number(v) })} /></Field>}
      </div>
      <Field label="Loài và ngoại hình" hint="Dùng để viết câu lệnh vẽ. Đổi cách đi theo thì nên vẽ lại cho đúng tư thế.">
        <textarea rows={2} className={inputClass} value={pet.describe} maxLength={400} placeholder="Ví dụ: cáo trắng nhỏ, tai to, đuôi xù có chóp xanh lam" onChange={(e) => set({ describe: e.target.value })} />
      </Field>
      <div className="flex flex-wrap gap-2">
        <Btn icon="content_copy" onClick={() => void copy()}>Chép câu lệnh vẽ</Btn>
        <Btn tone="primary" icon="content_paste" busy={busy} onClick={() => void clipboardImage().then(take)}>{pet.image ? "Dán hình khác" : "Dán hình"}</Btn>
        <input ref={picker} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void take(e.target.files?.[0]); e.target.value = ""; }} />
        <Btn icon="image" disabled={busy} onClick={() => picker.current?.click()}>Hoặc chọn file hình</Btn>
        <Btn icon="close" onClick={() => onChange(null)}>Bỏ thú cưng</Btn>
      </div>
      <div className="flex flex-col gap-1">
        <p className="text-sm font-medium text-on-surface">Chiêu của thú cưng</p>
        <p className="text-xs text-on-surface-variant leading-relaxed">Con thú tự lao lên ra tay, kể cả khi chủ đã gục. AI viết kịch bản sẽ dùng vào lúc ngặt nghèo, hoặc bạn thêm khung “Thú cưng ra tay”.</p>
        {!pet.image && !!pet.skills.length && <p className="text-xs text-primary leading-relaxed">Con thú chưa có hình nên trong phim chỉ thấy chiêu, không thấy con vật. Thêm hình ở trên trước khi dựng.</p>}
      </div>
      {pet.skills.map((s) => (
        <div key={s.id} className="flex flex-col gap-3 rounded-lg border border-white/10 p-3">
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Công dụng"><Select value={s.does} options={PET_DOES} onChange={(does) => setSkill(s.id, { does, move: does === "attack" ? "beam" : null })} /></Field>
            <Field label="Hệ"><Select value={s.element} options={ELEMENT_NAMES} onChange={(element) => setSkill(s.id, { element, color: ELEMENTS[element].color, style: element === "custom" ? "lightning" : null })} /></Field>
            <Field label="Màu"><input type="color" value={s.color} onChange={(e) => setSkill(s.id, { color: e.target.value })} className="h-10 w-14 cursor-pointer rounded-lg border border-white/10 bg-transparent p-1" /></Field>
            <div className="min-w-40 flex-1">
              <Field label="Tên chiêu"><input className={inputClass} value={s.name} maxLength={40} placeholder="Ví dụ: Kim Quang Pháo" onChange={(e) => setSkill(s.id, { name: e.target.value })} /></Field>
            </div>
          </div>
          {s.does === "attack" && (
            <Field label="Cách tung chiêu"><Select value={s.move ?? "beam"} options={PET_MOVES.map((value) => ({ value, label: MOVES[value] }))} onChange={(move) => setSkill(s.id, { move })} /></Field>
          )}
          <Field label="Diễn giải" hint="Biên kịch AI đọc phần này để dùng chiêu đúng lúc.">
            <input className={inputClass} value={s.describe} maxLength={300} placeholder="Ví dụ: há miệng phun luồng sáng vàng" onChange={(e) => setSkill(s.id, { describe: e.target.value })} />
          </Field>
          <div className="flex flex-wrap gap-2">
            <Btn icon="play_circle" busy={playing === s.id} disabled={!!playing} onClick={() => onPlay(s)}>Xem tung chiêu</Btn>
            <Btn tone="danger" icon="delete" onClick={() => set({ skills: pet.skills.filter((x) => x.id !== s.id) })}>Xóa chiêu</Btn>
          </div>
        </div>
      ))}
      {pet.skills.length < MAX_PET_SKILLS && <Btn icon="add" className="self-start" onClick={() => set({ skills: [...pet.skills, newPetSkill(pet.skills)] })}>Thêm chiêu</Btn>}
    </div>
  );
}
