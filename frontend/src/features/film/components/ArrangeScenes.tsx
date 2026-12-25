import { Reorder } from "framer-motion";
import { useState } from "react";
import { cn } from "@/lib/utils";
import type { FilmScene } from "../types";
import { Btn, Icon, Modal } from "./ui";

interface ArrangeScenesProps {
  scenes: FilmScene[];
  /** Hình nhỏ của khung đầu tiên đã vẽ trong cảnh. */
  thumb: (scene: FilmScene) => string | undefined;
  onSave: (ids: string[]) => void;
  onClose: () => void;
}

/** Kéo thả để đổi thứ tự cảnh. Chỉ lưu khi bấm nút, nên kéo nhầm thì đóng hộp là xong. */
export function ArrangeScenes({ scenes, thumb, onSave, onClose }: ArrangeScenesProps) {
  const [ids, setIds] = useState(() => scenes.map((s) => s.id));
  const [held, setHeld] = useState("");
  const byId = new Map(scenes.map((s, i) => [s.id, { scene: s, was: i + 1 }]));
  const changed = ids.some((id, i) => scenes[i]?.id !== id);

  const step = (id: string, by: number) =>
    setIds((list) => {
      const i = list.indexOf(id);
      if (i + by < 0 || i + by >= list.length) return list;
      const next = [...list];
      [next[i], next[i + by]] = [next[i + by], next[i]];
      return next;
    });

  return (
    <Modal
      title="Sắp xếp cảnh"
      onClose={onClose}
      footer={
        <>
          <Btn onClick={onClose}>Thôi</Btn>
          <Btn tone="primary" icon="check" disabled={!changed} onClick={() => { onSave(ids); onClose(); }}>Lưu thứ tự</Btn>
        </>
      }
    >
      <p className="text-sm text-on-surface-variant pb-4">Giữ chuột vào một cảnh rồi kéo lên hoặc xuống.</p>
      <Reorder.Group axis="y" values={ids} onReorder={setIds} className="flex flex-col gap-2">
        {ids.map((id, i) => {
          const { scene, was } = byId.get(id)!;
          const image = thumb(scene);
          const name = scene.title || `Cảnh ${was}`;
          const about = scene.context || scene.beats.find((b) => b.text)?.text;
          return (
            <Reorder.Item
              key={id}
              value={id}
              data-scene={id}
              onDragStart={() => setHeld(id)}
              onDragEnd={() => setHeld("")}
              className={cn(
                "relative flex items-center gap-3 rounded-xl border p-2 select-none touch-none cursor-grab active:cursor-grabbing",
                held === id ? "border-primary bg-[#1b2438] shadow-2xl" : "border-white/10 bg-[#141b2c] hover:border-white/25",
              )}
            >
              <button
                type="button"
                aria-label={`${name}, vị trí ${i + 1}. Bấm phím lên hoặc xuống để chuyển`}
                onKeyDown={(e) => {
                  if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
                  e.preventDefault();
                  step(id, e.key === "ArrowUp" ? -1 : 1);
                }}
                className="size-10 rounded-lg flex items-center justify-center text-on-surface-variant cursor-grab focus-visible:outline-2 focus-visible:outline-primary"
              >
                <Icon name="drag_indicator" />
              </button>
              <span className="w-6 text-center text-sm font-bold text-primary shrink-0">{i + 1}</span>
              {image ? (
                <img src={image} alt="" draggable={false} className="size-14 rounded-lg object-cover shrink-0" />
              ) : (
                <span className="size-14 rounded-lg bg-white/5 flex items-center justify-center shrink-0 text-on-surface-variant"><Icon name="image" /></span>
              )}
              <span className="flex flex-col gap-1 min-w-0 flex-1">
                <span className="text-sm font-medium text-on-surface truncate">{name}</span>
                <span className="text-xs text-on-surface-variant truncate">{about || "Chưa có nội dung"}</span>
              </span>
              {was !== i + 1 && <span className="text-xs text-amber-200 shrink-0 pr-2">trước là {was}</span>}
            </Reorder.Item>
          );
        })}
      </Reorder.Group>
    </Modal>
  );
}
