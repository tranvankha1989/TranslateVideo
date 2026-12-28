import { useEffect, useSyncExternalStore } from "react";
import { filmApi } from "./api";
import { WEAPONS } from "./options";
import type { Arsenal, Weapon } from "./types";

/** Kho vũ khí dùng chung cho mọi phim. Tên món riêng được ghi thêm vào WEAPONS để chỗ nào cũng đọc được. */
let now: Arsenal = { own: [], hidden: [], styles: [] };
let asked = false;
const watchers = new Set<() => void>();

export function putArsenal(next: Arsenal) {
  now = next;
  for (const w of next.own) WEAPONS[w.id] = w.name;
  watchers.forEach((f) => f());
}

const watch = (f: () => void) => {
  watchers.add(f);
  return () => void watchers.delete(f);
};

export function useArsenal(): Arsenal {
  useEffect(() => {
    if (asked) return;
    asked = true;
    filmApi.arsenal().then(putArsenal, () => { asked = false; }); // hỏng thì lần mở sau hỏi lại
  }, []);
  return useSyncExternalStore(watch, () => now);
}

export const isOwn = (id: Weapon) => id.startsWith("own-");

/** Món chọn được để đưa vào câu lệnh viết hồ sơ: món riêng trước, bỏ món đã xóa và kiếm gãy. */
export const usableNames = (stock: [Weapon, string, string][]) => [
  ...now.own.filter((w) => !now.hidden.includes(w.id)).map((w) => w.name),
  ...stock.filter(([id]) => id !== "broken" && !now.hidden.includes(id)).map(([, name]) => name),
];
