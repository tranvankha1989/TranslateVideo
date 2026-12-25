import { useState } from "react";
import type { Aspect } from "../types";
import { Btn, Modal } from "./ui";

interface SubtitleSizeProps {
  size: number;
  aspect: Aspect;
  /** Một câu thoại và khung tranh thật của tập để xem thử. */
  sample: string;
  image?: string;
  /** Số cảnh đã dựng sẽ phải dựng lại. */
  rendered: number;
  onSave: (size: number) => Promise<void>;
  onClose: () => void;
}

/** Chọn cỡ phụ đề, xem ngay trên khung tranh trước khi phải dựng lại. */
export function SubtitleSize({ size, aspect, sample, image, rendered, onSave, onClose }: SubtitleSizeProps) {
  const [value, setValue] = useState(size);
  const [busy, setBusy] = useState(false);
  const tall = aspect === "portrait";
  // Cùng số đo với lúc dựng: khổ dọc rộng 1080 chữ 56, khổ ngang rộng 1920 chữ 48
  const width = tall ? 1080 : 1920;
  const font = `${(((tall ? 56 : 48) * value) / 100 / width) * 100}cqw`;
  const save = async () => {
    setBusy(true);
    await onSave(value);
    setBusy(false);
    onClose();
  };
  return (
    <Modal
      title="Cỡ phụ đề"
      onClose={onClose}
      footer={<><Btn onClick={onClose}>Thôi</Btn><Btn tone="primary" icon="check" busy={busy} disabled={value === size} onClick={() => void save()}>Dùng cỡ này</Btn></>}
    >
      <div className="flex flex-col gap-4">
        <div className="relative mx-auto overflow-hidden rounded-xl bg-[#1b2436]" style={{ containerType: "inline-size", ...(tall ? { aspectRatio: "9 / 16", width: "min(100%, 27vh)" } : { aspectRatio: "16 / 9", width: "100%" }) }}>
          {image && <img src={image} alt="" className="absolute inset-0 size-full object-cover" />}
          <p
            className="absolute inset-x-[4%] text-center text-white font-bold"
            style={{ fontSize: font, lineHeight: 1.28, ...(tall ? { top: "80.2%", transform: "translateY(-50%)" } : { bottom: "8%" }), WebkitTextStroke: ".14em #0e101e", paintOrder: "stroke fill" }}
          >
            {sample}
          </p>
        </div>
        <label className="flex flex-col gap-2 text-sm text-on-surface">
          <span className="flex justify-between"><span>Cỡ chữ</span><b className="tabular-nums">{value}%</b></span>
          <input type="range" min={40} max={130} step={5} value={value} className="w-full min-h-8 accent-primary cursor-pointer" onChange={(e) => setValue(Number(e.target.value))} />
        </label>
        <p className="text-sm text-on-surface-variant leading-relaxed">
          {rendered && value !== size
            ? `Phụ đề in thẳng lên hình nên ${rendered} cảnh đã dựng phải dựng lại. Kịch bản, giọng đọc và dấu duyệt giữ nguyên.`
            : "Hình xem thử gần đúng với phim thật. Cỡ đã chọn áp dụng cho tập này và các tập tạo sau."}
        </p>
      </div>
    </Modal>
  );
}
