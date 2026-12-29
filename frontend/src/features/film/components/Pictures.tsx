import { useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { ACTS, BACKGROUNDS, isAct, MAX_PICS, MURALS } from "../options";
import { useRelated } from "../useRelated";
import type { FilmBase, Picture, Sign } from "../types";
import { PlacePicker, PlaceThumb } from "./PlacePicker";
import { Btn, Field, Icon, inputClass } from "./ui";

interface PicturesProps {
  project: FilmBase;
  text: string;
  value: Picture[];
  onChange: (pics: Picture[]) => void;
}

/** Lựa chọn để mở danh sách hoạt cảnh đầy đủ. */
const MORE = "more";
const EMPTY: Picture = { place: "sunset", sign: null, who: null, target: null, image: null, image_frame: null };

/** Các hình chiếu lần lượt trong lúc người kể chuyện nói. */
export function Pictures({ project, text, value, onChange }: PicturesProps) {
  const [at, setAt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [all, setAll] = useState(false);
  const { signs } = useRelated(project.id, text);
  const k = Math.min(at, value.length - 1);
  const pic = value[k];
  const name = (id: string | null) => project.characters.find((c) => c.id === id)?.name ?? "nhân vật của phim";
  const set = (patch: Partial<Picture>) => onChange(value.map((p, i) => (i === k ? { ...p, ...patch } : p)));
  const title = (p: Picture) => {
    if (p.image) return "Ảnh của bạn";
    if (isAct(p.sign)) return `${ACTS[p.sign][0]}: ${name(p.who)}`;
    return p.sign ? MURALS[p.sign] : p.place ? BACKGROUNDS[p.place] : "Nơi của cảnh này";
  };
  const offer = (id: string) => all || id === pic?.sign || signs.includes(id as Sign);
  const acts = Object.entries(ACTS).filter(([id]) => offer(id));
  const murals = Object.entries(MURALS).filter(([id]) => offer(id));
  const add = () => {
    onChange([...value, { ...EMPTY, place: pic?.place ?? "sunset" }]);
    setAt(value.length);
  };
  const guess = async () => {
    setBusy(true);
    try {
      const { pics } = await filmApi.suggestPictures(project.id, text);
      if (pics.length) {
        onChange(pics);
        setAt(0);
      } else toast.info("Câu này chưa có chữ nào app nhận ra. Bạn bấm Thêm hình để tự chọn nhé.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const move = (by: number) => {
    const next = [...value];
    [next[k], next[k + by]] = [next[k + by], next[k]];
    onChange(next);
    setAt(k + by);
  };

  return (
    <div className="col-span-2 flex flex-col gap-3">
      <span className="text-xs font-medium text-on-surface-variant">Hình minh hoạ, chiếu lần lượt trong lúc kể</span>
      {!value.length && <p className="text-xs text-on-surface-variant">Chưa có hình nào: lúc kể vẫn thấy cảnh đang diễn ra.</p>}
      {!!value.length && (
        <div className="grid grid-cols-2 gap-2">
          {value.map((p, i) => (
            <button
              key={i}
              type="button"
              aria-pressed={i === k}
              onClick={() => setAt(i)}
              className={cn("relative aspect-video overflow-hidden rounded-lg border-2 text-left cursor-pointer focus-visible:outline-2 focus-visible:outline-primary", i === k ? "border-primary" : "border-transparent hover:border-white/40")}
            >
              {p.image ? <img src={filmApi.fileUrl(project.id, p.image)} alt="" className="absolute inset-0 size-full object-cover" /> : <PlaceThumb id={p.place ?? "sunset"} />}
              <span className="absolute left-1 top-1 rounded bg-black/70 px-2 text-xs font-semibold text-white">{i + 1}</span>
              <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 to-transparent px-2 pt-4 pb-1 text-xs text-white line-clamp-2">{title(p)}</span>
            </button>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <Btn icon="auto_awesome" busy={busy} disabled={!text.trim()} onClick={guess}>Chọn theo câu kể</Btn>
        {value.length < MAX_PICS && <Btn icon="add_photo_alternate" onClick={add}>Thêm hình</Btn>}
      </div>
      {pic && (
        <div className="flex flex-col gap-3 rounded-xl border border-white/10 bg-white/5 p-3">
          <div className="flex items-center gap-1">
            <span className="mr-auto text-sm font-semibold text-on-surface">Hình {k + 1}</span>
            <Btn tone="ghost" icon="arrow_back" aria-label="Chiếu sớm hơn" disabled={k === 0} onClick={() => move(-1)} />
            <Btn tone="ghost" icon="arrow_forward" aria-label="Chiếu muộn hơn" disabled={k === value.length - 1} onClick={() => move(1)} />
            <Btn tone="danger" icon="delete" aria-label={`Bỏ hình ${k + 1}`} onClick={() => { onChange(value.filter((_, i) => i !== k)); setAt(Math.max(0, k - 1)); }} />
          </div>
          {!pic.image && (
            <Field label="Trong hình có gì">
              <select
                className={cn(inputClass, "cursor-pointer")}
                value={pic.sign ?? ""}
                onChange={(e) => e.target.value === MORE ? setAll(true) : set({ sign: (e.target.value || null) as Sign | null, ...(isAct(e.target.value as Sign) ? {} : { who: null, target: null }) })}
              >
                <option value="">Chỉ có phong cảnh</option>
                {!!acts.length && <optgroup label="Nhân vật diễn">
                  {acts.map(([id, [label]]) => <option key={id} value={id}>{label}</option>)}
                </optgroup>}
                {!!murals.length && <optgroup label="Tranh động">
                  {murals.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
                </optgroup>}
                {!all && <option value={MORE}>Xem hoạt cảnh khác…</option>}
              </select>
            </Field>
          )}
          {!pic.image && isAct(pic.sign) && (
            <div className="grid grid-cols-2 gap-3">
              {([["who", ACTS[pic.sign][1]], ["target", ACTS[pic.sign][2]]] as const).map(([key, label]) => label && (
                <Field key={key} label={label}>
                  <select className={cn(inputClass, "cursor-pointer")} value={pic[key] ?? ""} onChange={(e) => set({ [key]: e.target.value || null })}>
                    <option value="">{key === "target" && pic.sign === "journey" ? "Đi một mình" : key === "target" ? "Chưa chọn: app lấy đối thủ gần nhất" : "Chưa chọn: app lấy nhân vật chính"}</option>
                    {project.characters.filter((c) => c.id !== pic[key === "who" ? "target" : "who"]).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                </Field>
              ))}
            </div>
          )}
          <span className="flex items-center gap-1 text-xs font-medium text-on-surface-variant"><Icon name="landscape" className="text-base" /> Ở đâu, hoặc dùng ảnh của bạn</span>
          <PlacePicker
            key={k}
            projectId={project.id}
            use="narrate"
            about={text}
            aspect={project.aspect}
            value={pic.place}
            image={pic.image}
            frame={pic.image_frame}
            onChange={({ place, image, frame }) => set({ ...(place !== undefined && { place }), ...(image !== undefined && { image }), ...(frame !== undefined && { image_frame: frame }) })}
          />
        </div>
      )}
    </div>
  );
}
