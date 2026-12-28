import { useState } from "react";
import sheet from "@/assets/film/vukhi.webp";
import { cn } from "@/lib/utils";
import { toast } from "sonner";
import { filmApi } from "../api";
import { isOwn, putArsenal, useArsenal } from "../arsenal";
import { WEAPON_GROUPS, WEAPON_LIST, weaponName, WEAPONS } from "../options";
import type { Weapon } from "../types";
import { AddWeapon } from "./AddWeapon";
import { Btn, Icon, inputClass, Modal } from "./ui";

const COLS = 8;
const ROWS = Math.ceil(WEAPON_LIST.length / COLS);

export function WeaponIcon({ id, className }: { id: Weapon; className?: string }) {
  if (isOwn(id)) return <img src={filmApi.weaponUrl(id)} alt="" className={cn("object-contain", className)} />;
  const i = WEAPON_LIST.findIndex(([k]) => k === id);
  if (i < 0) return <span className={cn("flex items-center justify-center", className)}><Icon name={id === "guns" ? "target" : "back_hand"} className="text-on-surface-variant" /></span>;
  return (
    <span
      aria-hidden
      className={cn("block bg-no-repeat", className)}
      style={{
        backgroundImage: `url(${sheet})`,
        backgroundSize: `${COLS * 100}% ${ROWS * 100}%`,
        backgroundPosition: `${((i % COLS) / (COLS - 1)) * 100}% ${(Math.floor(i / COLS) / (ROWS - 1)) * 100}%`,
      }}
    />
  );
}

/** Ô chọn vũ khí: bấm vào thì mở cả kho kèm hình. */
export function WeaponPicker({ value, onChange }: { value: Weapon; onChange: (v: Weapon) => void }) {
  const [open, setOpen] = useState(false);
  const [find, setFind] = useState("");
  const [adding, setAdding] = useState(false);
  const [tidy, setTidy] = useState(false); // đang xóa bớt món
  const { own, hidden } = useArsenal();
  const want = find.trim().toLowerCase();
  const pick = (v: Weapon) => {
    onChange(v);
    setOpen(false);
  };
  const gone = new Set(hidden);
  const hide = async (ids: Weapon[]) => {
    try {
      putArsenal(await filmApi.hideWeapons(ids));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const groups: [string, string, [Weapon, string][]][] = [
    ["rieng", "Vũ khí riêng", own.map((w) => [w.id, w.name])],
    ...WEAPON_GROUPS.map(([id, label]): [string, string, [Weapon, string][]] => [id, label, WEAPON_LIST.filter(([, , g]) => g === id).map(([k, name]) => [k, name])]),
    ["khac", "Khác", [["none", WEAPONS.none], ["guns", WEAPONS.guns]]],
  ];
  const shown = groups
    .map(([id, label, list]) => [id, label, list.filter(([k, name]) => !gone.has(k) && (!want || `${label} ${name}`.toLowerCase().includes(want)))] as const)
    .filter(([, , list]) => list.length);

  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className={cn(inputClass, "flex items-center gap-2 text-left cursor-pointer min-h-10 py-1 hover:border-white/25")}>
        <WeaponIcon id={value} className="size-8 shrink-0" />
        <span className="truncate flex-1">{weaponName(value)}</span>
        <Icon name="expand_more" className="text-on-surface-variant" />
      </button>
      {open && (
        <Modal title="Kho vũ khí" wide onClose={() => setOpen(false)}>
          <div className="flex flex-col gap-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <input autoFocus value={find} placeholder="Tìm theo tên, ví dụ: thương, cung, pháp trượng" aria-label="Tìm vũ khí" className={cn(inputClass, "max-w-md")} onChange={(e) => setFind(e.target.value)} />
              <div className="flex flex-wrap gap-2">
                <Btn tone="primary" icon="add" onClick={() => setAdding(true)}>Thêm vũ khí</Btn>
                <Btn icon={tidy ? "check" : "delete"} onClick={() => setTidy(!tidy)}>{tidy ? "Xong" : "Xóa bớt"}</Btn>
              </div>
            </div>
            {tidy && <p className="text-sm text-on-surface-variant leading-relaxed">Bấm vào món muốn xóa khỏi kho. Phim đang dùng món đó không bị ảnh hưởng, và lấy lại được ở cuối trang.</p>}
            {!shown.length && <p className="text-sm text-on-surface-variant">Không có vũ khí nào tên như vậy.</p>}
            {shown.map(([id, label, list]) => (
              <section key={id} className="flex flex-col gap-3">
                <h3 className="text-sm font-semibold text-on-surface">{label}</h3>
                <div className="grid grid-cols-[repeat(auto-fill,minmax(7rem,1fr))] gap-2">
                  {list.map(([k, name]) => (
                    <button
                      key={k}
                      type="button"
                      aria-pressed={!tidy && k === value}
                      aria-label={tidy ? `Xóa ${name} khỏi kho` : undefined}
                      disabled={tidy && id === "khac"}
                      onClick={() => (tidy ? void hide([...hidden, k]) : pick(k))}
                      className={cn(
                        "relative flex flex-col items-center gap-2 rounded-xl border p-3 text-center text-xs text-on-surface cursor-pointer focus-visible:outline-2 focus-visible:outline-primary",
                        k === value ? "border-primary bg-primary/10" : "border-white/10 bg-white/5 hover:bg-white/10",
                      )}
                    >
                      {tidy && id !== "khac" && <Icon name="close" className="absolute right-1 top-1 text-base text-red-300" />}
                      <WeaponIcon id={k} className="size-16" />
                      {name}
                    </button>
                  ))}
                </div>
              </section>
            ))}
            {tidy && hidden.length > 0 && (
              <section className="flex flex-col gap-3 border-t border-white/10 pt-6">
                <h3 className="text-sm font-semibold text-on-surface">Đã xóa, bấm để lấy lại</h3>
                <div className="flex flex-wrap gap-2">
                  {hidden.map((k) => <Btn key={k} icon="undo" onClick={() => void hide(hidden.filter((x) => x !== k))}>{weaponName(k)}</Btn>)}
                </div>
              </section>
            )}
          </div>
        </Modal>
      )}
      {adding && <AddWeapon onClose={() => setAdding(false)} onAdded={(id) => { setAdding(false); pick(id); }} />}
    </>
  );
}

/** Tên kèm hình nhỏ, để đọc nhanh ai đang cầm gì. */
export function WeaponTag({ id }: { id: Weapon }) {
  useArsenal(); // tên món riêng nạp xong thì vẽ lại
  return (
    <span className="inline-flex items-center gap-1 align-middle">
      <WeaponIcon id={id} className="size-6 shrink-0" />
      {weaponName(id).toLowerCase()}
    </span>
  );
}

