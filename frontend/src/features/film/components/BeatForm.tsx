import { ARRIVALS, CONDITIONS, conditionOf, isCrowd, BEATS, DEATHS, DOINGS, EMOTIONS, FIGHT_MOODS, formName, ITEMS, NEEDS_TARGET, NO_ACTOR, OBSTACLES, PAIRED, NO_PET_SKILL, petBeat, PET_RESULT, petSkillName, newBeat, SOUNDS } from "../options";
import type { Arrival, BeatType, Doing, FilmBase, FilmBeat, Obstacle } from "../types";
import { toast } from "sonner";
import { playSound } from "../api";
import { Pictures } from "./Pictures";
import { Btn, Check, Field, Select } from "./ui";
import { WeaponPicker } from "./WeaponPicker";

interface BeatFormProps {
  beat: FilmBeat;
  project: FilmBase;
  onChange: (patch: Partial<FilmBeat>) => void;
}

const TYPES = Object.fromEntries(Object.entries(BEATS).map(([k, v]) => [k, v.label])) as Record<BeatType, string>;

const OBSTACLE_LABELS = Object.fromEntries(Object.entries(OBSTACLES).map(([k, o]) => [k, o.label])) as Record<Obstacle, string>;
const DOING_LABELS = Object.fromEntries(Object.entries(DOINGS).map(([k, d]) => [k, d.label])) as Record<Doing, string>;

