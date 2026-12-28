import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

/** Nút quay lên đầu trang, chỉ hiện khi đã kéo xuống hơn một màn hình. */
export function ToTop({ className }: { className?: string }) {
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const look = () => setShown(window.scrollY > window.innerHeight);
    look();
    window.addEventListener("scroll", look, { passive: true });
    return () => window.removeEventListener("scroll", look);
  }, []);

  if (!shown) return null;
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return (
    <button
      type="button"
      aria-label="Lên đầu trang"
      title="Lên đầu trang"
      onClick={() => window.scrollTo({ top: 0, behavior: calm ? "auto" : "smooth" })}
      className={cn(
        "inline-flex size-11 items-center justify-center rounded-full border border-white/10 bg-[#0d1322]/95 text-on-surface shadow-2xl transition-colors cursor-pointer hover:bg-[#1a2338] focus-visible:outline-2 focus-visible:outline-primary",
        className,
      )}
    >
      <span className="material-symbols-outlined" aria-hidden>arrow_upward</span>
    </button>
  );
}
