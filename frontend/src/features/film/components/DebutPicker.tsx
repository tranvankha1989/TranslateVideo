import { cn } from "@/lib/utils";
import type { EpisodeView } from "../types";
import { Icon } from "./ui";

interface DebutPickerProps {
  newcomers: EpisodeView["newcomers"];
  idea: string;
  onIdea: (idea: string) => void;
}

// Giữ đúng câu này: newcomers.py dò lại câu này để biết bạn muốn ai ra mắt
const wish = (name: string) => `Cho ${name} xuất hiện lần đầu ở tập này.`;

/** Những người chưa từng có mặt ở các tập trước: bấm để dặn biên kịch cho ra mắt ở tập này. */
export function DebutPicker({ newcomers, idea, onIdea }: DebutPickerProps) {
  const people = newcomers.filter((n) => !n.owner);
  const pets = newcomers.filter((n) => n.owner);
  if (!newcomers.length) return null;
  const toggle = (name: string) => {
    const line = wish(name);
    onIdea(idea.includes(line) ? idea.replace(line, "").replace(/ {2,}/g, " ").trim() : `${idea.trim()} ${line}`.trim());
  };
  return (
    <div className="flex flex-col gap-2">
      {!!people.length && (
        <>
          <p className="text-sm font-medium text-on-surface">Cho ai ra mắt ở tập này?</p>
          <div className="flex flex-wrap gap-2">
            {people.map(({ name }) => {
              const on = idea.includes(wish(name));
              return (
                <button
                  key={name}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(name)}
                  className={cn("inline-flex min-h-10 items-center gap-2 rounded-lg border px-4 text-sm transition-colors", on ? "border-primary/60 bg-primary/20 text-primary" : "border-white/10 bg-white/5 text-on-surface hover:bg-white/10")}
                >
                  <Icon name={on ? "check" : "person_add"} className="text-lg" /> {name}
                </button>
              );
            })}
          </div>
          <p className="text-xs text-on-surface-variant leading-relaxed">Người được chọn chắc chắn có mặt, có lý do để tới và được giới thiệu tên. Không chọn thì AI chỉ dùng khi chuyện cần.</p>
        </>
      )}
      {pets.map(({ name, owner }) => (
        <p key={`${owner}${name}`} className="text-xs text-on-surface-variant leading-relaxed">{name}, thú cưng của {owner}, bắt đầu có mặt từ tập này. AI sẽ kể vì sao có nó.</p>
      ))}
    </div>
  );
}
