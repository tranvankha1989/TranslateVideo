import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import sheet from "@/assets/film/noichon.webp";
import { cn } from "@/lib/utils";
import { filmApi } from "../api";
import { BACKGROUNDS, PLACE_ORDER } from "../options";
import { useRelated } from "../useRelated";
import type { Aspect, Background, ImageFrame } from "../types";
import { Btn, Icon } from "./ui";

const COLS = 5;
const ROWS = Math.ceil(PLACE_ORDER.length / COLS);
const CENTER: ImageFrame = { x: 0.5, y: 0.5, zoom: 1 };

interface PlacePickerProps {
  projectId: string;
  value: Background | null;
  image: string | null;
  frame: ImageFrame | null;
  aspect: Aspect;
  /** "scene" là nền có người đứng, "narrate" là hình phủ kín khung của lời kể. */
  use: "scene" | "narrate";
  /** Lời văn của cảnh hoặc câu kể: chỉ hiện vài nơi hợp với nó, còn lại nằm trong nút xem thêm. */
  about: string;
  disabled?: boolean;
  /** Nhãn của ô không chọn nơi nào; bỏ trống thì không có ô này. */
  none?: string;
  onChange: (patch: { place?: Background | null; image?: string | null; frame?: ImageFrame | null }) => void;
}

/** Hình nhỏ của một nơi chốn, phủ kín khung chứa nó. */
export function PlaceThumb({ id }: { id: Background }) {
  const i = PLACE_ORDER.indexOf(id);
  return (
    <span
      aria-hidden
      className="absolute inset-0"
      style={{ backgroundImage: `url(${sheet})`, backgroundSize: `${COLS * 100}% ${ROWS * 100}%`, backgroundPosition: `${((i % COLS) / (COLS - 1)) * 100}% ${(Math.floor(i / COLS) / (ROWS - 1)) * 100}%` }}
    />
  );
}