export function BeatForm({ beat, project, onChange }: BeatFormProps) {
  const { characters } = project;
  const people = characters.map((c) => ({ value: c.id, label: conditionOf(c) === "dead" || conditionOf(c) === "missing" ? `${c.name} (${CONDITIONS[conditionOf(c)].toLowerCase()})` : c.name }));
  const pick = (v: string | null) => (v ? people : [{ value: "", label: "Chọn…" }, ...people]);
  const t = beat.type;
  const crowds = new Set(characters.filter((c) => isCrowd(c.role)).map((c) => c.id));

  const forms = characters.find((c) => c.id === beat.who)?.look.forms ?? [];

  const tricks = characters.find((c) => c.id === beat.who)?.look.pet?.skills ?? [];
  const trick = tricks.find((s) => s.id === beat.form) ?? tricks[0];

  const setType = (type: BeatType) => {
    const other = characters.find((c) => c.id !== beat.who)?.id ?? null;
    const fresh = newBeat(type, beat.who ?? characters[0]?.id ?? null, beat.target ?? other);
    if (type === "pet") {
      const ready = petBeat(fresh, characters);
      if (ready) onChange({ ...ready, id: beat.id });
      else toast.error(NO_PET_SKILL);
      return;
    }
    onChange({ ...fresh, id: beat.id, text: type === "say" || type === "narrate" ? beat.text : "" });
  };

  return (
    <div className="grid grid-cols-2 gap-3 pt-3 border-t border-white/10">
      <Field label="Loại khung">
        <Select value={t} options={TYPES} onChange={setType} />
      </Field>
      {!NO_ACTOR.includes(t) && (
        <Field label={t === "pet" ? "Thú cưng của ai" : t === "fight" ? "Người thắng" : t === "say" ? "Người nói" : "Nhân vật"}>
          <Select value={beat.who ?? ""} options={pick(beat.who)} onChange={(who) => onChange({ who: who || null, form: null, ...(who === beat.target ? { target: beat.who } : {}) })} />
        </Field>
      )}
      {NEEDS_TARGET.includes(t) && (t !== "act" || beat.doing === "bow" || PAIRED.includes(beat.doing ?? "look")) && (
        <Field label={t === "say" ? "Nói với" : t === "fight" ? "Người thua" : t === "act" || t === "give" ? "Với ai" : t === "pet" && trick?.does === "heal" ? "Chữa cho" : "Đối thủ"}>
          <Select
            value={beat.target ?? ""}
            options={[...(t === "say" || !beat.target || (t === "pet" && trick?.does === "heal") ? [{ value: "", label: t === "say" ? "Không ai" : t === "pet" && trick?.does === "heal" ? "Chính chủ" : "Chọn…" }] : []), ...people.filter((p) => p.value !== beat.who && (t !== "mob" || p.value === beat.target || crowds.has(p.value)))]}
            onChange={(target) => onChange({ target: target || null })}
          />
        </Field>
      )}
      {t === "say" && (
        <Field label="Cảm xúc">
          <Select value={beat.emotion} options={EMOTIONS} onChange={(emotion) => onChange({ emotion })} />
        </Field>
      )}
      {t === "fight" && (
        <>
          <Field label="Độ dài">
            <Select value={beat.length} options={{ short: "Ngắn (5 đòn)", long: "Dài (10 đòn)" }} onChange={(length) => onChange({ length })} />
          </Field>
          <Field label="Tình thế" hint="Quyết định trận đánh được diễn thế nào.">
            <Select value={beat.mood ?? ""} options={FIGHT_MOODS} onChange={(mood) => onChange({ mood: mood || null })} />
          </Field>
        </>
      )}
      {t === "mob" && (
        <>
          <Field label="Số người" hint={crowds.size ? undefined : "Phim chưa có vai quần chúng. Thêm một nhân vật với vai “Quần chúng”, app nhân hình đó ra thành cả toán."}>
            <Select value={String(Math.min(6, beat.shots))} options={Array.from({ length: 6 }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }))} onChange={(v) => onChange({ shots: Number(v) })} />
          </Field>
          <Field label="Kết cục">
            <Select value={beat.death ? "kill" : "down"} options={{ down: "Chỉ bị đánh gục", kill: "Bị hạ sát" }} onChange={(v) => onChange({ death: v === "kill" ? "pierce" : null })} />
          </Field>
          {!!forms.length && (
            <Field label="Đòn cuối" hint="Chọn một chiêu thì chiêu ấy quét văng cả tốp cuối cùng.">
              <Select value={forms.find((f) => f.id === beat.form)?.id ?? ""} options={[{ value: "", label: "Một vòng kình lực" }, ...forms.map((f) => ({ value: f.id, label: formName(f) }))]} onChange={(form) => onChange({ form: form || null })} />
            </Field>
          )}
        </>
      )}
      {t === "finish" && (
        <Field label="Số phận" hint={beat.death === "clone" ? "Phân thân tan thành khói và biến khỏi cảnh. Người thật vẫn xuất hiện lại được." : beat.death ? "Người này không xuất hiện lại ở các cảnh, các tập sau." : undefined}>
          <Select value={beat.death ?? ""} options={DEATHS} onChange={(death) => onChange({ death: death || null })} />
        </Field>
      )}
      {t === "shoot" && (
        <>
          <Field label="Kết quả">
            <Select value={beat.result === "hit" ? "hit" : "miss"} options={{ miss: "Đối thủ tránh được", hit: "Trúng, bị thương nặng" }} onChange={(result) => onChange({ result })} />
          </Field>
          <Field label="Số phát">
            <Select value={String(beat.shots)} options={Array.from({ length: 10 }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }))} onChange={(v) => onChange({ shots: Number(v) })} />
          </Field>
        </>
      )}
      {t === "pet" && (
        <Field label="Chiêu" hint={!trick ? "Thú cưng của người này chưa có chiêu." : trick.does === "guard" ? "Đối thủ tung chiêu, con thú đỡ trọn cho chủ." : undefined}>
          <Select
            value={trick?.id ?? ""}
            options={trick ? tricks.map((s) => ({ value: s.id, label: petSkillName(s) })) : [{ value: "", label: "Chưa có" }]}
            onChange={(form) => {
              const next = tricks.find((s) => s.id === form);
              if (next) onChange({ form, result: PET_RESULT[next.does], ...(next.does === "heal" ? { target: null } : beat.target ? {} : { target: characters.find((c) => c.id !== beat.who)?.id ?? null }) });
            }}
          />
        </Field>
      )}
      {t === "special" && (
        <>
          {!!forms.length && (
            <Field label="Chiêu">
              <Select
                value={forms.find((f) => f.id === beat.form)?.id ?? ""}
                options={[{ value: "", label: "Theo hình thái đang mang" }, ...forms.map((f) => ({ value: f.id, label: formName(f) }))]}
                onChange={(form) => onChange({ form: form || null })}
              />
            </Field>
          )}
          <Field label="Kết quả">
            <Select value={beat.result === "block" ? "block" : "hit"} options={{ hit: "Trúng, bị thương nặng", block: "Đối thủ đỡ được" }} onChange={(result) => onChange({ result, ...(result === "block" ? { shield: null, area: false } : {}) })} />
          </Field>
          {beat.result !== "block" && (
            <>
              <Field label="Người lao ra đỡ thay">
                <Select
                  value={beat.shield ?? ""}
                  options={[{ value: "", label: "Không ai" }, ...people.filter((p) => p.value !== beat.who && p.value !== beat.target)]}
                  onChange={(shield) => onChange({ shield: shield || null, ...(shield ? { area: false } : {}) })}
                />
              </Field>
              {!beat.shield && <Check checked={beat.area} onChange={(area) => onChange({ area })}>Trúng cả nhóm đứng cạnh</Check>}
            </>
          )}
        </>
      )}
      {(t === "enter" || t === "leave") && (
        <>
          <Field label="Phía">
            <Select value={beat.side} options={{ left: "Bên trái", right: "Bên phải" }} onChange={(side) => onChange({ side })} />
          </Field>
          <Field label={t === "enter" ? "Cách xuất hiện" : "Cách rời đi"}>
            <Select
              value={beat.how ?? (beat.run ? "run" : "walk")}
              options={[{ value: "walk", label: "Đi bộ" }, { value: "run", label: "Chạy" }, ...(Object.keys(ARRIVALS) as Arrival[]).map((k) => ({ value: k as string, label: ARRIVALS[k][t === "enter" ? "come" : "go"] }))]}
              onChange={(v) => onChange({ run: v === "run", how: v in ARRIVALS ? (v as Arrival) : null })}
            />
          </Field>
        </>
      )}
      {t === "awaken" && !!forms.length && (
        <Field label="Hình thái">
          <Select
            value={forms.find((f) => f.id === beat.form)?.id ?? forms[0].id}
            options={forms.map((f) => ({ value: f.id, label: formName(f) }))}
            onChange={(form) => onChange({ form })}
          />
        </Field>
      )}
      {t === "train" && (
        <>
          {!!forms.length && (
            <Field label="Dùng chiêu">
              <Select
                value={forms.find((f) => f.id === beat.form)?.id ?? ""}
                options={[{ value: "", label: "Chém bằng vũ khí" }, ...forms.map((f) => ({ value: f.id, label: formName(f) }))]}
                onChange={(form) => onChange({ form: form || null })}
              />
            </Field>
          )}
          <Field label="Đánh vào">
            <Select
              value={beat.obstacle ?? "auto"}
              options={{ auto: "App tự hiểu theo lời thoại", ...OBSTACLE_LABELS }}
              onChange={(obstacle) => onChange({ obstacle: obstacle === "auto" ? null : obstacle })}
            />
          </Field>
          <Field label="Kết quả">
            <Select value={beat.result === "block" ? "block" : "hit"} options={beat.obstacle ? { hit: OBSTACLES[beat.obstacle].hit, block: OBSTACLES[beat.obstacle].block } : { hit: "Phá được", block: "Không phá được, bị dội lại" }} onChange={(result) => onChange({ result })} />
          </Field>
        </>
      )}
      {t === "narrate" && (
        <Pictures project={project} text={beat.text} value={beat.pics} onChange={(pics) => onChange({ pics })} />
      )}
      {t === "give" && (
        <Field label="Món đồ">
          <Select value={beat.item ?? "pouch"} options={ITEMS} onChange={(item) => onChange({ item })} />
        </Field>
      )}
      {t === "act" && (
        <Field label="Làm gì">
          <Select value={beat.doing ?? "look"} options={DOING_LABELS} onChange={(doing) => onChange({ doing, way: null, target: doing === "bow" || PAIRED.includes(doing) ? beat.target ?? characters.find((c) => c.id !== beat.who)?.id ?? null : null })} />
        </Field>
      )}
      {t === "act" && beat.doing === "walk" && (
        <Field label="Đi về hướng">
          <Select
            value={beat.way ?? "auto"}
            options={{ auto: "Theo chuyến đi (tự nhớ)", right: "Sang phải", left: "Sang trái (quay về)" }}
            onChange={(way) => onChange({ way: way === "auto" ? null : way })}
          />
        </Field>
      )}
      {t === "get_weapon" && (
        <Field label="Cầm">
          <WeaponPicker value={beat.weapon} onChange={(weapon) => onChange({ weapon })} />
        </Field>
      )}
      {t === "wait" && (
        <>
          <Field label={`Dài ${beat.seconds} giây`}>
            <input type="range" min={0.5} max={6} step={0.5} value={beat.seconds} className="accent-primary h-10" onChange={(e) => onChange({ seconds: Number(e.target.value) })} />
          </Field>
          <Field label="Hiệu ứng cảnh (cả hình lẫn tiếng, xảy ra trước câu nói sau)">
            <Select value={beat.sound ?? ""} options={{ "": "Không có", ...SOUNDS }} onChange={(sound) => onChange({ sound: sound || null })} />
          </Field>
          {beat.sound && (
            <Btn icon="volume_up" className="self-end" onClick={() => playSound(beat.sound!).catch(() => toast.error("Chưa phát được tiếng này."))}>Nghe thử</Btn>
          )}
        </>
      )}
      {t !== "narrate" && t !== "wait" && (
        <details className="col-span-2">
          <summary className="cursor-pointer text-sm text-on-surface-variant">Khung vẽ{beat.frames?.length ? ` (${beat.frames.length})` : ""}</summary>
          <div className="pt-2">
            <Field label="Mỗi dòng một khung hình" hint="Lời tả dáng và vẻ mặt cho máy vẽ, viết bằng tiếng Anh. Tối đa 8 dòng.">
              <textarea
                key={beat.id}
                rows={Math.min(10, Math.max(3, (beat.frames?.length ?? 0) * 2))}
                defaultValue={beat.frames?.join("\n") ?? ""}
                className="w-full rounded-lg bg-black/20 border border-white/10 p-2 text-sm leading-relaxed"
                onBlur={(e) => {
                  const frames = e.target.value.split("\n").map((x) => x.trim().slice(0, 600)).filter(Boolean).slice(0, 8);
                  if (frames.join("\n") !== (beat.frames ?? []).join("\n")) onChange({ frames });
                }}
              />
            </Field>
          </div>
        </details>
      )}
    </div>
  );
}
