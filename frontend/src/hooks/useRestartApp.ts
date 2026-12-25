import { useState } from "react";
import { toast } from "sonner";
import { API_BASE_URL } from "@/constants/api";

/** closing: đang tắt để mở lại; manual: máy chủ không tự mở lại được, người dùng phải tắt rồi mở. */
export type RestartState = "idle" | "closing" | "manual";

/** Tắt app rồi tự mở lại. Đang có việc chạy dở thì trả danh sách về `busy` để hỏi người dùng trước. */
export function useRestartApp() {
  const [state, setState] = useState<RestartState>("idle");
  const [busy, setBusy] = useState<string[]>([]);

  const restart = async (force = false) => {
    setState("closing");
    try {
      const res = await fetch(`${API_BASE_URL}/api/settings/restart-app?force=${force}`, { method: "POST" });
      const data: { ok: boolean; busy: string[] } | null = res.ok ? await res.json() : null; // bản cũ chưa có lệnh này
      if (data?.busy.length && !data.ok) {
        setBusy(data.busy);
        setState("idle");
        return;
      }
      if (!data?.ok) {
        setState("manual");
        return;
      }
    } catch {
      setState("manual");
      return;
    }
    window.close();
    setTimeout(() => {
      setState("manual");
      toast.error("App chưa tự tắt được. Bạn bấm dấu X để tắt, app sẽ tự mở lại.");
    }, 10000);
  };

  return { state, busy, restart };
}