/** Chọn nơi chốn bằng hình, hoặc dùng ảnh riêng rồi kéo và phóng cho vừa. */
export function PlacePicker({ projectId, value, image, frame, aspect, use, about, disabled, none, onChange }: PlacePickerProps) {
  const [busy, setBusy] = useState(false);
  const [all, setAll] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const { places } = useRelated(projectId, about);
  const shown = all ? PLACE_ORDER : PLACE_ORDER.filter((k) => k === value || places.includes(k));
  const upload = async (f?: File) => {
    if (!f) return;
    setBusy(true);
    try {
      onChange({ image: (await filmApi.upload(projectId, "background", f)).file, frame: null });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const tile = (on: boolean) =>
    cn(
      "relative overflow-hidden rounded-lg border-2 aspect-video cursor-pointer text-left disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-primary",
      on ? "border-primary" : "border-transparent hover:border-white/40",
    );
  const label = "absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 to-transparent px-2 pt-4 pb-1 text-xs text-white truncate";

  return (
    <div className="flex flex-col gap-3">
      <div className={cn("grid gap-2", use === "scene" ? "grid-cols-2 sm:grid-cols-4 xl:grid-cols-6" : "grid-cols-3")}>
        {none && (
          <button type="button" disabled={disabled} aria-pressed={!value && !image} onClick={() => onChange({ place: null, image: null, frame: null })} className={cn(tile(!value && !image), "bg-white/5 flex items-center justify-center p-1 text-center text-xs text-on-surface")}>
            {none}
          </button>
        )}
        {shown.map((k) => (
          <button key={k} type="button" title={BACKGROUNDS[k]} disabled={disabled} aria-pressed={!image && value === k} onClick={() => onChange({ place: k, image: null, frame: null })} className={tile(!image && value === k)}>
            <PlaceThumb id={k} />
            <span className={label}>{BACKGROUNDS[k]}</span>
          </button>
        ))}
        <button type="button" disabled={disabled || busy} aria-pressed={!!image} onClick={() => file.current?.click()} className={cn(tile(!!image), "bg-white/5 flex flex-col items-center justify-center gap-1 text-xs text-on-surface")}>
          {image && <img src={filmApi.fileUrl(projectId, image)} alt="" className="absolute inset-0 size-full object-cover opacity-50" />}
          <Icon name={busy ? "progress_activity" : "add_photo_alternate"} className={cn("relative", busy && "animate-spin")} />
          <span className="relative">{image ? "Đổi ảnh khác" : "Ảnh của bạn"}</span>
        </button>
      </div>
      {(all || shown.length < PLACE_ORDER.length) && (
        <Btn tone="ghost" icon={all ? "expand_less" : "expand_more"} className="self-start" aria-expanded={all} disabled={disabled} onClick={() => setAll((v) => !v)}>
          {all ? "Chỉ hiện nơi liên quan" : `Nơi khác (${PLACE_ORDER.length - shown.length})`}
        </Btn>
      )}
      <input ref={file} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} />
      {image && <FrameEditor key={image} src={filmApi.fileUrl(projectId, image)} value={frame} aspect={aspect} use={use} disabled={disabled} onChange={(f) => onChange({ frame: f })} />}
    </div>
  );
}

/** Phần thấy được trên phim, tính theo khổ ảnh nền lúc dựng (khớp với backgrounds.py). */
const VIEWS = {
  scene: {
    landscape: { bw: 3000, bh: 1700, x: 540, y: 620, w: 1920, h: 1080, ground: 0.724 },
    portrait: { bw: 3000, bh: 1700, x: 1078, y: 128, w: 844, h: 1500, ground: 0.6625 },
  },
  narrate: {
    landscape: { bw: 1920, bh: 1080, x: 0, y: 0, w: 1920, h: 1080, ground: 0 },
    portrait: { bw: 1080, bh: 1920, x: 0, y: 0, w: 1080, h: 1920, ground: 0 },
  },
};

function FrameEditor({ src, value, aspect, use, disabled, onChange }: {
  src: string; value: ImageFrame | null; aspect: Aspect; use: "scene" | "narrate"; disabled?: boolean; onChange: (f: ImageFrame) => void;
}) {
  const [f, setF] = useState(value ?? CENTER);
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);
  const [width, setWidth] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const from = useRef<{ x: number; y: number; f: ImageFrame } | null>(null);
  const view = VIEWS[use][aspect];

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const watch = new ResizeObserver(() => setWidth(el.clientWidth));
    watch.observe(el);
    return () => watch.disconnect();
  }, []);

  const s = width / view.w;
  const k = size ? Math.max(view.bw / size.w, view.bh / size.h) * f.zoom : 0;
  const room = size ? { x: size.w * k - view.bw, y: size.h * k - view.bh } : { x: 0, y: 0 };
  const keep = (n: number) => Math.min(1, Math.max(0, n));
  const drag = (e: React.PointerEvent) => {
    const o = from.current;
    if (!o || !s) return;
    setF({ ...o.f, x: room.x > 1 ? keep(o.f.x - (e.clientX - o.x) / s / room.x) : o.f.x, y: room.y > 1 ? keep(o.f.y - (e.clientY - o.y) / s / room.y) : o.f.y });
  };
  const drop = () => {
    if (!from.current) return;
    from.current = null;
    onChange(f);
  };
  const nudge = (e: React.KeyboardEvent) => {
    const by = { ArrowLeft: [-0.05, 0], ArrowRight: [0.05, 0], ArrowUp: [0, -0.05], ArrowDown: [0, 0.05] }[e.key];
    if (!by || disabled) return;
    e.preventDefault();
    const next = { ...f, x: keep(f.x + by[0]), y: keep(f.y + by[1]) };
    setF(next);
    onChange(next);
  };

  return (
    <div className="flex flex-wrap items-start gap-4">
      <div
        ref={box}
        tabIndex={0}
        role="group"
        aria-label="Kéo để chọn phần ảnh hiện lên phim, hoặc dùng phím mũi tên"
        onKeyDown={nudge}
        onPointerDown={(e) => { if (disabled) return; e.currentTarget.setPointerCapture(e.pointerId); from.current = { x: e.clientX, y: e.clientY, f }; }}
        onPointerMove={drag}
        onPointerUp={drop}
        onPointerCancel={drop}
        className={cn("relative overflow-hidden rounded-xl bg-black touch-none select-none focus-visible:outline-2 focus-visible:outline-primary", disabled ? "opacity-60" : "cursor-grab active:cursor-grabbing", aspect === "portrait" ? "w-44" : "w-full max-w-md")}
        style={{ aspectRatio: `${view.w} / ${view.h}` }}
      >
        <img
          src={src}
          alt=""
          draggable={false}
          onLoad={(e) => setSize({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })}
          className="absolute max-w-none"
          style={size ? { width: size.w * k * s, height: size.h * k * s, left: -(room.x * f.x + view.x) * s, top: -(room.y * f.y + view.y) * s } : { opacity: 0 }}
        />
        {!!view.ground && (
          <span aria-hidden className="absolute inset-x-0 flex justify-center gap-[14%] text-black/70 -translate-y-full" style={{ top: `${view.ground * 100}%` }}>
            <Icon name="accessibility_new" className={aspect === "portrait" ? "text-4xl" : "text-6xl"} />
            <Icon name="accessibility_new" className={aspect === "portrait" ? "text-4xl" : "text-6xl"} />
          </span>
        )}
      </div>
      <div className="flex flex-col gap-2 min-w-48 flex-1 max-w-sm">
        <label className="flex flex-col gap-1 text-sm text-on-surface">
          Phóng to {Math.round(f.zoom * 100)}%
          <input
            type="range"
            min={100}
            max={300}
            step={5}
            disabled={disabled}
            value={Math.round(f.zoom * 100)}
            className="accent-primary h-8"
            onChange={(e) => setF({ ...f, zoom: Number(e.target.value) / 100 })}
            onPointerUp={() => onChange(f)}
            onKeyUp={() => onChange(f)}
          />
        </label>
        <p className="text-xs text-on-surface-variant leading-relaxed">
          Kéo ảnh trong khung để chọn phần hiện lên phim.{view.ground ? " Hai hình người là chỗ nhân vật đứng, hãy đặt mặt đất của ảnh ngang chân họ." : ""}
        </p>
        {JSON.stringify(f) !== JSON.stringify(CENTER) && <Btn tone="ghost" icon="restart_alt" className="self-start" disabled={disabled} onClick={() => { setF(CENTER); onChange(CENTER); }}>Về giữa ảnh</Btn>}
      </div>
    </div>
  );
}
