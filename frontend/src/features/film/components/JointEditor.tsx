import { useEffect, useRef, useState } from "react";
import { filmApi } from "../api";
import type { Point } from "../types";
import { Btn, Icon } from "./ui";

const LABELS: Record<string, string> = {
  head: "Đỉnh đầu", neck: "Cổ", waist: "Eo", hip: "Hông",
  shoulder_a: "Vai trái", elbow_a: "Khuỷu trái", hand_a: "Bàn tay trái",
  shoulder_b: "Vai phải", elbow_b: "Khuỷu phải", hand_b: "Bàn tay phải",
  hip_a: "Đùi trái", knee_a: "Gối trái", foot_a: "Bàn chân trái",
  hip_b: "Đùi phải", knee_b: "Gối phải", foot_b: "Bàn chân phải",
};
const BONES = [
  ["head", "neck"], ["neck", "waist"], ["waist", "hip"], ["neck", "shoulder_a"], ["neck", "shoulder_b"], ["hip", "hip_a"], ["hip", "hip_b"], ["shoulder_a", "elbow_a"], ["elbow_a", "hand_a"], ["shoulder_b", "elbow_b"],
  ["elbow_b", "hand_b"], ["hip_a", "knee_a"], ["knee_a", "foot_a"], ["hip_b", "knee_b"], ["knee_b", "foot_b"],
];

interface JointEditorProps {
  projectId: string;
  image: string;
  cape: string | null;
  joints: Record<string, Point>;
  onChange: (joints: Record<string, Point>) => void;
}

/** Kéo các chấm tới đúng khớp trên hình vẽ; app cắt hình theo các khớp này để cử động. */
export function JointEditor({ projectId, image, cape, joints, onChange }: JointEditorProps) {
  const [base, setBase] = useState<Record<string, Point> | null>(null);
  const [poses, setPoses] = useState<{ label: string; image: string }[]>([]);
  const [state, setState] = useState<"" | "drawing" | string>("drawing");
  const [moved, setMoved] = useState(false); // đã tự kéo chấm nào chưa
  const [active, setActive] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    filmApi.joints().then(setBase).catch(() => undefined);
  }, []);

  // Thả chấm ra là vẽ lại các tư thế. Chưa kéo chấm nào thì lấy chỗ app tự đặt để các chấm hiện đúng chỗ app dùng.
  const dragging = active !== null;
  const spots = JSON.stringify(joints);
  useEffect(() => {
    if (dragging) return;
    let stopped = false;
    const id = setTimeout(async () => {
      setState("drawing");
      try {
        const r = await filmApi.poses(projectId, image, JSON.parse(spots), cape);
        if (stopped) return;
        setBase(r.joints);
        setPoses(r.poses);
        setState("");
      } catch (e) {
        if (!stopped) setState((e as Error).message);
      }
    }, 300);
    return () => {
      stopped = true;
      clearTimeout(id);
    };
  }, [projectId, image, cape, spots, dragging]);

  if (!base) return null;
  const all = moved ? { ...base, ...joints } : { ...joints, ...base };

  const place = (name: string, x: number, y: number) => {
    const clamp = (v: number) => Math.round(Math.min(1, Math.max(0, v)) * 1000) / 1000;
    setMoved(true);
    onChange({ ...all, [name]: [clamp(x), clamp(y)] });
  };
  const drag = (e: React.PointerEvent) => {
    if (!active || !box.current) return;
    const r = box.current.getBoundingClientRect();
    place(active, (e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height);
  };

  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs text-on-surface-variant leading-relaxed">
        Kéo từng chấm tới đúng khớp trên hình. Hình vẽ dang nhẹ tay chân, không che nhau thì cử động đẹp nhất.
      </p>
      <div className="grid grid-cols-1 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-4 items-start">
      <div className="flex justify-center rounded-xl bg-[repeating-conic-gradient(#1a2236_0_25%,#141b2c_0_50%)] bg-[length:16px_16px] p-6">
        <div ref={box} className="relative touch-none select-none" onPointerMove={drag} onPointerUp={() => setActive(null)} onPointerCancel={() => setActive(null)}>
          <img src={filmApi.fileUrl(projectId, image)} alt="Hình vẽ nhân vật" draggable={false} className="max-h-[52vh] w-auto max-w-full block" />
          <svg viewBox="0 0 1 1" preserveAspectRatio="none" className="absolute inset-0 size-full pointer-events-none">
            {BONES.map(([a, b]) => (
              <line key={a + b} x1={all[a][0]} y1={all[a][1]} x2={all[b][0]} y2={all[b][1]} stroke="#4ade80" strokeWidth={2} vectorEffect="non-scaling-stroke" />
            ))}
          </svg>
          {Object.keys(LABELS).map((k) => (
            <button
              key={k}
              type="button"
              aria-label={LABELS[k]}
              title={LABELS[k]}
              onPointerDown={(e) => {
                e.currentTarget.setPointerCapture(e.pointerId);
                setActive(k);
              }}
              onKeyDown={(e) => {
                const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
                if (!d) return;
                e.preventDefault();
                place(k, all[k][0] + d[0] * 0.01, all[k][1] + d[1] * 0.01);
              }}
              style={{ left: `${all[k][0] * 100}%`, top: `${all[k][1] * 100}%` }}
              className="absolute size-4 -translate-x-1/2 -translate-y-1/2 rounded-full bg-emerald-400 border-2 border-black cursor-grab active:cursor-grabbing hover:scale-125 focus-visible:outline-2 focus-visible:outline-white"
            />
          ))}
          {active && (
            <span className="absolute -bottom-6 left-1/2 -translate-x-1/2 whitespace-nowrap text-xs text-emerald-300">{LABELS[active]}</span>
          )}
        </div>
      </div>
      <section className="flex flex-col gap-2" aria-live="polite">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold text-on-surface">Xem thử tay chân</h3>
          {state === "drawing" && <Icon name="progress_activity" className="animate-spin text-base text-on-surface-variant" />}
        </div>
        <p className={`text-xs leading-relaxed ${state && state !== "drawing" ? "text-red-300" : "text-on-surface-variant"}`}>
          {state && state !== "drawing" ? state : "Kéo xong một chấm là hình vẽ lại. Đúng là khi cánh tay mọc từ bờ vai và chân liền với hông."}
        </p>
        <div className={`grid grid-cols-2 gap-2 transition-opacity ${state ? "opacity-60" : ""}`}>
          {poses.map((p) => (
            <figure key={p.label} className="flex flex-col gap-1">
              <img src={p.image} alt={`Nhân vật ở tư thế ${p.label.toLowerCase()}`} className="w-full rounded-lg" />
              <figcaption className="text-center text-xs text-on-surface-variant">{p.label}</figcaption>
            </figure>
          ))}
        </div>
      </section>
      </div>
      <Btn tone="ghost" icon="restart_alt" className="self-start" onClick={() => { setMoved(false); onChange({}); }}>Đặt lại các chấm</Btn>
    </div>
  );
}
