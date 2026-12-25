import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { GENRES } from "../options";
import { Outro } from "./Outro";
import type { Aspect, Corner, FilmBase, FilmLogo, FilmOverview, Genre } from "../types";
import { Btn, Check, Confirm, Field, Icon, Select } from "./ui";

const CORNERS: Record<Corner, { label: string; place: string }> = {
  tl: { label: "Trên trái", place: "left-[3%] top-[3cqw]" },
  tr: { label: "Trên phải", place: "right-[3%] top-[3cqw]" },
  bl: { label: "Dưới trái", place: "left-[3%] bottom-[3cqw]" },
  br: { label: "Dưới phải", place: "right-[3%] bottom-[3cqw]" },
};

/** Chọn khổ phim ngang hoặc dọc. */
export function AspectPicker({ value, onChange }: { value: Aspect; onChange: (v: Aspect) => void }) {
  return (
    <div className="grid grid-cols-2 gap-2" role="group" aria-label="Khổ phim">
      {([["landscape", "Ngang 16:9", "YouTube, TV", "h-6 w-10"], ["portrait", "Dọc 9:16", "TikTok, Shorts, Reels", "h-10 w-6"]] as const).map(([id, label, hint, box]) => (
        <button
          key={id}
          type="button"
          aria-pressed={value === id}
          onClick={() => onChange(id)}
          className={cn(
            "flex items-center gap-3 rounded-xl border p-3 text-left cursor-pointer",
            value === id ? "border-primary/60 bg-primary/10" : "border-white/10 bg-white/5 hover:bg-white/10",
          )}
        >
          <span className="flex size-10 shrink-0 items-center justify-center"><span className={cn("rounded border-2", box, value === id ? "border-primary" : "border-white/40")} /></span>
          <span className="flex flex-col min-w-0">
            <span className="text-sm font-medium text-on-surface">{label}</span>
            <span className="text-xs text-on-surface-variant">{hint}</span>
          </span>
        </button>
      ))}
    </div>
  );
}

/** Thể loại phim: màu, nhịp máy quay, có máu hay không, cách AI viết. */
export function GenrePicker({ value, onChange }: { value: Genre; onChange: (v: Genre) => void }) {
  return (
    <Field label="Thể loại" hint={GENRES[value].hint}>
      <Select value={value} options={(Object.keys(GENRES) as Genre[]).map((k) => ({ value: k, label: GENRES[k].label }))} onChange={onChange} />
    </Field>
  );
}

