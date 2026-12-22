import { useEffect, useState } from "react";
import { Square } from "lucide-react";
import { toast } from "sonner";
import { useMusicStore } from "@/store/useMusicStore";
import { musicApi } from "../api";
import { isActive } from "../types";
import { etaSeconds, formatMinutes, STAGE_LABELS } from "../utils";

/**
 * Khi đang có bài được tạo, thay nút chính bằng nút "Dừng tạo nhạc" kèm % (giống nút Dừng xử lý ở Phòng thu).
 * Không có bài nào đang tạo thì hiện nút bình thường (children).
 */
export function GenerationGate({ children }: { children: React.ReactNode }) {
  const tracks = useMusicStore((s) => s.tracks);
  const upsertTrack = useMusicStore((s) => s.upsertTrack);
  const [now, setNow] = useState(() => Date.now() / 1000);
  const [confirming, setConfirming] = useState(false);
  const [stopping, setStopping] = useState(false);

  const active = tracks.filter((t) => isActive(t.status));
  const hasActive = active.length > 0;

  useEffect(() => {
    if (!hasActive) return;
    const id = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(id);
  }, [hasActive]);

  useEffect(() => {
    if (!confirming) return;
    const id = setTimeout(() => setConfirming(false), 3500);
    return () => clearTimeout(id);
  }, [confirming]);

  if (!hasActive) return <>{children}</>;

  const avg = active.reduce((sum, t) => sum + (t.progress || 0), 0) / active.length;
  const pct = Math.min(99, Math.max(1, Math.round(avg)));
  const running = active.filter((t) => t.status === "running");
  const lead = running.length
    ? running.reduce((a, b) => (b.progress > a.progress ? b : a))
    : active[0];

  let detail = STAGE_LABELS[lead.stage] || "Đang chờ GPU";
  const remaining = running
    .map((t) => etaSeconds(t, now))
    .filter((v): v is number => v !== null);
  if (remaining.length) {
    const left = Math.max(...remaining);
    detail += left > 30 ? ` · còn khoảng ${formatMinutes(left)}` : " · sắp xong";
  } else if (!running.length) {
    detail = "Đang chờ GPU trống";
  }

  const stop = async () => {
    if (!confirming) {
      setConfirming(true);
      return;
    }
    setConfirming(false);
    setStopping(true);
    try {
      const results = await Promise.allSettled(active.map((t) => musicApi.cancelTrack(t.id)));
      results.forEach((r) => r.status === "fulfilled" && upsertTrack(r.value));
      const failed = results.filter((r) => r.status === "rejected").length;
      if (failed) toast.error(`Không dừng được ${failed} bài. Kiểm tra kết nối worker.`);
      else toast.success("Đã dừng tạo nhạc.");
    } finally {
      setStopping(false);
    }
  };

  return (
    <div className="flex flex-col gap-1.5">
      <button
        type="button"
        onClick={stop}
        disabled={stopping}
        title="Dừng tạo các bài đang chạy"
        className="w-full py-3.5 px-6 rounded-xl flex items-center justify-center gap-2 overflow-hidden relative transition-colors duration-200 bg-rose-500/10 hover:bg-rose-500/20 text-white border border-rose-500/40 hover:border-rose-500 shadow-md cursor-pointer group disabled:opacity-60 disabled:cursor-wait animate-in fade-in duration-200"
      >
        <div
          aria-hidden="true"
          className="absolute inset-y-0 left-0 bg-rose-500/50 transition-[width] duration-700 ease-linear"
          style={{ width: `${pct}%` }}
        />
        <span className="relative z-10 flex items-center gap-2 text-sm font-bold uppercase">
          <Square className="w-4 h-4 fill-current group-hover:scale-110 transition-transform" />
          {stopping ? "Đang dừng..." : confirming ? "Bấm lần nữa để dừng" : "Dừng tạo nhạc"}
          <span className="font-mono-data tabular-nums">{pct}%</span>
        </span>
      </button>
      <p className="text-[11px] text-on-surface-variant text-center">
        {active.length > 1 ? `${active.length} bản · ` : ""}
        {detail}
      </p>
    </div>
  );
}
