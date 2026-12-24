import { useState } from "react";
import { Bell } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { playCompletionSound, requestNotificationPermission } from "@/utils/audioUtils";
import {
  isNotifyEnabled,
  setNotifyEnabled,
  showDesktopNotification,
  type TaskNotifyChannel,
} from "@/utils/taskNotify";

const CHANNELS: { id: TaskNotifyChannel; label: string; desc: string }[] = [
  { id: "sound", label: "Phát âm thanh", desc: "Kêu một tiếng chuông khi tác vụ kết thúc." },
  {
    id: "popup",
    label: "Thông báo Windows",
    desc: "Hiện ở góc màn hình khi app đang thu nhỏ hoặc bạn đang dùng ứng dụng khác.",
  },
];

export function TaskNotifySettings() {
  const [enabled, setEnabled] = useState(() => ({
    sound: isNotifyEnabled("sound"),
    popup: isNotifyEnabled("popup"),
  }));

  const toggle = (id: TaskNotifyChannel) => {
    const next = !enabled[id];
    setNotifyEnabled(id, next);
    setEnabled((prev) => ({ ...prev, [id]: next }));
    if (id === "popup" && next) requestNotificationPermission();
  };

  const handleTest = async () => {
    if (enabled.sound) playCompletionSound();
    if (enabled.popup) {
      await requestNotificationPermission();
      showDesktopNotification("Thông báo thử", "Bạn sẽ thấy thông báo như thế này khi tác vụ xong.");
    }
    toast.success("Đã gửi thông báo thử.");
  };

  return (
    <section className="rounded-2xl border border-white/10 bg-white/5 p-5 flex flex-col gap-4">
      <div className="flex items-center justify-between gap-4">
        <h2 className="text-base font-semibold text-on-surface flex items-center gap-2">
          <Bell className="w-5 h-5 text-primary" />
          Thông báo khi hoàn thành
        </h2>
        <button
          type="button"
          onClick={handleTest}
          disabled={!enabled.sound && !enabled.popup}
          className="px-3.5 py-1.5 rounded-lg bg-white/10 hover:bg-white/15 text-on-surface text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Thử ngay
        </button>
      </div>
      {CHANNELS.map(({ id, label, desc }) => (
        <div key={id} className="flex items-center justify-between gap-4">
          <div>
            <p className="text-sm font-medium text-on-surface">{label}</p>
            <p className="text-xs text-on-surface-variant mt-0.5">{desc}</p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={enabled[id]}
            aria-label={label}
            onClick={() => toggle(id)}
            className={cn(
              "relative shrink-0 w-10 h-[22px] rounded-full border transition-colors duration-200 cursor-pointer",
              enabled[id] ? "bg-primary/70 border-primary/60" : "bg-white/10 border-white/15 hover:bg-white/15",
            )}
          >
            <span
              className={cn(
                "absolute top-1/2 -translate-y-1/2 w-4 h-4 rounded-full bg-white shadow transition-all duration-200",
                enabled[id] ? "left-[20px]" : "left-[2px]",
              )}
            />
          </button>
        </div>
      ))}
    </section>
  );
}