/** Thể loại, khổ phim và logo bản quyền, dùng chung cho mọi tập. */
export function FilmFrame({ film, onSave }: { film: FilmOverview; onSave: (patch: Partial<Pick<FilmBase, "aspect" | "genre" | "logo" | "outro">>) => Promise<void> }) {
  const [logo, setLogo] = useState<FilmLogo | null>(film.logo);
  const [clear, setClear] = useState(true);
  const [busy, setBusy] = useState("");
  const [turning, setTurning] = useState<Aspect | null>(null);
  const [moving, setMoving] = useState<Genre | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const tall = film.aspect === "portrait";
  const changed = JSON.stringify(logo) !== JSON.stringify(film.logo);
  const roaming = logo?.corner === "random";
  const [spot, setSpot] = useState<Corner>("tr");
  useEffect(() => {
    if (!roaming) return;
    const timer = setInterval(() => setSpot((now) => {
      const rest = (Object.keys(CORNERS) as Corner[]).filter((k) => k !== now);
      return rest[Math.floor(Math.random() * rest.length)];
    }), 2500);
    return () => clearInterval(timer);
  }, [roaming]);
  const patch = (p: Partial<FilmLogo>) => setLogo((v) => v && { ...v, ...p });

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setBusy("upload");
    try {
      const { file: name } = await filmApi.upload(film.id, "logo", file, !clear);
      setLogo((v) => ({ corner: "tr", size: 12, opacity: 0.9, ...v, file: name }));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const save = async () => {
    setBusy("save");
    await onSave({ logo });
    setBusy("");
  };

  const turn = (aspect: Aspect) => {
    if (aspect === film.aspect) return;
    if (film.episodes.some((e) => e.rendered)) setTurning(aspect);
    else void onSave({ aspect });
  };

  return (
    <section className="glass-card rounded-2xl border border-white/5 p-6 grid grid-cols-1 lg:grid-cols-2 gap-8">
      <div className="flex flex-col gap-6">
        <div className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold text-on-surface">Thể loại và khổ phim</h2>
          <GenrePicker value={film.genre} onChange={(genre) => (film.episodes.some((e) => e.rendered) ? setMoving(genre) : void onSave({ genre }))} />
          <AspectPicker value={film.aspect} onChange={turn} />
        </div>

        <div className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold text-on-surface">Logo bản quyền</h2>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <input ref={picker} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} />
            <Btn icon="upload" tone={logo ? "soft" : "primary"} busy={busy === "upload"} onClick={() => picker.current?.click()}>{logo ? "Đổi logo" : "Tải logo lên"}</Btn>
            {logo && <Btn icon="close" onClick={() => setLogo(null)}>Bỏ logo</Btn>}
            <Check checked={clear} onChange={setClear}>Tự bỏ nền một màu</Check>
          </div>
          {logo && (
            <>
              <div className="grid grid-cols-2 gap-2 max-w-xs" role="group" aria-label="Góc đặt logo">
                {(Object.keys(CORNERS) as Corner[]).map((k) => (
                  <Btn key={k} aria-pressed={logo.corner === k} className={cn(logo.corner === k && "border-primary/60 bg-primary/10")} onClick={() => patch({ corner: k })}>{CORNERS[k].label}</Btn>
                ))}
                <Btn icon="shuffle" aria-pressed={roaming} className={cn("col-span-2", roaming && "border-primary/60 bg-primary/10")} onClick={() => patch({ corner: "random" })}>Đổi chỗ ngẫu nhiên</Btn>
              </div>
              {roaming && <p className="text-xs text-on-surface-variant leading-relaxed">Cứ 8 đến 15 giây, logo mờ đi rồi hiện ra ở một góc khác. Khung bên cạnh chạy nhanh hơn để bạn xem thử.</p>}
              <Slider label={`Kích thước ${logo.size}% bề ngang phim`} min={4} max={35} value={logo.size} onChange={(size) => patch({ size })} />
              <Slider label={`Độ rõ ${Math.round(logo.opacity * 100)}%`} min={20} max={100} value={Math.round(logo.opacity * 100)} onChange={(v) => patch({ opacity: v / 100 })} />
            </>
          )}
          {changed && <Btn tone="primary" icon="check" className="self-start" busy={busy === "save"} onClick={() => void save()}>Lưu logo</Btn>}
          <p className="text-xs text-on-surface-variant leading-relaxed">
            Logo hiện suốt mọi tập, gắn vào lúc ghép tập. Đổi logo thì chỉ cần bấm ghép lại, không phải dựng lại cảnh.
          </p>
        </div>

        <Outro saved={film.outro} onSave={(outro) => onSave({ outro })} />
      </div>

      <div className="flex items-center justify-center">
        <div className={cn("relative overflow-hidden rounded-xl border border-white/10 bg-gradient-to-b from-[#3b2a63] via-[#c8646e] to-[#33402c] [container-type:inline-size]", tall ? "aspect-[9/16] h-[28rem] max-w-full" : "aspect-video w-full max-w-xl")}>
          <span className="absolute inset-x-0 bottom-[24%] flex justify-center gap-[12%] text-black/70" aria-hidden>
            <Icon name="accessibility_new" className="text-6xl" /><Icon name="accessibility_new" className="text-6xl" />
          </span>
          {logo && (
            <img
              src={filmApi.fileUrl(film.id, logo.file)}
              alt="Logo trên khung phim"
              className={cn("absolute h-auto max-h-[30%] object-contain", CORNERS[logo.corner === "random" ? spot : logo.corner].place)}
              style={{ width: `${logo.size}%`, opacity: logo.opacity }}
            />
          )}
        </div>
      </div>

      {moving && (
        <Confirm
          title={`Đổi sang ${GENRES[moving].label.toLowerCase()}?`}
          text="Màu phim và nhịp máy quay đổi theo thể loại nên các cảnh đã dựng phải dựng lại. Kịch bản, giọng đọc và dấu duyệt giữ nguyên."
          action="Đổi thể loại"
          onYes={() => void onSave({ genre: moving })}
          onClose={() => setMoving(null)}
        />
      )}
      {turning && (
        <Confirm
          title={turning === "portrait" ? "Đổi sang phim dọc?" : "Đổi sang phim ngang?"}
          text="Các cảnh đã dựng đang ở khổ cũ nên phải dựng lại. Kịch bản, giọng đọc và dấu duyệt giữ nguyên."
          action="Đổi khổ phim"
          onYes={() => void onSave({ aspect: turning })}
          onClose={() => setTurning(null)}
        />
      )}
    </section>
  );
}

function Slider({ label, min, max, value, onChange }: { label: string; min: number; max: number; value: number; onChange: (v: number) => void }) {
  return (
    <label className="flex flex-col gap-1 text-sm text-on-surface">
      {label}
      <input type="range" min={min} max={max} value={value} className="accent-primary h-8 max-w-sm" onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}
