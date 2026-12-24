import { useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { roleName, WEAPONS } from "../options";
import type { FilmOverview, Weapon } from "../types";
import { Btn, Modal } from "./ui";
import { WeaponPicker } from "./WeaponPicker";

interface ChooseWeaponsProps {
  film: FilmOverview;
  onDone: (p: FilmOverview) => void;
}

/** Bảng vũ khí của cả phim: nhờ AI chọn hoặc tự chọn từng người, xem lại rồi mới lưu. */
export function ChooseWeapons({ film, onDone }: ChooseWeaponsProps) {
  const [open, setOpen] = useState(false);
  const [picks, setPicks] = useState<Record<string, Weapon>>({});
  const [advice, setAdvice] = useState<Record<string, { weapon: Weapon; why: string }>>({});
  const [busy, setBusy] = useState<"" | "ai" | "save">("");

  const changed = film.characters.filter((c) => (picks[c.id] ?? c.weapon) !== c.weapon);
  const pick = (id: string, weapon: Weapon) => setPicks((p) => ({ ...p, [id]: weapon }));
  const show = () => {
    setPicks({});
    setAdvice({});
    setOpen(true);
  };

  const work = async (key: "ai" | "save", fn: () => Promise<void>) => {
    setBusy(key);
    try {
      await fn();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };
  const ask = () => work("ai", async () => {
    const { weapons } = await filmApi.suggestWeapons(film.id);
    setAdvice(Object.fromEntries(weapons.map((w) => [w.id, w])));
    // Món người dùng đã tự chọn thì giữ, AI chỉ điền các người còn lại
    setPicks((p) => ({ ...p, ...Object.fromEntries(weapons.filter((w) => !p[w.id] || p[w.id] === advice[w.id]?.weapon).map((w) => [w.id, w.weapon])) }));
  });
  const save = () => work("save", async () => {
    onDone(await filmApi.saveWeapons(film.id, changed.map((c) => ({ id: c.id, weapon: picks[c.id] }))));
    toast.success(`Đã đổi vũ khí cho ${changed.length} nhân vật.`);
    setOpen(false);
  });

  return (
    <>
      <Btn icon="swords" disabled={!film.characters.length} onClick={show}>Chọn vũ khí</Btn>
      {open && (
        <Modal
          title="Vũ khí của từng nhân vật"
          onClose={() => setOpen(false)}
          footer={<><Btn onClick={() => setOpen(false)}>Thôi</Btn><Btn tone="primary" icon="check" busy={busy === "save"} disabled={!changed.length || !!busy} onClick={save}>{changed.length ? `Lưu ${changed.length} thay đổi` : "Chưa đổi gì"}</Btn></>}
        >
          <div className="flex flex-col gap-4">
            <p className="text-sm text-on-surface-variant leading-relaxed">
              Bấm vào ô vũ khí để tự chọn, hoặc nhờ AI chọn món hợp vai trò, tính cách và chiêu thức. Bấm lưu thì mới đổi.
              Cảnh đã dựng video có người đổi vũ khí sẽ phải dựng lại.
            </p>
            <Btn icon="auto_awesome" className="self-start" busy={busy === "ai"} disabled={!!busy} onClick={ask}>{busy === "ai" ? "AI đang chọn" : "AI chọn giúp"}</Btn>
            {film.characters.map((c) => {
              const now = picks[c.id] ?? c.weapon;
              const tip = advice[c.id];
              const moved = now !== c.weapon;
              return (
                <div key={c.id} className={cn("grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl border p-3", moved ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5")}>
                  <div className="flex flex-col gap-1 min-w-0 text-xs text-on-surface-variant leading-relaxed">
                    <span className="text-sm font-semibold text-on-surface">{c.name}</span>
                    {c.role && <span>{roleName(c.role)}</span>}
                    {tip && now === tip.weapon && tip.why && <span className="text-on-surface">AI: {tip.why}</span>}
                  </div>
                  <div className="flex flex-col gap-1 min-w-0">
                    <WeaponPicker value={now} onChange={(w) => pick(c.id, w)} />
                    <div className="flex flex-wrap gap-x-4 text-xs">
                      {moved && <button type="button" className="py-1 text-primary hover:underline cursor-pointer" onClick={() => pick(c.id, c.weapon)}>Giữ món cũ: {WEAPONS[c.weapon] ?? c.weapon}</button>}
                      {tip && now !== tip.weapon && <button type="button" className="py-1 text-primary hover:underline cursor-pointer" onClick={() => pick(c.id, tip.weapon)}>Theo AI: {WEAPONS[tip.weapon] ?? tip.weapon}</button>}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </Modal>
      )}
    </>
  );
}
