import { useState } from "react";
import sheet from "@/assets/film/phukien.webp";
import { cn } from "@/lib/utils";
import { CAPES, GEAR, GEAR_GROUPS, gearColor, gearFor, gearName, MAX_GEAR, newGear, suggestGear } from "../gear";
import type { FilmCharacter, FilmGear, FilmLook, GearKind } from "../types";
import { Btn, Check, Icon, Modal } from "./ui";

const COLS = 8;
const ROWS = Math.ceil((GEAR.length + CAPES.length) / COLS);

function Tile({ index, className }: { index: number; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn("block bg-no-repeat", className)}
      style={{
        backgroundImage: `url(${sheet})`,
        backgroundSize: `${COLS * 100}% ${ROWS * 100}%`,
        backgroundPosition: `${((index % COLS) / (COLS - 1)) * 100}% ${(Math.floor(index / COLS) / (ROWS - 1)) * 100}%`,
      }}
    />
  );
}

const gearIndex = (kind: GearKind) => GEAR.findIndex(([k]) => k === kind);
const tile = (on: boolean) => cn(
  "flex flex-col items-center gap-1 rounded-xl border p-2 text-center text-xs text-on-surface cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-primary",
  on ? "border-primary bg-primary/10" : "border-white/10 bg-white/5 hover:bg-white/10",
);

function Swatch({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <label className="flex items-center gap-2 text-xs text-on-surface-variant">
      {label}
      <input type="color" value={value} onChange={(e) => onChange(e.target.value)} className="h-10 w-12 rounded-lg bg-surface-dim border border-white/10 p-1 cursor-pointer" />
    </label>
  );
}

interface GearEditorProps {
  character: FilmCharacter;
  onChange: (patch: Partial<FilmLook>) => void;
}

/** Áo choàng và các món phụ kiện app tự vẽ lên nhân vật. */
export function GearEditor({ character, onChange }: GearEditorProps) {
  const [picking, setPicking] = useState(false);
  const [open, setOpen] = useState<GearKind | null>(null);
  const look = character.look;
  const gear = look.gear.filter((g) => gearFor(look.mode).some(([k]) => k === g.kind));
  const worn = (kind: GearKind) => gear.some((g) => g.kind === kind);
  const toggle = (kind: GearKind) => onChange({ gear: worn(kind) ? gear.filter((g) => g.kind !== kind) : [...gear, newGear(kind)] });
  const tune = (kind: GearKind, patch: Partial<FilmGear>) => onChange({ gear: gear.map((g) => (g.kind === kind ? { ...g, ...patch } : g)) });

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-white/10 p-4">
      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <Check checked={!!look.cape} onChange={(on) => onChange({ cape: on ? "#3c4658" : null })}>Áo choàng bay</Check>
          {look.cape && <Swatch label="Màu áo" value={look.cape} onChange={(cape) => onChange({ cape })} />}
          {look.cape && look.cape_style && look.cape_style !== "feather" && look.cape_style !== "flame" && (
            <Swatch label="Màu viền" value={look.cape_trim ?? "#e8be60"} onChange={(cape_trim) => onChange({ cape_trim })} />
          )}
        </div>
        {look.cape && (
          <div className="grid grid-cols-[repeat(auto-fill,minmax(5.5rem,1fr))] gap-2" role="group" aria-label="Mẫu áo choàng">
            {CAPES.map(([style, name], i) => (
              <button key={name} type="button" aria-pressed={look.cape_style === style} onClick={() => onChange({ cape_style: style })} className={tile(look.cape_style === style)}>
                <Tile index={GEAR.length + i} className="size-16" />
                {name}
              </button>
            ))}
          </div>
        )}
        {look.cape && look.mode === "body" && (
          <p className="text-xs text-on-surface-variant leading-relaxed">App bỏ áo choàng có sẵn trong hình và vẽ áo choàng bay theo gió.</p>
        )}
      </div>

      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h4 className="text-sm font-medium text-on-surface mr-auto">Phụ kiện {gear.length > 0 && `(${gear.length}/${MAX_GEAR})`}</h4>
          <Btn icon="auto_awesome" onClick={() => onChange({ gear: suggestGear(character) })}>Chọn giúp tôi</Btn>
          <Btn icon="add" onClick={() => setPicking(true)}>Thêm phụ kiện</Btn>
        </div>
        {!gear.length && <p className="text-xs text-on-surface-variant leading-relaxed">Mũ mão, mặt nạ, cánh, giáp vai, đai lụa... app tự vẽ và cho cử động theo nhân vật.</p>}
        {gear.map((g) => (
          <div key={g.kind} className="flex flex-col gap-2 rounded-xl border border-white/10 bg-white/5 p-2">
            <div className="flex flex-wrap items-center gap-2">
              <Tile index={gearIndex(g.kind)} className="size-12 shrink-0" />
              <span className="text-sm text-on-surface mr-auto">{gearName(g.kind)}</span>
              <Swatch label="Màu" value={gearColor(g)} onChange={(color) => tune(g.kind, { color })} />
              <Btn tone="ghost" icon="tune" aria-expanded={open === g.kind} aria-label={`Chỉnh ${gearName(g.kind)}`} onClick={() => setOpen(open === g.kind ? null : g.kind)} />
              <Btn tone="danger" icon="delete" aria-label={`Bỏ ${gearName(g.kind)}`} onClick={() => toggle(g.kind)} />
            </div>
            {open === g.kind && (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-x-4 gap-y-2 px-2 pb-2">
                <Slide label={`Cỡ ${Math.round(g.size * 100)}%`} min={0.4} max={2.2} value={g.size} onChange={(size) => tune(g.kind, { size })} />
                <Slide label="Xuống thấp / lên cao" min={-2} max={2} value={g.y} onChange={(y) => tune(g.kind, { y })} />
                <Slide label="Ra sau / ra trước" min={-2} max={2} value={g.x} onChange={(x) => tune(g.kind, { x })} />
              </div>
            )}
          </div>
        ))}
      </div>

      {picking && (
        <Modal title="Kho phụ kiện" wide onClose={() => setPicking(false)} footer={<Btn tone="primary" icon="check" onClick={() => setPicking(false)}>Xong</Btn>}>
          <div className="flex flex-col gap-6">
            <p className="text-sm text-on-surface-variant">Bấm để đeo hoặc bỏ, tối đa {MAX_GEAR} món. Đang đeo {gear.length} món.</p>
            {GEAR_GROUPS.map(([id, label]) => (
              <section key={id} className="flex flex-col gap-3">
                <h3 className="text-sm font-semibold text-on-surface">{label}</h3>
                <div className="grid grid-cols-[repeat(auto-fill,minmax(7rem,1fr))] gap-2">
                  {gearFor(look.mode).filter(([, , group]) => group === id).map(([kind, name]) => (
                    <button key={kind} type="button" aria-pressed={worn(kind)} disabled={!worn(kind) && gear.length >= MAX_GEAR} onClick={() => toggle(kind)} className={tile(worn(kind))}>
                      <Tile index={gearIndex(kind)} className="size-20" />
                      <span className="inline-flex items-center gap-1">{worn(kind) && <Icon name="check" className="text-sm text-primary" />}{name}</span>
                    </button>
                  ))}
                </div>
              </section>
            ))}
          </div>
        </Modal>
      )}
    </div>
  );
}

function Slide({ label, min, max, value, onChange }: { label: string; min: number; max: number; value: number; onChange: (v: number) => void }) {
  return (
    <label className="flex flex-col gap-1 text-xs text-on-surface-variant">
      {label}
      <input type="range" min={min} max={max} step={0.05} value={value} className="accent-primary h-8" onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}
