import { cn } from "@/lib/utils";
import { conditionOf, CONDITIONS } from "../options";
import type { FilmCharacter, Known } from "../types";
import { Icon } from "./ui";

const LOOKS: Record<Known, { icon: string; tone: string }> = {
  alive: { icon: "favorite", tone: "bg-emerald-950/85 text-emerald-200" },
  hurt: { icon: "healing", tone: "bg-amber-950/85 text-amber-200" },
  dead: { icon: "skull", tone: "bg-red-950/85 text-red-200" },
  missing: { icon: "help", tone: "bg-violet-950/85 text-violet-200" },
};
const BADGE = "inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-medium";

/** Nhãn sống, bị thương, đã chết, mất tích; kèm nhãn "Chưa xuất hiện" khi chưa có mặt trong cảnh nào. */
export function ConditionBadges({ character, unseen, className }: { character: FilmCharacter; unseen: boolean; className?: string }) {
  const now = conditionOf(character);
  return (
    <span className={cn("flex flex-wrap gap-1", className)}>
      {!(unseen && now === "alive") && (
        <span className={cn(BADGE, LOOKS[now].tone)}><Icon name={LOOKS[now].icon} className="text-base" /> {CONDITIONS[now]}</span>
      )}
      {unseen && <span className={cn(BADGE, "bg-black/75 text-white")}><Icon name="visibility_off" className="text-base" /> Chưa xuất hiện</span>}
    </span>
  );
}
