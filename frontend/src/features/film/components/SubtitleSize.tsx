import { useRef, useState } from "react";
import type { Aspect } from "../types";
import { Btn, Modal } from "./ui";

interface SubtitleSizeProps {
  size: number;
  /** Phần trăm từ mép trên tới giữa dòng chữ; 0 là chỗ mặc định. */
  pos: number;
  aspect: Aspect;
  /** Một câu thoại và khung tranh thật của tập để xem thử. */
  sample: string;
  image?: string;
  /** Số cảnh đã dựng sẽ phải dựng lại. */
  rendered: number;
  onSave: (size: number, pos: number) => Promise<void>;
  onClose: () => void;
}

/** Chọn cỡ và chỗ đặt phụ đề (kéo thẳng dòng chữ trên hình), xem ngay trên khung tranh trước khi phải dựng lại. */
export function SubtitleSize({ size, pos, aspect, sample, image, rendered, onSave, onClose }: SubtitleSizeProps) {
  const [value, setValue] = useState(size);
  const [spot, setSpot] = useState(pos);
  const [busy, setBusy] = useState(false);
  const line = useRef<HTMLParagraphElement>(null);
  const grab = useRef<number | null>(null);
  const changed = value !== size || spot !== pos;
  const tall = aspect === "portrait";
  // Cùng số đo với lúc dựng: khổ dọc rộng 1080 chữ 56, khổ ngang rộng 1920 chữ 48
  const width = tall ? 1080 : 1920;
  const font = `${(((tall ? 56 : 48) * value) / 100 / width) * 100}cqw`;
  /** Giữa dòng chữ đang ở đâu trên hình (px màn hình), và khung hình. */
  const where = () => {
    const box = line.current!.parentElement!.getBoundingClientRect();
    const r = line.current!.getBoundingClientRect();
    return { box, mid: r.top + r.height / 2, half: r.height / 2 };
  };
  const place = (mid: number) => {
    const { box, half } = where();
    const edge = (half / box.height) * 100 + 2;
    setSpot(Math.round(Math.min(100 - edge, Math.max(edge, ((mid - box.top) / box.height) * 100))));
  };
  const save = async () => {
    setBusy(true);
    await onSave(value, spot);
    setBusy(false);
    onClose();
  };
  return (
    <Modal
      title="Chỉnh phụ đề"
      onClose={onClose}
      footer={<><Btn onClick={onClose}>Thôi</Btn><Btn tone="primary" icon="check" busy={busy} disabled={!changed} onClick={() => void save()}>Dùng kiểu này</Btn></>}
    >
      <div className="flex flex-col gap-4">
        <div className="relative mx-auto overflow-hidden rounded-xl bg-[#1b2436]" style={{ containerType: "inline-size", ...(tall ? { aspectRatio: "9 / 16", width: "min(100%, 27vh)" } : { aspectRatio: "16 / 9", width: "100%" }) }}>
          {image && <img src={image} alt="" className="absolute inset-0 size-full object-cover" />}
          <p
            ref={line}
            role="slider"
            tabIndex={0}
            aria-label="Vị trí phụ đề"
            aria-orientation="vertical"
            aria-valuenow={spot || (tall ? 80 : 89)}
            title="Kéo lên hoặc xuống"
            onPointerDown={(e) => {
              e.currentTarget.setPointerCapture(e.pointerId);
              grab.current = e.clientY - where().mid;
            }}
            onPointerMove={(e) => grab.current !== null && place(e.clientY - grab.current)}
            onPointerUp={() => (grab.current = null)}
            onPointerCancel={() => (grab.current = null)}
            onKeyDown={(e) => {
              if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
              e.preventDefault();
              const { box, mid } = where();
              place(mid + (box.height / 100) * (e.key === "ArrowUp" ? -1 : 1));
            }}
            className="absolute inset-x-[4%] rounded-lg text-center text-white font-bold cursor-ns-resize touch-none select-none outline-dashed outline-1 outline-offset-4 outline-white/40 hover:outline-primary focus-visible:outline-primary"
            style={{ fontSize: font, lineHeight: 1.28, ...(spot || tall ? { top: `${spot || 80.2}%`, transform: "translateY(-50%)" } : { bottom: "8%" }), WebkitTextStroke: ".14em #0e101e", paintOrder: "stroke fill" }}
          >
            {sample}
          </p>
        </div>
        <div className="flex min-h-8 items-center justify-between gap-4 text-sm text-on-surface-variant">
          <span>Kéo dòng chữ trên hình lên hoặc xuống để đổi vị trí.</span>
          {!!spot && (
            <button type="button" className="shrink-0 text-primary hover:underline cursor-pointer" onClick={() => setSpot(0)}>
              Về chỗ mặc định
            </button>
          )}
        </div>
        <label className="flex flex-col gap-2 text-sm text-on-surface">
          <span className="flex justify-between"><span>Cỡ chữ</span><b className="tabular-nums">{value}%</b></span>
          <input type="range" min={40} max={130} step={5} value={value} className="w-full min-h-8 accent-primary cursor-pointer" onChange={(e) => setValue(Number(e.target.value))} />
        </label>
        <p className="text-sm text-on-surface-variant leading-relaxed">
          {rendered && changed
            ? `Phụ đề in thẳng lên hình nên ${rendered} cảnh đã dựng phải dựng lại. Kịch bản, giọng đọc và dấu duyệt giữ nguyên.`
            : "Hình xem thử gần đúng với phim thật. Cỡ và vị trí đã chọn áp dụng cho tập này và các tập tạo sau."}
        </p>
      </div>
    </Modal>
  );
}
