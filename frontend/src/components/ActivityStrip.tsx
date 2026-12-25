import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";
import { useActivity, type Activity } from "@/hooks/useActivity";

const clock = (s: number) => (s < 60 ? `${s} giây` : `${Math.floor(s / 60)} phút ${s % 60} giây`);

function Row({ item }: { item: Activity }) {
  const body = (
    <>
      <span className="flex items-start gap-2">
        <span className="material-symbols-outlined text-base text-primary animate-spin motion-reduce:animate-none">progress_activity</span>
        <span className="flex-1 min-w-0 text-xs leading-relaxed text-on-surface line-clamp-2">{item.label}</span>
        {item.percent !== null && <span className="text-xs text-primary tabular-nums">{item.percent}%</span>}
      </span>
      <span className="h-1 rounded-full bg-white/10 overflow-hidden">
        <span
          className={cn("block h-full rounded-full bg-primary transition-[width] duration-500", item.percent === null && "w-1/3 animate-pulse")}
          style={item.percent === null ? undefined : { width: `${Math.max(3, item.percent)}%` }}
        />
      </span>
      <span className="text-xs text-on-surface-variant tabular-nums">Đã {clock(item.seconds)}</span>
    </>
  );
  const look = "flex flex-col gap-1 rounded-xl p-2";
  return item.to ? <Link to={item.to} className={cn(look, "hover:bg-white/5")}>{body}</Link> : <div className={look}>{body}</div>;
}

/** Góc dưới thanh bên: app đang làm gì và đã bao lâu, ở trang nào cũng thấy. */
export function ActivityStrip({ collapsed }: { collapsed: boolean }) {
  const items = useActivity();
  if (!items.length) return null;
  if (collapsed) {
    const first = items[0];
    const text = `${first.label}${first.percent !== null ? `, ${first.percent}%` : ""}, đã ${clock(first.seconds)}`;
    return (
      <div role="status" title={text} className="w-11 h-11 mx-auto rounded-xl border border-primary/30 bg-primary/10 flex flex-col items-center justify-center text-primary">
        <span className="material-symbols-outlined text-lg animate-spin motion-reduce:animate-none">progress_activity</span>
        <span className="text-[10px] leading-none tabular-nums">{first.percent !== null ? `${first.percent}%` : `${first.seconds}s`}</span>
        <span className="sr-only">{text}</span>
      </div>
    );
  }
  return (
    <section aria-label="Việc đang chạy" className="rounded-xl border border-primary/30 bg-primary/5 p-2 flex flex-col gap-1">
      <h2 className="px-2 pt-1 text-xs font-semibold text-on-surface">Đang chạy</h2>
      {items.slice(0, 3).map((i) => <Row key={i.id} item={i} />)}
      {items.length > 3 && <p className="px-2 pb-1 text-xs text-on-surface-variant">và {items.length - 3} việc khác</p>}
    </section>
  );
}
