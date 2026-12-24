import { useEffect, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { cn } from "@/lib/utils";

export const inputClass =
  "w-full min-w-0 bg-surface-dim border border-white/10 rounded-lg px-3 py-2 text-sm text-on-surface placeholder:text-on-surface-variant/60 focus:outline-none focus:border-primary disabled:opacity-60";

export function Icon({ name, className }: { name: string; className?: string }) {
  return (
    <span aria-hidden className={cn("material-symbols-outlined text-xl leading-none shrink-0", className)}>
      {name}
    </span>
  );
}

const TONES = {
  primary: "bg-primary text-black font-semibold hover:brightness-110",
  soft: "bg-white/5 border border-white/10 text-on-surface hover:bg-white/10",
  ghost: "text-on-surface-variant hover:text-on-surface hover:bg-white/5",
  danger: "text-red-300 hover:bg-red-500/10",
  good: "bg-emerald-500/15 border border-emerald-400/30 text-emerald-300 hover:bg-emerald-500/20",
};

interface BtnProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  tone?: keyof typeof TONES;
  icon?: string;
  busy?: boolean;
}

export function Btn({ tone = "soft", icon, busy, className, children, disabled, ...rest }: BtnProps) {
  return (
    <button
      type="button"
      disabled={disabled || busy}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg px-3 min-h-10 text-sm whitespace-nowrap transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-primary",
        TONES[tone],
        className,
      )}
      {...rest}
    >
      {(busy || icon) && <Icon name={busy ? "progress_activity" : icon!} className={busy ? "animate-spin" : undefined} />}
      {children}
    </button>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 min-w-0">
      <span className="text-xs font-medium text-on-surface-variant">{label}</span>
      {children}
      {hint && <span className="text-xs text-on-surface-variant/80 leading-relaxed">{hint}</span>}
    </label>
  );
}

interface SelectProps<T extends string> {
  value: T;
  options: Record<T, string> | { value: T; label: string }[];
  onChange: (v: T) => void;
  disabled?: boolean;
  label?: string;
  className?: string;
}

export function Select<T extends string>({ value, options, onChange, disabled, label, className }: SelectProps<T>) {
  const list = Array.isArray(options)
    ? options
    : (Object.entries(options) as [T, string][]).map(([v, l]) => ({ value: v, label: l }));
  return (
    <select
      value={value}
      disabled={disabled}
      aria-label={label}
      onChange={(e) => onChange(e.target.value as T)}
      className={cn(inputClass, "cursor-pointer", className)}
    >
      {list.map((o) => (
        <option key={o.value} value={o.value} className="bg-[#0d1322]">
          {o.label}
        </option>
      ))}
    </select>
  );
}

export function Check({ checked, onChange, children }: { checked: boolean; onChange: (v: boolean) => void; children: ReactNode }) {
  return (
    <label className="inline-flex items-center gap-2 min-h-10 text-sm text-on-surface cursor-pointer">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-4 accent-primary" />
      {children}
    </label>
  );
}

export function Modal({ title, onClose, children, footer, wide }: {
  title: string; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean;
}) {
  const pressed = useRef(false);
  const me = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      // Nhiều hộp chồng nhau thì phím Esc chỉ đóng hộp trên cùng
      const all = document.querySelectorAll("[data-film-modal]");
      if (e.key === "Escape" && all[all.length - 1] === me.current) close.current();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  // Gắn thẳng vào trang: thẻ kính mờ làm lệch vị trí của hộp nằm bên trong nó
  return createPortal(
    <div
      ref={me}
      data-film-modal
      className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
      onMouseDown={(e) => (pressed.current = e.target === e.currentTarget)}
      onClick={(e) => pressed.current && e.target === e.currentTarget && onClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={cn("w-full max-h-[92vh] flex flex-col rounded-2xl border border-white/10 bg-[#0d1322] shadow-2xl", wide ? "max-w-6xl" : "max-w-xl")}
      >
        <header className="flex items-center justify-between gap-4 px-6 py-4 border-b border-white/10">
          <h2 className="text-lg font-bold text-on-surface">{title}</h2>
          <Btn tone="ghost" icon="close" aria-label="Đóng" onClick={onClose} />
        </header>
        <div className="p-6 overflow-y-auto">{children}</div>
        {footer && <footer className="flex flex-wrap justify-end gap-2 px-6 py-4 border-t border-white/10">{footer}</footer>}
      </div>
    </div>,
    document.body,
  );
}

/** Hỏi lại trước khi làm việc không hoàn tác được. */
export function Confirm({ title, text, action, onYes, onClose }: {
  title: string; text: string; action: string; onYes: () => void; onClose: () => void;
}) {
  return (
    <Modal
      title={title}
      onClose={onClose}
      footer={
        <>
          <Btn onClick={onClose}>Thôi</Btn>
          <Btn tone="primary" onClick={() => { onClose(); onYes(); }}>{action}</Btn>
        </>
      }
    >
      <p className="text-sm text-on-surface-variant leading-relaxed">{text}</p>
    </Modal>
  );
}

export function Progress({ value }: { value: number }) {
  return (
    <div className="h-2 rounded-full bg-white/10 overflow-hidden" role="progressbar" aria-valuenow={Math.round(value * 100)}>
      <div className="h-full bg-primary transition-[width] duration-500" style={{ width: `${Math.max(2, value * 100)}%` }} />
    </div>
  );
}
