import { useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { useMusicStore } from "@/store/useMusicStore";
import { musicApi } from "../api";
import { EMPTY_STYLE, type StyleGroupKey } from "../types";
import { estimateSongSeconds, formatMinutes, genSeconds } from "../utils";

/** Lời mẫu ngắn (~45 giây) có đoạn ngân để nghe rõ chất giọng. */
const AUDITION_LYRICS = `[Verse]
Chiều nay gió nhẹ qua hiên nhà
Nắng vàng còn vương trên lối xưa

[Chorus]
Hát cho em nghe một câu ca
Ngân dài theo gió bay thật xa`;

const LIMITS: Partial<Record<StyleGroupKey, number>> = { timbres: 2, techniques: 2 };

/**
 * Thiết kế giọng hát: chọn kiểu giọng -> worker hát thử 2 đoạn ngắn (2 GPU, mỗi bản một giọng khác)
 * -> nghe ở danh sách bài, ưng giọng nào thì bấm "Lưu giọng hát bài này làm Ca sĩ" trên bài đó.
 */
export function SingerDesigner({ onClose }: { onClose: () => void }) {
  const options = useMusicStore((s) => s.options);
  const health = useMusicStore((s) => s.health);
  const addTracks = useMusicStore((s) => s.addTracks);
  const [vocal, setVocal] = useState<"female" | "male">("female");
  const [genre, setGenre] = useState<string>("ballad");
  const [timbres, setTimbres] = useState<string[]>([]);
  const [techniques, setTechniques] = useState<string[]>(["vibrato"]);
  const [sending, setSending] = useState(false);

  const group = (key: StyleGroupKey) => options?.groups.find((g) => g.key === key);
  const minutes = formatMinutes(genSeconds(estimateSongSeconds(AUDITION_LYRICS), false));

  const toggle = (list: string[], set: (v: string[]) => void, key: StyleGroupKey, id: string) => {
    if (list.includes(id)) set(list.filter((v) => v !== id));
    else set([...list, id].slice(-(LIMITS[key] ?? 1)));
  };

  const audition = async () => {
    const labelOf = (key: StyleGroupKey, id: string) => group(key)?.options.find((o) => o.id === id)?.label ?? id;
    const desc = [vocal === "female" ? "Nữ" : "Nam", ...timbres.map((t) => labelOf("timbres", t))].join(", ");
    setSending(true);
    try {
      const res = await musicApi.generate({
        title: `Thử giọng · ${desc}`,
        lyrics: AUDITION_LYRICS,
        style: { ...EMPTY_STYLE, genre, vocal, timbres, techniques },
        idea: "",
        cot: "full",
        variants: 2,
        seed: null,
        singer_id: null,
        by_line: false,
        sheet: null,
      });
      addTracks(res.tracks);
      toast.success(
        `Đang hát thử 2 giọng (khoảng ${minutes}). Nghe ở danh sách bên phải, ưng giọng nào thì bấm nút Lưu làm Ca sĩ trên bài đó.`,
      );
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setSending(false);
    }
  };

  const chip = (on: boolean) =>
    cn(
      "h-8 px-3 rounded-lg text-xs border flex items-center gap-1.5 cursor-pointer transition-colors",
      on
        ? "bg-primary/15 border-primary/60 text-primary font-semibold"
        : "bg-white/[0.03] border-white/10 text-on-surface-variant hover:border-white/25 hover:text-on-surface",
    );

  return (
    <div className="rounded-xl border border-primary/30 bg-primary/5 p-4 flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="text-sm font-semibold text-on-surface flex items-center gap-1.5">
            <span className="material-symbols-outlined text-[18px] text-primary">tune</span>
            Thiết kế giọng hát mới
          </div>
          <p className="text-[11px] text-on-surface-variant mt-0.5 leading-relaxed">
            Chọn kiểu giọng, AI hát thử 2 đoạn ngắn với 2 giọng khác nhau (khoảng {minutes}). Ưng giọng nào thì bấm{" "}
            <span className="material-symbols-outlined text-[13px] align-middle">person_add</span> <b>Lưu làm Ca sĩ</b>{" "}
            trên bài đó.
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng"
          className="w-7 h-7 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-white/10 cursor-pointer shrink-0"
        >
          <span className="material-symbols-outlined text-[18px]">close</span>
        </button>
      </div>

      <Row label="Giọng">
        {(
          [
            { id: "female", label: "Nữ", icon: "face_3" },
            { id: "male", label: "Nam", icon: "face" },
          ] as const
        ).map((g) => (
          <button key={g.id} type="button" onClick={() => setVocal(g.id)} className={chip(vocal === g.id)}>
            <span className="material-symbols-outlined text-[16px]">{g.icon}</span>
            {g.label}
          </button>
        ))}
      </Row>

      {(["timbres", "techniques"] as const).map((key) => {
        const g = group(key);
        if (!g) return null;
        const list = key === "timbres" ? timbres : techniques;
        const set = key === "timbres" ? setTimbres : setTechniques;
        return (
          <Row key={key} label={`${g.label} (tối đa ${LIMITS[key]})`}>
            {g.options.map((o) => (
              <button
                key={o.id}
                type="button"
                title={o.hint || undefined}
                onClick={() => toggle(list, set, key, o.id)}
                className={chip(list.includes(o.id))}
              >
                {o.label}
              </button>
            ))}
          </Row>
        );
      })}

      {group("genre") && (
        <Row label="Hát theo dòng nhạc">
          {group("genre")!.options.map((o) => (
            <button key={o.id} type="button" onClick={() => setGenre(o.id)} className={chip(genre === o.id)}>
              {o.label}
            </button>
          ))}
        </Row>
      )}

      <button
        type="button"
        onClick={audition}
        disabled={sending || !health?.ok}
        title={health?.ok ? undefined : "Cần bật máy chủ tạo nhạc trước"}
        className="h-10 rounded-xl bg-primary text-black text-sm font-semibold flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
      >
        <span className={cn("material-symbols-outlined text-[18px]", sending && "animate-spin")}>
          {sending ? "progress_activity" : "graphic_eq"}
        </span>
        {sending ? "Đang gửi..." : health?.ok ? "Hát thử 2 giọng" : "Cần bật máy chủ tạo nhạc trước"}
      </button>
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-[11px] font-semibold text-on-surface-variant uppercase tracking-wide">{label}</span>
      <div className="flex flex-wrap gap-1.5">{children}</div>
    </div>
  );
}
